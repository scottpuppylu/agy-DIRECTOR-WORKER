"""Heavy commands: here, as soon as this computer really has room, or on machines of GitHub (6.0.0, KI-480).

  heavy_run.py where [--private] [--minutes N] -- COMMAND ...          cloud or here, and the next command to type
  heavy_run.py here [--name WHO] [--cores N] [--mem GB] [--minutes N] [--alone] [--max-wait S] [--dir DIR] -- COMMAND ...
  heavy_run.py list [--dir DIR]                       who runs, who waits, how long a command took before
  heavy_run.py minutes [--dir DIR] -- COMMAND ...     how many minutes it took here the last times
  heavy_run.py cloud --name WORD [--system S] [--python V] [--remote R] -- "COMMAND 1" ["COMMAND 2" ...]
  heavy_run.py cloud-wait --sha SHA [--max-wait S] [--remote R]

where: tests go to the cloud whenever the project has one, so that this computer stays free. Here stays: what reads private data (--private),
  what takes less than a minute (debugging), and everything in a project without GitHub, gh or privacy_scan.py. Nobody is forced: `here` always works.

here: all projects of one user on one computer share one list. What counts is the measured load, not how many run or what they said:
  * a command starts when so many cores are idle and so much memory is free; one that just started counts with what it asked for,
    until its load shows. With nothing else of the list running it starts at once, however busy the computer is: it runs below normal
    priority, so what the user has in front stays fast.
  * whoever fits goes: a big command does not hold up small ones. One that has waited 25 minutes is no longer passed.
  * --alone, for a measurement of speed, 45 minutes at most (--minutes): no clock time is agreed on. It waits until all that runs has ended;
    meanwhile nothing new starts, except what says with --minutes that it ends before those do; nothing starts beside it; then all go on.
    When several want one, whoever coordinates the tests says who starts first; the director does not schedule them.
  * the place belongs to the process: when it is gone, killed or crashed, the place is free. The exit code is the command's own.
  Wrapped in run_in_background it needs no clock, no alarm and nobody who looks at the load.
  Load and memory: psutil when it is installed; else Windows and Linux are read directly. On another system without psutil the
  idle cores come from the load average and the memory is not known: the list then says MEMORY_NOT_MEASURED and goes by --mem alone.

cloud: a snapshot of the work folder as it is now (uncommitted files too; folder and index stay as they are), checked by privacy_scan.py, as a
  commit with a workflow that runs every command on a machine of its own, all at the same time. It pushes nothing: it prints the
  `git push` for a branch try/WORD, and that one goes through the project's own rule on pushing. A public repository shows the commands and
  files to everybody. cloud-wait then waits and prints, for each command, how it ended and its last lines. Needs git and gh.

Exit: here - the command's own code, 5 when --max-wait ended first, 6 when it can never fit; cloud 0 / 1 (what the scan found) / 2;
cloud-wait 0 all passed, 1 one failed, 5 not finished. Standard library only.
"""
import argparse
import contextlib
import ctypes
import json
import os
import pathlib
import re
import shlex
import subprocess
import sys
import tempfile
import time

import importlib.util

_SPEC = importlib.util.spec_from_file_location("dw_heavy_runtime", pathlib.Path(__file__).with_name("_runtime.py"))
rt = importlib.util.module_from_spec(_SPEC)
_SPEC.loader.exec_module(rt)

PATIENCE = 1500  # seconds after which one that waits is no longer passed by smaller ones
SETTLE = 20      # seconds until the load of one that just started shows
SPARE_GB = 1.5   # memory that stays free
MYSELF = f"python -I -X utf8 \"{pathlib.Path(__file__).resolve().as_posix()}\""  # as somebody types it, in any folder
ALONE_MAX = 45   # minutes a measurement may hold everybody else
POLL = 5.0


def home(given=None):
    return pathlib.Path(given or os.environ.get("DW_HEAVY_DIR") or pathlib.Path.home() / ".dw_heavy_run")


# ---- what the computer has left ----

def cpu_times():
    """(idle, all) since the start of the computer, in any unit; None when it cannot be read."""
    if os.name == "nt":
        idle, kernel, user = (ctypes.c_ulonglong() for _ in range(3))
        if ctypes.windll.kernel32.GetSystemTimes(ctypes.byref(idle), ctypes.byref(kernel), ctypes.byref(user)):
            return idle.value, kernel.value + user.value  # the kernel time holds the idle time
        return None
    try:
        row = [int(x) for x in pathlib.Path("/proc/stat").read_text().split("\n", 1)[0].split()[1:9]]
        return row[3] + row[4], sum(row)
    except (OSError, ValueError, IndexError):
        return None


def idle_cores(seconds=2.0, times=cpu_times):
    """Cores nobody uses, None when it cannot be seen."""
    cores, ps = os.cpu_count() or 1, rt._psutil()
    if ps is not None:
        return cores * (100 - ps.cpu_percent(seconds)) / 100
    first = times()
    if first:
        time.sleep(seconds)
        last = times()
        if last and last[1] > first[1]:
            return cores * (last[0] - first[0]) / (last[1] - first[1])
    with contextlib.suppress(OSError, AttributeError):
        return max(0.0, cores - os.getloadavg()[0])
    return None


def free_gb():
    """Memory a new program can still get, None when it cannot be seen. On Windows free memory, or what is left of memory and page file
    together when that is less: a program that cannot get more of that ends, with memory still free."""
    if os.name == "nt":
        class Status(ctypes.Structure):
            _fields_ = [("size", ctypes.c_ulong), ("load", ctypes.c_ulong)] + [(n, ctypes.c_ulonglong) for n in ("all", "free", "page_all", "page", "v_all", "v", "x")]
        status = Status(size=ctypes.sizeof(Status))
        return min(status.page, status.free) / 2**30 if ctypes.windll.kernel32.GlobalMemoryStatusEx(ctypes.byref(status)) else None
    ps = rt._psutil()
    if ps is not None:
        return ps.virtual_memory().available / 2**30
    with contextlib.suppress(OSError, ValueError):
        found = re.search(r"^MemAvailable:\s+(\d+)", pathlib.Path("/proc/meminfo").read_text(), re.M)
        return int(found.group(1)) / 2**20 if found else None
    return None


# ---- the list ----

@contextlib.contextmanager
def the_list(folder):
    """Read, change and write the list as one step. The lock is the system's own, so it is gone with the process that held it."""
    folder.mkdir(parents=True, exist_ok=True)
    with open(folder / "list.lock", "a+b") as lock:
        if os.name == "nt":
            import msvcrt
            while True:
                try:
                    lock.seek(0)
                    msvcrt.locking(lock.fileno(), msvcrt.LK_NBLCK, 1)
                    break
                except OSError:
                    time.sleep(0.05)
        else:
            import fcntl
            fcntl.flock(lock, fcntl.LOCK_EX)
        try:
            data = read(folder)
            for key in ("run", "wait"):
                data[key] = [job for job in data[key] if living(job) and not overdue(job)]
            yield data
            new = folder / f"list.{os.getpid()}.tmp"
            new.write_text(json.dumps(data, ensure_ascii=False, indent=1), encoding="utf-8")
            for left in range(200, -1, -1):  # Windows refuses while somebody reads the list: a moment later it goes through
                try:
                    os.replace(new, folder / "list.json")
                    break
                except PermissionError:
                    if not left:
                        raise
                    time.sleep(0.05)
        finally:
            if os.name == "nt":
                lock.seek(0)
                msvcrt.locking(lock.fileno(), msvcrt.LK_UNLCK, 1)


def read(folder):
    try:
        data = json.loads((folder / "list.json").read_text(encoding="utf-8"))
    except (OSError, ValueError):
        data = {}
    data = data if isinstance(data, dict) else {}
    return {"run": list(data.get("run") or []), "wait": list(data.get("wait") or []), "took": dict(data.get("took") or {})}


def living(job):
    """This tool, or the command it started, is still there: killing the one leaves the other running."""
    return any(rt.owner_alive(pid, born) for pid, born in job.get("who") or [])


def overdue(job):
    """A measurement that hangs holds the others 5 minutes longer than it said, not for ever. It is not stopped."""
    return bool(job.get("alone") and job.get("start")) and time.time() - job["start"] > job["minutes"] * 60 + 300


def why_wait(data, me, idle, free, now, cores=None):
    """None when `me` may start now, else why not, in one sentence. idle and free are measured (None: cannot be seen)."""
    cores, run = cores or os.cpu_count() or 1, data["run"]
    alone = next((job for job in run if job.get("alone")), None)
    if alone:
        return f"{alone['name']} measures alone"
    measure = min((job for job in data["wait"] if job.get("alone") and job["id"] != me["id"]), key=lambda job: job["since"], default=None)
    if measure and (not me.get("alone") or measure["since"] < me["since"]):
        left = max((job["start"] + job["minutes"] * 60 - now for job in run if job.get("minutes")), default=0)
        if me.get("alone") or not me.get("minutes") or me["minutes"] * 60 > left:
            return f"{measure['name']} waits to measure alone and goes first"
    if me.get("alone"):
        return f"alone: {', '.join(job['name'] for job in run)} still running" if run else None
    ahead = [job for job in sorted(data["wait"], key=lambda job: job["since"]) if job["id"] != me["id"] and job["since"] < me["since"] and not job.get("alone")]
    late = next((job for job in ahead if now - job["since"] > PATIENCE), None)
    fresh = [job for job in run if now - job["start"] < SETTLE]
    if idle is None:  # nothing to see: go by what was asked for
        idle, fresh = float(cores), run
    idle -= sum(job["cores"] for job in fresh)
    free = None if free is None else free - sum(job["mem"] for job in fresh)

    def fits(job):
        if free is not None and free < job["mem"] + SPARE_GB:
            return f"memory: {max(free, 0):.1f} GB free, needs {job['mem'] + SPARE_GB:.1f}"
        if run and idle < min(job["cores"], cores):
            return f"CPU: {max(idle, 0):.1f} cores idle, needs {min(job['cores'], cores):g}"
        return None
    if late:
        return f"{late['name']} waits longer than {PATIENCE // 60} minutes and goes first"
    first = next((job for job in ahead if fits(job) is None), None)
    return f"{first['name']} came first" if first else fits(me)


def run_here(a, command, out=sys.stderr, idle=idle_cores, free=free_gb):
    folder, began, said = home(a.dir), time.time(), None
    total = whole_gb()
    if total is not None and a.mem + SPARE_GB > total:
        print(f"HEAVY_RUN: NEVER_FITS needs {a.mem + SPARE_GB:.1f} GB, this computer has {total:.1f}: run it in the cloud: {MYSELF} cloud --help", file=out)
        return 6
    usual = minutes(a.dir, command)
    if a.alone and not 0 < (a.minutes or ALONE_MAX) <= ALONE_MAX:
        print(f"HEAVY_RUN: TOO_LONG --alone holds everybody else: {ALONE_MAX} minutes at most, split the measurement", file=out)
        return 2
    if not a.alone and usual and usual >= 1 and no_cloud() is None:
        print(f"HEAVY_RUN: ~ NOTE CLOUD_POSSIBLE it took {usual:.0f} minutes here before; machines of GitHub can do it: {MYSELF} where -- {subprocess.list2cmdline(command)}", file=out)
    me = {"id": f"{os.getpid()}-{time.time_ns()}", "name": a.name, "cores": a.cores, "mem": a.mem, "alone": a.alone, "minutes": a.minutes or (ALONE_MAX if a.alone else usual), "since": began, "what": " ".join(command)[-160:],
          "who": [[os.getpid(), rt.process_created(os.getpid())]]}
    while True:
        seen = idle(), free()
        with the_list(folder) as data:
            data["wait"] = [job for job in data["wait"] if job["id"] != me["id"]]
            why = why_wait(data, me, *seen, time.time())
            data["run" if why is None else "wait"].append(dict(me, start=time.time()) if why is None else me)
        if why is None:
            break
        if why.split(":")[0] != said:
            said = why.split(":")[0]
            print(f"HEAVY_RUN: WAITING {why}", file=out, flush=True)
        if a.max_wait is not None and time.time() - began > a.max_wait:
            with the_list(folder) as data:
                data["wait"] = [job for job in data["wait"] if job["id"] != me["id"]]
            print(f"HEAVY_RUN: NOT_STARTED after {time.time() - began:.0f} s", file=out)
            return 5
        time.sleep(float(os.environ.get("DW_HEAVY_POLL", POLL)))
    note = "".join(f" {name}_NOT_MEASURED" for name, value in zip(("CPU", "MEMORY"), seen) if value is None)
    print(f"HEAVY_RUN: STARTED after {time.time() - began:.0f} s{note}", file=out, flush=True)
    start, code = time.time(), None
    try:
        more = {"creationflags": 0x4000} if os.name == "nt" else {"preexec_fn": lambda: os.nice(5)}  # below normal priority
        process = subprocess.Popen(command, **more)
        with the_list(folder) as data:
            for job in data["run"]:
                if job["id"] == me["id"]:
                    job["who"].append([process.pid, rt.process_created(process.pid)])
        code = process.wait()
        return code
    except OSError as error:
        print(f"HEAVY_RUN: CANNOT_START {command[0]}: {error}", file=out)
        return 2
    finally:
        with the_list(folder) as data:
            data["run"] = [job for job in data["run"] if job["id"] != me["id"]]
            if code == 0:  # a command that failed may have ended early
                key = " ".join(command)
                data["took"][key] = (data["took"].get(key) or [])[-4:] + [round(time.time() - start)]
        print(f"HEAVY_RUN: ENDED exit={code} minutes={(time.time() - start) / 60:.1f}", file=out, flush=True)


def whole_gb():
    ps = rt._psutil()
    if ps is not None:
        return (ps.virtual_memory().total + (ps.swap_memory().total if os.name == "nt" else 0)) / 2**30
    with contextlib.suppress(AttributeError, ValueError, OSError):
        return os.sysconf("SC_PAGE_SIZE") * os.sysconf("SC_PHYS_PAGES") / 2**30
    return None


def minutes(folder, command):
    """The usual minutes of a command that ran here before (the middle one of the last five), None when it never did."""
    took = sorted(read(home(folder))["took"].get(" ".join(command)) or [])
    return took[len(took) // 2] / 60 if took else None


# ---- on machines of GitHub ----

def no_cloud(repo="."):
    """Why the tests of this project cannot go to the cloud, None when they can. Nothing is asked over the network."""
    import shutil
    try:
        urls = git(repo, "remote", "-v")
    except (OSError, subprocess.TimeoutExpired):
        return "this is no git repository"
    if "github.com" not in urls:
        return "the project has no GitHub"
    if not shutil.which("gh"):
        return "gh is not installed"
    if not pathlib.Path(__file__).with_name("privacy_scan.py").is_file():
        return "privacy_scan.py is missing: what is not scanned is not sent"
    return None


def where(a, command, out=sys.stdout):
    took = a.minutes or minutes(a.dir, command)
    why = "it reads private data" if a.private else no_cloud() or (f"it takes {took * 60:.0f} s" if took and took < 1 else None)
    line = subprocess.list2cmdline(command)
    if why:
        print(f"HEAVY_RUN: WHERE here: {why}", file=out)
        print(f"NEXT: {MYSELF} here -- {line}", file=out)
    else:
        print("HEAVY_RUN: WHERE cloud: " + (f"it takes {took:.0f} minutes" if took else "how long it takes is not known") + "; this computer stays free", file=out)
        print(f"NEXT: {MYSELF} cloud --name tests -- " + (f'"{line}"' if '"' not in line else shlex.quote(line)), file=out)
        print("It reads private data or files git does not have? Then here: --private", file=out)
    return 0


FLOW = """# Written by heavy_run.py cloud: each command on a machine of its own. Only on try/ branches, never part of a release.
name: heavy-run

on:
  push:
    branches: ["try/**"]

permissions:
  contents: read

concurrency:
  group: heavy-run-${{{{ github.ref }}}}
  cancel-in-progress: true

jobs:
  run:
    runs-on: {system}
    timeout-minutes: {timeout}
    strategy:
      fail-fast: false
      matrix:
        include: {commands}
    steps:
      - uses: actions/checkout@3d3c42e5aac5ba805825da76410c181273ba90b1  # v7.0.1
        with:
          persist-credentials: false
          fetch-depth: 0
      # the commit before this one is the work folder as it was, with its own workflows
      - run: git checkout -q --detach HEAD^
      - uses: actions/setup-python@6d4fd22b20465ccc0f7354476588e8df7c9ca0e0  # v7.1.0
        with:
          python-version: "{python}"
      - shell: bash
        env:
          CMD: ${{{{ matrix.cmd }}}}
        run: bash -c "$CMD"
"""


def git(repo, *args, env=None, given=None):
    done = subprocess.run(["git", "-C", str(repo), *args], capture_output=True, input=given, env=env, timeout=600)
    if done.returncode:
        raise OSError(f"git {args[0]}: {done.stderr.decode('utf-8', 'replace').strip()[-200:]}")
    return done.stdout.decode("utf-8", "replace").strip()


def snapshot(repo, name, flow):
    """The commit to push: the work folder as it is, then the same with only our workflow. Folder,
    index and branches stay as they are; refs/dw/heavy-NAME keeps the last one, so that the next is a plain push and never a forced one."""
    with tempfile.TemporaryDirectory(prefix="dw_heavy_") as folder:
        env = dict(os.environ, GIT_INDEX_FILE=str(pathlib.Path(folder, "index")))
        mark = f"refs/dw/heavy-{name}"
        last = git(repo, "for-each-ref", "--format=%(objectname)", mark)
        git(repo, "read-tree", "HEAD", env=env)
        git(repo, "add", "-A", env=env)
        whole = git(repo, "commit-tree", git(repo, "write-tree", env=env), "-p", "HEAD", *(["-p", last] if last else []), "-m", "test: the work folder for a run in the cloud, not for release")
        for name in git(repo, "ls-files", "-z", "--", ".github/workflows", env=env).split("\0"):
            if name:
                git(repo, "update-index", "--force-remove", "--", name, env=env)
        blob = git(repo, "hash-object", "-w", "--stdin", given=flow.encode("utf-8"))
        git(repo, "update-index", "--add", "--cacheinfo", f"100644,{blob},.github/workflows/heavy-run.yml", env=env)
        sha = git(repo, "commit-tree", git(repo, "write-tree", env=env), "-p", whole, "-m", "test: commands for a run in the cloud, not for release")
        return whole, sha, mark


def cloud(a, commands):
    if not re.fullmatch(r"[a-z0-9][a-z0-9-]*", a.name):
        print("HEAVY_RUN: --name: small letters, digits and - only; it becomes the branch try/NAME")
        return 2
    repo = git(".", "rev-parse", "--show-toplevel")
    rows = json.dumps([{"n": n, "cmd": command} for n, command in enumerate(commands, 1)], ensure_ascii=False)
    whole, sha, mark = snapshot(repo, a.name, FLOW.format(system=a.system, python=a.python, timeout=a.timeout, commands=rows))
    scan = pathlib.Path(__file__).with_name("privacy_scan.py")
    for commit in (whole, sha):
        done = subprocess.run([sys.executable, "-I", "-X", "utf8", str(scan), "--repo", repo, "--rev", commit], capture_output=True, encoding="utf-8", errors="replace")
        if done.returncode:
            print((done.stdout + done.stderr).strip()[-1500:])
            print("HEAVY_RUN: NOT_CLEAN the scan found what must not leave this computer (above), or could not run; take it out and start again")
            return 1
    git(repo, "update-ref", mark, sha)
    print(f"HEAVY_RUN: READY {len(commands)} command(s) on {a.system}; nothing is pushed yet")
    print(f"NEXT: git push {a.remote} {sha}:refs/heads/try/{a.name}")
    print(f"THEN: {MYSELF} cloud-wait --sha {sha}" + (f" --remote {a.remote}" if a.remote != "origin" else ""))
    return 0


def gh(*args):
    done = subprocess.run(["gh", *args], capture_output=True, stdin=subprocess.DEVNULL, timeout=300)
    return done.stdout.decode("utf-8", "replace") if done.returncode == 0 else ""


def last_lines(log, count=40):
    """What the command itself printed last: the log without times, and without the steps before and after it."""
    lines = [re.sub(r"^\ufeff?\d{4}-\d\d-\d\dT[\d:.]+Z ", "", line) for line in log.splitlines()]
    starts = [n for n, line in enumerate(lines) if line.startswith("##[endgroup]")]
    ends = [n for n, line in enumerate(lines) if line.startswith("Post job cleanup")]
    end = ends[0] if ends else len(lines)
    start = max((n for n in starts if n < end), default=-1)
    return lines[start + 1:end][-count:]


def cloud_wait(a, ask=gh, sleep=time.sleep):
    url = git(".", "remote", "get-url", a.remote)
    repo = re.search(r"[/:]([^/:]+/[^/]+?)(?:\.git)?/?$", url)
    if not repo:
        print(f"HEAVY_RUN: {a.remote} is no GitHub repository")
        return 2
    repo, began, run = repo.group(1), time.monotonic(), None
    while True:
        rows = json.loads(ask("run", "list", "-R", repo, "--commit", a.sha, "--workflow", "heavy-run", "--limit", "1", "--json", "databaseId,status") or "[]")
        run = rows[0] if rows else None
        if run and run["status"] == "completed":
            break
        if time.monotonic() - began > a.max_wait:
            print(f"HEAVY_RUN: NOT_FINISHED after {a.max_wait:.0f} s; " + (f"it is {run['status']}" if run else "no run for that commit: is it pushed, is gh signed in?"))
            return 5
        sleep(15)
    bad, jobs = 0, json.loads(ask("run", "view", str(run["databaseId"]), "-R", repo, "--json", "jobs") or "{}").get("jobs") or []
    for job in jobs:
        bad += job["conclusion"] != "success"
        print(f"=== {job['name'][:160]}: {job['conclusion']}")
        print("\n".join(line[:300] for line in last_lines(ask("api", "--allow-escape-sequences", f"repos/{repo}/actions/jobs/{job['databaseId']}/logs"))))
    print(f"HEAVY_RUN: {'PASS' if jobs and not bad else 'FAIL'} commands={len(jobs)} failed={bad} run={run['databaseId']}")
    return 0 if jobs and not bad else 1


def main(argv=None):
    for stream in (sys.stdout, sys.stderr):
        if hasattr(stream, "reconfigure"):
            stream.reconfigure(encoding="utf-8", errors="replace")
    argv = list(sys.argv[1:] if argv is None else argv)
    at = argv.index("--") if "--" in argv else len(argv)
    argv, command = argv[:at], argv[at + 1:]
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("what", choices=("where", "here", "list", "minutes", "cloud", "cloud-wait"))
    ap.add_argument("--name", default="", help="who it is for (here), or the word of the branch try/WORD (cloud)")
    ap.add_argument("--cores", type=float, default=1.0, help="cores it uses (default 1)")
    ap.add_argument("--mem", type=float, default=1.0, metavar="GB", help="memory it needs at its most (default 1)")
    ap.add_argument("--minutes", type=float, metavar="N", help="how long it takes (default: what it took before); --alone: at most 45")
    ap.add_argument("--private", action="store_true", help="where: it reads data that must not leave this computer")
    ap.add_argument("--alone", action="store_true", help="a measurement: nothing else of the list runs at the same time")
    ap.add_argument("--max-wait", type=float, metavar="S", help="here: give up after S seconds (default: wait); cloud-wait: default 3600")
    ap.add_argument("--dir", help="where the list is (default DW_HEAVY_DIR, else .dw_heavy_run in the home folder)")
    ap.add_argument("--system", default="ubuntu-24.04", help="cloud: ubuntu-24.04 (default), windows-latest, macos-15 ...")
    ap.add_argument("--python", default="3.12", help="cloud: the Python version (default 3.12)")
    ap.add_argument("--timeout", type=int, default=45, metavar="MIN", help="cloud: minutes until a machine is stopped (default 45)")
    ap.add_argument("--remote", default="origin", help="cloud: the git remote (default origin)")
    ap.add_argument("--sha", help="cloud-wait: the commit that was pushed")
    a = ap.parse_args(argv)
    if a.what in ("where", "here", "minutes", "cloud") and not command:
        ap.error(f"{a.what} needs the command after --")
    if a.cores <= 0 or a.mem < 0:
        ap.error("--cores needs more than 0, --mem 0 or more")
    try:
        if a.what == "here":
            a.name = a.name or pathlib.Path.cwd().name
            return run_here(a, command)
        if a.what == "where":
            return where(a, command)
        if a.what == "minutes":
            took = minutes(a.dir, command)
            print(f"HEAVY_RUN: MINUTES {took:.1f}" if took is not None else "HEAVY_RUN: MINUTES unknown: it never ran here through heavy_run.py")
            return 0
        if a.what == "cloud":
            return cloud(a, command)
        if a.what == "cloud-wait":
            if not re.fullmatch(r"[0-9a-f]{40}", a.sha or ""):
                ap.error("cloud-wait needs --sha with the 40 characters `cloud` printed")
            a.max_wait = 3600 if a.max_wait is None else a.max_wait
            return cloud_wait(a)
    except (OSError, subprocess.TimeoutExpired) as error:
        print(f"HEAVY_RUN: CANNOT_RUN {error}")
        return 2
    data, now = read(home(a.dir)), time.time()
    for key, word, since in (("run", "RUNS", "start"), ("wait", "WAITS", "since")):
        for job in data[key]:
            if living(job):
                print(f"{word} {job['name']} cores={job['cores']:g} mem={job['mem']:g} minutes={(now - job[since]) / 60:.0f} {shlex.quote(job['what'][-80:])}")
    idle, free = idle_cores(), free_gb()
    print(f"HEAVY_RUN: LIST idle_cores={'?' if idle is None else f'{idle:.1f}'} of {os.cpu_count()} free_gb={'?' if free is None else f'{free:.1f}'}")
    return 0


if __name__ == "__main__":
    sys.exit(main())

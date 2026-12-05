"""Shared run lock with an owner (4.0.0 N4, N18): PERF runs alone, FUNC runs side by side up to a limit.

  python -I -X utf8 tools/dwlock.py run --class FUNC|PERF --purpose TEXT [--config CFG] [--wait S] -- COMMAND ...
  python -I -X utf8 tools/dwlock.py acquire --class FUNC|PERF --purpose TEXT [--pid PID] [--config CFG] [--wait S]
  python -I -X utf8 tools/dwlock.py release --slot NAME [--pid PID] [--config CFG]
  python -I -X utf8 tools/dwlock.py status [--config CFG]
  python -I -X utf8 tools/dwlock.py precheck [--config CFG]
  python -I -X utf8 tools/dwlock.py registry [--config CFG]               (4.0.0 B8c: locks of every project)

Two classes (runtime.locks in director_work.json; the folder is runtime.locks.dir, default .dw_locks):
  PERF  a run that measures speed, memory or frame time: exclusive. It starts only when no PERF and no FUNC slot is
        held and no legacy lock folder exists; one at a time.
  FUNC  everything else, the full selftest included: no queue and no exclusive lock. It waits only while a PERF run
        (or a legacy lock folder) is held, and takes one of func_max_parallel slots (default max(1, CPU cores // 2)).
Each slot is a file `perf.lock` / `func-<n>.lock` created with O_EXCL, holding the owner: pid, process name, process
start time, purpose, class, time taken. `run` holds the slot with its own PID while COMMAND runs and frees it after;
`acquire` records --pid and the caller frees it with `release`. Pass --pid of a process that lives until the
release (B9b): without it the owner is the parent process, often a one-shot shell that exits at once, so the next
look reclaims the slot; acquire then prints `~ WARN LOCK_NO_PID`. `run` needs no pid.
Simultaneous starts (B9b): the look at the held slots and the making of a slot file are one step under a short guard
file <lock dir>/_acquire.guard (O_EXCL, 5 s wait, stale after 30 s); after the slot file exists the folder is read
once more and a clash gives the file back (busy; --wait retries). A slot file under 5 s old whose owner cannot be read
yet is being written and is never reclaimed.
Reclaim: a slot whose owner process is gone (or whose PID now belongs to a process started at another time) is
taken over and printed as RECLAIMED. A slot whose owner still lives is never taken, however old: past stale_min
minutes it prints `~ WARN LOCK_OLD` and stays.
Legacy (the old "take the mkdir lock before the full selftest" rule): every folder in runtime.locks.legacy_mkdir
counts as a held PERF lock while it exists; a PERF run also creates the first one (and removes it after) so old
scripts still see it.
Resource precheck: free disk below min_free_disk_gb, or free memory below min_free_mem_gb, prints
`~ WARN LOW_RESOURCES ...` (run a small trial first); it never blocks. Memory is NOT_AVAILABLE when it cannot be read.

Lock registry (4.0.0 B8c, optional): runtime.locks.registry names one JSON file several projects share (for example
on the same machine). acquire adds {project, slot, class, pid, purpose, host, taken} (project = runtime.locks.project,
default the config folder's name), release removes it, and every update drops dead owners of this host. Writes take a
short guard file (<registry>.guard, O_EXCL, 5 s wait, stale after 30 s) and are atomic. A registry that cannot be
read or written prints `~ WARN LOCK_REGISTRY ...` and never changes or blocks the lock itself. A PERF acquire prints
`~ WARN LOCK_OTHER_PROJECT ...` when another project of this host holds a live PERF slot (a warning, not a wait).
`registry` lists `REGISTERED <project> <slot> class=.. pid=.. alive|dead|other-host ...` and a last line
`LOCK_REGISTRY: entries=n projects=m`; unset: `LOCK_REGISTRY: NOT_SET` with a NOT_AVAILABLE note (exit 0); an
unreadable registry: `LOCK_REGISTRY: INVALID` (exit 2). `status` adds the registry's count line when it is set.
`snapshot()` is the read-only view (nothing reclaimed) that stop_gate.py leftovers prints.

Output: `LOCK: ACQUIRED <slot> class=.. pid=..` / `LOCK: BUSY class=.. held=<slots>` / `LOCK: RELEASED <slot>`.
Exit 0 done, 3 busy (after --wait seconds), 2 bad input; `run` exits with COMMAND's code (3 when it never started).
4.0.0 B8g: on Windows a bare `bash` in `run -- bash ...` that Windows finds in System32 is the WSL launcher (the
command runs in Linux, without the Windows Python): `run` prints `~ WARN WSL_BASH` and still runs it; give the
full path of Git Bash instead.
"""
import argparse
import datetime
import json
import os
import pathlib
import shutil
import socket
import subprocess
import sys
import time
import importlib.util

CLASSES = ("PERF", "FUNC")


def sibling(name):
    spec = importlib.util.spec_from_file_location(f"dw{name}", pathlib.Path(__file__).with_name(f"{name}.py"))
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


rt = sibling("_runtime")


def func_limit(locks):
    value = locks.get("func_max_parallel")
    if isinstance(value, int) and not isinstance(value, bool) and value >= 1:
        return value
    return max(1, (os.cpu_count() or 2) // 2)


def lock_dir(settings, base):
    return rt.at(base, settings["locks"]["dir"])


def read_owner(path):
    try:
        data = json.loads(path.read_text(encoding="utf-8"))
        return data if isinstance(data, dict) else {}
    except (OSError, ValueError):
        return {}


def process_name(pid):
    ps = rt._psutil()
    if ps is not None:
        try:
            return ps.Process(pid).name()
        except Exception:  # noqa: BLE001
            return "unknown"
    return pathlib.Path(sys.executable).name if pid == os.getpid() else "unknown"


WRITING_GRACE_S = 5.0


def young(path):
    """True for a slot file made less than WRITING_GRACE_S seconds ago (its owner may still be being written)."""
    try:
        return time.time() - path.stat().st_mtime < WRITING_GRACE_S
    except OSError:
        return False


def live(path):
    """True when the slot file exists and its owner lives; a slot with a dead owner is removed (RECLAIMED)."""
    if not path.exists():
        return False
    owner = read_owner(path)
    if rt.owner_alive(owner.get("pid"), owner.get("started")):
        return True
    if not owner and young(path):  # B9b: an owner still being written is not a dead owner
        return True
    try:
        path.unlink()
        print(f"RECLAIMED {path.name}: owner pid={owner.get('pid')} is gone")
    except OSError:
        return True
    legacy = owner.get("legacy_created")
    if legacy:
        try:
            os.rmdir(legacy)
        except OSError:
            pass
    return False


def held(settings, base):
    """{slot name: owner} of every live slot plus the legacy folders that exist."""
    out = {}
    folder = lock_dir(settings, base)
    if folder.is_dir():
        for path in sorted(folder.glob("*.lock")):
            if live(path):
                out[path.name] = read_owner(path)
    for legacy in settings["locks"]["legacy_mkdir"]:
        path = rt.at(base, legacy)
        if path is not None and path.is_dir():
            ours = any(o.get("legacy_created") == str(path) for o in out.values())
            if not ours:
                out[f"legacy:{path.name}"] = {"class": "PERF", "purpose": "legacy mkdir lock", "pid": None}
    return out


def snapshot(settings, base):
    """Read only (4.0.0 B8c): [(slot, owner, alive)] for every slot file and legacy folder; nothing is reclaimed.
    stop_gate.py leftovers prints it, dwlock.py status prints the live part after reclaiming."""
    out = []
    folder = lock_dir(settings, base)
    if folder is not None and folder.is_dir():
        for path in sorted(folder.glob("*.lock")):
            owner = read_owner(path)
            out.append((path.name, owner, rt.owner_alive(owner.get("pid"), owner.get("started"))))
    made = {owner.get("legacy_created") for _, owner, _ in out}
    for legacy in settings["locks"]["legacy_mkdir"]:
        path = rt.at(base, legacy)
        if path is not None and path.is_dir() and str(path) not in made:
            out.append((f"legacy:{path.name}", {"class": "PERF", "purpose": "legacy mkdir lock", "pid": None}, True))
    return out


# ---- 4.0.0 B8c: lock registry shared by projects ----

GUARD_WAIT_S, GUARD_STALE_S = 5.0, 30.0


def registry_path(settings, base):
    return rt.at(base, settings["locks"].get("registry"))


def project_name(settings, base):
    return str(settings["locks"].get("project") or pathlib.Path(base).name)


def read_registry(path):
    """(entries, None) or (None, why). A missing file is an empty registry."""
    try:
        data = json.loads(path.read_text(encoding="utf-8-sig"))
    except FileNotFoundError:
        return [], None
    except (OSError, ValueError) as error:
        return None, f"{path.name}: {type(error).__name__}"
    entries = data.get("entries") if isinstance(data, dict) else None
    if not isinstance(entries, list) or not all(isinstance(e, dict) for e in entries):
        return None, f"{path.name}: not a lock registry ({{\"entries\": [...]}})"
    return entries, None


class RegistryGuard:
    """A short O_EXCL guard file around a registry update (wait up to 5 s; a guard older than 30 s is stale)."""

    def __init__(self, path):
        self.guard = path.with_name(path.name + ".guard")

    def __enter__(self):
        deadline = time.monotonic() + GUARD_WAIT_S
        while True:
            try:
                os.close(os.open(str(self.guard), os.O_CREAT | os.O_EXCL | os.O_WRONLY))
                return self
            except (FileExistsError, PermissionError):  # Windows: a guard being deleted answers PermissionError
                try:
                    if time.time() - self.guard.stat().st_mtime > GUARD_STALE_S:
                        self.guard.unlink()
                        continue
                except OSError:
                    pass  # gone a moment ago, or cannot be read: wait and try again (never a tight loop)
            if time.monotonic() >= deadline:
                raise TimeoutError(f"{self.guard.name} held longer than {GUARD_WAIT_S:g} s")
            time.sleep(0.05)  # a guard file has no event to wait on

    def __exit__(self, *exc):
        try:
            self.guard.unlink()
        except OSError:
            pass
        return False


def entry_alive(entry, host=None):
    """True / False for an entry of this host, None for another host's (its processes cannot be seen here)."""
    if entry.get("host") != (host or socket.gethostname()):
        return None
    return rt.owner_alive(entry.get("pid"), entry.get("started"))


def update_registry(settings, base, change):
    """Apply change(entries) -> entries under the guard and drop dead owners of this host; never raises."""
    path = registry_path(settings, base)
    if path is None:
        return
    try:
        path.parent.mkdir(parents=True, exist_ok=True)
        with RegistryGuard(path):
            entries, why = read_registry(path)
            if entries is None:
                print(f"~ WARN LOCK_REGISTRY {why}; left as it is (the lock itself is unchanged)")
                return
            entries = [e for e in change(entries) if entry_alive(e) is not False]
            sibling("_common").write_json_atomic(path, {"entries": entries})
    except (OSError, TimeoutError) as error:
        print(f"~ WARN LOCK_REGISTRY {path.name}: {type(error).__name__}: {error}; the lock itself is unchanged")


def register(settings, base, slot, owner):
    project = project_name(settings, base)
    entry = {"project": project, "slot": slot.name, "class": owner.get("class"), "pid": owner.get("pid"),
             "started": owner.get("started"), "purpose": owner.get("purpose"), "host": owner.get("host"),
             "taken": owner.get("taken"), "lock_dir": str(slot.parent)}
    update_registry(settings, base, lambda entries: [e for e in entries if (e.get("project"), e.get("slot"))
                                                     != (project, slot.name)] + [entry])


def unregister(settings, base, slot_name):
    project = project_name(settings, base)
    update_registry(settings, base, lambda entries: [e for e in entries if (e.get("project"), e.get("slot"))
                                                     != (project, slot_name)])


def other_perf(settings, base):
    """Live PERF entries of other projects on this host (a PERF acquire warns about them)."""
    path = registry_path(settings, base)
    entries = read_registry(path)[0] if path is not None else None
    project = project_name(settings, base)
    return [e for e in entries or [] if e.get("project") != project and e.get("class") == "PERF"
            and entry_alive(e) is True]


def registry_lines(settings, base):
    """(lines, exit code) for dwlock.py registry."""
    path = registry_path(settings, base)
    if path is None:
        return ["~ NOT_AVAILABLE runtime.locks.registry unset: the locks of other projects are not visible",
                "LOCK_REGISTRY: NOT_SET"], 0
    entries, why = read_registry(path)
    if entries is None:
        return [f"LOCK_REGISTRY: INVALID {why}"], 2
    lines = []
    for e in entries:
        state = {True: "alive", False: "dead", None: "other-host"}[entry_alive(e)]
        lines.append(f"REGISTERED {e.get('project')} {e.get('slot')} class={e.get('class')} pid={e.get('pid')} {state} "
                     f"host={e.get('host')} since={e.get('taken')} purpose={e.get('purpose')}")
    projects = {e.get("project") for e in entries}
    return lines + [f"LOCK_REGISTRY: entries={len(entries)} projects={len(projects)}"], 0


def warn_old(holders, settings, now=None):
    now = now or time.time()
    for name, owner in holders.items():
        taken = owner.get("taken_epoch")
        if isinstance(taken, (int, float)) and now - taken > settings["locks"]["stale_min"] * 60:
            print(f"~ WARN LOCK_OLD {name}: held {int((now - taken) // 60)} min by live pid={owner.get('pid')} "
                  f"({owner.get('purpose')}); not reclaimed while the owner lives")


def precheck(settings, base, probe=None):
    """Warning lines for low disk or memory (never blocks). probe: (free disk GB, free memory GB or None) for tests."""
    locks = settings["locks"]
    if probe is None:
        disk = shutil.disk_usage(str(lock_dir(settings, base).parent if lock_dir(settings, base) else base)).free / 1e9
        probe = (disk, free_memory_gb())
    disk, mem = probe
    lines = []
    if disk < locks["min_free_disk_gb"]:
        lines.append(f"~ WARN LOW_RESOURCES disk free {disk:.1f} GB < {locks['min_free_disk_gb']} GB: run a small "
                     "trial first")
    if mem is None:
        lines.append("~ NOT_AVAILABLE free memory cannot be read here")
    elif mem < locks["min_free_mem_gb"]:
        lines.append(f"~ WARN LOW_RESOURCES memory free {mem:.1f} GB < {locks['min_free_mem_gb']} GB: run a small "
                     "trial first")
    return lines


def free_memory_gb():
    ps = rt._psutil()
    if ps is not None:
        return ps.virtual_memory().available / 1e9
    if os.name == "nt":
        import ctypes  # noqa: PLC0415

        class Status(ctypes.Structure):
            _fields_ = [("dwLength", ctypes.c_ulong), ("dwMemoryLoad", ctypes.c_ulong),
                        ("ullTotalPhys", ctypes.c_ulonglong), ("ullAvailPhys", ctypes.c_ulonglong),
                        ("ullTotalPageFile", ctypes.c_ulonglong), ("ullAvailPageFile", ctypes.c_ulonglong),
                        ("ullTotalVirtual", ctypes.c_ulonglong), ("ullAvailVirtual", ctypes.c_ulonglong),
                        ("ullAvailExtendedVirtual", ctypes.c_ulonglong)]
        status = Status()
        status.dwLength = ctypes.sizeof(Status)
        if ctypes.windll.kernel32.GlobalMemoryStatusEx(ctypes.byref(status)):
            return status.ullAvailPhys / 1e9
        return None
    try:
        for line in pathlib.Path("/proc/meminfo").read_text().splitlines():
            if line.startswith("MemAvailable:"):
                return int(line.split()[1]) * 1024 / 1e9
    except (OSError, ValueError, IndexError):
        pass
    return None


ACQUIRE_GUARD = "_acquire"  # B9b: <lock dir>/_acquire.guard (not *.lock, so never taken for a slot)


def slot_class(name, owner):
    """The class of a slot file: its owner's "class", else read from the name (an owner still being written)."""
    return owner.get("class") or ("PERF" if name == "perf.lock" else "FUNC")


def conflicts(folder, cls, mine):
    """B9b second check, after our slot file exists: the other slot files that clash with `cls` (a PERF slot clashes
    with every other slot, a FUNC slot with perf.lock). Existence only, nothing reclaimed: a file a starting peer has
    just made counts even before its owner is written."""
    out = []
    for path in sorted(folder.glob("*.lock")):
        if path.name != mine and (cls == "PERF" or slot_class(path.name, read_owner(path)) == "PERF"):
            out.append(path.name)
    return out


def try_acquire(settings, base, cls, purpose, pid):
    """(slot path, None) or (None, held slot names).
    B9b (review P1-2): the look at the held slots and the making of our slot file are one step under a short guard
    file (<lock dir>/_acquire.guard, O_EXCL, 5 s wait, stale after 30 s), so a PERF and a FUNC started at the same
    moment can no longer both pass the look. After our file exists the folder is read once more; a clash withdraws our
    file and returns busy (the caller's --wait retries)."""
    folder = lock_dir(settings, base)
    folder.mkdir(parents=True, exist_ok=True)
    try:
        with RegistryGuard(folder / ACQUIRE_GUARD):
            slot, busy = _try_acquire_locked(settings, base, cls, purpose, pid, folder)
    except TimeoutError:
        return None, [f"{ACQUIRE_GUARD}.guard"]
    if slot is not None:
        register(settings, base, slot, read_owner(slot))
    return slot, busy


def _try_acquire_locked(settings, base, cls, purpose, pid, folder):
    holders = held(settings, base)
    perf_held = [n for n, o in holders.items() if o.get("class") == "PERF"]
    func_held = [n for n, o in holders.items() if o.get("class") == "FUNC"]
    if cls == "PERF":
        if perf_held or func_held:
            return None, perf_held + func_held
        names = ["perf.lock"]
    else:
        if perf_held:
            return None, perf_held
        names = [f"func-{n}.lock" for n in range(1, func_limit(settings["locks"]) + 1)]
    for name in names:
        path = folder / name
        try:
            fd = os.open(str(path), os.O_CREAT | os.O_EXCL | os.O_WRONLY)
        except FileExistsError:
            continue
        legacy = None
        if cls == "PERF" and settings["locks"]["legacy_mkdir"]:
            legacy_path = rt.at(base, settings["locks"]["legacy_mkdir"][0])
            try:
                os.mkdir(str(legacy_path))
                legacy = str(legacy_path)
            except OSError:  # appeared just now: give the slot back
                os.close(fd)
                path.unlink()
                return None, [f"legacy:{legacy_path.name}"]
        owner = {"pid": pid, "name": process_name(pid), "started": rt.process_created(pid), "purpose": purpose,
                 "class": cls, "taken": datetime.datetime.now().astimezone().isoformat(timespec="seconds"),
                 "taken_epoch": time.time(), "host": socket.gethostname(), "legacy_created": legacy}
        with os.fdopen(fd, "w", encoding="utf-8", newline="\n") as fh:
            fh.write(json.dumps(owner, ensure_ascii=False) + "\n")
        clash = conflicts(folder, cls, name)
        if clash:
            withdraw(path, legacy)
            return None, clash
        return path, None
    return None, func_held


def withdraw(path, legacy):
    """Give back a slot file made a moment ago (and the legacy folder made with it)."""
    try:
        path.unlink()
    except OSError:
        pass
    if legacy:
        try:
            os.rmdir(legacy)
        except OSError:
            pass


def acquire(settings, base, cls, purpose, pid, wait=0.0, poll=1.0):
    """Take a slot (waiting up to `wait` seconds); prints the precheck warnings and the result line."""
    for line in precheck(settings, base):
        print(line)
    if cls == "PERF":
        for e in other_perf(settings, base):
            print(f"~ WARN LOCK_OTHER_PROJECT {e.get('project')} holds {e.get('slot')} (PERF, pid={e.get('pid')}, "
                  f"{e.get('purpose')}): a measurement now may be disturbed")
    deadline = time.monotonic() + max(0.0, wait)
    while True:
        slot, busy = try_acquire(settings, base, cls, purpose, pid)
        if slot is not None:
            print(f"LOCK: ACQUIRED {slot.name} class={cls} pid={pid}")
            return slot
        if time.monotonic() >= deadline:
            warn_old({n: o for n, o in held(settings, base).items()}, settings)
            print(f"LOCK: BUSY class={cls} held={','.join(busy) or 'unknown'}")
            return None
        time.sleep(poll)  # waiting on a lock file: there is no event to wait on


def release(settings, base, slot_name, pid=None):
    path = lock_dir(settings, base) / pathlib.Path(slot_name).name
    if not path.exists():
        print(f"LOCK: NOT_HELD {path.name}")
        return 0
    owner = read_owner(path)
    if pid is not None and owner.get("pid") != pid and rt.owner_alive(owner.get("pid"), owner.get("started")):
        print(f"LOCK: REFUSED {path.name}: held by live pid={owner.get('pid')}, not {pid}")
        return 2
    path.unlink()
    if owner.get("legacy_created"):
        try:
            os.rmdir(owner["legacy_created"])
        except OSError:
            pass
    unregister(settings, base, path.name)
    print(f"LOCK: RELEASED {path.name}")
    return 0


def run_parallel(commands, limit, cwd=None):
    """N18: run each (name, argv) in its own subprocess, at most `limit` at once (FUNC); returns
    [(name, returncode, stdout)] sorted by name, the same list whatever the limit."""
    import concurrent.futures  # noqa: PLC0415

    def one(item):
        name, argv = item
        done = subprocess.run(argv, capture_output=True, encoding="utf-8", errors="replace", cwd=cwd,
                              stdin=subprocess.DEVNULL)
        return name, done.returncode, done.stdout + done.stderr

    with concurrent.futures.ThreadPoolExecutor(max_workers=max(1, int(limit))) as pool:
        results = list(pool.map(one, commands))
    return sorted(results, key=lambda r: r[0])


def merge_group_output(results):
    """run_groups.py --parallel: one text as a sequential run prints it (group output in name order, then all FAIL
    lines, then one summary line with the sums)."""
    import re  # noqa: PLC0415
    body, fails, passed, total, skipped, code = [], [], 0, 0, 0, 0
    summary = re.compile(r"^groups: (\d+)/(\d+) passed; skipped=(\d+)$")
    for _, returncode, out in results:
        found, in_fails = None, False
        for line in out.splitlines():
            hit = summary.match(line)
            if hit:
                found = hit
            elif in_fails or line.startswith("FAIL "):
                in_fails = True  # a failure text may run over several lines; they all follow its FAIL line
                fails.append(line)
            else:
                body.append(line)
        if found is None:
            fails.append(f"FAIL group run died (exit {returncode}): {out.strip().splitlines()[-1:]}")
            total += 1
            code = 1
            continue
        passed, total, skipped = passed + int(found[1]), total + int(found[2]), skipped + int(found[3])
        code = code or (1 if returncode else 0)
    lines = body + fails + [f"groups: {passed}/{total} passed; skipped={skipped}"]
    return "\n".join(lines), (1 if passed < total or code else 0)


def wsl_bash_warning(command, system_root=None, first_dirs=None, windows=None):
    """4.0.0 B8g (cld report): the `~ WARN WSL_BASH` line for a `run` COMMAND that starts the WSL launcher, else None.
    On Windows a bare `bash` / `bash.exe` is found by CreateProcess, which looks in the folder of the running program
    and the current folder first and then in System32 (before PATH), so Git Bash on PATH does not win: when System32
    holds bash.exe (WSL), that one runs, in Linux, and finds no Windows Python. A note only, never a stop."""
    windows = os.name == "nt" if windows is None else windows
    if not windows or not command:
        return None
    word = str(command[0])
    if os.path.basename(word) != word or word.lower() not in ("bash", "bash.exe"):
        return None
    root = os.environ.get("SystemRoot") if system_root is None else system_root
    if not root:
        return None
    if first_dirs is None:
        first_dirs = [os.path.dirname(sys.executable), os.getcwd()]
    if any(os.path.isfile(os.path.join(folder, "bash.exe")) for folder in first_dirs):
        return None
    launcher = os.path.join(root, "System32", "bash.exe")
    if not os.path.isfile(launcher):
        return None
    return (f"~ WARN WSL_BASH `{word}` starts {launcher}, the WSL launcher: the command runs in Linux and does not "
            "find the Windows Python; give the full path of Git Bash (<Git folder>\\bin\\bash.exe) instead")


def no_pid_note(given, pid):
    """B9b (review P2-7): acquire without --pid records the parent process, often a one-shot shell that exits at once."""
    if given:
        return None
    return (f"~ WARN LOCK_NO_PID: no --pid, so the owner is the parent process (pid={pid}); when that is a shell that "
            "exits after this command, the next look reclaims the slot. Pass --pid of a process that lives until "
            "release, or use `dwlock.py run`")


def main(argv=None):
    sys.stdout.reconfigure(encoding="utf-8")
    argv = list(sys.argv[1:] if argv is None else argv)
    command = []
    if "--" in argv:
        cut = argv.index("--")
        argv, command = argv[:cut], argv[cut + 1:]
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("action", choices=("run", "acquire", "release", "status", "precheck", "registry"))
    ap.add_argument("--class", dest="cls", choices=CLASSES, default="FUNC")
    ap.add_argument("--purpose", default="")
    ap.add_argument("--pid", type=int, help="owner PID for acquire: a process that lives until release "
                    "(default: the parent process, with a WARN)")
    ap.add_argument("--slot", help="release: the slot name printed by acquire")
    ap.add_argument("--wait", type=float, default=0.0, help="seconds to wait for a slot (default 0: answer BUSY)")
    ap.add_argument("--config", help="director_work.json (runtime.locks)")
    a = ap.parse_args(argv)
    try:
        settings, base = rt.load_runtime(a.config)
    except ValueError as error:
        print(f"LOCK: INVALID {error}")
        return 2
    if a.action == "precheck":
        lines = precheck(settings, base)
        for line in lines:
            print(line)
        print(f"PRECHECK: {'WARN' if any('LOW_RESOURCES' in x for x in lines) else 'OK'} "
              f"func_max_parallel={func_limit(settings['locks'])}")
        return 0
    if a.action == "status":
        holders = held(settings, base)
        warn_old(holders, settings)
        for name, owner in holders.items():
            print(f"HELD {name} class={owner.get('class')} pid={owner.get('pid')} name={owner.get('name')} "
                  f"since={owner.get('taken')} purpose={owner.get('purpose')}")
        print(f"LOCKS: held={len(holders)} func_max_parallel={func_limit(settings['locks'])}")
        if registry_path(settings, base) is not None:
            print(registry_lines(settings, base)[0][-1])
        return 0
    if a.action == "registry":
        lines, code = registry_lines(settings, base)
        for line in lines:
            print(line)
        return code
    if a.action == "release":
        if not a.slot:
            print("LOCK: INVALID release needs --slot")
            return 2
        return release(settings, base, a.slot, a.pid)
    if not a.purpose.strip():
        print("LOCK: INVALID give --purpose (it is shown to whoever finds the lock)")
        return 2
    if a.action == "acquire":
        pid = a.pid if a.pid else os.getppid()
        note = no_pid_note(a.pid, pid)
        if note:
            print(note)
        return 0 if acquire(settings, base, a.cls, a.purpose, pid, a.wait) else 3
    if not command:
        print("LOCK: INVALID run needs -- COMMAND ...")
        return 2
    note = wsl_bash_warning(command)
    if note:
        print(note)
    slot = acquire(settings, base, a.cls, a.purpose, os.getpid(), a.wait)
    if slot is None:
        return 3
    try:
        sys.stdout.flush()
        return subprocess.call(command)
    finally:
        release(settings, base, slot.name, os.getpid())


if __name__ == "__main__":
    raise SystemExit(main())

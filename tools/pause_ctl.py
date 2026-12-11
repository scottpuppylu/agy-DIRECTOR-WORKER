"""Pause switch for every session's tool calls, and a CPU report of a process tree after a stop.

  python -I -X utf8 pause_ctl.py on --director DIR --reason TEXT [--by NAME]   write DIR/PAUSE, log "PAUSE on" in DIR/DIRECTOR_LOG.md
  python -I -X utf8 pause_ctl.py off --director DIR [--by NAME]                remove DIR/PAUSE, log "PAUSE off"
  python -I -X utf8 pause_ctl.py status --director DIR                         print "PAUSE: on|off ..."; exit 0
  python -I -X utf8 pause_ctl.py procs (--root PID ... | --pids-file F) [--sample 3] [--busy 0.05]

--flag FILE uses FILE instead of DIR/PAUSE (on / off / status then log only when --director is given too).

While the flag file exists, hook_guard.py --pause-flag FILE denies every tool call but those the rules file's "pause"
section lets through: reading, reporting, progress files, the pause status. The flag stops new actions only: a program
already running keeps running. Stop it by PID, the whole tree (docs/02), then run procs to see what is left.

procs lists the given PIDs and all their descendants, reads CPU time twice at least --sample seconds apart, and prints
  STOPPED    the given PIDs that no longer exist
  REMAINING  the tree's live processes, most CPU in the sample first: PID, PPID, CPU seconds, name, command line
  PROCS: stopped=n remaining=m busy=k    (busy: CPU over BUSY of one core in the sample)
and exits 1 when any process remains. It never ends a process. Windows reads Win32_Process through PowerShell; Linux
reads /proc. A PID the system reused for a new program after the stop shows as remaining: check its command line.

4.0.0 (N1), whole-tree stop and safe restart:
  pause_ctl.py stop (--root PID ... | --pause) [--config CFG] [--pid-file F] [--match REGEX] [--log F]
  pause_ctl.py restart [--config CFG] [-- COMMAND ...]
  pause_ctl.py hook pre-tool (--director DIR | --flag F) [--hook-format exit2|json]
stop ends only this project's processes. The rule: a root PID is the project's when the PID file
(runtime.stop_tree.pid_file) lists it or its command line matches a signature in runtime.stop_tree.match / --match;
any other root prints NOT_OURS and is left alone. The root and all its descendants end (psutil when installed, else
taskkill /T /F on Windows, else SIGKILL per process); then the process table is read again, every 0.2 s until every
member is gone or --settle seconds (default 10) have passed (4.0.0 B8g: a kill does not wait for the process to leave
the table, and on a busy machine that takes a moment), and every member still there prints REMAINING. One timestamped line goes to the stop log (runtime.stop_tree.log). Last line
`STOP: DONE|REMAINING stopped=n remaining=n refused=n`; exit 0 all gone, 1 some remain, 2 bad input.
restart first looks for work in flight: DISPATCH lines with no DONE line (runtime.restart.dispatch_log), lock files
(runtime.restart.inflight_globs) and recent typing (runtime.restart.typing_file, a file the platform touches while
the user types; unset prints `~ NOT_AVAILABLE typing`). Any of them: `NOTICE: restart deferred ...`,
`RESTART: DEFERRED n`, exit 1. Otherwise it starts COMMAND in its own process group and adds its PID to the PID file.
hook pre-tool is the platform-neutral pause hook: while the flag exists every call but reading tools and
`pause_ctl.py status|procs|stop` is blocked (exit 2 and the reason on stderr, or a JSON decision).
4.0.0 B9a: the shell line is split into simple commands (; && || | & newline $(...), and those a wrapper such as
bash -c runs) and passes only when every one of them is `[python [-I -u -B -E -s -S -X opt]] .../pause_ctl.py
status|procs|stop ...`; words after # stay in their command, so a comment cannot carry the allowed words. A line with
a > redirect, a line that cannot be split into commands, and a non-shell call that only mentions the words are
blocked. WebFetch and WebSearch read, so they pass like Read.
"""
import argparse
import datetime
import json
import os
import pathlib
import re
import subprocess
import sys
import time


def dw_common():
    """tools/_common.py loaded by path (the tools run under python -I): atomic writes (4.0.0 N6)."""
    import importlib.util  # noqa: PLC0415
    import pathlib as _pathlib  # noqa: PLC0415
    spec = importlib.util.spec_from_file_location("dw_common", _pathlib.Path(__file__).with_name("_common.py"))
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module

LINE = re.compile(r"^PAUSE by (?P<by>.+?) at (?P<at>\S+): (?P<reason>.*)$")


def flag_paths(a):
    """(flag file, log file or None) from --flag / --director."""
    director = pathlib.Path(a.director) if a.director else None
    if a.flag:
        flag = pathlib.Path(a.flag)
    elif director:
        flag = director / "PAUSE"
    else:
        sys.exit("pause_ctl: give --director DIR or --flag FILE")
    return flag, (director / "DIRECTOR_LOG.md" if director else None)


def clean(text):
    """One line with no <...> (a hook message never shows a placeholder)."""
    return re.sub(r"\s+", " ", text).replace("<", "(").replace(">", ")").strip()


def now():
    return datetime.datetime.now().astimezone().isoformat(timespec="seconds")


def read_flag(flag):
    """(by, at, reason) of a flag file; fields it cannot read are "unknown"."""
    try:
        first = flag.read_text(encoding="utf-8", errors="replace").splitlines()[0]
    except (OSError, IndexError):
        first = ""
    found = LINE.match(first)
    return (found["by"], found["at"], found["reason"]) if found else ("unknown", "unknown", clean(first) or "unknown")


def log(path, text):
    if path is None:
        return
    with open(path, "a", encoding="utf-8", newline="\n") as f:
        f.write(text + "\n")


# The process table on Windows, as JSON in plain ASCII: every other character is written \uXXXX by PowerShell itself.
# PowerShell writes in the console code page (950 on a Traditional Chinese system), where a character such as 功 ends
# in the byte of a backslash: read as UTF-8 that left a stray backslash in the JSON (an invalid escape) and the whole
# table failed whenever any running process had such a character in its command line (5.0.0 B0). Setting
# [Console]::OutputEncoding instead would change the code page of the console this runs in, for every program in it.
SNAPSHOT_PS = (r"Get-CimInstance Win32_Process | ForEach-Object { [pscustomobject]@{p=[int]$_.ProcessId;"
               r"q=[int]$_.ParentProcessId;t=[double]($_.KernelModeTime+$_.UserModeTime)/1e7;n=$_.Name;c=$_.CommandLine} }"
               r" | ConvertTo-Json -Compress"
               r" | ForEach-Object { [regex]::Replace($_, '[^\x00-\x7f]', { param($m) '\u{0:x4}' -f [int][char]$m.Value }) }")


def snapshot():
    """{pid: (ppid, cpu seconds, name, command line)} of every process now."""
    if os.name == "nt":
        done = subprocess.run(["powershell", "-NoProfile", "-NonInteractive", "-Command", SNAPSHOT_PS],
                              capture_output=True, encoding="utf-8", errors="replace", timeout=120)
        rows = json.loads(done.stdout or "[]")
        rows = rows if isinstance(rows, list) else [rows]
        return {r["p"]: (r["q"], r["t"], r["n"] or "", r["c"] or "") for r in rows}
    return proc_table("/proc", os.sysconf("SC_CLK_TCK"))


def proc_table(root, tick):
    """snapshot() on Linux, read from a /proc-like folder. A zombie (state Z: ended, waiting for its parent to collect
    it) or a dead entry (X) runs nothing any more, so it is left out: it counts as stopped, not remaining (4.0.0 B8g)."""
    out = {}
    for entry in pathlib.Path(root).iterdir():
        if not entry.name.isdigit():
            continue
        try:
            stat = (entry / "stat").read_text()
            command = (entry / "cmdline").read_bytes().replace(b"\0", b" ").decode(errors="replace").strip()
        except OSError:
            continue
        name, fields = stat[stat.index("(") + 1:stat.rindex(")")], stat[stat.rindex(")") + 2:].split()
        if fields[0] in ("Z", "X", "x"):
            continue
        out[int(entry.name)] = (int(fields[1]), (int(fields[11]) + int(fields[12])) / tick, name, command)
    return out


def tree(roots, procs):
    """The roots and all their descendants that are in procs."""
    found, todo = set(), [p for p in roots if p in procs]
    while todo:
        pid = todo.pop()
        if pid in found:
            continue
        found.add(pid)
        todo += [c for c, row in procs.items() if row[0] == pid and c != pid]
    return found


def cmd_procs(a):
    roots = list(a.root)
    if a.pids_file:
        for line in pathlib.Path(a.pids_file).read_text(encoding="utf-8").splitlines():
            word = line.split("#", 1)[0].strip()
            if word:
                if not word.isdigit():
                    sys.exit(f"pause_ctl: {a.pids_file}: not a PID: {word!r}")
                roots.append(int(word))
    if not roots:
        sys.exit("pause_ctl procs: give --root PID or --pids-file F")
    before, start = snapshot(), time.monotonic()
    time.sleep(a.sample)
    after = snapshot()
    elapsed = time.monotonic() - start  # reading the table takes time too (about a second through PowerShell)
    # a child started during the sample counts too; a PID whose parent changed is still in the tree it was in
    live = tree(roots, after) | {p for p in tree(roots, before) if p in after}
    stopped = sorted(p for p in set(roots) if p not in after)
    delta = {p: max(0.0, after[p][1] - before[p][1]) if p in before else after[p][1] for p in live}
    remaining = sorted(live, key=lambda p: (-delta[p], p))
    busy = [p for p in remaining if delta[p] > a.busy * elapsed]
    print("STOPPED")
    for pid in stopped:
        print(f"  {pid}")
    print(f"REMAINING (CPU seconds over {elapsed:.1f} s, most first)")
    for pid in remaining:
        ppid, _, name, command = after[pid]
        print(f"  {pid:>7} {ppid:>7} {delta[pid]:8.2f}  {name}  {clean(command)[:80]}")
    print(f"PROCS: stopped={len(stopped)} remaining={len(remaining)} busy={len(busy)}")
    return 1 if remaining else 0


# ---- 4.0.0 N1: whole-tree stop, safe restart, pre-tool hook ----

READ_TOOLS = ("Read", "Glob", "Grep", "LS", "NotebookRead", "TodoRead", "read_file", "list_dir", "grep_search",
              "file_search", "view", "search", "WebFetch", "WebSearch")
PAUSE_ACTIONS = ("status", "procs", "stop")
PYTHON_NAME = re.compile(r"py|python[0-9.]*")
PYTHON_FLAG = re.compile(r"-[IuBEsSOq]+")


def pause_command(name, rest):
    """True when one simple command runs pause_ctl.py status, procs or stop (directly or through python)."""
    words = list(rest)
    if PYTHON_NAME.fullmatch(name):
        while words and (PYTHON_FLAG.fullmatch(words[0]) or words[0] == "-X"):
            words = words[2:] if words[0] == "-X" else words[1:]
        if not words or re.split(r"[\\/]", words[0])[-1].lower() != "pause_ctl.py":
            return False
        words = words[1:]
    elif name != "pause_ctl.py":
        return False
    return bool(words) and words[0].lower() in PAUSE_ACTIONS


def pause_allowed(call):
    """4.0.0 B9a (cld P1-3): a shell call passes the pause only when every simple command of its line is pause_ctl.py
    status / procs / stop. Split with hook_guard's parser (loaded by path); a redirect, a background run, a line
    with no command or a call with no command field is blocked."""
    data = call.get("tool_input") if isinstance(call.get("tool_input"), dict) else {}
    command = next((data[k] for k in ("command", "cmd", "script") if isinstance(data.get(k), str)), None)
    if not command or not command.strip() or data.get("run_in_background"):
        return False
    import importlib.util  # noqa: PLC0415
    spec = importlib.util.spec_from_file_location("dw_hook_guard", pathlib.Path(__file__).with_name("hook_guard.py"))
    guard = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(guard)
    shell = "powershell" if call.get("tool_name") == "PowerShell" else "bash"
    if guard.has_redirect(command, shell):
        return False
    commands = list(guard.simple_commands(guard.FD_DUP.sub(" ", command), shell))
    return bool(commands) and all(pause_command(n, r) for n, r in commands)


def runtime():
    """The shared runtime helpers (tools/_runtime.py), loaded by path (python -I)."""
    import importlib.util  # noqa: PLC0415
    spec = importlib.util.spec_from_file_location("dw_runtime", pathlib.Path(__file__).with_name("_runtime.py"))
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def read_pids(path):
    """PIDs listed in a file (one per line, # comments); a missing file is an empty list."""
    if path is None or not pathlib.Path(path).is_file():
        return []
    out = []
    for line in pathlib.Path(path).read_text(encoding="utf-8").splitlines():
        word = line.split("#", 1)[0].strip()
        if word.isdigit():
            out.append(int(word))
    return out


def ours(pid, procs, listed, patterns):
    """The ownership rule: a PID is this project's when the project's PID file lists it, or when its command line
    matches one of the configured signatures (runtime.stop_tree.match). Descendants of an own PID are stopped with it."""
    if pid in listed:
        return True
    command = procs.get(pid, (0, 0, "", ""))[3]
    return any(re.search(p, command) for p in patterns)


def started_before(created, since):
    """True when a process started at `created` (Unix seconds, from _runtime.process_created) can be one the process
    table read at `since` showed. 4.0.0 B9e: a PID whose process ended is soon given to another process; one that
    started after the table was read is not ours, whatever its PID. since=None: no check (callers without a time)."""
    return created is not None and (since is None or created <= since + 0.01)


def nt_handles(members, since):
    """{pid: handle} for the members that are still the processes the table showed, opened before anything is ended:
    while a handle is open Windows does not give its PID to another process (4.0.0 B9e)."""
    import ctypes  # noqa: PLC0415
    from ctypes import wintypes  # noqa: PLC0415
    kernel = ctypes.WinDLL("kernel32", use_last_error=True)
    kernel.OpenProcess.restype = wintypes.HANDLE
    rt, handles = runtime(), {}
    for member in members:
        handle = kernel.OpenProcess(0x1001, False, int(member))  # PROCESS_TERMINATE | PROCESS_QUERY_LIMITED_INFORMATION
        if not handle:
            continue
        times = [wintypes.FILETIME() for _ in range(4)]
        created = (rt.filetime_seconds(times[0].dwHighDateTime, times[0].dwLowDateTime)
                   if kernel.GetProcessTimes(handle, *[ctypes.byref(t) for t in times]) else None)
        if started_before(created, since):
            handles[member] = handle
        else:
            kernel.CloseHandle(handle)
    return kernel, handles


def kill_tree(pid, members, since=None):
    """End pid and every member of its tree (children first). psutil when installed, else taskkill /T /F on Windows,
    else SIGKILL per process (the process group first when pid leads one).
    4.0.0 B9e: never by a bare PID that may have been reused. Ending every member again by PID after the tree kill hit
    PIDs Windows had already given to other processes (another lane's git ended with exit code 1, no output). Each
    member is taken only if it started before `since` (when the process table was read), and on Windows through a
    handle opened first and held until the end, so its PID cannot be reused in between."""
    try:
        import psutil  # noqa: PLC0415
    except ImportError:
        psutil = None
    if psutil is not None:
        for member in sorted(members, key=lambda p: p != pid):
            try:
                process = psutil.Process(member)  # kill() re-checks that the PID still is this process
                if started_before(process.create_time(), since):
                    process.kill()
            except Exception:  # noqa: BLE001 - already gone
                pass
        return
    if os.name == "nt":
        kernel, handles = nt_handles(members, since)
        try:
            if pid in handles:  # the root still is the table's process and its PID is held: /T ends its whole tree
                subprocess.run(["taskkill", "/PID", str(pid), "/T", "/F"], capture_output=True)
            for handle in handles.values():  # a child whose parent already ended is not in taskkill's tree
                kernel.TerminateProcess(handle, 1)
        finally:
            for handle in handles.values():
                kernel.CloseHandle(handle)
        return
    import signal  # noqa: PLC0415
    rt = runtime()
    try:
        if os.getpgid(pid) == pid and started_before(rt.process_created(pid), since):
            os.killpg(pid, signal.SIGKILL)
    except OSError:
        pass
    for member in members:
        try:
            if started_before(rt.process_created(member), since):
                os.kill(member, signal.SIGKILL)
        except OSError:
            pass


def wait_gone(pids, limit, snap=None, before=None, step=0.2):
    """(process table, members still there) after reading the table until none of pids is in it, at most limit
    seconds (4.0.0 B8g). TerminateProcess / taskkill / SIGKILL return before the process has left the table; a fixed
    pause was too short on a busy machine. With before, a PID now held by another parent is a reused PID, not ours."""
    snap = snap or snapshot
    deadline = time.monotonic() + limit
    while True:
        table = snap()
        left = [m for m in pids if m in table and (before is None or table[m][0] == before[m][0])]
        if not left or time.monotonic() >= deadline:
            return table, left
        time.sleep(step)


def reap(children):
    """Collect our own ended children so they do not stay behind as zombies. POSIX only: Windows has no zombies and
    nothing changes there."""
    if os.name == "nt":
        return
    for pid in children:
        try:
            os.waitpid(pid, os.WNOHANG)
        except OSError:  # not our child, or already collected
            pass


def cmd_stop(a):
    rt = runtime()
    try:
        settings, base = rt.load_runtime(a.config)
    except ValueError as error:
        print(f"STOP: INVALID {error}")
        return 2
    conf = settings["stop_tree"]
    pid_file = pathlib.Path(a.pid_file) if a.pid_file else rt.at(base, conf["pid_file"])
    log_path = pathlib.Path(a.log) if a.log else rt.at(base, conf["log"])
    listed = read_pids(pid_file)
    roots = list(a.root) + (listed if a.pause else [])
    if not roots:
        print("STOP: INVALID give --root PID or --pause (the PIDs in the project's PID file)")
        return 2
    before = snapshot()
    read_at = time.time()  # every process the table shows started before this; a PID reused later did not (B9e)
    patterns = list(conf["match"]) + list(a.match)
    own, refused = [], []
    for pid in dict.fromkeys(roots):
        if pid == os.getpid():
            refused.append((pid, "this stop command itself"))
        elif pid not in before:
            continue
        elif ours(pid, before, listed, patterns):
            own.append(pid)
        else:
            refused.append((pid, "not this project's (not in the PID file, no command-line signature)"))
    members = {pid: sorted(tree([pid], before)) for pid in own}
    for pid in own:
        kill_tree(pid, [m for m in members[pid] if m != os.getpid()], read_at)
    everyone = [m for pid in own for m in members[pid] if m != os.getpid()]  # never waits for itself
    children = [m for m in everyone if before[m][0] == os.getpid()]

    def table():
        reap(children)
        return snapshot()

    after = wait_gone(everyone, a.settle, table, before)[0]
    gone = sorted(m for pid in own for m in members[pid] if m not in after)
    left = sorted(m for pid in own for m in members[pid]
                  if m in after and after[m][0] == before[m][0])  # same parent: the same process, not a reused PID
    for pid, why in refused:
        print(f"NOT_OURS {pid}: {why}; not stopped")
    for pid in gone:
        print(f"STOPPED {pid} {clean(before[pid][2])}")
    for pid in left:
        print(f"REMAINING {pid} {clean(after[pid][2])} {clean(after[pid][3])[:80]}")
    stamp = now()
    line = (f"{stamp} STOP roots={','.join(map(str, own)) or '-'} stopped={len(gone)} remaining={len(left)} "
            f"refused={len(refused)} pids={','.join(map(str, gone)) or '-'} left={','.join(map(str, left)) or '-'}")
    if log_path is not None:
        log_path.parent.mkdir(parents=True, exist_ok=True)
        log(log_path, line)
    print(f"STOP: {'DONE' if not left else 'REMAINING'} stopped={len(gone)} remaining={len(left)} "
          f"refused={len(refused)} at={stamp} log={log_path.name if log_path else '-'}")
    return 1 if left else 0


def inflight(settings, base, now_stamp=None):
    """Reasons a restart must wait: open dispatch records, lock files, live run-lock slots, recent typing."""
    rt = runtime()
    conf, reasons = settings["restart"], []
    log_file = rt.at(base, conf["dispatch_log"]) if conf.get("dispatch_log") else None
    if log_file is not None and log_file.is_file():
        text = log_file.read_text(encoding="utf-8-sig")
        sent = re.findall(r"^(?:[^|`]*\|[ \t]*)?DISPATCH[ \t]+([^\s|`]+?)(?:\.md)?[ \t]", text, re.M)
        closed = set(re.findall(r"^(?:[^|`]*\|[ \t]*)?DONE[ \t]+([^\s|`]+?)(?:\.md)?(?=[\s|]|$)", text, re.M))
        still = [wo for wo in dict.fromkeys(sent) if wo not in closed]
        if still:
            reasons.append(f"dispatched work not DONE: {', '.join(still)}")
    for pattern in conf["inflight_globs"]:
        for path in sorted(base.glob(pattern)):
            reasons.append(f"lock file {path.name}")
    typing = rt.at(base, conf["typing_file"]) if conf.get("typing_file") else None
    if typing is None:
        print("~ NOT_AVAILABLE typing: this platform gives no typing signal (runtime.restart.typing_file unset)")
    elif typing.is_file():
        age = (now_stamp or time.time()) - typing.stat().st_mtime
        if age < conf["typing_window_s"]:
            reasons.append(f"the user typed {int(age)} s ago")
    return reasons


def cmd_restart(a):
    rt = runtime()
    try:
        settings, base = rt.load_runtime(a.config)
    except ValueError as error:
        print(f"RESTART: INVALID {error}")
        return 2
    reasons = inflight(settings, base)
    if reasons:
        print("NOTICE: restart deferred; in-flight work or input: " + "; ".join(reasons))
        print(f"RESTART: DEFERRED {len(reasons)}")
        return 1
    if not a.command:
        print("RESTART: OK nothing in flight (no command given; nothing started)")
        return 0
    flags = {"creationflags": 0x00000200} if os.name == "nt" else {"start_new_session": True}  # own group
    child = subprocess.Popen(a.command, stdin=subprocess.DEVNULL, **flags)
    pid_file = rt.at(base, settings["stop_tree"]["pid_file"])
    pid_file.parent.mkdir(parents=True, exist_ok=True)
    log(pid_file, f"{child.pid}  # restart at {now()}")
    print(f"RESTART: STARTED pid={child.pid} (added to {pid_file.name})")
    return 0


def shared_pause_verdict(call):
    """5.0.0 (KI-060, KI-061): hook_guard.pause_verdict with the shipped guard_rules.json, so this path lets through
    what hook_guard --pause-flag lets through (read-only MCP tools included). A rules file that cannot be read: False
    (the stricter list above still applies)."""
    import importlib.util  # noqa: PLC0415
    spec = importlib.util.spec_from_file_location("dw_hook_guard", pathlib.Path(__file__).with_name("hook_guard.py"))
    guard = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(guard)
    try:
        return guard.pause_verdict(call)
    except guard.RulesError:
        return False


def cmd_hook(a):
    """--hook pre-tool: while the PAUSE flag exists every write and every execution is blocked; reading tools and
    pause_ctl status / procs / stop pass, and (5.0.0 KI-060 / KI-061) whatever hook_guard --pause-flag lets through
    (hook_guard.pause_verdict: read-only MCP tools, read-only shell lines, progress files)."""
    rt = runtime()
    call = rt.read_hook_input()
    flag = pathlib.Path(a.flag) if a.flag else pathlib.Path(a.director) / "PAUSE" if a.director else None
    if flag is None:
        return rt.hook_remind("~ WARN PAUSE_HOOK no --director / --flag given; nothing is checked")
    if not flag.exists():
        return 0
    name = call.get("tool_name") if isinstance(call.get("tool_name"), str) else ""
    if name in READ_TOOLS or name in a.allow_tool:
        return 0
    if pause_allowed(call) or shared_pause_verdict(call):
        return 0
    by, at, why = read_flag(flag)
    return rt.hook_block(f"PAUSED by {by} at {at}: {why}. Every write and execution is blocked until the pause is "
                         "lifted; reading and `pause_ctl.py status|procs|stop` still work.", a.hook_format)


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    sub = ap.add_subparsers(dest="action", required=True)
    for name in ("on", "off", "status"):
        p = sub.add_parser(name)
        p.add_argument("--director", help="DIRECTOR folder: the flag is DIR/PAUSE, the log DIR/DIRECTOR_LOG.md")
        p.add_argument("--flag", help="flag file instead of DIR/PAUSE")
        if name != "status":
            p.add_argument("--by", default="Director", help="who switches it (default Director)")
        if name == "on":
            p.add_argument("--reason", required=True, help="why; shown in every blocked tool call")
    p = sub.add_parser("procs")
    p.add_argument("--root", type=int, action="append", default=[], help="a PID to check with all its descendants")
    p.add_argument("--pids-file", help="a file of PIDs, one per line (# starts a comment)")
    p.add_argument("--sample", type=float, default=3.0, help="seconds between the two CPU readings (default 3)")
    p.add_argument("--busy", type=float, default=0.05, help="share of one core that counts as busy (default 0.05)")
    p = sub.add_parser("stop", help="4.0.0: end a process tree of this project, then verify and log it")
    p.add_argument("--root", type=int, action="append", default=[], help="a PID to stop with all its descendants")
    p.add_argument("--pause", action="store_true", help="stop every PID in the project's PID file")
    p.add_argument("--pid-file", help="the project's PID file (default runtime.stop_tree.pid_file)")
    p.add_argument("--match", action="append", default=[], help="a command-line signature regex that marks a PID "
                   "as this project's (added to runtime.stop_tree.match)")
    p.add_argument("--log", help="the stop log (default runtime.stop_tree.log)")
    p.add_argument("--settle", type=float, default=10.0,
                   help="most seconds to wait for the stopped processes to leave the process table (default 10; "
                        "4.0.0 B8g: the check ends as soon as they are gone)")
    p.add_argument("--config", help="director_work.json (runtime block)")
    p = sub.add_parser("restart", help="4.0.0: start again only when nothing is in flight")
    p.add_argument("--config", help="director_work.json (runtime block)")
    p.add_argument("command", nargs=argparse.REMAINDER, help="-- COMMAND ... to start (its PID goes to the PID file)")
    p = sub.add_parser("hook", help="4.0.0: pre-tool hook, blocks writes and executions while paused")
    p.add_argument("event", choices=("pre-tool",))
    p.add_argument("--director", help="DIRECTOR folder: the flag is DIR/PAUSE")
    p.add_argument("--flag", help="flag file instead of DIR/PAUSE")
    p.add_argument("--allow-tool", action="append", default=[], help="another read-only tool name to let through")
    p.add_argument("--hook-format", choices=("exit2", "json"), default="exit2")
    a = ap.parse_args()
    sys.stdout.reconfigure(encoding="utf-8")
    if a.action == "procs":
        return cmd_procs(a)
    if a.action == "stop":
        return cmd_stop(a)
    if a.action == "restart":
        a.command = a.command[1:] if a.command[:1] == ["--"] else a.command
        return cmd_restart(a)
    if a.action == "hook":
        return cmd_hook(a)
    flag, log_path = flag_paths(a)
    if a.action == "status":
        if flag.exists():
            by, at, why = read_flag(flag)
            print(f"PAUSE: on by {by} at {at}: {why}")
        else:
            print("PAUSE: off")
        return 0
    by, stamp = clean(a.by) or "Director", now()
    if a.action == "on":
        why = clean(a.reason)
        if not why:
            sys.exit("pause_ctl on: --reason is empty")
        dw_common().write_text_atomic(flag, f"PAUSE by {by} at {stamp}: {why}\n")
        log(log_path, f"PAUSE on by={by} at={stamp} reason={why}")
        print(f"PAUSE: on by {by} at {stamp}: {why}")
        return 0
    if flag.exists():
        flag.unlink()
        log(log_path, f"PAUSE off by={by} at={stamp}")
        print(f"PAUSE: off by {by} at {stamp}")
    else:
        print("PAUSE: off (it was not on)")
    return 0


if __name__ == "__main__":
    sys.exit(main())

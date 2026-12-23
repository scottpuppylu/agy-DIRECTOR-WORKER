r"""Process trees for every variant (5.0.0 KI-237, S2): start a command so that its whole tree can be ended, write a
tree down with each process's start time, end exactly that tree, and pick the processes of one work tree.

  python -I -X utf8 proc_tree.py snapshot --root PID [--out FILE]
  python -I -X utf8 proc_tree.py end --snapshot FILE [--settle S]
  python -I -X utf8 proc_tree.py select --worktree DIR
  python -I -X utf8 proc_tree.py inflight-line --pid PID --what TEXT [--out PATH] [--done PATH]
  python -I -X utf8 proc_tree.py interrupted [--resume RESUME_STATE.md]

PID is the number the system knows. In Git Bash on Windows $$, $! and $PPID are the shell's own numbers, which Windows
does not know (5.1.0 KI-330): take the Windows number from /proc, `cat /proc/$$/winpid` (the shell itself),
`cat /proc/$PPID/winpid` (its parent) or `cat /proc/$!/winpid` (a command started with &).

Why one shared tool: the variants each had their own (cdx_rpc: start suspended, put into a job, then let it run;
dsh_stop: pick the processes of a worktree), and the base pause_ctl stop ended a tree with taskkill /T, which misses
children whose parent already ended (orphans) and could hit a PID Windows had already given to another program.

The rule every function keeps: a process is ended only while it is still the one written down. A snapshot holds each
member's PID and start time (Unix seconds, _runtime.process_created); end_tree reads the start time again right before
it ends a member and leaves it alone when the PID now belongs to a process that started at another time (a reused
PID: `reused`). On Windows the check and the end go through one handle, so the PID cannot change hands in between.

  snapshot(root_pid)   {"schema", "root", "taken_at", "members": {pid: {"ppid", "created"}}}: the root and every
                       descendant; a child that started before its recorded parent is under a reused parent PID and is
                       left out. JSON-ready (pid keys are strings in the file).
  grow(snap)           adds what the members started since; members whose parent ended stay in (orphans).
  end_tree(snap)       ends the members (root first, so it cannot start new children; then grows and ends again),
                       waits up to settle seconds and returns {"ended", "gone", "reused", "unchecked", "remaining"}.
  spawn_in_job(argv)   starts argv so that nothing it starts can escape: Windows starts it suspended, puts it in a job
                       object that ends every member when closed (no breakaway), then lets it run; when no job can be
                       made a watcher writes the tree down every 0.5 s. POSIX starts it in its own session. The
                       returned object's end() ends the job / group and then the written-down tree.
  select(worktree)     the top processes whose command line names the worktree folder (not a longer name that starts
                       with it) or, with psutil, whose working folder is inside it; this command and its ancestors are
                       never picked.

5.0.0 KI-177 (B#87): resume finds the in-flight work that was cut off. An IN_FLIGHT line of RESUME_STATE.md written
with `inflight-line` (or by hand as `PID 1234 started=<ISO or Unix seconds> ... done=<file>`) whose process is gone or
whose PID now belongs to another start time, while its done file is missing, is interrupted; captures, measurements,
packs and imports cut off this way are redone, never reused (docs/06b). `interrupted` prints one line per such item and
`interrupted_hint()` returns the one-line reminder for the hint channel (hook #4). Exit 0 nothing interrupted, 1 some.

Standard library only (psutil used when installed), Python 3.9 or later.
"""
import argparse
import datetime
import importlib.util
import json
import os
import pathlib
import re
import subprocess
import sys
import threading
import time

HERE = pathlib.Path(__file__).resolve().parent
SCHEMA = "dw-proc-tree/1"
WATCH_SECONDS = 0.5
CREATE_SUSPENDED = 0x00000004
CREATE_NEW_PROCESS_GROUP = 0x00000200
JOB_KILL_ON_CLOSE = 0x00002000
REDO_WORDS = r"(?i)(擷取|量測|測量|打包|匯入|capture|measure|benchmark|pack|import|render|export)"


def _load(name):
    spec = importlib.util.spec_from_file_location(f"dw_{name}", HERE / f"{name}.py")
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


_RT = None


def runtime():
    """tools/_runtime.py (process_created, same_start), loaded once by path (python -I)."""
    global _RT
    if _RT is None:
        _RT = _load("_runtime")
    return _RT


def _psutil():
    try:
        import psutil  # noqa: PLC0415 - optional
        return psutil
    except ImportError:
        return None


# ---- process table ----

class _Win:
    """Toolhelp snapshots, start times, resume and checked terminate on Windows (ctypes)."""

    def __init__(self):
        import ctypes  # noqa: PLC0415
        from ctypes import wintypes  # noqa: PLC0415
        self.ctypes, self.wintypes = ctypes, wintypes
        self.kernel = kernel = ctypes.WinDLL("kernel32", use_last_error=True)
        handle = wintypes.HANDLE
        for name, args, result in (
                ("CreateToolhelp32Snapshot", (wintypes.DWORD, wintypes.DWORD), handle),
                ("Process32FirstW", (handle, wintypes.LPVOID), wintypes.BOOL),
                ("Process32NextW", (handle, wintypes.LPVOID), wintypes.BOOL),
                ("Thread32First", (handle, wintypes.LPVOID), wintypes.BOOL),
                ("Thread32Next", (handle, wintypes.LPVOID), wintypes.BOOL),
                ("OpenProcess", (wintypes.DWORD, wintypes.BOOL, wintypes.DWORD), handle),
                ("OpenThread", (wintypes.DWORD, wintypes.BOOL, wintypes.DWORD), handle),
                ("ResumeThread", (handle,), wintypes.DWORD),
                ("GetProcessTimes", (handle, wintypes.LPVOID, wintypes.LPVOID, wintypes.LPVOID, wintypes.LPVOID),
                 wintypes.BOOL),
                ("GetExitCodeProcess", (handle, wintypes.LPVOID), wintypes.BOOL),
                ("TerminateProcess", (handle, wintypes.UINT), wintypes.BOOL),
                ("CreateJobObjectW", (wintypes.LPVOID, wintypes.LPCWSTR), handle),
                ("SetInformationJobObject", (handle, ctypes.c_int, wintypes.LPVOID, wintypes.DWORD), wintypes.BOOL),
                ("AssignProcessToJobObject", (handle, handle), wintypes.BOOL),
                ("TerminateJobObject", (handle, wintypes.UINT), wintypes.BOOL),
                ("CloseHandle", (handle,), wintypes.BOOL)):
            function = getattr(kernel, name)
            function.argtypes, function.restype = args, result

        class Process(ctypes.Structure):
            _fields_ = [("size", wintypes.DWORD), ("usage", wintypes.DWORD), ("pid", wintypes.DWORD),
                        ("heap", ctypes.c_size_t), ("module", wintypes.DWORD), ("threads", wintypes.DWORD),
                        ("ppid", wintypes.DWORD), ("priority", wintypes.LONG), ("flags", wintypes.DWORD),
                        ("exe", wintypes.WCHAR * 260)]

        class Thread(ctypes.Structure):
            _fields_ = [("size", wintypes.DWORD), ("usage", wintypes.DWORD), ("tid", wintypes.DWORD),
                        ("owner", wintypes.DWORD), ("base", wintypes.LONG), ("delta", wintypes.LONG),
                        ("flags", wintypes.DWORD)]
        self.Process, self.Thread = Process, Thread

    def entries(self, kind):
        ctypes = self.ctypes
        first, step = ((self.kernel.Process32FirstW, self.kernel.Process32NextW) if kind == 2
                       else (self.kernel.Thread32First, self.kernel.Thread32Next))
        snap = self.kernel.CreateToolhelp32Snapshot(kind, 0)
        if not snap or snap == ctypes.c_void_p(-1).value:
            raise ctypes.WinError(ctypes.get_last_error())
        try:
            entry = (self.Process if kind == 2 else self.Thread)()
            entry.size = ctypes.sizeof(entry)
            found, ok = [], first(snap, ctypes.byref(entry))
            while ok:
                found.append((entry.pid, entry.ppid) if kind == 2 else (entry.tid, entry.owner))
                ok = step(snap, ctypes.byref(entry))
            return found
        finally:
            self.kernel.CloseHandle(snap)

    def start_of(self, handle):
        times = [self.wintypes.FILETIME() for _ in range(4)]
        if not self.kernel.GetProcessTimes(handle, *[self.ctypes.byref(t) for t in times]):
            return None
        return runtime().filetime_seconds(times[0].dwHighDateTime, times[0].dwLowDateTime)

    def end_checked(self, pid, recorded):
        """Terminate pid through one handle, only while its start time is the recorded one. 'ended' / 'gone' /
        'reused'."""
        handle = self.kernel.OpenProcess(0x1000 | 0x0001, False, int(pid))  # QUERY_LIMITED_INFORMATION | TERMINATE
        if not handle:
            return "gone"
        try:
            code = self.wintypes.DWORD()
            if self.kernel.GetExitCodeProcess(handle, self.ctypes.byref(code)) and code.value != 259:
                return "gone"  # ended, only its handle keeps the PID
            start = self.start_of(handle)
            if start is None or not runtime().same_start(recorded, start):
                return "reused"
            self.kernel.TerminateProcess(handle, 1)  # pid-safe: this handle's start time was checked just above
            return "ended"
        finally:
            self.kernel.CloseHandle(handle)

    def resume(self, pid):
        resumed = 0
        for tid, owner in self.entries(4):
            if owner != pid:
                continue
            thread = self.kernel.OpenThread(0x0002, False, tid)  # THREAD_SUSPEND_RESUME
            if thread:
                try:
                    resumed += self.kernel.ResumeThread(thread) != 0xFFFFFFFF
                finally:
                    self.kernel.CloseHandle(thread)
        if not resumed:
            raise OSError(f"could not resume process {pid}")

    def job_for(self, pid):
        """A job holding pid and all it starts later (KILL_ON_CLOSE, no breakaway). OSError when none can be made."""
        ctypes, wintypes = self.ctypes, self.wintypes

        class Basic(ctypes.Structure):
            _fields_ = [("user_time", ctypes.c_int64), ("job_user_time", ctypes.c_int64), ("flags", wintypes.DWORD),
                        ("min_set", ctypes.c_size_t), ("max_set", ctypes.c_size_t), ("processes", wintypes.DWORD),
                        ("affinity", ctypes.c_size_t), ("priority", wintypes.DWORD), ("scheduling", wintypes.DWORD)]

        class Extended(ctypes.Structure):
            _fields_ = [("basic", Basic), ("io", ctypes.c_uint64 * 6), ("process_memory", ctypes.c_size_t),
                        ("job_memory", ctypes.c_size_t), ("peak_process", ctypes.c_size_t),
                        ("peak_job", ctypes.c_size_t)]
        job = self.kernel.CreateJobObjectW(None, None)
        if not job:
            raise ctypes.WinError(ctypes.get_last_error())
        try:
            limits = Extended()
            limits.basic.flags = JOB_KILL_ON_CLOSE
            process = self.kernel.OpenProcess(0x0100 | 0x0001, False, pid)  # SET_QUOTA | TERMINATE
            if not process:
                raise ctypes.WinError(ctypes.get_last_error())
            try:
                if not (self.kernel.SetInformationJobObject(job, 9, ctypes.byref(limits), ctypes.sizeof(limits))
                        and self.kernel.AssignProcessToJobObject(job, process)):
                    raise ctypes.WinError(ctypes.get_last_error())
            finally:
                self.kernel.CloseHandle(process)
        except OSError:
            self.kernel.CloseHandle(job)
            raise
        return job


_WIN = None


def _win():
    global _WIN
    if _WIN is None:
        _WIN = _Win()
    return _WIN


def parents():
    """{pid: parent pid} of every running process (toolhelp on Windows, psutil, else /proc; zombies left out)."""
    if os.name == "nt":
        return dict(_win().entries(2))
    ps = _psutil()
    if ps is not None:
        out = {}
        for process in ps.process_iter(["pid", "ppid", "status"]):
            info = process.info
            if info.get("status") != "zombie":
                out[info["pid"]] = info["ppid"] or 0
        return out
    out = {}
    for entry in pathlib.Path("/proc").iterdir():
        if entry.name.isdigit():
            try:
                stat = (entry / "stat").read_text()
            except OSError:
                continue
            fields = stat[stat.rindex(")") + 2:].split()
            if fields[0] not in ("Z", "X", "x"):
                out[int(entry.name)] = int(fields[1])
    return out


def _created(pid):
    return runtime().process_created(pid)


def _same(recorded, now):
    """same_start with Linux's boot time and clock tick (old records in ticks still compare)."""
    rt = runtime()
    linux = os.name != "nt" and os.path.isdir("/proc")
    boot, tick = (rt.boot_time(), os.sysconf("SC_CLK_TCK")) if linux else (None, None)
    return rt.same_start(recorded, now, boot, tick)


def _zombie(pid):
    """POSIX: True when pid has ended and only waits to be collected (it runs nothing)."""
    if os.name == "nt":
        return False
    try:
        stat = pathlib.Path("/proc", str(pid), "stat").read_text()
        return stat[stat.rindex(")") + 2:].split()[0] in ("Z", "X", "x")
    except (OSError, ValueError, IndexError):
        ps = _psutil()
        try:
            return ps is not None and ps.Process(pid).status() == "zombie"
        except Exception:  # noqa: BLE001 - gone
            return False


# ---- snapshot ----

def _members(snap):
    return {int(pid): row for pid, row in (snap.get("members") or {}).items()}


def grow(snap, table=None, created=None):
    """Add to snap every running process whose parent is a member and that started at or after that parent (a child
    that started before it lives under a reused parent PID and is not ours). Returns snap."""
    table = parents() if table is None else table
    created = created or _created
    members = _members(snap)
    added = True
    while added:
        added = False
        for pid, parent in table.items():
            if pid in members or parent not in members or pid == parent:
                continue
            start = created(pid)
            parent_start = members[parent].get("created")
            if start is None or (start and parent_start and start + 1.0 < parent_start):
                continue
            members[pid] = {"ppid": parent, "created": start}
            added = True
    snap["members"] = {str(pid): row for pid, row in members.items()}
    return snap


def snapshot(root_pid, table=None, created=None):
    """The root and its descendants with their start times (see the module text). A root that is gone gives an empty
    member list."""
    table = parents() if table is None else table
    created = created or _created
    root = int(root_pid)
    snap = {"schema": SCHEMA, "root": root, "taken_at": time.time(), "members": {}}
    start = created(root)
    if start is None:
        return snap
    snap["members"] = {str(root): {"ppid": table.get(root, 0), "created": start}}
    return grow(snap, table, created)


def _kill_checked(pid, recorded):
    """End pid when it still started at `recorded`. 'ended' / 'gone' / 'reused' / 'unchecked'."""
    if os.name == "nt":
        return _win().end_checked(pid, recorded)
    now = _created(pid)
    if now is None or _zombie(pid):
        return "gone"
    if not now:
        return "unchecked"
    if not _same(recorded, now):
        return "reused"
    ps = _psutil()
    try:
        if ps is not None:
            ps.Process(pid).kill()  # psutil re-checks that the PID is still the same process
        else:
            import signal  # noqa: PLC0415
            os.kill(pid, signal.SIGKILL)  # pid-safe: start time checked against the record just above (KI-237)
    except Exception:  # noqa: BLE001 - ended in between
        return "gone"
    return "ended"


def _order(members, root):
    """Root first, then each parent before its children (a parent ended first starts nothing new)."""
    depth = {}

    def level(pid, seen=()):
        if pid in depth:
            return depth[pid]
        parent = members[pid].get("ppid")
        value = 0 if pid == root or parent not in members or parent in seen else level(parent, seen + (pid,)) + 1
        depth[pid] = value
        return value
    return sorted(members, key=lambda p: (level(p), p))


def end_tree(snap, *, settle=10.0, created=None, kill=None, table=None, passes=3, reap=True):
    """End the written-down tree (see the module text). created(pid) and kill(pid, recorded) can be replaced (tests);
    table() returns {pid: ppid} for the regrow passes. Never ends this process or one without a recorded start."""
    created = created or _created
    kill = kill or _kill_checked
    me = os.getpid()
    result = {"ended": [], "gone": [], "reused": [], "unchecked": [], "remaining": []}
    done = set()
    for number in range(max(1, passes)):
        if number:
            try:
                grow(snap, table() if table else None, created)
            except OSError:
                pass
        members = _members(snap)
        todo = [p for p in _order(members, int(snap.get("root", 0))) if p not in done and p != me]
        if not todo:
            break
        for pid in todo:
            done.add(pid)
            recorded = members[pid].get("created")
            if not recorded:
                result["unchecked"].append(pid)
                continue
            result[kill(pid, recorded)].append(pid)
    deadline = time.monotonic() + settle
    waiting = list(result["ended"])
    members = _members(snap)
    while waiting:
        if reap and os.name != "nt":
            for pid in waiting:
                try:
                    os.waitpid(pid, os.WNOHANG)
                except OSError:
                    pass
        waiting = [p for p in waiting if _still(p, members[p].get("created"), created)]
        if not waiting or time.monotonic() >= deadline:
            break
        time.sleep(0.1)
    result["remaining"] = sorted(waiting)
    for key in ("ended", "gone", "reused", "unchecked"):
        result[key] = sorted(result[key])
    return result


def _still(pid, recorded, created):
    now = created(pid)
    return now is not None and not _zombie(pid) and (not now or _same(recorded, now))


def save(snap, path):
    path = pathlib.Path(path)
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(snap, ensure_ascii=False, indent=1) + "\n", encoding="utf-8")


def load(path):
    data = json.loads(pathlib.Path(path).read_text(encoding="utf-8-sig"))
    if not isinstance(data, dict) or data.get("schema") != SCHEMA or not isinstance(data.get("members"), dict):
        raise ValueError(f"not a {SCHEMA} snapshot")
    return data


# ---- spawn ----

class Spawned:
    """A started command and what is needed to end all of it (spawn_in_job)."""

    def __init__(self, process, snap, job=None):
        self.process, self.snap, self.job = process, snap, job
        self.lock, self.watching = threading.Lock(), False

    @property
    def pid(self):
        return self.process.pid

    def record(self):
        with self.lock:
            try:
                grow(self.snap)
            except OSError:
                pass
        return self.snap

    def watch(self):
        self.watching = True

        def loop():
            while self.watching:
                self.record()
                time.sleep(WATCH_SECONDS)
        threading.Thread(target=loop, daemon=True).start()

    def end(self, settle=10.0):
        """End everything: the job (Windows) or the process group whose leader is still ours (POSIX), then every
        written-down member that is still the same process. Returns end_tree's result."""
        self.watching = False
        self.record()
        if self.job is not None:
            win = _win()
            win.kernel.TerminateJobObject(self.job, 1)
            win.kernel.CloseHandle(self.job)
            self.job = None
        elif os.name != "nt":
            recorded = _members(self.snap).get(self.process.pid, {}).get("created")
            now = _created(self.process.pid)
            if recorded and (now is None or _zombie(self.process.pid) or (now and _same(recorded, now))):
                try:
                    import signal  # noqa: PLC0415
                    os.killpg(self.process.pid, signal.SIGKILL)  # pid-safe: start checked; group id held by a live member
                except OSError:
                    pass
        with self.lock:
            result = end_tree(self.snap, settle=settle, reap=False)
        if self.process.poll() is None:
            self.process.kill()
        try:
            self.process.wait(timeout=max(settle, 1))
        except subprocess.TimeoutExpired:
            pass
        return result


def spawn_in_job(argv, cwd=None, env=None, **popen):
    """Start argv so its whole tree can be ended later (see the module text). Extra keyword arguments go to Popen
    (stdin, stdout, ...). Returns a Spawned."""
    if os.name == "nt":
        flags = popen.pop("creationflags", 0) | CREATE_NEW_PROCESS_GROUP | CREATE_SUSPENDED
        process = subprocess.Popen(argv, cwd=cwd, env=env, creationflags=flags, **popen)
        win = _win()
        snap = {"schema": SCHEMA, "root": process.pid, "taken_at": time.time(),
                "members": {str(process.pid): {"ppid": os.getpid(), "created": _created(process.pid)}}}
        try:
            job = win.job_for(process.pid)
        except OSError:
            job = None
        spawned = Spawned(process, snap, job)
        try:
            win.resume(process.pid)
        except OSError:
            if job is not None:
                win.kernel.TerminateJobObject(job, 1)
                win.kernel.CloseHandle(job)
            process.kill()
            process.wait(timeout=5)
            raise
        if job is None:
            spawned.watch()
        return spawned
    process = subprocess.Popen(argv, cwd=cwd, env=env, start_new_session=True, **popen)
    snap = {"schema": SCHEMA, "root": process.pid, "taken_at": time.time(),
            "members": {str(process.pid): {"ppid": os.getpid(), "created": _created(process.pid)}}}
    spawned = Spawned(process, snap)
    spawned.watch()
    return spawned


# ---- select ----

def path_pattern(folder):
    """A case-blind regex for folder in a command line, / or \\ between parts, not a longer name after it."""
    parts = [re.escape(p) for p in re.split(r"[\\/]+", str(folder)) if p]
    return r"(?i)" + r"[\\/]+".join(parts) + r"(?=[\\/\"' ]|$)"


def cwd_inside(pid, folder):
    """Whether the process works in folder or below it (psutil; False without it or without access)."""
    ps = _psutil()
    if ps is None:
        return False
    try:
        cwd = pathlib.Path(ps.Process(pid).cwd()).resolve()
    except Exception:  # noqa: BLE001 - gone or not ours to read
        return False
    return cwd == folder or folder in cwd.parents


def ancestors(pid, procs):
    found = set()
    while pid in procs and pid not in found:
        found.add(pid)
        pid = procs[pid][0]
    return found


def select(worktree, procs=None, me=None, cwd_of=None):
    """The top PIDs of the processes that belong to worktree (see the module text). procs: {pid: (ppid, cpu, name,
    command)} as pause_ctl.snapshot() gives it (read when None)."""
    folder = pathlib.Path(worktree).resolve()
    procs = _load("pause_ctl").snapshot() if procs is None else procs
    mine = ancestors(os.getpid() if me is None else me, procs)
    pattern = path_pattern(folder)
    inside = cwd_of or cwd_inside
    found = sorted(pid for pid, row in procs.items() if pid not in mine and pid > 4
                   and (re.search(pattern, row[3] or "") or inside(pid, folder)))
    return [pid for pid in found if procs[pid][0] not in found]


# ---- KI-177: interrupted in-flight work ----

PID_RE = re.compile(r"(?i)\bPID[\s:=#]*(\d+)")
START_RE = re.compile(r"(?i)\b(?:started|start|created|啟動時間|啟動)[\s:=：]*"
                      r"(\d{4}-\d\d-\d\dT\d\d:\d\d(?::\d\d(?:\.\d+)?)?(?:Z|[+-]\d\d:?\d\d)?|\d{9,}(?:\.\d+)?)")
DONE_RE = re.compile(r"(?i)(?:\bdone|完成判定檔?|完成檔)[\s:=：]*([^\s,;，；]+)")


def _start_value(text):
    if re.fullmatch(r"\d{9,}(?:\.\d+)?", text):
        return float(text)
    stamp = datetime.datetime.fromisoformat(text.replace("Z", "+00:00"))
    if stamp.tzinfo is None:
        stamp = stamp.astimezone()
    return stamp.timestamp()


def inflight_line(pid, what, out=None, done=None, created=None):
    """One IN_FLIGHT line for RESUME_STATE.md with the process's start time, so a later resume can tell a reused PID
    from the work itself."""
    start = (created or _created)(int(pid))
    stamp = (datetime.datetime.fromtimestamp(start, datetime.timezone.utc).isoformat(timespec="seconds")
             if start else "unknown")
    parts = [f"- PID {int(pid)} started={stamp} {what}"]
    if out:
        parts.append(f"out={out}")
    if done:
        parts.append(f"done={done}")
    return " ".join(parts)


def inflight_rows(text):
    """The lines under the IN_FLIGHT heading or key of a RESUME_STATE text (up to the next heading or KEY: line)."""
    rows, inside = [], False
    for line in text.splitlines():
        if re.match(r"^\s*(#+\s*)?IN_FLIGHT\b", line):
            inside = True
            rest = re.sub(r"^\s*(#+\s*)?IN_FLIGHT\s*[:：]?", "", line).strip()
            if rest:
                rows.append(rest)
            continue
        if inside and (line.lstrip().startswith("#") or re.match(r"^(?!PID\b)[A-Z][A-Z_]{2,}\s*[:：]", line.strip())):
            inside = False
        if inside and line.strip():
            rows.append(line.strip())
    return rows


def interrupted(text, base=None, created=None):
    """[(pid, reason, redo, line)] of IN_FLIGHT items that were cut off: the process is gone or its PID now belongs
    to another start time, and the done file (when named) is missing. redo: the item is a capture / measurement /
    pack / import, which docs/06b says is redone, never reused."""
    created = created or _created
    base = pathlib.Path(base) if base else pathlib.Path.cwd()
    out = []
    for line in inflight_rows(text):
        found = PID_RE.search(line)
        if not found or re.fullmatch(r"(?i)\W*none\W*", line):
            continue
        pid = int(found.group(1))
        done = DONE_RE.search(line)
        done_file = (base / done.group(1)) if done else None
        if done_file is not None and done_file.exists():
            continue
        now = created(pid)
        start = START_RE.search(line)
        try:
            recorded = _start_value(start.group(1)) if start else None
        except ValueError:
            recorded = None
        if now is None:
            reason = "the process is gone"
        elif recorded and now and not _same(recorded, now):
            reason = "the PID now belongs to another process (other start time)"
        else:
            continue  # still running (or no start time to tell): not cut off
        if done_file is not None:
            reason += f" and {done.group(1)} is missing"
        elif done is None:
            reason += " and no done file is named"
        out.append((pid, reason, bool(re.search(REDO_WORDS, line)), line))
    return out


def interrupted_hint(resume_path, created=None):
    """The one-line reminder for the hint channel (hook #4), or None when nothing was cut off."""
    path = pathlib.Path(resume_path)
    try:
        text = path.read_text(encoding="utf-8-sig")
    except (OSError, UnicodeError):
        return None
    items = interrupted(text, path.parent, created)
    if not items:
        return None
    redo = [i for i in items if i[2]]
    names = ", ".join(f"PID {pid}" for pid, *_ in items[:4])
    text = (f"IN_FLIGHT 有 {len(items)} 件被打斷（{names}）：程序不在或 PID 已換人，完成檔也不在。"
            + ("擷取／量測／打包／匯入要重做，不沿用舊產物。" if redo else "確認產物完整再用。")
            + ("" if len(redo) == len(items) else "其他的讀一下是什麼工作：產生檔案或數字的，也要重做。"))  # KI-404
    return text


# ---- command line ----

# 5.1.0 (KI-330): the usual reason why a number is not found on Windows
WINPID_HINT = ("in Git Bash $$, $! and $PPID are not Windows process numbers: use $(cat /proc/$$/winpid), or "
               "/proc/$PPID/winpid for the parent and /proc/$!/winpid for a command started with &")


def not_found(pid):
    return f"NOT_FOUND process {pid}: not running, or not readable" + (f"; {WINPID_HINT}" if os.name == "nt" else "")


def main(argv=None):
    if hasattr(sys.stdout, "reconfigure"):
        sys.stdout.reconfigure(encoding="utf-8", errors="replace")
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    sub = ap.add_subparsers(dest="action", required=True)
    p = sub.add_parser("snapshot")
    p.add_argument("--root", type=int, required=True)
    p.add_argument("--out")
    p = sub.add_parser("end")
    p.add_argument("--snapshot", required=True)
    p.add_argument("--settle", type=float, default=10.0)
    p = sub.add_parser("select")
    p.add_argument("--worktree", required=True)
    p = sub.add_parser("inflight-line")
    p.add_argument("--pid", type=int, required=True)
    p.add_argument("--what", required=True)
    p.add_argument("--out")
    p.add_argument("--done")
    p = sub.add_parser("interrupted")
    p.add_argument("--resume", default="RESUME_STATE.md")
    a = ap.parse_args(argv)
    if a.action == "snapshot":
        snap = snapshot(a.root)
        if a.out:
            save(snap, a.out)
        print(json.dumps(snap, ensure_ascii=False))
        if not snap["members"]:
            print(not_found(a.root), file=sys.stderr)
        print(f"PROC_TREE: SNAPSHOT root={a.root} members={len(snap['members'])}")
        return 0 if snap["members"] else 1
    if a.action == "end":
        try:
            snap = load(a.snapshot)
        except (OSError, ValueError) as error:
            print(f"PROC_TREE: INVALID {type(error).__name__}: {error}")
            return 2
        result = end_tree(snap, settle=a.settle)
        for key in ("ended", "gone", "reused", "unchecked", "remaining"):
            for pid in result[key]:
                print(f"{key.upper()} {pid}")
        print("PROC_TREE: " + ("DONE" if not result["remaining"] else "REMAINING") + " "
              + " ".join(f"{k}={len(v)}" for k, v in result.items()))
        return 1 if result["remaining"] else 0
    if a.action == "select":
        if not pathlib.Path(a.worktree).is_dir():
            print(f"PROC_TREE: INVALID no folder {a.worktree}")
            return 2
        top = select(a.worktree)
        for pid in top:
            print(f"PROCESS {pid}")
        print(f"PROC_TREE: SELECT processes={len(top)}")
        return 0
    if a.action == "inflight-line":
        line = inflight_line(a.pid, a.what, a.out, a.done)
        print(line)
        if "started=unknown" in line:  # on stderr: the line above goes into RESUME_STATE.md as it is
            print(not_found(a.pid), file=sys.stderr)
        return 0
    path = pathlib.Path(a.resume)
    if not path.is_file():
        print(f"PROC_TREE: INVALID no file {a.resume}")
        return 2
    items = interrupted(path.read_text(encoding="utf-8-sig"), path.parent)
    for pid, reason, redo, line in items:
        print(f"{'REDO' if redo else 'CHECK'} PID {pid}: {reason} | {line[:160]}")
    print(f"PROC_TREE: INTERRUPTED {len(items)}")
    return 1 if items else 0


if __name__ == "__main__":
    sys.exit(main())

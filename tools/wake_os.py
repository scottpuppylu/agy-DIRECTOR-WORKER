r"""One-time OS wake schedule for WAKE_AT, and the check afterwards that it really fired (5.0.0 S3, KI-238).

stop_gate.py wake only worked out the time (RESET_AT + 2-3 min). If the session or the app is closed at that time,
nothing wakes it. This tool asks the operating system's own scheduler to run once at WAKE_AT, records the task so only
tasks it made are ever removed, and checks afterwards which ones fired and which were missed.

  python -I -X utf8 tools/wake_os.py arm --at ISO [--reason TEXT] [--key KEY] [--open TARGET] [--config CFG]
                                           [--record FILE] [--audit FILE] [--max-days 8]
  python -I -X utf8 tools/wake_os.py list   [--config CFG] [--record FILE]
  python -I -X utf8 tools/wake_os.py disarm (--task NAME | --all) [--config CFG] [--record FILE] [--audit FILE]
  python -I -X utf8 tools/wake_os.py wakes  [--config CFG] [--record FILE] [--audit FILE] [--grace-min 10]
  python -I -X utf8 tools/wake_os.py fired  --task NAME --record FILE [--audit FILE]     (run by the OS task itself)

arm     --at is the WAKE_AT time (ISO 8601; no offset = local time); it must be in the future and within --max-days
        (default 8). The task (name DW-wake-[<key>-]<yyyymmdd-HHMMSS>) runs `wake_os.py fired` once at that time:
        Windows Task Scheduler (only while the user is signed in, no password stored, also later if the PC was
        asleep, deletes itself an hour after its time), cron on Linux (one line marked `# DW-wake:<name>`, removed when
        it fires), launchd on macOS (a LaunchAgent plist, unloaded and removed when it fires). --key (stop_gate uses
        the window name) replaces this tool's own pending task with the same key, so re-running a wake leaves one task.
        --open TARGET (a URL, a program, or a JSON list of arguments) is opened when the task fires; without it the
        task only records that it fired.
list    the recorded tasks with time and status (armed / fired / missed / disarmed).
disarm  removes a recorded task (or all) from the OS scheduler and marks it disarmed. A name this tool did not record
        is refused: it never removes a task someone else made.
wakes   the check afterwards: a task whose time is more than --grace-min minutes past and that never fired is marked
        missed (once); exit 1 when any is missed.
fired   what the OS task runs: marks the task fired, writes the audit line, opens --open if it was given.

Every arm / fire / disarm / miss writes one audit line (tools/audit_log.py append_entry): kind=wake, rule=N17,
reason=<task name>, result={status, at, task}. The audit file is --audit, else runtime.stop_gate.wake_os.audit, else
the project's default action log (<git common dir>/director-audit/{worktree}-{container}.jsonl); outside a git
checkout with none given, no audit line is written (a NOTE says so). The record is runtime.stop_gate.state_dir /
wake_os.json (or --record).

The scheduler: schtasks.exe on Windows, launchctl on macOS, crontab elsewhere. DW_WAKE_KIND (schtasks|cron|launchd)
picks one; DW_WAKE_SCHEDULER (a JSON list such as ["python", "stub.py"]) replaces its program, so the self-test never
makes a real task; DW_WAKE_LAUNCHD_DIR replaces ~/Library/LaunchAgents. No scheduler on this system: NOT_RUN (exit 2),
and stop_gate's WAKE_AT line is still written.

5.1.0 (KI-325): arm says on its own line that a system task now exists and how to cancel it. When the record was deleted
by hand (or does not hold a task), list, wakes, disarm and fired read this project's tasks back from the scheduler
(`RESTORED <name>`): only names with our prefix whose `--record` is this very record file, so another project's wake is
never taken over. What --open named is not kept there and is lost. Nothing found, or a scheduler that cannot be read:
one line says what to run.

Last line `WAKE_OS: ARMED|LISTED|DISARMED|WAKES|FIRED|FAIL|NOT_RUN ...`. Exit 0 done, 1 the scheduler failed, a name
is not ours, or a wake was missed, 2 cannot run (bad time, no scheduler, a record that cannot be read).
Standard library only, Python 3.9 or later.
"""
import argparse
import datetime
import importlib.util
import json
import os
import pathlib
import re
import shutil
import subprocess
import sys
import tempfile
from xml.sax.saxutils import escape, unescape

HERE = pathlib.Path(__file__).resolve().parent
SCHEMA = "dw-wake-os/1"
PREFIX = "DW-wake-"
RECORD = "wake_os.json"
CRON_MARK = "# DW-wake:"
TIMEOUT = 60
PROGRAMS = {"schtasks": "schtasks", "cron": "crontab", "launchd": "launchctl"}
TASK_XML = """<?xml version="1.0" encoding="UTF-16"?>
<Task version="1.2" xmlns="http://schemas.microsoft.com/windows/2004/02/mit/task">
  <RegistrationInfo><Description>{description}</Description></RegistrationInfo>
  <Triggers>
    <TimeTrigger>
      <StartBoundary>{start}</StartBoundary>
      <EndBoundary>{end}</EndBoundary>
      <Enabled>true</Enabled>
    </TimeTrigger>
  </Triggers>
  <Principals><Principal id="Author"><LogonType>InteractiveToken</LogonType><RunLevel>LeastPrivilege</RunLevel></Principal></Principals>
  <Settings>
    <MultipleInstancesPolicy>IgnoreNew</MultipleInstancesPolicy>
    <DisallowStartIfOnBatteries>false</DisallowStartIfOnBatteries>
    <StopIfGoingOnBatteries>false</StopIfGoingOnBatteries>
    <StartWhenAvailable>true</StartWhenAvailable>
    <DeleteExpiredTaskAfter>PT1H</DeleteExpiredTaskAfter>
    <ExecutionTimeLimit>PT5M</ExecutionTimeLimit>
    <Enabled>true</Enabled>
  </Settings>
  <Actions Context="Author">
    <Exec><Command>{command}</Command><Arguments>{arguments}</Arguments></Exec>
  </Actions>
</Task>
"""
PLIST = """<?xml version="1.0" encoding="UTF-8"?>
<!DOCTYPE plist PUBLIC "-//Apple//DTD PLIST 1.0//EN" "http://www.apple.com/DTDs/PropertyList-1.0.dtd">
<plist version="1.0">
<dict>
  <key>Label</key><string>{label}</string>
  <key>ProgramArguments</key><array>{arguments}</array>
  <key>StartCalendarInterval</key><dict><key>Month</key><integer>{month}</integer><key>Day</key><integer>{day}</integer>
    <key>Hour</key><integer>{hour}</integer><key>Minute</key><integer>{minute}</integer></dict>
  <key>AbandonProcessGroup</key><true/>
</dict>
</plist>
"""


class CannotRun(Exception):
    """exit 2"""


_MODULES = {}


def _load(name):
    if name not in _MODULES:
        spec = importlib.util.spec_from_file_location(f"dw_wake_os_{name}", HERE / f"{name}.py")
        module = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(module)
        _MODULES[name] = module
    return _MODULES[name]


def now_local():
    return datetime.datetime.now().astimezone()


def parse_time(text):
    """A local-time datetime from ISO 8601 (no zone = local, Z / z / +hh:mm read; _runtime.parse_iso local=True)."""
    moment = _load("_runtime").parse_iso(str(text), local=True)
    if moment is None:
        raise CannotRun(f"{text!r} is not an ISO 8601 time")
    return moment.astimezone()


def stamp(moment):
    return moment.astimezone().isoformat(timespec="seconds")


# ------------------------------------------------------------------ settings, record, audit ------------------------

def wake_conf(settings):
    """runtime.stop_gate.wake_os as a dict: true / missing = {"arm": True}, false = {"arm": False}."""
    value = (settings or {}).get("stop_gate", {}).get("wake_os", True)
    if isinstance(value, dict):
        return dict({"arm": True}, **value)
    return {"arm": bool(value)}


def record_path(settings, base, record=None):
    if record:
        return pathlib.Path(record).resolve()
    rt = _load("_runtime")
    state = rt.at(base, settings["stop_gate"].get("state_dir") or ".dw_state")
    return pathlib.Path(state).resolve() / RECORD


def audit_path(settings, base, audit=None):
    """The audit file (a path) or None: --audit, runtime.stop_gate.wake_os.audit, else the default action log."""
    chosen = audit or wake_conf(settings).get("audit")
    al = _load("audit_log")
    if chosen:
        return pathlib.Path(al.expand(str(_load("_runtime").at(base, chosen)), folder=base))
    repo = _load("_common").find_repo(base)
    if repo is None:
        return None
    return pathlib.Path(al.expand(al.default_log_path(repo.common_dir), folder=repo.root))


def read_record(path):
    if not path.is_file():
        return {"schema": SCHEMA, "tasks": []}
    try:
        data = json.loads(path.read_text(encoding="utf-8"))
    except (OSError, ValueError) as error:
        raise CannotRun(f"cannot read {path}: {error}") from error
    if not isinstance(data, dict) or not isinstance(data.get("tasks"), list):
        raise CannotRun(f"{path} is not a wake_os record")
    return data


def write_record(path, data):
    _load("_runtime").ready_state_dir(path.parent)  # 5.0.0 C4B B3: a .dw_state folder ignores itself
    temp = path.with_name(path.name + ".tmp")
    temp.write_text(json.dumps(data, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    os.replace(temp, path)


def audit(path, status, task):
    """One kind=wake line (DISPATCH_BATCH3 3.3); a write error is a WARN, never a failure of the wake itself."""
    if path is None:
        return None
    try:
        return _load("audit_log").append_entry(path, {
            "kind": "wake", "rule": "N17", "reason": task["name"],
            "result": {"status": status, "at": task.get("at"), "task": task["name"]}})
    except Exception as error:  # noqa: BLE001 - the audit is evidence, not the wake
        print(f"~ WARN WAKE_AUDIT {path.name}: {type(error).__name__}: {error}")
        return None


# ------------------------------------------------------------------ schedulers --------------------------------------

def scheduler():
    """(kind, command list or None)."""
    kind = os.environ.get("DW_WAKE_KIND") or ("schtasks" if os.name == "nt" else
                                              "launchd" if sys.platform == "darwin" else "cron")
    if kind not in PROGRAMS:
        raise CannotRun(f"DW_WAKE_KIND={kind!r} is not schtasks, cron or launchd")
    custom = os.environ.get("DW_WAKE_SCHEDULER")
    if custom:
        try:
            command = json.loads(custom)
        except ValueError as error:
            raise CannotRun(f"DW_WAKE_SCHEDULER is not a JSON list: {error}") from error
        if not (isinstance(command, list) and command and all(isinstance(x, str) for x in command)):
            raise CannotRun("DW_WAKE_SCHEDULER is not a JSON list of strings")
        return kind, command
    found = shutil.which(PROGRAMS[kind])
    return kind, [found] if found else None


def _decode(raw):
    """UTF-8, else the console code page: a Chinese Windows answers schtasks in cp950 (5.1.0, KI-325: without this
    "找不到" was never recognised, and a task already gone was reported as kept)."""
    for codec in ("utf-8",) + (("oem",) if os.name == "nt" else ()):
        try:
            return raw.decode(codec)
        except (UnicodeDecodeError, LookupError):
            continue
    return raw.decode("utf-8", "replace")


def call(command, args, stdin=None):
    done = subprocess.run(command + args, input=None if stdin is None else stdin.encode("utf-8"),
                          stdout=subprocess.PIPE, stderr=subprocess.STDOUT,
                          stdin=subprocess.DEVNULL if stdin is None else None, timeout=TIMEOUT)
    return done.returncode, _decode(done.stdout).strip()


def python_for_task():
    """The python the task runs: pythonw.exe next to this one on Windows (no console window), else this one."""
    exe = pathlib.Path(sys.executable)
    if os.name == "nt":
        quiet = exe.with_name("pythonw.exe")
        if quiet.is_file():
            return str(quiet)
    return str(exe)


def fire_argv(name, record, audit_file):
    argv = [python_for_task(), "-I", "-X", "utf8", str(HERE / "wake_os.py"), "fired", "--task", name,
            "--record", str(record)]
    return argv + (["--audit", str(audit_file)] if audit_file else ["--no-audit"])


def win_args(argv):
    return subprocess.list2cmdline(argv)


def launchd_dir():
    return pathlib.Path(os.environ.get("DW_WAKE_LAUNCHD_DIR") or pathlib.Path.home() / "Library" / "LaunchAgents")


def os_arm(kind, command, name, moment, argv, why):
    """(exit code, output) of putting one task into the OS scheduler."""
    if kind == "schtasks":
        start = moment.replace(tzinfo=None).isoformat(timespec="seconds")
        end = (moment + datetime.timedelta(minutes=30)).replace(tzinfo=None).isoformat(timespec="seconds")
        xml = TASK_XML.format(description=escape(f"DIRECTOR-WORK one-time wake ({why})"), start=start, end=end,
                              command=escape(argv[0]), arguments=escape(win_args(argv[1:])))
        folder = pathlib.Path(tempfile.mkdtemp(prefix="dw-wake-"))
        try:
            xml_file = folder / "task.xml"
            xml_file.write_text(xml, encoding="utf-16")
            return call(command, ["/Create", "/TN", name, "/XML", str(xml_file)])
        finally:
            shutil.rmtree(folder, ignore_errors=True)
    if kind == "cron":
        code, old = call(command, ["-l"])
        lines = old.splitlines() if code == 0 else []  # no crontab yet: exit 1 "no crontab for user"
        line = (f"{moment.minute} {moment.hour} {moment.day} {moment.month} * "
                + " ".join(_shell_quote(x) for x in argv) + f" {CRON_MARK}{name}")
        return call(command, ["-"], stdin="\n".join([x for x in lines if not x.endswith(CRON_MARK + name)] + [line])
                    + "\n")
    folder = launchd_dir()
    folder.mkdir(parents=True, exist_ok=True)
    plist = folder / f"dw.wake.{name}.plist"
    plist.write_text(PLIST.format(label=f"dw.wake.{name}", month=moment.month, day=moment.day, hour=moment.hour,
                                  minute=moment.minute,
                                  arguments="".join(f"<string>{escape(x)}</string>" for x in argv)), encoding="utf-8")
    code, out = call(command, ["load", str(plist)])
    if code != 0:
        plist.unlink(missing_ok=True)
    return code, out


def os_disarm(kind, command, name, own=False):
    """(gone, output): the OS task is removed, or was not there any more. own: this process is that task."""
    if kind == "schtasks":
        code, out = call(command, ["/Delete", "/TN", name, "/F"])
        low = out.lower()
        return code == 0 or "cannot find" in low or "does not exist" in low or "找不到" in out, out
    if kind == "cron":
        code, old = call(command, ["-l"])
        if code != 0:
            return True, old
        lines = old.splitlines()
        keep = [x for x in lines if not x.endswith(CRON_MARK + name)]
        if len(keep) == len(lines):
            return True, "not in crontab"
        code, out = call(command, ["-"], stdin="\n".join(keep) + ("\n" if keep else ""))
        return code == 0, out
    plist = launchd_dir() / f"dw.wake.{name}.plist"
    if not plist.is_file():
        return True, "no plist"
    if own:  # launchd ends a job it unloads, this process too: the file goes first, nothing may come after the call
        plist.unlink()
        return True, call(command, ["remove", f"dw.wake.{name}"])[1]
    code, out = call(command, ["unload", str(plist)])
    plist.unlink()
    return True, out


MANUAL = {  # how a person looks and removes when the tool cannot
    "schtasks": ("schtasks /Query /FO LIST | findstr DW-wake-", "schtasks /Delete /TN <name>"),
    "cron": ("crontab -l | grep DW-wake", "crontab -e"),
    "launchd": ("ls ~/Library/LaunchAgents/dw.wake.*", "launchctl unload <plist>, then delete the plist")}


def os_tasks(kind, command, record):
    """5.1.0 (KI-325): this record's pending wakes as the scheduler holds them, [task dict]; another project's wake has
    another --record and is left out. CannotRun when the scheduler cannot be read."""
    path, found = str(record), []
    try:
        if kind == "schtasks":
            code, out = call(command, ["/Query", "/FO", "CSV", "/NH"])
            if code != 0:
                raise CannotRun(f"schtasks /Query exit {code}: {out[-200:]}")
            mine = subprocess.list2cmdline([path]) + " "
            if os.name == "nt":  # what the console code page cannot write comes back as ?
                mine = mine.encode("oem", "replace").decode("oem")
            for name in dict.fromkeys(re.findall(r'^"?\\?(' + PREFIX + r'[\w-]+)"?(?=,|\s|$)', out, re.M)):
                code, xml = call(command, ["/Query", "/TN", name, "/XML"])
                args = re.search(r"<Arguments>(.*?)</Arguments>", xml, re.S)
                if code == 0 and args and f"--record {mine}".casefold() in (unescape(args.group(1)) + " ").casefold():
                    found.append(name)
        elif kind == "cron":
            code, out = call(command, ["-l"])
            for line in out.splitlines() if code == 0 else []:
                body, mark, name = line.rpartition(CRON_MARK)
                if mark and name.startswith(PREFIX) and f"--record {_shell_quote(path)} " in body:
                    found.append(name)
        else:
            for plist in sorted(launchd_dir().glob(f"dw.wake.{PREFIX}*.plist")):
                if f"<string>--record</string><string>{escape(path)}</string>" in plist.read_text(encoding="utf-8"):
                    found.append(plist.name[len("dw.wake."):-len(".plist")])
    except (OSError, subprocess.SubprocessError, UnicodeDecodeError) as error:
        raise CannotRun(f"{type(error).__name__}: {error}") from error
    tasks = []
    for name in found:
        parts = re.fullmatch(PREFIX + r"(?:([A-Za-z0-9]+)-)?(\d{8}-\d{6})", name)
        if parts is None:
            continue
        try:
            at = datetime.datetime.strptime(parts.group(2), "%Y%m%d-%H%M%S").astimezone()
        except ValueError:
            continue
        tasks.append({"name": name, "at": stamp(at), "key": parts.group(1), "reason": "restored from the OS scheduler",
                      "kind": kind, "open": None, "armed_at": None, "status": "armed"})
    return tasks


def restore(record, data, kind, command):
    """5.1.0 (KI-325): put the wakes the scheduler holds and the record does not back into data (written when any).
    Returns the lines to print; never raises."""
    missing = not record.is_file()
    look, remove = MANUAL[kind]
    by_hand = f"手動看：{look}；手動刪：{remove}"
    if command is None:
        return [f"~ NOTE WAKE_RECORD_MISSING {record.name}：沒有紀錄檔，這台電腦也找不到 {PROGRAMS[kind]}"] if missing else []
    try:
        known = {t.get("name") for t in data["tasks"]}
        tasks = [t for t in os_tasks(kind, command, record) if t["name"] not in known]
        if tasks:
            data["tasks"] += tasks
            write_record(record, data)
    except (CannotRun, OSError) as error:
        return [f"~ WARN WAKE_RECORD {record.name}：讀不回系統排程（{error}）；{by_hand}"]
    if tasks:
        return [f"  RESTORED {t['name']} at={t['at']}：{record.name} 沒有這一筆，已從系統排程讀回（原本 --open 的目標讀不回來）"
                for t in tasks]
    return [f"~ NOTE WAKE_RECORD_MISSING {record.name}：沒有紀錄檔（沒排過或被刪掉），系統排程裡也沒有這個專案的喚醒；"
            f"還要喚醒就重跑 stop_gate.py wake --write，會重新排程並重建紀錄"] if missing else []


def cancel_line(name, record, fresh=True):
    """5.1.0 (KI-325): a system task was made without asking, so say so and how to take it away."""
    return (f"  {'已建立系統排程' if fresh else '系統排程已經在'} {name}；取消：python -I -X utf8 \"{HERE / 'wake_os.py'}\" disarm "
            f"--task {name} --record \"{record}\"；以後都不排：runtime.stop_gate.wake_os 設 false")


def _shell_quote(text):
    return text if re.fullmatch(r"[\w./:=+-]+", text) else "'" + text.replace("'", "'\\''") + "'"


# ------------------------------------------------------------------ actions -----------------------------------------

def task_name(moment, key=None):
    tag = re.sub(r"[^A-Za-z0-9]+", "", key or "")[:12]
    return PREFIX + (f"{tag}-" if tag else "") + moment.strftime("%Y%m%d-%H%M%S")


def arm(at, *, record, audit_file=None, reason="usage reset", key=None, open_target=None, max_days=8.0, now=None):
    """Put one wake into the OS scheduler. Returns (code, lines): 0 armed (or already armed), 1 scheduler failed,
    2 cannot run (raises nothing; the reason is in the lines)."""
    lines = []
    try:
        moment = parse_time(at)
        now = now or now_local()
        if moment <= now:
            return 2, [f"WAKE_OS: NOT_RUN --at {stamp(moment)} is not in the future (now {stamp(now)})"]
        if moment - now > datetime.timedelta(days=max_days):
            return 2, [f"WAKE_OS: NOT_RUN --at is more than {max_days:g} days away"]
        kind, command = scheduler()
        if command is None:
            return 2, [f"WAKE_OS: NOT_RUN no {PROGRAMS[kind]} on this system; the WAKE_AT line still stands, the "
                       "session must be open at that time"]
        data = read_record(record)
    except CannotRun as error:
        return 2, [f"WAKE_OS: NOT_RUN {error}"]
    name = task_name(moment, key)
    for task in data["tasks"]:
        if task.get("name") == name and task.get("status") == "armed":
            return 0, lines + [f"  KEPT {name}: already armed for this time", cancel_line(name, record, fresh=False),
                       f"WAKE_OS: ARMED task={name} at={stamp(moment)} new=0 kind={kind}"]
    for task in data["tasks"]:  # this tool's own pending task for the same key is replaced
        if key and task.get("key") == key and task.get("status") == "armed":
            gone, out = os_disarm(task.get("kind", kind), command, task["name"])
            if gone:
                task.update(status="disarmed", disarmed_at=stamp(now_local()))
                audit(audit_file, "disarmed", task)
                lines.append(f"  REPLACED {task['name']} (same key {key})")
            else:
                lines.append(f"  ~ WARN KEPT {task['name']}: the scheduler did not remove it: {out[-200:]}")
    argv = fire_argv(name, record, audit_file)
    code, out = os_arm(kind, command, name, moment, argv, reason)
    if code != 0:
        write_record(record, data)
        return 1, lines + [f"  SCHEDULER exit {code}: {out[-300:]}",
                           f"WAKE_OS: FAIL task={name} scheduler exit {code} (not armed)"]
    task = {"name": name, "at": stamp(moment), "key": key, "reason": reason, "kind": kind, "open": open_target,
            "armed_at": stamp(now_local()), "status": "armed"}
    data["tasks"].append(task)
    write_record(record, data)
    audit(audit_file, "armed", task)
    return 0, lines + [f"  TASK {name} ({kind}) runs once at {stamp(moment)}"
                       + (f", opens {open_target}" if open_target else ", records that it fired"),
                       cancel_line(name, record),
                       f"WAKE_OS: ARMED task={name} at={stamp(moment)} new=1 kind={kind} record={record.name}"]


def disarm(names, *, record, audit_file=None, every=False):
    try:
        data = read_record(record)
        kind, command = scheduler()
    except CannotRun as error:
        return 2, [f"WAKE_OS: NOT_RUN {error}"]
    lines = []
    if every or not record.is_file() or {n for n in names if n.startswith(PREFIX)} - {t.get("name") for t in data["tasks"]}:
        lines = restore(record, data, kind, command)  # 5.1.0 (KI-325)
    known = [t.get("name") for t in data["tasks"]]
    unknown = [n for n in names if n not in known]
    if unknown and not every:
        return 1, lines + [f"WAKE_OS: FAIL {', '.join(unknown)} is not a task this tool recorded in {record.name}; not removed"]
    chosen = [t for t in data["tasks"] if t.get("status") == "armed" and (every or t.get("name") in names)]
    if chosen and command is None:
        return 2, lines + [f"WAKE_OS: NOT_RUN no {PROGRAMS[kind]} on this system"]
    problems = 0
    for task in chosen:
        gone, out = os_disarm(task.get("kind", kind), command, task["name"])
        if gone:
            task.update(status="disarmed", disarmed_at=stamp(now_local()))
            audit(audit_file, "disarmed", task)
            lines.append(f"  REMOVED {task['name']}")
        else:
            problems += 1
            lines.append(f"  KEPT {task['name']}: {out[-200:]}")
    write_record(record, data)
    lines.append(f"WAKE_OS: {'DISARMED' if not problems else 'FAIL'} removed={len(chosen) - problems} "
                 f"kept={problems}")
    return (1 if problems else 0), lines


def wakes(*, record, audit_file=None, grace_min=10.0, now=None):
    """The check afterwards: (code, lines, counts). A past armed task not fired is marked missed once."""
    try:
        data = read_record(record)
    except CannotRun as error:
        return 2, [f"WAKE_OS: NOT_RUN {error}"], {}
    now = now or now_local()
    counts = {"fired": 0, "missed": 0, "armed": 0, "disarmed": 0}
    lines, changed = [], False
    for task in data["tasks"]:
        try:
            due = parse_time(task.get("at"))
        except CannotRun:
            due = None
        if task.get("status") == "armed" and due is not None and now - due > datetime.timedelta(minutes=grace_min):
            task.update(status="missed", missed_seen=stamp(now))
            audit(audit_file, "missed", task)
            changed = True
        status = task.get("status", "armed")
        counts[status] = counts.get(status, 0) + 1
        lines.append(f"  WAKE {task.get('name')} at={task.get('at')} status={status}"
                     + (f" fired_at={task['fired_at']}" if task.get("fired_at") else ""))
    if changed:
        write_record(record, data)
    lines.append(f"WAKE_OS: WAKES fired={counts['fired']} missed={counts['missed']} pending={counts['armed']} "
                 f"disarmed={counts['disarmed']}")
    return (1 if counts["missed"] else 0), lines, counts


def open_it(target):
    """Open what the wake should bring up: a JSON list runs as a program; a URL or path opens with the system."""
    if isinstance(target, list):
        return subprocess.Popen(target, stdin=subprocess.DEVNULL, stdout=subprocess.DEVNULL,
                                stderr=subprocess.DEVNULL, close_fds=True)
    if os.name == "nt":
        return os.startfile(target)  # noqa: S606 - the target the user's config names
    opener = "open" if sys.platform == "darwin" else "xdg-open"
    return subprocess.Popen([opener, target], stdin=subprocess.DEVNULL, stdout=subprocess.DEVNULL,
                            stderr=subprocess.DEVNULL)


def fired(name, *, record, audit_file=None):
    try:
        data = read_record(record)
    except CannotRun as error:
        return 2, [f"WAKE_OS: NOT_RUN {error}"]
    lines = []
    if name.startswith(PREFIX) and name not in {t.get("name") for t in data["tasks"]}:  # 5.1.0 (KI-325)
        try:
            lines = restore(record, data, *scheduler())
        except CannotRun as error:
            lines = [f"~ WARN {error}"]
    task = next((t for t in data["tasks"] if t.get("name") == name), None)
    if task is None:
        return 1, lines + [f"WAKE_OS: FAIL {name} is not in {record.name}"]
    task.update(status="fired", fired_at=stamp(now_local()))
    write_record(record, data)
    audit(audit_file, "fired", task)
    kind = task.get("kind")
    if task.get("open"):
        try:
            open_it(task["open"])
            lines.append(f"  OPENED {task['open']}")
        except OSError as error:
            lines.append(f"~ WARN OPEN_FAILED {task['open']}: {error}")
    if kind in ("cron", "launchd"):  # one-time: remove the entry that ran (schtasks deletes its own); last, see os_disarm
        try:
            _, command = scheduler()
            if command:
                os_disarm(kind, command, name, own=True)
        except CannotRun as error:
            lines.append(f"~ WARN {error}")
    return 0, lines + [f"WAKE_OS: FIRED task={name} at={task['fired_at']}"]


def open_value(text):
    if not text:
        return None
    if text.lstrip().startswith("["):
        value = json.loads(text)
        if isinstance(value, list) and value and all(isinstance(x, str) for x in value):
            return value
        raise CannotRun("--open: a JSON list must hold strings")
    return text


def main(argv=None):
    if hasattr(sys.stdout, "reconfigure"):
        sys.stdout.reconfigure(encoding="utf-8", errors="replace")
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    sub = ap.add_subparsers(dest="action", required=True)
    for action in ("arm", "list", "disarm", "wakes", "fired"):
        p = sub.add_parser(action)
        p.add_argument("--config", help="director_work.json (runtime.stop_gate.state_dir / wake_os)")
        p.add_argument("--record", help=f"the record file (default <state_dir>/{RECORD})")
        p.add_argument("--audit", help="the audit log (default runtime.stop_gate.wake_os.audit or the action log)")
        p.add_argument("--no-audit", action="store_true", help="write no audit line")
        if action == "arm":
            p.add_argument("--at", required=True, help="WAKE_AT (ISO 8601)")
            p.add_argument("--reason", default="usage reset", help="a few words for the task description")
            p.add_argument("--key", help="replace this tool's pending task with the same key (stop_gate: window)")
            p.add_argument("--open", help="what to open when it fires: a URL, a program, or a JSON list")
            p.add_argument("--max-days", type=float, default=8.0)
        if action == "disarm":
            which = p.add_mutually_exclusive_group(required=True)
            which.add_argument("--task", action="append", default=[])
            which.add_argument("--all", action="store_true")
        if action == "wakes":
            p.add_argument("--grace-min", type=float, default=10.0)
        if action == "fired":
            p.add_argument("--task", required=True)
    a = ap.parse_args(argv)
    rt = _load("_runtime")
    try:
        settings, base = rt.load_runtime(a.config)
        record = record_path(settings, base, a.record)
        audit_file = None if a.no_audit else audit_path(settings, base, a.audit)
    except ValueError as error:
        print(f"WAKE_OS: NOT_RUN {error}")
        return 2
    if audit_file is None and not a.no_audit and a.action != "list":
        print("~ NOTE WAKE_AUDIT none: not in a git checkout and no --audit / runtime.stop_gate.wake_os.audit")
    if a.action == "arm":
        try:
            target = open_value(a.open) or wake_conf(settings).get("open")
        except (CannotRun, ValueError) as error:
            print(f"WAKE_OS: NOT_RUN {error}")
            return 2
        code, lines = arm(a.at, record=record, audit_file=audit_file, reason=a.reason, key=a.key,
                          open_target=target, max_days=a.max_days)
    elif a.action == "list":
        try:
            data = read_record(record)
            lines = restore(record, data, *scheduler())  # 5.1.0 (KI-325)
        except CannotRun as error:
            print(f"WAKE_OS: NOT_RUN {error}")
            return 2
        lines += [f"  {t.get('name')} at={t.get('at')} status={t.get('status')} kind={t.get('kind')}"
                 for t in data["tasks"]] + [f"WAKE_OS: LISTED tasks={len(data['tasks'])} record={record}"]
        code = 0
    elif a.action == "disarm":
        code, lines = disarm(a.task, record=record, audit_file=audit_file, every=a.all)
    elif a.action == "wakes":
        if not record.is_file():  # 5.1.0 (KI-325)
            try:
                for line in restore(record, {"schema": SCHEMA, "tasks": []}, *scheduler()):
                    print(line)
            except CannotRun as error:
                print(f"~ WARN {error}")
        code, lines, _ = wakes(record=record, audit_file=audit_file, grace_min=a.grace_min)
    else:
        code, lines = fired(a.task, record=record, audit_file=audit_file)
    for line in lines:
        print(line)
    return code


if __name__ == "__main__":
    sys.exit(main())

"""PostToolUse hook: when one session reads the same log file again and again while background work runs, remind it
to wait for the completion notice instead (lesson L-041). It only adds a hint; it never blocks and always exits 0.

A read is a Bash / PowerShell command that runs `tail` on any file, `Get-Content` / `gc` with -Tail or -Wait, or one of
`Get-Content`, `gc`, `cat`, `type`, `head`, `less`, `more` on a file that ends in .log, .out, .err or .txt. 5.1.0
(KI-301): the value of an option (-Encoding utf8, -n +200), a word with $ or a backtick, a redirect target and the body
of a here-document are not files, and `tail -n +200 a.py` pages through a file, it does not wait for one. The third read of one file by one session within
--window seconds (default 600) prints, as hook output for Claude Code:

  {"hookSpecificOutput": {"hookEventName": "PostToolUse", "additionalContext": "等完成通知 ..."}}

and the count for that file starts again. 6.0.0 (KI-426): the Read tool on a .log / .out / .err / .output file and the
tools that show a background task count too; the output of work this conversation itself put in the background brings
the hint the second time, because its end is announced; so does the second wait of 20 seconds or more in front (`sleep 45;
tail run.log`), once per 30 minutes. No hint: the call also does other work, the user spoke in between, the work has ended, the call wrote the file
itself, another part of a log nothing was added to, a file that a call in front of it wrote (KI-482: that call is over, so nothing runs that could
still add to it; until it does grow). Each conversation's reads are kept in a small JSON file under --state-dir
(default: <temp>/dw-poll-hint); nothing else is written. Settings, per project (.claude/settings.local.json):

  "PostToolUse": [{"matcher": "Bash|PowerShell|Read|TaskOutput", "hooks": [{"type": "command",
      "command": "\\"<PYTHON>\\" -I -X utf8 \\"<DW>/tools/poll_hint.py\\""}]}]

Report (for the Director's weekly report; only reads):

  poll_hint.py report --log AUDIT.jsonl [--log ...] [--since 2026-11-01 | --days 7] [--sessions MAP.json] [--json]

counts, per session, the Bash / PowerShell lines of the action logs (audit_log.py) that read a log by the rules above:
reads, distinct files, the most-read file, and how many times the hint would have come (--window / --times). --log
takes globs. --sessions (a hook_guard sessions file) adds each session's name. Last line:
  POLL_REPORT: sessions=n log_reads=n hints=n lines=n logs=n since=...
"""
import argparse
import datetime
import glob
import hashlib
import importlib.util
import json
import os
import pathlib
import re
import shlex
import sys
import tempfile
import time


def dw_common():
    """tools/_common.py loaded by path (the tools run under python -I): atomic writes (4.0.0 N6)."""
    import importlib.util  # noqa: PLC0415
    import pathlib as _pathlib  # noqa: PLC0415
    spec = importlib.util.spec_from_file_location("dw_common", _pathlib.Path(__file__).with_name("_common.py"))
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module

READERS = re.compile(r"(?:^|[\s;|&(])(tail|get-content|gc|cat|type|head|less|more)(?=\s)", re.I)
FOLLOWS = ("get-content", "gc")  # 5.1.0 KI-301: on a file not named like a log only with -Tail / -Wait
LOG_LIKE = re.compile(r"\.(log|out|err|txt|output)$", re.I)
SEPARATORS = re.compile(r"\s*(?:\|\||&&|[;|&\n])\s*")
# 5.1.0 KI-301: text that is no command (a here-document / here-string body), a redirect with its target (2>&1, > out.log,
# 2>/dev/null; not < run.log, which is read), a line that goes on
HERE_DOC = re.compile(r"<<-?\s*(['\"]?)(\w+)\1(?P<rest>[^\n]*)\n.*?(?:\n\s*\2(?=\s|$)|\Z)", re.S)
HERE_STRING = re.compile(r"@(['\"])\r?\n.*?(?:\n\1@|\Z)", re.S)
REDIRECT = re.compile(r"""(?<![\w$])(?:\d|\*|&)?>>?\s*(?:&\d|"[^"\n]*"|'[^'\n]*'|[^\s;|&<>()]+)""")
CONTINUED = re.compile(r"[\\`]\r?\n")
PS_VALUE = re.compile(r"-(?:encoding|en\w*|tail|last|totalcount|head|first|readcount|delimiter|filter|include|exclude|stream|"
                      r"erroraction|ea|errorvariable|ev|outvariable|ov|warningaction|wa)", re.I)
SH_VALUE = {"tail": re.compile(r"-[a-zA-Z]*[ncs]|--(?:lines|bytes|sleep-interval|pid|max-unchanged-stats)"),
            "head": re.compile(r"-[a-zA-Z]*[nc]|--(?:lines|bytes)")}
FOLLOW_FLAG = re.compile(r"-(?:ta\w*|last|w\w*)(?::.*)?", re.I)


def read_targets(command):
    """The files a command reads with a reader verb, lower-cased with forward slashes."""
    targets = set()
    text = HERE_DOC.sub(lambda m: " " + m.group("rest") + "\n", command or "")
    text = REDIRECT.sub(" ", CONTINUED.sub(" ", HERE_STRING.sub(" ", text)))
    for part in SEPARATORS.split(text):
        m = READERS.search(" " + part)
        if not m:
            continue
        verb = m.group(1).lower()
        rest = (" " + part)[m.end():]
        try:
            words = shlex.split(rest, posix=False)  # posix=True would eat the backslashes of Windows paths
        except ValueError:
            words = rest.split()
        value = SH_VALUE.get(verb, PS_VALUE)
        follows = verb in FOLLOWS and any(FOLLOW_FLAG.fullmatch(w) for w in words)
        follows |= verb == "tail" and not re.search(r"(?:^|\s)(?:-n\s*|--lines[= ]|-c\s*)?\+\d", rest)
        skip = False
        for w in words:
            if skip or w.startswith("-"):
                skip = not skip and bool(value.fullmatch(w))
                continue
            w = w.strip("'\"<(){}")
            if not re.search(r"\w", w) or re.fullmatch(r"\+?\d+", w) or "$" in w or "`" in w:
                continue
            if follows or LOG_LIKE.search(w):
                targets.add(w.replace("\\", "/").lower())
    return targets


# ---- 6.0.0 (KI-426): what is a look at work that runs, and what is not ----

WAIT = re.compile(r"\b(?:sleep|start-sleep(?:\s+-(?:seconds|s))?)\s+(\d+(?:\.\d+)?)(m?)(?=[\s;|&)}]|$)", re.I)
LOOKS = ("Bash", "PowerShell", "Read", "TaskOutput", "BashOutput")
LONG_WAIT = 20  # seconds: a shorter one lets a program start
WRITTEN = re.compile(r"""(?<![\w$<>=-])(?:\d|\*|&)?>>?\s*("[^"\n]+"|'[^'\n]+'|[^\s;|&<>()]+)""")
# KI-482: other ways a command in front writes its output to a file; and what goes on writing after the call came back
SAVED = re.compile(r"""\b(?:tee|tee-object|out-file|set-content|add-content)\s+(?:-(?:a|append|i|force|nonewline|filepath|path|literalpath|encoding\s+\S+)\s+)*("[^"\n]+"|'[^'\n]+'|[^\s;|&<>()-][^\s;|&<>()]*)""", re.I)
DETACHED = re.compile(r"[^\s;|&({=]\s*&(?![&>\d])|\b(?:nohup|setsid|disown|start-process|start-job|start-threadjob)\b", re.I)
OUTPUT_AT = re.compile(r"written to:\s*(.+?\.output)\b", re.I)
LOOP = re.compile(r"\b(?:for\s+\w+\s+in\s+(?:\$\(\s*seq\s+(?:\d+\s+)?(\d+)|\{\d+\.\.(\d+))|while\b|until\b)", re.I)  # a loop with a sleep waits each time
LEAD = re.compile(r"^(?:(?:do|then|else|if|while|until|time|\{|\(|!)\s+|\w+=(?:\"[^\"]*\"|'[^']*'|\S*)(?:\s+|$))+")
# the first word of a command that looks at something, waits or prints, and changes nothing
QUIET = re.compile(r"(?:sleep|start-sleep|date|get-date|cd|set-location|pushd|popd|echo|printf|write-\w+|true|false|:|for|done|fi|break|seq|\[+|test|"
                   r"tail|head|cat|less|more|type|gc|get-\w+|select-\w+|where-object|sort(?:-object)?|foreach-object|format-\w+|measure-object|out-\w+|"
                   r"grep|egrep|rg|findstr|wc|cut|tr|uniq|ls|dir|stat|du|df|ps|pgrep|tasklist|jobs|wait|test-path|\$\w[\w.:]*|\}|\)|#.*|"
                   r"git(?:\s+-C\s+\S+)?\s+(?:log|status|rev-parse))(?:\.exe)?(?=\s|$)", re.I)


def plain(path):
    return str(path).strip().strip("'\"").replace("\\", "/").lower()


def same_file(one, other):
    """Two spellings of one path: the same, or the longer one ends with the shorter."""
    one, other = (re.sub(r"^(?:\.\.?/)+", "", p) for p in (one, other))
    return one == other or one.endswith("/" + other) or other.endswith("/" + one)


def look_of(tool, given, response=None, seconds=None):
    """What one call looks at: {"targets", "waits" (seconds it stood still in front), "jobs" (outputs of work it put in the background, for
    which a notice comes), "wrote" (files it writes itself), "made" (those of them that are finished, because it ran in front), "only" (it does nothing but look and wait), "view" (the call as it is)}.
    SECONDS is how long the call really took, when the platform says so: a loop that ended at once did not wait."""
    given = given if isinstance(given, dict) else {}
    out = {"targets": set(), "waits": 0, "jobs": set(), "wrote": set(), "made": set(), "only": True, "view": ""}
    if tool == "Read":
        name = plain(given.get("file_path") or "")
        # further on in a long file (offset) is paging
        out["targets"] = {name} if re.search(r"\.(?:log|out|err|output)$", name) and not given.get("offset") else set()
        return out
    if tool in ("TaskOutput", "BashOutput"):
        out["targets"] = {"task:" + plain(given.get("task_id") or given.get("bash_id") or given.get("shell_id") or "")}
        return out
    command = str(given.get("command") or "")
    text = HERE_STRING.sub(" ", HERE_DOC.sub(lambda m: " " + m.group("rest") + "\n", command))
    out["wrote"] = {plain(m.group(1)) for rx in (WRITTEN, SAVED) for m in rx.finditer(text)} - {"/dev/null", "$null", "nul"}
    if given.get("run_in_background"):
        said = response if isinstance(response, str) else json.dumps(response, ensure_ascii=False).replace("\\\\", "\\") if response else ""
        found = OUTPUT_AT.search(said)
        out["jobs"] = out["wrote"] | ({plain(found.group(1))} if found else set())
        return out
    out["targets"], out["view"] = read_targets(command), command.strip()
    bare = re.sub(r"'[^']*'|\"[^\"]*\"", "''", text)
    out["made"] = set() if DETACHED.search(REDIRECT.sub(" ", bare)) else out["wrote"]
    parts = [LEAD.sub("", p.strip()) for p in SEPARATORS.split(bare)]
    out["only"] = text == command and all(not p or QUIET.match(p) for p in parts)
    waits = max([float(n) * (60 if m else 1) for n, m in WAIT.findall(bare)] or [0])
    if waits and seconds is not None:
        loop = LOOP.search(bare)
        waits = min(seconds, waits * (int(loop.group(1) or loop.group(2) or 10_000) if loop else 1))
    out["waits"] = waits
    return out


def judge(state, look, now, window=600, times=3, mark=None, news=None):
    """("look", files, how many) or ("wait", [], 2) when this look is one too many, else None; keeps the look in STATE.
    An output whose end is announced is one too many the second time, any other log the THIRD, a long wait in front the second. Never one too
    many: a look inside a call that also does work (it costs no turn of its own), a log this very call or one in front of it wrote and that did
    not grow since, another view of a log nothing was added to (finding out why), and what NEWS(since, files) says is
    a fresh start: the user spoke in between, or the work has ended."""
    jobs, seen, waits, made = (state.setdefault(k, v) for k, v in (("jobs", {}), ("looks", {}), ("waits", []), ("made", {})))
    for path in look["jobs"] | look["made"]:
        for kept in (seen, jobs, made):
            for name in [n for n in kept if same_file(n, path)]:
                del kept[name]
        if path in look["jobs"]:
            jobs[path] = now
        elif mark and mark(path) is not None:
            made[path] = [mark(path), now]
    view, hit, count = hashlib.sha256(look["view"].encode("utf-8", "replace")).hexdigest()[:12], [], 0
    for target in sorted(look["targets"]):
        tail = "/" + re.sub(r"^(?:\.\.?/)+", "", target)
        job = target if target in jobs else next((j for j in jobs if j.endswith(tail)), None)
        if any(target == w or target.endswith("/" + w.lstrip("./")) or w.endswith(tail) for w in look["wrote"]):
            seen.pop(target, None)
            continue
        if not look["only"]:
            continue
        size = mark(target) if mark else None
        if size is not None and any(same_file(name, target) and row[0] == size for name, row in made.items()):
            continue
        before = [x for x in seen.get(target, []) if now - x[0] < window]
        if before and size is not None and before[-1][1] == size and before[-1][2] != view and not look["waits"]:
            continue
        limit = min(times, 2) if (job or target.startswith("task:")) else times
        before.append([now, size, view])
        if len(before) >= limit:
            if len(before) > 1 and news and news(before[-2][0], [job or target]):
                before = before[-1:]
            else:
                hit.append(target)
                count = max(count, len(before))
                before = []
        seen[target] = before
    waits = [t for t in waits if now - t < window]
    if look["waits"] >= LONG_WAIT:
        waits.append(now)
    state["waits"] = waits
    for path in [p for p, t in jobs.items() if now - t > 86400]:
        del jobs[path]
    for path in [p for p, row in made.items() if now - row[1] > window]:
        del made[path]
    for path in [p for p, row in seen.items() if not row or now - row[-1][0] >= window]:
        del seen[path]
    if hit:
        return "look", hit, count
    if look["waits"] >= LONG_WAIT and len(waits) >= 2 and now - state.get("told_wait", 0) >= 1800:
        state["told_wait"], state["waits"] = now, []
        return "wait", [], 2
    return None


def fresh_start(transcript, since, files, size=600_000):
    """True when the end of the conversation file shows that the user spoke after SINCE, or that the work behind every one of FILES has
    ended (its notice came). Reads the facts of the entries, not their words; a file that cannot be read says False."""
    try:
        with open(transcript, "rb") as fh:
            fh.seek(max(0, os.path.getsize(transcript) - size))
            rows = fh.read().decode("utf-8", "replace").splitlines()
    except (OSError, TypeError, ValueError):
        return False
    ended = set()
    for row in rows:
        notice = "task-notification" in row
        if not notice and '"type":"user"' not in row.replace(" ", "")[:4000]:
            continue
        try:
            entry = json.loads(row)
            when = datetime.datetime.fromisoformat(str(entry.get("timestamp")).replace("Z", "+00:00")).timestamp()
        except (ValueError, AttributeError):
            continue
        if notice:
            ended |= {plain(x) for pair in re.findall(r"<output-file>(.*?)</output-file>|<task-id>(.*?)</task-id>",
                                                      json.dumps(entry, ensure_ascii=False).replace("\\\\", "\\")) for x in pair if x}
            continue
        content = (entry.get("message") or {}).get("content") if isinstance(entry.get("message"), dict) else None
        spoke = isinstance(content, str) or (isinstance(content, list) and any(
            isinstance(x, dict) and x.get("type") == "text" for x in content))
        if entry.get("type") == "user" and spoke and not entry.get("isMeta") and when > since:
            return True
    return bool(files) and all(any(f.endswith(e) or f"/{e}." in f or f == "task:" + e for e in ended) for f in files)


def audit_command(entry):
    """The command of a Bash / PowerShell action-log line (its input is the masked tool input as JSON, maybe cut)."""
    raw = entry.get("input") or ""
    try:
        value = json.loads(raw)
        return str(value.get("command", "")) if isinstance(value, dict) else ""
    except ValueError:
        found = re.match(r'\{"command":\s*"(.*)', raw, re.S)
        text = found.group(1).rstrip("\u2026") if found else ""
        try:
            return json.loads('"' + re.sub(r"(?<!\\)((?:\\\\)*)\\(?:u[0-9a-fA-F]{0,3})?$", r"\1", text) + '"', strict=False)
        except ValueError:
            return text


def report(argv):
    sys.stdout.reconfigure(encoding="utf-8")  # before parse_args: --help prints during parsing
    ap = argparse.ArgumentParser(prog="poll_hint.py report", description="log reads per session from action logs")
    ap.add_argument("--log", action="append", required=True, help="action log or glob (repeatable)")
    group = ap.add_mutually_exclusive_group()
    group.add_argument("--since", help="ISO date or time (default: all lines)")
    group.add_argument("--days", type=float, help="the last N days")
    ap.add_argument("--sessions", help="hook_guard sessions file, for names")
    ap.add_argument("--window", type=int, default=600)
    ap.add_argument("--times", type=int, default=3)
    ap.add_argument("--json", action="store_true")
    a = ap.parse_args(argv)
    sys.stdout.reconfigure(encoding="utf-8")
    since = None
    try:
        if a.days is not None:
            since = datetime.datetime.now(datetime.timezone.utc) - datetime.timedelta(days=a.days)
        elif a.since:
            since = datetime.datetime.fromisoformat(a.since.replace("Z", "+00:00"))
            since = since if since.tzinfo else since.astimezone()
    except ValueError:
        print(f"poll_hint report: --since {a.since} is not an ISO date or time", file=sys.stderr)
        return 2
    names = {}
    if a.sessions:
        try:
            data = json.loads(pathlib.Path(a.sessions).read_text(encoding="utf-8-sig"))
            names = {sid: v.get("name") for sid, v in (data.get("sessions") or {}).items() if isinstance(v, dict) and v.get("name")}
        except (OSError, ValueError, AttributeError) as error:
            print(f"poll_hint report: cannot read {a.sessions}: {error}", file=sys.stderr)
            return 2
    paths = []
    for item in a.log:
        found = sorted(glob.glob(item)) if any(c in item for c in "*?[") else [item]
        if not found or not all(os.path.isfile(f) for f in found):
            print(f"poll_hint report: no log at {item}", file=sys.stderr)
            return 2
        paths += [f for f in found if f not in paths]
    reads, lines, calls, stops, stood = [], 0, 0, 0, 0.0
    for path in paths:
        with open(path, encoding="utf-8", errors="replace") as fh:
            for text in fh:
                try:
                    entry = json.loads(text)
                    when = datetime.datetime.fromisoformat(str(entry.get("ts")).replace("Z", "+00:00"))
                except (ValueError, AttributeError):
                    continue
                if since is not None and when < since:
                    continue
                lines += 1
                if entry.get("kind") not in ("result", "failure") or entry.get("tool") not in ("Bash", "PowerShell"):
                    continue
                command = audit_command(entry)
                took = entry.get("duration_ms")
                look = look_of(entry["tool"], {"command": command}, None, took / 1000 if isinstance(took, (int, float)) else None)
                stood += look["waits"] if look["waits"] >= LONG_WAIT else 0
                stops += look["waits"] >= LONG_WAIT
                calls += 1
                targets = read_targets(command)
                if targets:
                    reads.append((when.timestamp(), str(entry.get("session_id") or "unknown"), sorted(targets), look["only"]))
    reads.sort()
    per = {}
    for t, session, targets, only in reads:
        row = per.setdefault(session, {"reads": 0, "files": {}, "hints": 0, "again": 0, "last": {}, "recent": {}})
        row["reads"] += 1
        row["again"] += only and any(t - row["last"].get(x, -a.window) < a.window for x in targets)
        row["last"].update({x: t for x in targets})
        for target in targets:
            row["files"][target] = row["files"].get(target, 0) + 1
            times = [x for x in row["recent"].get(target, []) if t - x < a.window] + [t]
            if len(times) >= a.times:
                row["hints"] += 1
                times = []
            row["recent"][target] = times
    rows = []
    for session, row in sorted(per.items(), key=lambda kv: (-kv[1]["reads"], kv[0])):
        top = max(row["files"].items(), key=lambda kv: (kv[1], kv[0]))
        rows.append({"session": session, "name": names.get(session), "log_reads": row["reads"],
                     "files": len(row["files"]), "hints": row["hints"], "top_file": top[0], "top_reads": top[1]})
    total = {"sessions": len(rows), "log_reads": len(reads), "hints": sum(r["hints"] for r in rows), "lines": lines,
             "logs": len(paths), "since": since.isoformat(timespec="seconds") if since else "all"}
    again = sum(row["again"] for row in per.values())
    waste = {"calls": calls, "again": again, "again_percent": round(100 * again / calls, 1) if calls else 0, "waits": stops,
             "waits_percent": round(100 * stops / calls, 1) if calls else 0, "waited_minutes": round(stood / 60)}
    total["waste"] = waste
    if a.json:
        print(json.dumps({"sessions": rows, "total": total}, ensure_ascii=False, indent=1))
        return 0
    print(f"{'SESSION':38} {'NAME':12} {'READS':>6} {'FILES':>6} {'HINTS':>6}  MOST-READ FILE")
    for r in rows:
        print(f"{r['session'][:38]:38} {(r['name'] or '-')[:12]:12} {r['log_reads']:>6} {r['files']:>6} {r['hints']:>6}  "
              f"{r['top_file']} x{r['top_reads']}")
    print(f"POLL_WASTE: looked again at the same log within {a.window // 60} min: {again} of {calls} commands ({waste['again_percent']}%); "
          f"stood still in front for {LONG_WAIT} s or more: {stops} ({waste['waits_percent']}%), {waste['waited_minutes']} min")
    print("POLL_REPORT: " + " ".join(f"{k}={v}" for k, v in total.items() if k != "waste"))
    return 0


def runtime():
    spec = importlib.util.spec_from_file_location("dw_runtime", pathlib.Path(__file__).with_name("_runtime.py"))
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def note_run(event):
    """5.1.0 (KI-319): keep that this hook did run (tools/_runtime.py note_tool_use); never raises."""
    try:
        runtime().note_tool_use(event)
    except Exception:  # noqa: BLE001 - a record that cannot be kept never stops the hint
        pass


def main(argv=None):
    argv = sys.argv[1:] if argv is None else argv
    if argv[:1] == ["report"]:
        return report(argv[1:])
    sys.stdout.reconfigure(encoding="utf-8")  # before parse_args: --help prints during parsing
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--state-dir", default=os.path.join(tempfile.gettempdir(), "dw-poll-hint"))
    ap.add_argument("--window", type=int, default=600, help="seconds (default 600)")
    ap.add_argument("--times", type=int, default=3, help="reads of one file that bring the hint (default 3)")
    a = ap.parse_args(argv)
    try:
        event = json.loads(runtime().hook_text() or "{}")
        note_run(event)  # 5.1.0 (KI-319)
        if event.get("tool_name") not in LOOKS:
            return 0
        took = event.get("duration_ms")
        look = look_of(event["tool_name"], event.get("tool_input"), event.get("tool_response"),
                       took / 1000 if isinstance(took, (int, float)) and not isinstance(took, bool) else None)
        if not look["targets"] and not look["jobs"] and not look["made"] and look["waits"] < LONG_WAIT:
            return 0
        session, agent = str(event.get("session_id") or "unknown"), str(event.get("agent_id") or "")
        state_dir = pathlib.Path(a.state_dir)
        state_dir.mkdir(parents=True, exist_ok=True)
        state_file = state_dir / (hashlib.sha256((session + (f"/{agent}" if agent else "")).encode()).hexdigest()[:16] + ".json")
        try:
            state = json.loads(state_file.read_text(encoding="utf-8"))
        except (OSError, ValueError):
            state = {}
        state = state if isinstance(state, dict) and isinstance(state.get("looks", {}), dict) else {}
        here = str(event.get("cwd") or ".")

        def mark(target):
            try:
                info = os.stat(os.path.join(here, target))
            except (OSError, ValueError):
                return None
            return [info.st_size, info.st_mtime_ns]

        talk = str(event.get("transcript_path") or "")
        if agent and talk.endswith(".jsonl"):
            talk = os.path.join(talk[:-6], "subagents", f"agent-{agent}.jsonl")
        got = judge(state, look, time.time(), a.window, a.times, mark, lambda since, files: fresh_start(talk, since, files))
        dw_common().write_text_atomic(state_file, json.dumps(state))
        if got:
            minutes = a.window // 60
            text = (f"等完成通知：{minutes} 分鐘內第 {got[2]} 次讀 {', '.join(got[1])}。" if got[0] == "look" else
                    f"等完成通知：{minutes} 分鐘內第 2 次停在前面乾等（這次 {look['waits']:.0f} 秒）。")
            text += ("背景工作完成時會通知你；先做別的事或結束這一輪，不要再輪詢 log（L-041）。慢的檢查放背景；"
                     "要等到「死掉或卡住」也叫醒，用 tools/wait_for.py 放背景。")
            sys.stdout.reconfigure(encoding="utf-8")
            print(json.dumps({"hookSpecificOutput": {"hookEventName": "PostToolUse", "additionalContext": text}},
                             ensure_ascii=False))
    except Exception:  # a hint must never break the session
        pass
    return 0


if __name__ == "__main__":
    sys.exit(main())

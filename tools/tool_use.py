"""5.1.0 (KI-319): which tools a project really uses. An install only puts files in place; this keeps the record.

  python -I -X utf8 tools/tool_use.py [--repo DIR] [--config director_work.json]     print the section doctor.py prints

tools/TOOL_WHEN.json says when each tool is meant to run (hook, dispatch, stop, release, resume, setup, maintainer,
on_demand, library; a variant adds rows with "tool_when" in its adapters/<x>/VARIANT.json).

Nobody writes the record by hand. A hook that has read its input calls _runtime.note_tool_use(call): that notes the
hook itself and every tool a Bash / PowerShell command runs, whatever Python or wrapper runs it. One small file per tool
in <state folder>/tool_use/ (the state folder is runtime.stop_gate.state_dir, .dw_state beside director_work.json), so
two sessions never overwrite each other's line; a tool noted less than an hour ago is not written again.

  record(director, tool_name)         note one run; True when the note is there. Never raises, never waits.
  seen(director)                      {tool name: the last run, ISO time}; None when nothing was ever recorded
  tools_in(command, cwd=None)         the tools a command line runs (not the ones it only reads or names)
  from_audit(log)                     the same, read from the action log: runs from before the record existed
  from_conversations(director)        6.0.0 (KI-385): the same, read from the conversations of this project and its subagents
  every_tool(...)                     how long ago each tool of the table ran, all of them, also the ones that belong to no step
  due(director)                       what is due in the project's records: work nobody answered for, reviews, wake times
  unused(...) / lines(...)            what doctor.py, setup and install print. A note: nothing here is a failure.
  ledger_note(director, step)         run known_issues_check on the project's ledger, read only: one note, or None
  moments(...)                        6.1.0 (KI-560): each moment a hook can run at: is one of ours there, and when it last ran
  wired(settings)                     the tools the hooks of a settings file run; doctor names the ones with no run noted

A project that does not want a tool says so once, with a reason, in director_work.json:
  "tools_not_used": {"plan_check": "the plan is kept in the issue tracker"}
"""
import argparse
import datetime
import importlib.util
import json
import os
import pathlib
import re
import sys
import time

HERE = pathlib.Path(__file__).resolve().parent
TABLE = "TOOL_WHEN.json"
FOLDER = "tool_use"
WHENS = ("hook", "dispatch", "stop", "release", "resume", "setup", "maintainer", "on_demand", "library")
STEPS = {"dispatch": "before work is handed out", "stop": "before work is called done",
         "release": "before a version goes out", "resume": "after a restart or a compaction"}
AGAIN_SECONDS = 3600
LEDGER_LIMIT = 2_000_000
FILES_ONLY = "PASS only says the files are in place, not that the work uses them (PASS 只代表檔案到位，不代表已接進流程)"


def _load(name):
    spec = importlib.util.spec_from_file_location(f"dw_tool_use_{name}", HERE / f"{name}.py")
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def table(tools_dir=None):
    """{tool: {"when": ..., "via": [...]}}: the base table and the rows a variant adds. A table that cannot be read
    raises (OSError / ValueError); the callers that must not fail catch it."""
    folder = pathlib.Path(tools_dir) if tools_dir else HERE
    rows = dict(json.loads((folder / TABLE).read_text(encoding="utf-8-sig"))["tools"])
    if any(folder.parent.glob("adapters/*/VARIANT.json")):
        values, _ = _load("variant_info").variant_values("tool_when", folder)
        for more in values.values():
            rows.update(more if isinstance(more, dict) else {})
    return rows


# ---- the record ----

def state_folder(director):
    """<state folder>/tool_use of the project whose director_work.json is in (or would be in) `director`."""
    director = pathlib.Path(director)
    runtime, name = _load("_runtime"), None
    config = director / runtime.CONFIG_NAME
    if config.is_file():
        try:
            name = runtime.load_runtime(config)[0]["stop_gate"].get("state_dir")
        except (ValueError, KeyError, AttributeError):
            name = None
    return runtime.at(director, name or runtime.STATE_DIR_NAME) / FOLDER


def record(director, tool_name, now=None, kind=".txt"):
    """Note that tool_name (kind .event: a hook at that moment) ran in this project. Never raises and never waits: False when it could not be noted."""
    try:
        if not re.fullmatch(r"\w+", str(tool_name)) or not pathlib.Path(director).is_dir():
            return False
        folder = state_folder(director)
        path = folder / f"{tool_name}{kind}"
        moment = time.time() if now is None else now
        if path.is_file() and 0 <= moment - path.stat().st_mtime < AGAIN_SECONDS:
            return True
        _load("_runtime").ready_state_dir(folder.parent)
        folder.mkdir(exist_ok=True)
        stamp = datetime.datetime.fromtimestamp(moment, datetime.timezone.utc).isoformat(timespec="seconds")
        part = folder / f"{tool_name}.{os.getpid()}.tmp"
        try:
            part.write_text(stamp + "\n", encoding="utf-8")
            os.replace(part, path)  # one try: another session that writes the same note right now is as good
        finally:
            if part.exists():
                part.unlink()
        return True
    except Exception:  # noqa: BLE001 - a record is never worth a broken hook
        return False


def seen(director, kind=".txt"):
    """{tool: ISO time of the last run noted}, or None when this project has no record yet. Never raises."""
    try:
        folder = state_folder(director)
        if not folder.is_dir():
            return None
        found = {}
        for path in folder.glob("*" + kind):
            try:
                found[path.stem] = path.read_text(encoding="utf-8").strip()
            except (OSError, UnicodeDecodeError):
                found[path.stem] = "?"
        return found or None
    except Exception:  # noqa: BLE001
        return None


# ---- which tools a command line runs ----

WORD = re.compile(r'"((?:[^"\\]|\\.)*)"|' + r"'([^']*)'" + r"|(\r?\n|[;|&()]+)|([^\s\"';|&()]+)")
HEREDOC = re.compile(r"<<-?\s*(['\"]?)(\w+)\1[^\n]*\n.*?^\s*\2\s*$", re.S | re.M)
TOOL_FILE = re.compile(r"^(?:(.*)[\\/])?(\w+)\.py$", re.S)
# a first word that reads, copies, edits or names a file, and does not run it
ONLY_READS = re.compile(r"(?i)^(?:cat|bat|type|less|more|head|tail|sed|awk|grep|egrep|fgrep|rg|findstr|select-string|sls|gc|"
                        r"get-content|get-item|get-childitem|gci|get-filehash|ls|dir|ll|find|fd|stat|file|wc|diff|fc|cmp|git|"
                        r"gh|cp|copy|copy-item|mv|move|move-item|rm|del|remove-item|touch|chmod|echo|printf|write-output|"
                        r"write-host|code|vim|vi|nano|notepad|ruff|black|flake8|pyflakes|mypy|sha256sum|md5sum|test|\[|"
                        r"test-path|resolve-path|tar|zip)(?:\.exe)?$")
NOT_A_RUN = {"py_compile", "compileall", "pyflakes", "ruff", "black", "mypy", "flake8", "ast", "tokenize"}
INNER = {"-c", "-lc", "-ic", "-command", "-encodedcommand", "/c", "/k"}


def _parts(command):
    """Simple commands of a line: lists of words (quotes taken off). Good enough for a note; it decides nothing."""
    words = []
    for found in WORD.finditer(HEREDOC.sub("\n", command)):
        double, single, cut, plain = found.groups()
        if cut is not None:
            yield words
            words = []
        else:
            words.append(next(w for w in (double, single, plain) if w is not None))
    yield words


def tools_in(command, cwd=None, rows=None, depth=0):
    """Names of the rules' tools a Bash / PowerShell command runs, in order. The Python, the launcher or the wrapper
    in front of the file does not matter; a command that only reads, copies or names the file is no run."""
    rows = table() if rows is None else rows
    found, here = [], str(cwd or "")
    for words in _parts(command if isinstance(command, str) else ""):
        while words and (re.match(r"^\w+=", words[0]) or words[0] in ("sudo", "env", "time", "nohup", "exec", "&", "then", "do", "!")):
            words = words[1:]
        if not words:
            continue
        first = re.split(r"[\\/]", words[0])[-1]
        if first.lower() in ("cd", "pushd", "set-location", "sl", "chdir") and len(words) > 1:
            here = words[-1]
            continue
        if ONLY_READS.match(first):
            continue
        for before, word in zip([""] + words, words):
            if before.lower() in INNER and " " in word.strip() and depth < 3:
                found += [n for n in tools_in(word, here, rows, depth + 1) if n not in found]
                continue
            if before == "-m" and word in NOT_A_RUN:
                break
            match = TOOL_FILE.match(word)
            if not match or match.group(2) not in rows or match.group(2) in found:
                continue
            folder = match.group(1) if match.group(1) is not None else here
            where = pathlib.Path(str(cwd or ""), here, folder)  # 6.0.0 (KI-367): what is in the folder says it, not its name
            if where.is_absolute() and where.is_dir():
                if not (where / "_runtime.py").is_file():
                    continue  # not the rules' tools: a project's own file of the same name
            elif re.split(r"[\\/]", folder.rstrip("\\/"))[-1] != "tools":
                continue
            found.append(match.group(2))
    return found


def note_call(call, director, hook=None):
    """What _runtime.note_tool_use does once it knows the project: the hook itself, and the tools its command runs."""
    if hook:
        record(director, hook)
        if isinstance(call, dict) and call.get("hook_event_name"):
            record(director, call["hook_event_name"], kind=".event")
    tool_input = call.get("tool_input") if isinstance(call, dict) else None
    command = tool_input.get("command") if isinstance(tool_input, dict) else None
    if isinstance(command, str) and ".py" in command:
        for name in tools_in(command, call.get("cwd")):
            record(director, name)


def from_audit(log, rows=None):
    """{tool: ISO time} from the action log: the runs the hooks logged before this record existed. {} on any problem.
    A line keeps 500 characters of a command, so a long one can hide a run; it never makes one up."""
    found = {}
    try:
        rows = table() if rows is None else rows
        with open(log, encoding="utf-8", errors="replace") as lines_of:
            for line in lines_of:
                if not line.startswith("{"):
                    continue
                if "audit_log" not in found or ".py" in line or '"decision"' in line:
                    try:
                        entry = json.loads(line)
                    except ValueError:
                        continue
                    stamp = str(entry.get("ts") or "?")
                    found["audit_log"] = stamp
                    if entry.get("kind") == "decision":
                        found["hook_guard"] = stamp
                        continue  # stopped or asked about: not a run
                    if entry.get("tool") not in ("Bash", "PowerShell", "Monitor"):
                        continue
                    text = str(entry.get("input") or "")
                    try:
                        text = json.loads(text)["command"]
                    except (ValueError, KeyError, TypeError):
                        text = re.sub(r'^\{"command":\s*"', "", text).replace('\\"', '"').replace("\\\\", "\\")
                    for name in tools_in(text, rows=rows):
                        found[name] = stamp
    except Exception:  # noqa: BLE001
        pass
    return found


READ_SECONDS, OLD = 20, 30  # KI-385: how long doctor reads conversations; a tool not run for that many days is named


def from_conversations(director, days=90, seconds=READ_SECONDS, projects=None, keep=False):
    """({tool: ISO time}, conversations read, conversations not read) of this project, newest first, for SECONDS at most: what ran is in there
    whether or not a hook kept a record. Only a Bash / PowerShell call counts, not a name in a text. A conversation that did not grow since
    it was read is not read again (tool_talks.json); KEEP writes that book, so the next run goes on where this one stopped."""
    found, rows, read, left = {}, table(), 0, 0
    book, told = {}, state_folder(director).parent / "tool_talks.json"
    try:
        book = json.loads(told.read_text(encoding="utf-8"))
    except (OSError, ValueError):
        pass
    try:
        doctor, guard = _load("doctor"), _load("hook_guard")
        root = pathlib.Path(projects) if projects else pathlib.Path(os.environ.get("CLAUDE_CONFIG_DIR") or pathlib.Path.home() / ".claude") / "projects"
        home = pathlib.Path(director).parent
        names = {doctor.project_folder_name(p) for p in (home, os.path.realpath(home))}
        begun, since = time.time(), time.time() - days * 86400
        folders = [p for p, called in guard.transcript_folders(root) if any(c == n or c.startswith(n + "-") for n in names for c in called)]
        files = sorted(((p.stat().st_mtime, p.stat().st_size, p) for f in folders for p in f.rglob("*.jsonl")), reverse=True)
        for stamp, size, path in files:
            if stamp < since:
                break
            at, here = book.get(str(path)) or [0, {}]
            at, here = (at, here) if at <= size else (0, {})
            whole = at >= size
            if not whole and time.time() - begun > seconds:
                left += 1
                continue
            with open(path, "rb") as handle:
                handle.seek(at)
                for line in handle:
                    if time.time() - begun > seconds:
                        break
                    if not line.endswith(b"\n"):
                        whole = True  # the line being written now
                        break
                    at += len(line)
                    if b".py" not in line or b'"tool_use"' not in line or b'"command"' not in line or b'"api-request-blob"' in line[:400]:
                        continue
                    try:
                        entry = json.loads(line)
                        content = entry["message"]["content"]
                    except (ValueError, KeyError, TypeError):
                        continue
                    for part in content if isinstance(content, list) else []:
                        given = part.get("input") if isinstance(part, dict) and part.get("name") in ("Bash", "PowerShell") else None
                        for name in tools_in(given.get("command"), entry.get("cwd"), rows) if isinstance(given, dict) else ():
                            here[name] = max(here.get(name, ""), str(entry.get("timestamp") or ""))
            book[str(path)] = [at, here]
            for name, when in here.items():
                found[name] = max(found.get(name, ""), when)
            whole = whole or at >= size
            read, left = read + whole, left + (not whole)
        if keep and told.parent.is_dir():
            _load("_common").write_json_atomic(told, book, indent=None)
    except Exception:  # noqa: BLE001 - what was not read is said by the two numbers
        pass
    return found, read, left


def every_tool(director, config=None, audit=None, now=None, projects=None, seconds=READ_SECONDS, keep=False):
    """The lines about all tools of the table, by how long ago each ran. A library is loaded by others and leaves no trace: said, not counted
    as never used."""
    try:
        rows, no_use = table(), decided(config)
        talked, read, left = from_conversations(director, seconds=seconds, projects=projects, keep=keep)
        used, today = {}, now or datetime.datetime.now(datetime.timezone.utc)
        for source in (from_audit(audit, rows) if audit else {}, seen(director) or {}, talked):
            for name, stamp in source.items():
                used[name] = max(used.get(name, ""), stamp)
        parse, groups = _load("_runtime").parse_iso, {"never": {}, "long": {}}
        ran = quiet = 0
        for name, row in sorted(rows.items()):
            when = row.get("when")
            if name in no_use or when == "library" and name not in used:
                quiet += when == "library"
                continue
            stamp = parse(used.get(name) or "")
            days = (today - stamp).days if stamp else None
            if days is not None and days <= OLD:
                ran += 1
                continue
            groups["never" if days is None else "long"].setdefault(when, []).append(name if days is None else f"{name}（{days} 天前）")
        total = lambda kind: sum(len(v) for v in groups[kind].values())  # noqa: E731
        out = [f"NOTE                     tool use: 全部 {len(rows)} 支：{ran} 支 {OLD} 天內跑過，{total('long')} 支更久以前，{total('never')} 支沒看到跑過"
               f"，{quiet} 支是別的工具載入的（看不出來）；看了 {read} 份對話紀錄" + (f"，還有 {left} 份沒看" if left else "") + ("" if read else "（沒有可看的）")]
        for kind, words in (("long", f"超過 {OLD} 天"), ("never", "沒看到跑過")):
            out += [f"{'':25}{words} {when}: {', '.join(names)}" for when, names in sorted(groups[kind].items())]
        return out
    except Exception as error:  # noqa: BLE001 - a note never stops what prints it
        return [f"NOTE                     tool use: 全部工具沒查（{type(error).__name__}）"]


def due(director, config=None, now=None):
    """["~ WARN DUE ..."] of what the project's own records say is due: work handed out that nobody answered for, the review of a changed
    setting, a wake time that went by. [] when nothing is; what cannot be read is said."""
    out, now = [], now or datetime.datetime.now().astimezone()
    now = now if now.tzinfo else now.astimezone()

    def look(what, find):
        try:
            found = find()
            if found:
                out.append(f"~ WARN DUE_{what[0]} {'、'.join(found[:5])}{f' 等 {len(found)} 項' if len(found) > 5 else ''}：{what[1]}")
        except Exception as error:  # noqa: BLE001
            out.append(f"~ NOTE DUE_{what[0]} 沒查（{type(error).__name__}）")
    director = pathlib.Path(director)
    log = director / "DIRECTOR_LOG.md"
    text = log.read_text(encoding="utf-8", errors="replace") if log.is_file() else ""
    look(("ACK", "派出去過了回報時間還沒有 ACK／DONE：去看它做到哪，記一行"), lambda: [wo for wo, _ in _load("dispatch_check").overdue(text, now, state_folder(director).parent)])
    look(("REVIEW", "設定改動的複查到期：看有沒有效，記一行 CHECKED"), lambda: [item for item, _ in _load("rule_hints").due_reviews(text.splitlines(), now)])

    def timers():
        gate, runtime = _load("stop_gate"), _load("_runtime")
        settings, base = runtime.load_runtime(str(config or director / "director_work.json"))
        path = gate.timer_path(settings, base)
        found = gate.read_timers(path)[0] if path else None
        return [str(t.get("id")) for t in found or [] if gate.overdue_timer(t, now)]
    if (director / "director_work.json").is_file():
        look(("TIMER", "叫醒時間過了超過一天還沒處理：做掉或取消（stop_gate.py timer）"), timers)
    return out


def wired(settings, rows=None):
    """KI-318: {tool: [event, ...]} for the rules' tools the hooks of a settings file (its data) run."""
    rows, out = table() if rows is None else rows, {}
    events = settings.get("hooks") if isinstance(settings, dict) else None
    for event, entries in (events if isinstance(events, dict) else {}).items():
        for entry in entries if isinstance(entries, list) else []:
            for hook in (entry.get("hooks") if isinstance(entry, dict) else None) or []:
                for name in re.findall(r"(\w+)\.py\b", str(hook.get("command", "")) if isinstance(hook, dict) else ""):
                    if name in rows and event not in out.setdefault(name, []):
                        out[name].append(event)
    return out


# what a project without a hook there goes without, and the option of setup_project_settings.py that puts it in (Claude Code; a variant names its own)
MOMENTS = {"SessionStart": ("開場", "不會自動交進度", "--resume-inject 進度檔"), "UserPromptSubmit": ("使用者說話後", "不提醒換了語言", "--lang-hook"),
           "PreToolUse": ("動手前", "危險動作不會先停", "--hooks"), "PostToolUse": ("動手後", "不記行動紀錄、不查外來內容", "--audit-log 紀錄檔 --inject-scan"),
           "PreCompact": ("壓縮前", "不提醒摘要要留什麼", "--resume-inject 進度檔"), "Stop": ("收工前", "沒做完也不會被叫回來", "--stop-gate")}


def moments(director, settings, listed=(), wrapper=None):
    """KI-560: files in place say nothing about being called. listed: the "hooks" rows of a variant, which then name the moments; wrapper: the
    project's own program around the guard. Facts for a reader; nothing here is a failure."""
    rows, stamps, tools = table(), seen(director, ".event") or {}, seen(director) or {}
    own = {pathlib.PurePosixPath(str(r.get("path"))).stem for r in listed} | ({pathlib.Path(wrapper).stem} if wrapper else set())
    off, there = any(isinstance(d, dict) and d.get("disableAllHooks") is True for d in settings), {}
    for data in settings:
        events = data.get("hooks") if isinstance(data, dict) else None
        for event, entries in (events if isinstance(events, dict) else {}).items():
            names = re.findall(r"([\w-]+)\.py\b", json.dumps(entries, ensure_ascii=False))
            there[event] = list(dict.fromkeys(there.get(event, []) + names))
    wanted = {r["event"]: (MOMENTS.get(r["event"], ("", "", ""))[0], "這一版在這時做的事都不會做", r.get("repair") or "") for r in listed if r.get("event")} or MOMENTS
    out, count = [], 0
    for event, (when, lost, how) in wanted.items():
        ours = [] if off else [n for n in there.get(event, []) if n in rows or n in own]
        others = [n for n in there.get(event, []) if n not in ours]
        name = f"{when} {event}".strip()
        if not ours:
            instead = f"DW 的沒接，那裡是專案自己的 {'、'.join(others)}，有沒有做同樣的事這裡看不出來" if others and not off else f"沒接，{lost}"
            out.append(f"{name}：{instead}" + (f"；接上：{how}" if how else ""))
            continue
        count += 1
        # a record from before 6.1.0 has no moments: a tool that runs at this one only tells the same
        last = max([stamps.get(event, "")] + [tools.get(n, "") for n in ours if sum(n in v for v in there.values()) == 1])
        at = _load("_runtime").parse_iso(last)
        out.append(f"{name}：接了（{'、'.join(ours)}），" + (f"最近一次 {at.astimezone():%Y-%m-%d %H:%M}" if at else "還沒看到觸發過"))
    head = f"{len(wanted)} 個時機接了 {count} 個" + ("；設定裡 disableAllHooks 是 true，全部不會跑" if off else "") + "（檔案在不代表有接；時間最多差 1 小時" + ("" if listed else "；接上用 setup_project_settings.py 的選項") + "）"
    return ["NOTE                     hooks: " + head] + [f"{'':25}{line}" for line in out]


# ---- what is printed ----

def decided(config):
    """{tool: reason} of `tools_not_used` in director_work.json; a row without a reason does not count."""
    try:
        data = json.loads(pathlib.Path(config).read_text(encoding="utf-8-sig")) if config else {}
        rows = data.get("tools_not_used") if isinstance(data, dict) else None
        return {str(k): " ".join(v.split()) for k, v in rows.items() if isinstance(v, str) and v.strip()} \
            if isinstance(rows, dict) else {}
    except (OSError, ValueError):
        return {}


def unused(used, installed, rows, no_use=()):
    """{step: ([never run], [not installed])} for the tools that belong to a step. used: a set, or None (no record)."""
    out = {}
    for step in STEPS:
        idle, absent = [], []
        for name, row in sorted(rows.items()):
            if row.get("when") != step or name in no_use:
                continue
            if name not in installed:
                absent.append(name)
            elif used is not None and not ({name, *row.get("via", ())} & set(used)):
                idle.append(name)
        out[step] = (idle, absent)
    return out


def tools_folder(*places):
    """The first of these folders that is the rules' tools/ folder, else the one this file is in."""
    for place in places:
        if place and (pathlib.Path(place) / "_runtime.py").is_file():
            return pathlib.Path(place)
    return HERE


def by_hand(rows, installed, no_use=()):
    """{step: tools} somebody has to run before work goes out and before it is called done, when no hook does it. A tool another
    one of the same step runs along is left out."""
    return {step: [name for name, row in sorted(rows.items()) if row.get("when") == step and name in installed and name not in no_use
                   and not any((rows.get(v) or {}).get("when") == step and v in installed for v in row.get("via", ()))]
            for step in ("dispatch", "stop")}


def no_hook(settings, rows, config=None):
    """Whether these settings run no hook of the rules (KI-385): then nothing is noted and nothing reminds anybody."""
    if any(isinstance(data, dict) and data.get("disableAllHooks") is True for data in settings):
        return True
    try:
        own = json.loads(pathlib.Path(config).read_text(encoding="utf-8-sig")).get("guard_wrapper") if config else None
    except (OSError, ValueError, AttributeError):
        own = None
    return not own and not any(wired(data, rows) for data in settings)


def lines(director, config=None, tools_dir=None, audit=None, settings=None):
    """The section doctor.py, setup and install print: notes only, [] when there is nothing to say. Never raises.
    settings: the data of the settings files that apply, for the hooks that are wired and have no run noted (KI-318), and to
    say so when there is none (6.0.0, KI-385); None: not looked at."""
    try:
        rows = table()
        folder = pathlib.Path(tools_dir) if tools_dir else tools_folder(pathlib.Path(director) / "tools")
        installed = {p.stem for p in folder.glob("*.py")}
        no_use = decided(config)
        used = dict(from_audit(audit, rows)) if audit else {}
        used.update(seen(director) or {})
        known = bool(used)
        left = unused(used if known else None, installed, rows, no_use)
        out = []
        idle = sum(len(v[0]) for v in left.values())
        if settings is not None and no_hook(settings, rows, config):  # 6.0.0 (KI-385)
            out.append("NOTE                     tool use: " + ("使用紀錄不會再增加" if known else "沒有使用紀錄") + "，因為沒裝 hook"
                       "：看不出工具是沒跑還是沒記到，也沒有東西會提醒。下列工具要由總監自己安排")
            out += [f"{'':25}{'派工前' if step == 'dispatch' else '收工前'} ({step}): {', '.join(names)}"
                    for step, names in by_hand(rows, installed, no_use).items() if names]
        if not known:
            out = out or ["NOTE                     tool use: no record yet; it starts with the next command or hook of a session here"]
        elif idle:
            out.append(f"NOTE                     tool use: {idle} tool(s) that belong to a step were never run in this project")
            out += [f"{'':25}{step} ({STEPS[step]}): {', '.join(v[0])}" for step, v in left.items() if v[0]]
        quiet = {}
        for data in (settings or ()) if known else ():
            for name, events in wired(data, rows).items():
                if name not in used and name not in no_use:
                    quiet.setdefault(name, []).extend(e for e in events if e not in quiet.get(name, []))
        if quiet:
            out.append("NOTE                     tool use: wired as a hook, no run noted so far: "
                       + ", ".join(f"{name} ({', '.join(events)})" for name, events in sorted(quiet.items()))
                       + "; its event may not have come yet (a fact, no error)")
        absent = sum(len(v[1]) for v in left.values())
        if absent:
            out.append(f"NOTE                     tool use: {absent} tool(s) that belong to a step are not installed")
            out += [f"{'':25}{step} ({STEPS[step]}): {', '.join(v[1])}" for step, v in left.items() if v[1]]
        if (known and idle) or absent:
            out.append(f'{"":25}no error; one this project does not need: "tools_not_used": {{"<name>": "<reason>"}} in '
                       "director_work.json")
        if no_use:
            out.append("NOTE                     tool use: decided not to use: "
                       + "; ".join(f"{name} ({reason})" for name, reason in sorted(no_use.items())))
        return out
    except Exception as error:  # noqa: BLE001 - a note never stops what prints it
        return [f"NOTE                     tool use: not checked ({type(error).__name__})"]


def after_install(director, config=None, tools_dir=None):
    """What setup and install print before their last line once the files are in place."""
    return [f"NOTE                     {FILES_ONLY}", *lines(director, config, tools_dir)]


# ---- checks that can run by themselves ----

def ledger_note(director, step, config=None, once=True):
    """Run known_issues_check on <director>/KNOWN_ISSUES.md (read only) and say in one note what is still open, so a
    dispatch or a release does not have to remember to ask. None: no ledger, nothing open, the project does not use the
    check, or (once) the same note was already given for this step. Never raises, never blocks."""
    try:
        director = pathlib.Path(director)
        ledger = director / "KNOWN_ISSUES.md"
        if not ledger.is_file() \
                or "known_issues_check" in decided(config or director / "director_work.json"):
            return None
        size = ledger.stat().st_size
        if size > LEDGER_LIMIT:  # 6.0.0 (KI-423): too long to read at every step is said, never silence
            return (f"~ NOTE KNOWN_ISSUES {step}: NOT_CHECKED，{ledger.name} 有 {size / 1e6:.1f} MB，超過 {LEDGER_LIMIT / 1e6:.0f} MB，"
                    "這裡沒有讀，不知道還有幾項沒做完；把結案的列搬去封存檔，或自己跑 known_issues_check.py")
        check = _load("known_issues_check")
        try:
            problems, _, _, rows = check.check_ledger(ledger)
        except ValueError as error:
            problems, rows = [str(error)], []
        record(director, "known_issues_check")
        left = [row["id"] for row in check.open_rows(rows)]
        if not left and not problems:
            return None
        text = f"~ NOTE KNOWN_ISSUES {step}: {len(left)} open"
        text += f" ({', '.join(left[:10])}{', ...' if len(left) > 10 else ''})" if left else ""
        text += f"; {len(problems)} row(s) to repair, first: {' '.join(problems[0].split())[:160]}" if problems else ""
        text += f" [{ledger.name}; known_issues_check.py shows all]"
        if once:
            said = state_folder(director).parent / f"known_issues_{re.sub(r'[^a-z]', '', step.lower())}.txt"
            try:
                if said.is_file() and said.read_text(encoding="utf-8") == text:
                    return None
                said.write_text(text, encoding="utf-8")
            except (OSError, UnicodeDecodeError):
                pass
        return text
    except Exception:  # noqa: BLE001
        return None


def main(argv=None):
    sys.stdout.reconfigure(encoding="utf-8")
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--repo", default=".", help="a folder of the project (default: the current one)")
    ap.add_argument("--config", help="its director_work.json (default: found as setup and doctor find it)")
    a = ap.parse_args(argv)
    runtime = _load("_runtime")
    try:
        config = runtime.config_for(a.repo, a.config)
    except ValueError as error:
        print(f"TOOL_USE: NOT_RUN {error}")
        return 2
    home = runtime.tool_home(a.repo, config)
    if home is None:
        print("TOOL_USE: NOT_RUN no director_work.json and no DIRECTOR folder here")
        return 2
    said = lines(home, config)
    print("\n".join(said) if said else "every tool that belongs to a step was run")
    print("\n".join([*every_tool(home, config, seconds=60, keep=True), *due(home)]))  # 6.0.0 (KI-385, KI-386)
    print(f"TOOL_USE: {'NOTE' if said else 'OK'} recorded={len(seen(home) or {})}")
    return 0


if __name__ == "__main__":
    sys.exit(main())

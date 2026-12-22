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
  unused(...) / lines(...)            what doctor.py, setup and install print. A note: nothing here is a failure.
  ledger_note(director, step)         run known_issues_check on the project's ledger, read only: one note, or None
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


def record(director, tool_name, now=None):
    """Note that tool_name ran in this project. Never raises and never waits: False when it could not be noted."""
    try:
        if not re.fullmatch(r"\w+", str(tool_name)) or not pathlib.Path(director).is_dir():
            return False
        folder = state_folder(director)
        path = folder / f"{tool_name}.txt"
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


def seen(director):
    """{tool: ISO time of the last run noted}, or None when this project has no record yet. Never raises."""
    try:
        folder = state_folder(director)
        if not folder.is_dir():
            return None
        found = {}
        for path in folder.glob("*.txt"):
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
        elif not known:
            out.append("NOTE                     tool use: no record yet; it starts with the next command or hook of a "
                       "session here")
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
        if not ledger.is_file() or ledger.stat().st_size > LEDGER_LIMIT \
                or "known_issues_check" in decided(config or director / "director_work.json"):
            return None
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
    print(f"TOOL_USE: {'NOTE' if said else 'OK'} recorded={len(seen(home) or {})}")
    return 0


if __name__ == "__main__":
    sys.exit(main())

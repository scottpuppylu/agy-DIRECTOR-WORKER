"""Usage stop line (4.0.0 N3): read the quota use in percent, remind at the wrap-up line, block new heavy work at the
stop line.

  python -I -X utf8 tools/usage_line.py check  [--config CFG] [--usage-file F | --stdin]
  python -I -X utf8 tools/usage_line.py record [--config CFG] [--usage-file F]       (stdin JSON -> the usage file)
  python -I -X utf8 tools/usage_line.py account [--config CFG]                       (4.0.0 B8c: which account, which file)
  python -I -X utf8 tools/usage_line.py wrap-up [--config CFG] [--repo DIR] [--po-note TEXT ...] [--po-source SRC]
                                                [--force] [--dry-run]                (4.0.0 B8c)
  python -I -X utf8 tools/usage_line.py --hook pre-tool [--config CFG] [--usage-file F] [--hook-format exit2|json]

Usage comes from a JSON file (runtime.usage.file in director_work.json, or --usage-file) or from stdin (check --stdin).
The field names are not fixed: runtime.usage.fields maps five_hour_pct / week_pct (and five_hour_reset / week_reset)
to dotted paths in that JSON; the defaults are the Claude statusline names (rate_limits.five_hour.used_percentage ...).
A variant whose platform writes other names changes the map, not the code. The highest mapped percent counts.
`record` stores a platform's stdin JSON (for example from a statusline command) in the usage file, atomically.
5.1.0 (KI-337): `record --status-settings FILE` (repeatable) then runs the statusLine command of the first FILE that has
one (a settings JSON of the user), with the same stdin, and prints what it prints, so a project status line does not hide
the user's own. A command that runs this tool again is skipped; without a command, or when it fails or takes over 5 s, the
USAGE_RECORDED line is printed as before.

Accounts (4.0.0 B8c): runtime.usage.accounts maps account name -> usage file; the current name is the first line of
runtime.usage.account_file or the environment variable runtime.usage.account_env. Only the platform knows which
account is in use, so when accounts is set and the name is unknown or has no file, usage is UNKNOWN (never a guess,
never the other account's file). `account` prints `ACCOUNT: <name> usage_file=<file>` or `ACCOUNT: NOT_AVAILABLE ...`.

Lines (runtime.usage.warn_pct / stop_pct, default 80 / 85; the one place they are set):
  check     prints `USAGE: <pct>% (five_hour=.. week=..)` and `USAGE_LINE: OK|WRAP_UP|STOP|OVER_EXEMPT`; exit 0, or 1 at
            STOP / OVER_EXEMPT
            unreadable or no mapped field: `~ WARN USAGE_UNKNOWN <why>` and `USAGE_LINE: UNKNOWN`, exit 0 (never blocks)
            4.0.0 B9a: a window whose mapped reset time (five_hour_reset / week_reset) has passed is left out;
            when every window is left out the state is UNKNOWN (never blocks, never a legal stop for stop_gate)
  pre-tool  at or over stop_pct a call whose command matches runtime.usage.heavy_patterns (regex list) is blocked;
            at or over warn_pct every call gets a wrap-up reminder; unknown usage prints the WARN and passes.
            6.0.0 (KI-442): the same why is said once in a conversation (and to each subagent); again when the why is another one or the
            usage could be read in between. A call that names no session is told every time.
Exemption cap (4.0.0 B8c, runtime.usage.exempt_pct, default none): wrap-up work past the stop line may use at most
exempt_pct more points. check prints `USAGE_EXEMPT: ...` (how much is left); at stop_pct + exempt_pct the state is
OVER_EXEMPT and pre-tool blocks every call except reading tools, writes to the wrap-up state file and the commands in
runtime.usage.final_allow (4.0.0 B9a: the state file is matched by its whole path, a relative target taken from
the call's cwd; the same file name in another folder does not pass). exempt_pct must be > 0 and
stop_pct + exempt_pct <= 100 (else check: INVALID, exit 2; pre-tool: a WARN and no cap).
wrap-up (4.0.0 B8c) runs at WRAP_UP or later (or with --force): it writes each --po-note under `## <po_heading>` in
runtime.wrap_up.state_file as `- <time> <text> source=<src|NONE>` and makes a temporary commit of the own work tree
(git -C --repo, default the config folder): add = tracked (git add -u) or all (git add -A); never push, never
--no-verify; refuses during a merge / rebase / cherry-pick / revert and on a detached HEAD. --dry-run prints
WOULD_WRITE / WOULD_COMMIT and changes nothing. Last line `WRAP_UP: DONE|DRY_RUN|NOT_NEEDED|PARTIAL` (PARTIAL: exit 1).
Exit 2 for a bad config or bad arguments in check / record / wrap-up.
"""
import argparse
import importlib.util
import json
import os
import pathlib
import re
import shutil
import subprocess
import sys
import tempfile

READ_TOOLS = ("Read", "Glob", "Grep", "LS", "NotebookRead")
UNKNOWN_SAID = "usage_unknown.json"
WRAP_STATES = ("WRAP_UP", "STOP", "OVER_EXEMPT")


def sibling(name):
    spec = importlib.util.spec_from_file_location(f"dw{name}", pathlib.Path(__file__).with_name(f"{name}.py"))
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


rt = sibling("_runtime")


def read_usage(path=None, text=None):
    """(data, why): the usage JSON object, or (None, why it cannot be read)."""
    if text is None:
        if path is None:
            return None, "no usage source (runtime.usage.file or --usage-file)"
        try:
            text = pathlib.Path(path).read_text(encoding="utf-8-sig")
        except OSError as error:
            return None, f"cannot read {pathlib.Path(path).name}: {type(error).__name__}"
    try:
        data = json.loads(text)
    except ValueError:
        return None, "not JSON"
    return (data, None) if isinstance(data, dict) else (None, "not a JSON object")


# ---- 4.0.0 B8c: accounts ----

def current_account(settings, base):
    """(name, None) or (None, why): the account in use, from account_file (first line) or account_env."""
    usage = settings["usage"]
    if usage.get("account_file"):
        path = rt.at(base, usage["account_file"])
        try:
            lines = path.read_text(encoding="utf-8-sig").splitlines()
        except OSError as error:
            return None, f"cannot read runtime.usage.account_file {path.name}: {type(error).__name__}"
        if lines and lines[0].strip():
            return lines[0].strip(), None
    if usage.get("account_env"):
        name = os.environ.get(str(usage["account_env"]), "").strip()
        if name:
            return name, None
    return None, "current account unknown (runtime.usage.account_file / account_env unset or empty)"


def usage_source(settings, base, usage_file=None):
    """(path or None, account or None, why or None): where this session's usage is read. --usage-file wins; with
    runtime.usage.accounts set, only the current account's own file counts (no fallback to usage.file)."""
    if usage_file:
        return pathlib.Path(usage_file), None, None
    accounts = settings["usage"].get("accounts")
    if accounts:
        if not isinstance(accounts, dict):
            return None, None, "runtime.usage.accounts must map account name -> usage file"
        name, why = current_account(settings, base)
        if name is None:
            return None, None, why
        if not accounts.get(name):
            return None, name, f"account {name!r} has no usage file in runtime.usage.accounts"
        return rt.at(base, accounts[name]), name, None
    return rt.at(base, settings["usage"]["file"]), None, None


def load_source(settings, base, usage_file=None):
    """(data, why) for this session's usage source."""
    path, _account, why = usage_source(settings, base, usage_file)
    return (None, why) if why else read_usage(path)


def percent(value):
    if isinstance(value, bool) or not isinstance(value, (int, float)):
        if isinstance(value, str):
            try:
                value = float(value.strip().rstrip("%"))
            except ValueError:
                return None
        else:
            return None
    return float(value) if 0 <= value <= 1000 else None


def exempt_cap(usage):
    """(cap percent or None, error or None) from runtime.usage.exempt_pct."""
    exempt = usage.get("exempt_pct")
    if exempt is None:
        return None, None
    if isinstance(exempt, bool) or not isinstance(exempt, (int, float)) or exempt <= 0:
        return None, f"runtime.usage.exempt_pct must be a number above 0, got {exempt!r}"
    if usage["stop_pct"] + exempt > 100:
        return None, f"runtime.usage.stop_pct + exempt_pct must be <= 100, got {usage['stop_pct']}+{exempt}"
    return usage["stop_pct"] + exempt, None


def window_passed(data, usage, name, now):
    """4.0.0 B9a: True when the window's mapped reset time (five_hour_reset / week_reset) is readable and not after
    now: its percent belongs to a window that is over, so it is not a reading of the current use."""
    dotted = usage["fields"].get(name.replace("_pct", "_reset"))
    if not dotted:
        return False
    moment = sibling("reset_time").parse_reset(rt.dig(data, dotted))
    return moment is not None and moment <= now


def evaluate(data, settings, now=None):
    """{"pct": highest or None, "parts": {name: pct}, "state": OK|WRAP_UP|STOP|OVER_EXEMPT|UNKNOWN, "why": text,
    "cap": exemption cap or None}. 4.0.0 B9a: a window whose reset time has passed is left out; when every mapped
    window is left out the state is UNKNOWN (never blocks, never a legal stop)."""
    usage = settings["usage"]
    if data is None:
        return {"pct": None, "parts": {}, "state": "UNKNOWN", "why": "no data", "cap": None}
    now = now or rt.now_utc()
    parts, passed = {}, []
    for name in ("five_hour_pct", "week_pct"):
        dotted = usage["fields"].get(name)
        if dotted:
            got = percent(rt.dig(data, dotted))
            if got is not None:
                if window_passed(data, usage, name, now):
                    passed.append(name.replace("_pct", ""))
                    continue
                parts[name] = got
    if not parts:
        why = (f"reset time passed ({', '.join(passed)}): the stored percent is from a window that is over"
               if passed else "no mapped percent field (runtime.usage.fields)")
        return {"pct": None, "parts": {}, "state": "UNKNOWN", "why": why, "cap": None}
    top = max(parts.values())
    state = "STOP" if top >= usage["stop_pct"] else "WRAP_UP" if top >= usage["warn_pct"] else "OK"
    cap = exempt_cap(usage)[0]
    if cap is not None and top >= cap:
        state = "OVER_EXEMPT"
    return {"pct": top, "parts": parts, "state": state, "why": None, "cap": cap}


def describe(result):
    if result["state"] == "UNKNOWN":
        return [f"~ WARN USAGE_UNKNOWN {result['why']}; nothing is blocked", "USAGE_LINE: UNKNOWN"]
    parts = " ".join(f"{k.replace('_pct', '')}={v:g}" for k, v in result["parts"].items())
    out = [f"USAGE: {result['pct']:g}% ({parts})"]
    cap = result.get("cap")
    if cap is not None and result["state"] in ("STOP", "OVER_EXEMPT"):
        left = max(0.0, cap - result["pct"])
        out.append(f"USAGE_EXEMPT: wrap-up work may run up to {cap:g}%; {left:g} point(s) left")
    return out + [f"USAGE_LINE: {result['state']}"]


def note_stop(data, result, settings, base, now=None):
    """6.0.0 (KI-386): keep from when until which reset the usage line stops work (usage_stops.json), so dispatch_check.py does not count
    those hours against a worker. No reset time known: nothing kept. Never raises."""
    try:
        if result["state"] not in ("STOP", "OVER_EXEMPT"):
            return
        usage, now = settings["usage"], now or rt.now_utc()
        ends = [sibling("reset_time").parse_reset(rt.dig(data, dotted)) for name, pct in result["parts"].items() if pct >= usage["stop_pct"]
                and (dotted := usage["fields"].get(name.replace("_pct", "_reset")))]
        ends = [e for e in ends if e and e > now]
        if not ends:
            return
        folder = rt.at(base, settings["stop_gate"]["state_dir"])
        path = folder / sibling("dispatch_check").STOPS
        try:
            kept = json.loads(path.read_text(encoding="utf-8"))
        except (OSError, ValueError):
            kept = []
        until = rt.iso(max(ends))
        if kept and kept[-1][1] == until:
            return
        rt.ready_state_dir(folder)
        sibling("_common").write_json_atomic(path, [*kept[-49:], [rt.iso(now), until]])
    except Exception:  # noqa: BLE001 - a note is never worth a stopped call
        pass


def heavy(command, settings):
    return any(re.search(p, command, re.I) for p in settings["usage"]["heavy_patterns"])


def same_file(target, call, state):
    """4.0.0 B9a: the whole path, not only the file name: a relative target is taken from the call's cwd."""
    path = pathlib.Path(target)
    if not path.is_absolute():
        cwd = call.get("cwd")
        path = pathlib.Path(cwd if isinstance(cwd, str) and cwd else os.getcwd()) / path
    return os.path.normcase(os.path.realpath(path)) == os.path.normcase(os.path.realpath(state))  # 6.0.0 KI-380: links followed


def final_allowed(call, settings, base):
    """Past the exemption cap: reading tools, writes to the wrap-up state file and final_allow commands still pass."""
    if call.get("tool_name") in READ_TOOLS:
        return True
    data = call.get("tool_input") if isinstance(call.get("tool_input"), dict) else {}
    target = data.get("file_path") or data.get("path")
    state = rt.at(base, settings["wrap_up"].get("state_file"))
    if isinstance(target, str) and target.strip() and state is not None and same_file(target, call, state):
        return True
    command = data.get("command") if isinstance(data.get("command"), str) else None
    return command is not None and any(re.search(p, command, re.I) for p in settings["usage"]["final_allow"])


def unknown_once(call, why, folder):
    """6.0.0 (KI-442): the reminder that the usage cannot be read (WHY), or nothing when this conversation was told just that already; why None: it
    can be read, so the next time counts as new. What cannot be kept is said again rather than not at all."""
    text = f"~ WARN USAGE_UNKNOWN {why}; nothing is blocked"
    session = call.get("session_id")
    if not isinstance(session, str) or not session:
        return rt.hook_remind(text) if why else 0
    who, left = f"{session}/{call.get('agent_id') or ''}", why
    try:
        path = (folder or rt.state_home(call.get("cwd"))) / UNKNOWN_SAID
        try:
            said = json.loads(path.read_text(encoding="utf-8"))
        except (OSError, ValueError):
            said = {}
        said = said if isinstance(said, dict) else {}
        if said.get(who) == why:
            return 0
        if said.pop(who, None) is None and not why:
            return 0
        if why:
            left, said[who] = None, why
            rt.hook_remind(text)
        rt.ready_state_dir(path.parent)
        sibling("_common").write_json_atomic(path, dict(list(said.items())[-200:]))
    except Exception:  # noqa: BLE001 - a hook never fails a tool call over its own notes
        return rt.hook_remind(text) if left else 0
    return 0


def pre_tool(call, settings, base, usage_file, fmt, now=None):
    data, why = load_source(settings, base, usage_file)
    result = evaluate(data, settings, now) if data is not None else {"state": "UNKNOWN", "why": why}
    folder = rt.at(base, settings["stop_gate"]["state_dir"])
    if result["state"] == "UNKNOWN":
        return unknown_once(call, result["why"], folder)
    unknown_once(call, None, folder)
    note_stop(data, result, settings, base, now)
    usage = settings["usage"]
    note = exempt_cap(usage)[1]
    warn = f"~ WARN USAGE_EXEMPT_INVALID {note}; no exemption cap\n" if note else ""
    if result["state"] == "OVER_EXEMPT" and not final_allowed(call, settings, base) and not rt.is_saving(call):
        return rt.hook_block(f"USAGE_EXEMPT_SPENT: usage {result['pct']:g}% >= stop line + exemption "
                             f"{result['cap']:g}%: the wrap-up budget is spent; only reading tools, the state file and "
                             "runtime.usage.final_allow commands pass; save RESUME_STATE and stop", fmt)
    if result["state"] in ("STOP", "OVER_EXEMPT") and heavy(rt.tool_text(call), settings) and not rt.is_saving(call):
        left, said = rt.director_read("heavy_work", call["cwd"], [rt.tool_text(call)]) if isinstance(call.get("cwd"), str) else ([1], [])
        if left:  # KI-404: a search that names the program is no heavy work
            return rt.hook_block(f"USAGE_STOP: usage {result['pct']:g}% >= stop line {usage['stop_pct']}%: no new heavy "
                                 "work; finish what is running, save RESUME_STATE and record the next wake time" + "".join(f"\n{x}" for x in said), fmt)
    if result["state"] in WRAP_STATES:
        return rt.hook_remind(f"{warn}USAGE_WRAP_UP: usage {result['pct']:g}% >= {usage['warn_pct']}%: wrap up "
                              "(usage_line.py wrap-up: temporary commit + PO notes), save RESUME_STATE, start nothing "
                              "heavy")
    return rt.hook_remind(warn) if warn else 0


# ---- 4.0.0 B8c: wrap-up (temporary commit + PO notes) ----

def note_line(now, text, source):
    text = " ".join(str(text).split())
    return f"- {rt.iso(now)} {text} source={source.strip() if source and source.strip() else 'NONE'}"


def add_notes(text, heading, lines):
    """text with lines appended at the end of the `## heading` section (the section is created at the end)."""
    rows = text.splitlines()
    pattern = re.compile(r"^#{1,6}\s*" + re.escape(heading) + r"\s*$")
    start = next((i for i, row in enumerate(rows) if pattern.match(row.strip())), None)
    if start is None:
        while rows and not rows[-1].strip():
            rows.pop()
        rows += ([""] if rows else []) + [f"## {heading}", ""] + lines
    else:
        end = next((i for i in range(start + 1, len(rows)) if rows[i].lstrip().startswith("#")), len(rows))
        while end > start + 1 and not rows[end - 1].strip():
            end -= 1
        rows[end:end] = lines
    return "\n".join(rows) + "\n"


def git(repo, *args):
    try:
        done = subprocess.run(["git", "-C", str(repo), "-c", "core.quotepath=off", *args], capture_output=True,
                              text=True, encoding="utf-8", errors="replace", timeout=120)
    except (OSError, subprocess.SubprocessError) as error:
        return 127, "", f"{type(error).__name__}: {error}"
    return done.returncode, done.stdout, done.stderr


def busy_operation(git_dir):
    """The name of an unfinished merge / rebase / cherry-pick / revert, or None."""
    for name, what in (("MERGE_HEAD", "merge"), ("CHERRY_PICK_HEAD", "cherry-pick"), ("REVERT_HEAD", "revert"),
                       ("rebase-merge", "rebase"), ("rebase-apply", "rebase or am")):
        if (git_dir / name).exists():
            return what
    return None


def temporary_commit(repo, conf, now, dry_run):
    """(status, lines): status DONE|NOTHING|WOULD|REFUSED|FAILED|NOT_AVAILABLE. Commits only the work tree at repo."""
    code, top, _ = git(repo, "rev-parse", "--show-toplevel")
    if code != 0:
        return "NOT_AVAILABLE", [f"WRAP_UP_COMMIT: NOT_AVAILABLE {repo} is not a git work tree"]
    code, git_dir, said = git(repo, "rev-parse", "--absolute-git-dir")
    if code != 0 or not git_dir.strip():  # 4.0.0 B9e: Path("") looked in the current folder and saw no merge
        return "FAILED", [f"WRAP_UP_COMMIT: FAILED git rev-parse --absolute-git-dir (exit {code}): "
                          f"{' '.join(said.split())[-300:] or 'no output'}; no commit made"]
    busy = busy_operation(pathlib.Path(git_dir.strip()))
    if busy:
        return "REFUSED", [f"WRAP_UP_COMMIT: REFUSED a {busy} is in progress; finish or abort it by hand first"]
    code, branch, _ = git(repo, "symbolic-ref", "-q", "--short", "HEAD")
    if code != 0:
        return "REFUSED", ["WRAP_UP_COMMIT: REFUSED detached HEAD; a temporary commit needs your own branch"]
    branch, mode = branch.strip(), conf.get("add", "tracked")
    if mode not in ("tracked", "all"):
        return "REFUSED", [f"WRAP_UP_COMMIT: REFUSED runtime.wrap_up.add must be tracked or all, got {mode!r}"]
    code, status, said = git(repo, "status", "--porcelain=v1")
    if code != 0:  # 4.0.0 B9e: a status git could not read is not "nothing changed"
        return "FAILED", [f"WRAP_UP_COMMIT: FAILED git status (exit {code}): "
                          f"{' '.join(said.split())[-300:] or 'no output'}; no commit made"]
    rows = [row for row in status.splitlines() if row.strip()]
    untracked = sum(1 for row in rows if row.startswith("??"))
    changed = len(rows) - (untracked if mode == "tracked" else 0)
    left_out = [f"~ NOTE {untracked} untracked file(s) left out (runtime.wrap_up.add = tracked)"] \
        if untracked and mode == "tracked" else []
    if dry_run:
        return "WOULD", [f"WOULD_COMMIT {changed} path(s) on {branch} (add={mode}; not pushed)"] + left_out
    code, _, err = git(repo, "add", "-u" if mode == "tracked" else "-A")
    if code != 0:
        return "FAILED", [f"WRAP_UP_COMMIT: FAILED git add: {(err.strip().splitlines() or ['?'])[-1]}"]
    if git(repo, "diff", "--cached", "--quiet")[0] == 0:
        return "NOTHING", ["WRAP_UP_COMMIT: NOTHING no change to commit"] + left_out
    message = str(conf.get("message") or "WIP usage wrap-up {now}").replace("{now}", rt.iso(now))
    code, _, err = git(repo, "commit", "-q", "-m", message)
    if code != 0:
        return "FAILED", [f"WRAP_UP_COMMIT: FAILED git commit: {(err.strip().splitlines() or ['?'])[-1]}"]
    _, sha, _ = git(repo, "rev-parse", "--short", "HEAD")
    return "DONE", [f"WRAP_UP_COMMIT: DONE {sha.strip()} on {branch} in {pathlib.Path(top.strip()).name} "
                    f"(add={mode}; not pushed)"] + left_out


def wrap_up(settings, base, a):
    data, why = load_source(settings, base, a.usage_file)
    result = evaluate(data, settings, rt.now_utc(a.now)) if data is not None else {"state": "UNKNOWN", "why": why}
    for line in describe(result):
        print(line)
    if result["state"] not in WRAP_STATES and not a.force:
        print(f"WRAP_UP: NOT_NEEDED usage is {result['state']} (below the wrap-up line or unknown); "
              "nothing done (--force runs it anyway)")
        return 0
    conf, now = settings["wrap_up"], rt.now_utc(a.now)
    state = rt.at(base, conf.get("state_file"))
    if a.po_note:
        if state is None:
            print("USAGE_LINE: INVALID runtime.wrap_up.state_file is empty")
            return 2
        lines = [note_line(now, text, a.po_source) for text in a.po_note]
        if not (a.po_source or "").strip():
            print("~ WARN PO_UNSOURCED wrap-up note has no --po-source (PO 原話檔 or record line): a relayed PO "
                  "instruction is not an authorisation")
        try:
            old = state.read_text(encoding="utf-8-sig") if state.exists() else ""
        except OSError as error:
            print(f"WRAP_UP_NOTES: FAILED cannot read {state.name}: {type(error).__name__}")
            return 1
        if a.dry_run:
            for line in lines:
                print(f"WOULD_WRITE {state.name} ## {conf['po_heading']}: {line}")
        else:
            sibling("_common").write_text_atomic(state, add_notes(old, conf["po_heading"], lines))
            print(f"WRAP_UP_NOTES: {len(lines)} written to {state.name} ## {conf['po_heading']}")
    else:
        print("WRAP_UP_NOTES: none given (--po-note)")
    status, lines = temporary_commit(pathlib.Path(a.repo) if a.repo else base, conf, now, a.dry_run)
    for line in lines:
        print(line)
    if a.dry_run:
        print("WRAP_UP: DRY_RUN nothing was changed")
        return 0
    if status in ("REFUSED", "FAILED", "NOT_AVAILABLE"):
        print("WRAP_UP: PARTIAL the temporary commit was not made; commit by hand or say why in RESUME_STATE")
        return 1
    print("WRAP_UP: DONE (nothing pushed)")
    return 0


def user_shell():
    """KI-337: the POSIX shell a status line command is written for on Windows (Git Bash, never the WSL stub in
    System32), or None: the system's own shell."""
    if os.name != "nt":
        return None
    git = shutil.which("git")
    near = [pathlib.Path(git).resolve().parents[n] / "bin" / "bash.exe" for n in (1, 2)
            if len(pathlib.Path(git).resolve().parents) > n] if git else []
    for name in [os.environ.get("CLAUDE_CODE_GIT_BASH_PATH"), os.environ.get("SHELL"), shutil.which("bash"), *near]:
        path = pathlib.Path(name) if name else None
        if path and path.suffix.lower() == ".exe" and path.is_file() and "system32" not in path.as_posix().lower() \
                and "windowsapps" not in path.as_posix().lower():
            return str(path)
    return None


def own_status(files, text):
    """KI-337: what the user's own statusLine command prints for this stdin, or None (none set, ours, failed, slow)."""
    for name in files or ():
        try:
            data = json.loads(pathlib.Path(name).read_text(encoding="utf-8-sig"))
        except (OSError, ValueError):
            continue
        line = data.get("statusLine") if isinstance(data, dict) else None
        command = line.get("command") if isinstance(line, dict) else None
        if not isinstance(command, str) or not command.strip():
            continue
        if re.search(r"usage_line\.py\W+record\b", command):
            continue
        shell = user_shell()
        try:
            with tempfile.TemporaryFile() as out_file:  # a file, not a pipe: a child left behind cannot hold us
                run = subprocess.run([shell, "-c", command] if shell else command, shell=not shell, timeout=5,
                                     input=text.encode("utf-8"), stdout=out_file, stderr=subprocess.DEVNULL)
                out_file.seek(0)
                out = out_file.read().decode("utf-8", "replace").rstrip()
        except (OSError, subprocess.SubprocessError):
            return None
        return out if run.returncode == 0 and out else None
    return None


def account(settings, base):
    accounts = settings["usage"].get("accounts")
    if not accounts:
        print("ACCOUNT: NOT_AVAILABLE runtime.usage.accounts unset (only the platform knows the account in use)")
        return 0
    path, name, why = usage_source(settings, base)
    if why:
        print(f"ACCOUNT: NOT_AVAILABLE {why}")
        return 0
    print(f"ACCOUNT: {name} usage_file={path}")
    return 0


def main(argv=None):
    sys.stdout.reconfigure(encoding="utf-8")
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("action", nargs="?", choices=("check", "record", "account", "wrap-up"),
                    help="check (default), record, account or wrap-up")
    ap.add_argument("--hook", choices=("pre-tool",), help="run as a hook: stdin is the tool call")
    ap.add_argument("--hook-format", choices=("exit2", "json"), default="exit2")
    ap.add_argument("--config", help="director_work.json (runtime.usage)")
    ap.add_argument("--usage-file", help="usage JSON file (instead of runtime.usage.file)")
    ap.add_argument("--stdin", action="store_true", help="check: read the usage JSON from stdin")
    ap.add_argument("--repo", help="wrap-up: the own work tree to commit (default: the config folder)")
    ap.add_argument("--po-note", action="append", help="wrap-up: a PO instruction to keep in the state file")
    ap.add_argument("--po-source", help="wrap-up: where the PO said it (PO 原話檔 or record line)")
    ap.add_argument("--force", action="store_true", help="wrap-up: run below the wrap-up line too")
    ap.add_argument("--dry-run", action="store_true", help="wrap-up: print what would happen, change nothing")
    ap.add_argument("--status-settings", action="append", metavar="FILE",
                    help="record: then show the statusLine command of the first FILE that has one")
    ap.add_argument("--now", help=argparse.SUPPRESS)
    a = ap.parse_args(argv)
    try:
        settings, base = rt.load_runtime(a.config)
    except ValueError as error:
        if a.hook:  # a hook never fails a tool call over its own config
            return unknown_once(rt.read_hook_input(), str(error), None)
        print(f"USAGE_LINE: INVALID {error}")
        return 2
    if a.hook:
        try:
            now = rt.now_utc(a.now)
        except ValueError as error:
            return rt.hook_remind(f"~ WARN USAGE_UNKNOWN {error}; nothing is blocked")
        return pre_tool(rt.read_hook_input(), settings, base, a.usage_file, a.hook_format, now)
    if a.action == "account":
        return account(settings, base)
    problem = exempt_cap(settings["usage"])[1]
    if problem and a.action != "record":
        print(f"USAGE_LINE: INVALID {problem}")
        return 2
    if a.action == "wrap-up":
        return wrap_up(settings, base, a)
    target, _account, why = usage_source(settings, base, a.usage_file)
    if a.action == "record":
        text = rt.hook_text()
        data, bad = read_usage(text=text)
        shown = own_status(a.status_settings, text)
        if data is None or target is None:
            print(shown or f"USAGE_LINE: INVALID {bad or why or 'no usage file configured'}")
            return 0 if shown else 2
        sibling("_common").write_json_atomic(target, data)
        print(shown or f"USAGE_RECORDED {target.name}")
        return 0
    if a.stdin:
        data, why = read_usage(text=rt.hook_text())
    elif why is None:
        data, why = read_usage(target)
    else:
        data = None
    try:
        now = rt.now_utc(a.now)
    except ValueError as error:
        print(f"USAGE_LINE: INVALID {error}")
        return 2
    result = evaluate(data, settings, now) if data is not None else {"state": "UNKNOWN", "why": why}
    for line in describe(result):
        print(line)
    return 1 if result["state"] in ("STOP", "OVER_EXEMPT") else 0


if __name__ == "__main__":
    raise SystemExit(main())

"""Shared helpers of the 4.0.0 runtime guards (pause_ctl stop / restart / hook, usage_line, dwlock, stop_gate,
loop_guard hook): the `runtime` block of director_work.json with its defaults, the platform-neutral hook input and
output, process facts (alive, start time) and the wake helper.

  python -I -X utf8 tools/_runtime.py [--config director_work.json]   print the runtime settings in effect (JSON)
  python -I -X utf8 tools/_runtime.py --check [--config ...]          which platform-only settings are filled

Hook contract (platform-neutral; each variant wires it to its own events):
  input   one JSON object on stdin (an empty or broken stdin counts as {})
  block   exit 2 with the reason on stderr (default), or with --hook-format json: exit 0 and
          {"decision": "block", "reason": "..."} on stdout
  remind  exit 0 with the text on stdout
  pass    exit 0, nothing printed
  5.0.0 C4B B4: --hook-format pretool-json (hook_guard --hook pre-tool) answers in the PreToolUse JSON of platforms
          that drop a PreToolUse hook's plain stdout (Claude Code): block = exit 0 and {"hookSpecificOutput":
          {"hookEventName": "PreToolUse", "permissionDecision": "deny", "permissionDecisionReason": "..."}}, remind =
          exit 0 and {"hookSpecificOutput": {"hookEventName": "PreToolUse", "additionalContext": "..."}}
Paths in the runtime block are relative to the folder of the config file (without --config: the current folder).

5.1.0 (KI-304): without --config a tool asks project_config() for the project's file; setup_project_settings.py --apply
writes the answer (and its own options) into the repository's .git folder with remember_config().

Reset time (R-13): this file does not read reset times. stop_gate.py wake uses the shared reader
tools/reset_time.py (wake_plan); suggest_wake() below only adds the 2-3 minute margin to a reset time that reader
returned, and refuses when there is none. Standard library only; psutil is used when it is installed.
"""
import argparse
import contextlib
import copy
import datetime
import hashlib
import importlib.util
import inspect
import io
import json
import os
import pathlib
import re
import sys
import tempfile
import threading

DEFAULTS = {
    "usage": {
        "file": None,
        "fields": {"five_hour_pct": "rate_limits.five_hour.used_percentage",
                   "week_pct": "rate_limits.seven_day.used_percentage",
                   "five_hour_reset": "rate_limits.five_hour.resets_at",
                   "week_reset": "rate_limits.seven_day.resets_at"},
        "warn_pct": 80,
        "stop_pct": 85,
        "heavy_patterns": [r"\bselftest\.py\b(?!.*--group)", r"\bblender\b", r"\bUnity(\.exe)?\b", r"\brender",
                           r"\bpytest\b", r"\bnpm (run )?build\b"],
        # 4.0.0 B8c: which account is in use, and its usage file. accounts maps account name -> usage file; the name
        # comes from account_file (a text file whose first line is the name) or the environment variable account_env.
        # Only the platform knows the account: unset or unreadable = NOT_AVAILABLE, never a guess.
        "accounts": None, "account_file": None, "account_env": None,
        # 4.0.0 B8c: exemption cap. Past stop_pct, wrap-up work may use at most exempt_pct more points; at
        # stop_pct + exempt_pct only reading tools and the final_allow commands still pass (None = no cap).
        "exempt_pct": None,
        "final_allow": [r"\busage_line\.py\b", r"\bstop_gate\.py\b", r"\bdwlock\.py\b.*\b(release|status)\b",
                        r"^\s*git\s+(status|log|diff|show)\b"],
    },
    # 4.0.0 B8c: usage_line.py wrap-up (temporary commit of the own work tree + PO notes into the state file)
    "wrap_up": {"state_file": "RESUME_STATE.md", "po_heading": "PO 臨時指示", "add": "tracked",
                "message": "WIP usage wrap-up {now} (temporary commit, not pushed)"},
    "locks": {"dir": ".dw_locks", "func_max_parallel": None, "legacy_mkdir": [], "stale_min": 120,
              "min_free_disk_gb": 5, "min_free_mem_gb": 2,
              # 4.0.0 B8c: optional lock registry shared by several projects (one JSON file); project = this
              # project's name in it (None = the config folder's name)
              "registry": None, "project": None},
    "stop_gate": {"todo_file": "RESUME_STATE.md", "todo_heading": "TODO", "todo_json": None,
                  "wake_file": "RESUME_STATE.md", "state_dir": ".dw_state",
                  # 5.0.0 (KI-046): "auto" = the windows the usage record reports (stop_gate.needed_windows); a list
                  # such as ["5h", "week"] is used as written
                  "wake_windows": "auto",
                  # 5.1.0 (KI-323): minutes after the reset to wake, 2-60; None = the tools' own (stop_gate 2, reset_time 3)
                  "wake_margin_min": None,
                  "max_blocks": 1, "dispatch_log": None, "legal_marker": "BLOCKED_ON_PO",
                  # N13: work changed and not checked stops once (false: off); 6.2.0: done_claim and po_source_strict change nothing
                  "done_needs_output": True, "done_claim": None,
                  # 4.0.0 B9a (P2-4): with no transcript, a file named as output must be newer than this many seconds
                  "output_fresh_s": 3600,
                  # 4.0.0 B8c: wake timers the wake tools set (leftovers lists them)
                  "timer_registry": ".dw_state/wake_timers.json", "po_source_strict": False},
    "stop_tree": {"log": "stop_tree.log", "pid_file": "dw_pids.txt", "match": []},
    # 4.0.0 B7 (N6): what stop_gate.py leftovers looks for before a piece of work ends
    "leftovers": {"temp_globs": [".dw-*.tmp", "*.tmp", "*.partial"],
                  "skip_dirs": [".git", ".dw_trash", "node_modules", ".venv", "venv", "__pycache__"],
                  "max_files": 20000, "resume_file": "RESUME_STATE.md", "resume_max_bytes": 20480},
    # 4.0.0 B7 (N7): hook_guard.py --hook pre-tool blocks these on every platform. Each rule: id, what, match (regex,
    # case ignored, searched in every simple command of a shell call written as "name arg arg ..."; wrappers such as
    # bash -c are opened; 4.0.0 B9a: a git command is written "git SUB arg ..." without its global options, without
    # the values of text options such as -m, -F, --grep, --format and without quoted words that hold a blank, so a
    # commit message or a search pattern is never read as a command), unless (regex: no block when it is found too),
    # paths (globs a Write / Edit or a shell write may not target), reason. A project adds rules in extra_rules and
    # switches one off by id in off.
    "danger": {
        "rules": [
            {"id": "D01", "what": "force push", "match": r"^git\s+push\b.*\s(--force\S*|--mirror|--delete|--prune|-[a-z]*[fd][a-z]*|\+\S+|:\S+)(\s|$)",
             "reason": "force push, mirror push and deleting a remote branch rewrite shared history; only the owner runs them"},
            {"id": "D02", "what": "git reset --hard", "match": r"^git\s+reset\b.*\s--hard\b",
             "reason": "reset --hard throws away uncommitted work; commit first or restore the named files"},
            {"id": "D03", "what": "git clean", "match": r"^git\s+clean\b", "unless": r"\s(-[a-z]*n[a-z]*|--dry-run)(\s|$)",
             "reason": "git clean deletes untracked files for good; list them with git clean -n and move them to the trash"},
            {"id": "D04", "what": "recursive delete",
             "match": r"^(rm\b.*\s(-[a-z]*r[a-z]*|--recursive)(\s|$)|(remove-item|ri|rm|del|erase)\b.*\s(-r[a-z]*|/s)(\s|$)|(rd|rmdir)\b.*\s(/s|-r[a-z]*)(\s|$)|find\b.*\s-delete\b)",
             "reason": "a recursive delete cannot be undone; move the folder to the trash (delete_guard.py --trash). A folder "
                       "inside this conversation's own scratchpad may go"},
            {"id": "D05", "what": "disk format",
             "match": r"^(format(\.com)?\s+[a-z]:|mkfs(\.\w+)?(\s|$)|diskpart(\s|$)|(format-volume|clear-disk|initialize-disk|remove-partition)\b|dd\b.*\sof=/dev/)",
             "reason": "formatting or wiping a disk is never part of a work order"},
            {"id": "D06", "what": "user-level settings",
             "match": r"^(git\b.*\sconfig\b.*\s--(global|system)\b|setx(\s|$)|reg\s+(add|delete|import|copy|restore|load)\b|(set-itemproperty|new-itemproperty|remove-itemproperty|sp|new-item|ni)\b.*\b(hkcu|hklm|hkey_\w+|registry::))",
             "paths": ["~/.claude/settings*.json", "~/.claude.json", "~/.gitconfig", "~/.config/git/config", "~/.bashrc",
                       "~/.bash_profile", "~/.profile", "~/.zshrc", "~/Documents/WindowsPowerShell/*profile*.ps1",
                       "~/Documents/PowerShell/*profile*.ps1"],
             "reason": "user-level and machine-level settings belong to the owner; report the change you need"},
        ],
        "extra_rules": [], "off": []},
    # 4.0.0 B7 (DW6): a session marked director here may not write (hook_guard.py --hook pre-tool). Identity: its
    # session_id in director_sessions, or the environment variable identity_env set to director_value.
    # director_may_write: globs it may still write (for example its order folder); empty = none.
    # write_tools: tool names, or name patterns with * ? [ (4.0.0 B9a: MCP file tools such as mcp__fs__write_file).
    # A call inside a subagent (the hook input has agent_id) is not the Director's call.
    "roles": {"director_sessions": [], "identity_env": "DW_SESSION_ROLE", "director_value": "director",
              "write_tools": ["Write", "Edit", "MultiEdit", "NotebookEdit", "apply_patch", "mcp__*__write*",
                              "mcp__*__edit*", "mcp__*__create_file", "mcp__*__create_directory", "mcp__*__move_file",
                              "mcp__*__delete_file", "mcp__*__apply_patch", "mcp__*__str_replace*"],
              "director_may_write": [],
              # 6.0.0 (KI-344): globs of the files the project lives on, and those the user called important: no change without an order
              "core_files": []},
    # 6.1.0 (KI-541): dirs: folders for temporary files and test output; what a conversation made there itself it may delete without asking. evidence:
    # folders in which nothing ever counts as temporary. Paths relative to the config; the temp folder of the system counts without being named
    "temp": {"dirs": [], "evidence": []},
    "restart": {"inflight_globs": ["*.lock", ".dw_locks/*.lock"], "dispatch_log": None, "typing_file": None,
                "typing_window_s": 120},
    # 4.0.0 B7 (N11): proof that the rules were really loaded (doctor.py --rules-load). log: the rule-load records the
    # platform hook writes (doctor.py --rules-load-record LOG); sessions_log: one record per session / subagent that
    # ran (the same recorder on a session-start event, or audit_log.py's log). fields: the names of the session,
    # subagent and loaded-file fields in both logs. expect: file names every session must have loaded (empty: any).
    "rules_load": {"log": None, "sessions_log": None,
                   "fields": {"session": "session_id", "agent": "agent_id", "file": "file_path"}, "expect": []},
    "loop_guard": {"keep": 64, "warn": 3, "block": 5, "poll_window_s": 1800,
                   "poll_patterns": [r"^\s*(sleep|Start-Sleep|timeout(\.exe)?)\b", r"\bwhile\b.*\bsleep\b"],
                   "write_tools": ["Write", "Edit", "MultiEdit", "NotebookEdit", "apply_patch"],
                   "write_patterns": [r"(^|[;&|]\s*)(git\s+(commit|checkout|switch|merge|apply)|mv|cp|rm|mkdir)\b",
                                      r"(?<![0-9&])>>?\s*[^&\s]"],
                   "watch": [], "state_dir": ".dw_state"},
}


def merge(base, extra):
    """base updated with extra, nested dicts merged; keys starting with _ are comments."""
    out = copy.deepcopy(base)
    for key, value in (extra or {}).items():
        if key.startswith("_"):
            continue
        if isinstance(value, dict) and isinstance(out.get(key), dict):
            out[key] = merge(out[key], value)
        else:
            out[key] = value
    return out


CONFIG_IN_USE = None  # 6.0.0: the --config this process was given; project_rules reads the same file


def load_runtime(config=None):
    """(settings, base folder): the runtime block of director_work.json over DEFAULTS. A config that cannot be read
    raises ValueError; no config gives the defaults with the current folder as base."""
    global CONFIG_IN_USE
    if not config:
        return copy.deepcopy(DEFAULTS), pathlib.Path.cwd()
    path = CONFIG_IN_USE = pathlib.Path(config)
    try:
        data = json.loads(path.read_text(encoding="utf-8-sig"))
    except OSError as error:
        raise ValueError(f"config {path}: {error}") from None
    except ValueError as error:
        raise ValueError(f"config {path}: not JSON: {error}") from None
    block = data.get("runtime", {}) if isinstance(data, dict) else None
    if not isinstance(block, dict):
        raise ValueError(f"config {path}: runtime must be an object")
    return merge(DEFAULTS, block), path.resolve().parent


# ---- 5.1.0 (KI-304): which director_work.json is this project's, when --config is not given ----

CONFIG_NAME = "director_work.json"
CONFIG_MEMORY = "director-work-config.json"  # in the .git folder every worktree shares: never committed, never asked


def git_folders(folder):
    """(top of the worktree, the .git folder all its worktrees share) for a folder inside a checkout, else
    (None, None). Read from the files, with no git process: a hook may call this on every stop."""
    here = pathlib.Path(folder).resolve()
    for top in (here, *here.parents):
        mark = top / ".git"
        if mark.is_dir():
            return top, mark
        if mark.is_file():  # a linked worktree: "gitdir: <main>/.git/worktrees/<name>", and commondir beside it
            try:
                text = mark.read_text(encoding="utf-8", errors="replace").strip()
                own = (top / text.split(":", 1)[1].strip()).resolve()
                shared = own / "commondir"
                return top, ((own / shared.read_text(encoding="utf-8").strip()).resolve() if shared.is_file() else own)
            except (OSError, IndexError):
                return top, None
    return None, None


def read_memory(folder):
    """{"config": ..., "options": [...]} as remember_config wrote it for this repository; {} when there is none."""
    common = git_folders(folder)[1]
    try:
        data = json.loads((common / CONFIG_MEMORY).read_text(encoding="utf-8-sig")) if common else {}
    except (OSError, ValueError):
        return {}
    return data if isinstance(data, dict) else {}


def remember_config(folder, config, options=()):
    """Write down which config (None: none) and which options this repository was set up with. False when it cannot be
    written: the next run then looks for the config again, as before 5.1.0."""
    common = git_folders(folder)[1]
    if common is None:
        return False
    data = {"config": pathlib.Path(config).resolve().as_posix() if config else None, "options": [str(o) for o in options]}
    try:
        spec = importlib.util.spec_from_file_location("dw_common", pathlib.Path(__file__).with_name("_common.py"))
        common_mod = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(common_mod)
        common_mod.write_json_atomic(common / CONFIG_MEMORY, data)
    except (OSError, ImportError):
        return False
    return True


def wide(place):
    """KI-521: does this folder hold everything of a disk or of a person (a drive root, his home)? A DIRECTOR there is that folder's own and says
    nothing about a folder further down, unless both are in one checkout."""
    try:
        return place.parent == place or place in (pathlib.Path.home(), pathlib.Path.home().resolve())
    except (OSError, RuntimeError):  # nobody is at home here
        return False


def no_project(folder):
    """KI-521: "" or one line for a person: a DIRECTOR stands in a wide() folder above FOLDER and was not taken for its project."""
    state, beside = project_state(folder, passed=True), project_config(folder, stops=True)[0]
    if project_state(folder) or state is None and (beside is None or project_config(folder)[0] is not None):
        return ""
    there = state.parent if state else beside.parent
    return (f"這裡找不到專案：{there.as_posix()} 在磁碟根目錄或家目錄，看不出管不管這裡，所以沒有算，也不會寫進去。"
            f"真的是同一個專案，就在 {there.parent.as_posix()} 跑，或用 --cwd、--repo、--config 指定")


def project_config(folder, explicit=None, stops=False):
    """(config path or None, where it came from, problem or None) for the project that folder belongs to.

    1. --config: that file; a problem when it is not there.
    2. the file remembered at the last setup --apply (remember_config), while it is still there.
    3. the first of these places that holds one: the worktree's top folder and its DIRECTOR/, then DIRECTOR/<name>/,
       then DIRECTOR/ beside the worktree, then the main checkout in the same order. Two in one place is a problem
       that names them both: nobody can tell which one was meant, so nothing is picked.
       KI-521: DIRECTOR/ beside it in a wide() folder is another project's. STOPS: a guard asks, it goes on reading that one, to stop no less.
    None with no problem means there is no config; whether that stops the caller is the caller's question."""
    if explicit:
        path = pathlib.Path(explicit)
        return (path, "--config", None) if path.is_file() else (None, "--config", f"--config {path}: no such file")
    remembered = read_memory(folder).get("config")
    if isinstance(remembered, str) and remembered and pathlib.Path(remembered).is_file():
        return pathlib.Path(remembered), "remembered", None
    top, common = git_folders(folder)
    top = top or pathlib.Path(folder).resolve()
    main = common.parent if common is not None and common.name == ".git" else None

    def places(root):
        yield [root / CONFIG_NAME, root / "DIRECTOR" / CONFIG_NAME]
        yield sorted((root / "DIRECTOR").glob("*/" + CONFIG_NAME))

    beside = [top.parent / "DIRECTOR" / CONFIG_NAME] if stops or not wide(top.parent) else []
    groups = [*places(top), beside] + (list(places(main)) if main and main != top else [])
    for group in groups:
        found = [path for path in group if path.is_file()]
        if len(found) > 1:
            return None, "found", (f"{len(found)} {CONFIG_NAME} files ({', '.join(p.as_posix() for p in found)}): give "
                                   "the right one with --config; setup_project_settings.py --apply remembers it")
        if found:
            return found[0], "found", None
    return None, "none", None


def config_for(folder, explicit=None, stops=False):
    """project_config for a caller that hands --config on (stop_gate, a hook dispatcher): the path as text, None when the
    project has no config, ValueError with the reason when it is not clear which one it is."""
    path, _, problem = project_config(folder, explicit, stops)
    if problem:
        raise ValueError(problem)
    return str(path) if path else None


# ---- 5.1.0 (KI-306): what the project decided to leave out, director_work.json `waivers` ----

# never waived: the danger and secret guards themselves ...
NEVER_WAIVED = re.compile(r"(?i)hook_guard|guard_rules|secret_mask|danger|(?:^|/)hooks\.py$|^permissions|"
                          r"^hooks\.PreToolUse(?: matcher| command)?$")
# ... and names too wide to say which one thing is meant
WIDE_WAIVER = re.compile(r"(?i)[*?]|^(?:hook script|hooks?|settings|install|all)$")


def read_waivers(config, today=None):
    """({item in lower case: waiver}, [note]) from `waivers` of director_work.json: a list of {"item", "reason",
    "source" (the decision that says so), "expires" (YYYY-MM-DD, the last day it counts)}.

    A waiver that is not complete, is over, or names a security guard is not applied and gives one note
    (WAIVER_INVALID / WAIVER_EXPIRED / WAIVER_REFUSED): the item counts as before."""
    today = today or datetime.date.today()
    try:
        data = json.loads(pathlib.Path(config).read_text(encoding="utf-8-sig")) if config else {}
    except (OSError, ValueError):
        return {}, []  # the tools that need the config say so themselves
    rows = data.get("waivers") if isinstance(data, dict) else None
    valid, notes = {}, []
    if rows is not None and not isinstance(rows, list):
        return {}, ['WAIVER_INVALID "waivers" is not a list: none applied']
    for number, row in enumerate(rows or [], 1):
        row = row if isinstance(row, dict) else {}
        texts = {k: row[k].strip() for k in ("item", "reason", "source", "expires") if isinstance(row.get(k), str) and row[k].strip()}
        name = texts.get("item") or f"#{number}"
        lacks = [k for k in ("item", "reason", "source", "expires") if k not in texts]
        try:
            until = datetime.date.fromisoformat(texts.get("expires", ""))
        except ValueError:
            until = None
        if lacks or until is None:
            notes.append(f"WAIVER_INVALID {name}: " + (f"no {', '.join(lacks)}" if lacks else
                                                        f"expires {texts['expires']!r} is not YYYY-MM-DD") + "; not applied")
        elif NEVER_WAIVED.search(name) or WIDE_WAIVER.search(name):
            notes.append(f"WAIVER_REFUSED {name}: a security guard (or a name that covers one) cannot be waived")
        elif until < today:
            notes.append(f"WAIVER_EXPIRED {name}: ended {until} ({texts['source']}); it counts again: put it in, or decide "
                         "again and set a new date")
        else:
            valid[name.lower()] = dict(texts, item=name)
    return valid, notes


def waiver_for(valid, *names):
    """The valid waiver that names exactly one of these names of an item, else None."""
    names = [str(name) for name in names if name]
    if any(NEVER_WAIVED.search(name) for name in names):
        return None
    return next((valid[name.lower()] for name in names if name.lower() in valid), None)


def waived_text(waiver):
    return f"waived until {waiver['expires']}: {waiver['reason']} ({waiver['source']})"


# ---- 5.1.0 (KI-305): the project's own script in the place of hook_guard.py (director_work.json `guard_wrapper`) ----

def wrapper_command(entry, wrapper):
    """The hook command of a PreToolUse entry that runs the wrapper script (by file name); None without one."""
    name = re.split(r"[\\/]", str(wrapper or "").strip())[-1]
    for hook in (entry.get("hooks") if isinstance(entry, dict) else None) or []:
        command = str(hook.get("command", "")) if isinstance(hook, dict) else ""
        if name.endswith(".py") and re.search(r"(?:^|[\\/\s\"'])" + re.escape(name) + r"(?=$|[\s\"'])", command):
            return command
    return None


def wrapper_entries(data, wrapper):
    """The PreToolUse entries of a settings file (its data) that run the wrapper."""
    hooks = data.get("hooks") if isinstance(data, dict) else None
    entries = hooks.get("PreToolUse") if isinstance(hooks, dict) else None
    return [e for e in entries if wrapper_command(e, wrapper)] if isinstance(entries, list) else []


def wrapper_works(command, cwd=None):
    """(ok, detail): a guard lets a harmless command pass in silence and says something (a reminder, a question, a
    block) about at least one that no project should run unseen. Which ones it lets pass is the project's choice."""
    import shlex
    import subprocess
    said = []
    try:
        for text in ("git status", "git reset --hard HEAD~3", "git push --force"):
            done = subprocess.run(shlex.split(command), input=json.dumps({"tool_name": "Bash", "tool_input": {"command": text}}),
                                  capture_output=True, text=True, encoding="utf-8", errors="replace", timeout=60, cwd=cwd)
            said.append(done.returncode != 0 or bool(done.stdout.strip()))
    except (OSError, ValueError, subprocess.SubprocessError) as error:
        return False, f"does not run: {type(error).__name__}"
    if said[0]:
        return False, "it stops or comments on `git status`, or it fails"
    return (True, "allow=0 flag=yes") if any(said[1:]) else (False, "it says nothing about git reset --hard or git push --force")


def wrapper_version(command, repo):
    """(version, folder) of the hook_guard.py under the wrapper: the path its code names, else one beside it, else
    DIRECTOR/tools; (None, None) when there is no install record to read."""
    places = []
    try:
        import shlex
        script = next(pathlib.Path(w) for w in shlex.split(command) if w.endswith(".py"))
        script = script if script.is_absolute() else pathlib.Path(repo) / script
        named = re.findall(r"[\"']([^\"'\n]*)[\\/]hook_guard\.py[\"']", script.read_text(encoding="utf-8", errors="replace"))
        places = [script.parent / n for n in named] + [script.parent]
    except (OSError, ValueError, StopIteration):
        pass
    for folder in places + [pathlib.Path(repo) / "DIRECTOR" / "tools"]:
        try:
            if (folder / "hook_guard.py").is_file():
                return str(json.loads((folder / "INSTALL_MANIFEST.json").read_text(encoding="utf-8-sig"))["version"]), folder
        except (OSError, ValueError, KeyError, TypeError):
            continue
    return None, None


def guard_wrapper(data, tree, wrapper, trees=()):
    """What setup does in one worktree when the project registered a wrapper: (state, note). state: None (use hook_guard
    as always) or {"command", "entries": the PreToolUse list wanted, "change": whether it differs}. The entry is the one
    in this worktree, else the one another worktree of the project has. The original hook_guard beside a wrapper that
    works is taken out (it would go on stopping what the wrapper allows); beside one that does not work it stays."""
    if not wrapper:
        return None, ""
    def read(path):
        try:
            return json.loads(path.read_text(encoding="utf-8-sig"))
        except (OSError, ValueError):
            return {}
    def settings(folder):
        return [read(pathlib.Path(folder) / ".claude" / n) for n in ("settings.local.json", "settings.json")]
    here = wrapper_entries(data, wrapper)
    shared = wrapper_entries(settings(tree)[1], wrapper)
    entry = next(iter(here + shared), None) or next((e for t in trees for d in settings(t) for e in wrapper_entries(d, wrapper)), None)
    if entry is None:
        return None, f"~ NOTE guard_wrapper {wrapper}: no settings file of this project runs it; hook_guard.py is used"
    command = wrapper_command(entry, wrapper)
    works, detail = wrapper_works(command, str(tree))
    if not works:
        return None, f"~ WARN guard_wrapper {wrapper}: {detail}; hook_guard.py stays"
    hooks = data.get("hooks") if isinstance(data.get("hooks"), dict) else {}
    now = hooks.get("PreToolUse") if isinstance(hooks.get("PreToolUse"), list) else []
    wanted = []
    for item in now:
        left = [h for h in (item.get("hooks") or []) if not (isinstance(h, dict) and "hook_guard.py" in str(h.get("command", ""))
                and "--hook" not in str(h.get("command", "")) and not wrapper_command({"hooks": [h]}, wrapper))] \
            if isinstance(item, dict) else None
        if left is None or left == (item.get("hooks") or []):
            wanted.append(item)
        elif left:
            wanted.append(dict(item, hooks=left))
    if not here and not shared:
        wanted.append(entry)
    return {"command": command, "entries": wanted, "change": wanted != now}, f"{wrapper} stands in for hook_guard.py ({detail})"


# ---- 6.0.0: the project's own rules win: which of DW's defaults this project does another way, `project_rules` ----

# name: (what DW does when the project says nothing, is it about safety)
PROJECT_DEFAULTS = {
    "mcp_question": ("外掛工具第一次用時問一次：會不會花錢、寄出、刪除、公開（KI-410）", True),
    "consent_reading": ("使用者對放寬安全、驗收的回答，總監讀過並記下判斷才算（KI-408）", True),
    "delete_names": ("刪分支、標籤或工作資料夾：每個名字都列給使用者看過（consent.py）", True),
    "own_scratch": ("這個對話自己建立、沒有報告提到的暫存夾可以刪（KI-369）", True),
    "order_first": ("改到專案的檔案卻對不到工單：每個對話停一次，先說明（KI-344、KI-354）", False),
    "order_form": ("工單沒寫 DW_RULES、又是升級後才寫的，照 6.0.0 的新工單查（升級前多數就沒寫的專案只提醒）；use 寫自己的格式放在哪，就只列出少什麼、不擋（dispatch_check.py --order，KI-457）", False),
    "nothing_checked": ("什麼都沒查到就印 NOT_CHECKED，結束碼 3，不算通過（KI-411）", False),
    "known_issues_file": ("已知問題總表放在 DIRECTOR/KNOWN_ISSUES.md；use 寫檔案路徑，沒有這種東西寫 off（gate_check.py --final，KI-420）", True),
    "anti_repeat_file": ("防重犯索引放在 DIRECTOR/ANTI_REPEAT_INDEX.md；use 寫檔案路徑，沒有寫 off（KI-420）", True),
    "plan_file": ("計畫放在 DIRECTOR/PLAN.md；use 寫檔案路徑，沒有寫 off（KI-420）", False),
    "requests_file": ("使用者的要求清單放在 DIRECTOR/REQUESTS.md；use 寫檔案路徑，沒有寫 off（request_ledger.py，KI-420）", False),
    "frozen_file": ("不能改的清單放在 DIRECTOR/FROZEN_LIST.md；use 寫檔案路徑，沒有寫 off（gate_check.py --final，KI-420）", True),
    "saving": ("存檔（git add／commit、寫接續檔）在用量到停止線時也放行（KI-412）", False),
    "blocked_mark": ("待辦寫 BLOCKED、「卡住：」或 UNBLOCK_AT 才算卡住（stop_gate.py）", False),
    "decided_state": ("成果的狀態欄只寫決定的字（已放進、不用…）才算決定了（request_ledger.py）", False),
    "wake_margin": ("額度重置後隔幾分鐘才醒：2 到 3 分；use 寫分鐘數，最少 1（stop_gate.py wake、reset_time.py）", False),
    "archive_done": ("接續檔只搬標了完成的段落（resume_archive.py）", False),
}
SOURCE_FILE = re.compile(r"`?(?P<file>[^`]+?\.\w+)`?(?::(?P<line>\d+))?(?=$|[\s,，;；（(、#])")


def rule_source(path, source):
    """Does the file (and the line, when given) a project rule names as its source exist? The rule has to be the project's: written
    in its own files, where the user can read it. Looked for beside the config, in the worktree and in the main checkout."""
    hit = SOURCE_FILE.match(source)
    if not hit:
        return False
    top, common = git_folders(path.parent)
    for root in (path.parent, path.resolve().parent.parent, top, common.parent if common is not None else None):
        found = root / hit["file"] if root is not None else None
        if found is not None and found.is_file():
            lines = found.read_text(encoding="utf-8-sig", errors="replace").splitlines()
            return not hit["line"] or 0 < int(hit["line"]) <= len(lines) and bool(lines[int(hit["line"]) - 1].strip())
    return False


def project_rules(folder, config=None):
    """({name: {"rule", "use", "source"}}, [note]) from `project_rules` of the project's director_work.json. A row takes the place
    of DW's default of that name: "off" (as before 6.0.0), or the project's own words, used in the place of DW's. source: the
    project's file that says so (`CLAUDE.md:12`, `DIRECTOR/DECISION_REGISTER.md DD-012`); without it, with a file or line that is
    not there, or with a name nobody knows, the row does not count and one note says why. `off` also takes `instead` (which check does
    it now), `evidence` (the file that check writes) and `evidence_days` (how old it may be; EVIDENCE_DAYS): rules_off()."""
    try:
        path = pathlib.Path(config or CONFIG_IN_USE or project_config(folder, stops=True)[0] or "")
        rows = json.loads(path.read_text(encoding="utf-8-sig")).get("project_rules") if path.name else None
    except (OSError, ValueError, AttributeError):
        return {}, []
    if rows is None:
        return {}, []
    if not isinstance(rows, list):
        return {}, ['PROJECT_RULE_INVALID "project_rules" is not a list: none applied']
    valid, notes = {}, []
    for number, row in enumerate(rows, 1):
        row = row if isinstance(row, dict) else {}
        texts = {k: row[k].strip() for k in ("rule", "use", "source") if isinstance(row.get(k), str) and row[k].strip()}
        lacks = [k for k in ("rule", "use", "source") if k not in texts]
        if lacks:
            notes.append(f"PROJECT_RULE_INVALID {texts.get('rule') or f'#{number}'}: no {', '.join(lacks)}; DW's default holds")
        elif texts["rule"] not in PROJECT_DEFAULTS:
            notes.append(f"PROJECT_RULE_UNKNOWN {texts['rule']}: not one of {', '.join(PROJECT_DEFAULTS)}")
        elif not rule_source(path, texts["source"]):
            notes.append(f"PROJECT_RULE_SOURCE {texts['rule']}: {texts['source']!r} is not a file (or line) of this project; write "
                         "where the user's words or the project's rule stands, such as CLAUDE.md:12; DW's default holds")
        else:
            texts.update({k: row[k].strip() for k in ("instead", "evidence") if isinstance(row.get(k), str) and row[k].strip()})
            texts.update({"evidence_days": row["evidence_days"]} if type(row.get("evidence_days")) in (int, float) and row["evidence_days"] > 0 else {})
            valid[texts["rule"]] = texts
    return valid, notes


EVIDENCE_DAYS = 3


def rules_off(director, config=None, now=None):
    """6.2.0 (KI-651): [`CODE names：what to do`] for the checks this project switched off (`use: off`): one that does not say which check does it
    now and what file shows that it ran, and one whose file is not there or was not written for `evidence_days`. Only said: `off` stays off."""
    director, alone, old = pathlib.Path(director), [], []
    moment = (now or datetime.datetime.now()).timestamp()
    for name, row in project_rules(str(director), config)[0].items():
        if row["use"].lower() != "off":
            continue
        if not row.get("instead") or not row.get("evidence"):
            alone.append(name)
            continue
        proof = next((p for p in (director / row["evidence"], director.parent / row["evidence"]) if p.is_file()), None)
        most = row.get("evidence_days") or EVIDENCE_DAYS
        if proof is None or moment - proof.stat().st_mtime > most * 86400:
            old.append(f"{name}（{row['instead'][:40]}：{row['evidence']} " + ("不在）" if proof is None else f"超過 {most:g} 天沒更新）"))
    return ([f"RULE_OFF_ALONE {'、'.join(alone)}：這些檢查關掉了，沒寫現在由誰查：director_work.json 的 project_rules 那一列補 instead（替代的檢查）和 evidence（它寫出來的檔）；"
             "沒有替代就打開，或寫先等的原因"] if alone else []) + \
        ([f"RULE_OFF_PROOF_OLD {'、'.join(old)}：替代的檢查可能沒在跑：跑一次、看為什麼沒寫，或把原來的檢查打開"] if old else [])


def project_rule(name, folder, config=None):
    """The project's row for one of DW's defaults, else None: the one question every check of 6.0.0 asks before it does its default."""
    try:
        return project_rules(folder or os.getcwd(), config)[0].get(name)
    except Exception:  # noqa: BLE001 - a config that cannot be read changes nothing
        return None


PAPER_FILES = {"known_issues_file": "KNOWN_ISSUES.md", "anti_repeat_file": "ANTI_REPEAT_INDEX.md", "plan_file": "PLAN.md",
               "requests_file": "REQUESTS.md", "frozen_file": "FROZEN_LIST.md"}


def registered(rule, base):
    """6.0.0 (KI-420): the file the project registered for RULE (project_rules), else DW's own name in BASE, the DIRECTOR folder; None: the
    project says it has none. The file may not be there."""
    base = pathlib.Path(base)
    use = (project_rule(rule, str(base)) or {}).get("use", "")
    if use.lower() == "off":
        return None
    tried = [base / use, base.parent / use] if use else [base / PAPER_FILES[rule]]
    return next((p for p in tried if p.is_file()), tried[0])


NOT_CHECKED = 3  # not 0 (passed), 1 (failed) or 2 (could not start): it ran and found nothing to look at


def nothing_checked(name, why, folder=None):
    """6.0.0 (KI-411): the last line of a check that looked at nothing, and its exit code. A project whose rule is `off` gets the
    exit code 0; the line still says that nothing was checked."""
    own = project_rule("nothing_checked", folder)
    print(f"{name}: NOT_CHECKED {why}" + (f" (exit 0: the project's rule, {own['source']})" if own else "; this is not a pass"))
    return 0 if own and own["use"].lower() == "off" else NOT_CHECKED


def sibling_ask(*args, **more):
    """hints.ask(): the one form of a reminder about words somebody has to read (KI-486)."""
    return _beside("hints").ask(*args, **more)


def _beside(name):
    spec = importlib.util.spec_from_file_location(f"dw_rt_{name}", pathlib.Path(__file__).with_name(name + ".py"))
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def keep_for_model(state, source, lines, session, now=None, head="", said=()):
    """6.0.0 (KI-486): what a hook could only show to the user, and what is for the model to do or to judge, waits in notices.py for the next hook whose
    text reaches the model; given once, then gone. SAID: lines that are not repeated, put back only while SESSION has not been given what waits.
    No lines: the old one goes. Never raises."""
    try:
        notices = _beside("notices")
        old = notices.read_box(state).get(source) or {}
        waits = old.get("text") and session not in (old.get("given") or [])
        text = "\n".join(line for line in [*(said if waits else ()), *lines] if line)
        notices.post(state, source, head + text if text else "", now, session)
    except Exception:  # noqa: BLE001 - a reminder never costs the hook its job
        pass


def times_once(why, todo, told):
    """6.0.0 (KI-486): (the parts to say, the TIME and N2 parts that were said before, all their keys). Each is named once in a conversation, and
    again when a line it names (in the file TODO) was changed. WHY: the parts of a verdict with " | " between them; TOLD: the keys of before."""
    try:
        items = pathlib.Path(todo).read_text(encoding="utf-8-sig").splitlines()
    except (OSError, TypeError, ValueError):
        items = []
    parts, fresh, before, keys = [], [], [], []
    for part in why.split(" | "):
        if parts and parts[-1].startswith("TIME: ") and not re.match(r"[A-Z][A-Z0-9_]+\b", part):
            parts[-1] += " | " + part  # a bar in the text of an item
        else:
            parts.append(part)
    for part in parts:
        if not part.startswith(("TIME: ", "N2: ")):
            fresh.append(part)
            continue
        named = [line.strip() for line in items if any(piece in line for piece in (p.strip().rstrip("…") for p in part.split("：")[-1].split("; ")) if len(piece) > 3)]
        keys.append(hashlib.sha256("\n".join([part, *named]).encode("utf-8")).hexdigest()[:16])
        (before if keys[-1] in told else fresh).append(part)
    return fresh, before, keys


def director_read(name, folder, problems, which=None, bind="", offer=True):
    """6.0.0 (KI-404): (what still stops, notes) of a check that stops at words. The PROBLEMS that match WHICH (all without it) go once the
    Director read exactly these and kept one line why (consent.py stopped_at, READ_AND_GO); until then all of them stop and one note says
    how. BIND: the thing they are about; when it changes he reads again. Nothing can be kept there: nothing goes."""
    problems = list(problems)
    picked = [p for p in problems if which is None or re.search(which, p)]
    if not picked:
        return problems, []
    tool = pathlib.Path(__file__).with_name("consent.py")
    try:
        spec = importlib.util.spec_from_file_location("dw_consent", tool)
        consent = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(consent)
        key, why = consent.stopped_at(str(folder), name, "\n".join(picked), bind)
    except (OSError, ValueError, KeyError) as error:
        return problems, [f"READ_AND_GO {type(error).__name__}：這裡記不了，只能照上面說的改"] if offer else []
    if why:
        return [p for p in problems if p not in picked], [f"{p}; read by the Director: {why}" for p in picked]
    command = f"{consent.run_line()} judged {key} 同意 --cwd {consent._load('_common').shell_folder(folder)} --note \"為什麼沒有問題\""
    some = "" if len(picked) == len(problems) else f"（只有這 {len(picked)} 項：{'；'.join(p[:50] for p in picked[:3])}）"
    return problems, [f"READ_AND_GO 真的有問題就改；總監讀過、確定沒有問題，記一句就放行{some}：{command}"] if offer else []


def rule_words(name, folder):
    """(is DW's default off, the project's own words) of a default that looks for written marks."""
    own = project_rule(name, folder)
    if not own:
        return False, []
    return own["use"].lower() == "off", [w.strip() for w in re.split(r"[、,，]", own["use"]) if w.strip()]


def note_project_rules(folder, audit, config=None, session_id=None):
    """One kind=rule_override line in the action log per row, once (again when the row changed)."""
    try:
        rows = project_rules(folder, config)[0]
        if not rows or not audit:
            return
        parts = {}
        for name in ("rule_change", "audit_log", "_common"):
            spec = importlib.util.spec_from_file_location("dw_pr_" + name, pathlib.Path(__file__).with_name(f"{name}.py"))
            parts[name] = importlib.util.module_from_spec(spec)
            spec.loader.exec_module(parts[name])
        log = parts["audit_log"].expand(audit)
        done = pathlib.Path(str(log) + ".project_rules")
        kept = json.loads(done.read_text(encoding="utf-8")) if done.is_file() else {}
        for name, row in rows.items():
            if kept.get(name) == row:
                continue
            parts["rule_change"].log_override(log, name, row["source"], row["use"], session_id, safety=PROJECT_DEFAULTS[name][1])
        if kept != rows:
            parts["_common"].write_json_atomic(done, rows)
    except Exception:  # noqa: BLE001 - the record is best effort; the project's rule holds without it
        pass


# ---- 5.1.0 (KI-319): which tools the project uses (tool_use.py keeps the record) ----

def tool_home(folder, config=None):
    """The folder a project's tool-use record belongs to: the one that holds its director_work.json (config, else the one
    project_config finds), else DIRECTOR/ in the worktree or the main checkout; None when there is none of these (not a
    project that uses the rules: nothing is written there). Reads files only; no git process."""
    path = pathlib.Path(config) if config else project_config(folder)[0]
    if path is not None:
        return path.resolve().parent
    top, common = git_folders(folder)
    for root in (top, common.parent if common is not None and common.name == ".git" else None):
        if root is not None and (root / "DIRECTOR").is_dir():
            return root / "DIRECTOR"
    return None


# 5.1.0: setup and doctor run the hooks on sample input to see that they work; that is not the project using them
SAMPLE_ENV = "DW_HOOK_SAMPLE"


def note_tool_use(call=None, hook=None, config=None):
    """A hook calls this once, with the input it read: notes that this hook ran, and the rules' tools the call's command
    runs. hook: its name (default: the script that is running); config: its --config (default: from the command line).
    Never raises, never blocks, prints nothing. A sample run by setup or doctor (SAMPLE_ENV) is no use and not noted."""
    if os.environ.get(SAMPLE_ENV):
        return
    try:
        script = pathlib.Path(sys.argv[0])
        if hook is None:
            if script.resolve().parent != pathlib.Path(__file__).resolve().parent or script.stem == "selftest":
                return  # this module is used from somewhere else (a test, another program)
            hook = script.stem
        if config is None and "--config" in sys.argv[:-1]:
            config = sys.argv[sys.argv.index("--config") + 1]
        call = call if isinstance(call, dict) else {}
        home = tool_home(call.get("cwd") or os.getcwd(), config)
        if home is not None:
            spec = importlib.util.spec_from_file_location("dw_tool_use", pathlib.Path(__file__).with_name("tool_use.py"))
            module = importlib.util.module_from_spec(spec)
            spec.loader.exec_module(module)
            module.note_call(call, home, hook)
    except Exception:  # noqa: BLE001 - a record is never worth a broken hook
        pass


# ---- 5.1.0 (KI-303): the project's own checks, tools/local_checks/*.py ----

LOCAL_CHECK_SECONDS = 10
INTERIM_LEDGER = "5.1.0 interim check (KI-347"  # 6.0.0: the copy 5.1.0 projects made by hand; request_ledger.py does it now


def interim_ledger(path):
    """6.0.0 (KI-347): is this file the 5.1.0 interim request_ledger.py? Then the built-in check says the same and the copy
    is left out, so nothing is said twice. A file of that name with other text is the project's own and runs."""
    try:
        return path.name == "request_ledger.py" and INTERIM_LEDGER in path.read_text(encoding="utf-8-sig", errors="replace")[:400]
    except OSError:
        return False


def coverage_of(scope, context):
    """6.0.0 (KI-348): the COVERAGE_ rows of a check that declares SCOPE (check_scope.declared); [] without a repo."""
    if not context.get("repo"):
        return []
    spec = importlib.util.spec_from_file_location("dw_check_scope", pathlib.Path(__file__).with_name("check_scope.py"))
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    director = pathlib.Path(context["config"]).parent if context.get("config") else pathlib.Path(context["repo"]) / "DIRECTOR"
    return module.declared(context["repo"], scope, module.fresh(director))


LOCAL_GATES = ("stop_gate", "dispatch_check")  # the gates that call local_checks


def local_check_files(folder=None):
    """6.0.0 (KI-370): [(file name, gates, problem or None)] of the project's own checks, without asking them anything: a file
    that cannot be loaded, has no check(gate, context) or names a gate that does not exist never runs, and until now nobody
    was told. `python tools/doctor.py --local-checks` prints it; doctor.py says it too."""
    folder = pathlib.Path(folder) if folder else pathlib.Path(__file__).resolve().parent / "local_checks"
    out = []
    for path in sorted(folder.glob("*.py")) if folder.is_dir() else []:
        if path.name.startswith("_") or interim_ledger(path):
            continue
        gates, problem = LOCAL_GATES, None
        try:
            spec = importlib.util.spec_from_file_location(f"dw_local_{path.stem}", path)
            module = importlib.util.module_from_spec(spec)
            with contextlib.redirect_stdout(io.StringIO()), contextlib.redirect_stderr(io.StringIO()):
                spec.loader.exec_module(module)
            gates = getattr(module, "GATES", LOCAL_GATES)
            gates = (gates,) if isinstance(gates, str) else tuple(gates)
            unknown = [str(g) for g in gates if g not in LOCAL_GATES]
            if not callable(getattr(module, "check", None)):
                problem = "no function check(gate, context)"
            else:
                inspect.signature(module.check).bind("stop_gate", {})
            if problem is None and (unknown or not gates):
                problem = f"GATES names {', '.join(unknown) or 'nothing'}; the gates are {', '.join(LOCAL_GATES)}"
        except BaseException as error:  # noqa: BLE001 - sys.exit() in the file too
            problem = f"{type(error).__name__}: {error}"
        out.append((path.name, gates, problem))
    return out


def local_checks(gate, context, folder=None, seconds=LOCAL_CHECK_SECONDS):
    """[(level, text)] of the project's own checks for one gate. An install never touches tools/local_checks/, so a
    rule written there outlives every upgrade; one written into an installed file does not.

    A check is one file tools/local_checks/<name>.py (a leading _ leaves a file out) with

        GATES = ("stop_gate",)                # optional: the gates it is for; without it, every gate
        def check(gate, context):             # context: a dict, a copy; a gate fills in what it knows of
            return [("WARN", "why, and what to do instead")]      # "repo", "config", "text", "path"

    6.0.0 (KI-348): a check may also say what it covers, SCOPE = {"covers": [globs], "exclude": {glob: reason}}: files of
    the same kind outside it, and a scope that matches nothing, come back as one WARN each (check_scope.py).

    "BLOCK" makes the gate block with that text, "WARN" prints it; None or [] is nothing to say. Order: file name.
    A check that cannot be read, raises, answers something else or takes longer than `seconds` gives one WARN
    LOCAL_CHECK_BROKEN and nothing else: a broken local check never blocks and never stops the gate. What it prints
    is left out (a hook's stdout is its answer)."""
    folder = pathlib.Path(folder) if folder else pathlib.Path(__file__).resolve().parent / "local_checks"
    out = []
    for path in sorted(folder.glob("*.py")) if folder.is_dir() else []:
        if path.name.startswith("_") or interim_ledger(path):
            continue
        got = {}

        def work(path=path, got=got):
            try:
                spec = importlib.util.spec_from_file_location(f"dw_local_{path.stem}", path)
                module = importlib.util.module_from_spec(spec)
                module.print = lambda *said, **how: None  # one that hangs may print after the redirect below is over
                spec.loader.exec_module(module)
                if gate in getattr(module, "GATES", (gate,)):
                    got["rows"] = [(str(level).upper(), str(text)) for level, text in module.check(gate, copy.deepcopy(context)) or []]
                    if hasattr(module, "SCOPE"):  # 6.0.0 (KI-348): what it covers, and what of that kind it does not
                        got["rows"] += coverage_of(module.SCOPE, context)
                else:
                    got["rows"] = []
            except BaseException as error:  # noqa: BLE001 - sys.exit() in a check must not end the gate either
                got["error"] = f"{type(error).__name__}: {error}"

        runner = threading.Thread(target=work, daemon=True)
        with contextlib.redirect_stdout(io.StringIO()), contextlib.redirect_stderr(io.StringIO()):
            runner.start()
            runner.join(seconds)
        rows, problem = got.get("rows"), got.get("error")
        if rows is None and problem is None:
            problem = f"no answer after {seconds} s"
        elif rows and any(level not in ("BLOCK", "WARN") for level, _ in rows):
            rows, problem = [r for r in rows if r[0] in ("BLOCK", "WARN")], "an answer whose level is not BLOCK or WARN"
        out += [(level, f"{text} (local check {path.name})") for level, text in rows or []]
        if problem:
            out.append(("WARN", f"LOCAL_CHECK_BROKEN {path.name}: {problem[:300]}; its answer is left out, repair the file"))
    return out


def at(base, value):
    """A configured path, relative to base; None stays None. 6.0.0 (KI-371): `.dw_state` and what is in it is in the one state folder of the
    project (state_home); a project that names another folder keeps it."""
    if value in (None, ""):
        return None
    path = pathlib.Path(value)
    if path.is_absolute():
        return path
    return state_home(base).joinpath(*path.parts[1:]) if path.parts[:1] == (STATE_DIR_NAME,) else base / path


def whole(path):
    """KI-598: PATH with no link and no short name (8.3) left in it, as far as it is there; as it was given when the system cannot tell."""
    try:
        return pathlib.Path(os.path.realpath(path))
    except (OSError, ValueError, RuntimeError):
        return pathlib.Path(path)


def below(top, path):
    """KI-598: PATH as a name below the folder TOP, or None when it is not in there. A project that was opened through a link or by a short name has
    its files under that name, while the program knows the project by its whole one: the place that is in TOP gets its whole name, what comes after
    it stays as written, so a link in the project is a part of it. Asks from the top down and no further than what is there."""
    top, path = whole(top), pathlib.Path(path)
    if top in path.parents:
        return path
    for place in reversed(path.parents):
        if not os.path.isdir(place):
            break
        real = whole(place)
        if real == top or top in real.parents:
            return real / path.relative_to(place)
    return None


def git_bash(text):
    """KI-598: the path a line of Git Bash names, as Windows has it: /c/x lies on drive c, and /tmp is the temporary folder of the user. Only for such a line:
    in PowerShell /tmp is a folder of the disk. Anywhere else a path is what it says."""
    if os.name != "nt" or text[:1] != "/":
        return text
    temp = os.environ.get("TMP") or os.environ.get("TEMP") or tempfile.gettempdir()
    text = re.sub(r"(?i)^/(?:\./|[^/]+/\.\./)*tmp(?=/|$)", lambda _: temp.replace("\\", "/").rstrip("/"), text)
    return re.sub(r"^/(?:\./|[^/]+/\.\./)*(?:cygdrive/)?([A-Za-z])(?=/|$)", r"\1:", text)


def project_state(folder, passed=False):
    """The state folder of the project FOLDER is in: that of its DIRECTOR folder (the one with the log, else with director_work.json), or None.
    Looked for from FOLDER up to the top of its checkout, so a worktree and a repo inside a repo keep their own. KI-521: a wide() folder above that
    is no checkout ends it: every loose folder of the disk wrote into that project. PASSED: the one that was not taken for that reason, else None."""
    folder = pathlib.Path(folder or ".").resolve()
    for place in [folder, *folder.parents]:
        far = place != folder and wide(place) and not (place / ".git").exists()
        if far and not passed:
            break
        for name in ("DIRECTOR_LOG.md", CONFIG_NAME):
            for director in (place, place / "DIRECTOR"):
                if (director / name).is_file():
                    return (director if passed else set_up_below(director, folder)) / STATE_DIR_NAME if far == passed else None
        if (place / ".git").exists():
            break
    kept = None if passed else read_memory(folder).get("config")  # KI-592: the DIRECTOR stands outside the repository, where the setup wrote it down
    return pathlib.Path(kept).parent / STATE_DIR_NAME if isinstance(kept, str) and kept and pathlib.Path(kept).is_file() else None


def set_up_below(director, folder):
    """6.2.0: DIRECTOR, or the folder below it (DIRECTOR/<name>/) that this repository was set up with. An older DIRECTOR_LOG.md above that one was
    taken for the project's: the checks wrote their records in one folder and the guards read the other, and said the check was not done."""
    if not any(director.glob("*/" + CONFIG_NAME)):
        return director
    kept = read_memory(folder).get("config")
    kept = pathlib.Path(kept) if isinstance(kept, str) and kept else None
    return kept.parent if kept and kept.is_file() and kept.parent.parent.resolve() == director.resolve() else director


def project_over(folder, old=False):
    """KI-552: the DIRECTOR of a real project that tests running in FOLDER would take for their own, or None. OLD: tools from before 6.1.0 run there; they
    also take one at the top of a disk (KI-521), so any DIRECTOR above counts. Here, not in selftest.py: regress_all.py also runs beside the one of an earlier version."""
    folder = pathlib.Path(folder).resolve()
    if not old:
        found = project_state(folder) or project_config(folder)[0]
        return found and found.parent
    return next((d for place in (folder, *folder.parents) for d in (place, place / "DIRECTOR")
                 if any((d / name).is_file() for name in ("DIRECTOR_LOG.md", CONFIG_NAME)) or d.name == "DIRECTOR" and any(d.glob(f"*/{CONFIG_NAME}"))), None)


def not_below(there, old=False):
    """What a run that would write into THERE says instead of starting."""
    fine = [p for p in (pathlib.Path(os.environ.get("LOCALAPPDATA") or "/", "Temp"), pathlib.Path("/tmp")) if p.is_dir() and not project_over(p, old)]
    return (f"暫存資料夾 {pathlib.Path(tempfile.gettempdir()).as_posix()} 的上層有真的專案 {there.as_posix()}，測試會改到或刪掉它的紀錄，所以沒有開始（KI-552）。"
            f"把 TMP 和 TEMP 設到上層沒有 DIRECTOR 的資料夾再跑{f'（例如 {fine[0].as_posix()}）' if fine else ''}，或推上去在雲端跑")


ADOPTED = "adopted.json"  # {an older state folder: when its files were taken over}


def state_home(folder):
    """6.0.0 (KI-371): the one state folder for FOLDER: the project's (project_state), else the one at the top of the checkout, else FOLDER's own.
    Before, each hook used the folder it was started in. What is kept in FOLDER/.dw_state from then is taken over once and stays there;
    when that cannot be done, the older folder goes on being used, so no record is lost."""
    folder = pathlib.Path(folder or ".").resolve()
    old, new = folder / STATE_DIR_NAME, project_state(folder)
    top = git_folders(folder)[0]
    if new and not top and new.parent not in (folder, folder / "DIRECTOR") and not (new.parent / "DIRECTOR_LOG.md").is_file():
        new = None  # without git, a settings file somewhere above says nothing about this folder: it may be another project's
    if new is None:
        new = (top or folder) / STATE_DIR_NAME
    above = new.parent.parent  # 6.2.0: what was written one DIRECTOR too high (set_up_below)
    wrong = [above / STATE_DIR_NAME] if above.name == "DIRECTOR" and set_up_below(above, folder) == new.parent else []
    for kept in dict.fromkeys(p for p in (*wrong, old) if p != new and p.is_dir()):
        try:
            taken = json.loads((new / ADOPTED).read_text(encoding="utf-8")) if (new / ADOPTED).is_file() else {}
            if kept.as_posix() not in taken:
                adopt(kept, new)
                taken[kept.as_posix()] = datetime.datetime.now().astimezone().isoformat(timespec="seconds")
                whole_file(new / ADOPTED, json.dumps(taken, ensure_ascii=False, indent=1))
        except (OSError, ValueError, AttributeError, TypeError):
            return kept
    return new


def taken_over(folder):
    """Were the records of this older state folder copied into the project's one? Then they are read there."""
    folder = pathlib.Path(folder).resolve()
    try:
        return folder.as_posix() in json.loads((state_home(folder.parent) / ADOPTED).read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return False


def whole_file(path, text):
    spec = importlib.util.spec_from_file_location("dw_common", pathlib.Path(__file__).with_name("_common.py"))
    common = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(common)
    common.write_text_atomic(path, text)


def both(old, new):
    """Two records of the same kind as one: what only one has is kept; what both have is as in NEW."""
    if isinstance(old, dict) and isinstance(new, dict):
        return {**old, **{k: both(old[k], v) if k in old else v for k, v in new.items()}}
    return [x for x in old if x not in new] + new if isinstance(old, list) and isinstance(new, list) else new


def adopt(old, new):
    """Copy every state file of OLD into NEW; where NEW has one of that name, both() of them. OLD is not touched."""
    ready_state_dir(new)
    for path in sorted(p for p in old.rglob("*") if p.is_file() and p.name not in (".gitignore", ADOPTED)):
        there = new / path.relative_to(old)
        there.parent.mkdir(parents=True, exist_ok=True)
        text = path.read_text(encoding="utf-8")
        if there.is_file():
            kept = there.read_text(encoding="utf-8")
            if path.suffix == ".json":
                text = json.dumps(both(json.loads(text), json.loads(kept)), ensure_ascii=False, indent=1)
            else:  # a record line by line
                text = "".join(f"{x}\n" for x in [*[x for x in text.splitlines() if x not in kept.splitlines()], *kept.splitlines()])
        whole_file(there, text)


def dig(data, dotted):
    """data["a"]["b"] for "a.b"; None when any part is missing."""
    for part in str(dotted).split("."):
        if not isinstance(data, dict) or part not in data:
            return None
        data = data[part]
    return data


# ---- hook input and output (the runtime guards share these; lang_check.py --hook keeps its own on purpose: it never
# exits non-zero and answers with systemMessage, so a broken language check can never block a stop) ----

def hook_text(source=None):
    """6.0.0: the text of a hook's input (stdin, another stream, bytes or a text), whatever its bytes start with: Windows PowerShell puts a byte order mark
    before what it pipes to a program when its console is UTF-8, and some programs write UTF-16. json.loads refused such a call, and a guard that cannot
    read a call lets it run. Every hook reads through here; safe_hook_guard.py hands its bytes on as they came."""
    source = sys.stdin if source is None else source
    if not isinstance(source, (str, bytes)):
        source = "" if source is None else getattr(source, "buffer", source).read()
    if isinstance(source, bytes):
        source = source.decode(json.detect_encoding(source), "replace")
    return source.lstrip("\ufeff")


UNREAD, UNREAD_BYTES = "hook_input_unread.jsonl", 64 * 1024


def note_unread(text, hook=None, config=None):
    """6.0.0: one line in the project's .dw_state/hook_input_unread.jsonl: a hook ran and could not read its input, so it checked nothing. Only when, which hook
    and how long the input was, never its text. Changes no answer, never raises, prints nothing."""
    try:
        home = None if os.environ.get(SAMPLE_ENV) or not text.strip() else tool_home(os.getcwd(), config)
        path = home and ready_state_dir(home / STATE_DIR_NAME) / UNREAD
        if path and not (path.is_file() and path.stat().st_size > UNREAD_BYTES):
            spec = importlib.util.spec_from_file_location("dw_common", pathlib.Path(__file__).with_name("_common.py"))
            common = importlib.util.module_from_spec(spec)
            spec.loader.exec_module(common)
            common.add_line(path, json.dumps({"at": datetime.datetime.now().astimezone().isoformat(timespec="seconds"), "hook": hook or pathlib.Path(sys.argv[0]).stem, "length": len(text)}))
    except Exception:  # noqa: BLE001 - a record is never worth a broken hook
        pass


def read_hook_input(stream=None):
    """The hook's stdin JSON object; {} when stdin is empty, not JSON or not an object (6.0.0: note_unread keeps that). 5.1.0 (KI-319): also notes that
    this hook ran (note_tool_use)."""
    try:
        text = hook_text(stream)
    except (OSError, ValueError):
        return {}
    try:
        data = json.loads(text) if text.strip() else {}
    except ValueError:
        note_unread(text)
        return {}
    note_tool_use(data)
    return data if isinstance(data, dict) else {}


PRETOOL_JSON = "pretool-json"  # 5.0.0 C4B B4


# ---- 6.1.0 (KI-543): the one way out for what a tool prints. Another tool takes it up with its last line: sys.exit(<_runtime>.within(main)) ----

OUT_MOST, OUT_MUST, OUT_FILES = 1500, 12, 40  # characters of one run in front of the agent; lines that say what is wrong or to do next, each whole; files kept
WHOLE_OUT = "DW_WHOLE_OUT"  # set for the programs a DW program starts: they read each other's text, so only the first one is made short. `all`: never short
MUST_SAY = re.compile(r"(?:^|[\s:：|~-])(?:FAIL(?:ED)?|ERROR|BLOCKED|BLOCK|STOP(?:PED)?|REFUSED|INVALID|NOT_RUN|NOT_KEPT|BROKEN|NEXT|Traceback)(?![\w=])|\b\w*Error: |下一步|擋下|"
                      r"^\s*(?:FIX|TODO)\b")
os.environ.setdefault(WHOLE_OUT, str(os.getpid()))


def shorter(text, where, must=None, most=OUT_MOST):
    """TEXT as the agent gets it: whole when it has MOST characters or less. Else the last line first (a tool ends with its result), then the lines that say what is
    wrong or to do next, none of them cut, OUT_MUST at most and the others counted, then as much of the beginning as there is room for; and WHERE all of it is. Ten times
    the data gives no longer text."""
    if len(text) <= most:
        return text
    lines = text.rstrip("\n").split("\n")
    end = lines[-1]
    marks = [n for n, line in enumerate(lines[:-1]) if (must or MUST_SAY).search(line)]
    say = [lines[n] for n in marks[:OUT_MUST]]
    foot = f"~ 全文 {len(lines)} 行在 {where}" + (f"；要處理的另有 {len(marks) - len(say)} 行，從第 {marks[len(say)] + 1} 行起" if len(marks) > len(say) else "")
    out, room = [end, *say], most - len(foot) - sum(len(line) + 1 for line in (end, *say)) - 1
    for n, line in enumerate(lines[:-1]):
        if len(line) + 1 > room:
            break
        if n not in marks[:OUT_MUST]:
            out.append(line)
            room -= len(line) + 1
    return "\n".join([*out, foot]) + "\n"


def within(main, name=None, must=None, most=OUT_MOST):
    """Run MAIN and print shorter() of what it printed; what it returns. All of it is in a file of the project's state folder while the program runs, so a killed
    one leaves it there. As it is: --json, --hook and what begins like JSON (programs read it), and a run that another DW program or a test started. The same text
    a second time in one conversation, with nothing wrong in it, is one line. MOST: a list that has a limit of its own is not cut again."""
    name = name or pathlib.Path(sys.argv[0]).stem
    if os.environ.get(WHOLE_OUT) != str(os.getpid()) or os.environ.get("CI") or any(re.match(r"--?(?:json|hook)", a) or a in ("hook", "event", "-h", "--help") for a in sys.argv[1:]):
        return main()
    try:
        folder = (project_state(os.getcwd()) or pathlib.Path(tempfile.gettempdir()) / "dw_state")
        ready_state_dir(folder)
        folder = folder / "out"
        folder.mkdir(exist_ok=True)
        for old in sorted(folder.glob("*.txt"), key=lambda p: p.stat().st_mtime)[:-OUT_FILES]:
            old.unlink()
        path = folder / f"{name}-{datetime.datetime.now().strftime('%m%d-%H%M%S')}-{os.getpid()}.txt"
        kept = open(path, "w+", encoding="utf-8", newline="\n")
    except OSError:
        return main()
    real, kept.reconfigure = sys.stdout, lambda **more: None
    sys.stdout = kept
    try:
        return main()
    finally:
        sys.stdout = real
        with contextlib.suppress(Exception):
            real.reconfigure(encoding="utf-8")
        kept.flush()
        kept.close()
        text = path.read_text(encoding="utf-8", errors="replace")
        said = text if text[:1] in "{[" else shorter(text, path.as_posix(), must, most)
        if said is text:
            with contextlib.suppress(OSError):
                path.unlink()
        real.write(once_said(folder, name, text, said, path) if said is not text else said)
        real.flush()
        if said is not text:  # behind `| grep` or `| tail` the line that says where the whole text is would be lost
            with contextlib.suppress(Exception):
                print(f"~ {name} 印得太長，縮短了；全文：{path.as_posix()}", file=sys.stderr)


def own_session():
    """The conversation this program runs in, as the platform names it, or ""."""
    return next((os.environ[k] for k in ("DW_SESSION_ID", "CLAUDE_CODE_SESSION_ID", "CODEX_THREAD_ID") if os.environ.get(k)), "")


def once_said(folder, name, text, said, path):
    """One line in place of SAID when this conversation got the very same TEXT from this tool before and nothing in it is wrong or to do."""
    talk = own_session()
    if not talk or MUST_SAY.search(text):
        return said
    book, mark = folder / "same.json", hashlib.sha256(text.encode("utf-8")).hexdigest()[:16]
    try:
        data = json.loads(book.read_text(encoding="utf-8"))
    except (OSError, ValueError):
        data = {}
    key, before = f"{talk}:{name}", data.get(f"{talk}:{name}")
    data = {**{k: v for k, v in list(data.items())[-30:] if k != key}, key: [mark, path.as_posix()]}
    with contextlib.suppress(OSError):
        book.write_text(json.dumps(data), encoding="utf-8")
    return f"{text.rstrip().splitlines()[-1]}\n~ 和上次印的一樣，全文在 {path.as_posix()}\n" if before and before[0] == mark else said


def pretool_answer(**fields):
    """5.0.0 C4B B4: the PreToolUse JSON answer {"hookSpecificOutput": {"hookEventName": "PreToolUse", **fields}}."""
    return json.dumps({"hookSpecificOutput": dict({"hookEventName": "PreToolUse"}, **fields)}, ensure_ascii=False)


def hook_block(reason, fmt="exit2"):
    """Block: exit 2 with the reason on stderr, or (fmt json) exit 0 with a decision object on stdout, or (fmt
    pretool-json, 5.0.0 C4B B4) exit 0 with the PreToolUse permissionDecision deny answer."""
    if fmt == PRETOOL_JSON:
        print(pretool_answer(permissionDecision="deny", permissionDecisionReason=reason.rstrip()))
        return 0
    if fmt == "json":
        print(json.dumps({"decision": "block", "reason": reason}, ensure_ascii=False))
        return 0
    sys.stderr.write(reason.rstrip() + "\n")
    return 2


def hook_remind(text, fmt="exit2"):
    """Remind only: exit 0 with the text on stdout; (fmt pretool-json, 5.0.0 C4B B4) the PreToolUse additionalContext
    answer instead. stdout is flushed, so a caller that marks a reminder as shown afterwards knows it went out."""
    if fmt == PRETOOL_JSON:
        print(pretool_answer(additionalContext=text.rstrip()))
    else:
        print(text.rstrip())
    sys.stdout.flush()
    return 0


def tool_text(call):
    """The command (or the whole input as JSON) of a pre-tool call, for pattern matching."""
    data = call.get("tool_input") if isinstance(call.get("tool_input"), dict) else {}
    for key in ("command", "cmd", "script"):
        if isinstance(data.get(key), str):
            return data[key]
    return json.dumps(data, ensure_ascii=False, sort_keys=True)


def is_saving(call):
    """6.0.0 (KI-412): hook_guard.saving for the other hooks: a call that only saves work is never stopped by a limit. A project
    whose rule `saving` is off keeps its limits for it. When hook_guard cannot be loaded nothing changes."""
    try:
        if (project_rule("saving", call.get("cwd")) or {}).get("use", "").lower() == "off":
            return False
        spec = importlib.util.spec_from_file_location("dw_hook_guard", pathlib.Path(__file__).with_name("hook_guard.py"))
        module = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(module)
        return module.saving(call)
    except Exception:  # noqa: BLE001
        return False


# ---- time ----

LEVELS = ("Direct", "Standard", "Strict")
LEVEL_LINE = re.compile(r"^[ \t>*|`-]*GOVERNANCE[ \t`*]*[:=：＝|]([^\r\n]*)", re.M)
LEVEL_WORD = re.compile(r"(?<![A-Za-z])(?:Direct|Standard|Strict)(?![A-Za-z])", re.I)


def not_dw(paths, director):
    """The paths below DIRECTOR that are not DW's own: a file the list of an installation names (INSTALL_MANIFEST.json beside it), the
    folder these tools run from and the backups install.py makes (BACKUP_ORDER.json) are left out."""
    director, lists, out = pathlib.Path(director).resolve(), {}, []
    here = pathlib.Path(__file__).resolve().parent

    def listed(folder):
        """The files of an installation in FOLDER, True for a folder that is DW's as a whole, None for any other."""
        if folder == here or (folder / "BACKUP_ORDER.json").is_file():
            return True
        try:
            data = json.loads((folder / "INSTALL_MANIFEST.json").read_text(encoding="utf-8-sig"))
            return {f["path"] for f in data["files"]} if data.get("schema") == "dw-install/1" else None
        except (OSError, ValueError, KeyError, TypeError, AttributeError):
            return None

    for path in paths:
        full = pathlib.Path(os.path.realpath(path))
        for folder in full.parents:
            if folder == director or director not in folder.parents:
                out.append(path)
                break
            if folder not in lists:
                lists[folder] = listed(folder)
            if lists[folder] is True or lists[folder] and full.relative_to(folder).as_posix() in lists[folder]:
                break
    return out


def upgraded_at(tools=None):
    """(seconds, sure): when this project got DW 6. sure: install.py wrote it down (INSTALL_MANIFEST.json, `since`); otherwise the
    date of the VERSION file, which only proves that an older file is older."""
    here = pathlib.Path(tools or pathlib.Path(__file__).parent)
    try:
        said = parse_iso((json.loads((here / "INSTALL_MANIFEST.json").read_text(encoding="utf-8")).get("since") or {}).get("6") or "", local=True)
        if said is not None:
            return said.timestamp(), True
    except (OSError, ValueError, AttributeError):
        pass
    for path in (here / "VERSION", here.parent / "VERSION"):
        with contextlib.suppress(OSError):
            return path.stat().st_mtime, False
    return None, False


def made_at(path):
    """When a file was first there: its first commit or its own date, the earlier one; None when it is gone."""
    import subprocess
    path = pathlib.Path(path)
    try:
        dates = [path.stat().st_mtime]
        done = subprocess.run(["git", "-C", str(path.resolve().parent), "log", "--format=%ct", "--", path.name], capture_output=True, encoding="utf-8",
                              errors="replace", timeout=30)
        dates += [int(line) for line in done.stdout.split() if line.isdigit()]
    except (OSError, subprocess.SubprocessError):
        return dates[0] if "dates" in locals() else None
    return min(dates)


def order_age(path, tools=None):
    """"old": the order was there before the project got DW 6; "new": it was not; "" when nobody can tell."""
    when, sure = upgraded_at(tools)
    made = made_at(path) if path is not None and when is not None else None
    if made is None:
        return ""
    return "old" if made < when else "new" if sure else ""


def order_level(text, path=None, tools=None):
    """6.0.0 (KI-411): (level, why). level: Direct, Standard or Strict as the order's GOVERNANCE line says it; why is then "".
    A line that names none, or more than one, cannot be read: such an order is checked as Strict and why says so. Only an order
    that was there before the project got DW 6 stays as it was: level None, and why says what is not checked."""
    values = [m.group(1).split(" #")[0].strip(" \t`*|") for m in LEVEL_LINE.finditer(text)]
    if any(re.match(r"Strict\b", v) for v in values):
        return "Strict", ""
    said = values[0] if values else None
    names = LEVEL_WORD.findall(said or "")
    if len({n.lower() for n in names}) == 1 and said.lower().startswith(names[0].lower()):
        return names[0].capitalize(), ""
    what = "工單沒有 GOVERNANCE 這一行" if said is None else f"等級寫成「{said[:60]}」，認不得"
    fix = "把那行寫成 GOVERNANCE = Direct、Standard 或 Strict 其中一個"
    if order_age(path, tools) == "old":
        return None, f"NOT_CHECKED GOVERNANCE: {what}；這是升級前的舊工單，Strict 才有的檢查沒有做，不算通過。要查就{fix}"
    return "Strict", f"GOVERNANCE: {what}，照最嚴的 Strict 查。{fix}"


def now_utc(override=None):
    """Now (aware, UTC), or the --now ISO text a test passes."""
    if override:
        parsed = parse_iso(override)
        if parsed is None:
            raise ValueError(f"--now {override!r} is not an ISO time")
        return parsed
    return datetime.datetime.now(datetime.timezone.utc)


def parse_iso(text, local=False):
    """An aware datetime from ISO 8601 text (Z or z allowed; no zone = UTC), or None.

    5.0.0 C2W (總監 ruling B, pulled in from dsh_session.parse_iso_local / dsh_wake.parse_time): local=True reads a
    time without a zone as the machine's local time (what a person types for a wake time), so an adapter keeps its own
    meaning and still uses this one reader."""
    if not isinstance(text, str) or not text.strip():
        return None
    value = text.strip()
    if value.endswith(("Z", "z")):
        value = value[:-1] + "+00:00"
    # 5.0.0 (KI-100): Python before 3.11 reads only 3 or 6 fraction digits; logs write 1-9 (JS, .NET 7, Go 9):
    # pad or cut to 6 (microseconds) so every supported Python reads the same time
    value = re.sub(r"([T ]\d{2}:\d{2}:\d{2})[.,](\d+)", lambda m: f"{m.group(1)}.{(m.group(2) + '000000')[:6]}", value,
                   count=1)
    try:
        stamp = datetime.datetime.fromisoformat(value)
    except ValueError:
        return None
    if stamp.tzinfo:
        return stamp
    return stamp.astimezone() if local else stamp.replace(tzinfo=datetime.timezone.utc)


def iso(stamp):
    return stamp.astimezone(datetime.timezone.utc).isoformat(timespec="seconds").replace("+00:00", "Z")


# 5.0.0 C2W (總監 ruling B; was a copy in tools/selftest.py and in 3 variant selftests): the git seal every selftest puts
# on its own environment. The host's git command-line config (GIT_CONFIG_COUNT / KEY_n / VALUE_n / PARAMETERS, what
# `git -c` hands down) and GIT_CONFIG_GLOBAL / SYSTEM / NOSYSTEM are dropped; GIT_CONFIG_GLOBAL then points at the
# empty os.devnull (no ~/.gitconfig alias, hook path, autocrlf or init setting reaches a test repo, as on a CI runner)
# and core.longpaths=true (a long TMP on Windows). Repository-level config is untouched.
GIT_SEAL_RE = re.compile(r"GIT_CONFIG_(?:COUNT|PARAMETERS|KEY_\d+|VALUE_\d+|GLOBAL|SYSTEM|NOSYSTEM)", re.I)


def seal_git_env(env):
    """Drop the host's git config variables from env (a dict or os.environ), put the selftests' own in; returns env."""
    for key in [k for k in env if GIT_SEAL_RE.fullmatch(k)]:
        del env[key]
    env.update({"GIT_CONFIG_COUNT": "1", "GIT_CONFIG_KEY_0": "core.longpaths", "GIT_CONFIG_VALUE_0": "true",
                "GIT_CONFIG_GLOBAL": os.devnull})
    return env


TOML_BASIC = re.compile(r'"((?:[^"\\\n]|\\.)*)"')
TOML_MISSING = object()


def _toml_scalar(text, at):
    """(value, end) of the one-line string, true / false or integer at AT; (TOML_MISSING, AT) for anything else."""
    char = text[at:at + 1]
    if char == "'":
        end = text.find("'", at + 1)
        if end < 0 or "\n" in text[at + 1:end]:
            return TOML_MISSING, at
        return text[at + 1:end], end + 1
    if char == '"':
        found = TOML_BASIC.match(text, at)
        if not found:
            return TOML_MISSING, at
        try:
            return json.loads(found.group(0)), found.end()
        except ValueError:
            return TOML_MISSING, at
    word = re.match(r"(true|false|[+-]?\d+)(?=[ \t]*(?:#|\r?\n|$|,|\]))", text[at:])
    if word:
        value = word.group(1)
        return (value == "true") if value in ("true", "false") else int(value), at + len(value)
    return TOML_MISSING, at


def _toml_fallback(text, key):
    """KEY's top-level value without a TOML library (Python 3.9 / 3.10): a one-line basic or literal string, true /
    false, an integer, or an array of those (comments and line breaks allowed); TOML_MISSING when the key is absent,
    sits in a table or holds anything else."""
    name = re.escape(key)
    head = re.compile(r"(?m)^[ \t]*(\[|(?:\"" + name + r"\"|'" + name + r"'|" + name + r")[ \t]*=[ \t]*)")
    match = head.search(text)
    if match is None or match.group(1) == "[":
        return TOML_MISSING  # absent, or a table starts first: the key is not at the top level
    i = match.end()
    if text[i:i + 1] != "[":
        value, end = _toml_scalar(text, i)
        rest = text[end:].split("\n", 1)[0].strip()
        return value if value is not TOML_MISSING and (not rest or rest.startswith("#")) else TOML_MISSING
    items, i = [], i + 1
    while i < len(text):
        char = text[i]
        if char in " \t\r\n,":
            i += 1
        elif char == "#":
            end = text.find("\n", i)
            i = len(text) if end < 0 else end
        elif char == "]":
            return items
        else:
            value, end = _toml_scalar(text, i)
            if value is TOML_MISSING:
                return TOML_MISSING
            items.append(value)
            i = end
    return TOML_MISSING


def toml_key(text, key, default=None):
    """5.0.0 C2W (base pullback of cdx KI-218): KEY's value at the top level of a TOML text (a config.toml), or DEFAULT
    when the key is absent or the text cannot be read. Python 3.11+ reads the whole text with tomllib; 3.9 / 3.10 (no
    tomllib, and DW takes no new dependency) read only a top-level one-line string, true / false, integer or array of
    those (_toml_fallback), which is what the variants read (Codex project_doc_fallback_filenames). A BOM is dropped."""
    if not isinstance(text, str):
        return default
    text = text.lstrip("﻿")
    try:
        import tomllib
    except ImportError:
        value = _toml_fallback(text, key)
        return default if value is TOML_MISSING else value
    try:
        data = tomllib.loads(text)
    except (tomllib.TOMLDecodeError, ValueError, TypeError):
        return default
    return data.get(key, default)


def suggest_wake(reset, margin_min=2, most=3, least=2):
    """The wake time for a known reset time: reset + 2-3 minutes (most, least: a project that set another margin). It never computes a reset time itself."""
    if reset is None:
        raise ValueError("no reset time: write RESET_AT: UNKNOWN and poll every 30 minutes instead")
    if not least <= margin_min <= most:
        raise ValueError("the margin is 2 or 3 minutes" if most == 3 else f"the margin is 2 to {most} minutes")
    return reset + datetime.timedelta(minutes=margin_min)


# ---- .gitignore ----

# 5.0.0 C3L4 (KI-257, from the dsh variant's KI-124): the files macOS Finder and Windows Explorer leave in any folder
OS_JUNK = (".DS_Store", "Thumbs.db")


def ensure_gitignore(folder, lines):
    """5.0.0 C3L4 (S9, KI-256): make <folder>/.gitignore hold each of `lines`, adding only the ones it lacks at its end.
    Lines already there are never touched or moved: no rewrite, no reorder, the file's own newline (LF or CRLF) and
    BOM are kept. A line is "there" when a line of the file is the same after stripping blanks. A pattern the file
    negates (`!<line>`) is a choice someone made and is not added back. No .gitignore: one is made with the lines.
    Blank lines and repeats in `lines` are dropped. Returns the lines it added (empty: nothing changed, nothing
    written). Every install path (install, bootstrap, the variants' setup) calls this one, so they all write the same."""
    path = pathlib.Path(folder) / ".gitignore"
    raw = path.read_bytes() if path.is_file() else b""
    bom = b"\xef\xbb\xbf" if raw.startswith(b"\xef\xbb\xbf") else b""
    text = raw[len(bom):].decode("utf-8")
    have = {line.strip() for line in text.splitlines()}
    wanted, add = [], []
    for line in (str(x).strip() for x in lines):
        if line and line not in wanted:
            wanted.append(line)
    for line in wanted:
        if line not in have and ("!" + line) not in have:
            add.append(line)
    if not add:
        return []
    newline = "\r\n" if "\r\n" in text else "\n"
    joint = newline if text and not text.endswith(("\n", "\r")) else ""
    path.write_bytes(bom + (text + joint + newline.join(add) + newline).encode("utf-8"))
    return add


# 5.0.0 C4B B3 (cdx ask 3, agy 0231e34): DW's own runtime state folder (stop_gate.state_dir and loop_guard.state_dir
# default) and the line a project .gitignore uses for it
STATE_DIR_NAME = ".dw_state"
STATE_IGNORE_LINE = ".dw_state/"


def ready_state_dir(folder):
    """5.0.0 C4B B3: make the state folder (mkdir -p) before a state file is written into it. A folder named .dw_state
    (DW's own runtime state: rule_hints rounds and approvals, hints rounds, wake timers, the wake_os record, loop_guard
    rings) also ignores itself: ensure_gitignore(folder, ["*"]) adds `*` to its .gitignore (lines already there are
    kept; a `!*` there is someone's choice and stays). So git status, worktree.uncommitted, handoff and scope_check
    never count the hooks' own writes as work, in every worktree and after a fresh clone, with no install step. A state
    folder with another name (a project's own state_dir setting) is only made. Returns the folder; an OSError while
    making the folder is raised, one while writing the .gitignore is not (the state write goes on)."""
    folder = pathlib.Path(folder)
    folder.mkdir(parents=True, exist_ok=True)
    if folder.name == STATE_DIR_NAME:
        try:
            ensure_gitignore(folder, ["*"])
        except (OSError, UnicodeDecodeError):
            pass
    return folder


# ---- a variant's self-test suite ----

class SuiteSkip(Exception):
    """5.0.0 C3L4 (KI-257): a suite test that cannot run here; the message is the reason (regress_all.py: a SKIP fails)."""


def suite_hooks(namespace):
    """5.0.0 C3L4 (KI-257, from the dsh suite selftest_deepseek.py): give a variant's self-test suite what
    tools/regress_all.py reads to run one registered test of it, in one line at the top of the suite:
    `_runtime.suite_hooks(globals())`. Puts in `checks` (checks made so far), `failures` and `skipped` (one line per
    failed / skipped test), `Skip` (raise it to skip: the message is the reason), `require(condition, message)`
    (one check: counts it, raises AssertionError when it is false) and `guarded(function, *args)` (runs one test; a
    raised AssertionError becomes a line in failures, a Skip a line in skipped). A name the suite already defines is
    kept (its own counter, its own runner), so it can be added to an existing suite. Returns the namespace."""
    def require(condition, message):
        namespace["checks"] += 1
        if not condition:
            raise AssertionError(message)

    def guarded(function, *args):
        try:
            function(*args)
        except namespace["Skip"] as error:
            namespace["skipped"].append(f"{function.__name__}: {error}")
        except AssertionError as error:
            namespace["failures"].append(f"{function.__name__}: {error}")

    for name, value in (("checks", 0), ("failures", []), ("skipped", []), ("Skip", SuiteSkip), ("require", require),
                        ("guarded", guarded)):
        namespace.setdefault(name, value)
    return namespace


# ---- processes ----

def _psutil():
    try:
        import psutil  # noqa: PLC0415 - optional, used only when installed
        return psutil
    except ImportError:
        return None


# 4.0.0 B8g: every source of a start time gives Unix seconds (since 1970-01-01 UTC), the base psutil uses, so a value
# one Python wrote (with psutil) and another reads (without it) compare. Before, Windows without psutil gave FILETIME
# seconds since 1601 and Linux without psutil clock ticks since boot: dwlock took a live owner for a reused PID.
WINDOWS_EPOCH_OFFSET = 11644473600  # seconds from 1601-01-01 (FILETIME) to 1970-01-01


def filetime_seconds(high, low):
    """A Windows FILETIME (100 ns steps since 1601-01-01 UTC) as Unix seconds."""
    return ((int(high) << 32) + int(low)) / 1e7 - WINDOWS_EPOCH_OFFSET


def boot_time(proc="/proc"):
    """Linux boot time in Unix seconds: the btime line of /proc/stat, or None. The kernel's own value; psutil reads the
    same line, so the start times below equal psutil's create_time()."""
    try:
        for line in pathlib.Path(proc, "stat").read_text().splitlines():
            if line.startswith("btime "):
                return float(line.split()[1])
    except (OSError, ValueError, IndexError):
        pass
    return None


def proc_created(pid, proc="/proc", tick=None):
    """Start time from /proc/<pid>/stat in Unix seconds: boot time + field 22 (clock ticks after boot) / SC_CLK_TCK.
    0.0 when the process is there but the boot time cannot be read; None when it is gone."""
    stat = pathlib.Path(proc, str(int(pid)), "stat").read_text()
    ticks = float(stat[stat.rindex(")") + 2:].split()[19])
    boot = boot_time(proc)
    if boot is None:
        return 0.0
    return boot + ticks / (tick or os.sysconf("SC_CLK_TCK"))


def process_created(pid):
    """Start time of a live process in Unix seconds (psutil's create_time() base, with or without psutil; 4.0.0 B8g),
    0.0 when it lives but its start cannot be read, or None when it is gone or cannot be read."""
    ps = _psutil()
    if ps is not None:
        try:
            return float(ps.Process(pid).create_time())
        except Exception:  # noqa: BLE001 - gone or no access
            return None
    if os.name == "nt":
        import ctypes  # noqa: PLC0415
        from ctypes import wintypes  # noqa: PLC0415
        kernel = ctypes.WinDLL("kernel32", use_last_error=True)
        kernel.OpenProcess.restype = wintypes.HANDLE
        handle = kernel.OpenProcess(0x1000, False, int(pid))  # PROCESS_QUERY_LIMITED_INFORMATION
        if not handle:
            return None
        try:
            code = wintypes.DWORD()
            if not kernel.GetExitCodeProcess(handle, ctypes.byref(code)) or code.value != 259:  # STILL_ACTIVE
                return None
            times = [wintypes.FILETIME() for _ in range(4)]
            if not kernel.GetProcessTimes(handle, *[ctypes.byref(t) for t in times]):
                return None
            return filetime_seconds(times[0].dwHighDateTime, times[0].dwLowDateTime)
        finally:
            kernel.CloseHandle(handle)
    try:
        return proc_created(pid)
    except (OSError, ValueError, IndexError):
        try:
            os.kill(int(pid), 0)
            return 0.0
        except OSError:
            return None


def same_start(recorded, now, boot=None, tick=None):
    """True when a recorded start time is now's process, within 1 s. A value written before 4.0.0 B8g without psutil
    is read in its own base and converted, never trusted as is: FILETIME seconds since 1601 (Windows) and clock ticks
    after boot (Linux, with boot and tick). A reused PID started at another time matches none of them, so an old lock
    file is neither taken for dead while its owner runs nor kept alive for ever."""
    recorded, now = float(recorded), float(now)
    if abs(recorded - now) <= 1.0 or abs(recorded - WINDOWS_EPOCH_OFFSET - now) <= 1.0:
        return True
    return bool(boot is not None and tick and abs(boot + recorded / tick - now) <= 1.0)


def owner_alive(pid, created=None):
    """True when the process lives and (when both are known) started at the recorded time: a reused PID is dead."""
    if not isinstance(pid, int) or isinstance(pid, bool) or pid <= 0:
        return False
    now_created = process_created(pid)
    if now_created is None:
        return False
    if created not in (None, 0, 0.0) and now_created not in (0, 0.0):
        linux = os.name != "nt" and os.path.isdir("/proc")
        boot, tick = (boot_time(), os.sysconf("SC_CLK_TCK")) if linux else (None, None)
        if not same_start(created, now_created, boot, tick):
            return False
    return True


# ---- 4.0.0 B8c: platform-only settings, filled or not ----

def settings_report(settings):
    """[(SET|NOT_SET, name, detail)] for the runtime settings only a platform can fill. NOT_SET means the tool that
    needs it answers NOT_AVAILABLE (it never guesses); doctor.py and _runtime.py --check print it."""
    usage, out = settings["usage"], []

    def one(filled, name, set_detail, unset_detail):
        out.append(("SET", name, set_detail) if filled else ("NOT_SET", name, unset_detail))

    typing = settings["restart"].get("typing_file")
    one(bool(typing), "restart.typing_file", f"{typing}",
        "pause_ctl restart cannot see whether the user is typing (NOT_AVAILABLE)")
    one(bool(usage.get("file")), "usage.file", f"{usage.get('file')}",
        "usage_line has no usage file (accounts or --usage-file may still give one)")
    accounts = usage.get("accounts")
    source = usage.get("account_file") or (f"${usage['account_env']}" if usage.get("account_env") else None)
    one(isinstance(accounts, dict) and bool(accounts) and bool(source), "usage.accounts",
        f"{len(accounts or {})} account(s), current account from {source}",
        "accounts (name -> usage file) and account_file or account_env needed; usage_line account: NOT_AVAILABLE")
    exempt = usage.get("exempt_pct")
    one(exempt is not None, "usage.exempt_pct", f"{exempt} (cap at {usage['stop_pct']}+{exempt}%)",
        "no cap on wrap-up work past the stop line")
    registry = settings["locks"].get("registry")
    one(bool(registry), "locks.registry", f"{registry}", "locks of other projects are not visible here")
    timers = settings["stop_gate"].get("timer_registry")
    one(bool(timers), "stop_gate.timer_registry", f"{timers}", "wake timers are not listed by stop_gate leftovers")
    return out


def main(argv=None):
    sys.stdout.reconfigure(encoding="utf-8")
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--config", help="director_work.json (its runtime block)")
    ap.add_argument("--check", action="store_true",
                    help="list which platform-only settings are filled (RUNTIME_SETTING lines); exit 0")
    a = ap.parse_args(argv)
    try:
        settings, base = load_runtime(a.config)
    except ValueError as error:
        print(f"RUNTIME: INVALID {error}")
        return 2
    if a.check:
        rows = settings_report(settings)
        for status, name, detail in rows:
            print(f"RUNTIME_SETTING: {status} {name}: {detail}")
        filled = sum(1 for row in rows if row[0] == "SET")
        print(f"RUNTIME_SETTINGS: set={filled} not_set={len(rows) - filled}")
        return 0
    print(json.dumps({"base": str(base), "runtime": settings}, ensure_ascii=False, indent=1))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())

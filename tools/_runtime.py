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

Reset time (R-13): this file does not read reset times. stop_gate.py wake uses the shared reader
tools/reset_time.py (wake_plan); suggest_wake() below only adds the 2-3 minute margin to a reset time that reader
returned, and refuses when there is none. Standard library only; psutil is used when it is installed.
"""
import argparse
import copy
import datetime
import json
import os
import pathlib
import re
import sys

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
                  "max_blocks": 1, "dispatch_log": None, "legal_marker": "BLOCKED_ON_PO",
                  # 4.0.0 B7 (N13): a done claim with no real output blocks once (None = stop_gate.DONE_CLAIM)
                  "done_needs_output": True, "done_claim": None,
                  # 4.0.0 B9a (P2-4): with no transcript, a file named as output must be newer than this many seconds
                  "output_fresh_s": 3600,
                  # 4.0.0 B8c: wake timers the wake tools set (leftovers lists them); a closing message that cites
                  # a PO instruction with no source reminds, or blocks with po_source_strict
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
             "reason": "a recursive delete cannot be undone; move the folder to the trash (delete_guard.py --trash)"},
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
              "director_may_write": []},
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


def load_runtime(config=None):
    """(settings, base folder): the runtime block of director_work.json over DEFAULTS. A config that cannot be read
    raises ValueError; no config gives the defaults with the current folder as base."""
    if not config:
        return copy.deepcopy(DEFAULTS), pathlib.Path.cwd()
    path = pathlib.Path(config)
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


def at(base, value):
    """A configured path, relative to base; None stays None."""
    if value in (None, ""):
        return None
    path = pathlib.Path(value)
    return path if path.is_absolute() else base / path


def dig(data, dotted):
    """data["a"]["b"] for "a.b"; None when any part is missing."""
    for part in str(dotted).split("."):
        if not isinstance(data, dict) or part not in data:
            return None
        data = data[part]
    return data


# ---- hook input and output (the runtime guards share these; lang_check.py --hook keeps its own on purpose: it never
# exits non-zero and answers with systemMessage, so a broken language check can never block a stop) ----

def read_hook_input(stream=None):
    """The hook's stdin JSON object; {} when stdin is empty, not JSON or not an object."""
    stream = stream or sys.stdin
    try:
        text = stream.read()
    except (OSError, ValueError):
        return {}
    try:
        data = json.loads(text) if text and text.strip() else {}
    except ValueError:
        return {}
    return data if isinstance(data, dict) else {}


PRETOOL_JSON = "pretool-json"  # 5.0.0 C4B B4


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


# ---- time ----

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


def suggest_wake(reset, margin_min=2):
    """The wake time for a known reset time: reset + 2-3 minutes. It never computes a reset time itself."""
    if reset is None:
        raise ValueError("no reset time: write RESET_AT: UNKNOWN and poll every 30 minutes instead")
    if not 2 <= margin_min <= 3:
        raise ValueError("the margin is 2 or 3 minutes")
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

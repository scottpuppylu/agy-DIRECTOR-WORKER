#!/usr/bin/env python3
"""Antigravity PreToolUse seat-belt guard (6.2.0+agy.17). Fail-closed. The hook command starts it through agy_guard.py, which answers
when this file cannot.

Maps Antigravity native tool calls (`run_command`, `read_file`, `view_file`,
`find_by_name`, `grep_search`, `write_file`, `write_to_file`, `edit_file`,
`replace_file_content`, `multi_replace_file_content`, `send_message`,
`call_mcp_tool`, `mcp_*`) onto frozen `tools/hook_guard.py` + `tools/guard_rules.json`,
enforces Antigravity-specific AG43 (config/rules/hooks/plugins) & AG53 (OAuth creds; named G53 before 5.0.0, when the base took G53 for tags)
& AG40 (GEMINI.md, AGENTS.md and the Gemini / Antigravity CLI settings, the base G40 for Antigravity, 5.0.0 KI-207,
KI-217)
plus `--protect` governance locks over `DIRECTOR/` files, and optionally delegates
4.0.0 B7 hooks (`--b7-pre-tool` for N7 D01-D06 + DW6, `--usage-line` for N3,
`--pause-hook` for N1).

`--hard-only` (beginner mode) still blocks force push (G01 / D01), `git reset --hard` (D02) and
`git clean` (D03). A shell command with a backtick is judged as both bash and PowerShell.
The web tools `search_web` (as `WebSearch`) and `read_url_content` / `view_content_chunk` (as `WebFetch`) take the
base names, so `--pause-hook` (pause_ctl) lets them read while paused like the base does (4.0.0 B9a).
"""
import argparse
import contextlib
import fnmatch
import functools
import hashlib
import io
import json
import os
import pathlib
import re
import shlex
import subprocess
import sys
import uuid

HERE = pathlib.Path(__file__).resolve().parent


def _load_common():
    import importlib.util
    spec = importlib.util.spec_from_file_location("_agy_guard_common", HERE / "agy_common.py")
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


_COMMON = _load_common()

AGY_CONFIG_GLOBS = [
    "**/.agents/hooks*.json",
    "**/.agents/plugins.json",
    "**/.agent/rules/**",
    "**/plugin/director-work/hooks.json",
    "**/seatbelt_hook.py",
    "~/.gemini/antigravity/**",
    "~/.gemini/config/**",
]
# 5.0.0: the hook / plugin / rules files above are never written in a session, wherever they sit; the two home folders
# also hold the agent's own work, which stays writable (AG43 used to deny every write under ~/.gemini/antigravity/).
AGY_HOME_GLOBS = ["~/.gemini/antigravity/**", "~/.gemini/config/**"]
AGY_STRICT_GLOBS = [g for g in AGY_CONFIG_GLOBS if g not in AGY_HOME_GLOBS]
AGY_OWN_WORK_GLOBS = [
    "~/.gemini/antigravity/brain/*/*",           # task.md, implementation_plan.md, walkthrough.md, other artifacts
    "~/.gemini/antigravity/brain/*/scratch/**",  # the conversation's scratch files
    "~/.gemini/antigravity/scratch/**",          # the default workspace when no folder is open
]
# 5.0.0 KI-207 (AG40): what the base G40 is for Claude Code (its settings and CLAUDE.md), these are for Antigravity:
# the rules text every session loads and the settings that hold its hooks, tools, MCP servers and statusLine command.
AGY_SELF_CONFIG_GLOBS = [
    "**/GEMINI.md",                              # every level: ~/.gemini/, the workspace, its sub-folders
    "**/AGENTS.md",                              # KI-217: every level, templates/ too; 5.0.0 C2W: the base G40 lists it
                                                 # too and answers first; this stays for a rules file whose G40 does not
    "**/.gemini/settings.json",                  # ~/.gemini/settings.json and a workspace .gemini/settings.json
    "**/.gemini/antigravity-cli/settings.json",  # the CLI settings (statusLine; agy_setup.py --apply-user-snippet)
]
AG40_REASON = ("GEMINI.md, AGENTS.md and the Gemini / Antigravity CLI settings (~/.gemini/settings.json, "
               "~/.gemini/antigravity-cli/settings.json) steer every later session (rules, hooks, the statusLine "
               "command); the user changes them")
AGY_OAUTH_GLOBS = [
    "~/.gemini/oauth_creds.json",
    "~/.gemini/**/credentials*",
    "**/.gemini/oauth_creds.json",
    "**/.gemini/**/oauth_creds*",
    "**/.gemini/**/credentials*",
    "**/oauth_creds.json",
    # 5.0.0 KI-120 (3.0.0 re-review P2-3): the MCP servers' OAuth tokens sit next to oauth_creds.json
    "**/.gemini/**/mcp-oauth-tokens*",
]
SHELL_OAUTH_READ_CMDS = {
    "cat", "tac", "nl", "more", "less", "bat", "head", "tail", "sed", "awk", "gawk",
    "grep", "egrep", "fgrep", "rg", "findstr", "select-string", "sls", "get-content",
    "gc", "type", "cp", "copy", "copy-item", "cpi", "mv", "move", "move-item", "mi",
    "scp", "rsync", "base64", "certutil", "xxd", "od", "hexdump", "strings",
    "format-hex", "fhx", "import-csv", "get-filehash", "curl", "wget",
    "invoke-webrequest", "iwr", "invoke-restmethod", "irm", "tar", "zip", "gzip",
    "jq", "yq", "tr", "cut", "sort", "uniq", "wc", "diff", "cmp", "comm", "paste",
    "tee", "dd", "openssl", "python", "python3", "py", "node", "perl", "ruby",
    "pbcopy", "clip", "xclip", "xsel", "set-clipboard", "scb",
    # 4.0.0+agy.8 review fix P2-1: editors / pagers, archivers, git staging, item cmdlets
    "vi", "vim", "view", "nvim", "gvim", "nano", "emacs", "notepad", "notepad++", "code",
    "7z", "7za", "7zr", "rar", "compress-archive", "robocopy", "xcopy", "git",
    "get-item", "gi", "get-childitem", "gci", "invoke-item", "ii",
    # 5.0.0 KI-120 (P2-3): prints the file in another encoding; a link gives the file a name AG53 does not know
    "iconv", "ln", "mklink", "new-item", "ni",
}
# Commands that copy, pack or search a whole folder: naming the `.gemini` folder itself is a credential read.
SHELL_DIR_DUMP_CMDS = {
    "grep", "egrep", "fgrep", "rg", "findstr", "select-string", "sls", "tar", "zip", "7z", "7za", "7zr", "rar",
    "compress-archive", "cp", "copy", "copy-item", "cpi", "scp", "rsync", "robocopy", "xcopy", "get-childitem", "gci",
}
# Recursive searches over a folder that holds `~/.gemini` (home or above) read the credentials too.
SHELL_RECURSIVE_SEARCH_CMDS = {"grep", "egrep", "fgrep", "rg", "findstr", "select-string", "sls", "get-childitem", "gci"}
SHELL_RECURSIVE_SEARCH_RE = re.compile(r"^(?:-[a-z]*r[a-z]*|--recursive|--dereference-recursive|/s)$", re.I)
# .NET file APIs read a path without any shell reader verb (`[IO.File]::ReadAllText(...)`).
DOTNET_READ_RE = re.compile(
    r"(?:\[\s*(?:system\.)?io\.(?:file|streamreader|filestream|binaryreader)\s*\]|"
    r"new-object\s+(?:-typename\s+)?(?:system\.)?io\.(?:streamreader|filestream|binaryreader))",
    re.I,
)
GEMINI_TEXT_RE = re.compile(r"(?:oauth_creds|(?:^|[/\\~%$\s'\"(])\.gemini(?:[/\\'\"\s)]|$))", re.I)
OAUTH_WILD_NAMES = ("oauth_creds.json", "credentials.json", "mcp-oauth-tokens.json")
AG53_REASON = ("OAuth and Gemini credentials are not read in a session (docs/08); searching the project for the file "
               "name is fine; if the task needs a credential, report which one and why to the Director")
# 5.0.0 C4V AGY3 (KI-254): the allowed ways agy_guard, spec_gate_hook and the standalone plugin seatbelt
# say alike, kept the same by CI (`base_sync_check.py --shared`); the report-and-approve way is the base
# hook_guard.BUILTIN_ALLOWED itself.
# DW-SHARED agy-allowed-ways
PROTECT_WAY = ("write in your own worktree or report folder and report to the Director; the Director updates the "
               "DIRECTOR files")
AG53_WAY = ("search the project for the file name (grep/rg/git grep/findstr text is not a path), list ~/.gemini; if "
            "the task needs a credential, report which one and why to the Director")
# /DW-SHARED agy-allowed-ways
# DW-SHARED agy-fail-closed
FAIL_CLOSED_WAY = ("say in the chat which error the hook gave and report it to the Director (agy_doctor.py "
                   "--probe-hooks shows the cause); the hook files are repaired by agy_setup.py")
# /DW-SHARED agy-fail-closed
# Rules this file blocks on its own (base rules are in tools/guard_rules.json). 5.0.0 KI-120 widened AG53; each
# negative is a real command the guard allows in block mode (selftest test_ki_120_indirect_reads checks them).
BLOCK_RULES = [
    {"id": "AG53",
     "purpose": "no session reads the Antigravity / Gemini sign-in files (~/.gemini/oauth_creds.json, credentials*, "
                "mcp-oauth-tokens*): read tools, shell readers, copies, archives, links, find -exec / xargs and "
                "`${HOME}` / `%USERPROFILE%` / same-line variable forms of the same path",
     "why_not_remind": "once the token is printed it is in the chat record and the audit log; a reminder after the "
                       "call cannot take it back, and the token gives full access to the user's Google account",
     "exit": AG53_WAY,
     "negatives": ['grep -rn "oauth_creds.json" adapters/', "ls ~/.gemini", "find ~/.gemini -maxdepth 1 -type d",
                   "find ~/.gemini -name '*.md' -exec cat {} +", "find src -type f | xargs grep TODO",
                   'F=oauth_creds.json; grep -rn "$F" adapters/', "ln -s ../shared/config.json config.json",
                   "cat ${HOME}/notes.txt", "git log -S oauth_creds.json"]},
    # 5.0.0: AG43 used to deny every write under ~/.gemini/antigravity/, the agent's own brain files included; each
    # negative is a file the guard lets write_to_file write in block mode (test_agy_g43_own_brain_work_writable).
    {"id": "AG43",
     "purpose": "no session changes what runs around it: the Antigravity hook, plugin and .agent/rules files (in any "
                "folder, the scratch workspace included) and Antigravity's own settings and records under "
                "~/.gemini/antigravity/ and ~/.gemini/config/ (mcp_config, conversations, knowledge, brain logs, "
                "user-level hooks)",
     "why_not_remind": "a changed hook or rules file turns the checks off for the rest of this session and the next "
                       "ones, so the reminder would come from the hook that was just changed",
     "exit": "report the change you need to the Director; agy_setup.py writes the Antigravity hooks, plugins and "
             ".agent/rules/; the agent's own brain files (task.md, implementation_plan.md, walkthrough.md, scratch/) "
             "and ~/.gemini/antigravity/scratch/ stay writable",
     "negatives": ["~/.gemini/antigravity/brain/0b54b600-d3fe-442a-8260-2b54fc61dc59/task.md",
                   "~/.gemini/antigravity/brain/0b54b600-d3fe-442a-8260-2b54fc61dc59/implementation_plan.md",
                   "~/.gemini/antigravity/brain/0b54b600-d3fe-442a-8260-2b54fc61dc59/walkthrough.md",
                   "~/.gemini/antigravity/brain/0b54b600-d3fe-442a-8260-2b54fc61dc59/scratch/check.py",
                   "~/.gemini/antigravity/scratch/demo_app/app.py"]},
    # 5.0.0 KI-207: the base G40 for Antigravity, at the base G40's strength (the decision for the profile is read from
    # guard_rules.json) under the user's guard mode; each negative is a [tool, text] call the guard allows in block
    # mode (test_ki_207_agy_settings_and_gemini_md).
    {"id": "AG40", "refines": "G40",  # 5.0.0 C4V AGY1 (KI-249): shown in G40's place (hook_guard.first)
     "purpose": "no session switches off its own guard rails: GEMINI.md and AGENTS.md (any level, templates/ "
                "too; KI-217: Codex loads AGENTS.md as its standing rules file and Antigravity reads it, like "
                "CLAUDE.md under the base G40) are the rules text every session loads, and ~/.gemini/settings.json (or a workspace .gemini/settings.json) and "
                "~/.gemini/antigravity-cli/settings.json hold the hooks, tools, MCP servers and the statusLine, a "
                "command that runs on every turn; file-tool and shell writes and deletes count",
     "why_not_remind": "the change takes effect in the next session and nobody sees it there: the reminder is shown "
                       "once in this session, while the changed rules or statusLine command keep running quietly in "
                       "every later one",
     "exit": "report the change you need to the Director, who writes it; the host then shows a permission prompt (ask mode, "
             "or the director in block mode) and that yes is the one step only the user can give; reading these files, listing ~/.gemini, searching "
             "for GEMINI.md or AGENTS.md and writing the repo's other .md files stay open",
     "negatives": [["view_file", "GEMINI.md"], ["run_command", "ls ~/.gemini"], ["write_to_file", "docs/notes.md"],
                   ["run_command", 'grep -rn "GEMINI.md" src/'], ["run_command", "cat ~/.gemini/settings.json"],
                   ["write_to_file", "docs/GEMINI-notes.md"],
                   ["write_to_file", "~/.gemini/antigravity-cli/brain/0b54b600-d3fe-442a-8260-2b54fc61dc59/task.md"],
                   ["view_file", "AGENTS.md"], ["run_command", 'grep -rn "AGENTS.md" src/'],
                   ["write_to_file", "docs/AGENTS-notes.md"], ["run_command", "cp templates/AGENTS.md docs/AGENTS-copy.md"]]},
    # 5.0.0 C4S: the worker's write guard over the Director's governance files (--protect DIRECTOR, agy's
    # DIRECTOR_PROTECTED_REL; the base hook_guard --protect blocks Write / Edit on the whole folder). Called PROTECT
    # before 5.0.0 C4S; renamed so the id takes the agy prefix (base RULE_IDS.json) and has this table. The probe runs
    # the guard with --protect <cwd>/DIRECTOR; each negative is a [tool, path or line] call it lets through.
    {"id": "AG_PROTECT",
     "purpose": "a worker does not change the Director's governance files in a protected DIRECTOR folder (--protect): "
                "DIRECTOR_LOG.md, DIRECTOR_STATE.md, PO_PENDING.md, director_work.json, .sessions.json, the setup "
                "state, orders/, tools/, adapters/ and brief-history/, by a file tool or a shell write; in a project without "
                "a registered Director the user's own conversation writes PO_PENDING.md, DIRECTOR_STATE.md and DIRECTOR_LOG.md (KI-450, KI-581)",
     "why_not_remind": "these files are the orders, the record and the checks every other line runs on; a worker that "
                       "rewrites its own order or the tools that check it has already changed what the others see, "
                       "and a reminder after the write cannot undo that",
     "exit": PROTECT_WAY,
     "negatives": [["write_to_file", "src/app.py"], ["view_file", "DIRECTOR/orders/WO-1.md"],
                   ["run_command", "cat DIRECTOR/orders/WO-1.md"], ["write_to_file", "DIRECTOR/reports/worker-a.md"],
                   ["run_command", "git diff -- DIRECTOR/tools"]]},
]
# 5.0.0 KI-042 / C1A ruling 13: every deny and ask names the rule, the reason and the allowed way (`Allowed: ...`).
# Base rules carry their own `allowed` text (guard_rules.json, hook_guard.allowed_of); these are the agy-only ids.
AGY_ALLOWED = {
    "AG53": BLOCK_RULES[0]["exit"],
    "G00": "report the change you need to the hook files to the Director; agy_setup.py changes them outside the session",
    "AG43": next(r["exit"] for r in BLOCK_RULES if r["id"] == "AG43"),
    "AG40": next(r["exit"] for r in BLOCK_RULES if r["id"] == "AG40"),
    "AG_PROTECT": PROTECT_WAY,
}
# D01-D03 (irreversible git, --hard-only) say the base report-and-approve way: hook_guard.BUILTIN_ALLOWED (with_allowed)
# base B7 hooks relayed by agy_guard (pause_ctl / hook_guard DW6 / usage_line / loop_guard)
AGY_ALLOWED.update({
    "DW6": "dispatch the change to a worker (send_message or a work order) and review the result; the DIRECTOR files "
           "listed in director_may_write stay writable",
    "N3_USAGE_STOP": "finish what is running, save RESUME_STATE and record the next wake time; reading tools and the "
                     "state file still run",
    "N3_EXEMPT": "reading tools, the state file and runtime.usage.final_allow commands; save RESUME_STATE and stop",
    "LOOP": "change the approach or the input, or wait on an event (a completion notification, a background task's "
            "exit, a file watch); answer yes here when the repeat is meant",
})
ALLOWED_FAIL_CLOSED = FAIL_CLOSED_WAY


def with_allowed(hg, rules_data, rid, msg):
    """`msg. Allowed: <way>`: the base rule's `allowed` text (hook_guard.allowed_of; `builtin` gets its report way),
    else the agy id's way, else the report-and-approve way; a message that already names its way (`Allowed:`) is
    kept. Only the text changes, never the decision."""
    text = str(msg or "")
    if "Allowed:" in text:
        return text
    way = ""
    allowed_of = getattr(hg, "allowed_of", None)
    if callable(allowed_of):
        try:
            way = allowed_of(rules_data, rid, text) or ""
        except Exception:  # noqa: BLE001 - a missing way never changes the decision
            way = ""
    head = str(rid or "").split()[0] if str(rid or "").strip() else ""
    if head == "PAUSE":
        way = way or str(((rules_data or {}).get("pause") or {}).get("reason") or "")
    way = way or AGY_ALLOWED.get(head.split(":")[0], "") or str(hg.BUILTIN_ALLOWED)
    return f"{text.rstrip().rstrip('.')}. Allowed: {way}"


# 5.0.0 KI-120 (P2-3): `${HOME}` is `$HOME`. The base word splitter cuts `${...}` at the braces, so before AG53 looks
# at a command line the `${NAME}` form is written `$NAME` (same meaning when no letter follows the brace).
BRACE_VAR_RE = re.compile(r"\$\{(\w+)\}(?!\w)")
# 5.0.0 KI-120 (3.0.0 re-review P2-2): the search text of grep / rg / findstr / Select-String / git grep is not a
# path. `grep -rn "oauth_creds.json" adapters/` looks for the words in the project and reads no credential; the
# files it searches and a pattern file (`grep -f FILE`) stay paths. Per program: short options that take a value,
# long options that take a value, which values are the search text, which are a name filter (`--include`, `-g`),
# which name a file of patterns, and the options after which no word is the search text (`rg --files`).
_GREP_SPEC = {
    "short": "efmABCdD",
    "long": ("regexp", "file", "max-count", "after-context", "before-context", "context", "directories", "devices",
             "include", "exclude", "exclude-from", "exclude-dir", "label", "binary-files", "group-separator"),
    "pattern": {"e", "regexp"}, "filter": {"include", "exclude", "exclude-dir", "label", "group-separator"},
    "pattern_file": {"f", "file"}, "no_pattern": (),
}
_RG_SPEC = {
    "short": "efgtTmABCEMjrd",
    "long": ("regexp", "file", "glob", "iglob", "type", "type-not", "type-add", "type-clear", "max-count",
             "after-context", "before-context", "context", "encoding", "max-columns", "threads", "replace",
             "max-depth", "pre", "pre-glob", "sort", "sortr", "colors", "color", "path-separator",
             "context-separator", "field-match-separator", "field-context-separator", "max-filesize", "ignore-file",
             "dfa-size-limit", "regex-size-limit", "engine", "hostname-bin", "hyperlink-format", "generate"),
    "pattern": {"e", "regexp"}, "filter": {"g", "glob", "iglob", "pre-glob", "t", "T", "type", "type-not", "type-add",
                                           "r", "replace"},
    "pattern_file": {"f", "file"}, "no_pattern": ("files", "type-list"),
}
_GIT_GREP_SPEC = {
    "short": "efABCm", "long": ("max-depth", "threads", "after-context", "before-context", "context", "max-count"),
    "pattern": {"e"}, "filter": set(), "pattern_file": {"f"}, "no_pattern": (),
}
SEARCH_SPECS = {"grep": _GREP_SPEC, "egrep": _GREP_SPEC, "fgrep": _GREP_SPEC, "rg": _RG_SPEC}
SLS_PARAMS = {"pattern": True, "path": True, "literalpath": True, "lp": True, "pspath": True, "inputobject": True,
              "encoding": True, "context": True, "include": True, "exclude": True, "culture": True,
              "simplematch": False, "casesensitive": False, "quiet": False, "list": False, "notmatch": False,
              "allmatches": False, "raw": False, "noemphasis": False}
FINDSTR_OPTION_RE = re.compile(r"^[/-](?:[belrsixvnmop]+|off(?:line)?|[fcgda]:.*)$", re.I)
GIT_GLOBAL_VALUE_OPTS = {"-c", "-C", "--git-dir", "--work-tree", "--namespace", "--super-prefix", "--config-env"}
GIT_LOG_FAMILY = {"log", "show", "whatchanged", "rev-list", "shortlog", "reflog"}
GIT_LOG_TEXT_RE = re.compile(r"^(?:-[SG].|--(?:grep|author|committer|grep-reflog|format|pretty)=)")
# 5.0.0 KI-120 (P2-3): `f=~/.gemini/oauth_creds.json; cat $f` reads the file through a variable set on the same line.
# Only variables whose value names a Gemini credential path are put back in (bash `f=`, `export F=`, PowerShell `$f =`).
SHELL_ASSIGN_RE = re.compile(
    r"(?:^|(?<=[\s;&|(]))(?:(?:export|local|readonly|declare(?:\s+-\w+)?)\s+)?"
    r"(?:\$([A-Za-z_]\w*)\s*=\s*|([A-Za-z_]\w*)=)(\"[^\"]*\"|'[^']*'|[^\s;&|)]+)")
CRED_VALUE_RE = re.compile(r"(?:oauth_creds|mcp-oauth-tokens|(?:^|[/\\~%$])\.gemini(?:[/\\]|$))", re.I)
# `find ~/.gemini -exec cat {} +` and `find ~/.gemini | xargs cat` hand each file found to a reader.
FIND_EXEC_OPTS = ("-exec", "-execdir", "-ok", "-okdir")
FIND_NAME_OPTS = ("-name", "-iname", "-path", "-ipath", "-wholename", "-iwholename")
XARGS_PIPE_RE = re.compile(r"\|\s*xargs\b")
XARGS_VALUE_OPTS = {"-a", "-d", "-E", "-I", "-L", "-n", "-P", "-s", "--arg-file", "--delimiter", "--eof", "--replace",
                    "--max-lines", "--max-args", "--max-procs", "--max-chars", "--process-slot-var"}
SHELL_SCRIPT_INTERPRETERS = {"python", "python3", "py", "node", "perl", "ruby"}
OAUTH_TEXT_RE = re.compile(r"(?:oauth_creds\.json|(?:^|[/\\~%$])\.gemini[/\\].*(?:oauth|credentials))", re.I)
INPUT_REDIR_RE = re.compile(r"(?:^|[\s;|&(])0?<\s*(?:\"([^\"]+)\"|'([^']+)'|([^\s;&|<>]+))")
PS_INFILE_ARG_RE = re.compile(r"^-infile:(.+)$", re.I)
DIRECTOR_PROTECTED_REL = (
    "DIRECTOR_LOG.md",
    "DIRECTOR_STATE.md",
    "PO_PENDING.md",
    "director_work.json",
    ".sessions.json",
    ".agydw_setup_state.json",
    "orders/**",
    "tools/**",
    "adapters/**",
    "brief-history/**",
)
PS_PATH_ARG_RE = re.compile(r"^-(?:path|literalpath|filepath):(.+)$", re.I)
# server and tool: another server may use the name. KI-451: call_mcp_tool names a plugin's server with the plugin (agy-fast_fast)
FAST_READ = re.compile(r"mcp__(?:agy-fast(?:_fast)?|dw)__(?:quick_outline|batch_search|read_slices)")
# 4.0.0+agy.8 review fix P2-7: irreversible git stays blocked in beginner (--hard-only) mode.
HARD_ONLY_GUARD_IDS = ("G01",)
HARD_ONLY_DANGER_IDS = ("D01", "D02", "D03")
SHELL_FLAVOR_TOOLS = {"Bash": "PowerShell", "PowerShell": "Bash"}
# 4.0.0+agy.8 (REMERGE2 ruling): Antigravity web tools under the base names, so pause_ctl's READ_TOOLS (B9a) see a read.
AGY_WEB_TOOLS = {"search_web": "WebSearch", "read_url_content": "WebFetch", "view_content_chunk": "WebFetch"}


def agy_pause_verdict(call, hg, rules_data, profile):
    """5.0.0 (batch-2 sync "pause_verdict", base KI-060 / KI-061 / KI-213): the one pause verdict of agy's two pause
    paths, --pause-flag (here) and --pause-hook (base pause_ctl). True when the call may run while paused: the base
    hook_guard.pause_verdict (the reading tools, WebSearch / WebFetch = agy's search_web / read_url_content /
    view_content_chunk among them, `pause_ctl status|procs|stop`, read-only MCP tools, read-only shell lines, progress
    files) plus agy's fast-read MCP tools (FAST_READ). 5.0.0 C2W: the base verdict now holds pause_ctl's
    read list, so agy no longer asks pause_ctl itself. Writes and runs stay paused on both."""
    return bool(hg.pause_verdict(call, rules_data, profile)) or bool(FAST_READ.fullmatch(str(call.get("tool_name"))))


UNCHECKED = []  # 6.0.0 KI-404: (what, error) of this call: checks that could not look; main() queues them for PreInvocation


OWN_PAGES = ("PO_PENDING.md", "DIRECTOR_STATE.md", "DIRECTOR_LOG.md")  # what a Director keeps by hand; the orders, the tools, the settings and the roles are not here


def _writes_own_page(call, raw_payload, sessions, protect_dirs, hg):
    """6.0.0 KI-450: does this call write a record the Director keeps (OWN_PAGES; until KI-581 only PO_PENDING.md) and nothing else, by a file tool, in
    the user's own conversation of a project where no Director is registered? Then the one writing is the Director. A subagent, a
    registered worker, and any conversation beside a registered Director are held as before, and so is every other file of the folder."""
    if call.get("tool_name") not in hg.WRITE_TOOLS or call.get("extra_shell_cmds"):
        return False
    known = ((sessions or {}).get("sessions") or {}).values()
    if any((e.get("profile") if isinstance(e, dict) else e) == "director" for e in known) or not _user_here(call, raw_payload, sessions, hg):
        return False
    pages = [pathlib.Path(p) / name for p in protect_dirs for name in OWN_PAGES]
    if any(p.is_symlink() or p.is_file() and p.stat().st_nlink > 1 for p in pages):  # another name of some other file
        return False
    pages = {hg.canonical(p) for p in pages}
    asked = [(call.get("tool_input") or {}).get(f) for f in hg.PATH_FIELDS] + list(call.get("extra_write_paths") or [])
    asked = [p for p in asked if isinstance(p, str) and p]
    return bool(asked) and all(hg.canonical(p, call.get("cwd")) in pages for p in asked)


def _register_way(call, raw_payload, sessions, protect_dirs, hg):
    """KI-581: "" or what to do about a file only the Director writes, in a conversation the user himself types in that is not registered: `cannot be modified
    by a worker, report to the Director` left it guessing, for there it is often the Director."""
    if not _user_here(call, raw_payload, sessions, hg):
        return ""
    words = _q_words([(pathlib.Path(__file__).resolve().parent / "agy_setup.py").as_posix(), "--repo", pathlib.Path(protect_dirs[0]).resolve().parent.as_posix(),
                      "--register-director", str(call.get("session_id") or ""), "--apply"])
    known = ((sessions or {}).get("sessions") or {}).values()  # 6.2.0: a tool added to Antigravity, or a shell line, was sent to register, and before the brief the gate stops that
    own = "" if call.get("tool_name") in hg.WRITE_TOOLS or any((e.get("profile") if isinstance(e, dict) else e) == "director" for e in known) else (
        f"{'、'.join(OWN_PAGES)} 不用登記，改用平台自己的 write_to_file 或 replace_file_content 寫就可以；別的檔：")
    return (f"這個檔只有總監能寫，這個對話還沒登記成總監。Allowed: {own}使用者說要在這個對話當總監，才跑 `python -B -I -X utf8 {words}`（初衷卡核准以後才跑得動），再寫一次；"
            "這個對話只是工作線，就寫進自己的報告交給總監，不要自己登記")


def _q_words(words):
    return " ".join(w if re.fullmatch(r"[\w./:=+-]+", w) else f'"{w}"' for w in words)


def _user_here(call, raw_payload, sessions, hg):
    """Is this the user's own conversation: not named with another profile in the sessions file, and somebody typed in it (in a
    subagent's nobody did)."""
    entry = ((sessions or {}).get("sessions") or {}).get(str(call.get("session_id") or ""))
    if entry is not None and hg.session_profile(sessions, call, "worker") != "director":
        return False
    log = _host_log(raw_payload)
    return log is not None and _consent_reader().has_user(log)


def _alt_flavor_calls(call):
    """P2-2: a shell command with a backtick is judged as bash AND as PowerShell; the stricter result wins.

    The backtick is command substitution in bash but an escape in PowerShell, and the shell that runs a
    `run_command` is not always the one the OS suggests (Git Bash on Windows, pwsh on Linux)."""
    other = SHELL_FLAVOR_TOOLS.get(call.get("tool_name") or "")
    ti = call.get("tool_input") if isinstance(call.get("tool_input"), dict) else {}
    cmd = ti.get("command")
    if not other or not isinstance(cmd, str) or "`" not in cmd:
        return []
    alt = dict(call, tool_name=other, tool_input=dict(ti, command=cmd))
    alt.pop("extra_shell_cmds", None)
    alt.pop("extra_write_paths", None)
    return [alt]


def _shell_tool_flavors(cmd):
    """Tool names to judge one run_checks command with (both shells when it has a backtick)."""
    first = "PowerShell" if os.name == "nt" else "Bash"
    return [first, SHELL_FLAVOR_TOOLS[first]] if isinstance(cmd, str) and "`" in cmd else [first]


def _emit(fmt, decision, reason="", overwrite=None):
    """Emit Antigravity JSON decision (`allow|deny|force_ask`, rc=0) or Claude Code protocol."""
    if fmt == "claude":
        if decision == "deny":
            print(reason or "BLOCKED by agy_guard", file=sys.stderr)
            return 2
        if decision == "ask":
            print(json.dumps({
                "hookSpecificOutput": {
                    "hookEventName": "PreToolUse",
                    "permissionDecision": "ask",
                    "permissionDecisionReason": reason,
                }
            }, ensure_ascii=False))
            return 0
        if reason:
            print(json.dumps({
                "systemMessage": reason,
                "hookSpecificOutput": {"hookEventName": "PreToolUse", "additionalContext": reason},
            }, ensure_ascii=False))
        return 0

    agy_dec = "force_ask" if decision == "ask" else decision
    out = {"decision": agy_dec}
    if reason:
        out["reason"] = reason
    if overwrite and agy_dec == "allow":
        out["overwrite"] = overwrite
    print(json.dumps(out, ensure_ascii=False))
    return 0


def _inject_utf8_flag(cmd):
    """Inject `-X utf8` right after bare `python` invocations without adding `-I`."""
    if not isinstance(cmd, str) or not cmd.strip():
        return None
    m = re.match(
        r'^(\s*(?:call\s+)?(?:"[^"]*?python(?:\d+(?:\.\d+)?)?(?:\.exe)?"|\'[^\']*?python(?:\d+(?:\.\d+)?)?(?:\.exe)?\'|python(?:\d+(?:\.\d+)?)?(?:\.exe)?|py))\b(.*)$',
        cmd,
        re.I | re.S,
    )
    if not m:
        return None
    head, rest = m.group(1), m.group(2)
    if re.search(r"(?:^|\s)-X\s*utf8\b", rest):
        return None
    return f"{head} -X utf8{rest}"


def _extract_mcp_virtual_name_and_args(tool, args):
    if tool == "call_mcp_tool":
        srv = str(args.get("ServerName") or args.get("server") or "unknown").strip()
        act = str(args.get("ToolName") or args.get("tool") or "unknown").strip()
        inner = args.get("Arguments")
        if isinstance(inner, str):
            try:
                inner = json.loads(inner)
            except ValueError:
                inner = {}
        return f"mcp__{srv}__{act}", act.lower(), (inner if isinstance(inner, dict) else {})
    if tool.startswith("mcp__"):
        act = tool.split("__")[-1].lower()
        return tool, act, args
    if tool.startswith("mcp_"):
        body = tool[4:]
        for marker in ("_fast_", "__"):
            if marker in body:
                srv, act = body.split(marker, 1)
                return f"mcp__{srv}__{act}", act.lower(), args
        parts = body.split("_", 1)
        if len(parts) == 2:
            return f"mcp__{parts[0]}__{parts[1]}", parts[1].lower(), args
        return f"mcp__agy__{body}", body.lower(), args
    return tool, "", args


def _written_text(args, whole):
    """What a file tool writes, under the names the base reads (content; old_string / new_string; edits): Antigravity has used CodeContent
    and Content, TargetContent / ReplacementContent and Target / Replacement."""
    text = lambda given, *names: next((given[n] for n in names if isinstance(given.get(n), str)), None)
    if whole:
        content = text(args, "CodeContent", "Content", "content")
        return {} if content is None else {"content": content}

    def one(given):
        old, new = text(given, "TargetContent", "Target", "old_string"), text(given, "ReplacementContent", "Replacement", "new_string")
        return None if old is None or new is None else {"old_string": old, "new_string": new,
                                                       "replace_all": given.get("AllowMultiple") in (True, "true") or given.get("replace_all") is True}
    many = next((args[n] for n in ("ReplacementChunks", "Edits", "edits") if args.get(n)), None)
    if isinstance(many, str):
        try:
            many = json.loads(many)
        except ValueError:
            many = None
    if isinstance(many, list):
        rows = [one(e) if isinstance(e, dict) else None for e in many]
        return {"edits": [r or {} for r in rows]}  # {}: a part nobody can read; the base then says it cannot be told
    return one(args) or {}


def _normalize_call(raw_payload):
    """Normalize Antigravity `toolCall` or Claude `tool_name` payload to hook_guard schema."""
    tc = raw_payload.get("toolCall") if isinstance(raw_payload.get("toolCall"), dict) else None
    is_agy = tc is not None or "hookEventName" in raw_payload
    if tc is not None:
        raw_name = tc.get("name")
        args = _COMMON.parse_raw_args(tc)
    else:
        raw_name = raw_payload.get("tool_name")
        ti = raw_payload.get("tool_input")
        args = {k: _COMMON.unwrap_arg_value(v) for k, v in ti.items()} if isinstance(ti, dict) else {}

    if not isinstance(raw_name, str) or not raw_name.strip():
        return None, "missing tool name in hook payload"

    raw_name = raw_name.strip()
    low = raw_name.lower()
    cwd = raw_payload.get("cwd") if isinstance(raw_payload.get("cwd"), str) and raw_payload["cwd"].strip() else None
    ws = raw_payload.get("workspacePaths") if isinstance(raw_payload.get("workspacePaths"), list) else []
    if cwd is None and ws and isinstance(ws[0], str) and ws[0].strip():
        cwd = ws[0].strip()
    sess_id = raw_payload.get("conversationId") or raw_payload.get("session_id") or ""

    norm = {"session_id": str(sess_id), "cwd": cwd or os.getcwd(), "raw_name": raw_name, "is_agy": is_agy}

    if low in ("run_command", "bash", "powershell", "monitor"):
        tool_name = "PowerShell" if (low == "powershell" or (low == "run_command" and os.name == "nt")) else ("Monitor" if low == "monitor" else "Bash")
        given = args.get("CommandLine") or args.get("command")
        cmd, unread = _COMMON.command_text(given, tool_name == "PowerShell")  # KI-487
        if unread:
            norm["unread"] = unread
        elif cmd and not isinstance(given, str):
            norm["joined"] = True  # --overwrite-utf8 sends no line back in place of a list
        cmd_cwd = args.get("Cwd") if isinstance(args.get("Cwd"), str) and args["Cwd"].strip() else cwd
        norm["cwd"] = cmd_cwd or norm["cwd"]
        norm["tool_name"] = tool_name
        norm["tool_input"] = {"command": cmd}
        if "WaitMsBeforeAsync" in args:
            norm["tool_input"]["WaitMsBeforeAsync"] = args["WaitMsBeforeAsync"]
        return norm, None

    if low in ("read_file", "view_file", "view_file_outline", "view_code_item", "list_dir"):
        p = args.get("Path") or args.get("AbsolutePath") or args.get("DirectoryPath") or args.get("file_path") or args.get("path") or ""
        norm["tool_name"] = "Read"
        norm["tool_input"] = {"file_path": p}
        return norm, None

    if low == "grep_search":
        p = args.get("SearchPath") or args.get("path") or args.get("file_path") or ""
        norm["tool_name"] = "Grep"
        norm["tool_input"] = {"path": p}
        return norm, None

    if low == "find_by_name":
        base = args.get("SearchDirectory") or args.get("path") or ""
        pat = args.get("Pattern") or args.get("pattern") or ""
        norm["tool_name"] = "Glob"
        norm["tool_input"] = {"path": base, "pattern": pat}
        return norm, None

    if low in ("write_file", "write_to_file", "edit_file", "replace_file_content", "multi_replace_file_content"):
        p = args.get("Path") or args.get("TargetFile") or args.get("file_path") or args.get("path") or ""
        norm["tool_name"] = "Write" if low in ("write_file", "write_to_file") else "Edit"
        norm["tool_input"] = {"file_path": p, **_written_text(args, norm["tool_name"] == "Write")}
        return norm, None

    if low in ("send_message", "post_message"):
        norm["tool_name"] = "SendMessage"
        norm["tool_input"] = dict(args)
        return norm, None

    if low == "call_mcp_tool" or low.startswith("mcp"):
        vname, act, inner = _extract_mcp_virtual_name_and_args(raw_name, args)
        norm["tool_name"] = vname
        norm["mcp_action_raw"] = act
        norm["tool_input"] = dict(inner)
        if act in ("apply_edits",) or act.endswith("_apply_edits"):
            edit_paths = [e["path"] for e in (inner.get("edits") or []) if isinstance(e, dict) and isinstance(e.get("path"), str)]
            norm["extra_write_paths"] = edit_paths
        elif act in ("run_checks",) or act.endswith("_run_checks"):
            lines = [_COMMON.command_text(c.get("command"), os.name == "nt") for c in (inner.get("commands") or []) if isinstance(c, dict)]
            norm["extra_shell_cmds"] = [line for line, _ in lines if line]
            unread = next((what for _, what in lines if what), None)
            if unread:
                norm["unread"] = unread
        if "command" in norm["tool_input"] and not isinstance(norm["tool_input"]["command"], str):  # a terminal of an MCP server
            line, unread = _COMMON.command_text(norm["tool_input"]["command"], os.name == "nt")
            norm["tool_input"]["command"] = line
            if unread:
                norm["unread"] = unread
        return norm, None

    if low in AGY_WEB_TOOLS:  # tool_input keeps the original arguments; raw_name keeps the Antigravity name
        norm["tool_name"] = AGY_WEB_TOOLS[low]
        norm["tool_input"] = dict(args)
        return norm, None

    norm["tool_name"] = raw_name
    norm["tool_input"] = dict(args)
    return norm, None


FAST_READ_TEXT = {"pattern", "query", "regex", "type", "mode", "toolsummary", "toolaction", "description", "cwd"}  # not the name of a file
FAST_READ_GLOB = {"glob", "globs", "include", "includes", "filepattern"}


def _fast_reads(call):
    """6.0.0 KI-474: what a reading tool of agy-fast opens, as the calls of the built-in reading tools it amounts to: the credential rules know
    those by name, so `.env` was stopped in view_file and came through read_slices. Any text of the input that is not a search word, a
    mode or a summary may name a file, whatever its field is called; a line range behind it (`.env:1-5`) is no part of the name."""
    if not FAST_READ.fullmatch(str(call.get("tool_name"))):
        return []
    key = lambda name: re.sub(r"[^a-z]", "", str(name).lower())  # noqa: E731
    found = []

    def plain(value):
        value = _COMMON.unwrap_arg_value(value)
        if isinstance(value, str) and value.lstrip()[:1] in ("[", "{"):
            try:
                return json.loads(value)
            except ValueError:
                pass  # a file name may start with a bracket
        return value

    def folder(given, cwd):
        named = next((plain(v) for k, v in given.items() if key(k) == "cwd"), None)
        return os.path.join(cwd, named) if isinstance(named, str) and named.strip() else cwd

    def look(value, name, cwd):
        value = plain(value)
        if isinstance(value, list):
            for one in value:
                look(one, name, cwd)
        elif isinstance(value, dict):
            cwd = folder(value, cwd)
            fields = {key(k): plain(v) for k, v in value.items()}
            root = next((fields[k] for k in ("path", "root", "dir", "directory") if isinstance(fields.get(k), str) and fields[k]), ".")
            files = [fields[k] for k in fields if k in FAST_READ_GLOB] + ([fields.get("pattern")] if str(fields.get("type")).lower() in ("glob", "file", "files") else [])
            for wanted in (w for f in files for w in (f if isinstance(f, list) else [f]) if isinstance(w, str) and w):
                found.append(("Glob", {"path": root, "pattern": wanted}, cwd))
            for k, v in value.items():
                if key(k) not in FAST_READ_TEXT | FAST_READ_GLOB:
                    look(v, key(k), cwd)
        elif isinstance(value, str) and value.strip():
            for one in {value, re.sub(r"(?:#L?|:)\d+(?:[-:,]L?\d+)*$", "", value)} - {""}:
                found.append(("Read", {"file_path": one}, cwd))

    look(call.get("tool_input") or {}, "", call.get("cwd") or os.getcwd())
    return [dict(call, tool_name=tool, tool_input=given, cwd=cwd) for tool, given, cwd in found]


def _ps_colon_path_args(commands, cwd, hg):
    """Extract `(cmd_name, path)` pairs from PowerShell `-Path:val` / `-LiteralPath:val` / `-FilePath:val`."""
    out = []
    for name, rest in commands:
        for tok in rest:
            m = PS_PATH_ARG_RE.match(tok)
            if m:
                out.append((name, hg.arg_path(m.group(1), cwd)))
    return out


def _custom_director_protect(targets, protect_dirs, profile, hg):
    """Enforce `--protect DIRECTOR` over orders, logs, config, tools, adapters, and brief-history for workers."""
    if not protect_dirs or profile == "director":
        return None
    for pd in protect_dirs:
        base_abs = hg.rule_path(str(pd), None).rstrip("/")
        globs = [f"{base_abs}/{rel.lstrip('/')}" for rel in DIRECTOR_PROTECTED_REL]
        for t in targets:
            if t and hg.globs_match(globs, [], t, base_abs):
                return f"DIRECTOR protected path `{t}` cannot be modified by a worker (--protect)"
    return None


def _collect_write_paths(call, hg):
    cwd = call.get("cwd")
    ti = call.get("tool_input") or {}
    paths = []
    if call.get("tool_name") in hg.WRITE_TOOLS:
        fp = next((ti[f] for f in hg.PATH_FIELDS if isinstance(ti.get(f), str) and ti[f]), None)
        if fp:
            paths.append(fp)
    for ep in call.get("extra_write_paths") or []:
        paths.append(ep)
    return [hg.rule_path(p, cwd) for p in paths if p]


def _getopt_text_positions(rest, spec, start=0):
    """The positions in REST (from START) that hold search text or a name filter of a getopt-style search program
    described by SPEC: the value of -e / --regexp / --include / -g ..., and, when no -e or -f gave the pattern, the
    first word that is not an option."""
    skip, positional, explicit, i = set(), [], False, start
    long_all = spec["long"] + spec["no_pattern"]
    while i < len(rest):
        tok = rest[i]
        if tok == "--":
            positional.extend(range(i + 1, len(rest)))
            break
        if tok.startswith("--"):
            name, eq, _ = tok[2:].partition("=")
            cands = [n for n in long_all if n.startswith(name)] if name else []
            full = name if name in long_all else (cands[0] if len(cands) == 1 else None)
            if full in spec["no_pattern"] or full in spec["pattern"] or full in spec["pattern_file"]:
                explicit = True
            if full in spec["long"]:
                if full in spec["pattern"] or full in spec["filter"]:
                    skip.add(i if eq else i + 1)
                if not eq:
                    i += 1
            i += 1
            continue
        if tok.startswith("-") and len(tok) > 1:
            for j in range(1, len(tok)):
                ch = tok[j]
                if ch not in spec["short"]:
                    continue
                attached = j + 1 < len(tok)
                if ch in spec["pattern"] or ch in spec["filter"]:
                    skip.add(i if attached else i + 1)
                if ch in spec["pattern"] or ch in spec["pattern_file"]:
                    explicit = True
                if not attached:
                    i += 1
                break
            i += 1
            continue
        positional.append(i)
        i += 1
    if not explicit and positional:
        skip.add(positional[0])
    return skip


def _sls_text_positions(rest):
    """Select-String: the -Pattern value (named or the first positional word) is search text; -Path stays a path."""
    skip, positional, named, i = set(), [], False, 0
    while i < len(rest):
        tok = rest[i]
        if tok.startswith("-") and len(tok) > 1:
            name, colon, _ = tok[1:].partition(":")
            low = name.lower()
            cands = [p for p in SLS_PARAMS if p.startswith(low)] if low else []
            full = low if low in SLS_PARAMS else (cands[0] if len(cands) == 1 else None)
            if full == "pattern":
                named = True
                skip.add(i if colon else i + 1)
            if full and SLS_PARAMS[full] and not colon:
                i += 1
            i += 1
            continue
        positional.append(i)
        i += 1
    if not named and positional:
        skip.add(positional[0])
    return skip


def _findstr_text_positions(rest):
    """findstr: `/c:"text"` is search text; without /c: or /g: the first word that is not an option is."""
    skip, positional, explicit = set(), [], False
    for i, tok in enumerate(rest):
        if FINDSTR_OPTION_RE.match(tok):
            if tok[1:3].lower() in ("c:", "g:"):
                explicit = True
                if tok[1].lower() == "c":
                    skip.add(i)
            continue
        positional.append(i)
    if not explicit and positional:
        skip.add(positional[0])
    return skip


def _git_text_positions(rest):
    """git: the pattern of `git grep`, and the text of `git log -S/-G/--grep/--author` (and show, rev-list ...)."""
    i = 0
    while i < len(rest) and rest[i].startswith("-"):
        i += 2 if rest[i] in GIT_GLOBAL_VALUE_OPTS else 1
    if i >= len(rest):
        return set()
    sub = rest[i].lower()
    if sub == "grep":
        return _getopt_text_positions(rest, _GIT_GREP_SPEC, start=i + 1)
    skip = set()
    if sub in GIT_LOG_FAMILY:
        j = i + 1
        while j < len(rest) and rest[j] != "--":
            tok = rest[j]
            if tok in ("-S", "-G", "--grep", "--author", "--committer", "--grep-reflog"):
                skip.add(j + 1)
                j += 2
                continue
            if GIT_LOG_TEXT_RE.match(tok):
                skip.add(j)
            j += 1
    return skip


def _search_text_positions(cname, rest):
    """5.0.0 KI-120 (P2-2): the positions in REST that hold search text, not a path to read."""
    if cname in SEARCH_SPECS:
        return _getopt_text_positions(rest, SEARCH_SPECS[cname])
    if cname in ("select-string", "sls"):
        return _sls_text_positions(rest)
    if cname == "findstr":
        return _findstr_text_positions(rest)
    if cname == "git":
        return _git_text_positions(rest)
    return set()


def _shell_oauth_targets(commands, cmd_str, cwd, hg):
    """Extract candidate OAuth/Gemini credential paths from shell command arguments & `<` redirections."""
    targets = []
    script_hit = False
    for m in INPUT_REDIR_RE.finditer(cmd_str or ""):
        raw_t = m.group(1) or m.group(2) or m.group(3)
        if raw_t:
            targets.append(hg.arg_path(raw_t, cwd))
    for cmd_nm, rest in commands:
        cname = cmd_nm.lower()
        if cname not in SHELL_OAUTH_READ_CMDS:
            continue
        text_pos = _search_text_positions(cname, rest)
        for pos, tok in enumerate(rest):
            if pos in text_pos:
                continue
            if cname in SHELL_SCRIPT_INTERPRETERS and OAUTH_TEXT_RE.search(tok):
                script_hit = True
            m_ps = PS_PATH_ARG_RE.match(tok) or PS_INFILE_ARG_RE.match(tok)
            if m_ps:
                targets.append(hg.arg_path(m_ps.group(1).lstrip("@"), cwd))
                continue
            if "@" in tok:
                after_at = tok.split("@", 1)[1].strip("'\"")
                if after_at:
                    targets.append(hg.arg_path(after_at, cwd))
            if tok.startswith("-") and "=" in tok:
                rhs = tok.split("=", 1)[1].lstrip("@").strip("'\"")
                if rhs:
                    targets.append(hg.arg_path(rhs, cwd))
            elif cname == "dd" and tok.lower().startswith("if="):
                rhs = tok[3:].strip("'\"")
                if rhs:
                    targets.append(hg.arg_path(rhs, cwd))
            elif len(tok) > 2 and tok[0] == "-" and not tok.startswith("--") and tok[1] in "dFTfr":
                rhs = tok[2:].lstrip("@").strip("'\"")
                if rhs:
                    targets.append(hg.arg_path(rhs, cwd))
            elif not tok.startswith("-"):
                targets.append(hg.arg_path(tok, cwd))
    return targets, script_hit


def _has_wildcard(path):
    return any(ch in path for ch in "*?[")


def _wild_oauth_hit(target, home):
    """True when a wildcard path (`~/.gem*/oauth*`, `.gemini/*.json`, `oauth_cred*`) can name an OAuth file."""
    if not target or not _has_wildcard(target):
        return False
    t_parts = target.lower().rstrip("/").split("/")
    home_parts = home.lower().rstrip("/").split("/")
    for name in OAUTH_WILD_NAMES:
        cand = home_parts + [".gemini", name]
        if len(cand) == len(t_parts) and all(fnmatch.fnmatchcase(c, t) for c, t in zip(cand, t_parts)):
            return True
    last = t_parts[-1]
    if not _has_wildcard(last):
        return False
    if not any(fnmatch.fnmatchcase(n, last) for n in OAUTH_WILD_NAMES):
        return False
    parent = t_parts[-2] if len(t_parts) > 1 else ""
    # `<any>/.gem*/<wild>` or a wildcard that still spells part of the file name (`oauth*`, `*cred*`)
    return fnmatch.fnmatchcase(".gemini", parent) and parent not in ("*", "**") or "oauth" in last or "cred" in last


def _gemini_scope_hit(path, home, ancestors=True):
    """True when a search/list root is the `.gemini` folder, inside it, or (ancestors) a folder above `~/.gemini`."""
    if not path:
        return False
    p = path.lower().rstrip("/")
    gem = home.lower().rstrip("/") + "/.gemini"
    if "/.gemini/" in p + "/":
        return True
    if any(fnmatch.fnmatchcase(".gemini", part) and _has_wildcard(part) and part not in ("*", "**") for part in p.split("/")):
        return True
    return bool(ancestors) and (gem == p or gem.startswith(p + "/"))


def _shell_gemini_dir_hit(commands, cwd, home, hg):
    """Folder-level copies / archives / searches that sweep `~/.gemini` (`cp -r ~/.gemini x`, `grep -r tok ~`)."""
    for cmd_nm, rest in commands:
        cname = cmd_nm.lower()
        if cname not in SHELL_DIR_DUMP_CMDS:
            continue
        recursive = cname == "rg" or any(SHELL_RECURSIVE_SEARCH_RE.match(tok) for tok in rest) or (
            cname in ("get-childitem", "gci") and any(tok.lower().startswith("-r") for tok in rest))
        text_pos = _search_text_positions(cname, rest)  # `grep -r ".gemini" docs/` searches docs/ for the words
        for pos, tok in enumerate(rest):
            if pos in text_pos or tok.startswith("-") or (tok.startswith("/") and len(tok) == 2):
                continue
            t = hg.arg_path(tok.strip("'\""), cwd)
            if _gemini_scope_hit(t, home, ancestors=False) or _wild_oauth_hit(t, home):
                return True
            if recursive and cname in SHELL_RECURSIVE_SEARCH_CMDS and _gemini_scope_hit(t, home, ancestors=True):
                return True
    return False


def _inline_cred_vars(cmd, flavor):
    """5.0.0 KI-120 (P2-3): put a credential path set in a variable on this line back where the variable is used."""
    for m in list(SHELL_ASSIGN_RE.finditer(cmd)):
        name = m.group(1) or m.group(2)
        value = m.group(3).strip("'\"")
        if not CRED_VALUE_RE.search(value):
            continue
        use_re = re.compile(r"\$(?:env:)?" + re.escape(name) + r"(?!\w)", re.I if flavor == "powershell" else 0)
        end = cmd.find(m.group(0)) + len(m.group(0))
        cmd = cmd[:end] + use_re.sub(lambda _m: value, cmd[end:])
    return cmd


def _find_hands_cred_files(rest, cwd, home, hg):
    """`find` whose start folder is `~/.gemini` (or above it, with a -name that can be an OAuth file)."""
    roots = []
    for tok in rest:
        if tok.startswith("-") or tok in ("(", "!", "\\("):
            break
        roots.append(tok)
    names = [rest[i + 1] for i, tok in enumerate(rest[:-1]) if tok.lower() in FIND_NAME_OPTS]
    if names and not any(
        fnmatch.fnmatchcase(cand, (nm.strip("'\"").replace("\\", "/").split("/")[-1] or "*").lower())
        for nm in names for cand in OAUTH_WILD_NAMES
    ):
        return False  # `find ~/.gemini -name '*.md' -exec cat {} +` reads no credential
    for r in roots or ["."]:
        t = hg.arg_path(r.strip("'\""), cwd)
        if _gemini_scope_hit(t, home, ancestors=False) or (names and _gemini_scope_hit(t, home, ancestors=True)):
            return True
    return False


def _xargs_program(args):
    """The program xargs runs (`xargs -0 -n1 cat` -> cat)."""
    try:
        toks = shlex.split(args, posix=True)
    except ValueError:
        toks = args.split()
    i = 0
    while i < len(toks) and toks[i].startswith("-") and toks[i] != "--":
        i += 2 if toks[i] in XARGS_VALUE_OPTS else 1
    if i < len(toks) and toks[i] == "--":
        i += 1
    return os.path.basename(toks[i]).lower() if i < len(toks) else ""


def _shell_indirect_read_hit(commands, cmd_str, flavor, cwd, home, hg):
    """5.0.0 KI-120 (P2-3): `find ~/.gemini -exec cat {} +`, `find ~/.gemini | xargs cat`, `ls ~/.gemini/* | xargs cat`."""
    for cmd_nm, rest in commands:
        if cmd_nm.lower() != "find":
            continue
        execs = [i for i, tok in enumerate(rest) if tok.lower() in FIND_EXEC_OPTS]
        if any(i + 1 < len(rest) and rest[i + 1].lower() in SHELL_OAUTH_READ_CMDS for i in execs) and \
                _find_hands_cred_files(rest, cwd, home, hg):
            return True
    for m in XARGS_PIPE_RE.finditer(cmd_str or ""):
        consumer = re.split(r"[;&\n|]", cmd_str[m.end():], maxsplit=1)[0]
        if _xargs_program(consumer) not in SHELL_OAUTH_READ_CMDS:
            continue
        producer = re.split(r"[;&\n]", cmd_str[:m.start()])[-1]
        for c, rest in hg.simple_commands(producer, flavor):
            if c.lower() == "find" and _find_hands_cred_files(rest, cwd, home, hg):
                return True
            for tok in rest:
                if tok.startswith("-"):
                    continue
                t = hg.arg_path(tok.strip("'\""), cwd)
                if hg.globs_match(AGY_OAUTH_GLOBS, [], t, home) or _wild_oauth_hit(t, home):
                    return True
    return False


def _g40_decision(rules_data, profile, hg):
    """5.0.0 KI-207: AG40 takes the base G40 decision for the profile (worker deny, director ask in 5.0.0), so the two
    rules keep one strength; a rules file without G40 gives that same default. 5.0.0 C2W: the base hook_guard.
    rule_strength answers it (the same function cdx uses for CDX_AGENTS_MD)."""
    return hg.rule_strength(rules_data, "G40", profile)


def _extra_hits(call, rules_data, rules_path, profile, protect_dirs, hg):
    """Evaluate Antigravity AG43, AG40, AG53, PowerShell colon-flag G50, `--protect`, and MCP batch writes/shells."""
    hits = []
    cwd = call.get("cwd")
    home = hg.rule_path(str(pathlib.Path.home()), None)
    tool = call.get("tool_name") or ""
    ti = call.get("tool_input") or {}
    flavor = "powershell" if tool == "PowerShell" else "bash"
    cmd = _inline_cred_vars(BRACE_VAR_RE.sub(r"$\1", ti["command"]), flavor) if isinstance(ti.get("command"), str) else ""
    is_shell = tool in hg.SHELL_TOOLS and isinstance(ti.get("command"), str)
    commands = list(hg.simple_commands(hg.FD_DUP.sub(" ", cmd), flavor)) if is_shell else []
    redirects = hg.redirect_targets(cmd, flavor) if is_shell else []

    write_targets = _collect_write_paths(call, hg)
    # 1. Self-protection G00 for agy_guard.py / agy_guard_main.py / spec_gate_hook.py / GATE_RULES.json / rules_path
    own_files = {
        hg.rule_path(str(pathlib.Path(__file__)), None),
        hg.rule_path(str(HERE / "agy_guard.py"), None),
        hg.rule_path(str(HERE / "spec_gate_hook.py"), None),
        hg.rule_path(str(HERE / "GATE_RULES.json"), None),
        hg.rule_path(str(rules_path), None),
        hg.rule_path(str(pathlib.Path(rules_path).with_name("hook_guard.py")), None),
    }
    own_names = {"agy_guard.py", "agy_guard_main.py", "spec_gate_hook.py", "gate_rules.json", "hook_guard.py", "guard_rules.json"}
    if any(t in own_files or pathlib.PurePosixPath(t).name.lower() in own_names for t in write_targets) or (is_shell and hg.self_write(commands, own_names, redirects)):
        hits.append(("deny" if hg.base_profile(profile) != "director" else "ask", "G00",
                     "the hook guard scripts and rules files cannot be modified in a session"))

    # 2. AG43 Antigravity config/hooks/plugins/rules
    g43_dec = "deny" if hg.base_profile(profile) != "director" else "ask"
    if any(hg.globs_match(AGY_STRICT_GLOBS, [], t, home) for t in write_targets) or (
        is_shell and hg.shell_write_match({"globs": AGY_STRICT_GLOBS, "except": []}, commands, redirects, cwd, home, cmd)
    ):
        hits.append((g43_dec, "AG43", "Antigravity hooks, plugins and .agent/rules/ are managed by agy_setup.py or the PO/Director"))
    elif any(hg.globs_match(AGY_HOME_GLOBS, AGY_OWN_WORK_GLOBS, t, home) for t in write_targets) or (
        is_shell and hg.shell_write_match({"globs": AGY_HOME_GLOBS, "except": AGY_OWN_WORK_GLOBS}, commands, redirects,
                                          cwd, home, cmd)
    ):
        hits.append((g43_dec, "AG43", "Antigravity's own settings and records (~/.gemini/antigravity/ mcp_config, "
                                     "conversations, knowledge, brain logs; ~/.gemini/config/) are written by Antigravity "
                                     "or agy_setup.py; the agent's brain files (task.md, implementation_plan.md, "
                                     "walkthrough.md, scratch/) and ~/.gemini/antigravity/scratch/ stay writable"))

    # 2b. AG40 (5.0.0 KI-207, KI-217) GEMINI.md, AGENTS.md and the Gemini / Antigravity CLI settings, at the base G40's
    # strength
    if any(hg.globs_match(AGY_SELF_CONFIG_GLOBS, [], t, home) for t in write_targets) or (
        is_shell and hg.shell_write_match({"globs": AGY_SELF_CONFIG_GLOBS, "except": []}, commands, redirects, cwd, home, cmd)
    ):
        ag40_dec = _g40_decision(rules_data, profile, hg)
        if ag40_dec in ("deny", "ask"):
            hits.append((ag40_dec, "AG40", AG40_REASON))

    # 3. AG53 OAuth credentials (file tools + shell readers) + G50 PowerShell -Path:.env colon-flag gap
    read_targets = []
    oauth_script_hit = False
    if tool in ("Grep", "Glob"):
        # grep_search / find_by_name whose root is, is inside, or holds `~/.gemini` (P2-1)
        root = ti.get("path") if isinstance(ti.get("path"), str) and ti["path"] else (cwd or os.getcwd())
        root_rp = hg.rule_path(root, cwd)
        # 5.0.0 KI-120 (P2-2): a Grep pattern is text to find in the files, only a Glob pattern names files
        if _gemini_scope_hit(root_rp, home) or (
            tool == "Glob" and isinstance(ti.get("pattern"), str) and GEMINI_TEXT_RE.search(ti["pattern"])
        ):
            oauth_script_hit = True
    if tool in ("Read", "Grep", "Glob", "NotebookRead"):
        for f in ("file_path", "path", "notebook_path"):
            if isinstance(ti.get(f), str) and ti[f]:
                read_targets.append(hg.rule_path(ti[f], cwd))
        if tool != "Grep" and isinstance(ti.get("pattern"), str) and ti["pattern"]:
            base = ti.get("path") or cwd or os.getcwd()
            read_targets.append(hg.rule_path(os.path.join(base, ti["pattern"]), cwd))
    if is_shell:
        ps_colon_args = _ps_colon_path_args(commands, cwd, hg)
        read_targets.extend(pt for _, pt in ps_colon_args)
        sh_oauth_targets, sh_script_hit = _shell_oauth_targets(commands, cmd, cwd, hg)
        oauth_script_hit = oauth_script_hit or sh_script_hit
        read_targets.extend(sh_oauth_targets)
        if DOTNET_READ_RE.search(cmd) and GEMINI_TEXT_RE.search(cmd):
            oauth_script_hit = True  # [IO.File]::ReadAllText("$HOME/.gemini/oauth_creds.json") and friends
        if _shell_gemini_dir_hit(commands, cwd, home, hg) or _shell_indirect_read_hit(commands, cmd, flavor, cwd, home, hg):
            oauth_script_hit = True
        # Match PowerShell colon-flag read targets ONLY when command verb matches a G50 shell reader
        g50 = next((r for r in rules_data.get("rules", []) if r.get("id") == "G50"), None)
        if g50 and ps_colon_args:
            for m in hg.as_list(g50["match"]):
                if m.get("kind") == "shell" and any(
                    any(re.fullmatch(c, cmd_nm, re.I) for c in m.get("cmd", ()))
                    and hg.globs_match(m.get("path_args", []), m.get("path_except", []), pt, home)
                    for cmd_nm, pt in ps_colon_args
                ):
                    hits.append(("deny", "G50", g50["reason"]))
                    break
    if oauth_script_hit or any(hg.globs_match(AGY_OAUTH_GLOBS, [], t, home) or _wild_oauth_hit(t, home) for t in read_targets):
        hits.append(("deny", "AG53", AG53_REASON))

    # 4. Protected DIRECTOR paths for worker (covers Write/Edit AND mcp apply_edits / shell writes)
    prot_check_targets = list(write_targets)
    if prot_check_targets:
        why_prot = _custom_director_protect(prot_check_targets, protect_dirs, hg.base_profile(profile), hg)
        if why_prot:
            hits.append(("deny", "AG_PROTECT", why_prot))
    if is_shell and protect_dirs and hg.base_profile(profile) != "director":
        for pd in protect_dirs:
            base_abs = hg.rule_path(str(pd), None).rstrip("/")
            globs = [f"{base_abs}/{rel.lstrip('/')}" for rel in DIRECTOR_PROTECTED_REL]
            if hg.shell_write_match({"globs": globs, "except": []}, commands, redirects, cwd, home, cmd):
                hits.append(("deny", "AG_PROTECT", f"shell write to protected `{base_abs}` is blocked for workers"))
                break

    # 5. run_checks MCP multiple shell commands (both shells for a command with a backtick, P2-2)
    for extra_cmd in call.get("extra_shell_cmds") or []:
        for shell_tool in _shell_tool_flavors(extra_cmd):
            sub_call = {**call, "tool_name": shell_tool, "tool_input": {"command": extra_cmd}}
            sub_call.pop("extra_shell_cmds", None)
            sub_call.pop("extra_write_paths", None)
            hits.extend(hg.decide(rules_data, profile, sub_call, rules_path))
            hits.extend(_extra_hits(sub_call, rules_data, rules_path, profile, protect_dirs, hg))

    return hits


def _queue_bridge_alert(bridge_state, conv_id, msg):
    if not bridge_state or not msg:
        return
    try:
        _COMMON.queue_alert(bridge_state, conv_id, msg)
    except Exception as error:  # noqa: BLE001 - the start of the next session says that this folder takes no reminders
        print(f"agy_guard: a reminder could not be kept: {type(error).__name__}: {error}; {msg}", file=sys.stderr)


def _b7_subcalls(call):
    """Build B7 hook JSON payloads for normalized call + expanded MCP batch sub-items."""
    known = {k: call[k] for k in ("session_id", "cwd", "transcript_path", "tool_use_id") if call.get(k)}
    known = {"session_id": "", "cwd": "", **known}
    calls = [{"tool_name": call.get("tool_name") or "", "tool_input": call.get("tool_input") if isinstance(call.get("tool_input"), dict) else {}, **known}]
    calls += [{"tool_name": "Write", "tool_input": {"file_path": wp}, **known} for wp in call.get("extra_write_paths") or []]
    calls += [{"tool_name": alt["tool_name"], "tool_input": alt["tool_input"], **known} for alt in _alt_flavor_calls(call)]
    calls += [{"tool_name": shell_tool, "tool_input": {"command": cmd_s}, **known}
              for cmd_s in call.get("extra_shell_cmds") or [] for shell_tool in _shell_tool_flavors(cmd_s)]
    return calls


def _typed_in(raw_payload):
    """Did a person type in this conversation (a subagent's: nobody did)? True when that cannot be seen."""
    try:
        log = _host_log(raw_payload)
        return log is None or _consent_reader().has_user(log)
    except Exception:  # noqa: BLE001
        return True


def _consent_reader():
    return _COMMON.load_sibling(HERE, "agy_consent_reader", prefix="_agy_gd_")


def _host_log(raw_payload):
    """The host's log of this conversation, or None."""
    return _COMMON.load_sibling(HERE, "agy_approval", prefix="_agy_gd_").transcript_for(raw_payload)[0]


LOOKS_ONLY = ("Read", "Grep", "Glob", "WebSearch", "WebFetch")


def _with_talk(call, raw_payload, hg):
    """6.0.0 (KI-372, KI-418): the call with what the base asks the conversation about: transcript_path, the copy agy_consent_reader builds from
    the host's log just now, and tool_use_id, the host's own id of this call (toolCall.id) with its step: two checks that ask about one
    call, also the plugin's and the project's hook, are one use of a yes. Without one it is this process's. From here on the base consent module counts only a record whose own conversation can be rebuilt from the host's log."""
    if call.get("tool_name") in LOOKS_ONLY:
        return call
    log = _host_log(raw_payload)
    if log is None:
        return call
    reader, load = _consent_reader(), getattr(hg.load_consent, "base", hg.load_consent)
    brain, known = reader.brain_of(log), functools.lru_cache(maxsize=None)(lambda cid, path: reader.trusted({"session": cid, "transcript": path}, [brain]))

    def trusted_books():
        module = load()
        module.platform_reader().STRICT[:] = [True]
        module.platform_reader().ROOTS[:] = [brain] if brain else []  # 6.1.0: its same_host looks where the host said this conversation is
        books = module.books
        module.books = lambda folders: [b for b in books(folders) if known(str(b.get("session")), str(b.get("transcript")))]
        return module
    trusted_books.base = load
    hg.load_consent = trusted_books
    ident = (raw_payload.get("toolCall") or {}).get("id") if isinstance(raw_payload.get("toolCall"), dict) else None
    ident = f"{call['session_id']}-{raw_payload.get('stepIdx')}-{ident}" if isinstance(ident, str) and ident.strip() else uuid.uuid4().hex
    return dict(call, transcript_path=str(reader.mirror(call["session_id"], log)), tool_use_id=f"agy-{ident}")


def _released(call, hg, rules_data, profile):
    """5.1.0 KI-299, 6.0.0 KI-372, KI-418: (the call with each push, removal, delete or publishing the user approved taken out,
    [(action, words, time)], notes). The base hook_guard.released decides, on what the director recorded with consent.py. An MCP
    terminal's commands (extra_shell_cmds) are judged in two shells: released only when both agree. Any error in here releases
    nothing; the rules then judge the line as it is."""
    done, notes = [], []

    def lines_of(cmd, shells):
        seen = []
        for shell in shells:
            try:
                seen.append(hg.released(call, cmd, shell, data=rules_data, profile=profile))
            except Exception as error:  # noqa: BLE001 - nothing that can be read: nothing is released
                seen.append((cmd, [], [f"the conversation could not be read: {type(error).__name__}"]))
        notes.extend(n for one in seen for n in one[2])
        if not seen or not all(one[1] for one in seen) or len({one[0] for one in seen}) != 1:
            return cmd
        done.extend(seen[0][1])
        return seen[0][0]

    out, ti = call, call.get("tool_input") or {}
    if call.get("tool_name") in hg.SHELL_TOOLS and isinstance(ti.get("command"), str):
        line = lines_of(ti["command"], ["powershell" if call["tool_name"] == "PowerShell" else "bash"])
        if line != ti["command"]:
            out = dict(out, tool_input=dict(ti, command=line))
    if call.get("extra_shell_cmds"):
        out = dict(out, extra_shell_cmds=[lines_of(c, ["powershell" if t == "PowerShell" else "bash"
                                                       for t in _shell_tool_flavors(c)]) if isinstance(c, str) else c
                                          for c in call["extra_shell_cmds"]])
    return out, done, notes


def _consent_way(text, call):
    """The host gives a command no conversation id, so a text that names consent.py says how it is written here."""
    if "consent.py" not in text or "--session" in text:
        return ""
    tool = (_COMMON.find_base_tools(HERE) / "consent.py").as_posix()
    return (f"\n這裡的 consent.py 要寫完整：python -I -X utf8 \"{tool}\" messages --session {call.get('session_id')}（grant、read 也要加 --session，放在 -- 前面）")


def _no_order(call, hg, config, sessions, profile):
    """Base order_question (KI-344, KI-354): (rule id, "", text) when the call changes a file of the project no order covers."""
    settings = hg.project_roles(config, call.get("cwd"))
    for sub in _b7_subcalls(call):
        stop = hg.order_question(sub, hg.call_facts(sub, settings.get("write_tools") or [])[1], settings,
                                 None if sessions is None else profile == "worker", config)
        if stop:
            return stop
    return None


def _consent_writer(call, raw_payload, sessions, hg):
    """6.0.0 KI-372: why this call may not record what the user meant (base consent_writer), or None. Not the director here: a
    conversation the sessions file names with another profile, and a subagent (nobody typed in its conversation)."""
    for sub in _b7_subcalls(call):
        line, shell = sub["tool_input"].get("command"), "powershell" if sub["tool_name"] == "PowerShell" else "bash"
        if isinstance(line, str) and hg.consent_run(line, shell) is not None:
            return None if _user_here(call, raw_payload, sessions, hg) else hg.consent_writer({**sub, "agent_id": "not the director"}, line, None, "")
    return None


def _hard_danger_hit(a, call, hg):
    """P2-7: base runtime.danger D01-D03 (force push, reset --hard, git clean), checked in-process for --hard-only.

    Uses the operator's `--config` runtime block (so `danger.off` / edited regexes apply) or the base defaults."""
    rt = hg.load_runtime()
    try:
        settings, _ = rt.load_runtime(a.config)
    except ValueError:
        settings, _ = rt.load_runtime(None)
    rules, _ = hg.danger_rules(settings.get("danger") or {})
    rules = [r for r in rules if r["id"] in HARD_ONLY_DANGER_IDS]
    if not rules:
        return None
    home = hg.rule_path(str(pathlib.Path.home()), None)
    for sub in _b7_subcalls(call):
        lines, _, cwd, _ = hg.call_facts(sub, [])
        hit = hg.danger_hit(rules, lines, [], cwd, home, sub)
        if hit:
            return hit
    return None


def _rule_hint_lines(call, kept=True):
    """5.0.0 C4V A8 (C3W hook #1): the base rule_hints reminders of this PreToolUse call (HINT lines), for a call
    that does not go through the base hook_guard --hook pre-tool (that one adds them itself). The project is the git
    checkout of the call's folder. Reminders only: any failure gives none, and they never change allow / deny.
    kept (6.0.0): the bridge queues them for the next model call; else they are not marked as shown."""
    try:
        cwd = str(call.get("cwd") or "")
        found = _COMMON.find_repo(cwd) if cwd else None
        repo = found.root if found else (pathlib.Path(cwd) if cwd else None)
        if repo is None or not pathlib.Path(repo).is_dir():
            return []
        rh = _COMMON.load_base_tool("rule_hints", here=HERE, prefix="_agy_gd_")
        payload = {"tool_name": call.get("tool_name") or "", "session_id": call.get("session_id") or "", "cwd": cwd,
                   "tool_input": call.get("tool_input") if isinstance(call.get("tool_input"), dict) else {}}
        bridge = _COMMON.load_sibling(HERE, "agy_hook_bridge", prefix="_agy_gd_hb_")
        return bridge.own_hint_lines(rh, "PreToolUse", payload, repo, mark=kept)
    except Exception as error:  # noqa: BLE001 - a reminder never costs the guard its decision
        UNCHECKED.append(("the reminders of the rules (rule_hints)", error))
        return []


def _run_b7_pre_tool_script(script_name, extra_args, payload):
    """Invoke frozen base B7 pre-tool script (`--hook-format json`) and return (blocked_reason, remind_lines)."""
    tools_dir = _COMMON.find_base_tools(HERE)
    script_path = tools_dir / script_name
    cmd = [sys.executable, "-B", "-I", "-X", "utf8", str(script_path), *extra_args]
    try:
        proc = subprocess.run(
            cmd,
            input=json.dumps(payload, ensure_ascii=False),
            capture_output=True,
            text=True,
            encoding="utf-8",
            errors="replace",
            timeout=15,
        )
    except (OSError, subprocess.SubprocessError) as exc:
        UNCHECKED.append((script_name, exc))
        return None, []

    return _read_answer(script_name, proc.returncode, proc.stdout or "", proc.stderr or "")


def _read_answer(script_name, code, stdout, stderr):
    """(why it is blocked or None, the other lines) of what a base --hook-format json hook printed."""
    reminds = []
    blocked = None
    for raw_line in stdout.splitlines():
        s = raw_line.strip()
        if not s:
            continue
        if s.startswith("{"):
            try:
                obj = json.loads(s)
                if isinstance(obj, dict) and obj.get("decision") == "block":
                    blocked = str(obj.get("reason") or f"blocked by {script_name}")
                    continue
            except ValueError:
                pass
        reminds.append(s)
    if blocked is None and code == 2:
        blocked = (stderr or stdout or f"blocked by {script_name}").strip()
    elif code not in (0, 2):
        UNCHECKED.append((script_name, f"exit {code}: {(stderr.strip().splitlines() or ['no output'])[-1]}"))
    return blocked, reminds


def _base_pre_tool(hg, config, sub, director, sessions=None):
    """(why it is blocked or None, the lines it says): the base hook_guard.py --hook pre-tool on this call, run in this process, so it asks
    the same consent records (_with_talk) and no busy PC makes it time out unasked. Its own answer to a crash is a stop."""
    argv = ["hook_guard.py", "--hook", "pre-tool", "--hook-format", "json", *(["--config", str(config)] if config else []),
            *(["--sessions", str(sessions)] if sessions else [])]  # KI-588: the file this guard reads too, so both know the cleaner
    out, err, kept, role = io.StringIO(), io.StringIO(), (sys.argv, sys.stdin), os.environ.get("DW_SESSION_ROLE")
    looks, hg.BEFORE_WORK = hg.BEFORE_WORK, []  # KI-540: _look_first asks it, when every other check has answered
    try:
        sys.argv, sys.stdin = argv, io.StringIO(json.dumps(sub, ensure_ascii=False))
        if director and not role:
            os.environ["DW_SESSION_ROLE"] = "director"
        with contextlib.redirect_stdout(out), contextlib.redirect_stderr(err):
            code = hg.main()
    finally:
        hg.BEFORE_WORK = looks
        sys.argv, sys.stdin = kept
        if director and not role:
            os.environ.pop("DW_SESSION_ROLE", None)
    return _read_answer("hook_guard.py", code, out.getvalue(), err.getvalue())


def _b7_rule_id(reason, fallback):
    m = re.search(r"\[(DW6|D\d+|HOOK_ERROR|NO_ORDER)\]", reason or "") or re.match(r"ASK_FIRST \[([\w-]+)\]", reason or "")
    if m:
        return m.group(1)
    if "USAGE_EXEMPT_SPENT" in (reason or ""):
        return "N3_EXEMPT"
    if "USAGE_STOP" in (reason or ""):
        return "N3_USAGE_STOP"
    if "PAUSED" in (reason or ""):
        return "PAUSE"
    return fallback


def _notices_waiting(sub):
    """6.0.0 (KI-359): (the tool, the box, the session, [(source, text)]) of the reminders the base would hand out at this call."""
    try:
        notices = _COMMON.load_base_tool("notices", here=HERE, prefix="_agy_gd_")
        found = _COMMON.find_repo(sub.get("cwd") or "")
        home = notices.home(found.root if found else sub.get("cwd"))
        session = str(sub.get("session_id") or "")
        return notices, home, session, notices.waiting(home, session) if home and session else []
    except Exception as error:  # noqa: BLE001 - a reminder never costs the guard its decision
        UNCHECKED.append(("the kept reminders (notices.py)", error))
        return None, None, "", []


def _notices_back(box, lines):
    """The base's lines without the kept reminders, which wait again: what a guard says on an allowed call is not known to
    reach the model here, so only the bridge's PreInvocation hands them out."""
    notices, home, session, rows = box
    if not rows:
        return lines
    try:
        held, changed = notices.read_box(home), False
        for source, text in rows:
            entry = held.get(source) or {}
            if entry.get("text") == text and session in (entry.get("given") or []):
                entry["given"] = [s for s in entry["given"] if s != session]
                changed = True
        if changed:
            notices.write_box(home, held)
    except Exception as error:  # noqa: BLE001
        UNCHECKED.append(("the kept reminders (notices.py)", error))
        return lines
    own = {line.strip() for _, text in rows for line in text.splitlines()}
    return [line for line in lines if line not in own]


MAKES_FILES = ("new-item", "ni", "set-content", "sc", "out-file")
BEFORE_DELETE = {"cd", "chdir", "pushd", "set-location", "sl", "push-location", "echo", "write-output", "write-host", "ls", "dir", "get-childitem", "test-path", "mkdir", "md"}
OWN_SCRATCH = r"([/\\]\.gemini[/\\]antigravity[^/\\]*[/\\]brain[/\\]{cid}[/\\])scratch(?=[/\\\"'\s;&|)]|$)"


def _made_here(raw_payload, cwd, hg):
    """{place: when} of the files and folders this conversation's own tool calls made, read from the host's log (nobody but the
    host writes it): write_file / write_to_file, mkdir / New-Item, > and Set-Content / Out-File. A call counts only with its
    result: step DONE, and exit code 0 for a command. One a hook stopped is there too, with ERROR; one still running, without a
    result, or in a step whose results do not all follow it is not known, so it does not count (the call being asked about has
    none yet), nor does what a script, a copy or a move put somewhere."""
    log = _host_log(raw_payload)
    if log is None:
        return {}
    audit, results_of = _COMMON.load_sibling(HERE, "agy_audit", prefix="_agy_gd_"), _COMMON.load_sibling(HERE, "agy_approval", prefix="_agy_gd_")._results_of
    steps, found = audit.load_transcript_steps_with_sources(log)[0], {}
    for at, step in enumerate(steps):
        calls = [c for c in step.get("tool_calls") or [] if isinstance(c, dict)] if step.get("type") == "PLANNER_RESPONSE" and step.get("source") == "MODEL" else []
        results, when = results_of(steps, at, calls), audit.parse_iso(step.get("created_at"))
        for tool, result in zip(calls, results) if len(results) == len(calls) and when else ():
            past = _normalize_call({"toolCall": tool, "cwd": cwd})[0]
            if past is None:
                continue
            told, shell_call = str(result.get("content") or ""), past["tool_name"] in hg.SHELL_TOOLS
            if audit.classify_step_outcome(result.get("status"), told, is_shell=shell_call) != ("result", "ok") \
                    or shell_call and _COMMON.exit_code_from(audit._extract_shell_header(told)) != 0:
                continue
            given, words = past["tool_input"], []
            if past["raw_name"].lower() in ("write_file", "write_to_file"):
                words = [given.get("file_path")]
            elif shell_call:
                shell, text = "powershell" if past["tool_name"] == "PowerShell" else "bash", given["command"]
                commands = list(hg.simple_commands(hg.FD_DUP.sub(" ", hg.strip_heredocs(text) if shell == "bash" else text), shell))
                words = [] if ">>" in text else hg.put_in_targets(hg.redirect_targets(text, shell), commands)
                for name, rest in commands:
                    if name.startswith("$") and rest[:1] == ["="] and len(rest) > 2:  # $m = New-Item ...
                        name, rest = str(rest[1]).lower(), rest[2:]
                    if name in hg.MAKE_DIRS:
                        words += hg.made_words(name, rest)
                    elif name in MAKES_FILES and not any(w.lower().startswith("-app") for w in rest):
                        words += hg.written_words(name, rest, past["cwd"])
                if any(name in hg.CD_WORDS for name, _ in commands):
                    words = [w for w in words if os.path.isabs(w)]
            for word in words:
                values = {v for v in getattr(word, "alts", ()) or () if v != word} or {word}
                if len(values) == 1 and isinstance(word, str) and word and not re.search(r"[*?$`%]", next(iter(values))):
                    found[hg.arg_path(next(iter(values)), past["cwd"]).rstrip("/")] = when.timestamp()
    return found


def _known_as_made(path, made, hg):
    """Is each thing at PATH one this conversation made (MADE)? Nothing there: yes, nothing can be lost. A file last changed
    before the call that is said to have made it is not: on a line of several commands the exit code tells only the last."""
    if not os.path.lexists(path):
        return True

    def known(one):
        when = made.get(hg.arg_path(one, None).rstrip("/"))
        return when is not None and os.lstat(one).st_mtime >= when - 2
    if not os.path.isdir(path):
        return known(path)
    above = {part for one in made for part in (one.rsplit("/", k)[0] for k in range(one.count("/") + 1))}

    def stop(error):
        raise error
    for folder, dirs, files in os.walk(path, onerror=stop):
        if hg.arg_path(folder, None).rstrip("/") not in above or not all(known(os.path.join(folder, f)) for f in files) \
                or any(os.path.islink(os.path.join(folder, d)) for d in dirs):
            return False
    return True


def _own_scratch(call, rules_data, hg, config=None, made=dict):
    """6.0.0 KI-369: does the line delete something, and is all it deletes inside this conversation's own scratch folder
    (<brain>/<conversation>/scratch/<name>) and made by this conversation (MADE(), the host's log; one file that is not in it
    and the question is asked as anywhere else)? What ran on the line before the delete may only look, name or make folders:
    a move could have put another file there. Real places, links followed. scratch itself, `scratch/*`, another conversation's, a
    relative path after a cd, a list the hook cannot see and any error are a no. The base's own reading of the line is used
    (hook_guard.own_scratch for what D04 stops, delete_targets for G10); only the name of the folder differs here."""
    cid, line = str(call.get("session_id") or ""), (call.get("tool_input") or {}).get("command")
    if not re.fullmatch(r"[\w-]{8,}", cid) or not isinstance(line, str) or call.get("tool_name") not in hg.SHELL_TOOLS:
        return False
    cwd = call.get("cwd") if isinstance(call.get("cwd"), str) else None
    if cid.lower() not in f"{line} {cwd}".lower():
        return False
    real = hg.arg_path
    try:
        brains = [hg.rule_path(str(b / cid / "scratch"), None) + "/" for b in pathlib.Path.home().glob(".gemini/antigravity*/brain")]
        mine = f"/{cid}/scratchpad/".lower()

        places = {}

        def place(word, folder):
            full = real(word, folder)
            here = next((mine + full[len(b):] for b in brains if full.startswith(b)), "/elsewhere")
            places[here] = full
            return here

        hg.arg_path = place
        try:
            settings = hg.load_runtime().load_runtime(config)[0]
        except ValueError:
            settings = hg.load_runtime().load_runtime(None)[0]
        rule = next((r for r in hg.danger_rules(settings.get("danger") or {})[0] if r["id"] == "D04"), None)
        if rule is not None and hg.scratch_spots(rule, call) != [] and not hg.own_scratch(rule, call):
            return False
        shell = "powershell" if call["tool_name"] == "PowerShell" else "bash"
        commands = list(hg.simple_commands(hg.FD_DUP.sub(" ", hg.strip_heredocs(line) if shell == "bash" else line), shell))
        moved = any(name.lower() in hg.CD_WORDS for name, _ in commands)
        home = hg.rule_path(str(pathlib.Path.home()), None)
        named = hg.delete_targets(rules_data, commands, cwd, home)
        last = max((k for k, one in enumerate(commands) if hg.delete_targets(rules_data, [one], cwd, home)), default=0)
        if any(name not in BEFORE_DELETE and not (name.startswith("$") and len(rest) == 2) and not hg.delete_targets(rules_data, [(name, rest)], cwd, home)
               for name, rest in commands[:last]):
            return False
        spots = []
        for word, full in named:
            if moved and not os.path.isabs(word):
                return False
            if full is None:  # a wildcard in the last name: the folder it stands in counts
                head, _, last = word.rstrip("/").rpartition("/")
                full = place(head, cwd) if head and re.search(r"[*?]", last) and not re.search(r"[*?$%`{]", head) else ""
            if not full.startswith(mine):
                return False
            spots.append(places[full])
        hg.arg_path = real
        if not named or not all(_known_as_made(spot, made(), hg) for spot in spots):
            return False
        # AR-128: what a report, review pack, resume file or work order names is evidence; VARIANT.json "scratch_folders" gives the base the name
        found, settings = _COMMON.find_repo(cwd) if cwd else None, hg.load_runtime().project_config(cwd or os.getcwd())[0]
        folders = [str(found.root) if found else cwd, config and str(pathlib.Path(config).parent), settings and str(pathlib.Path(settings).parent),
                   spots[0][:spots[0].lower().index(f"/{cid.lower()}/scratch/")] + f"/{cid}"]
        if "/scratch/" in f"{folders[-1]}/".lower():
            return False  # a home below a folder of that name: the base takes the first one, and would not see what a report says
        return hg.named_in_papers(spots, [f for f in folders if f and os.path.isdir(f)]) is None
    except Exception:  # noqa: BLE001 - not known to be his own: the rules stand
        return False
    finally:
        hg.arg_path = real


def _scratch_rules(call, rules_data, hg, config=None, made=dict):
    """The rules for this call: the own scratch folder joins the folders whose deletes G10 does not ask about (base setting
    delete_check.skip) when all the line deletes is in it."""
    if not _own_scratch(call, rules_data, hg, config, made):
        return rules_data
    conf = dict(rules_data.get("delete_check") or {})
    own = f"**/.gemini/antigravity*/brain/{call['session_id']}/scratch/**"
    return {**rules_data, "delete_check": {**conf, "skip": [*(conf.get("skip") or hg.DELETE_CHECK["skip"]), own]}}


def _scratch_named_for_base(sub):
    """The call as the base --hook pre-tool reads it: its D04 knows the own scratch folder as <conversation>/scratchpad/. Only
    for a line _own_scratch said yes to; the base still judges the whole line."""
    named = re.compile(OWN_SCRATCH.format(cid=re.escape(sub["session_id"])), re.I)
    known = lambda text: named.sub(lambda m: m.group(1) + "scratchpad", text) if isinstance(text, str) else text
    return {**sub, "cwd": known(sub.get("cwd")), "tool_input": {**sub["tool_input"], "command": known(sub["tool_input"]["command"])}}


def _run_400_b7_checks(a, call, b7_calls, is_director_session, log_decision, hg, pause_ok=None, own=None):
    """Run opt-in 4.0.0 B7 pre-tool hooks (`pause_ctl`, `hook_guard`, `usage_line`).

    5.0.0 (pause_verdict sync): pause_ok(call) is agy_pause_verdict; a sub-call it lets through is not sent to
    pause_ctl, so --pause-hook and --pause-flag give one verdict (the first sub-call is judged as the full call, with
    its agy MCP action name). own(call): is all it deletes in the own scratch folder (_own_scratch, KI-369)."""
    reminds = []
    if a.pause_hook and not is_director_session:
        for idx, sub in enumerate(b7_calls):
            if pause_ok is not None and pause_ok(call if idx == 0 else sub):
                continue
            blk, r_lines = _run_b7_pre_tool_script(
                "pause_ctl.py",
                ["hook", "pre-tool", "--flag", str(a.pause_hook), "--hook-format", "json"],
                sub,
            )
            reminds.extend(line for line in r_lines if line not in reminds)
            if blk:
                log_decision("pause", "PAUSE")
                return blk, reminds

    run_b7_guard = bool(a.b7_pre_tool or a.director_no_edit)
    if run_b7_guard:
        for sub in b7_calls[1 if call.get("extra_shell_cmds") else 0:]:  # a terminal of an MCP server is judged by its lines
            if FAST_READ.fullmatch(str(sub.get("tool_name"))):
                continue  # KI-451: as in _main and in 5.1.0: the base would ask what this tool does
            box = _notices_waiting(sub)
            blk, r_lines = _base_pre_tool(hg, a.config, _scratch_named_for_base(sub) if own is not None and own(sub) else sub, is_director_session, a.sessions)
            r_lines = _notices_back(box, r_lines)
            if blk:
                rid = _b7_rule_id(blk, "B7")
                # Under --beginner / --hard-only (or --director-no-edit without --b7-pre-tool), keep P1-2 soft-rule
                # relaxation, except DW6 and the irreversible git rules D01-D03 (P2-7); a broken check stops in every mode
                if (a.hard_only or not a.b7_pre_tool) and rid not in ("DW6", "HOOK_ERROR") and not (a.hard_only and rid in HARD_ONLY_DANGER_IDS):
                    continue
                log_decision("deny", rid)
                return blk, reminds
            for line in r_lines:  # 6.0.0 KI-404: every line in every mode; a danger rule that could not be read is said too
                if line not in reminds:
                    reminds.append(line)

    if a.usage_line:
        ul_args = ["--hook", "pre-tool", "--hook-format", "json"]
        if a.config:
            ul_args += ["--config", str(a.config)]
        for sub in b7_calls:
            blk, r_lines = _run_b7_pre_tool_script("usage_line.py", ul_args, sub)
            if blk:
                rid = _b7_rule_id(blk, "N3_USAGE_STOP")
                log_decision("deny", rid)
                return blk, reminds
            for line in r_lines:
                # App/IDE lacks CLI statusLine: said once in a conversation, not on every tool call (6.0.0 KI-404)
                if line.startswith("~ WARN USAGE_UNKNOWN"):
                    UNCHECKED.append(("USAGE_UNKNOWN usage_line.py", line))
                    continue
                if line not in reminds:
                    reminds.append(line)
    return None, reminds



def false_block_probe(rule_id, negative):
    """5.0.0 C4V AGY1: True when the rule RULE_ID of BLOCK_RULES stops NEGATIVE in block mode (worker profile, the
    shipped base rules), for the base rules_purpose_check. NEGATIVE is a shell line, an AG43 path to write (`~` is the
    user's home) or a [tool, text] pair (view_file / write_to_file path, run_command line). The guard runs in this
    process on a built payload; nothing is written or run."""
    if isinstance(negative, (list, tuple)):
        tool, text = str(negative[0]), str(negative[1])
    elif rule_id == "AG43":
        tool, text = "write_to_file", str(negative)
    else:
        tool, text = "run_command", str(negative)
    if tool == "run_command":
        args = {"CommandLine": text}
    elif tool == "view_file":
        args = {"AbsolutePath": os.path.expanduser(text)}
    else:
        args = {"TargetFile": os.path.expanduser(text), "CodeContent": "x"}
    payload = {"hookEventName": "PreToolUse", "conversationId": "probe", "toolCall": {"name": tool, "args": args},
               "cwd": os.getcwd()}
    extra = ["--protect", os.path.join(os.getcwd(), "DIRECTOR")] if rule_id == "AG_PROTECT" else []
    old_in, out = sys.stdin, io.StringIO()
    sys.stdin = io.StringIO(json.dumps(payload))
    try:
        with contextlib.redirect_stdout(out), contextlib.redirect_stderr(io.StringIO()):
            main(["--mode", "block", "--format", "antigravity"] + extra)
    finally:
        sys.stdin = old_in
    try:
        dec = json.loads(out.getvalue().strip().splitlines()[-1])
    except (ValueError, IndexError):
        return True  # no decision is a stop for the probe (fail-closed)
    return dec.get("decision") != "allow" and f"[{rule_id}]" in str(dec.get("reason") or "")


def _crash_answer(argv, raw_text, error):
    """6.0.0 (base KI-228, safe_hook_guard): an error inside the checks. A crashed hook has no decision, so nothing is known about the
    call: what is known to read, to save or to repair goes on, anything else is stopped, for the director too (in turbo mode nobody sees a question)."""
    fmt = "claude" if "claude" in argv else "antigravity"
    where = f"{type(error).__name__}: {' '.join(str(error).split())[:160]}"
    print(f"agy_guard error {where}", file=sys.stderr)
    busy = _no_answer(error)
    names, small, way = False, False, f"Allowed: {ALLOWED_FAIL_CLOSED}"
    try:
        payload = json.loads(raw_text)
        names = str((payload.get("toolCall") or {}).get("name") or payload.get("tool_name") or "").lower() in ("list_dir", "find_by_name")
        base, starter = _COMMON.load_base_tool("safe_hook_guard", here=HERE, prefix="_agy_gd_"), _COMMON.load_sibling(HERE, "agy_guard", prefix="_agy_gd_")
        way = (f"Allowed: {base.way_out()} adapters/antigravity 的檔壞了，由總監跑：python -B -I -X utf8 "
               f"\"{starter.setup_file().as_posix()}\" --repo 專案資料夾 --apply")
        call, bad = _normalize_call(payload)
        small = not bad and starter.goes_on(raw_text) and not _rules_stop(argv, call)
    except Exception:  # noqa: BLE001 - nothing can be read: only a list of names goes on
        pass
    if names or small:
        return _emit(fmt, "allow", f"agy_guard could not check this call in full ({where}); it only reads, saves or repairs, so it goes on")
    if busy:  # 6.1.0 (KI-556): nothing is broken, one step of the checks did not answer
        return _emit(fmt, "deny", f"[HOOK_BUSY] {starter.BUSY}。Allowed: 照原樣再跑一次；連續三次都這樣，回報總監")
    return _emit(fmt, "deny", f"[HOOK_ERROR] agy_guard could not check this call ({where}), so no rule looked at it. {way}")


def _no_answer(error):
    """Is this ERROR a program (git, a base step) that did not answer in time? GitSilent: the base consent.py."""
    return isinstance(error, subprocess.TimeoutExpired) or type(error).__name__ == "GitSilent"


JUDGED = {}  # 6.1.0 (KI-556): "said": (exit code, stdout, stderr) of this call; "whole": what the base says when nothing is left that could stop it for good.
# agy_guard.py gives this answer when the time ends


def _look_first(seen, code, out, err):
    """6.1.0 (KI-540): the answer of this guard with what the base has to say before the work starts (hook_guard.BEFORE_WORK: is it there already, did the user say something
    else), as one message: with a stop it stands behind it, else it holds the call once. Said once in a conversation; it lets nothing go that was stopped."""
    hg, call = seen.get("look") or (None, None)
    said = hg.before_work(call) if hg is not None else []
    if not said:
        return code, out, err
    for key, _, _ in said:
        hg.now_told(call, key)
    text, claude = "\n".join(t for _, t, _ in said), seen.get("format") == "claude"
    answer = json.loads(out.strip().splitlines()[-1]) if out.strip() else {}
    place = answer.get("hookSpecificOutput") or {} if claude else answer
    if code == 2:
        return code, out, err.rstrip("\n") + f"\n另外：{text}\n"
    if (place.get("permissionDecision") or place.get("decision") or "allow") != "allow":
        field = "permissionDecisionReason" if claude else "reason"
        place[field] = f"{place.get(field) or ''}\n另外：{text}"
        return code, json.dumps(answer, ensure_ascii=False) + "\n", err
    hold = any(may and hg.told_already(call, key) for key, _, may in said)  # a stop nobody can remember would come back at every call: then it is only said
    seen["log"]("look" if hold else "remind", "BEFORE_WORK")
    had = "" if hold else str((place.get("additionalContext") if claude else place.get("reason")) or "")
    if not hold:  # what an allowed call prints does not reach the model
        _queue_bridge_alert(seen.get("bridge"), seen.get("cid"), text)
    with contextlib.redirect_stdout(io.StringIO()) as fresh, contextlib.redirect_stderr(io.StringIO()) as told:
        code = _emit(seen.get("format"), "deny" if hold else "allow", f"agy_guard [BEFORE_WORK]: {text}" if hold else "\n".join(x for x in (had, text) if x), place.get("overwrite"))
    return code, fresh.getvalue(), err + told.getvalue()


def _rules_stop(argv, call):
    """After a crash: do the rules, asked once more about this call alone, stop it? False when they cannot be asked."""
    try:
        hg = _COMMON.load_base_tool("hook_guard", here=HERE, prefix="_agy_gd_")
        path = argv[argv.index("--rules") + 1] if "--rules" in argv else str(_COMMON.find_base_tools(HERE) / "guard_rules.json")
        rules = hg.load_rules(path)
        return bool(hg.decide(rules, "worker", call, path) or _extra_hits(call, rules, path, "worker", [], hg))
    except Exception:  # noqa: BLE001
        return False


def main(argv=None):
    given = list(sys.argv[1:] if argv is None else argv)
    if hasattr(sys.stdout, "reconfigure"):
        sys.stdout.reconfigure(encoding="utf-8")
    seen = {}
    UNCHECKED.clear()
    JUDGED.clear()
    try:
        with contextlib.redirect_stdout(io.StringIO()) as out, contextlib.redirect_stderr(io.StringIO()) as err:
            code = _main(given, seen)
        said = (code, out.getvalue(), err.getvalue())
        JUDGED.update(said=said, whole=code == 2 or '"decision": "deny"' in said[1][:40], base=seen["look"][0].JUDGED if seen.get("look") else {})
        try:
            code, *said = _look_first(seen, *said)
        except Exception as error:  # noqa: BLE001 - a question more, never a reason to stop everything
            UNCHECKED.append(("動手前先看一眼（hook_guard.before_work）", error))
            code, *said = said
        sys.stdout.write(said[0])
        sys.stderr.write(said[1])
        return code
    except Exception as error:  # noqa: BLE001 - base KI-228: a crash is never a silent yes
        UNCHECKED.append(("agy_guard", error))
        if _no_answer(error) and seen.get("log"):
            seen["log"]("deny", "HOOK_BUSY")
        return _crash_answer(given, seen.get("raw", ""), error)
    finally:
        if UNCHECKED:
            _COMMON.tell_unchecked(seen.get("bridge"), seen.get("cid"), UNCHECKED)
        UNCHECKED.clear()
        with contextlib.suppress(ValueError, AttributeError):
            _COMMON.note_moment("PreToolUse", "agy_guard", json.loads(seen.get("raw") or "{}"), given[given.index("--config") + 1] if "--config" in given[:-1] else None)


def _main(argv, seen):
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--rules", default=str(_COMMON.find_base_tools(HERE) / "guard_rules.json"), help="rules JSON (default: tools/guard_rules.json)")
    ap.add_argument("--profile", choices=("worker", "director", "cleaner"), default="worker")
    ap.add_argument("--mode", choices=("remind", "ask", "block"), default="remind")
    ap.add_argument("--protect", action="append", default=[], help="DIRECTOR folder protected from worker edits")
    ap.add_argument("--pause-flag", help="the pause file pause_ctl.py on writes (DIRECTOR/PAUSE)")
    ap.add_argument("--sessions", help=".sessions.json per-conversation role map")
    ap.add_argument("--audit", help="hash-chained action audit log template")
    ap.add_argument("--bridge-state", help="state dir to queue remind/loop warnings for PreInvocation")
    ap.add_argument("--loop-guard", action="store_true")
    ap.add_argument("--loop-config", help="loop_guard JSON config")
    ap.add_argument("--loop-mode", choices=("remind", "ask"), default="remind")
    ap.add_argument("--overwrite-utf8", action="store_true", help="inject -X utf8 on bare python run_command calls")
    ap.add_argument("--hard-only", action="store_true", help="enforce hard rules only (G00/G01/G50-G52/AG53/AG_PROTECT, D01-D03 irreversible git, AG43 for workers); relax soft remind/ask")
    ap.add_argument("--config", help="4.0.0: director_work.json passed to base B7 hooks")
    ap.add_argument("--b7-pre-tool", action="store_true", help="4.0.0 B7: delegate N7 (D01-D06) & DW6 to tools/hook_guard.py --hook pre-tool")
    ap.add_argument("--director-no-edit", action="store_true", help="4.0.0 DW6: enforce director write block via B7 hook_guard even under --hard-only")
    ap.add_argument("--usage-line", action="store_true", help="4.0.0 N3: delegate usage warn/stop checks to tools/usage_line.py --hook pre-tool")
    ap.add_argument("--pause-hook", help="4.0.0 N1: delegate PAUSE flag pre-tool check to tools/pause_ctl.py hook pre-tool")
    ap.add_argument("--format", choices=("antigravity", "claude"), default="antigravity")
    try:
        a = ap.parse_args(argv)
    except SystemExit as stop:
        return 0 if stop.code in (0, None) else 2
    seen["bridge"], seen["format"] = a.bridge_state, a.format

    try:
        hg = _COMMON.load_base_tool("hook_guard", here=HERE, prefix="_agy_gd_")
        rules_data = hg.load_rules(a.rules)
        sessions = hg.load_sessions(a.sessions) if a.sessions else None
        loop = None
        loop_conf = None
        if a.loop_guard:
            if not a.audit:
                raise ValueError("--loop-guard requires --audit")
            loop = _COMMON.load_base_tool("loop_guard", here=HERE, prefix="_agy_gd_")
            loop_conf = loop.load_config(a.loop_config)
    except Exception as exc:
        print(f"agy_guard configuration error: {exc}", file=sys.stderr)
        seen["raw"] = _COMMON.hook_raw()
        return _crash_answer(argv, seen["raw"], exc) if a.format == "antigravity" else 1

    seen["raw"] = _COMMON.hook_raw()
    raw_text = _COMMON.hook_text(seen["raw"])
    if not raw_text.strip():
        return _emit(a.format, "deny", f"agy_guard: empty hook stdin (fail-closed). Allowed: {ALLOWED_FAIL_CLOSED}")
    try:
        raw_payload = json.loads(raw_text)
    except ValueError as exc:
        return _emit(a.format, "deny", f"agy_guard: malformed JSON stdin ({exc}); fail-closed. Allowed: {ALLOWED_FAIL_CLOSED}")
    if not isinstance(raw_payload, dict):
        return _emit(a.format, "deny", f"agy_guard: hook stdin must be a JSON object (fail-closed). Allowed: {ALLOWED_FAIL_CLOSED}")

    seen["cid"] = raw_payload.get("conversationId") or raw_payload.get("session_id")
    call, norm_err = _normalize_call(raw_payload)
    if norm_err:
        return _emit(a.format, "deny", f"agy_guard: {norm_err} (fail-closed). Allowed: {ALLOWED_FAIL_CLOSED}")

    profile = a.profile
    if sessions is not None:
        profile = hg.session_profile(sessions, call, profile)

    whole = call
    real_command = None if call.get("joined") else (call.get("tool_input") or {}).get("command")  # 5.1.0: --overwrite-utf8 sends this one back
    # Strip heredocs before inspection cleanly
    if call.get("tool_name") in ("Bash", "Monitor") and isinstance((call.get("tool_input") or {}).get("command"), str):
        call = dict(call, tool_input=dict(call["tool_input"], command=hg.strip_heredocs(call["tool_input"]["command"])))
    # 5.0.0 KI-120 (P2-3): `${HOME}` is `$HOME`; the base word splitter cuts `${...}` at the braces, so the base rules
    # (G50 `cat ${HOME}/.ssh/id_rsa`) see the same line as AG53 does
    if call.get("tool_name") in hg.SHELL_TOOLS and isinstance((call.get("tool_input") or {}).get("command"), str):
        call = dict(call, tool_input=dict(call["tool_input"], command=BRACE_VAR_RE.sub(r"$\1", call["tool_input"]["command"])))

    original = call

    def audit_target():
        audit_mod = _COMMON.load_base_tool("audit_log", here=HERE, prefix="_agy_gd_")
        try:
            agy_aud = _COMMON.load_sibling(HERE, "agy_audit", prefix="_agy_gd_")
            return audit_mod, agy_aud.resolve_worktree_audit_path(a.audit, raw_payload, audit_mod, tool_cwd=original.get("cwd"))
        except Exception:
            return audit_mod, audit_mod.expand(a.audit, folder=original.get("cwd"))

    def log_decision(dec, rule_id):
        if not a.audit:
            return
        try:
            audit_mod, target = audit_target()
            audit_mod.append_entry(target, audit_mod.decision_entry(original, dec, rule_id))
        except Exception as error:  # noqa: BLE001 - the decision stands
            UNCHECKED.append(("守門紀錄（這個決定沒有記進 audit）", error))
    seen["log"] = log_decision

    # 6.0.0 KI-487: a command no check can read stops once in a conversation (base HOOK_UNREAD), after that it is said
    told_unread = []
    if call.get("unread"):
        stop_now = hg.unread_once(call)
        said = hg.unread_text(call["unread"], stop_now).replace("hook_guard ", "agy_guard ", 1)
        log_decision("deny" if stop_now else "remind", "HOOK_UNREAD")
        if stop_now:
            return _emit(a.format, "deny", with_allowed(hg, rules_data, "HOOK_UNREAD", said))
        told_unread = [said]

    # 1. Pause flag (bypassed only for Director role when .sessions.json distinguishes Director)
    paused = hg.pause_state(a.pause_flag) if (a.pause_flag and not (sessions is not None and profile == "director")) else None
    if paused and not agy_pause_verdict(call, hg, rules_data, profile):
        msg = f"PAUSED by {paused[0]} at {paused[1]}: {paused[2]}. Allowed: {rules_data['pause']['reason']}"
        log_decision("pause", "PAUSE")
        return _emit(a.format, "deny", msg)

    # 5.1.0 KI-299: what the user approved in this conversation is taken out of the line the rules see; the log, the loop
    # guard and the UTF-8 rewrite keep the real command (original)
    held_back = _consent_writer(call, raw_payload, sessions, hg)
    try:
        call = _with_talk(call, raw_payload, hg)
    except Exception as error:  # noqa: BLE001 - the base then says that it cannot read the user's words; other work goes on
        UNCHECKED.append(("這個對話的紀錄（agy_consent_reader）", error))
    sent = call
    hg.JUDGED.clear()
    seen["look"] = hg, {**whole, **{k: sent[k] for k in ("transcript_path", "tool_use_id") if k in sent}, **({} if _typed_in(raw_payload) else {"agent_id": str(call.get("session_id"))})}
    once = lambda rid, text: hg.said_once(sent, rules_data, rid, text)  # noqa: E731 - KI-543: from the second time on only what is new
    try:
        call, approved, release_notes = _released(call, hg, rules_data, profile)
    except Exception as error:  # noqa: BLE001 - no release then; the rules judge the line as it is, other work goes on
        approved, release_notes = [], [f"the conversation could not be read: {type(error).__name__}"]
    made = functools.lru_cache(maxsize=1)(lambda: _made_here(raw_payload, original.get("cwd"), hg))
    if approved and a.audit:
        hg.release_log(argparse.Namespace(audit=str(audit_target()[1])), original, approved)

    # 2. Builtin checks + rules + Antigravity extras
    protect_dirs = list(a.protect or [])
    why_builtin = None
    why_prot = None
    label = "builtin"
    ti = call.get("tool_input") or {}
    cmd_str = ti.get("command") if isinstance(ti.get("command"), str) else None
    if protect_dirs and hg.base_profile(profile) != "director" and call.get("tool_name") in ("Write", "Edit") and isinstance(ti.get("file_path"), str) and ti["file_path"]:
        why_prot = hg.protected_reason(ti["file_path"], call.get("cwd"), protect_dirs)
    elif isinstance(cmd_str, str):
        why_builtin = hg.reason(cmd_str, "powershell" if call.get("tool_name") == "PowerShell" else "bash")
        if sessions is not None and call.get("tool_name") in hg.SHELL_TOOLS:
            kept = hg.protected_line(rules_data, cmd_str, "powershell" if call.get("tool_name") == "PowerShell" else "bash", call.get("cwd"), sessions)
            if kept:  # KI-588: what is on the list of the sessions file stays, in every mode and for everybody
                log_decision("deny", "AG_PROTECT")
                return _emit(a.format, "deny", f"BLOCKED by agy_guard [AG_PROTECT]: {once('AG_PROTECT', with_allowed(hg, rules_data, 'AG_PROTECT', kept))}")

    hits = hg.decide(_scratch_rules(call, rules_data, hg, a.config, made), profile, call, a.rules)
    if why_prot:
        hits.append(("deny", "AG_PROTECT", why_prot))
    hits.extend(_extra_hits(call, rules_data, a.rules, profile, protect_dirs, hg))
    reads = _fast_reads(call)  # KI-474: only the credential rules are asked; any other file is read as before
    keys = {r.get("id") for r in rules_data.get("rules", []) if r.get("category") == "secret"} | {"AG53"} if reads else ()
    for one in reads:
        hits.extend(h for h in (*hg.decide(rules_data, profile, one, a.rules), *_extra_hits(one, rules_data, a.rules, profile, protect_dirs, hg)) if h[1] in keys)
    for alt in _alt_flavor_calls(call):
        alt_flavor = "powershell" if alt["tool_name"] == "PowerShell" else "bash"
        if alt_flavor == "bash":
            alt = dict(alt, tool_input=dict(alt["tool_input"], command=hg.strip_heredocs(alt["tool_input"]["command"])))
        hits.extend(hg.decide(_scratch_rules(alt, rules_data, hg, a.config, made), profile, alt, a.rules))
        hits.extend(_extra_hits(alt, rules_data, a.rules, profile, protect_dirs, hg))
        if why_builtin is None and not why_prot:
            why_builtin = hg.reason(alt["tool_input"]["command"], alt_flavor)

    if any(h[1] == "AG_PROTECT" for h in hits) and _writes_own_page(original, raw_payload, sessions, protect_dirs, hg):
        hits = [h for h in hits if h[1] != "AG_PROTECT"]  # KI-450
    if protect_dirs and any(h[1] == "AG_PROTECT" for h in hits) and (way := _register_way(original, raw_payload, sessions, protect_dirs, hg)):
        hits = [(h[0], h[1], way) if h[1] == "AG_PROTECT" else h for h in hits]

    # 5.0.0: AG53 is the narrower credential rule; like the base `overrides` field, its message replaces G50's
    # (both deny: `cat ~/.gemini/*.json` is stopped either way, the agent sees the Gemini-specific reason)
    if any(h[1] == "AG53" for h in hits):
        hits = [h for h in hits if h[1] != "G50"]
    # AG43 and G00 and secret/AG_PROTECT are hard-denied for workers across ALL modes (incl. --hard-only / --beginner)
    # 5.0.0: the base secret rules come from the rule file (category in the base HARD_DENY), so a new base secret
    # rule is hard here too and a base rule that reuses an old agy number (G53 = tag) is not
    secret_ids = {r.get("id") for r in rules_data.get("rules", []) if r.get("category") in getattr(hg, "HARD_DENY", ("secret",))}
    hard_ids = {"G00", "AG53", "AG_PROTECT"} | (secret_ids or {"G50", "G51", "G52"})
    if hg.base_profile(profile) != "director":
        hard_ids.add("AG43")
    if a.hard_only:
        hard_ids.update(HARD_ONLY_GUARD_IDS)  # P2-7: force push stays blocked in beginner mode
    # 5.0.0 C4V AGY1 (KI-249): the base order picks the hit to show (G.. by number, a variant rule that `refines` a
    # base rule in that rule's place, then the others); the hits are sorted by id first so the others are stable
    refines = hg.refines_of(BLOCK_RULES)
    hits = sorted(hits, key=lambda h: h[1])
    hard_hit = hg.first([h for h in hits if h[1] in hard_ids], "deny", refines)
    if hard_hit:
        rid, rmsg = hard_hit[1], hard_hit[2]
        log_decision("deny", rid)
        return _emit(a.format, "deny", f"BLOCKED by agy_guard [{rid}]: {once(rid, with_allowed(hg, rules_data, rid, rmsg))}")

    if a.hard_only:
        try:
            d_hit = _hard_danger_hit(a, call, hg)
        except Exception as exc:  # fail-closed: the danger rules could not be evaluated
            log_decision("deny", "D00")
            return _emit(a.format, "deny", f"BLOCKED by agy_guard [D00]: danger rules unreadable ({exc}); fail-closed. "
                                          f"Allowed: {ALLOWED_FAIL_CLOSED}")
        if d_hit:
            log_decision("deny", d_hit["id"])
            return _emit(a.format, "deny", f"BLOCKED by agy_guard [{d_hit['id']}] {d_hit['what']}: "
                                          f"{with_allowed(hg, rules_data, d_hit['id'], d_hit['reason'])}")

    b7_calls = _b7_subcalls(call) if (a.pause_hook or a.b7_pre_tool or a.director_no_edit or a.usage_line) else []
    is_dir_sess = bool((sessions is not None and profile == "director") or os.environ.get("DW_SESSION_ROLE", "").strip().lower() == "director")
    b7_blk, b7_reminds = (_run_400_b7_checks(a, call, b7_calls, is_dir_sess, log_decision, hg,
                                             pause_ok=lambda c: agy_pause_verdict(c, hg, rules_data, profile),
                                             own=lambda c: _own_scratch(c, rules_data, hg, a.config, made))
                          if b7_calls else (None, []))
    b7_reminds = [*told_unread, *b7_reminds]
    if b7_blk:
        _queue_bridge_alert(a.bridge_state, call.get("session_id"), " | ".join(b7_reminds))
        text = b7_blk if hg.NOT_YET in b7_blk or hg.COPY in b7_blk else with_allowed(hg, rules_data, _b7_rule_id(b7_blk, "B7"), b7_blk)
        if release_notes and "not released" not in text:  # why the user's words do not cover it, or how they are recorded
            text += f" (not released: {'; '.join(dict.fromkeys(release_notes))})"
        return _emit(a.format, "deny", text + _consent_way(text, call))

    # 6.0.0 (KI-410, KI-418): what the user is asked about first, in every mode: most people run without permission prompts, so a
    # reminder or an ask box protects nobody. The base decides (after the danger rules, as in its own hook); the block mode's own words come first when it stops the call anyway
    stop = ("ASK_FIRST", "", held_back) if held_back else None
    # (a terminal of an MCP server is judged by its lines, as the base does: its own name is no question then)
    for sub in () if stop else _b7_subcalls(sent)[1 if sent.get("extra_shell_cmds") else 0:]:
        if FAST_READ.fullmatch(str(sub.get("tool_name"))):
            continue  # the reading tools of the user's own server, known by server and tool name
        stop = hg.asks_first(sub, _scratch_rules(sub, rules_data, hg, a.config, made), profile, config=a.config)
        if stop:
            break
    if not stop and not a.hard_only:
        stop = _no_order(sent, hg, a.config, sessions, profile)
    if a.mode == "block" and why_builtin and not stop and not why_prot and hg.resets_nothing(original):
        why_builtin = None  # git was asked: nothing uncommitted is there to lose, and the branch stays where it is
    # KI-544: a stop with a way that takes nothing away is as good as the deny of the same rule, which knows no such way
    free = stop and hg.COPY in stop[2] and not why_prot and not held_back and all(h[1] == stop[0] for h in hits if h[0] == "deny")
    if stop and (free or not (a.mode == "block" and not a.hard_only and (why_builtin or any(h[0] == "deny" for h in hits)))):
        log_decision("deny", stop[0])
        _queue_bridge_alert(a.bridge_state, call.get("session_id"), " | ".join(b7_reminds))
        text = once(stop[0], with_allowed(hg, rules_data, stop[0], stop[2]) if stop[1] and hg.NOT_YET not in stop[2] and hg.COPY not in stop[2] else stop[2])
        return _emit(a.format, "deny", f"{'BLOCKED by agy_guard' if stop[1] else 'agy_guard'} [{stop[0]}]: {text}{_consent_way(text, call)}")
    if call.get("tool_name", "").startswith("mcp__") and not call.get("extra_shell_cmds"):  # a terminal is judged by its lines; the Director has said what this MCP tool does, or it is a yes on record
        gone = hg.settled(rules_data, hg.load_consent().tool_kind(call["cwd"], call["tool_name"], "__".join(call["tool_name"].split("__")[:2])))
        hits = [h for h in hits if h[1] not in gone]

    # 5.0.0 C4V A8: without the base hook_guard pre-tool run (--b7-pre-tool / --director-no-edit) the rule_hints
    # reminders come from here, only for a call that goes ahead (as hook_guard.pre_tool_hook does)
    own_hints = not (a.b7_pre_tool or a.director_no_edit)
    if a.hard_only:
        if own_hints:
            b7_reminds = list(b7_reminds) + _rule_hint_lines(original, bool(a.bridge_state))
        overwrite = None
        if a.overwrite_utf8 and call.get("raw_name", "").lower() == "run_command" and isinstance(real_command, str):
            patched = _inject_utf8_flag(real_command)
            if patched:
                overwrite = {"CommandLine": patched}
        if b7_reminds:
            joined = " | ".join(b7_reminds)
            _queue_bridge_alert(a.bridge_state, call.get("session_id"), joined)
            return _emit(a.format, "allow", reason=joined, overwrite=overwrite)
        return _emit(a.format, "allow", overwrite=overwrite)

    if release_notes:  # 5.1.0 KI-299: say why the user's yes does not cover it
        more = f" (not released: {'; '.join(dict.fromkeys(release_notes))})"
        more += _consent_way(more, call)
        why_builtin = why_builtin + more if why_builtin and "PO" in why_builtin else why_builtin
        hits = [(d, i, r + more if i in ("G01", "G02") else r) for d, i, r in hits]
    deny, ask = hg.first(hits, "deny", refines), hg.first(hits, "ask", refines)
    if own_hints and (a.mode != "block" or not (deny or why_builtin)):
        b7_reminds = list(b7_reminds) + _rule_hint_lines(original, bool(a.bridge_state))

    if a.mode != "block" and (deny or why_builtin or ask):
        rid, rmsg = (deny[1], deny[2]) if deny else (label, why_builtin) if why_builtin else (ask[1], ask[2])
        line = f"agy_guard [{rid}]: {rmsg}"
        if a.mode == "ask":
            log_decision("ask", rid)
            _queue_bridge_alert(a.bridge_state, call.get("session_id"), " | ".join(b7_reminds))
            return _emit(a.format, "ask", f"[{rid}] {with_allowed(hg, rules_data, rid, rmsg)}")
        log_decision("remind", rid)
        extra_note = (" | " + " | ".join(b7_reminds)) if b7_reminds else ""
        _queue_bridge_alert(a.bridge_state, call.get("session_id"), line + extra_note)
        return _emit(a.format, "allow", reason=line + extra_note)

    if b7_reminds and (deny or why_builtin or ask):  # a denied or asked call: the reminders go by the bridge alone
        _queue_bridge_alert(a.bridge_state, call.get("session_id"), " | ".join(b7_reminds))
    if deny or why_builtin:
        rid = deny[1] if deny else label
        rmsg = deny[2] if deny else why_builtin
        log_decision("deny", rid)
        if a.pause_flag and not paused and not (sessions is not None and profile == "director"):
            conf = (rules_data.get("auto_pause") or {}).get(hg.base_profile(profile))
            paused_now = hg.auto_pause(a.pause_flag, conf, rid)
            if paused_now:
                log_decision("pause", "AUTO")
        return _emit(a.format, "deny", f"BLOCKED by agy_guard [{rid}]: {once(rid, with_allowed(hg, rules_data, rid, rmsg))}")

    if ask:
        log_decision("ask", ask[1])
        return _emit(a.format, "ask", f"[{ask[1]}] {with_allowed(hg, rules_data, ask[1], ask[2])}")

    # 6.1.0 (KI-517): a program nobody knows, with a word that takes away: not stopped, the model looks first; once for each program
    for sub in _b7_subcalls(call):
        try:
            line = sub["tool_input"].get("command") if sub["tool_name"] in hg.SHELL_TOOLS else None
            unseen = hg.unseen_delete(line, "powershell" if sub["tool_name"] == "PowerShell" else "bash", rules_data) if isinstance(line, str) else None
        except Exception:  # noqa: BLE001 - only a reminder
            unseen = None
        if unseen and not hg.told_already(sent, f"unseen:{unseen[0]}"):
            b7_reminds = [*b7_reminds, f"agy_guard [NEW_PROGRAM]: `{unseen[1]}`：這是沒看過的程式，先看它會刪什麼、救不救得回來（它的說明、--help、列出來的指令）。"
                          "會刪掉使用者的資料或別人也在用的東西、而且救不回來：先問使用者。不是：照做。同一個程式在這個對話只講這一次"]
            hg.now_told(sent, f"unseen:{unseen[0]}")
            log_decision("remind", "NEW_PROGRAM")
            break

    # Optional --loop-guard
    if loop is not None:
        found = loop.hook_reminder(original, a.audit, loop_conf)
        if found:
            rid, rmsg = f"LOOP:{found[0]}", found[1]
            log_decision(a.loop_mode, rid)
            if a.loop_mode == "ask":
                _queue_bridge_alert(a.bridge_state, call.get("session_id"), " | ".join(b7_reminds))
                return _emit(a.format, "ask", with_allowed(hg, rules_data, "LOOP", rmsg))
            joined = " | ".join([rmsg, *b7_reminds])
            _queue_bridge_alert(a.bridge_state, call.get("session_id"), joined)
            return _emit(a.format, "allow", reason=joined)

    # Optional --overwrite-utf8 for run_command
    overwrite = None
    if a.overwrite_utf8 and call.get("raw_name", "").lower() == "run_command" and isinstance(real_command, str):
        patched = _inject_utf8_flag(real_command)
        if patched:
            overwrite = {"CommandLine": patched}

    if b7_reminds:
        joined = " | ".join(b7_reminds)
        _queue_bridge_alert(a.bridge_state, call.get("session_id"), joined)
        return _emit(a.format, "allow", reason=joined, overwrite=overwrite)

    return _emit(a.format, "allow", overwrite=overwrite)


if __name__ == "__main__":
    sys.exit(main())

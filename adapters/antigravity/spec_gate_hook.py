#!/usr/bin/env python3
"""Antigravity PreToolUse Spec Gate hook (6.2.0+agy.17, item R6; WO-410-10 KI-015/KI-016). Fail-closed.

Before `DIRECTOR/BRIEF.md` passes `spec_gate.py` (LOCKED) it gates only the KNOWN dangerous
tool classes listed in GATE_RULES.json: file writes (`write_tools`), shell (`shell_tools`),
dispatch / subagents (`dispatch_tools`), outbound messaging (`send_tools`) and MCP calls whose
action changes something (`mcp_read_prefixes` / MUTATING_MCP_VERBS). Every other tool -- plan
mode (`enter_plan_mode`, `exit_plan_mode`), `ask_question`, UI / mode / read tools and tools this
file has never seen -- is allowed and written to the audit log as ALLOW_UNLISTED (`--audit`).

Writing `DIRECTOR/BRIEF.md` and the DIRECTOR state files (`director_allow`) is the very first
check and is allowed in every mode. Read-only git is judged by what the command does (base
`hook_guard.git_change`), not by a list of command lines (AR-038). An option that makes an allowed read-only
command write a file, start a program or change state (`sort --output`, `git grep --open-files-in-pager`,
`gate_check.py --out src/...`, `delete_guard.py --trash`) is stopped in full and in every abbreviation the program
expands (BLOCK_RULES AG_SG_PRELOCK_OPTION, 5.0.0 KI-057 / KI-058).

Always blocks self-approval (`spec_gate.py approve`, `gate_check.py --snapshot`, `agy_hook_bridge.py
pre-invocation`; BLOCK_RULES AG_SG_SELF_APPROVE) and writes to hook/tool/adapter files, brief-history and the
host's own chat logs (AG_SG_SELF_APPROVE / AG_SG_HOST_LOG) even after the brief passes. The spec is approved from
the user's own words in the chat by the PreInvocation hook (agy_approval.py, 5.0.0 KI-017); a reading
command that only names one of these scripts (`grep approve tools/spec_gate.py`) is not blocked. Any
internal error denies (fail-closed).

Never writes or trusts a pass cache: checks `BRIEF.md` and `brief-history/` live on every gated
call using frozen `tools/spec_gate.py` and `tools/hook_guard.py`.
"""
import argparse
import ast
import json
import os
import pathlib
import re
import sys
import time

HERE = pathlib.Path(__file__).resolve().parent


def _load_common():
    import importlib.util
    spec = importlib.util.spec_from_file_location("_agy_spec_gate_common", HERE / "agy_common.py")
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


_COMMON = _load_common()

SAFE_REDIRECT_TARGETS = {"/dev/null", "nul", "$null"}
READONLY_SHELL_CMDS = {
    "ls", "dir", "cat", "tac", "nl", "head", "tail", "more", "less", "bat",
    "wc", "grep", "egrep", "fgrep", "rg", "find", "which", "where", "command",
    "pwd", "echo", "echo.", "printf", "true", "false", "test", "[",
    "get-childitem", "gci", "get-content", "gc", "select-string", "sls",
    "get-location", "gl", "write-output", "select-object", "select",
    "sort-object", "sort", "where-object", "measure-object", "format-table",
    "ft", "format-list", "fl", "findstr", "type", "tree", "stat", "file",
    "readlink", "realpath", "basename", "dirname",
    # 5.1.0 KI-311: the same read-only PowerShell commands as the cld gate
    "?", "test-path", "get-item", "gi", "resolve-path", "get-date", "get-command", "get-filehash", "get-process",
    "write-host", "split-path", "join-path", "group-object", "group",
    "compare-object", "format-wide", "fw", "out-string", "convertto-json", "convertfrom-json", "cut", "tr", "diff", "cmp",
    # 6.0.0: a real conversation was stopped at these; they count, list or print
    "md5sum", "sha1sum", "sha224sum", "sha256sum", "sha384sum", "sha512sum", "b2sum", "cksum", "od", "jq", "zipinfo",
}
GIT_SHOWS = re.compile(r"(?:core\.quotepath|color\.\w+|i18n\.logoutputencoding)=[\w-]+", re.I)  # 6.0.0: only how git prints
REMOTE_LOOK = ("--heads", "--branches", "-h", "-b", "--tags", "-t", "--refs", "-q", "--quiet", "--symref", "--get-url", "--exit-code")
LISTS_ZIP = re.compile(r"-[qv12smhzCTM]*[lvtZ][lvtZqv12smhzCTM]*")
SAFE_FIND_FLAGS = {"-name", "-iname", "-path", "-ipath", "-type", "-maxdepth", "-mindepth", "-print", "-print0"}
# Read-only git (KI-016 / AR-038): a subcommand passes when base hook_guard.git_change says it changes nothing.
# KNOWN_GIT_READ only tells git built-ins apart from aliases / external `git-<name>` programs (an unknown word may
# run anything); it is not the read-only decision. GIT_PRELOCK_BLOCK: talks to the network or starts other programs.
KNOWN_GIT_READ = {
    "status", "log", "diff", "show", "rev-parse", "describe", "cat-file", "ls-files", "ls-tree",
    "check-ignore", "check-attr", "check-ref-format", "grep", "shortlog", "blame", "annotate", "name-rev",
    "show-ref", "for-each-ref", "rev-list", "merge-base", "show-branch", "whatchanged", "range-diff",
    "diff-tree", "diff-files", "diff-index", "count-objects", "verify-commit", "verify-tag", "var",
    "version", "cherry", "get-tar-commit-id", "fsck", "verify-pack", "show-index",
}
GIT_PRELOCK_BLOCK = {
    "fetch", "pull", "push", "clone", "ls-remote", "archive", "difftool", "mergetool", "instaweb",
    "daemon", "send-email", "request-pull", "web--browse", "help", "credential", "submodule", "lfs",
    "bundle", "remote-ext", "upload-pack", "receive-pack", "http-fetch", "imap-send", "p4", "svn", "cvsimport",
}
DANGEROUS_ENV_VARS = {
    "GIT_EXTERNAL_DIFF", "GIT_EXEC_PATH", "GIT_SSH", "GIT_SSH_COMMAND",
    "GIT_TEMPLATE_DIR", "GIT_INDEX_FILE", "GIT_OBJECT_DIRECTORY",
    "LD_PRELOAD", "LD_LIBRARY_PATH", "DYLD_INSERT_LIBRARIES",
    "PYTHONPATH", "PYTHONSTARTUP", "PERL5OPT", "NODE_OPTIONS", "IFS", "PATH",
}
READONLY_PYTHON_BASES = {"python", "python3", "py"}
# 5.0.0 KI-057 / KI-058 (AR-037): long options that make an allow-listed read-only command write a file or start
# another program. Each is matched in full and in every abbreviation the program would expand (_long_hit):
# `sort --outp=F` is `sort --output=F`, `git grep --open=sh` is `git grep --open-files-in-pager=sh`.
GIT_TOP_BLOCK_LONG = ("--output", "--paginate", "--config-env", "--exec-path")
GIT_ARG_BLOCK_LONG = ("--output", "--ext-diff", "--open-files-in-pager")
READONLY_CMD_BLOCK_LONG = {
    "sort": ("--output", "--compress-program"),
    "tree": ("--output",),
    "less": ("--log-file",),  # less also spells it --LOG-FILE; _long_hit compares in lower case
    "more": ("--log-file",),
    "bat": ("--pager",),
    "file": ("--compile",),
    "rg": ("--pre", "--hostname-bin"),  # --hostname-bin=PROG runs PROG for hyperlinks (ripgrep 14)
}
# Windows sort.exe takes /O, /OU, /OUTP ... /OUTPUT (checked on Windows 11): any prefix of /OUTPUT names the output.
SORT_SLASH_OUTPUT = "/output"
# 5.0.0 (found with KI-057): options of the read-only DIRECTOR/tools checks (`readonly_dw_scripts`), read the way
# argparse reads them (abbreviations included). DENY: the call changes state (writes the approval snapshot, moves
# files to the trash). OUTPUT: the value is a file the script writes; before LOCK that may be a DIRECTOR file (not
# its config or protected folders) or a file outside every git repository, not another repository file.
READONLY_SCRIPT_DENY_OPTIONS = ("--snapshot", "--trash")
# An option no help names, with which a reading action starts something else: dw.py --record runs `done`, the project's own checks.
READONLY_SCRIPT_HIDDEN = {"dw.py": ("--record",)}
READONLY_SCRIPT_OUTPUT_OPTIONS = ("--out", "--json-out", "--rules-load-record", "--restore")
# Words that start a changing action of a DIRECTOR/tools script even when its source cannot be read.
READONLY_SCRIPT_CHANGE_WORDS = {"approve", "hook-append", "build"}
# Subcommands of allow-listed checks that write a file even without an output option:
# (script, subcommand) -> (option that names the file, index of the positional folder, file name used without it).
READONLY_SCRIPT_SUB_OUTPUT = {("pack_check.py", "readme"): ("--out", 1, "README.md")}
# 6.0.0 KI-449: tools the messages themselves tell the agent to run, which act by the project's config: script -> options that name another
# file to write or another program to end. Only the project's own config counts: another one names what to write and what to open later.
READONLY_SCRIPT_OWN_CONFIG = {"stop_gate.py": (), "_runtime.py": (), "wake_os.py": ("--record", "--audit"),
                              "pause_ctl.py": ("--match", "--log", "--pid-file", "--worktree")}
MUTATING_MCP_VERBS = {
    "write", "edit", "create", "update", "delete", "trash", "destroy", "purge",
    "wipe", "erase", "remove", "apply", "run", "exec", "execute", "send", "post",
    "publish", "deploy", "upload", "merge", "invoke", "launch", "kill", "set",
}


def _emit(fmt, allow, reason=""):
    if not allow:
        reason = with_allowed(reason)
    if fmt == "claude":
        if allow:
            return 0
        print(f"BLOCKED by spec_gate_hook: {reason}", file=sys.stderr)
        return 2
    payload = {"decision": "allow"} if allow else {"decision": "deny", "reason": reason}
    print(json.dumps(payload, ensure_ascii=False))
    return 0


ANSWER_BY = 40  # seconds since this process began, as in agy_guard.py; agy_setup.py gives this hook 90


def _load_rules(rules_path):
    p = pathlib.Path(rules_path)
    if not p.is_file():
        raise ValueError(f"missing gate rules: {p.as_posix()}")
    data = json.loads(p.read_text(encoding="utf-8-sig"))
    if not isinstance(data, dict) or data.get("schema") != "dw-spec-gate/1":
        raise ValueError(f"invalid gate rules schema in {p.as_posix()}")
    return data


def _extract_payload(raw_text):
    if not raw_text or not raw_text.strip():
        return None, "empty hook input (fail-closed)"
    try:
        data = json.loads(raw_text)
    except ValueError as exc:
        return None, f"malformed JSON hook input: {exc}"
    if not isinstance(data, dict):
        return None, "hook input must be a JSON object"
    tc = data.get("toolCall") if isinstance(data.get("toolCall"), dict) else None
    if tc is not None:
        tool = tc.get("name")
        args = _COMMON.parse_raw_args(tc)
    else:
        tool = data.get("tool_name")
        ti = data.get("tool_input")
        args = {k: _COMMON.unwrap_arg_value(v) for k, v in ti.items()} if isinstance(ti, dict) else {}
    if not isinstance(tool, str) or not tool.strip():
        return None, "hook input missing tool name"
    cwd = data.get("cwd") if isinstance(data.get("cwd"), str) and data["cwd"].strip() else None
    ws = data.get("workspacePaths") if isinstance(data.get("workspacePaths"), list) else []
    if cwd is None and ws and isinstance(ws[0], str) and ws[0].strip():
        cwd = ws[0].strip()
    return {"tool": tool.strip(), "args": args, "cwd": cwd, "raw": data}, None


def _rel_match(rel_posix, patterns):
    rel = rel_posix.strip("/")
    for pat in patterns:
        pat_rx = _glob_to_regex(pat, anchored_root=True)
        if pat_rx.fullmatch(rel):
            return True
    return False


def _glob_to_regex(glob_str, anchored_root=False):
    g = glob_str.replace("\\", "/")
    prefix = ""
    if not anchored_root and g.startswith("~/"):
        g = g[2:]
        prefix = re.escape(pathlib.Path.home().resolve().as_posix().rstrip("/")) + "/"
    out, i = prefix, 0
    while i < len(g):
        if g.startswith("**/", i):
            out, i = out + "(?:.*/)?", i + 3
        elif g.startswith("**", i):
            out, i = out + ".*", i + 2
        else:
            ch = g[i]
            out += {"*": "[^/]*", "?": "[^/]"}.get(ch, re.escape(ch))
            i += 1
    return re.compile(out, re.I if os.name == "nt" else 0)


def _abs_glob_match(abs_path, patterns, hg):
    home = hg.rule_path(str(pathlib.Path.home()), None)
    return hg.globs_match(patterns, [], abs_path, home)


def _resolve_target_path(raw_path, cwd, hg):
    """Return (rule_path_str, pathlib_Path, is_device_or_bad)."""
    if not isinstance(raw_path, str) or not raw_path.strip():
        return None, None, "empty path"
    val = raw_path.strip()
    if not pathlib.Path(os.path.expanduser(val)).is_absolute() and not cwd:
        # Check plain device prefix first
        if os.name == "nt" and hg.DEVICE.match(val) and not hg.plain(val):
            return None, None, "blocked device path"
        return None, None, "relative path without cwd"
    if os.name == "nt":
        m_dev = hg.DEVICE.match(val)
        if m_dev and not hg.plain(val):
            return None, None, "blocked device path"
    rp = hg.rule_path(val, cwd)
    stripped = _COMMON._strip_nt_ext(os.path.expanduser(hg.plain(val) or val))
    p = pathlib.Path(stripped)
    if not p.is_absolute():
        p = pathlib.Path(cwd) / p
    try:
        resolved = pathlib.Path(_COMMON._strip_nt_ext(p.resolve().as_posix()))
    except (OSError, RuntimeError, ValueError):
        resolved = p
    return rp, resolved, None


def _rel_under(child_path, parent_path):
    try:
        c = pathlib.Path(_COMMON._strip_nt_ext(child_path.resolve().as_posix()))
        p = pathlib.Path(_COMMON._strip_nt_ext(parent_path.resolve().as_posix()))
        if os.name == "nt":
            cp = c.as_posix().lower().rstrip("/")
            pp = p.as_posix().lower().rstrip("/")
            if cp == pp:
                return ""
            if cp.startswith(pp + "/"):
                return c.as_posix()[len(p.as_posix().rstrip("/")) + 1:]
            return None
        return c.relative_to(p).as_posix()
    except (OSError, ValueError, RuntimeError):
        return None


def _find_repo_for_target(target_path):
    """Find git checkout enclosing `target_path`, walking up past missing leaf files/dirs."""
    cur = target_path
    while not cur.exists() and cur.parent != cur:
        cur = cur.parent
    probe = cur if cur.is_dir() else cur.parent
    return _COMMON.find_repo(probe)


def _extract_mcp_info(tool, args):
    """Normalize `call_mcp_tool` or `mcp_*` / `mcp__*` into `(server, action, inner_args)`."""
    if tool == "call_mcp_tool":
        srv = str(args.get("ServerName") or args.get("server") or "").strip().lower()
        act = str(args.get("ToolName") or args.get("tool") or "").strip()
        inner = args.get("Arguments")
        if isinstance(inner, str):
            try:
                inner = json.loads(inner)
            except ValueError:
                inner = {}
        return srv, act.lower(), (inner if isinstance(inner, dict) else {})
    if tool.startswith("mcp__"):
        parts = tool[5:].split("__", 1)
        srv = parts[0].lower() if len(parts) == 2 else ""
        act = parts[-1]
        act_snake = re.sub(r"([a-z0-9])([A-Z])", r"\1_\2", act).lower()
        return srv, re.sub(r"[^a-z0-9]+", "_", act_snake).strip("_"), args
    if tool.startswith("mcp_"):
        body = tool[4:].lower()
        # Handle mcp_agy-fast_fast_quick_outline or mcp_files_trash_file
        for marker in ("_fast_", "__"):
            if marker in body:
                srv, act = body.split(marker, 1)
                return srv, act, args
        parts = body.split("_", 1)
        return (parts[0], parts[1], args) if len(parts) == 2 else ("", body, args)
    return None, None, args


def _mcp_is_readonly(act, prefixes, server="", cwd=None):
    """By its name, or because the Director read what it does and kept that it only looks (6.0.0 KI-404; base consent.py tool)."""
    if not act:
        return False
    if server:
        try:
            consent = _COMMON.load_base_tool("consent", here=HERE, prefix="_agy_sg_")
            if consent.tool_kind(str(cwd or os.getcwd()), f"mcp__{server}__{act}") == "查詢":
                return True
        except Exception:  # noqa: BLE001 - no record that can be read: the name decides
            pass
    tokens = [t for t in re.split(r"[^a-z0-9]+", act.lower()) if t]
    if not tokens:
        return False
    if act.lower() in prefixes:
        return True
    if any(t in MUTATING_MCP_VERBS for t in tokens):
        return False
    return tokens[0] in prefixes


def _extract_write_targets(tool, args, rules=None):
    """Extract target file paths from built-in write tools or `apply_edits` MCP calls."""
    targets = []
    if tool == "call_mcp_tool" or tool.startswith("mcp"):
        srv, act, inner = _extract_mcp_info(tool, args)
        if act == "apply_edits" or act.endswith("_apply_edits"):
            for item in inner.get("edits") or []:
                if isinstance(item, dict) and isinstance(item.get("path"), str):
                    targets.append(item["path"])
            return True, targets
        return False, targets
    if rules and tool not in (rules.get("write_tools") or []):
        return False, targets
    for k in ("Path", "TargetFile", "file_path", "path", "notebook_path", "AbsolutePath"):
        if k in args and args[k] is not None:
            targets.append(args[k])
    if not targets:
        return True, [None]
    return True, targets


def _shell_flavors(cmd_str, flavor):
    """`[(cmd, flavor)]`; a command with a backtick is judged as both bash and PowerShell (stricter wins).

    A backtick is command substitution in bash but an escape in PowerShell, and the shell that really runs
    the command is not always the one the OS suggests (Git Bash on Windows, pwsh on Linux)."""
    if isinstance(cmd_str, str) and "`" in cmd_str:
        other = "bash" if flavor == "powershell" else "powershell"
        return [(cmd_str, flavor), (cmd_str, other)]
    return [(cmd_str, flavor)]


def _extract_shell_commands(tool, args, rules):
    """Return `(is_shell, [(cmd_str, shell_flavor)])` supporting `run_command` and `run_checks`."""
    if tool in rules["shell_tools"]:
        for k in ("CommandLine", "command", "cmd"):
            if k in args:
                val = args[k]
                flavor = "powershell" if (tool == "PowerShell" or (tool == "run_command" and os.name == "nt")) else "bash"
                return True, _shell_flavors(_COMMON.command_text(val, flavor == "powershell")[0], flavor)  # KI-487
        return True, [("", "bash")]
    if tool == "call_mcp_tool" or tool.startswith("mcp"):
        _, act, inner = _extract_mcp_info(tool, args)
        if act == "run_checks" or act.endswith("_run_checks"):
            cmds = []
            for item in inner.get("commands") or []:
                line = _COMMON.command_text(item.get("command"), os.name == "nt")[0] if isinstance(item, dict) else ""
                if line:
                    cmds.extend(_shell_flavors(line, "powershell" if os.name == "nt" else "bash"))
            return True, cmds or [("", "bash")]
    return False, []


def _always_blocked_path(target_rp, resolved_p, rules, director_p, hg, rules_path=None):
    canonical_self = {hg.rule_path(str(pathlib.Path(__file__)), None)}
    if rules_path:
        canonical_self.add(hg.rule_path(str(rules_path), None))
    if target_rp in canonical_self:
        return f"protected hook/config path `{resolved_p.as_posix()}` cannot be modified"
    globs = list(rules.get("always_block_globs") or [])
    globs += [
        f"**/{HERE.name}/spec_gate_hook.py",
        f"**/{HERE.name}/GATE_RULES.json",
    ]
    if _abs_glob_match(target_rp, globs, hg):
        return f"protected hook/config path `{resolved_p.as_posix()}` cannot be modified"
    rel_dir = _rel_under(resolved_p, director_p)
    if rel_dir is not None and _rel_match(rel_dir, rules.get("always_block_director_rel") or []):
        return f"protected DIRECTOR path `{resolved_p.as_posix()}` (`{rel_dir}`) cannot be modified by agent tools"
    return None


CHAT_APPROVAL_PATH = (
    "ask the user in chat to confirm the spec in DIRECTOR/BRIEF.md (a normal reply or ask_question), copy the user's "
    "own words into 使用者確認原話 with the confirm time and set 狀態：LOCKED; before the next model call the "
    "PreInvocation hook finds those words in the chat record and approves by itself (SPEC_APPROVAL: APPROVED)"
)
SPEC_GATE_VALUE_FLAGS = ("--brief", "--snapshot-dir", "--transcript")
# agy_hook_bridge.py subcommands that never approve; `pre-invocation` (the approving hook) is the host's alone
BRIDGE_AGENT_SUBCOMMANDS = (["session-start"], ["post-tool"], ["stop-check"])
BLOCK_RULES = [
    {"id": "AG_SG_SELF_APPROVE",
     "purpose": "the spec is approved only from the user's own words in the chat: no agent tool runs "
                "`spec_gate.py approve`, `gate_check.py --snapshot` or the approving PreInvocation hook "
                "(`agy_hook_bridge.py pre-invocation`), in every state of BRIEF.md (5.0.0 KI-017)",
     "why_not_remind": "an agent that approves its own spec opens the gate for every product write; a reminder "
                       "does not stop that call, and the user would not see it happen",
     "exit": "the user confirms in chat; the PreInvocation hook approves (CHAT_APPROVAL_PATH)",
     "negatives": ["grep -n approve tools/spec_gate.py",
                   "python -B -I -X utf8 DIRECTOR/tools/spec_gate.py check --brief DIRECTOR/BRIEF.md",
                   "git log --oneline -- tools/spec_gate.py",
                   "cat DIRECTOR/brief-history/1-0123abcd.approval.json",
                   "python adapters/antigravity/agy_hook_bridge.py --help",
                   "python DIRECTOR/tools/gate_check.py --brief DIRECTOR/BRIEF.md --since HEAD~1",
                   "rg -n pre-invocation adapters/antigravity/agy_hook_bridge.py",
                   "Select-String -Pattern approve -Path DIRECTOR/tools/spec_gate.py",
                   "diff tools/spec_gate.py DIRECTOR/tools/spec_gate.py",
                   "python -m py_compile tools/spec_gate.py",
                   "python DIRECTOR/tools/spec_gate.py check --brief notes/approve.md",
                   "python adapters/antigravity/agy_hook_bridge.py stop-check --resume DIRECTOR/RESUME_STATE.md"]},
    {"id": "AG_SG_HOST_LOG",
     "purpose": "no agent tool writes the host's own logs (`~/.gemini/antigravity*/brain/*/.system_generated/**`), "
                "where the chat approval reads what the user typed (5.0.0 KI-017)",
     "why_not_remind": "one forged user line in that record would approve the spec without the user",
     "exit": "nothing to unblock: the host writes these logs; the agent's own brain files (task.md, scratch/) stay writable",
     "negatives": ["~/.gemini/antigravity/brain/0b54b600-d3fe-442a-8260-2b54fc61dc59/task.md",
                   "~/.gemini/antigravity/brain/0b54b600-d3fe-442a-8260-2b54fc61dc59/scratch/check.py",
                   "~/.gemini/antigravity/brain/0b54b600-d3fe-442a-8260-2b54fc61dc59/implementation_plan.md",
                   "~/.gemini/antigravity/scratch/system_generated_notes.md"]},
    {"id": "AG_SG_PRELOCK_OPTION",
     "purpose": "before BRIEF.md is LOCKED the commands let through as read-only (sort, tree, less, bat, file, rg, "
                "read-only git, the DIRECTOR/tools checks) stay read-only: an option that writes a file, starts another "
                "program or changes state is stopped in full and in every abbreviation the program expands "
                "(`sort --outp=F`, `git grep --open=sh`, `rg --hostname-bin=sh`, `gate_check.py --ou=src/x.md`, "
                "`delete_guard.py --trash`; 5.0.0 KI-057 / KI-058), and the same for `tree -R` (writes 00Tree.html in "
                "every folder) and a less start command that starts a shell, an editor or a log file (`less \"+|sh\"`, "
                "`less +v`; 5.0.0 KI-120)",
     "why_not_remind": "the call is allowed because it only reads; once it runs, the file is written or the program "
                       "has run, before the user approved the spec, and a reminder comes after the fact",
     "exit": "leave the option out (the result is printed), write the option's file under DIRECTOR/ or outside the "
             "repository, or run it after the user confirms the spec in chat (LOCKED)",
     "negatives": ["rg --pre-glob '*.gz' -n TODO src",
                   "rg -e --pre -n src",
                   "git grep -e foo --or -e bar",
                   "git grep -e --open-files-in-pager src",
                   "git log --oneline --output-indicator-new=+ -3",
                   "bat --paging=never README.md",
                   "file --mime-type README.md",
                   "sort -u -k2 notes.txt",
                   "python tools/delete_guard.py --trash-list",
                   "python tools/spec_gate.py check --snapshot-dir DIRECTOR/brief-history --brief DIRECTOR/BRIEF.md",
                   "python tools/spec_gate.py check --snapshot DIRECTOR/brief-history --brief DIRECTOR/BRIEF.md",
                   "python tools/gate_check.py --report-skeleton WO-7 --out DIRECTOR/TASK_REPORT_WO-7.md",
                   "python tools/doctor.py --rules-load",
                   "python tools/pack_check.py check DIRECTOR/reviews/pack1",
                   "tree -r -L 2",
                   "less +G README.md",
                   "less '+/a|b' README.md",
                   "more +/TODO README.md"]},
]


def _positionals(after, value_flags=()):
    """The non-option words after a script (an option of value_flags, or an argparse abbreviation of one, skips its
    value), lower case."""
    out, i = [], 0
    while i < len(after):
        word = after[i]
        if word.startswith("--") and "=" not in word and len(word) > 2 and any(f.startswith(word) for f in value_flags):
            i += 2
            continue
        if word.startswith("-") and len(word) > 1:
            i += 1
            continue
        out.append(word.lower())
        i += 1
    return out


PY_LAUNCHER = re.compile(r"(?:python[\d.]*w?|py|pypy[\d.]*|uv|uvx|pipx|poetry|pdm|hatch|rye|pixi|conda|mamba|"
                         r"micromamba|coverage|ipython\d*)")


def _launched_script(words, hg):
    """(script, words after it) when this command runs a Python script: the script itself (`./spec_gate.py`) or the
    first `*.py` word / `-m module` after a Python launcher (python, py, uv run, ...); else None. `-c` code is not a
    script (arbitrary code is the variant-wide gap, see README)."""
    first = hg.command_name(words[0])
    if first.endswith(".py"):
        return first, words[1:]
    if not PY_LAUNCHER.fullmatch(first):
        return None
    for k in range(1, len(words)):
        if words[k] == "-c":
            return None
        if words[k - 1] == "-m":
            return words[k].rsplit(".", 1)[-1].lower() + ".py", words[k + 1:]
        if hg.command_name(words[k]).endswith(".py"):
            return hg.command_name(words[k]), words[k + 1:]
    return None


def _approval_run(name, rest, hg):
    """Why this simple command runs a spec approval step itself (BLOCK_RULES AG_SG_SELF_APPROVE), else None. Commands
    that only read, search, compare or list a file (cat, grep, rg, Select-String, git, diff ...) never run it."""
    if name in READONLY_SHELL_CMDS or name == "git":
        return None
    words = [name] + list(rest)
    approve = "an agent may not run spec_gate.py approve (only `spec_gate.py check`): " + CHAT_APPROVAL_PATH
    bridge = ("agy_hook_bridge.py pre-invocation is the host's PreInvocation hook (it approves the spec); an agent runs "
              "the bridge only as session-start / post-tool / stop-check: " + CHAT_APPROVAL_PATH)
    run = _launched_script(words, hg)
    if run:  # the script this command starts: only its known safe actions pass ($A, xargs-fed or missing ones do not)
        script, after = run
        helps = any(w.lower() in ("-h", "--help") for w in after)
        if script == "spec_gate.py" and not helps and _positionals(after, SPEC_GATE_VALUE_FLAGS)[:1] != ["check"]:
            return approve
        if script == "agy_hook_bridge.py" and not helps and _positionals(after)[:1] not in BRIDGE_AGENT_SUBCOMMANDS:
            return bridge
    for k, word in enumerate(words):  # any other way of starting them (timeout 60 python ..., start ...)
        script = hg.command_name(word)
        if k > 0 and words[k - 1] == "-m":
            script = word.rsplit(".", 1)[-1].lower() + ".py"
        after = words[k + 1:]
        if script == "spec_gate.py" and "approve" in _positionals(after, SPEC_GATE_VALUE_FLAGS):
            return approve
        if script == "gate_check.py" and any(
                w.split("=", 1)[0].lower().startswith("--sn") and "--snapshot".startswith(w.split("=", 1)[0].lower())
                for w in after):
            return "gate_check.py --snapshot writes the approval snapshot and cannot be run by an agent tool; " + CHAT_APPROVAL_PATH
        if script == "agy_hook_bridge.py" and "pre-invocation" in _positionals(after):
            return bridge
    return None


def false_block_probe(rule_id, negative):
    """True when the check RULE_ID would stop NEGATIVE (a shell line / a path to write). For the selftest."""
    tools_p = _COMMON.find_base_tools(HERE)
    hg = _COMMON._load_module(tools_p / "hook_guard.py", "_agy_sg_probe_hg_")
    rules = _load_rules(HERE / "GATE_RULES.json")
    director_p = pathlib.Path.cwd() / "DIRECTOR"
    if rule_id == "AG_SG_SELF_APPROVE":
        return _shell_always_blocked(negative, "bash", rules, director_p, str(pathlib.Path.cwd()), hg) is not None
    if rule_id == "AG_SG_HOST_LOG":
        rp, res_p, err = _resolve_target_path(negative, str(pathlib.Path.cwd()), hg)
        return err is not None or _always_blocked_path(rp, res_p, rules, director_p, hg) is not None
    if rule_id == "AG_SG_PRELOCK_OPTION":  # the option checks only, run from the folder that holds tools/
        root = tools_p.resolve().parent
        return _prelock_option_problem(negative, "bash", rules, root / "DIRECTOR", tools_p, str(root), hg) is not None
    raise KeyError(rule_id)


def _prelock_option_problem(cmd_str, flavor, rules, director_p, tools_p, cwd, hg):
    """Only the AG_SG_PRELOCK_OPTION part of the pre-LOCK shell check: an option or action word that makes a command
    of the read-only list write a file, start a program or change state. The rest of the pre-LOCK check (writes,
    redirects, unknown programs) is R6 itself, not this rule."""
    if not cmd_str or not cmd_str.strip():
        return None
    for name, rest, _env_prob in _iter_prebrief_commands(cmd_str, flavor, hg):
        if name is None:
            continue
        if name == "git":
            prob = _git_option_problem(rest, hg)
        elif name in READONLY_PYTHON_BASES:
            prob = _readonly_python_problem(rest, cwd, director_p, tools_p, rules, hg, cmd_str)
            prob = None if prob == READONLY_PY_GENERIC else prob
        elif name in READONLY_SHELL_CMDS:
            prob = _readonly_cmd_flag_problem(name, rest)
        else:
            prob = None
        if prob:
            return prob
    return None


APPROVES = re.compile(r"spec_gate\.py[\"'\s,\]]{1,8}approve\b", re.I)
INTERPRETERS = {"python", "python3", "py", "pythonw", "bash", "sh", "zsh", "pwsh", "powershell", "cmd", "node", "perl", "ruby"}


def _shell_always_blocked(cmd_str, flavor, rules, director_p, cwd, hg):
    """Block self-approval (BLOCK_RULES AG_SG_SELF_APPROVE) and writes to protected hook/tool/host-log files."""
    if not cmd_str or not cmd_str.strip():
        return "empty shell command"
    cmd_clean = hg.strip_heredocs(cmd_str) if flavor == "bash" else cmd_str
    simple = list(hg.simple_commands(hg.FD_DUP.sub(" ", cmd_clean), flavor))
    for name, rest in simple:
        why = _approval_run(name, rest, hg)
        if why:
            return why
    if APPROVES.search(cmd_str) and any(n in INTERPRETERS for n, _ in simple) and APPROVES.search(hg.not_text(cmd_str, flavor)):
        return "code in this line runs spec_gate.py approve: " + CHAT_APPROVAL_PATH  # 6.0.0 KI-417: a here-document or -c that is run

    targets = hg.redirect_targets(cmd_clean, flavor)
    prot_names = {"spec_gate_hook.py", "gate_rules.json", "seatbelt_hook.py", "hooks.json", "plugins.json"}
    if hg.self_write(simple, prot_names, targets):
        return "shell write to protected hook/gate configuration is forbidden"
    home = hg.rule_path(str(pathlib.Path.home()), None)
    globs = list(rules.get("always_block_globs") or [])
    dir_abs = director_p.resolve().as_posix().rstrip("/")
    for rel in rules.get("always_block_director_rel") or []:
        globs.append(f"{dir_abs}/{rel.lstrip('/')}")
    if hg.shell_write_match({"globs": globs, "except": []}, simple, targets, cwd, home, cmd_clean):
        return "shell write to protected DIRECTOR tools/adapters/brief-history/hook files is forbidden"
    return None


# 5.1.0 KI-311: what a PowerShell script block may hold and still only read: variables and their properties (no method
# call), comparisons, plain strings, numbers, arithmetic, [math] / [datetime] and the like, (Get-Date).AddDays(...).
READ_WORD = "DW_READ_BLOCK"
READ_TOKEN = (r"""(?:[ \t]|'[^']*'|"[^"$`]*"|\$\w+(?:\.\w+)*(?![\w.(:\[])|\(Get-Date\)(?:\.\w+\(?)?"""
              r"|\[(?:math|int|long|double|string|datetime|bool)\](?:::\w+\(?)?|(?<![\w.])\d+(?:\.\d+)?(?:[kmgtp]b)?(?!\w)"
              r"|-(?:[ic]?(?:eq|ne|gt|ge|lt|le|like|notlike|match|notmatch|contains|notcontains|in|notin|replace|split)"
              r"|and|or|not|xor|is|isnot|as|f|join)(?!\w)|[!()+*/,-])")
READ_BLOCK = r"\{" + READ_TOKEN + r"+\}"
READ_BLOCKS = re.compile(rf"@\{{\s*(?:\w+\s*=\s*(?:'[^']*'|\"[^\"$`]*\"|\w+|{READ_BLOCK})\s*(?:;\s*|(?=\}})))+\}}|{READ_BLOCK}", re.I)


# 6.0.0: calls that only read or only cut a text, inside such a block: they count as one variable. No .Replace( here: on a
# file it writes. Only for a block whose quoted texts are first emptied, so nothing between two texts can hide in one.
BLOCK_READS = re.compile(
    r"@?\((?:Get-Location|gl|pwd|Get-Date|(?:Get-FileHash|Get-Item|Get-ChildItem|gci|Get-Content|gc)"
    r"(?:\s+(?:-(?:LiteralPath|Path|Algorithm|ErrorAction|Force|File|Directory|Recurse|Raw|TotalCount)\b|\$\w+(?:\.\w+)*|\w+|'s'))+)\)"
    r"|\$\w+(?:\.\w+)*\.(?:Substring|ToString|Trim|TrimStart|TrimEnd|PadLeft|PadRight|ToLower|ToUpper|StartsWith|EndsWith|IndexOf|Split)"
    r"\((?:[ ,+*/-]|\$\w+(?:\.\w+)*(?![\w.(:\[])|\d+|'s')*\)", re.I)


def reads_only(command, start):
    """Where the script block that begins at START ends, when it only prints what it reads; None when that is not certain."""
    end, bare = start, []
    while end < len(command):
        c = command[end]
        if c in "'\"":
            close = command.find(c, end + 1)
            if close < 0 or c == '"' and "$" in command[end:close]:
                return None
            bare.append("'s'")
            end = close
        else:
            if c == "{" and end > start:
                return None
            bare.append(c)
            if c == "}":
                break
        end += 1
    else:
        return None
    text, before = "".join(bare), None
    while text != before:
        before, text = text, BLOCK_READS.sub("$r", text)
    return end + 1 if re.fullmatch(READ_BLOCK, text, re.I) else None


def read_blocks(command):
    """5.1.0 KI-311: the PowerShell line with every script block that only reads ({ $_.Length -gt 5 }, and the calculated
    column @{n='MB';e={$_.Length/1MB}}) as one word, so a filter does not look like a command named $_.Length. A block
    with anything else in it (a command, a method call, an assignment, | ; &) stays and is judged part by part. A line
    this cannot follow for certain (comments, here-strings, backticks, curly quotes) comes back as it was.
    The same function is in the cld and agy spec gates."""
    if "{" not in command or re.search("[`\u2018-\u201f#]|@['\"]|\\$'|--%|\\\\[\"{}]", command):
        return command
    out, quote, i = [], None, 0
    while i < len(command):
        c = command[i]
        if quote:
            quote = None if c == quote else quote
        elif c in "'\"":
            quote = c
        elif c in "@{" and command[i - 1:i] not in ("$", "@"):
            hit = READ_BLOCKS.match(command, i)
            end = hit.end() if hit else reads_only(command, i) if c == "{" else None
            if end:
                out.append(READ_WORD)
                i = end
                continue
        out.append(c)
        i += 1
    return "".join(out)


LOOP_WORD = re.compile(r"(?!-)[\w./*?~+@%,:=\[\]-]+")
LOOP_CAREFUL = ("find", "sort", "rg", "tree", "date", "git", "less", "more", "bat", "xxd", "sed", "unzip", "py")


def unloop(parts):
    """6.0.0: `for f in a.md *.csv; do echo $f; cat $f; done` as the commands it runs, so a loop that only reads runs like its
    lines. Stays whole (and waits) when a value is no plain name, or the variable reaches an option, a program that can also
    write, or the place of a program name."""
    parts, names, out, ends = list(parts), [], [], 0
    if not any(w[:1] == ["for"] for w in parts):
        return parts
    for words in parts:
        if words[:1] == ["for"]:
            if len(words) < 4 or words[2] != "in" or not re.fullmatch(r"[A-Za-z_]\w*", words[1]) or not all(
                    LOOP_WORD.fullmatch(w) for w in words[3:]):
                return parts
            names.append(words[1])
            continue
        if words == ["done"]:
            ends += 1
            continue
        words = words[1:] if words[:1] == ["do"] else words
        if words:
            out.append(words)
    used = re.compile(r"\$\{?(?:" + "|".join(names) + r")\b")
    for words in out:
        name = re.split(r"[\\/]", words[0])[-1].lower()
        if used.search(words[0]) or any(used.search(w) and (w.startswith("-") or name in LOOP_CAREFUL or name.startswith("python"))
                                        for w in words[1:]):
            return parts
    return out if ends == len(names) else parts


def _iter_prebrief_commands(cmd_str, flavor, hg, depth=0):
    """Yield `(name, rest, problem)` using raw `hg.parse` before env stripping."""
    cmd_clean = hg.strip_heredocs(cmd_str) if flavor == "bash" else cmd_str
    for t in hg.redirect_targets(cmd_clean, flavor):
        if t.lower() not in SAFE_REDIRECT_TARGETS:
            yield None, None, f"shell output redirect `{t or '>'}` blocked before BRIEF.md passes spec_gate"
            return
    line = hg.FD_DUP.sub(" ", cmd_clean)
    parts = hg.parse(read_blocks(line) if flavor == "powershell" else line, flavor)
    for raw_words in unloop(parts) if flavor == "bash" else parts:
        words = list(raw_words)
        while words:
            if re.fullmatch(r"\w+=.*", words[0]):
                yield None, None, f"inline environment override `{words[0]}` is blocked before BRIEF.md passes spec_gate"
                return
            cname = hg.command_name(words[0])
            if cname == "env":
                idx = 1
                while idx < len(words) and words[idx] in ("-i", "--ignore-environment"):
                    idx += 1
                if idx >= len(words) or words[idx].startswith("-") or re.fullmatch(r"\w+=.*", words[idx]):
                    yield None, None, "`env` with variables/flags other than `-i` is blocked before BRIEF.md passes spec_gate"
                    return
                words = words[idx:]
                continue
            rest = words[1:]
            yield cname, rest, None
            inner = hg.string_run(cname, rest)
            if inner:
                if depth >= 8:
                    yield None, None, "nested shell wrapper depth limit exceeded before BRIEF.md passes spec_gate"
                    return
                yield from _iter_prebrief_commands(inner[0], inner[1], hg, depth + 1)
            break


def _long_hit(tok, longs, exact=()):
    """The option of `longs` (lower case, each starting with --) that the word `tok` names, in full or by an
    abbreviation, else None (5.0.0 KI-057, AR-037). GNU getopt_long, git parse-options, argparse and less take any
    unambiguous prefix of a long option (`--outp=F` is `--output=F`); a prefix that is ambiguous or unknown to the
    program only makes it stop with an error, so matching it as well never blocks a command that works. `exact`:
    the program's own options that are themselves a prefix of one in `longs` (an exact name always wins)."""
    name = str(tok).split("=", 1)[0].lower()
    if len(name) < 3 or not name.startswith("--") or name in exact:
        return None
    return next((full for full in longs if full.startswith(name)), None)


def _git_option_problem(rest, hg):
    """Why an option makes a git call write a file, start a program or set config (`--output`, `-c`, `grep -O`,
    `grep --open=sh`, every abbreviation included: KI-057 / KI-058), else None. BLOCK_RULES AG_SG_PRELOCK_OPTION."""
    i = 0
    while i < len(rest) and rest[i].startswith("-"):
        tok = rest[i]
        if tok == "-c" and i + 1 < len(rest) and GIT_SHOWS.fullmatch(rest[i + 1]):
            i += 2
            continue
        if (
            tok in ("-o", "-p", "-c")  # case matters: -C <dir> and -P (--no-pager) are safe
            or tok.startswith("-c")
            or _long_hit(tok, GIT_TOP_BLOCK_LONG)  # git's own options take no abbreviation; matching them costs nothing
        ):
            return f"git option `{tok}` sets config, writes a file or starts another program; blocked before BRIEF.md passes spec_gate"
        if tok in ("-C", "--git-dir", "--work-tree", "--namespace") and i + 1 < len(rest):
            i += 1  # the value may start with "-"
        i += 1
    sub, args = hg.git_split(rest)
    k = 0
    while k < len(args):
        a = args[k]
        if a == "--":
            break  # paths from here on (parse-options stops at --)
        if sub == "grep" and a in ("-e", "-f"):
            k += 2  # the pattern / pattern file, which may start with "-" (`git grep -e --open`)
            continue
        full = _long_hit(a, GIT_ARG_BLOCK_LONG)  # KI-058: `git grep --open=sh` runs sh (checked with git 2.55)
        if (
            full
            or (sub == "grep" and (a == "-O" or (a.startswith("-") and not a.startswith("--") and "O" in a[1:])))
            or (sub == "fsck" and _long_hit(a, ("--lost-found",)))
        ):
            note = f" (= `{full}`)" if full and a.split("=", 1)[0].lower() != full else ""
            return (f"git {sub} option `{a}`{note} writes a file or starts another program; blocked before BRIEF.md "
                    f"passes spec_gate")
        k += 1
    return None


PRINTS = re.compile(r"(?:(?:\d+|\$)(?:,(?:\d+|\$))?p)(?:;(?:\d+|\$)(?:,(?:\d+|\$))?p)*")  # sed -n '1,90p'


def only_shows(name, rest):
    """6.0.0: a program that can also write or run something, in a form that only shows: python --version, sed -n 'A,Bp' FILE,
    xxd [-l N] FILE (a second name would be the file it writes), unzip -l FILE."""
    options = [w for w in rest if w.startswith(("-", "/")) and w != "-"]
    if name in READONLY_PYTHON_BASES:
        return rest in (["--version"], ["-V"])
    if name == "sed":
        return len(rest) > 1 and rest[0] == "-n" and bool(PRINTS.fullmatch(rest[1])) and not any(w.startswith("-") for w in rest[2:])
    if name == "xxd":
        names = [w for k, w in enumerate(rest) if not w.startswith("-") and not (k and re.fullmatch(r"-[lscgno]", rest[k - 1]))]
        return len(names) < 2 and all(re.fullmatch(r"-(?:[lscgno]\d*|[abpuieE])", w) for w in options)
    return name == "unzip" and bool(options) and all(LISTS_ZIP.fullmatch(w) for w in options)


def _is_git_readonly(rest, hg):
    """True when a git command only reads (KI-016). Meaning comes from base `hook_guard.git_change`."""
    if _git_option_problem(rest, hg):
        return False
    sub, args = hg.git_split(rest)
    if sub == "ls-remote":  # 6.0.0: a remote by its name; an address or --upload-pack can start a program
        return all(a in REMOTE_LOOK or re.fullmatch(r"\w[\w./-]*", a) for a in args)
    if sub == "hash-object":  # 6.0.0: without -w it only counts
        return all(not a.startswith("-") or a in ("--", "--no-filters", "--stdin") for a in args)
    if sub == "branch":
        args = [b for a in args for b in (["-" + x for x in a[1:]] if re.fullmatch(r"-[arv]{2,}", a) else [a])]
    if not sub or sub in GIT_PRELOCK_BLOCK:
        return False
    if sub not in KNOWN_GIT_READ and sub not in hg.GIT_CHANGES:
        return False  # alias or external git-<name>: may run anything
    return not hg.git_change(sub, args)


def _resolve_script_path(token, cwd):
    p = pathlib.Path(os.path.expanduser(token))
    if not p.is_absolute():
        p = pathlib.Path(cwd) / p if cwd else pathlib.Path.cwd() / p
    try:
        return pathlib.Path(_COMMON._strip_nt_ext(p.resolve().as_posix()))
    except (OSError, RuntimeError, ValueError):
        return p


_SCRIPT_CLI_CACHE = {}


def _script_cli(script_p):
    """(options, subcommands) of a DIRECTOR/tools script, read from its source without running it (5.0.0 KI-057).
    options: {"--name": words it takes (0, 1, "?" or "+")} over every argparse parser and subparser; subcommands:
    the names of its subparsers (aliases included) and the choices of its positional arguments. ({}, set()) when
    the source cannot be read."""
    try:
        st = script_p.stat()
        key = (os.path.normcase(script_p.as_posix()), st.st_mtime_ns, st.st_size)
    except OSError:
        return {}, set()
    if key in _SCRIPT_CLI_CACHE:
        return _SCRIPT_CLI_CACHE[key]
    opts, subs = {}, set()
    try:
        tree = ast.parse(script_p.read_text(encoding="utf-8"))
    except (OSError, SyntaxError, ValueError, UnicodeDecodeError):
        tree = None

    def text(node):
        return node.value if isinstance(node, ast.Constant) and isinstance(node.value, str) else None

    def texts(node):
        return [t for t in (text(e) for e in node.elts) if t] if isinstance(node, (ast.List, ast.Tuple)) else []

    loop_names = {}  # `for name in ("register", ...): sub.add_parser(name)`
    for node in ast.walk(tree) if tree is not None else ():
        if isinstance(node, ast.For) and isinstance(node.target, ast.Name) and texts(node.iter):
            loop_names.setdefault(node.target.id, []).extend(texts(node.iter))
    for node in ast.walk(tree) if tree is not None else ():
        if not (isinstance(node, ast.Call) and isinstance(node.func, ast.Attribute)):
            continue
        kw = {k.arg: k.value for k in node.keywords if k.arg}
        if node.func.attr == "add_parser":
            first = node.args[0] if node.args else None
            names = [text(first)] if first is not None else []
            if isinstance(first, ast.Name):
                names += loop_names.get(first.id, [])
            names += texts(kw.get("aliases"))
            subs.update(n.lower() for n in names if n)
            continue
        if node.func.attr != "add_argument":
            continue
        names = [text(a) for a in node.args]
        longs = [n.lower() for n in names if n and n.startswith("--")]
        shorts = [n for n in names if n and len(n) == 2 and n[0] == "-" and n[1] != "-"]
        if not longs and not shorts:
            if names and names[0] and not names[0].startswith("-"):
                subs.update(c.lower() for c in texts(kw.get("choices")))
            continue
        action, nargs = kw.get("action"), kw.get("nargs")
        act = text(action) if action is not None else None
        if isinstance(action, ast.Attribute):
            act = action.attr
        nv = nargs.value if isinstance(nargs, ast.Constant) else None
        if act in ("store_true", "store_false", "store_const", "append_const", "count", "help", "version") or nv == 0:
            n = 0
        elif act == "BooleanOptionalAction":
            n = 0
            longs += ["--no-" + x[2:] for x in longs]
        elif nv == "?":
            n = "?"
        elif nargs is not None and nv != 1:
            n = "+"  # "*", "+", a count above 1 or argparse.REMAINDER: every following non-option word
        else:
            n = 1
        canon = longs[0] if longs else shorts[0]
        for name in longs:
            opts[name] = n if name not in opts or opts[name] == n else "*"  # "*": parsers disagree, read greedily
        for name in shorts:  # "-o" -> its long name, so that `-o FILE` is read like `--out FILE`
            opts[name] = (canon, n)
    _SCRIPT_CLI_CACHE[key] = (opts, subs)
    return opts, subs


def _script_output_problem(label, raw, cwd, director_p, rules, hg):
    """Why the file `raw` that a DIRECTOR/tools check writes (label: `script --out`) waits for LOCK, else None. A
    DIRECTOR file (not its config or protected folders) and a file outside every git repository are fine."""
    rp, res_p, err = _resolve_target_path(raw, cwd, hg)
    if err:
        return f"`{label} {raw}` writes a file that cannot be checked ({err})"
    blk = _always_blocked_path(rp, res_p, rules, director_p, hg)
    if blk:
        return f"`{label}`: {blk}"
    rel_dir = _rel_under(res_p, director_p)
    if rel_dir is not None:
        if _rel_match(rel_dir, rules.get("director_config_rel") or []):
            return f"`{label}` would overwrite the DIRECTOR config `{rel_dir}`"
        return None
    repo = _find_repo_for_target(res_p)
    if repo is None:
        return None
    rel_repo = _rel_under(res_p, repo.root)
    if rel_repo is not None and _rel_match(rel_repo, rules.get("repo_root_allow") or []):
        return None
    return (f"`{label}` writes the repository file `{res_p.as_posix()}`, which waits until BRIEF.md is LOCKED "
            f"(write it under DIRECTOR/ or outside the repository, or leave the option out to print it)")


def _readonly_script_problem(script_p, script_args, req_subs, cwd, director_p, rules, hg, only=None):
    """Why this call of an allow-listed DIRECTOR/tools check does more than read, else None. Options are read the
    way argparse reads them (abbreviations included, KI-057); the action word is checked so that no reading of the
    options can make a changing subcommand (`approve`, `append`, `build` ...) pass as an allowed one. only: the options
    this action may have (each takes one value), where the script has others that do more (rule_hints.py approve --state-dir)."""
    opts, subs = _script_cli(script_p)
    name_s = script_p.name
    own = READONLY_SCRIPT_OWN_CONFIG.get(name_s)
    denied = READONLY_SCRIPT_DENY_OPTIONS + (own or ()) + READONLY_SCRIPT_HIDDEN.get(name_s, ())
    watched = denied + READONLY_SCRIPT_OUTPUT_OPTIONS
    raw_pos, words, outs, j = [], [], {}, 0
    config = bool(cwd) and _same_path(director_p.parent, pathlib.Path(cwd))  # the host may give the folder by its short name (RUNNER~1)
    while j < len(script_args):
        tok = script_args[j]
        if tok == "--":
            raw_pos += script_args[j + 1:]
            words += [w.lower() for w in script_args[j + 1:]]
            break
        full, n, value, eq = None, 0, "", False
        if tok.startswith("--") and len(tok) > 2:
            name, eq_s, value = tok.partition("=")
            name, eq = name.lower(), bool(eq_s)
            cands = [o for o in opts if o.startswith("--") and o.startswith(name)]
            full = name if name in opts else cands[0] if len(cands) == 1 else name if name in watched else None
            if full is None and _long_hit(name, watched):
                return (f"`{name_s} {tok}` may stand for an option that changes files; write the option name in "
                        f"full (an unknown or ambiguous abbreviation only makes the script stop)")
            n = opts.get(full, 0) if full else 0
            if only is not None and name in only:
                full, n = name, 1  # written in a loop in the script, so not found there: each of these takes one value
        elif tok.startswith("-") and len(tok) > 1:
            short = opts.get(tok[:2])
            if isinstance(short, tuple):
                full, n = short
                value, eq = tok[2:], len(tok) > 2  # `-oFILE` names the file in the same word
        else:
            raw_pos.append(tok)
            words.append(tok.lower())
            j += 1
            continue
        if only is not None and full not in only:
            return f"`{name_s} {' '.join(req_subs)}` runs before BRIEF.md is LOCKED only with {', '.join(only)}"
        if full in denied:
            return f"`{name_s} {full}` changes files (it is not a read-only check) and waits until BRIEF.md is LOCKED"
        taken = []
        if not eq:
            if n == 1 and j + 1 < len(script_args):
                taken = [script_args[j + 1]]
            elif n in ("?", "+", "*"):
                while j + 1 + len(taken) < len(script_args) and not script_args[j + 1 + len(taken)].startswith("-"):
                    taken.append(script_args[j + 1 + len(taken)])
                    if n == "?":
                        break
        if n == "*":
            words += [w.lower() for w in taken]  # the parsers disagree on this option: its words may be an action
        if own is not None and full == "--config":
            config = [_resolve_target_path(v, cwd, hg)[1] for v in ([value] if eq else taken)] == [(director_p / "director_work.json").resolve()]
        if full == "--reader" and any(re.search(r"[\\/:.]", v) and _resolve_target_path(v, cwd, hg)[1].parent not in
                                      (script_p.parent.resolve(), pathlib.Path(__file__).resolve().parent, (director_p / "adapters" / "antigravity").resolve())
                                      for v in ([value] if eq else taken)):
            return f"`{name_s} --reader` runs that file: before BRIEF.md is LOCKED only a reader of DIRECTOR/adapters/antigravity or DIRECTOR/tools"
        if full in READONLY_SCRIPT_OUTPUT_OPTIONS:
            for target in ([value] if eq else taken):
                outs.setdefault(full, []).append(target)
                prob = _script_output_problem(f"{name_s} {full}", target, cwd, director_p, rules, hg)
                if prob:
                    return prob
        j += 1 + len(taken)
    pos = [w.lower() for w in raw_pos]
    if len(script_args) == 1 and script_args[0] in ("-h", "--help"):
        return None  # argparse prints the help and stops
    if own is not None and not config:
        return (f"`{name_s}` acts by the project's config: run it in `{director_p.parent.as_posix()}` or with "
                f"--config {(director_p / 'director_work.json').as_posix()}")
    implied = READONLY_SCRIPT_SUB_OUTPUT.get((name_s, pos[0])) if pos else None
    if implied and not outs.get(implied[0]) and len(pos) > implied[1]:
        target = str(pathlib.PurePath(raw_pos[implied[1]]) / implied[2])
        prob = _script_output_problem(f"{name_s} {pos[0]}", target, cwd, director_p, rules, hg)
        if prob:
            return prob
    if not req_subs:
        return None
    changing = sorted((subs | READONLY_SCRIPT_CHANGE_WORDS) - set(req_subs))
    bad = [w for w in words if w in changing]
    if bad:
        return f"`{name_s} {bad[0]}` changes files; before BRIEF.md is LOCKED only {', '.join(req_subs)} may run"
    if not pos or pos[0] not in req_subs:
        return f"`{name_s}` runs only as {', '.join(req_subs)} before BRIEF.md passes spec_gate"
    return None


# KI-536: the text both shells take as text: a string with no $ or ` in it (Bash with its \" escapes, PowerShell without).
QUOTED_BASH = re.compile(r"""\\.|"(?:[^"\\`$]|\\.)*"|'[^']*'""")
QUOTED_PS = re.compile(r"""\"[^"`$]*"|'[^']*'""")
MORE_ON_THE_LINE = re.compile("[\\r\\n;&|<>(){}$`\u2018-\u201e]")
PLAIN_PYTHON_FLAGS = {"-I", "-B", "-E", "-s", "-S", "-u", "-X", "utf8", "-Xutf8"}


def _alone_on_line(line, rest):
    """KI-536: is this python call all there is on the line? Nothing that Bash or PowerShell could read as another command, a pipe, a
    redirect, a variable or a bracket (in PowerShell `x (Remove-Item y)` runs what is in it), no `X=1` or `env` before it and no
    option of Python's own but the plain ones. A leading PowerShell `& ` is how a quoted program is started."""
    if not isinstance(line, str):
        return False
    line = re.sub(r"^\s*(?:&\s+(?=[\"']))?", "", line).rstrip()
    if any(MORE_ON_THE_LINE.search(text.sub("_", line)) for text in (QUOTED_BASH, QUOTED_PS)):
        return False
    first = re.match(r"\"[^\"]*\"|'[^']*'|\S+", line)
    program = re.split(r"[\\/]", first.group().strip("\"'"))[-1].lower() if first else ""
    script = next((i for i, w in enumerate(rest) if w.lower().endswith(".py")), len(rest))
    return program.removesuffix(".exe") in READONLY_PYTHON_BASES and set(rest[:script]) <= PLAIN_PYTHON_FLAGS


def _is_readonly_python_call(rest, cwd, director_p, tools_p, rules, hg=None):
    """True when `python SCRIPT ...` only runs an allow-listed DIRECTOR/tools check (see _readonly_python_problem)."""
    return _readonly_python_problem(rest, cwd, director_p, tools_p, rules, hg) is None


READONLY_PY_GENERIC = "Python execution outside read-only DIRECTOR/tools checks blocked before BRIEF.md passes spec_gate"


def _readonly_python_problem(rest, cwd, director_p, tools_p, rules, hg, line=None):
    """Why `python ...` is more than an allow-listed DIRECTOR/tools check before LOCK, else None: READONLY_PY_GENERIC
    when it is not such a check at all, the option / action word otherwise (_readonly_script_problem). line: the whole
    shell line as it was given, for the actions that run only alone on it (KI-536)."""
    generic = READONLY_PY_GENERIC
    i = 0
    while i < len(rest) and rest[i].startswith("-"):
        tok = rest[i]
        if tok in ("-c", "-m") or tok.startswith("-c") or tok.startswith("-m"):
            return generic
        if tok == "-X":
            i += 2
            continue
        i += 1
    if i >= len(rest):
        return generic
    script_tok = rest[i]
    script_p = _resolve_script_path(script_tok, cwd)
    script_args = rest[i + 1:]
    allowed_roots = [
        tools_p.resolve(),
        (director_p / "adapters" / "antigravity").resolve(),
        HERE.resolve(),
        _COMMON.find_base_tools(HERE).resolve(),
    ]
    in_allowed_root = any(_rel_under(script_p, root) is not None for root in allowed_roots)
    if not in_allowed_root or not script_p.is_file():
        return generic
    if (script_p.name, script_args) == ("safe_hook_guard.py", ["--restore"]):  # 6.2.0 (KI-682): DW tells to run it; it puts back a kept guard that was proved to work
        return None if _alone_on_line(line, rest) else "`safe_hook_guard.py --restore` runs before BRIEF.md is LOCKED, but only alone on its line; run it by itself"
    allowed_map = rules.get("readonly_dw_scripts") or {}
    if script_p.name not in allowed_map:
        return generic
    if hg is None:
        hg = _COMMON._load_module(_COMMON.find_base_tools(HERE) / "hook_guard.py", "_agy_sg_ro_hg_")
    entry = allowed_map[script_p.name]
    ask = lambda words, only=None: _readonly_script_problem(script_p, script_args, [s.lower() for s in words], cwd, director_p, rules, hg, only)  # noqa: E731
    if not isinstance(entry, dict):
        return ask(entry)
    problem = ask(entry["any"]) if entry.get("any") else generic
    if problem and entry.get("alone") and ask(entry["alone"], entry.get("only")) is None:
        return None if _alone_on_line(line, rest) else (
            f"`{script_p.name} {'|'.join(entry['alone'])}` changes nothing of the work and runs before BRIEF.md is LOCKED, but only alone on its line: "
            "no other command, pipe, redirect, variable or bracket; run it by itself")
    return problem


PS_SCRIPTBLOCK_CMDS = {
    "where", "where-object", "select", "select-object",
    "sort", "sort-object", "format-table", "ft", "format-list", "fl",
    "measure-object", "get-childitem", "gci",
}


# 5.0.0 KI-120 (3.0.0 re-review P2-7): `less +CMD` (and `++CMD`) types CMD when the file opens. `!` and `|` start a
# shell, `v` an editor, `s` saves to a file, `-o` / `-O` set a log file. What follows `/`, `?` or `&` is search text
# (`less "+/a|b" f` only searches), and `+G`, `+F`, `+100`, `+g` only move.
LESS_START_DANGER_RE = re.compile(r"[!|vs]|-[oO]")


def _less_start_command_problem(tok):
    """True when a `+` start command of less / more runs a program or writes a file before the spec is LOCKED."""
    if not tok.startswith("+"):
        return False
    head = re.match(r"[^/?&]*", tok.lstrip("+")).group(0)
    return bool(LESS_START_DANGER_RE.search(head))


def _readonly_cmd_flag_problem(name, rest):
    """Reject file-writing or command-executing flags on allowlisted read-only shell commands. Long options count
    in every abbreviation the program expands (KI-057, `_long_hit`)."""
    if name in PS_SCRIPTBLOCK_CMDS and any("{" in tok or "}" in tok for tok in rest):
        return f"`{name}` with PowerShell scriptblock `{{...}}` is blocked before BRIEF.md passes spec_gate"
    longs = READONLY_CMD_BLOCK_LONG.get(name, ())
    k = 0
    while longs and k < len(rest):
        tok = rest[k]
        if tok == "--":
            break  # file names from here on
        if name == "rg" and tok in ("-e", "--regexp", "-f", "--file"):
            k += 2  # the pattern (`rg -e --pre`) or the pattern file
            continue
        full = _long_hit(tok, longs)
        if full:
            note = "" if tok.split("=", 1)[0].lower() == full else f" (= `{full}`)"
            return f"{name} option `{tok}`{note} writes a file or starts another program; blocked before BRIEF.md passes spec_gate"
        k += 1
    if name == "sort":
        for tok in rest:
            low = tok.lower()
            slash = low.split(":", 1)[0]
            if (
                low == "-o"
                or (len(slash) >= 2 and slash.startswith("/") and SORT_SLASH_OUTPUT.startswith(slash))
                or (tok.startswith("-") and not tok.startswith("--") and "o" in tok[1:])
            ):
                return f"sort flag `{tok}` blocked before BRIEF.md passes spec_gate"
    elif name == "tree":
        for tok in rest:
            low = tok.lower()
            # 5.0.0 KI-120 (3.0.0 re-review P2-4): `-R` runs tree again in every folder with `-o 00Tree.html`
            # (`-r`, reverse order, only reads)
            if low == "-o" or (tok.startswith("-") and not tok.startswith("--")
                               and ("o" in tok[1:].lower() or "R" in tok[1:])):
                return f"tree flag `{tok}` blocked before BRIEF.md passes spec_gate"
    elif name in ("less", "more"):
        for tok in rest:
            if (
                tok in ("-o", "-O")
                or _less_start_command_problem(tok)
                or (tok.startswith("-") and not tok.startswith("--") and ("o" in tok[1:] or "O" in tok[1:]))
            ):
                return f"{name} flag `{tok}` blocked before BRIEF.md passes spec_gate"
    elif name == "file":
        for tok in rest:
            if tok.startswith("-") and not tok.startswith("--") and "C" in tok[1:]:
                return f"file flag `{tok}` blocked before BRIEF.md passes spec_gate"
    elif name == "printf":
        for tok in rest:
            if tok == "--":
                break
            if tok.startswith("-") and not tok.startswith("--") and "v" in tok[1:]:
                return f"printf flag `{tok}` blocked before BRIEF.md passes spec_gate"
    elif name == "command":
        has_lookup = any(tok in ("-v", "-V") for tok in rest)
        bad_opts = [tok for tok in rest if tok.startswith("-") and tok not in ("-v", "-V")]
        if not has_lookup or bad_opts:
            return "`command` without pure `-v`/`-V` lookup is blocked before BRIEF.md passes spec_gate"
    return None


def _prebrief_shell_problem(cmd_str, flavor, rules, director_p, tools_p, cwd, hg):
    if not cmd_str or not cmd_str.strip():
        return "empty shell command before BRIEF.md passes spec_gate"
    saw_any = False
    for name, rest, env_prob in _iter_prebrief_commands(cmd_str, flavor, hg):
        if env_prob:
            return env_prob
        saw_any = True
        if name in ("bash", "sh", "zsh", "dash", "ksh", "cmd", "powershell", "pwsh", "eval", "invoke-expression", "iex"):
            if hg.string_run(name, rest) is None:
                return f"shell script/interactive `{name}` blocked before BRIEF.md passes spec_gate"
            continue
        if name == "git":
            opt_prob = _git_option_problem(rest, hg)
            if opt_prob:
                return opt_prob
            if not _is_git_readonly(rest, hg):
                return "git command that changes the repository, uses the network or runs another program is blocked until BRIEF.md is LOCKED"
            continue
        if name == "find":
            for a in rest:
                low_a = a.lower()
                if low_a.startswith("-") and low_a not in SAFE_FIND_FLAGS:
                    return f"find flag `{a}` blocked before BRIEF.md passes spec_gate"
            continue
        if only_shows(name, rest):
            continue
        if name in READONLY_PYTHON_BASES:
            py_prob = _readonly_python_problem(rest, cwd, director_p, tools_p, rules, hg, cmd_str)
            if py_prob:
                return py_prob
            continue
        if name in ("foreach-object", "foreach", "%") and rest and all(w == READ_WORD for w in rest):
            continue  # KI-311: only prints properties; with a name (% Delete) it calls a method, so that waits
        if name in READONLY_SHELL_CMDS:
            flag_prob = _readonly_cmd_flag_problem(name, rest)
            if flag_prob:
                return flag_prob
            continue
        return f"command `{name}` blocked before BRIEF.md passes spec_gate"
    if not saw_any:
        return "unrecognized empty shell command"
    return None


def _prebrief_write_problem(raw_path, target_rp, resolved_p, err, rules, brief_p, director_p):
    if err:
        return f"write blocked before BRIEF.md passes spec_gate ({err})"
    if os.path.normcase(resolved_p.as_posix()) == os.path.normcase(brief_p.resolve().as_posix()) if os.name == "nt" else (resolved_p.resolve() == brief_p.resolve()):
        return None
    rel_dir = _rel_under(resolved_p, director_p)
    if rel_dir is not None:
        if _rel_match(rel_dir, rules.get("director_config_rel") or []):
            return f"DIRECTOR config `{rel_dir}` cannot be edited before BRIEF.md passes spec_gate"
        if _rel_match(rel_dir, rules.get("director_allow") or []):
            return None
        return f"DIRECTOR path `{rel_dir}` is not in pre-brief allowlist before BRIEF.md passes spec_gate"
    repo = _find_repo_for_target(resolved_p)
    if repo is None:
        return None  # artifact / temp / outside git repos
    rel_repo = _rel_under(resolved_p, repo.root)
    if rel_repo is not None and _rel_match(rel_repo, rules.get("repo_root_allow") or []):
        return None
    return f"repo write `{resolved_p.as_posix()}` blocked until BRIEF.md passes spec_gate.py"


NEXT_STEP_HINT = (
    "what you can do now: read and search files, run read-only git, write DIRECTOR/BRIEF.md and DIRECTOR state "
    "files, draw sketches and samples in DIRECTOR/sketch/, use plan mode / ask_question, and ask the user in chat to confirm the spec; once the user's words are on "
    "the LOCKED card the PreInvocation hook approves it and this call is allowed"
)
# 5.0.0 KI-042 / C1A ruling 13: every deny names its rule ([R6]), the reason and the allowed way (`Allowed: ...`)
ALLOWED_PROTECTED = ("report the change you need to the Director (the hook, gate and DIRECTOR tool files are changed "
                     "by agy_setup.py outside the session); DIRECTOR/BRIEF.md and the DIRECTOR state files stay writable")
ALLOWED_HOST_LOG = ("nothing to unblock: the host writes its own logs; the agent's own brain files (task.md, scratch/) "
                    "stay writable")
# 5.0.0 C4V AGY3 (KI-254): the same way agy_guard and the plugin seatbelt say when a hook fails closed;
# CI keeps the copies the same (`base_sync_check.py --shared`)
# DW-SHARED agy-fail-closed
FAIL_CLOSED_WAY = ("say in the chat which error the hook gave and report it to the Director (agy_doctor.py "
                   "--probe-hooks shows the cause); the hook files are repaired by agy_setup.py")
# /DW-SHARED agy-fail-closed
ALLOWED_FAIL_CLOSED = FAIL_CLOSED_WAY


def with_allowed(reason):
    """A deny reason ending with `Allowed: <way>` (KI-042, C1A ruling 13): the next step already in the text becomes the
    Allowed part; a protected path gets the report way, a host log its own note, a fail-closed error the report way."""
    text = str(reason or "").rstrip()
    if "Allowed:" in text:
        return text
    for marker in (f" -- {NEXT_STEP_HINT}", f": {CHAT_APPROVAL_PATH}", f"; {CHAT_APPROVAL_PATH}"):
        if text.endswith(marker):
            return f"{text[:-len(marker)]}. Allowed: {marker.lstrip(' -:;')}"
    if ".system_generated" in text:
        return f"{text}. Allowed: {ALLOWED_HOST_LOG}"
    if "protected" in text:
        return f"{text}. Allowed: {ALLOWED_PROTECTED}"
    return f"{text}. Allowed: {ALLOWED_FAIL_CLOSED}"


def _same_path(a, b):
    try:
        ka, kb = a.resolve().as_posix(), b.resolve().as_posix()
    except (OSError, RuntimeError, ValueError):
        ka, kb = a.as_posix(), b.as_posix()
    return os.path.normcase(ka) == os.path.normcase(kb) if os.name == "nt" else ka == kb


def _is_state_write(resolved_p, brief_p, director_p, rules):
    """True for DIRECTOR/BRIEF.md or a DIRECTOR state file in `director_allow` (never config / protected paths)."""
    if resolved_p is None:
        return False
    if _same_path(resolved_p, brief_p):
        return True
    rel_dir = _rel_under(resolved_p, director_p)
    if not rel_dir:
        return False
    if _rel_match(rel_dir, rules.get("director_config_rel") or []):
        return False
    if _rel_match(rel_dir, rules.get("always_block_director_rel") or []):
        return False
    return _rel_match(rel_dir, rules.get("director_allow") or [])


def _subagent_listing(tool, args, rules):
    """manage_subagents-style calls that only list / show existing subagents."""
    if tool not in (rules.get("dispatch_list_tools") or []):
        return False
    for k in ("Action", "action", "Operation", "operation", "Mode", "mode", "Command", "command"):
        v = args.get(k)
        if isinstance(v, str) and v.strip():
            return v.strip().lower() in ("list", "status", "get", "show", "view", "read")
    return False


def _danger_class(tool, args, rules, is_write, is_shell, cwd=None):
    """The KNOWN dangerous class of a call (write / shell / dispatch / send / mcp), or None when unlisted."""
    if is_write:
        return "write"
    if is_shell:
        return "shell"
    if tool in (rules.get("dispatch_tools") or []):
        return "dispatch"
    if tool in (rules.get("send_tools") or []):
        return "send"
    if tool == "call_mcp_tool" or tool.startswith("mcp_") or tool.startswith("mcp__"):
        srv, act, _ = _extract_mcp_info(tool, args)
        if _mcp_is_readonly(act, rules.get("mcp_read_prefixes", []), srv, cwd):
            return None
        return "mcp"
    return None


def _small_fix(parsed, targets, shell_cmds, director_p, hg, sg):
    """6.0.0 KI-354: the base spec_gate.small_fix asked about this call in Claude Code's form (Edit, Bash, PowerShell): (True, lines to say)
    or (False, why not). agy_guard_main translates, as for the guard. Not for a subagent or a registered worker. What cannot be told
    (another tool, two names for the file, a text that is not in the file, no record of who is talking) is no small fix."""
    try:
        raw, guard = parsed.get("raw") or {}, _COMMON.load_sibling(HERE, "agy_guard_main", prefix="_agy_sg_")
        call, problem = guard._normalize_call(raw)
        if problem or call["tool_name"] not in ("Edit", "MultiEdit", "Bash", "PowerShell"):
            return False, []
        if raw.get("agent_id") or not guard._user_here(call, raw, _sessions_of(director_p, hg), hg):
            return False, ["不算小修：看不出這是使用者自己的對話"]
        call["cwd"] = os.path.join(parsed["cwd"] or os.getcwd(), call["cwd"])
        if shell_cmds:  # a backtick: right in both shells, or it waits
            asked = [dict(call, tool_name="PowerShell" if shell == "powershell" else "Bash", tool_input={"command": line}) for line, shell in shell_cmds]
        else:
            given = call["tool_input"]
            steps = given["edits"] if isinstance(given.get("edits"), list) else [given]
            before = targets[0][2].read_text(encoding="utf-8-sig") if len(targets) == 1 and targets[0][3] is None and targets[0][2].is_file() else None
            pairs = [{k: v.replace("\r\n", "\n") if isinstance(v, str) else v for k, v in step.items()} for step in steps]
            if before is None or any(k in parsed["args"] for k in ("CodeContent", "Content", "content")) or not pairs or len({p.get("old_string") for p in pairs}) < len(pairs) or not all(
                    p.get("old_string") and p["old_string"] in before and isinstance(p.get("new_string"), str) for p in pairs):
                return False, ["不算小修：看不出這次改了哪個檔的哪幾行（新檔也不算）"]
            asked = [dict(call, tool_name="Edit", tool_input={"file_path": str(targets[0][2]), "edits": pairs})]
        said = []
        for one in asked:
            ok, lines = sg.small_fix(one, director_p, hg)
            said += [line.strip() for line in lines]
            if not ok:
                return False, said[-1:]
        return True, said
    except Exception as error:  # noqa: BLE001 - not known to be small: the gate stops it as before
        return False, [f"不算小修：查不出來（{type(error).__name__}）"]


def _agreed(parsed, shell_cmds, rules, director_p, tools_p, hg):
    """6.0.0 KI-448: is all that waits on this line an action the user agreed to? His recorded yes (consent.py) is for exactly that push,
    removal, delete or publishing, and agy_guard takes it out of the line before it judges; the same code is asked here, so the two never
    differ. What is left of the line is judged as ever. It only looks (`look`): the yes is used by agy_guard, for the same call. Only in
    the user's own conversation, only for a shell line; nothing that can be read is no yes."""
    try:
        raw, guard = parsed.get("raw") or {}, _COMMON.load_sibling(HERE, "agy_guard_main", prefix="_agy_sg_")
        call, problem = guard._normalize_call(raw)
        if problem or call["tool_name"] not in ("Bash", "PowerShell") or not shell_cmds:
            return False
        if raw.get("agent_id") or not guard._user_here(call, raw, _sessions_of(director_p, hg), hg):
            return False
        call = dict(guard._with_talk(call, raw, hg), look=True)
        data, some = hg.load_rules(tools_p / "guard_rules.json"), False
        for line, shell in shell_cmds:  # a backtick: right in both shells, or it waits
            asked = dict(call, tool_name="PowerShell" if shell == "powershell" else "Bash", tool_input={"command": line})
            left, done, _ = guard._released(asked, hg, data, "worker")
            some = some or bool(done)
            if not done or _prebrief_shell_problem(left["tool_input"]["command"], shell, rules, director_p, tools_p, parsed["cwd"], hg):
                return False
        return some
    except Exception:  # noqa: BLE001 - not known is not agreed: the gate stops it as before
        return False


def _sessions_of(director_p, hg):
    """Who is who (.sessions.json, or the file the project's config names), or None."""
    settings, books = director_p / "director_work.json", director_p / ".sessions.json"
    if settings.is_file():
        books = pathlib.Path((json.loads(settings.read_text(encoding="utf-8-sig")).get("agydw") or {}).get("sessions") or books)
    return hg.load_sessions(books) if books.is_file() else None


def evaluate_call(parsed, brief_p, director_p, tools_p, rules, hg, sg, rules_path=None):
    """Return `(allow, reason, decision)`; decision is ALLOW, ALLOW_STATE, ALLOW_UNLISTED, ALLOW_SMALL (reason: what to say), ALLOW_AGREED or DENY."""
    tool = parsed["tool"]
    args = parsed["args"]
    cwd = parsed["cwd"]

    is_write, raw_targets = _extract_write_targets(tool, args, rules)
    resolved_targets = []
    if is_write:
        for rt in raw_targets:
            rp, res_p, err = _resolve_target_path(rt, cwd, hg)
            resolved_targets.append((rt, rp, res_p, err))

    # 1. Very first: BRIEF.md and DIRECTOR state files are always writable (plan mode or not, LOCKED or not).
    if is_write and resolved_targets and all(
        err is None and _is_state_write(res_p, brief_p, director_p, rules)
        and not _always_blocked_path(rp, res_p, rules, director_p, hg, rules_path=rules_path)
        for _, rp, res_p, err in resolved_targets
    ):
        return True, "", "ALLOW_STATE"

    # 2. Always-block checks (never bypassed even when BRIEF.md is PASS)
    for rt, rp, res_p, err in resolved_targets:
        if err is None:
            blk = _always_blocked_path(rp, res_p, rules, director_p, hg, rules_path=rules_path)
            if blk:
                return False, f"[R6] {blk}", "DENY"

    is_shell, shell_cmds = _extract_shell_commands(tool, args, rules)
    if is_shell:
        for cmd_str, flavor in shell_cmds:
            blk = _shell_always_blocked(cmd_str, flavor, rules, director_p, cwd, hg)
            if blk:
                return False, f"[R6] {blk}", "DENY"

    # 3. Listed read tools: allowed.
    if tool in rules.get("read_tools", []):
        return True, "", "ALLOW"

    # 4. Only KNOWN dangerous classes are gated; everything else is allowed and audited (KI-015).
    klass = _danger_class(tool, args, rules, is_write, is_shell, cwd)
    if klass is None:
        return True, "", "ALLOW_UNLISTED"

    if klass == "dispatch":
        sub_t = str(args.get("TypeName") or args.get("subagent_type") or "").strip()
        iso = str(args.get("Workspace") or args.get("isolation") or "inherit").strip().lower()
        if sub_t in rules.get("read_subagents", []) and iso not in ("branch", "share", "worktree"):
            return True, "", "ALLOW"
        if _subagent_listing(tool, args, rules):
            return True, "", "ALLOW"

    # 5. Live BRIEF.md gate (never cached)
    try:
        folder = sg.default_folder(brief_p)
        status, lines = sg.check(brief_p, folder, approve=False)
    except Exception as exc:
        return False, (f"[R6] spec_gate check error ({type(exc).__name__}: {exc}); "
                       f"rewrite DIRECTOR/BRIEF.md so spec_gate can read it -- {NEXT_STEP_HINT}"), "DENY"

    if status == "PASS":
        return True, "", "ALLOW"

    # 5.0.0 C2W: spec_gate names agy's approval way itself (APPROVAL_HOW, set at load), no rewrite of its lines
    why_hint = "; ".join(l.strip().lstrip("-").strip() for l in (lines or [])[:2]) or f"spec_gate status={status}"
    prefix = f"[R6] BRIEF.md 未通過 spec_gate（{status}：{why_hint}）— "
    suffix = f" -- {NEXT_STEP_HINT}"

    # 6. Pre-LOCK checks of the dangerous classes
    if klass == "write":
        for rt, rp, res_p, err in resolved_targets:
            prob = _prebrief_write_problem(rt, rp, res_p, err, rules, brief_p, director_p)
            if prob:
                small, said = _small_fix(parsed, resolved_targets, [], director_p, hg, sg)
                return (True, "\n".join(said), "ALLOW_SMALL") if small else (False, "; ".join([prefix + prob, *said]) + suffix, "DENY")
        return True, "", "ALLOW"

    if klass == "shell":
        for cmd_str, flavor in shell_cmds:
            prob = _prebrief_shell_problem(cmd_str, flavor, rules, director_p, tools_p, cwd, hg)
            if prob:
                if _agreed(parsed, shell_cmds, rules, director_p, tools_p, hg):
                    return True, "", "ALLOW_AGREED"
                small, said = _small_fix(parsed, [], shell_cmds, director_p, hg, sg)
                return (True, "\n".join(said), "ALLOW_SMALL") if small else (False, "; ".join([prefix + prob, *said]) + suffix, "DENY")
        return True, "", "ALLOW"

    if klass == "dispatch":
        return False, prefix + f"`{tool}` starts a coding / isolated subagent, which waits until BRIEF.md is LOCKED" + suffix, "DENY"
    if klass == "send":
        return False, prefix + f"`{tool}` sends a message out, which waits until BRIEF.md is LOCKED (talk to the user in this chat instead)" + suffix, "DENY"
    srv, act, _ = _extract_mcp_info(tool, args)
    way = (f"。看過說明、確定它只是查詢：總監記一次 python -I -X utf8 \"{(tools_p / 'consent.py').as_posix()}\" tool "
           f"mcp__{srv or '伺服器'}__{act or '工具'} 查詢 \"它做什麼\"，之後不再問")
    return False, prefix + f"MCP call `{tool}` may change something and waits until BRIEF.md is LOCKED (read-only MCP actions are allowed)" + way + suffix, "DENY"


def _denied_mark(state_dir, conv_id):
    """6.0.0 KI-404: the gate stopped a try of this conversation; agy_approval then says once more what the brief waits for."""
    if not state_dir or not conv_id:
        return
    try:
        folder = pathlib.Path(state_dir)
        folder.mkdir(parents=True, exist_ok=True)
        _COMMON.write_text_atomic(folder / f"gate_denied_{_COMMON.safe_cid(conv_id)}.json", json.dumps({"at": time.time_ns()}))
    except Exception as error:  # noqa: BLE001 - the denial stands
        _COMMON.tell_unchecked(state_dir, conv_id, [("規格門擋下的記號（等待的原因可能不會再說一次）", error)])


def _audit_unlisted(audit_tpl, parsed, decision, state_dir=None):
    """Append an ALLOW_UNLISTED line to the audit log. Never changes the decision."""
    if not audit_tpl:
        return
    try:
        audit_mod = _COMMON.load_base_tool("audit_log", here=HERE, prefix="_agy_sg_")
        raw = parsed.get("raw") or {}
        call = {
            "session_id": raw.get("conversationId") if isinstance(raw.get("conversationId"), str) else raw.get("session_id"),
            "tool_name": parsed["tool"],
            "tool_input": parsed.get("args") or {},
        }
        try:
            agy_aud = _COMMON.load_sibling(HERE, "agy_audit", prefix="_agy_sg_")
            target = agy_aud.resolve_worktree_audit_path(audit_tpl, raw, audit_mod, tool_cwd=parsed.get("cwd"))
        except Exception:
            target = audit_mod.expand(audit_tpl, folder=parsed.get("cwd"))
        audit_mod.append_entry(target, audit_mod.decision_entry(call, decision, "R6-KI015"))
    except Exception as exc:  # audit trouble is reported, the allow stands
        _COMMON.tell_unchecked(state_dir, (parsed.get("raw") or {}).get("conversationId"), [("動作紀錄（規格門放行的新工具沒有記進 audit）", exc)])
        print(f"spec_gate_hook: audit write failed ({type(exc).__name__}: {exc})", file=sys.stderr)


def main(argv=None):
    if hasattr(sys.stdout, "reconfigure"):
        sys.stdout.reconfigure(encoding="utf-8")
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--brief", default="DIRECTOR/BRIEF.md", help="path to DIRECTOR/BRIEF.md")
    ap.add_argument("--director", help="DIRECTOR folder path (default: parent of --brief)")
    ap.add_argument("--tools", help="path to installed base DIRECTOR/tools directory")
    ap.add_argument("--rules", default=str(HERE / "GATE_RULES.json"), help="path to GATE_RULES.json")
    ap.add_argument("--format", choices=("antigravity", "claude"), default="antigravity")
    ap.add_argument("--audit", help="audit log (base audit_log.py format, {worktree} allowed); ALLOW_UNLISTED calls are recorded here")
    ap.add_argument("--bridge-state", help="6.0.0: the bridge's state dir (default: DIRECTOR/.bridge_state when it is there)")
    try:
        a = ap.parse_args(argv)
    except SystemExit as stop:
        if stop.code in (0, None):
            return 0
        if "claude" in (sys.argv if argv is None else argv):
            return 2
        # 6.0.0 KI-432: another exit code than 0 lets the call through here
        return _emit("antigravity", False, "[R6] 規格門的掛鉤指令寫錯了選項；fail-closed，由總監再跑一次 agy_setup.py --apply")

    try:
        rules = _load_rules(a.rules)
    except Exception as exc:
        return _emit(a.format, False, f"[R6] unreadable GATE_RULES.json ({exc}); fail-closed")

    try:
        parsed, p_err = _extract_payload(_COMMON.hook_text())
    except Exception as exc:  # noqa: BLE001 - a crash would let the call through
        parsed, p_err = None, f"cannot read the hook input ({type(exc).__name__}: {exc}); fail-closed"
    if p_err:
        return _emit(a.format, False, f"[R6] {p_err}")

    def late():  # 6.0.0 KI-432: the host would let the call through; reading goes on
        reads = parsed["tool"] in rules.get("read_tools", [])
        _emit("antigravity", reads, "" if reads else "[HOOK_BUSY] 電腦忙，初衷卡的檢查在時限內沒做完，這個動作還沒執行。Allowed: 照原樣再跑一次就好，不用問使用者")
        sys.stdout.flush()
        if a.audit and not reads:  # 6.1.0 KI-556: counted like the guard's own
            _COMMON._load_module(HERE / "agy_guard.py", "_agy_clock_").count(["--audit", a.audit], json.dumps(parsed.get("raw") or {}))
    clock = _COMMON.answer_in_time(ANSWER_BY, late) if a.format == "antigravity" else None
    try:
        return _judged(a, parsed, rules)
    finally:
        if clock is not None:
            clock.cancel()


def _judged(a, parsed, rules):
    try:
        tools_p = pathlib.Path(a.tools).resolve() if a.tools else _COMMON.find_base_tools(HERE).resolve()
        hg = _COMMON._load_module(tools_p / "hook_guard.py", "_agy_sg_hg_")
        sg = _COMMON._load_module(tools_p / "spec_gate.py", "_agy_sg_sg_")
        sg.APPROVAL_HOW = {"approve": CHAT_APPROVAL_PATH}  # 5.0.0 C2W (base KI-214): the PreInvocation hook approves
    except Exception as exc:
        return _emit(a.format, False, f"[R6] cannot load spec_gate/hook_guard ({exc}); fail-closed")

    cwd_base = pathlib.Path(parsed["cwd"]).resolve() if parsed["cwd"] else pathlib.Path.cwd()
    brief_raw = pathlib.Path(a.brief)
    brief_p = brief_raw if brief_raw.is_absolute() else (cwd_base / brief_raw)
    director_p = pathlib.Path(a.director) if a.director else brief_p.parent
    if not director_p.is_absolute():
        director_p = cwd_base / director_p

    try:
        rules_p = pathlib.Path(a.rules).resolve()
        allow, reason, decision = evaluate_call(
            parsed, brief_p.resolve(), director_p.resolve(), tools_p, rules, hg, sg, rules_path=rules_p
        )
    except Exception as exc:
        return _emit(a.format, False, f"[R6] unexpected spec_gate_hook error ({type(exc).__name__}: {exc}); fail-closed")
    state_dir = a.bridge_state or (director_p / ".bridge_state" if (director_p / ".bridge_state").is_dir() else None)
    if allow and decision == "ALLOW_UNLISTED":
        _audit_unlisted(a.audit, parsed, decision, state_dir)
    if decision == "ALLOW_SMALL" and reason:  # what an allowed call prints reaches nobody here: the next model call is told
        try:
            _COMMON.queue_alert(state_dir or director_p / ".bridge_state", (parsed.get("raw") or {}).get("conversationId"), reason)
        except OSError as error:
            print(f"spec_gate_hook: the reminder could not be kept ({error}): {reason}", file=sys.stderr)
    if not allow:
        _denied_mark(state_dir, (parsed.get("raw") or {}).get("conversationId"))
    return _emit(a.format, allow, reason)


if __name__ == "__main__":
    sys.exit(main())

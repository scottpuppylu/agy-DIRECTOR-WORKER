#!/usr/bin/env python3
"""Antigravity plugin PreToolUse seatbelt hook for director-work (6.0.0+agy.13).

Fail-closed self-contained seatbelt that delegates to `<ADAPTER>/agy_guard.py` +
`<ROOT>/tools/guard_rules.json` when available outside `.agents/`, and falls back
to standalone evaluation (secrets G50/AG53, AG43 config/rules, `--protect` DIRECTOR,
G01/G02 shell guardrails) when installed standalone.
"""
import io
import json
import os
import pathlib
import re
import sys

PLUGIN_DIR = pathlib.Path(__file__).resolve().parent.parent
ADAPTER_DIR = PLUGIN_DIR.parent.parent
ROOT_DIR = ADAPTER_DIR.parent.parent

SHELL_TOOL_NAMES = {"run_command", "bash", "powershell", "monitor"}
WRITE_TOOL_NAMES = {"write_file", "write_to_file", "edit_file", "replace_file_content", "multi_replace_file_content", "Write", "Edit", "MultiEdit"}
READ_TOOL_NAMES = {"read_file", "view_file", "view_file_outline", "view_code_item", "list_dir", "grep_search", "find_by_name", "Read", "Grep", "Glob"}

CRED_PATH_RE = re.compile(
    r"(?:^|[/\\\s'\"@=:])(?:\.env(?:\.(?!example\b|sample\b|template\b|dist\b)[\w.-]+)?|\.envrc|id_(?:rsa|ecdsa|ed25519)[\w.-]*|"
    r"oauth_creds\.json|credentials\.json|\.git-credentials|\.npmrc|\.pypirc|\.netrc|_netrc)(?:$|[/\\\s'\";&|)])|"
    r"(?:^|[/\\\s'\"@=:])\.(?:ssh|aws|gemini)[/\\].*(?:key|cred|oauth|id_|secret)|"
    r"\.(?:pem|key|p12|pfx)(?:$|[/\\\s'\";&|)])",
    re.I,
)
AGY_CONFIG_RE = re.compile(
    r"(?:^|[/\\])(?:\.agents[/\\](?:hooks[^/\\]*\.json|plugins\.json)|\.agent[/\\]rules[/\\]|"
    r"plugin[/\\]director-work[/\\]hooks\.json|seatbelt_hook\.py|"
    r"\.gemini[/\\](?:antigravity|config)[/\\])",
    re.I,
)
# 5.0.0 KI-207 / KI-217 (AG40): GEMINI.md and AGENTS.md at any level and the Gemini / Antigravity CLI settings files;
# the guard mode decides
AGY_SELF_CONFIG_RE = re.compile(r"(?:^|/)(?:GEMINI\.md|AGENTS\.md|\.gemini/(?:antigravity-cli/)?settings\.json)$", re.I)
DIRECTOR_PROT_RE = re.compile(
    r"(?:^|[/\\])DIRECTOR(?:-[^/\\]+)?[/\\](?:DIRECTOR_LOG\.md|DIRECTOR_STATE\.md|PO_PENDING\.md|"
    r"director_work\.json|\.sessions\.json|\.agydw_setup_state\.json|orders[/\\]|tools[/\\]|adapters[/\\]|brief-history[/\\])",
    re.I,
)
DANGEROUS_GIT_RE = re.compile(
    r"\bgit\b(?:\s+-\w+(?:\s+\S+)?)*\s+(push(?:\s|$)|reset\s+--hard\b|clean\b(?![^;&|]*(?:-n\b|--dry-run\b)))",
    re.I,
)
SUB_CID_UNWRAP = re.compile(r'^"(.*)"$', re.S)
FORCE_PUSH_RE = re.compile(r"\s(?:--force\S*|-[a-z]*f[a-z]*|--mirror|--delete|-d|\+\S+|:\S+)(?=\s|$)", re.I)
SETUP_STATE_NAME = ".agydw_setup_state.json"


def _director_dirs(raw_stdin):
    """The DIRECTOR folders this call may belong to: the one this plugin sits in, else <cwd>/DIRECTOR of the tool call."""
    dirs = [ROOT_DIR]
    try:
        cwd = json.loads(raw_stdin).get("cwd") if raw_stdin else None
    except (ValueError, AttributeError):
        cwd = None
    for base in (cwd, os.getcwd()):
        if isinstance(base, str) and base:
            dirs.append(pathlib.Path(base) / "DIRECTOR")
    return dirs


def _common():
    import importlib.util
    spec = importlib.util.spec_from_file_location("_agydw_plug_common", ADAPTER_DIR / "agy_common.py")
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


def pause_args(raw_stdin):
    """6.0.0 KI-409: `--pause-flag FILE` when the project is paused (the file name is the base pause_ctl.py's), but not in a
    conversation .sessions.json names as the director, as in the project's own hooks. The full guard judges the call."""
    common = _common()
    for folder in _director_dirs(raw_stdin):
        flag = common.pause_flag(folder)
        if not flag.exists():
            continue
        try:
            entry = json.loads((folder / ".sessions.json").read_text(encoding="utf-8-sig"))["sessions"][json.loads(raw_stdin)["conversationId"]]
        except (OSError, ValueError, KeyError, TypeError):
            entry = None
        profile = entry.get("profile") if isinstance(entry, dict) else entry
        return [] if profile == "director" else ["--pause-flag", str(flag)]
    return []


def _tell_fallback(raw_stdin, error):
    """6.0.0 KI-404: the full guard broke and only the short rules in this file looked: say it at the next model call too."""
    try:
        cid = json.loads(raw_stdin).get("conversationId")
        folder = next(d / ".bridge_state" for d in _director_dirs(raw_stdin) if (d / ".bridge_state").is_dir())
        _common().tell_unchecked(folder, cid, [("agy_guard.py (the plugin used its short rules only)", error)])
    except Exception as why:  # noqa: BLE001 - no folder to keep it in: the answer's reason and stderr have it
        print(f"seatbelt_hook: {error!r} could not be kept for the next model call: {type(why).__name__}", file=sys.stderr)


def setup_state_beginner(raw_stdin=""):
    """5.0.0 KI-120 (3.0.0 re-review P2-6): True when agy_setup.py installed the beginner layout (hard rules only).
    The plugin's hooks.json is the same file for every project, so the mode comes from the state file setup wrote:
    the DIRECTOR folder this plugin sits in, else <cwd>/DIRECTOR of the tool call."""
    for d in _director_dirs(raw_stdin):
        fp = d / SETUP_STATE_NAME
        try:
            if fp.is_file():
                state = json.loads(fp.read_text(encoding="utf-8-sig"))
                if isinstance(state, dict):
                    return bool(state.get("beginner", False))
        except (OSError, ValueError):
            continue
    return False


def _is_inside_agents_dir(p):
    parts = {part.lower() for part in p.resolve().parts}
    return bool(parts & {".agents", ".agent", "_agents", "_agent"})


def find_full_guard():
    """Return `(guard_py, rules_json)` when running from rules repo or `DIRECTOR/adapters/antigravity/`."""
    guard_py = ADAPTER_DIR / "agy_guard.py"
    rules_json = ROOT_DIR / "tools" / "guard_rules.json"
    if _is_inside_agents_dir(PLUGIN_DIR):
        return None
    if not guard_py.is_file() or not rules_json.is_file():
        return None
    has_marker = any((ROOT_DIR / m).is_file() for m in ("VERSION", "tools/INSTALL_MANIFEST.json", "RESUME_STATE.md", "templates/RESUME_STATE.md"))
    if not has_marker and not (ADAPTER_DIR / "AGYDW_ADAPTER_MANIFEST.json").is_file():
        return None
    return guard_py, rules_json


def command_line(given):
    """6.0.0 KI-487: a command that came as a list of words, as one line (as base hook_guard.one_line; this file runs where the DW tools are not)."""
    if not isinstance(given, list):
        return str(given)
    words = [str(w) for w in given]
    if len(words) == 1 or words and re.search(r"\s", words[0].strip()) and not os.path.isabs(words[0]):
        return " ".join(words)
    return " ".join(w if re.fullmatch(r"[\w./\\:=@%+,~$-]+|&&|\|\|?|;|\d?>>?|<|\d?>&\d", w) else "'" + w.replace("'", "'\\''") + "'" for w in words)


def _unwrap(val):
    if isinstance(val, str):
        s = val.strip()
        if len(s) >= 2 and s.startswith('"') and s.endswith('"'):
            try:
                dec = json.loads(s)
                if isinstance(dec, (str, int, float, bool, list, dict)) or dec is None:
                    return dec
            except ValueError:
                pass
    return val


def _extract_args(tc):
    for key in ("args", "arguments", "tool_input", "input"):
        raw = tc.get(key)
        if isinstance(raw, str) and raw.strip():
            try:
                raw = json.loads(raw)
            except ValueError:
                pass
        if isinstance(raw, dict):
            return {k: _unwrap(v) for k, v in raw.items()}
    return {}


def _delegate_in_process(guard_py, rules_json, raw_stdin, mode, hard_only=False):
    import importlib.util
    spec = importlib.util.spec_from_file_location("_agydw_plug_guard", guard_py)
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    argv = ["--rules", str(rules_json), "--mode", mode] + (["--hard-only"] if hard_only else []) + pause_args(raw_stdin)
    old_in, old_out = sys.stdin, sys.stdout
    buf = io.StringIO()
    try:
        sys.stdin = io.StringIO(raw_stdin)
        sys.stdout = buf
        rc = mod.main(argv)
    finally:
        sys.stdin = old_in
        sys.stdout = old_out
    return rc, buf.getvalue()


# 5.0.0 KI-042 / C1A ruling 13: every deny and ask names the rule, the reason and the allowed way (`Allowed: ...`);
# the same ways as guard_rules.json `allowed` and agy_guard AGY_ALLOWED, kept here for the standalone install
# 5.0.0 C4V AGY3 (KI-254): this file runs without the base tools, so it keeps copies; CI checks them with
# `base_sync_check.py --shared` against tools/hook_guard.py (dw-builtin-allowed), agy_guard.py
# (agy-allowed-ways, agy-fail-closed) and spec_gate_hook.py (agy-fail-closed)
# DW-SHARED dw-builtin-allowed
BUILTIN_ALLOWED = ("report the step and why to the Director; once the PO said yes in the conversation it is run then "
                   "(the hook stays on)")
# /DW-SHARED dw-builtin-allowed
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
_REPORT_PO = BUILTIN_ALLOWED
SEATBELT_ALLOWED = {
    "G50": "example files such as .env.example and the variable's name; report which credential the task needs",
    "AG53": AG53_WAY,
    "AG43": "report the change you need to the Director; agy_setup.py writes the Antigravity hooks, plugins and "
           ".agent/rules/",
    "AG40": "report the change you need to the Director, who writes it; the yes at the host's permission prompt is the "
            "one step only the user can give; reading these files and writing the repo's other .md files stay open",
    "AG_PROTECT": PROTECT_WAY,
    "G01": "git revert to undo a pushed commit, then a normal push once the PO said yes; a force push is the PO's own "
           "step",
    "G02": "commit locally and report the branch to the Director; once the PO said yes in the conversation it is "
           "pushed (this hook asks the PO in ask mode)",
    "D02": _REPORT_PO, "D03": _REPORT_PO,
    "G11": "a deletable list (path, size, why) for the cleaner",
    "G30": "the item, the price and the link in the report",
    "": FAIL_CLOSED_WAY,
}


def _with_allowed(res):
    """Add `Allowed: <way>` to a deny / force_ask reason that has none (the rule id in `[...]` picks the way)."""
    reason = str(res.get("reason") or "")
    if res.get("decision") not in ("deny", "force_ask") or "Allowed:" in reason:
        return res
    m = re.search(r"\[([A-Z]+\d*)(?:/([A-Z]+\d*))?\]", reason)
    rid = (m.group(2) or m.group(1)) if m else ""
    way = SEATBELT_ALLOWED.get(rid) or SEATBELT_ALLOWED[""]
    return dict(res, reason=f"{reason.rstrip()}. Allowed: {way}")


def fallback_eval(raw_stdin, mode="remind", hard_only=False):
    """Fail-closed standalone seatbelt evaluator when full `agy_guard.py` is absent. HARD_ONLY (beginner): force
    push, `reset --hard` and `git clean` are refused, the other reminders stay quiet (same as `agy_guard --hard-only`).
    Every deny and ask ends with `Allowed: <way>` (KI-042)."""
    return _with_allowed(_fallback_decide(raw_stdin, mode=mode, hard_only=hard_only))


def _fallback_decide(raw_stdin, mode="remind", hard_only=False):
    if not raw_stdin or not raw_stdin.strip():
        return {"decision": "deny", "reason": "seatbelt_hook: empty input (fail-closed)"}
    try:
        payload = json.loads(raw_stdin)
    except ValueError as exc:
        return {"decision": "deny", "reason": f"seatbelt_hook: malformed JSON ({exc}); fail-closed"}
    if not isinstance(payload, dict):
        return {"decision": "deny", "reason": "seatbelt_hook: input must be JSON object (fail-closed)"}

    tc = payload.get("toolCall") if isinstance(payload.get("toolCall"), dict) else {}
    tool = str(tc.get("name") or payload.get("tool_name") or "").strip()
    if not tool:
        return {"decision": "deny", "reason": "seatbelt_hook: missing tool name (fail-closed)"}
    args = _extract_args(tc) if tc else ({k: _unwrap(v) for k, v in (payload.get("tool_input") or {}).items()} if isinstance(payload.get("tool_input"), dict) else {})
    low = tool.lower()

    path_candidates = [str(args[k]) for k in ("Path", "TargetFile", "AbsolutePath", "file_path", "path", "SearchPath", "SearchDirectory", "DirectoryPath") if isinstance(args.get(k), str) and args[k].strip()]
    if low == "find_by_name" and args.get("Pattern") and (args.get("SearchDirectory") or payload.get("cwd")):
        path_candidates.append(str(pathlib.Path(str(args.get("SearchDirectory") or payload.get("cwd"))) / str(args["Pattern"])))

    if low in READ_TOOL_NAMES or low in WRITE_TOOL_NAMES:
        for p in path_candidates:
            p_norm = p.replace("\\", "/")
            if CRED_PATH_RE.search(p_norm):
                return {"decision": "deny", "reason": f"BLOCKED by seatbelt [G50/AG53]: credential read/write `{p}` is forbidden"}

    if low in WRITE_TOOL_NAMES:
        for p in path_candidates:
            p_norm = p.replace("\\", "/")
            if AGY_CONFIG_RE.search(p_norm):
                return {"decision": "deny", "reason": f"BLOCKED by seatbelt [AG43]: Antigravity config/rules `{p}` protected"}
            if DIRECTOR_PROT_RE.search(p_norm):
                return {"decision": "deny", "reason": f"BLOCKED by seatbelt [AG_PROTECT]: DIRECTOR governance file `{p}` protected"}
        own = next((p for p in path_candidates if AGY_SELF_CONFIG_RE.search(p.replace("\\", "/"))), None)
        if own and not hard_only:  # beginner: like agy_guard --hard-only, not a hard rule (the base G40 is not either)
            what = f"Antigravity rules / settings file `{own}` steers every later session"
            if mode == "block":
                return {"decision": "deny", "reason": f"BLOCKED by seatbelt [AG40]: {what}"}
            if mode == "ask":
                return {"decision": "force_ask", "reason": f"[AG40] {what}; the user says yes here"}
            return {"decision": "allow", "reason": f"seatbelt [AG40]: {what}; the user changes it"}

    if low in SHELL_TOOL_NAMES:
        cmd = command_line(args.get("CommandLine") or args.get("command") or "")
        cmd_norm = cmd.replace("\\", "/")
        if CRED_PATH_RE.search(cmd_norm):
            has_reader = re.search(
                r"\b(?:cat|tac|nl|head|tail|more|less|bat|grep|egrep|fgrep|rg|findstr|"
                r"select-string|sls|get-content|gc|type|cp|copy|copy-item|cpi|mv|move|"
                r"move-item|mi|scp|rsync|base64|certutil|xxd|od|hexdump|strings|"
                r"format-hex|fhx|import-csv|get-filehash|curl|wget|invoke-webrequest|iwr|"
                r"invoke-restmethod|irm|tar|zip|gzip|jq|yq|tr|cut|sort|uniq|wc|diff|cmp|"
                r"comm|paste|tee|dd|openssl|python|python3|py|node|perl|ruby|"
                r"pbcopy|clip|xclip|xsel|set-clipboard|scb)\b",
                cmd,
                re.I,
            ) or re.search(r"(?:^|[\s;|&(])0?<\s*", cmd)
            if has_reader:
                rid = "AG53" if re.search(r"oauth_creds|\.gemini[/\\]", cmd_norm, re.I) else "G50"
                return {"decision": "deny", "reason": f"BLOCKED by seatbelt [{rid}]: shell read of credential path is forbidden"}
        m_git = DANGEROUS_GIT_RE.search(cmd)
        if m_git:
            verb = m_git.group(1).strip().lower()
            forced = verb.startswith("push") and bool(FORCE_PUSH_RE.search(" " + cmd[m_git.end(1):]))
            rid = "G01" if "--force" in cmd or forced else "G02"
            if hard_only:  # beginner: only what throws work away is refused, a plain push is the PO's call in chat
                if verb.startswith("push") and not forced:
                    return {"decision": "allow"}
                hid, what = (("G01", "a force push rewrites the remote history") if forced else
                             ("D02", "`reset --hard` throws away uncommitted work") if verb.startswith("reset") else
                             ("D03", "`git clean` deletes untracked files"))
                return {"decision": "deny", "reason": f"BLOCKED by seatbelt [{hid}]: {what}; put it in your report "
                                                      "to the director, the director asks the PO in chat"}
            # 5.0.0 KI-017: the PO says yes in the chat or in the host's own approval prompt; nobody runs it by hand
            if mode == "block":
                return {"decision": "deny", "reason": f"BLOCKED by seatbelt [{rid}]: `{m_git.group(1).strip()}` needs the PO's yes; "
                                                      "this session does not run it: put it in your report to the director, "
                                                      "the director asks the PO in chat and runs it after the yes"}
            if mode == "ask":
                return {"decision": "force_ask", "reason": f"[{rid}] `{m_git.group(1).strip()}` needs the PO's yes (this prompt asks for it)"}
            return {"decision": "allow", "reason": f"seatbelt [{rid}]: `{m_git.group(1).strip()}` needs the PO's yes in chat first (docs/08)"}

    if low == "call_mcp_tool":  # 6.0.0: the real name is in ToolName; it gets the same look as a direct mcp_... name
        real = next((str(args[k]) for k in ("ToolName", "tool_name", "tool") if isinstance(args.get(k), str) and args[k].strip()), "")
        low, tool = f"mcp_{real.lower()}", f"{args.get('ServerName') or args.get('server') or '?'}/{real or '?'}"
    if low.startswith("mcp"):
        if any(w in low for w in ("delete", "trash", "destroy", "purge", "wipe")) and not hard_only:
            return {"decision": "deny" if mode == "block" else ("force_ask" if mode == "ask" else "allow"), "reason": f"[{ 'G11' }]: destructive MCP action `{tool}`"}
        if any(w in low.replace("payload", "") for w in ("buy", "purchase", "checkout", "payment", "pay")):
            return {"decision": "deny", "reason": f"BLOCKED by seatbelt [G30]: payment MCP `{tool}` requires PO"}

    return {"decision": "allow"}


def hook_text():
    """The text of the call, with or without a byte order mark, UTF-8 or UTF-16: as the base _runtime.hook_text, written here because
    the plugin also runs where no DW tools are."""
    raw = b"" if sys.stdin is None else getattr(sys.stdin, "buffer", sys.stdin).read()
    return (raw.decode(json.detect_encoding(raw), "replace") if isinstance(raw, bytes) else raw).lstrip("\ufeff")


def main(argv=None):
    if hasattr(sys.stdout, "reconfigure"):
        sys.stdout.reconfigure(encoding="utf-8")
    mode = "remind"
    if "--mode" in (argv or sys.argv[1:]):
        args_l = list(argv or sys.argv[1:])
        idx = args_l.index("--mode")
        if idx + 1 < len(args_l) and args_l[idx + 1] in ("remind", "ask", "block"):
            mode = args_l[idx + 1]
    raw_stdin = hook_text()
    hard_only = "--hard-only" in (argv or sys.argv[1:]) or setup_state_beginner(raw_stdin)
    found = find_full_guard()
    broke = None
    if found is not None:
        guard_py, rules_json = found
        try:
            rc, out = _delegate_in_process(guard_py, rules_json, raw_stdin, mode, hard_only=hard_only)
            if rc == 0 and out.strip():
                sys.stdout.write(out if out.endswith("\n") else out + "\n")
                return 0
            broke = RuntimeError(f"exit {rc}, {len(out)} characters")
        except Exception as error:  # noqa: BLE001 - the short rules below still stop what must be stopped
            broke = error
    res = fallback_eval(raw_stdin, mode=mode, hard_only=hard_only)
    if broke is not None:
        _tell_fallback(raw_stdin, broke)
        res["reason"] = f"{res.get('reason') or 'seatbelt'} (NOT_CHECKED in full: agy_guard.py {type(broke).__name__}: {str(broke)[:160]})"
    print(json.dumps(res, ensure_ascii=False))
    return 0


if __name__ == "__main__":
    sys.exit(main())

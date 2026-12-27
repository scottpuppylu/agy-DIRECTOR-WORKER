#!/usr/bin/env python3
"""Starts the Antigravity PreToolUse guard, agy_guard_main.py, and answers in its place when it cannot (6.1.0+agy.15).

Antigravity lets a tool call through when a hook crashes, prints no decision, ends with another exit code than 0 or runs out of
time (https://antigravity.google/docs/hooks, "Timeouts and failure behavior"). So this small file, which needs no other file to
start, always prints a decision: the guard's own; or, when the guard cannot be loaded, fails, takes a wrong option or is not done
in ANSWER_BY seconds, its own: reading, saving progress and the repair command go on, anything else is stopped with the way out.
The hook command names this file and takes the options of agy_guard_main.py; the checks and rules are all there.
"""
import importlib.util
import io
import json
import os
import pathlib
import re
import sys
import threading
import time

HERE = pathlib.Path(__file__).resolve().parent
ANSWER_BY = 40  # seconds since this process began (6.1.0 KI-556); agy_setup.py gives this hook 90: a start on a busy PC and a second try with python3 fit in
LOADED = []  # agy_guard_main.py, once it is there: what it has judged already counts when the time ends
BUSY = "電腦忙，守門在時限內沒查完，這個動作還沒執行。照原樣再跑一次就好，不用問使用者"
READS = {"read_file", "view_file", "view_file_outline", "view_code_item", "list_dir", "grep_search", "find_by_name"}
WRITES = {"write_file", "write_to_file", "edit_file", "replace_file_content", "multi_replace_file_content"}
SHELLS = {"run_command", "bash", "powershell"}


def _module(name, path):
    spec = importlib.util.spec_from_file_location(name, path)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def under_way():
    """6.1.0 (KI-556): seconds since the system made this process: the host counts from there, and the first line of Python can come late. The one of
    the base safe_hook_guard, written here because this file needs no other one to start; 0 where it is not known (Mac)."""
    try:
        if os.name == "nt":
            import ctypes
            made = [ctypes.c_ulonglong() for _ in range(4)]
            ctypes.WinDLL("kernel32").GetProcessTimes(ctypes.c_void_p(-1), *map(ctypes.byref, made))  # -1: this process
            return max(0, time.time() - made[0].value / 1e7 + 11644473600) if made[0].value else 0
        at = int(pathlib.Path("/proc/self/stat").read_text().rsplit(")", 1)[1].split()[19]) / os.sysconf("SC_CLK_TCK")
        return max(0, float(pathlib.Path("/proc/uptime").read_text().split()[0]) - at)
    except Exception:  # noqa: BLE001 - not known here: counted from now
        return 0


def left(seconds):
    """What is left of these SECONDS, at least one: a call that could be judged at once still is."""
    return max(min(1, seconds), seconds - under_way())


def setup_file():
    """The agy_setup.py that repairs this folder: the one of the rules folder it was installed from."""
    try:
        root = json.loads((HERE / "AGYDW_ADAPTER_MANIFEST.json").read_text(encoding="utf-8-sig"))["rules_root"]
        return pathlib.Path(root, "adapters", "antigravity", "agy_setup.py").resolve()
    except (OSError, ValueError, KeyError, TypeError):
        return HERE / "agy_setup.py"


def repairs(line):
    """Is this line one run of that agy_setup.py --repo FOLDER [--director FOLDER] --apply and nothing else?"""
    word = r"""(?:"([^"`$%]+)"|([^\s"'`$%;&|<>(){}]+))"""
    found = re.fullmatch(rf"\s*(?:python[\d.]*|py)(?:\.exe)?(?:\s+-[BIu]|\s+-X\s+utf8)*\s+{word}((?:\s+--(?:repo|director)\s+{word}|\s+--apply)+)\s*", str(line or ""))
    if not found:
        return False
    try:
        return pathlib.Path(found[1] or found[2]).resolve() == setup_file()
    except (OSError, ValueError):
        return False


def goes_on(raw):
    """May this call run although no rule looked at it? Only what is known to read, to save progress or to repair (base safe_hook_guard)."""
    try:
        call = json.loads(raw)  # bytes: json knows a byte order mark and UTF-16
        tool = call["toolCall"] if isinstance(call.get("toolCall"), dict) else {"name": call.get("tool_name"), "args": call.get("tool_input")}
        args = next((tool[k] for k in ("args", "arguments", "tool_input", "input") if tool.get(k)), {})
        name, args = str(tool["name"]).lower(), json.loads(args) if isinstance(args, str) else args
        if name in ("list_dir", "find_by_name"):
            return True  # names only
        if re.search(r"oauth_creds|\.gemini\b", json.dumps(args), re.I):
            return False
        if name in SHELLS:
            given = args.get("CommandLine") or args.get("command")
            asked = [{"tool_name": shell, "tool_input": {"command": given}} for shell in ("Bash", "PowerShell")]
            if repairs(given):
                return True
        else:  # the words a search looks for are no file name
            paths = [str(v) for k, v in args.items() if k.lower() in ("path", "absolutepath", "directorypath", "searchpath", "targetfile", "file_path")]
            asked = [{"tool_name": "Read" if name in READS else "Write", "tool_input": {"file_path": p}} for p in paths] if name in READS | WRITES else []
        base = _module("_agy_start_safe", next(p for p in (HERE.parents[1] / "tools" / "safe_hook_guard.py", HERE / "safe_hook_guard.py") if p.is_file()))
        return bool(asked) and all(base.small_check(one) for one in asked)
    except Exception:  # noqa: BLE001 - what cannot be read is not known to be harmless
        return False


def stand_in(argv, raw, why):
    """(exit, stdout, stderr) in place of the guard."""
    allow, claude = goes_on(raw), "claude" in argv
    if allow:
        text = f"{'[HOOK_BUSY] 電腦忙，守門在時限內沒查完' if why == BUSY else f'[HOOK_ERROR] {why}'}：這次沒有查到；只是讀取、存進度或修復，所以照做"
    elif why == BUSY:
        text = f"[HOOK_BUSY] {BUSY}。Allowed: 照原樣再跑一次；連續三次都這樣，回報總監"
    else:
        text = (f"[HOOK_ERROR] 守門壞了（{why}），這個動作沒有檢查過，所以先停。Allowed: 讀檔、git add、git commit、寫 RESUME_STATE.md 照常；"
                f"由總監修好再照原樣做一次：python -B -I -X utf8 \"{setup_file().as_posix()}\" --repo 專案資料夾 --apply")
    if claude:
        return (0, "", "") if allow else (2, "", text + "\n")
    return 0, json.dumps({"decision": "allow" if allow else "deny", "reason": text}, ensure_ascii=False) + "\n", ""


def checked(argv, raw):
    """(exit, stdout, stderr) of agy_guard_main.py in this process; raises when it gave no decision."""
    kept, out, err = (sys.stdin, sys.stdout, sys.stderr), io.StringIO(), io.StringIO()
    try:
        sys.stdin = io.TextIOWrapper(io.BytesIO(raw), encoding="utf-8") if isinstance(raw, bytes) else io.StringIO(raw)
        sys.stdout, sys.stderr = out, err
        LOADED[:] = [_module("_agy_guard_main", HERE / "agy_guard_main.py")]
        code = LOADED[0].main(argv)
    except SystemExit as stop:
        code = stop.code
    finally:
        sys.stdin, sys.stdout, sys.stderr = kept
    said, told = out.getvalue(), err.getvalue()
    if "claude" in argv:
        if code not in (0, 2):
            raise RuntimeError(f"exit {code}: {told.strip()[-160:]}")
    elif code != 0 or json.loads(said.strip().splitlines()[-1]).get("decision") not in ("allow", "deny", "ask", "force_ask"):
        raise RuntimeError(f"exit {code}: {told.strip()[-160:]}")
    return code, said, told


def judged():
    """6.1.0 (KI-556): (exit, stdout, stderr) the guard has already found for this call, when no check is left that could stop it for good; else None."""
    known = getattr(LOADED[0], "JUDGED", {}) if LOADED else {}
    return known["said"] if known.get("said") and (known.get("whole") or (known.get("base") or {}).get("whole")) else None


def count(argv, raw):
    """A stop for want of time is a line of the action log like any other stop: doctor.py --block-overrides says when they are more than one call in a thousand."""
    try:
        call = json.loads(raw)
        tool = call.get("toolCall") if isinstance(call.get("toolCall"), dict) else {}
        args = tool.get("args") if isinstance(tool.get("args"), dict) else {}
        audit = _module("_agy_start_audit", next(p for p in (HERE.parents[1] / "tools" / "audit_log.py", HERE / "audit_log.py") if p.is_file()))
        audit.LOCK_WAIT_S = 5
        path = _module("_agy_start_paths", HERE / "agy_audit.py").resolve_worktree_audit_path(argv[argv.index("--audit") + 1], call, audit, tool_cwd=args.get("Cwd"))
        audit.append_entry(path, audit.decision_entry({"tool_name": tool.get("name") or call.get("tool_name"), "tool_input": args, "session_id": call.get("conversationId")}, "deny", "HOOK_BUSY", "no answer in time"))
    except Exception:  # noqa: BLE001 - no log, or not now: the answer is given
        pass


def main(argv=None):
    argv = list(sys.argv[1:] if argv is None else argv)
    if "-h" in argv or "--help" in argv:
        return _module("_agy_guard_main", HERE / "agy_guard_main.py").main(argv)
    raw = b"" if sys.stdin is None else getattr(sys.stdin, "buffer", sys.stdin).read()  # as it came: the guard reads it with the base hook_text
    one, done, streams = threading.Lock(), [], (sys.stdout, sys.stderr)

    def late():
        with one:  # the guard is not done: say so, before the host stops waiting and lets the call through
            if done:
                return
            code, said, told = judged() or stand_in(argv, raw, BUSY)
            os.write(1, said.encode("utf-8"))
            os.write(2, told.encode("utf-8"))
            if "[HOOK_BUSY]" in said + told and '"allow"' not in said:
                count(argv, raw)
            os._exit(code)

    clock = threading.Timer(left(ANSWER_BY), late)
    clock.daemon = True
    clock.start()
    try:
        code, said, told = checked(argv, raw)
    except BaseException as error:  # noqa: BLE001 - a guard that is broken in any way is no yes
        code, said, told = stand_in(argv, raw, f"{type(error).__name__}: {' '.join(str(error).split())[:200]}")
    with one:
        clock.cancel()
        done.append(code)
        streams[1].write(told)
        streams[0].write(said)
        streams[0].flush()
    return code


if __name__ == "__main__":
    sys.exit(main())

#!/usr/bin/env python3
"""safe_hook_guard.py: starts hook_guard.py with the same options, and stands in for it when it is broken (6.0.0, KI-419).

A hook that dies ends with exit 1, and the host then runs the action as if nobody had to look at it: with one wrong character in
hook_guard.py, or a rules file cut in half, 5.1.0 let a push and a delete through without a word. This starter needs none of those files.
When hook_guard.py cannot start, fails, or cannot read its rules, small_check decides: reading (no secrets), saving work (git add /
commit, the resume file, the task report) and the repair command below run; everything else is stopped with the way out, for the Director
too. It does not guess: what it cannot place is stopped. hook_guard.py asks the same small_check when only one of its checks fails.

Usage (the hook command setup_project_settings.py writes; hook_guard.py by itself still works):
  python -I -X utf8 safe_hook_guard.py [the options of hook_guard.py] [--answer-by SECONDS]
                                                     6.0.0 (KI-475): when the guard has no answer yet after SECONDS (60), small_check answers
                                                     ([HOOK_BUSY]). Set it below the time the platform gives a hook: a platform that waited
                                                     long enough runs the call unchecked.
  python -I -X utf8 safe_hook_guard.py --restore     put this folder back to the last version that works: a damaged file from the project's git
                                                     history or a backup when its content is the installed one; else the newest backup of
                                                     install.py that answers right. The broken folder is kept beside it (.broken-<time>).
Exit: as hook_guard.py (0 / 2); --restore: 0 it works now, 1 nothing that works was found (nothing changed).
"""
import hashlib
import importlib.util
import io
import json
import os
import pathlib
import re
import shlex
import shutil
import subprocess
import sys
import tempfile
import threading
import time

HERE = pathlib.Path(__file__).resolve().parent
ANSWER_BY = 60  # seconds; Claude Code stops waiting after the timeout of its settings, Codex after 40 to 60, Copilot after 30, agy after 90
LONGEST = 100_000  # characters of a command small_check reads: a longer one takes it seconds, and none of those only looks or saves
READING = {"Read", "Glob", "Grep", "LS", "NotebookRead", "TodoRead", "TodoWrite", "read_file", "list_dir", "grep_search", "file_search", "view",
           "TaskOutput", "BashOutput"}
SAVED = re.compile(r"(?:RESUME_STATE|RESUME_HISTORY_|TASK_REPORT)[^/\\]*\.md", re.I)
LOOKING = {"ls", "dir", "cat", "head", "tail", "wc", "pwd", "grep", "stat", "type", "get-content", "get-childitem", "test-path", "get-item", "echo", "cd"}
SHOWS = {"cat", "head", "tail", "grep", "type", "get-content"}
GIT_LOOKS = {"status", "log", "diff", "show", "rev-parse", "ls-files", "blame"}
# the names secrets usually have: with the rules gone nobody else would stop reading one
SECRET = re.compile(r"(?i)(?:^|[\\/\s\"'=:*])\.env(?!\.(?:example|sample|template)\b)(?![\w-])|\.(?:ssh|aws|gnupg|kube|docker|netrc|npmrc|pypirc|pgpass|git-credentials)\b|"
                    r"id_(?:rsa|dsa|ecdsa|ed25519)|\.(?:pem|pfx|p12|key|keystore|jks|kdbx)\b|auth\.json|"
                    r"(?:credential|secret|passw|token)(?![^/\\\s]*\.(?:py|md|js|jsx|ts|tsx|cs|cpp|h|go|rs|java|html|css)\b)")
# one piece of a line that starts nothing: plain characters, '...' and "..." without a variable; a quote after a \ is not read here
PIECE = re.compile(r"""[^'"\\;|&<>`$(){}\n\r#@‘’‚‛“”„]|\\(?!['"])|'[^'‘’‚‛]*'|"(?:[^"$`\\“”„]|\\(?!"))*\"""")
# the text of a commit message given as a here-document whose end word is quoted, or as a PowerShell here-string: nothing in it runs. The first
# line that is the end word ends it, so no such line may stand before the last one.
FIXED_TEXT = {"bash": re.compile(r"\"\$\(cat <<-?[ \t]*(['\"])(\w+)\1[ \t]*\r?\n(?:(?![ \t]*\2[ \t]*\r?\n)[^\n]*\n)*[ \t]*\2[ \t]*\r?\n?[ \t]*\)\""),
              "powershell": re.compile(r"@'[ \t]*\r?\n(?:(?!'@)[^\n]*\n)*'@")}


def words_of(line):
    try:
        return shlex.split(line.replace("\\", "/"))
    except ValueError:
        return []


def parts_of(line):
    """The commands of a line that joins them with && ; or a line break; None when it holds more than plain words."""
    parts, at = [""], 0
    while at < len(line):
        piece = PIECE.match(line, at)
        if piece:
            parts[-1], at = parts[-1] + piece.group(), piece.end()
        elif line.startswith("&&", at) or line[at] in ";\n":
            parts, at = parts + [""], at + (2 if line[at] == "&" else 1)
        elif line[at] == "\r":
            at += 1
        else:
            return None
    return [p.strip() for p in parts if p.strip()]


def plain_command(line):
    """Is this a command that only looks, saves, or repairs the guard?"""
    words = words_of(line)
    if not words or SECRET.search(line) and words[0] not in ("git",):
        return False
    name, rest = re.sub(r"\.exe$", "", words[0].rsplit("/", 1)[-1].lower()), words[1:]
    if name in LOOKING:  # what a wildcard or a search of a whole folder shows is not in the line
        return name not in SHOWS or not any(re.search(r"[*?\[]", w) or re.fullmatch(r"-\w*[rR]\w*|--(?:dereference-)?recursive", w) for w in rest)
    if name == "git":
        while rest[:1] in (["-C"], ["--no-pager"]):
            rest = rest[2:] if rest[0] == "-C" else rest[1:]
        if rest[:1] and rest[0] in GIT_LOOKS:
            return not SECRET.search(line) and not any(w.startswith(("--output", "--ext-diff", "--textconv")) for w in rest)
        # git takes a shortened --amend and --no-verify too; -n in a group of letters is --no-verify
        return rest[:1] in (["add"], ["commit"]) and not any(re.match(r"--(?:am|no-v)", w) or re.fullmatch(r"-[a-zA-Z]*n[a-zA-Z]*", w) for w in rest)
    if re.fullmatch(r"py|python[0-9.]*", name):
        rest = [w for k, w in enumerate(rest) if not re.fullmatch(r"-[IuBE]+|-X|-3[0-9.]*", w) and not (w == "utf8" and k and rest[k - 1] == "-X")]
        if len(rest) != 2 or rest[1] != "--restore":
            return False
        try:
            return pathlib.Path(rest[0]).resolve() == pathlib.Path(__file__).resolve()
        except (OSError, ValueError):
            return False
    return False


def small_check(call):
    """May this call run while the guard is broken? Only what is known to read, save or repair."""
    if not isinstance(call, dict):
        return False
    tool, given = call.get("tool_name"), call.get("tool_input") if isinstance(call.get("tool_input"), dict) else {}
    if tool in READING:
        return not any(SECRET.search(str(given.get(k) or "")) for k in ("file_path", "notebook_path", "path", "glob") + (("pattern",) if tool == "Glob" else ()))
    if tool in ("Write", "Edit", "MultiEdit"):
        return bool(SAVED.fullmatch(str(given.get("file_path") or "").replace("\\", "/").rsplit("/", 1)[-1]))
    if tool in ("Bash", "PowerShell") and isinstance(given.get("command"), str) and not given.get("run_in_background"):
        if len(given["command"]) > LONGEST:
            return False
        parts = parts_of(FIXED_TEXT["bash" if tool == "Bash" else "powershell"].sub("'text'", given["command"]))
        if call.get("agent_id") and "--restore" in given["command"]:
            return False  # the Director repairs
        return bool(parts) and all(plain_command(p) for p in parts)
    return False


def way_out():
    return (f"讀檔、存進度（git add、git commit、RESUME_STATE.md）照常。修復：python -I -X utf8 \"{pathlib.Path(__file__).resolve().as_posix()}\" --restore"
            "（換回上一個好的版本），由總監執行，使用者不用動手，修好再照原樣做一次。修不好就告訴使用者守門壞了，不要換別的寫法做同一件事。")


def instead(raw, argv, why, late=None):
    """(exit, stdout, stderr) in place of a guard that is broken, or that has no answer after LATE seconds."""
    try:
        call = json.loads(raw)  # bytes: json knows a byte order mark and UTF-16
    except (UnicodeDecodeError, ValueError):
        call = None
    form = (argv[argv.index("--hook-format") + 1] if "--hook-format" in argv[:-1] else "exit2") if "--hook" in argv else ""
    if small_check(call):
        text = f"hook_guard reminder [HOOK_ERROR]: 守門的檢查壞了（{why}），這次沒有查到；只是讀取、存進度或修復，所以照做。{way_out()}"
        if late is not None:
            text = f"hook_guard reminder [HOOK_BUSY]: 守門 {late:g} 秒內沒有查完，這次沒有查到；只是讀取、存進度或修復，所以照做。"
        return 0, (text if form in ("exit2", "json") else json.dumps({"hookSpecificOutput": {"hookEventName": "PreToolUse", "additionalContext": text}})) + "\n", ""
    text = f"BLOCKED by hook_guard [HOOK_ERROR]: 守門的檢查壞了（{why}），這個動作沒有檢查過，所以先停。{way_out()}"
    if late is not None:
        text = (f"BLOCKED by hook_guard [HOOK_BUSY]: 守門 {late:g} 秒內沒有查完，這個動作還沒執行。這不是不准：電腦忙的時候照原樣再做一次就好；"
                "要刪很大的資料夾，先點名裡面的一個子資料夾；很長的指令先存成腳本檔再跑。連續三次都這樣就回報總監。")
    if form == "pretool-json":
        return 0, json.dumps({"hookSpecificOutput": {"hookEventName": "PreToolUse", "permissionDecision": "deny", "permissionDecisionReason": text}}) + "\n", ""
    if form == "json":
        return 0, json.dumps({"decision": "block", "reason": text}) + "\n", ""
    return 2, "", text + "\n"


def stand_in(raw, argv, why):
    code, out, err = instead(raw, argv, why)
    sys.stdout.write(out)
    sys.stderr.write(err)
    return code


def start(argv, raw, folder=HERE):
    """(exit, stdout, stderr) of hook_guard.py in this process; (None, why, "") when it is broken."""
    old = sys.argv, sys.stdin, sys.stdout, sys.stderr
    out, err = (io.TextIOWrapper(io.BytesIO(), encoding="utf-8", errors="replace", newline="\n") for _ in range(2))
    path = folder / "hook_guard.py"
    try:
        sys.argv, sys.stdin, sys.stdout, sys.stderr = [str(path), *argv], io.TextIOWrapper(io.BytesIO(raw), encoding="utf-8"), out, err
        spec = importlib.util.spec_from_file_location("dw_hook_guard_main", path)
        module = sys.modules["dw_hook_guard_main"] = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(module)
        code = module.main()
        why = f"結束碼 {code}"
    except SystemExit as error:
        code, why = (0 if error.code in (0, None) else None), " ".join(str(error.code).split())[:200]
    except BaseException as error:  # noqa: BLE001 - whatever it is, nobody looked at the call
        code, why = None, f"{type(error).__name__}: {' '.join(str(error).split())[:200]}"
    finally:
        for stream in (out, err):
            stream.flush()
        sys.argv, sys.stdin, sys.stdout, sys.stderr = old
    said = [s.buffer.getvalue().decode("utf-8", "replace") for s in (out, err)]
    if code not in (0, 2):
        return None, why if why != "2" else " ".join(said[1].split())[-200:], ""
    return code, said[0], said[1]


def works(folder):
    """Does the guard in FOLDER let `git status` through and stop `git push`? Asked in an empty folder: no yes of the user counts there."""
    def asked(command, place):
        try:
            done = subprocess.run([sys.executable, "-I", "-X", "utf8", str(folder / "hook_guard.py"), "--rules", str(folder / "guard_rules.json"), "--mode", "block"],
                                  input=json.dumps({"tool_name": "Bash", "tool_input": {"command": command}, "cwd": place}), capture_output=True, cwd=place,
                                  encoding="utf-8", errors="replace", timeout=120, env=dict(os.environ, DW_HOOK_SAMPLE="1"))
        except (OSError, subprocess.SubprocessError):
            return None
        return done.returncode, "HOOK_ERROR" in done.stdout + done.stderr
    place = tempfile.mkdtemp()
    try:
        return asked("git status", place) == (0, False) and asked("git push origin main", place) == (2, False)
    finally:
        shutil.rmtree(place, ignore_errors=True)


def sha(data):
    return hashlib.sha256(data).hexdigest()


def installed_files(folder):
    """{name: sha256} of INSTALL_MANIFEST.json, or {}."""
    try:
        files = json.loads((folder / "INSTALL_MANIFEST.json").read_text(encoding="utf-8")).get("files")
    except (OSError, ValueError, AttributeError):
        return {}
    if isinstance(files, list):
        files = {f.get("path"): f.get("sha256") for f in files if isinstance(f, dict)}
    return {k: v for k, v in (files or {}).items() if isinstance(k, str) and isinstance(v, str)}


def from_git(folder, name, revision):
    try:
        done = subprocess.run(["git", "-C", str(folder), "show", f"{revision}:./{name}"], capture_output=True, timeout=60)
    except (OSError, subprocess.SubprocessError):
        return None
    return done.stdout if done.returncode == 0 else None


def backup_number(folder):
    """6.0.0 (KI-422): which backup is the last one, as install.py wrote it down; 0: made by an older version."""
    try:
        return int(json.loads((folder / "BACKUP_ORDER.json").read_text(encoding="utf-8"))["number"])
    except (OSError, ValueError, KeyError, TypeError):
        return 0


def restore(folder=HERE):
    """(exit, lines)."""
    if works(folder):
        return 0, ["RESTORE: OK the guard answers right, nothing changed"]
    backups = sorted(folder.parent.glob(f"{folder.name}.bak-*"), key=lambda p: (backup_number(p), p.stat().st_mtime), reverse=True)
    lines, stamp = [], time.strftime("%Y%m%d-%H%M%S")
    trial = folder.parent / f"{folder.name}.trial-{stamp}"
    try:  # 1. the same version, with the damaged files put back
        wanted = installed_files(folder)
        names = [n for n in wanted if not (folder / n).is_file() or sha((folder / n).read_bytes()) != wanted[n]] if wanted else [
            p.name for p in folder.iterdir() if p.suffix in (".py", ".json") and p.name != "selftest.py"]
        fixed = {}
        for name in names:
            found = [from_git(folder, name, "HEAD"), *((b / name).read_bytes() for b in backups if wanted and (b / name).is_file())]
            data = next((d for d in found if d is not None and (not wanted or wanted[name] in (sha(d), sha(d.replace(b"\r\n", b"\n")), sha(d.replace(b"\r\n", b"\n").replace(b"\n", b"\r\n"))))), None)
            if data is not None and not ((folder / name).is_file() and (folder / name).read_bytes().replace(b"\r\n", b"\n") == data.replace(b"\r\n", b"\n")):
                fixed[name] = data
        sources = [("the installed version", folder, fixed)] if fixed else []
        for title, source, files in sources + [(b.name, b, {}) for b in backups]:
            shutil.copytree(source, trial, ignore=shutil.ignore_patterns("__pycache__"))
            for name, data in files.items():
                (trial / name).parent.mkdir(parents=True, exist_ok=True)
                (trial / name).write_bytes(data)
            if works(trial):
                broken = folder.parent / f"{folder.name}.broken-{stamp}"
                folder.rename(broken)
                trial.rename(folder)
                return 0, lines + [f"RESTORE: OK from {title}" + (f": {', '.join(sorted(files))}" if files else ""), f"the broken folder is kept: {broken}"]
            lines.append(f"~ {title} does not work either")
            shutil.rmtree(trial, ignore_errors=True)  # our own copy
    except OSError as error:
        lines.append(f"~ {type(error).__name__}: {error}")
    finally:
        shutil.rmtree(trial, ignore_errors=True)
    return 1, lines + ["RESTORE: FAIL 沒有找到好的版本，什麼都沒改：告訴使用者守門壞了，用原來的安裝檔重裝一次"]


def main():
    argv = sys.argv[1:]
    if argv[:1] in (["-h"], ["--help"]):
        print(__doc__)
        return 0
    if argv == ["--restore"]:
        code, lines = restore()
        print("\n".join(lines))
        return code
    answer_by = ANSWER_BY
    if "--answer-by" in argv[:-1]:
        at = argv.index("--answer-by")
        try:
            answer_by = max(0.05, float(argv[at + 1]))
        except ValueError:
            pass  # a number nobody can read: the usual time
        del argv[at:at + 2]
    raw = sys.stdin.buffer.read()
    once, streams = threading.Lock(), (sys.stdout, sys.stderr)

    def answer(code, out, err):
        for stream, text in zip(streams, (out, err)):
            stream.write(text)
            stream.flush()
        return code

    def late():
        """The guard still works on it: answer now, and end without waiting for it. What it prints later goes nowhere (start gave it streams of its own)."""
        said = instead(raw, argv, "", late=answer_by)
        if once.acquire(blocking=False):  # else the guard has its answer
            os._exit(answer(*said))
    timer = threading.Timer(answer_by, late)
    timer.daemon = True
    timer.start()
    code, out, err = start(argv, raw)
    if not once.acquire(blocking=False):
        threading.Event().wait()  # late() is writing its answer and ends this process
    timer.cancel()
    return answer(*(instead(raw, argv, out) if code is None else (code, out, err)))


if __name__ == "__main__":
    for stream in (sys.stdout, sys.stderr):
        stream.reconfigure(encoding="utf-8", errors="replace")
    sys.exit(main())

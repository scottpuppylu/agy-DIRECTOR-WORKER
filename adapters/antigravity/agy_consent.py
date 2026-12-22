"""The user's yes to deleting files, for Antigravity (6.0.0, KI-372): base consent.py plus one more kind of action.

  agy_consent.py messages | grant | read | done | status ...        as tools/consent.py, same options
  agy_consent.py grant --session ID --message ID --context ID -- rm -r old_data notes.txt

What the program checks are facts, never what a sentence means; the director reads that (no list of yes and no words):
1. every item the command deletes stands by name in the question the user answered (--context, --list, the options of an
   ask_question card) or in his own words; one item more and the record does not cover it;
2. his answer came after the question;
3. what he said since is shown to the director and read before the command runs; and the items did not change since.
A line of the project's rules file releases nothing here: which line speaks of which action is one check the base makes for
every platform (audit finding 23: any line at all released `rm -r evidence`).

agy_guard.py asks released(). A yes takes away only the general "do not delete" (G10, D04, DW6): protected folders, secrets,
rule files and the reference check (delete_guard.py --record) keep their say.
"""
import json
import os
import pathlib
import shlex
import sys

HERE = pathlib.Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
import agy_common as _COMMON  # noqa: E402

MOST = 20000  # files looked at for "did it change"; more is not known, so it never matches


def base(name):
    return _COMMON.load_base_tool(name, here=HERE, prefix="_agy_consent_")


def state(path):
    """What is at PATH now (files, bytes, newest change), or None when it is not there or cannot be read in full."""
    try:
        info = os.lstat(path)
        count, size, newest = 1, info.st_size, info.st_mtime_ns
        if os.path.isdir(path) and not os.path.islink(path):
            def stop(error):
                raise error
            for folder, dirs, files in os.walk(path, onerror=stop):
                for name in dirs + files:
                    info = os.lstat(os.path.join(folder, name))
                    count, size, newest = count + 1, size + info.st_size, max(newest, info.st_mtime_ns)
                if count > MOST:
                    return None
        return f"{count}/{size}/{newest}"
    except OSError:
        return None


def deletion(hg, rules, line, shell, cwd):
    """(action, "") of a line that is one plain delete command with every item written out; (None, what to change) for another
    form of a delete; (None, "") for anything else."""
    home = hg.rule_path(str(pathlib.Path.home()), None)
    line = line.strip()
    commands = list(hg.simple_commands(hg.FD_DUP.sub(" ", line), shell))
    named = hg.delete_targets(rules, commands, cwd, home)
    if not named:
        return None, ""
    if len(commands) != 1 or any(c in line for c in "\n<>$`") or any(full is None for _, full in named):
        return None, "刪檔的同意只能對應一行單獨的刪除指令，每一項都寫出名字（不用 *、變數、管線，也不和別的指令寫在同一行）"
    names = list(dict.fromkeys(full.rstrip("/") for _, full in named))
    at = {name: state(name) for name in names}
    if None in at.values():
        return None, f"沒有這一項，或檔案太多、讀不到，看不出刪的是什麼：{next(n for n in names if at[n] is None)}"
    called, folder = {}, cwd or os.getcwd()
    for word, full in named:
        short = word.rstrip("/").removeprefix("./")
        inside = os.path.relpath(word, folder).replace("\\", "/") if os.path.isabs(word) and hg.rule_path(folder, None) in full else short
        ways = {w for w in (short, inside) if any(c.isalnum() for c in w)}  # `.` in a sentence names nothing
        called.setdefault(full.rstrip("/"), []).extend([full.rstrip("/") + "/", *ways, *(w + "/" for w in ways)])
    return {"kind": "files", "gone": True, "hard": True, "folder": folder, "repo": hg.common_dir(folder), "remote": None, "url": None,
            "names": names, "called": called, "at": at, "text": " ".join(line.split())}, ""


def extended(consent, hg=None, rules=None):
    """The base consent module CONSENT, also for deleting files."""
    git_action, git_differs = consent.resolve, consent.differs

    def resolve(words, cwd):
        guard = hg or base("hook_guard")
        table = rules or guard.load_rules(str(_COMMON.find_base_tools(HERE) / "guard_rules.json"))
        action, why = deletion(guard, table, " ".join(shlex.quote(w) for w in words), "bash", cwd)
        if why:
            raise consent.NoConsent(why)
        return action or git_action(words, cwd)

    def differs(grant, action):
        if action["kind"] != "files":
            return git_differs(grant, action)
        moved = [n for n in action["names"] if grant["action"]["at"].get(n) != action["at"][n]]
        return f"{'、'.join(moved)} 在核准後有變動：先告訴使用者現在有什麼，再重新記錄" if moved else None

    consent.resolve, consent.differs = resolve, differs
    return consent


# ---- the guard's question ----

def released(hg, rules, line, shell, call, consent):
    """((action text, the user's words, when), "") when this deletion may go, else (None, why); (None, "") for a line that deletes
    nothing. consent: a function that gives the base module set up for this conversation (reading the log takes time)."""
    action, why = deletion(hg, rules, line, shell, call.get("cwd") if isinstance(call.get("cwd"), str) else None)
    if not action:
        return None, why
    module = extended(consent(), hg, rules)
    found, why = module.check(action, call)
    if found:
        return (action["text"], " ".join(found["message"]["text"].split())[:200], found["message"].get("at")), ""
    tool = f"python -I -X utf8 \"{pathlib.Path(__file__).as_posix()}\""
    return None, (f"{why}。刪檔：每一項都要列在問使用者的那則訊息裡，他在那之後回答，再用 {tool} grant --session {call.get('session_id')} --message <他那則> "
                  f"--context <你問的那則> -- {action['text']} 記下來（編號用 {tool} messages --session {call.get('session_id')} 看）")


def main(argv=None):
    return extended(base("consent")).main(list(sys.argv[1:] if argv is None else argv))


if __name__ == "__main__":
    sys.exit(main())

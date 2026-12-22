"""The user's yes to deleting files, for Antigravity (6.0.0, KI-372): base consent.py plus one more kind of action.

  agy_consent.py messages | grant | read | done | status ...        as tools/consent.py, same options
  agy_consent.py grant --session ID --message ID --context ID -- rm -r old_data notes.txt
  agy_consent.py project-rule --rule GEMINI.md:12 -- rm notes.txt    the project's own rules file says how it is done here

What the program checks are facts, never what a sentence means; the director reads that (no list of yes and no words):
1. every item the command deletes stands by name in the question the user answered (--context, --list, the options of an
   ask_question card) or in his own words; one item more and the record does not cover it;
2. his answer came after the question;
3. what he said since is shown to the director and read before the command runs; and the items did not change since.
This is the default. A project whose own rules file says it another way is followed: the director names the line, the
program checks that the line is there, and each use is one rule_override line in the action log.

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

RULES_FILE = "agy_project_rules.json"  # next to the consent records of the project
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


# ---- the project's own way ----

def rule_line(consent, cwd, where):
    """(root, FILE:LINE, text) of a line of a rules file of the project CWD is in; NoConsent when there is none."""
    refused, hg = consent.NoConsent, base("hook_guard")
    root = pathlib.Path(hg.git_text(str(cwd), "rev-parse", "--show-toplevel") or cwd).resolve()
    name, _, number = str(where).rpartition(":")
    path = (root / name).resolve()
    if not name or not number.isascii() or not number.isdigit() or root not in path.parents \
            or not base("rule_change").is_project_rule_file(path.relative_to(root).as_posix()):
        raise refused("--rule 要寫成 檔名:行號，檔案是這個專案自己的規則檔（GEMINI.md、AGENTS.md、.agent/rules/*.md…）")
    try:
        lines = path.read_text(encoding="utf-8-sig").splitlines()
    except (OSError, ValueError) as error:
        raise refused(f"讀不到 {name}（{type(error).__name__}）") from None
    text = lines[int(number) - 1].strip() if 0 < int(number) <= len(lines) else ""
    if not text:
        raise refused(f"{name} 第 {number} 行沒有字")
    return root, f"{path.relative_to(root).as_posix()}:{number}", text


def kept_rules(consent, cwd):
    try:
        rows = json.loads((consent.home(cwd) / RULES_FILE).read_text(encoding="utf-8"))["rows"]
        return [r for r in rows if isinstance(r, dict)]
    except (OSError, ValueError, KeyError, TypeError):
        return []


def follow_rule(words, cwd, where):
    """Record that the project's rule at WHERE decides this deletion."""
    consent = extended(base("consent"))
    action = consent.resolve(words, cwd) if words else {"kind": ""}
    if action["kind"] != "files":
        raise consent.NoConsent("project-rule 只用在刪檔案；其他動作照常用 grant")
    root, place, text = rule_line(consent, cwd, where)
    path = consent.home(cwd) / RULES_FILE
    path.parent.mkdir(parents=True, exist_ok=True)
    _COMMON.write_json_atomic(path, {"rows": [*kept_rules(consent, cwd), {"names": action["names"], "root": str(root), "rule": place, "text": text}][-200:]})
    return place, text


def by_project_rule(consent, action):
    """(FILE:LINE, its text) recorded for these items and still there word for word, or None."""
    for row in reversed(kept_rules(consent, action["folder"])):
        try:
            if set(action["names"]) <= set(row["names"]) and rule_line(consent, action["folder"], row["rule"])[1:] == (row["rule"], row["text"]):
                return row["rule"], row["text"]
        except (consent.NoConsent, KeyError, TypeError):
            continue
    return None


# ---- the guard's question ----

def released(hg, rules, line, shell, call, consent):
    """((action text, the user's words, when, None), "") or ((action text, FILE:LINE, None, its text), "") when this deletion may go, else (None, why); (None, "") for a line that deletes
    nothing. consent: a function that gives the base module set up for this conversation (reading the log takes time)."""
    action, why = deletion(hg, rules, line, shell, call.get("cwd") if isinstance(call.get("cwd"), str) else None)
    if not action:
        return None, why
    module = extended(consent(), hg, rules)
    rule = by_project_rule(module, action)
    if rule:
        return (action["text"], rule[0], None, rule[1]), ""
    found, why = module.check(action, call)
    if found:
        return (action["text"], " ".join(found["message"]["text"].split())[:200], found["message"].get("at"), None), ""
    tool = f"python -I -X utf8 \"{pathlib.Path(__file__).as_posix()}\""
    return None, (f"{why}。刪檔：每一項都要列在問使用者的那則訊息裡，他在那之後回答，再用 {tool} grant --session {call.get('session_id')} --message <他那則> "
                  f"--context <你問的那則> -- {action['text']} 記下來（編號用 {tool} messages --session {call.get('session_id')} 看）；"
                  f"專案的規則檔對刪檔另有寫法就照專案的：{tool} project-rule --rule <檔名:行號> -- {action['text']}")


def main(argv=None):
    argv = list(sys.argv[1:] if argv is None else argv)
    if argv[:1] != ["project-rule"]:
        return extended(base("consent")).main(argv)
    sys.stdout.reconfigure(encoding="utf-8")
    options = argv[:argv.index("--")] if "--" in argv else argv
    value = lambda name, other: options[options.index(name) + 1] if name in options[:-1] else other
    consent = base("consent")
    try:
        place, text = follow_rule(argv[len(options) + 1:], value("--cwd", os.getcwd()), value("--rule", ""))
    except consent.NoConsent as error:
        print(f"CONSENT: REFUSED {error}")
        return 1
    print(f"CONSENT: PROJECT_RULE {place}「{text[:200]}」\n  這次刪除照專案的規則做，會記一筆 rule_override")
    return 0


if __name__ == "__main__":
    sys.exit(main())

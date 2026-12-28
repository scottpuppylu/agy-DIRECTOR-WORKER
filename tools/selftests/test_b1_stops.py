"""6.0.0: the right things stop, normal work does not: real examples and one bad twin for each."""


def b1_hook(folder, tool, given, *more, profile="director", mode="remind", **call):
    """(does it stop, what was said) of the installed hook for one call in FOLDER."""
    call = dict({"hook_event_name": "PreToolUse", "session_id": "b1-session-1", "tool_name": tool, "tool_input": given, "cwd": str(folder)}, **call)
    code, out = f520_hook("hook_guard.py", call, "--profile", profile, "--mode", mode, *more)
    return code == 2, out


def test_b1_error_action_is_no_file(tmp):
    """`-ErrorAction SilentlyContinue`: the value is no path. As a destination it hid the file that was written."""
    guard = load_tool_240("hook_guard")

    def writes(line):
        return [w for n, r in guard.simple_commands(line, "powershell") for w in guard.written_words(n, r, str(tmp))]
    for line, want in (("Copy-Item a.txt b.txt -ErrorAction SilentlyContinue", ["b.txt"]), ("Copy-Item -ErrorAction Stop a.txt b.txt", ["b.txt"]),
                       ("copy a.txt b.txt -ea 0", ["b.txt"]), ("Move-Item a.txt b.txt -WarningAction Ignore -Force", ["a.txt", "b.txt"]),
                       ("Set-Content b.txt x -Encoding utf8 -ErrorAction SilentlyContinue", ["b.txt"]),
                       ("New-Item -ErrorAction SilentlyContinue -ItemType Directory b", ["b"]), ("Copy-Item a.txt b.txt -ErrorVar x", ["b.txt"])):
        got = writes(line)
        check(f"b1 ps: {line}", got == want, got)
    code, out = f520_hook("hook_guard.py", {"hook_event_name": "PreToolUse", "session_id": "b1-session-1", "tool_name": "PowerShell", "cwd": str(tmp),
                                            "tool_input": {"command": "Copy-Item new.py ~/.claude/dw/tools/hook_guard.py -ErrorAction SilentlyContinue"}},
                          "--profile", "worker", "--mode", "block")
    check("b1 ps: the guard's own file is still seen behind -ErrorAction", code == 2, out)


def test_b1_what_goes_with_a_repo(tmp):
    """KI-376: a folder that holds a .git folder. Two worktrees stood on one of those once, and its commits were nowhere else. 6.1.0 (KI-632): on a busy computer git was
    not done in the 2 seconds a hook has for this; here it takes as long as it takes."""
    scope, guard = load_tool_240("check_scope"), load_tool_240("hook_guard")
    origin, base, _ = rel_origin(tmp, "b1_376")
    (base / "all").mkdir()
    clean = rel_clone(origin, base / "all" / "clean")
    plain = base / "plain"
    plain.mkdir()

    def note_of(folder):
        with own_clock():
            return scope.repo_note(folder)
    check("b1 376: a clean pushed clone and a plain folder bring no line", note_of(clean) is None and note_of(plain) is None, note_of(clean))
    rel_git(clean, "worktree", "add", "-q", "-b", "inside", str(base / "all" / "inside"))
    check("b1 376: a worktree that goes with it is no loss elsewhere", "工作夾" not in str(note_of(base / "all")), note_of(base / "all"))
    rel_git(clean, "worktree", "add", "-q", "-b", "side", str(base / "side"))
    rel_commit(clean, "1.1.0")
    rel_write(clean / "a.txt", "changed\n")
    note = str(note_of(base / "all"))
    check("b1 376: worktrees elsewhere, commits and changes are named", all(w in note for w in ("1 個工作夾", "side", "1 個提交沒推", "release 1.1.0", "沒提交的修改")), note)
    call = {"session_id": "s1", "cwd": str(base), "tool_name": "Bash", "tool_input": {}}
    def first_try(takes):
        with own_clock(lambda argv: takes):
            return " ".join(guard.released(call, "rm -r all", "bash", data=guard.load_rules(str(TOOLS / "guard_rules.json")))[2])
    notes = first_try(0)
    check("b1 376: the first try says it", "1 個提交沒推" in notes, notes)
    notes = first_try(1.5)  # a second and a half for each question, and there are two seconds for all of them
    check("b1 376: git is slow: the first try says that not all was looked at", "沒有查完" in notes, notes)


def test_b1_the_talk_is_kept(tmp):
    """KI-353: notes in the memory folder are written; the record of a conversation beside it is not changed or deleted, by any way of doing it."""
    folder = pathlib.Path.home() / ".claude" / "projects" / "some-project"
    talk, note = (folder / "0000.jsonl").as_posix(), (folder / "memory" / "note.md").as_posix()
    bad = [("Write", {"file_path": talk, "content": "x"}), ("Edit", {"file_path": talk, "old_string": "a", "new_string": "b"}), ("Bash", {"command": f"rm '{talk}'"}),
           ("Bash", {"command": f"echo x > '{talk}'"}), ("PowerShell", {"command": f"Remove-Item '{talk}'"})]
    good = [("Write", {"file_path": note, "content": "x"}), ("Edit", {"file_path": note, "old_string": "a", "new_string": "b"}), ("Read", {"file_path": talk}), ("Bash", {"command": f"wc -l '{talk}'"})]
    for want, calls in ((True, bad), (False, good)):
        for tool, given in calls:
            for profile in ("worker", "director"):
                stopped, out = b1_hook(tmp, tool, given, profile=profile)
                check(f"b1 353: {profile} {tool} {'stops' if want else 'goes on'}: {str(given)[-60:]}", stopped == want, out[-300:])


def test_b1_rulings(tmp):
    """The Director's rulings of 12-22 that no other group holds: which lasting yes can be recorded (2), three candidates and no way round them with a reason
    (4), a level for every order (12). The others: the cell ki408, scratch files ki369, no words no yes ki352, orders b1_orders, a level nobody can read ki411, broken checks b1_broken_guard."""
    tmp = tmp / "own_rul"  # its own folder: it leaves a state folder behind
    tmp.mkdir(exist_ok=True)
    k, _ = p520_consent(tmp, "b1_rulings")
    yes = [k.user("以後都不用問我：推 main、發版、刪 feature-x、改設定、強制推送、清掉 build 資料夾")]
    (pathlib.Path(k.repo) / "build").mkdir(exist_ok=True)
    can = ("git push origin main", "gh release create v2 --notes x", "git branch -D feature-x")
    never = ("git push --force origin main", "git filter-branch --all", "rm -rf build", "git clean -fdx", "git reset --hard HEAD~1", "git config --unset core.hooksPath")
    got = {command: k.grant(yes, command, always=True) for command in can + never}
    check("b1 ruling 2: what may be asked once and for all", not any(got[c] for c in can), {c: got[c] for c in can})
    check("b1 ruling 2: what is asked every time or never recorded", all(got[c] for c in never), {c: got[c] for c in never})

    (pathlib.Path(k.repo) / "unsaved.txt").write_text("x\n", encoding="utf-8")
    kept = next(p for p in pathlib.Path(k.repo).iterdir() if p.is_file() and p.name != "unsaved.txt")
    kept.write_bytes(kept.read_bytes() + b"changed\n")
    yes = [k.user("可以，git clean -fdx 和 git reset --hard HEAD~1 都做")]
    once = {command: k.grant(yes, command) for command in ("git clean -fdx", "git reset --hard HEAD~1")}
    check("b1: git clean and reset --hard are not released by a yes for one time either, as 5.1.0", all(once.values()), once)
    for command in once:
        stopped, out = b1_hook(tmp, "Bash", {"command": command}, profile="director", cwd=str(k.repo))
        check(f"b1: {command} stops and says what to do instead", stopped and "存檔點" in out and "同意了也不由 AI 做" in out, out[-600:])

    def order(name, text):
        return _write_text(tmp / f"b1_{name}.md", text)
    expect("b1 ruling 4: three candidates", "gate_check.py", 0, "--order", order("three", pa400_order()), says="OK")
    expect("b1 ruling 4: two and a good reason", "gate_check.py", 1, "--order", order("two", pa400_order(rows=2) + "\n候選較少的理由：領域很窄，只找到兩個。\n"), says="✗ PRIOR_ART_TOO_THIN")
    whole = (TOOLS / "samples" / "order_research_good.md").read_text(encoding="utf-8")
    for level, want in (("Standard", 0), ("Small", 1), ("", 1)):
        expect(f"b1 ruling 12: the level is {level or 'left out'}", "gate_check.py", want, "--order", order("level_" + (level or "none"), whole.replace("GOVERNANCE     = Standard", f"GOVERNANCE     = {level}")))

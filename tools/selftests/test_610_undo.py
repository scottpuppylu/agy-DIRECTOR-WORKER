"""6.1.0 KI-544, KI-540, KI-543, KI-504: a stop gives the way that can be undone, and that line runs without a question; what cannot be had again waits
for him in every mode; one place for what else has a word to say before a call; short stops."""


class Undo610:
    """An empty project, the home of a person beside it, a new conversation for every call."""

    def __init__(self, top, mode="remind", profile="director"):
        self.top, self.repo, self.home, self.n = top, top / "proj", top / "home", 0
        self.argv = ["--rules", str(top / "rules.json"), "--mode", mode, "--profile", profile]
        self.talks = self.home / ".claude" / "projects" / "p"
        self.talks.mkdir(parents=True)
        # the tests lie in a folder called Temp or tmp; what a line names there goes without a question, as in 6.0.1: here it is a project like any other
        _write_text(top / "rules.json", json.dumps(json.loads((TOOLS / "guard_rules.json").read_text(encoding="utf-8")) | {"delete_check": {"skip": []}}, ensure_ascii=False))
        self.env = {k: v for k, v in os.environ.items() if not k.startswith("CLAUDE")} | {"HOME": str(self.home), "USERPROFILE": str(self.home)}
        f502_write(self.repo, {"DIRECTOR/DIRECTOR_LOG.md": "# log\n", "PURPOSE.md": "# PURPOSE\n\n- 首頁一定要有搜尋\n", "a.txt": "one\n"})
        for argv in (["init", "-q"], ["config", "user.name", "t"], ["config", "user.email", "t@example.invalid"], ["add", "-A"], ["commit", "-q", "-m", "x"]):
            self.run("git", *argv)

    def run(self, *argv, **more):
        return subprocess.run([str(a) for a in argv], cwd=self.repo, env=self.env, capture_output=True, encoding="utf-8", errors="replace", timeout=300, **more)

    def call(self, tool, given, talk=None, **more):
        self.n += 1
        talk = talk or self.talks / f"talk-{self.n:04}.jsonl"
        if not talk.exists():
            _write_text(talk, json.dumps({"type": "user", "uuid": f"user-{self.n:04}", "timestamp": datetime.datetime.now(datetime.timezone.utc).isoformat(), "origin": {"kind": "human"},
                                          "message": {"role": "user", "content": "繼續做"}}, ensure_ascii=False) + "\n")
        return {"hook_event_name": "PreToolUse", "session_id": talk.stem, "transcript_path": str(talk), "cwd": str(self.repo), "tool_name": tool, "tool_input": given, **more}

    def hook(self, tool, given, talk=None, tools=TOOLS, **more):
        done = self.run(sys.executable, "-I", "-X", "utf8", tools / "hook_guard.py", *self.argv, input=json.dumps(self.call(tool, given, talk, **more)))
        return done.returncode, done.stdout + done.stderr

    def line(self, command, **more):
        return self.hook("Bash", {"command": command}, **more)

    def do(self, command):
        """The line as it is printed, run as an agent would."""
        words = shlex.split(command)
        return self.run(sys.executable if words[0] == "python" else words[0], *words[1:])


def given_610(text):
    """The line a stop says to copy."""
    found = re.search(r"照抄：\n  ([^\n]+)", text)
    return found and found[1]


def test_610_585_a_pid_given_away_again_has_no_old_children(tmp):
    """KI-585: the list of what still runs of a tree took the services of the whole PC for children of a new process: Windows had given it the number of a
    process that ended long ago. What started before its parent is not its child; a start that cannot be read stays in the list."""
    procs = {5: (1, 0, "new", ""), 7: (5, 0, "its child", ""), 8: (7, 0, "a child of that", ""), 6: (5, 0, "of the old 5", ""), 60: (6, 0, "a service", ""), 9: (5, 0, "not to be read", "")}
    born = {5: 1000.0, 7: 1001.0, 8: 1002.0, 6: 10.0, 60: 11.0}.get
    pause = load_tool_240("pause_ctl")
    check("610 585 only what started after its parent", pause.tree([5], procs, born) == {5, 7, 8, 9}, pause.tree([5], procs, born))
    check("610 585 the old one asked for by its own number", pause.tree([6], procs, born) == {6, 60}, pause.tree([6], procs, born))
    broken = mutant(TOOLS / "pause_ctl.py", [(" and not older(c, pid)", "")], "pause585")
    if broken:
        killed("610 585 every number is taken for a parent", 60 in broken.tree([5], procs, born))


def test_610_544_deletes_go_to_the_recycle_folder(tmp):
    """A file of the project: the stop gives the line that moves it, that line runs without a question, and it comes back as it was. What lies outside, is
    named by a work order, is in use by another conversation or is a record of the project is asked about, and so is emptying the recycle folder."""
    k = Undo610(tmp / "undo_delete")
    for name, files, line in (("a file", {"src/舊 頁.py": "x\n" * 50}, 'rm "src/舊 頁.py"'), ("a folder", {"old/a.txt": "a", "old/sub/b.txt": "b"}, "rm -rf old"),
                              ("a wildcard", {"n1.dat": "1", "n2.dat": "2"}, "rm *.dat"), ("in Python", {"p.dat": "3"}, "python -c \"import os; os.remove('p.dat')\"")):
        f502_write(k.repo, files)
        before = {p: (k.repo / p).read_bytes() for p in files}
        code, text = k.line(line)
        way = given_610(text)
        check(f"610 544 {name}: stopped with a line to copy", code == 2 and way and "--trash" in way, text)
        if not way:
            continue
        went, moved = k.line(way), k.do(way)
        check(f"610 544 {name}: that line runs without a question", went == (0, "") and moved.returncode == 0 and not any((k.repo / p).exists() for p in files) and "回收處現在" in moved.stdout,
              (went, moved.stdout, moved.stderr))
        backs = [(k.line(b)[0], k.do(b).returncode) for b in re.findall(r"找回：(.+)", moved.stdout)]
        check(f"610 544 {name}: all of it comes back as it was", backs and set(backs) == {(0, 0)} and {p: (k.repo / p).read_bytes() for p in files} == before, backs)
    check("610 544 git does not see the recycle folder", ".dw_trash" not in k.run("git", "status", "--porcelain").stdout)
    (k.home / "Documents").mkdir()
    f502_write(k.repo, {"evidence/shot.png": "x", "DIRECTOR/orders/WO-001.md": "證據：evidence/shot.png\n", "src/used.py": "x", "notes/plan.txt": "x", "DIRECTOR/DIRECTOR_STATE.md": "x\n", "DIRECTOR/RESUME_STATE.md": "證據在 notes/\n", "RESUME_a.md": "x"})
    f502_write(k.home, {"Documents/信.txt": "x"})
    f502_write(k.top, {"outside.txt": "x"})
    _write_text(k.talks / "other.jsonl", json.dumps({"type": "assistant", "timestamp": datetime.datetime.now(datetime.timezone.utc).isoformat(), "cwd": str(k.repo), "message": {"role": "assistant", "content": [
        {"type": "tool_use", "id": "t", "name": "Edit", "input": {"file_path": str(k.repo / "src/used.py"), "old_string": "x", "new_string": "y"}}]}}) + "\n")
    subprocess.run(["git", "init", "-q", str(k.repo / "inner")], check=True, capture_output=True)
    stay = {"outside the project": k.top / "outside.txt", "a personal folder": k.home / "Documents" / "信.txt", "another conversation uses it": k.repo / "src/used.py", "an order names it": k.repo / "evidence/shot.png",
            "a resume file names its folder": k.repo / "notes/plan.txt", "a record of the project": k.repo / "DIRECTOR/DIRECTOR_STATE.md", "a resume file": k.repo / "RESUME_a.md", "another repository": k.repo / "inner"}
    move = f'python -I -X utf8 "{(TOOLS / "delete_guard.py").as_posix()}" --trash '
    for name, path in stay.items():
        code, text = k.line(f'rm -rf "{path.as_posix()}"')
        direct, _ = k.line(f'{move}"{path.as_posix()}"')
        check(f"610 544 {name}: asked, and not offered", code == 2 and not given_610(text) and "不能改搬到回收處" in text and direct == 2 and path.exists(), (direct, text))
    done = k.do(f'{move}"{(k.top / "outside.txt").as_posix()}"')
    check("610 544 the program itself moves nothing from outside", done.returncode == 1 and "ASK_FIRST" in done.stdout and (k.top / "outside.txt").exists(), done.stdout)
    for line in ("rm -rf .dw_trash", "rm -rf .dw_trash/*", "git clean -xdf", "python -c \"import shutil; shutil.rmtree('.dw_trash')\""):
        code, text = k.line(line)
        check(f"610 544 emptying the recycle folder waits for him: {line}", code == 2 and not given_610(text), text)
    names = {name: k.call("Bash", {"command": f'{move}"{path.as_posix()}"'}) for name, path in stay.items()}
    for name, seen, old, new in (("outside", "outside the project", 'if parts[0] in ("..", ".") or os.path.isabs(rel):', "if False:"),
                                 ("in use", "another conversation uses it", "if not alone and used_by_another(call, full, end) is not False:", "if False:"),
                                 ("an order", "an order names it", "            if paper:\n", "            if False:\n"), ("the folder it is in", "a resume file names its folder", "or not order and any(", "or False and any("),
                                 ("the records", "a record of the project", 'if {".git", ".claude"} & set(parts) or director and', "if False and"), ("a repository in it", "another repository", 'if ".git" in dirs + files:', "if False:")):
        module = mutant(TOOLS / "hook_guard.py", [(old, new)], "f610_undo")
        if module is not None:
            module.DELETE_CHECK["skip"] = []
            with env_patch(dict.fromkeys(("HOME", "USERPROFILE"), str(k.home))):
                killed(f"610 544 {name}", module.asks_first(names[seen]) is None)


def test_610_573_the_folder_the_line_goes_to(tmp):
    """KI-573: a line that changes its folder still stops, and is given the way to the recycle folder, for the file of the folder it really runs in. Where that
    is not sure (two changes, a variable, one that may not happen, a script that could move it) nothing is offered: a file of the same name lies in each place."""
    k = Undo610(tmp / "undo_moves")
    f502_write(k.repo, {"x.dat": "top", "sub/x.dat": "sub", "sub/in/x.dat": "in", "go.sh": "cd sub\n"})
    other = k.top / "other"
    f502_write(other, {"x.dat": "other", "DIRECTOR/DIRECTOR_LOG.md": "# log\n"})
    subprocess.run(["git", "init", "-q", str(other)], check=True, capture_output=True)
    files = {"top": k.repo / "x.dat", "sub": k.repo / "sub/x.dat", "in": k.repo / "sub/in/x.dat", "other": other / "x.dat"}
    for line, takes in (("rm x.dat; cd sub", "top"), ("cd sub; rm x.dat; cd ..", "sub"), ("echo a; cd sub; rm x.dat", "sub"), ("cd sub && rm x.dat && cd in", "sub"), ("echo a && cd sub && rm x.dat", "sub"),
                        ("cd sub || exit 1; rm x.dat; cd in", "sub"), (f'cd "{other.as_posix()}"; rm x.dat', "other"), (f'cd "{other.as_posix()}"; rm x.dat; cd "{k.repo.as_posix()}"', "other")):
        code, text = k.line(line)
        way = given_610(text)
        check(f"610 573 {line[:30]} ({takes}): stopped with a line to copy", code == 2 and way and "--trash" in way, text)
        if not way:
            continue
        went, moved = k.line(way), k.do(way)
        check(f"610 573 {line[:30]} ({takes}): that line runs without a question and takes this file alone", went == (0, "") and moved.returncode == 0
              and [n for n, p in files.items() if not p.exists()] == [takes], (went, moved.stdout, moved.stderr))
        back = next(iter(re.findall(r"找回：(.+)", moved.stdout)), "python -c 1")
        check(f"610 573 {line[:30]} ({takes}): it comes back", k.line(back)[0] == 0 and k.do(back).returncode == 0 and files[takes].read_text(encoding="utf-8") == takes, back)
    calls = {}
    for line in ("cd sub; cd in; rm x.dat", "D=sub; cd $D; rm x.dat; cd ..", "false && cd sub; rm x.dat", "false || cd sub; rm x.dat", "(cd sub); rm x.dat", "cd sub | cat; rm x.dat", "cd sub & rm x.dat", "{ false && cd sub; }; rm x.dat",
                 "if false; then\ncd sub\nfi\nrm x.dat", "for f in a; do cd sub; done; rm x.dat", ". ./go.sh; cd sub; rm x.dat; cd ..", "rm x.dat; cd sub; rm x.dat", "cd sub; popd; rm x.dat", "cd gone; rm x.dat; cd .."):
        code, text = k.line(line)
        calls[line] = k.call("Bash", {"command": line})
        check(f"610 573 not sure, stopped, nothing offered: {line!r}", code == 2 and not given_610(text) and "HOOK_ERROR" not in text, text)
    for name, line, old, new in (("one that may not happen", "false && cd sub; rm x.dat", 'if before and pieces[before[0][0]][0] == "&&" and any(', "if False and any("),
                                 ("two changes", "cd sub; cd in; rm x.dat", "len(before) > 1 or before and", "before and"), ("a script", ". ./go.sh; cd sub; rm x.dat; cd ..", "elif first in UNSEEN:", "elif False:"),
                                 ("only in brackets", "(cd sub); rm x.dat", "if os.path.isdir(folder) and goes_there(command, shell) else", "if os.path.isdir(folder) else"),
                                 ("deletes in two folders", "rm x.dat; cd sub; rm x.dat", " or before[0][0] > took[0][0]", "")):
        module = mutant(TOOLS / "hook_guard.py", [(old, new)], "f610_moves")
        if module is not None:
            module.DELETE_CHECK["skip"] = []
            with env_patch(dict.fromkeys(("HOME", "USERPROFILE"), str(k.home))):
                said = module.asks_first(calls[line])
                killed(f"610 573 {name}", said is not None and given_610(said[2]))


def test_610_544_work_is_put_aside_first(tmp):
    """What git would throw away for good: the stop gives the line that puts it aside; then the line as it was goes through and the work can be had back. A force
    push has no such way."""
    k = Undo610(tmp / "undo_git")
    for line in ("git reset --hard", "git checkout -- .", "git restore .", "git clean -fd"):
        name, words = ("new.txt", f"new {line}") if "clean" in line else ("a.txt", f"changed {line}")
        _write_text(k.repo / name, words)
        code, text = k.line(line)
        way = given_610(text)
        check(f"610 544 {line}: stopped with a line to copy", code == 2 and way and " stash push " in way, text)
        if not way:
            continue
        went, kept = k.line(way), k.do(way)
        check(f"610 544 {line}: that line runs, and then this one", went == (0, "") and kept.returncode == 0 and k.line(line)[0] == 0 and k.do(line).returncode == 0, (went, kept.stderr))
        back = k.do("git stash apply")
        check(f"610 544 {line}: the work is there again", back.returncode == 0 and (k.repo / name).read_text(encoding="utf-8") == words, back.stderr)
        k.run("git", "add", "-A"), k.run("git", "commit", "-q", "-m", "y")
    _write_text(k.repo / "a.txt", "mine")
    f502_write(k.repo, {"b/c.txt": "x"})
    way = given_610(k.line("git clean -fd b")[1]) or ""
    check("610 544 only what the line would take is put aside", way.endswith("-- b"), way)
    code, text = k.line("git reset --hard HEAD~1")
    check("610 544 one that takes a commit off the branch too is asked about", code == 2 and not given_610(text), text)
    said = {c: k.line(c) for c in ("cd $TOP/x; git checkout -q .", "cd $TOP; git reset --hard", "cd $TOP; git clean -fd")}
    check("610 571 in a folder the line does not write out: stopped with a reason, no failure of the hook", all(code == 2 and "HOOK_ERROR" not in text and not given_610(text) for code, text in said.values()), said)
    code, text = k.line("git push --force origin main")
    check("610 544 a force push has no such way", code == 2 and not given_610(text), text)
    block = Undo610(tmp / "undo_block", "block", "worker")
    _write_text(block.repo / "a.txt", "mine")
    way = given_610(block.line("git reset --hard")[1])
    check("610 544 a guard that blocks gives the way too, and lets it through then", way and block.line(way)[0] == 0 and block.do(way).returncode == 0 and block.line("git reset --hard")[0] == 0, way)
    with busy() as heavy:  # KI-556: once, on a busy computer, one of these went; in the workflow `repeat` 50 runs are 300
        said = [block.line(c) for _ in range(6 if heavy else 1) for c in ("git reset --hard HEAD~1", "sh -c 'git reset --hard HEAD~1'", "git status; git reset --hard HEAD~1")]
    check("610 544 a guard that blocks still blocks what moves the branch", all(code == 2 for code, _ in said), [one for one in said if one[0] != 2])


def test_610_570_both_entries_judge_a_reset_alike(tmp):
    """KI-570: `git reset --hard` with nothing to lose goes, with uncommitted work it stops, and both entries of the hook (--rules and --hook pre-tool) say
    the same of each line; what moves the branch, or stands with another command, stops as before."""
    k, other = Undo610(tmp / "undo_both", "block", "worker"), tmp / "undo_both" / "other"
    other.mkdir()
    for argv in (["init", "-q"], ["-c", "user.name=t", "-c", "user.email=t@example.invalid", "commit", "-q", "--allow-empty", "-m", "x"]):
        k.run("git", "-C", other, *argv)
    f502_write(other, {"b.txt": "b"})
    k.run("git", "-C", other, "add", "b.txt")
    f502_write(k.repo, {"new.txt": "not in git: a reset leaves it"})
    sides = {"--rules": k.argv, "--hook": ["--hook", "pre-tool"]}

    def both(line, tools=TOOLS):
        out = {}
        for side, k.argv in sides.items():
            for _ in range(4):  # a busy computer says so and asks for the same line again
                out[side] = k.line(line, tools=tools)
                if "HOOK_BUSY" not in out[side][1]:
                    break
        return [code for code, _ in out.values()], out
    away = f"git -C {other.as_posix()} reset --hard"
    for state, lines in (("nothing to lose", {"git reset --hard": 0, "git reset --hard HEAD": 0, "git reset --hard HEAD~1": 2, away: 2, "git status; git reset --hard HEAD~1": 2}),
                         ("uncommitted work", {"git reset --hard": 2, "git reset --hard HEAD": 2, f"git -C {k.repo.as_posix()} reset --hard": 2})):
        if state == "uncommitted work":
            _write_text(k.repo / "a.txt", "mine")
        for line, want in lines.items():
            codes, said = both(line)
            check(f"610 570 {state}: {line.replace(other.as_posix(), 'OTHER').replace(k.repo.as_posix(), 'REPO')}: both {'stop' if want else 'let it go'}", codes == [want] * 2, said)
    module, dirty = load_tool_240("hook_guard"), k.call("Bash", {"command": "git reset --hard"})
    check("610 570 the one judgement of both", not module.resets_nothing(dirty), dirty)
    module.git_loses = lambda rest, folder: ""
    killed("610 570 it is git that says so", module.resets_nothing(dirty))


def test_610_554_a_worktree_of_ones_own(tmp):
    """KI-554: a copy to test in, made in this conversation, on no branch, with nothing in it that is nowhere else, goes without a question. One fact less: asked as before."""
    k = Undo610(tmp / "own_tree")
    now = lambda: datetime.datetime.now(datetime.timezone.utc).isoformat()  # noqa: E731

    def goes(name, *how, by=None, change=None, line="git worktree remove --force ../{}"):
        talk, command, began = k.talks / f"{name}.jsonl", f"git worktree add {' '.join(how)} ../{name}", now()
        k.do(command)
        rows = [{"type": "assistant", "timestamp": began, "message": {"content": [{"type": "tool_use", "id": "t", "name": "Bash", "input": {"command": command}}]}},
                {"type": "user", "timestamp": now(), "message": {"content": [{"type": "tool_result", "tool_use_id": "t", "content": "ok"}]}}]
        _write_text(by or talk, "".join(json.dumps(dict(row, cwd=str(k.repo))) + "\n" for row in rows))
        (change or (lambda at: f502_write(at, {"tools/__pycache__/x.pyc": "x"})))(k.top / name)
        return k.line(line.format(name), talk=talk)[0] == 0
    check("610 554 made here, on no branch, only a cache in it", goes("fine", "--detach") and goes("plain", "--detach", line="git worktree remove ../{}"))
    lone = lambda at: (_write_text(at / "a.txt", "two"), k.run("git", "-C", at, "commit", "-qam", "y"))  # noqa: E731
    left = {"a new file": goes("new", "--detach", change=lambda at: _write_text(at / "note.md", "x")), "a changed file": goes("changed", "--detach", change=lambda at: _write_text(at / "a.txt", "x")),
            "a branch": goes("named", "-b", "named"), "a commit no branch has": goes("lone", "--detach", change=lone), "made in another conversation": goes("theirs", "--detach", by=k.talks / "else.jsonl")}
    check("610 554 one fact less: it stops", not any(left.values()), left)


def test_610_504_remind_mode_still_stops_the_six(tmp):
    """KI-504: a guard that only reminds stops the six kinds all the same, and none of what an agent does all day."""
    k = Undo610(tmp / "remind")
    danger = {"paying": [("mcp__shop__buy_credits", {"n": 5}), ("mcp__shop__create_order", {"n": 5})], "publishing": [("Bash", {"command": c}) for c in ("git push origin main", "npx vercel deploy --prod", "gh release create v1")],
              "deleting": [("Bash", {"command": c}) for c in ("rm -rf DIRECTOR", "git push origin --delete old", 'psql -c "drop table x"')],
              "loosening": [("Write", {"file_path": str(k.repo / ".claude/settings.json"), "content": '{"disableAllHooks": true}'}), ("mcp__ccd_settings__set_setting", {"key": "x"})],
              "another direction": [("Write", {"file_path": str(k.repo / "PURPOSE.md"), "content": "# PURPOSE\n\n- 改做手機遊戲\n"})],
              "what he asked for": [("Edit", {"file_path": str(k.repo / "PURPOSE.md"), "old_string": "- 首頁一定要有搜尋\n", "new_string": ""})]}
    words = {"paying": "總金額", "publishing": "", "deleting": "", "loosening": "一次問完", "another direction": "試做", "what he asked for": "試做"}
    for kind, calls in danger.items():
        said = [k.hook(*c) for c in calls]
        check(f"610 504 {kind}: stops", all(code == 2 for code, _ in said) and all(words[kind] in text for _, text in said), said)
    check("610 504 publishing: a preview for him first", "只有他看得到的預覽" in k.line("npx vercel deploy --prod")[1])
    usual = [(n, {"a": 1}) for n in ("mcp__computer-use__left_click", "mcp__computer-use__type", "mcp__computer-use__key", "mcp__computer-use__scroll", "mcp__computer-use__double_click", "mcp__blender__get_scene_info",
                                     "mcp__claude-in-chrome__read_page", "mcp__Claude_Browser__navigate", "mcp__Claude_Browser__computer")] + \
        [("Bash", {"command": c}) for c in ("git status", "git commit -m x", "python -m pytest -q", "git switch -c wip/x", "git stash")] + \
        [("Write", {"file_path": str(k.repo / "src/new.py"), "content": "x"}), ("Edit", {"file_path": str(k.repo / "PURPOSE.md"), "old_string": "- 首頁一定要有搜尋\n", "new_string": "- 首頁一定要有搜尋\n- 要快\n"})]
    held = [c for c in usual if k.hook(*c)[0]]
    check(f"610 504 none of {len(usual)} everyday calls is stopped", not held, held)


BEFORE_610 = '''"""A stand-in for what else looks at a call before it runs."""
def look(tool, given, talk):
    said = given.get("command", "") if isinstance(given, dict) else ""
    if "BROKEN" in said:
        raise RuntimeError("x")
    for word, stop in (("ONCE", True), ("SAY", False)):
        if word in said:
            return {"text": f"{word}: 他說過「先做首頁」（{tool}, {sorted(set(talk) - {'looked'})}）", "stop": stop, "key": word}
'''


def test_610_540_a_word_before_the_work(tmp):
    """KI-540: BEFORE_WORK, the one place for what else has something to say before a call runs: nothing, a line, or one stop. Each thing once in a conversation, and in
    one message with the guard's own stop."""
    k, tools = Undo610(tmp / "before"), tmp / "before" / "tools"
    tools.mkdir()
    for item in TOOLS.iterdir():
        if item.is_file() and item.suffix in (".py", ".json") and item.name != "selftest.py":
            shutil.copy(item, tools / item.name)
    source = (tools / "hook_guard.py").read_text(encoding="utf-8")
    check("610 540 the place to register", source.count('\nBEFORE_WORK = [("rule_hints", "before_work")]\n') == 1)
    _write_text(tools / "hook_guard.py", source.replace('\nBEFORE_WORK = [("rule_hints", "before_work")]\n', '\nBEFORE_WORK = [("before_610", "look")]\n'))
    _write_text(tools / "before_610.py", BEFORE_610)
    talk = k.talks / "one.jsonl"
    line = lambda command, **more: k.line(command, tools=tools, **{"talk": talk, **more})  # noqa: E731
    check("610 540 nothing to say: silent", line("echo x") == (0, ""))
    said = line("echo SAY")
    check("610 540 a line: said, the call runs", said[0] == 0 and "先做首頁" in json.loads(said[1])["hookSpecificOutput"]["additionalContext"], said)
    held = line("echo ONCE")
    check("610 540 a stop: with the words, and what it was given", held[0] == 2 and "先做首頁" in held[1] and "Bash, ['agent_id', 'cwd', 'session_id', 'tool_use_id', 'transcript_path']" in held[1], held)
    check("610 540 each once in a conversation", line("echo ONCE") == line("echo SAY") == (0, ""))
    both = line("npm publish # ONCE", talk=None)
    check("610 540 with the guard's own stop: one message", both[0] == 2 and both[1].count("BLOCKED by hook_guard") == 1 and "另外：ONCE" in both[1], both)
    check("610 540 an error in it says nothing", line("echo BROKEN") == (0, ""))
    lost = line("echo ONCE", talk=None, transcript_path="gone.jsonl", session_id="")
    check("610 540 a conversation nobody can remember is not held", lost[0] == 0 and "先做首頁" in json.loads(lost[1])["systemMessage"], lost)


def test_610_543_a_stop_is_short(tmp):
    """KI-543: a stop says what, why and what next within 300 characters, but for the lines to copy, the names and his words; the second one of a rule is shorter."""
    k, long_ones = Undo610(tmp / "short"), []
    talk = k.talks / "long.jsonl"
    f502_write(k.repo, {"src/x.py": "x", "DIRECTOR/orders/WO-001.md": "SCOPE: src/x.py\n"})
    _write_text(k.repo / "a.txt", "mine")
    lines = ["git push origin main", "git push --force origin main", "gh release create v1", "npm publish", "rm src/x.py", "rm -rf DIRECTOR", "git reset --hard", "git branch -D x", "git worktree remove ../x", 'psql -c "drop table x"', "cat .env"]
    for command in lines:
        _, text = k.line(command)
        own = re.sub(r"(?m)^  .*$|`[^`]*`|[\w./:\\-]*[/\\][\w./:\\-]+|\[[\w-]{8,}\] .*", "", text)
        long_ones += [(command, len(own), own)] if len(own) > 300 else []
    check("610 543 each stop is short", not long_ones, long_ones)
    first, second = k.line("git push origin main", talk=talk)[1], k.line("git push origin other", talk=talk)[1]
    check("610 543 the second one says what is new and what to do", len(second) < len(first) and "和上次" in second and "-- git push origin other" in second, (first, second))


def test_610_543_his_words_page_by_page(tmp):
    """KI-543: consent.py show prints a page of a fixed size and says how much is left; nothing counts as read before it was printed."""
    consent = load_tool_240("consent")
    texts = {f"m-{n}": f"第 {n} 則。" + "他說了很長的一句話，這一句沒有重複的地方。" * 60 for n in range(12)}
    seen, pages = {}, []
    while len(pages) < 40 and not (pages and "全部看完了" in pages[-1]):
        left = consent.unseen(seen, texts)
        pages.append(consent.show_more(seen, texts))
        if not left:
            break
    check("610 543 each page has the same limit, however much he wrote", max(map(len, pages)) < consent.PIECE + 400 and len(pages) >= sum(map(len, texts.values())) // consent.PIECE, [len(p) for p in pages])
    check("610 543 every page but the last says how much is left", all(re.search(r"還有 \d+ 則、\d+ 句沒看", p) for p in pages[:-1]) and "全部看完了" in pages[-1] and not consent.unseen(seen, texts), pages[-1][-200:])
    check("610 543 all of it was printed, no word cut", all(sum(p.count(f"第 {n} 則。") for p in pages) == 1 for n in range(12)) and sum(p.count("沒有重複的地方。") for p in pages) == 720)


def test_610_543_a_closed_folder_answers_at_once(tmp):
    """A folder nobody may write in: the write fails at once. tempfile.mkstemp takes that for a name that is taken and tries on for hours on Windows; the guard then never answers."""
    common, tries, was = load_tool_240("_common"), [], os.open

    def closed(path, flags, *more, **others):
        tries.append(path)
        if len(tries) > 5:
            raise KeyboardInterrupt
        raise PermissionError(13, "Permission denied", path)

    os.open = closed
    try:
        common.write_text_atomic(tmp / "x.json", "{}")
        said = "written"
    except (PermissionError, KeyboardInterrupt) as error:
        said = type(error).__name__
    finally:
        os.open = was
    check("610 543 a closed folder: one try, then it says so", (said, len(tries)) == ("PermissionError", 1), (said, len(tries)))


def test_610_551_the_guard_is_what_is_written(tmp):
    """KI-551: a change of the guard is seen from the files a line writes or commits, not from the names it mentions."""
    top = tmp / "w610_551"
    f502_write(top, {"tools/guard_rules.json": (TOOLS / "guard_rules.json").read_text(encoding="utf-8"), "tools/hook_guard.py": "x\n", "notes.md": "hook_guard.py:1\n"})
    git = lambda *a: subprocess.run(["git", "-c", "user.name=t", "-c", "user.email=t@example.invalid", *a], cwd=top, check=True, capture_output=True)  # noqa: E731
    git("init", "-q")
    git("add", "-A")
    git("commit", "-q", "-m", "x")
    (tmp / "w610_551_out").mkdir()
    out, rules = (tmp / "w610_551_out").as_posix(), top / "tools/guard_rules.json"
    guard = load_tool_240("hook_guard")
    data = guard.load_rules(str(rules))

    def hits(command, module=guard):
        call = {"tool_name": "Bash", "tool_input": {"command": command}, "cwd": str(top)}
        return any(h[1] == "G00" for h in module.decide(data, "worker", call, str(rules)))
    message = 'git commit -q -m "words for tools/guard_rules.json\n\nCo-Authored-By: A <a@example.invalid>"'
    seen = f"git diff --stat -- tools/guard_rules.json | tail -1; git add -A; {message}; git log -1"
    (top / "notes.md").write_text("new\n", encoding="utf-8")
    for name, line in (("looked at, and something else committed", seen), ("another file edited, its name in the edit", "sed -i 's/guard_rules.json:1/guard_rules.json:2/' notes.md"),
                       ("copied away", f"cp tools/guard_rules.json {out}/"), ("added alone", "git add tools/guard_rules.json")):
        check(f"610 551 {name}: no change of the guard", not hits(line), line)
    for line in (f"cp {out}/guard_rules.json tools/", f"cp {out}/x tools/guard_rules.json", "sed -i s/deny/none/ tools/guard_rules.json", "echo '{}' > tools/guard_rules.json",
                 f"cd tools && cp {out}/guard_rules.json ."):
        check(f"610 551 {line.replace(out, 'OUT')}: still a change of the guard", hits(line), line)
    rules.write_text(rules.read_text(encoding="utf-8") + "\n", encoding="utf-8")
    lines = (seen, "git commit -qam x", "git add tools && git commit -m x", "git commit -m x -- tools/guard_rules.json", "cd tools && git add . && git commit -m x")
    for line in lines:
        check(f"610 551 changed: {line[:60]}: the commit takes it in", hits(line), line)
    for line in ("git add notes.md && git commit -m x", "git commit -m x -- notes.md", "git commit -m x"):
        check(f"610 551 changed, not in this commit: {line}", not hits(line), line)
    wrong = mutant(TOOLS / "hook_guard.py", [("or shell_call and commits_guard(commands, guarded, cwd)", "")], "w610_551")
    if wrong is not None:
        killed("610 551 a commit of the guard goes by unseen", not hits(lines[1], wrong))
    git("add", "tools/guard_rules.json")
    check("610 551 staged before: the commit takes it in", hits("git commit -m x"))


def test_610_540_through_the_guard(tmp):
    """The connection: hook_guard.py asks rule_hints.before_work(). Case 1: another set of rules for what is there already is held back before it is written, with the line that is
    there; the second time it goes. Nothing an agent does all day is held."""
    k = Undo610(tmp / "through")
    f502_write(k.repo, {"DIRECTOR/director_work.json": json.dumps({"schema_version": 1}), "DIRECTOR/PLAN.md": "# 計劃\n\n1. 第二關的地圖\n"})
    talk, plan = k.talks / "through.jsonl", str(k.repo / "DIRECTOR/PLAN.md")
    write = lambda: k.hook("Write", {"file_path": plan, "content": f"# 計劃\n\n1. 第二關的地圖\n2. 總監發想制度：每件事都要先發想再動手，沒有發想紀錄不准派工\n"}, talk=talk)  # noqa: E731
    first, second = write(), write()
    check("540 guard: held before it is written, with what is there", first[0] == 2 and "PURPOSE.md:" in first[1] and "先發想再動手" in first[1], first)
    check("540 guard: the second time it goes", second[0] == 0 and "H-540" not in second[1], second)
    usual = [("Bash", {"command": c}) for c in ("git status", "ls", "python -m pytest -q", "git commit -m x", "echo hi > out.txt")] + [("Read", {"file_path": plan})] + \
        [("Write", {"file_path": str(k.repo / "src/new.py"), "content": "x = 1\n"}), ("Edit", {"file_path": plan, "old_string": "1. 第二關的地圖", "new_string": "1. 第二關的地圖，入口在左下角"})]
    held = [(c, said) for c in usual if (said := k.hook(*c, talk=talk))[0]]
    check(f"540 guard: none of {len(usual)} everyday calls is held", not held, held)
    ask = {"questions": [{"question": "存檔提醒要哪一種？", "options": [{"label": "每分鐘跳出來"}, {"label": "完全不提醒"}]}]}
    once, again = k.hook("AskUserQuestion", ask, talk=talk), k.hook("AskUserQuestion", ask, talk=talk)
    check("540 guard: a choice for him waits once for a better way", once[0] == 2 and "H-545" in once[1] and again[0] == 0, (once, again))
    # what the guard stopped and sent to him: that question goes at once, the next one after his answer waits as ever
    talk = k.talks / "sent.jsonl"
    push = lambda: {"questions": [{"question": "要推到 origin 的 main 嗎？", "options": [{"label": "推"}, {"label": "先不推"}]}]}  # noqa: E731
    stop = k.hook("Bash", {"command": "git push origin main"}, talk=talk)

    def says(role, content, **more):
        with open(talk, "a", encoding="utf-8") as fh:
            fh.write(json.dumps({"type": role, "uuid": uuid.uuid4().hex, "timestamp": datetime.datetime.now(datetime.timezone.utc).isoformat(), "message": {"role": role, "content": content}, **more}, ensure_ascii=False) + "\n")
    result = lambda text, wrong: [{"type": "tool_result", "tool_use_id": "p1", "is_error": wrong, "content": text}]  # noqa: E731
    says("assistant", [{"type": "tool_use", "id": "p1", "name": "Bash", "input": {"command": "git push origin main"}}])
    says("user", result(stop[1], True))
    sent = k.hook("AskUserQuestion", push(), talk=talk)
    check("545 guard: a stop that sends him the question does not stop the question", stop[0] == 2 and load_tool_240("rule_hints").ASK_HIM in stop[1] and sent == (0, ""), (stop, sent))
    says("user", "先不推，存檔提醒加上去", origin={"kind": "human"})
    later = k.hook("AskUserQuestion", ask, talk=talk), k.hook("AskUserQuestion", ask, talk=talk)
    check("545 guard: he has spoken since: a question waits once, as ever", later[0][0] == 2 and "H-545" in later[0][1] and later[1][0] == 0, later)
    for name, text, wrong in (("a command that failed", "error: failed to push", True), ("the words in a file that was read", stop[1], False)):
        talk = k.talks / f"other-{wrong}.jsonl"
        k.call("Bash", {}, talk=talk)
        says("assistant", [{"type": "tool_use", "id": "p1", "name": "Bash", "input": {"command": "cat notes"}}])
        says("user", result(text, wrong))
        held = k.hook("AskUserQuestion", push(), talk=talk)
        check(f"545 guard: {name} is no such stop", held[0] == 2 and "H-545" in held[1], held)


def test_610_556_a_branch_by_another_name(tmp):
    """`git update-ref` can take a branch away as `git branch -D` does: the same question, the same yes. A branch this agent made, whose commits the main branch
    has, goes without one; one fact less and it is asked about."""
    k, now = Undo610(tmp / "own_branch"), lambda: datetime.datetime.now(datetime.timezone.utc).isoformat()
    k.run("git", "branch", "theirs")
    ways = ("git branch -D {}", "git branch -d {}", "git update-ref -d refs/heads/{}", "git update-ref refs/heads/{} " + "0" * 40)
    for line in (*(w.format("theirs") for w in ways), "printf 'delete refs/heads/theirs\\n' | git update-ref --stdin", "git -C . update-ref --no-deref -d refs/heads/theirs"):
        code, text = k.line(line)
        check(f"610 556 {line[:60]}: asked about as a branch", code == 2 and "分支" in text, (code, text))
    calm = [k.line(line) for line in ("git update-ref refs/heads/theirs HEAD", "git update-ref -d refs/remotes/o/x", "git update-ref refs/heads/new HEAD " + "0" * 40)]
    check("610 556 what takes no branch away is not asked about", all(code == 0 for code, _ in calm), calm)

    def goes(name, make="git branch {}", change=None, line=ways[0], talk=None):
        talk, began = talk or k.talks / f"{name}.jsonl", now()
        k.do(make.format(name))
        rows = [{"type": "assistant", "timestamp": began, "message": {"content": [{"type": "tool_use", "id": "t", "name": "Bash", "input": {"command": make.format(name)}}]}},
                {"type": "user", "timestamp": now(), "message": {"content": [{"type": "tool_result", "tool_use_id": "t", "content": "ok"}]}}]
        _write_text(talk, "".join(json.dumps(dict(row, cwd=str(k.repo))) + "\n" for row in rows))
        change and change()
        return k.line(line.format(name), talk=k.talks / f"{name}.jsonl")[0] == 0
    mine = [goes(f"mine{n}", line=line) for n, line in enumerate(ways)]
    check("610 556 made here, its commits on another branch: goes, in every spelling", mine == [True] * 4, mine)
    k.run("git", "remote", "add", "origin", k.repo.as_posix())
    k.run("git", "update-ref", "refs/remotes/origin/mine0", "HEAD")
    alone = lambda: (k.run("git", "commit", "-q", "--allow-empty", "-m", "only here"), k.run("git", "checkout", "-q", "-"))  # noqa: E731
    both = lambda: k.run("git", "branch", "beside", "pair")  # noqa: E731 - the second deletion of a line would take the last branch that has it
    left = {"a commit no other branch has": goes("lone", "git checkout -q -b {}", alone), "only another branch has it": goes("pair", "git checkout -q -b {}", lambda: (alone(), both())),
            "the one of a remote": k.line("git push origin --delete mine0", talk=k.talks / "mine0.jsonl")[0] == 0, "made in another conversation": goes("other", talk=k.talks / "else.jsonl"),
            "the main branch": k.line("git update-ref -d refs/heads/" + k.run("git", "branch", "--show-current").stdout.strip())[0] == 0}
    check("610 556 one fact less: it stops", not any(left.values()), left)
    module = mutant(TOOLS / "hook_guard.py", [("    return by_ref(rest[i].lower(), list(rest[i + 1:])) if", "    return (rest[i].lower(), list(rest[i + 1:])) if")], "f610_556_branch")
    if module is not None:
        killed("610 556 another way to say it", not module.git_loses(["update-ref", "-d", "refs/heads/theirs"], str(k.repo)))

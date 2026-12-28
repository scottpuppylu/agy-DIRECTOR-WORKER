"""6.1.0 KI-598: a project that was opened through a link (a junction, a symlink) or by a short name (8.3) is the same project. The program knows it by its
whole name and a call names its files by the other one: compared as written they were strangers, and what depends on it did not happen, unsaid."""


def through_short(path):
    """PATH by its short name, or None where there is none."""
    if os.name != "nt":
        return None
    import ctypes
    room = ctypes.create_unicode_buffer(600)
    ctypes.windll.kernel32.GetShortPathNameW(str(path), room, 600)
    return pathlib.Path(room.value) if room.value and room.value.lower() != str(path).lower() else None


def through_project(tmp, name, files=None, conf=None, git=False):
    """(the project by its whole name, {how it was opened: its name then}, what unmakes the links): whole, a link to it, a link to a folder in it, short."""
    base = pathlib.Path(os.path.realpath(tmp)) / name
    top, ways = base / "real" / "my_long_project", {}
    for rel, text in {"DIRECTOR/DIRECTOR_LOG.md": "# log\n", "DIRECTOR/director_work.json": json.dumps({"schema_version": 1, **(conf or {})}), "src/app.py": "x = 1\n", **(files or {})}.items():
        (top / rel).parent.mkdir(parents=True, exist_ok=True)
        (top / rel).write_text(text, encoding="utf-8")
    if git:
        for words in (("init", "-q"), ("add", "-A"), ("commit", "-q", "-m", "start")):
            git225(top, *words)
    ways["whole"] = top
    for how, leads in (("link", top), ("link to src", top / "src")):
        link = base / how.replace(" ", "_")
        why = ki329_link(link, leads)
        if why:
            skip(f"598 {how}", why)
        else:
            ways[how] = link
    if through_short(top):
        ways["short"] = through_short(top)
    return top, ways


def through_unlink(tmp, name):
    for link in ("link", "link_to_src"):
        ki329_unlink(pathlib.Path(os.path.realpath(tmp)) / name / link)


def test_610_598_the_old_version_is_kept(tmp):
    """A project with no git: what is written over cannot be had back, so the version of before is kept. Through a link nothing was kept and nothing was said."""
    common, now = load_tool_240("_common"), "new words\n"
    top, ways = through_project(tmp, "p598_old", {"away/note.txt": "old words\n", "src/note.txt": "old words\n", ".dw_trash/note.txt": "old words\n"})
    note, away = top / "src/note.txt", top.parent / "away.txt"
    away.write_text("old words\n", encoding="utf-8")
    kept = lambda: [e for e in common.trash_entries(top) if pathlib.PurePath(e["original"]).name.startswith("note.txt.old-")]  # noqa: E731

    def said(hints, how, session, file, call=None):
        cwd = ways[how]
        return hints.before_work(*(call or ("Write", {"file_path": str(file), "content": now})), {"session_id": session, "cwd": str(cwd), "transcript_path": None, "agent_id": None})
    try:
        hints = load_tool_240("rule_hints")
        for how, cwd in ways.items():
            file = cwd / ("note.txt" if how == "link to src" else "src/note.txt")
            for what, call in (("a file tool", None), ("a relative name", ("Edit", {"file_path": file.name if how == "link to src" else "src/note.txt", "old_string": "old", "new_string": "new"})),
                               ("a command", ("Bash", {"command": f"echo new > {'' if how == 'link to src' else 'src/'}note.txt"}))):
                note.write_text("old words\n", encoding="utf-8")
                before, session = len(kept()), f"{how} {what}"
                got = [said(hints, how, session, file, call), said(hints, how, session, file, call)]
                found = kept()[before:]
                check(f"598 opened by {how}, {what}: kept once, nobody is asked", got == [None, None] and len(found) == 1, (got, found))
                check(f"598 opened by {how}, {what}: noted where the file really is", [pathlib.Path(e["original"]).parent for e in found] == [note.parent], found)
                if not found:
                    continue
                note.write_text(now, encoding="utf-8")
                old = cwd / pathlib.Path(found[0]["original"]).name if how == "link to src" else cwd / "src" / pathlib.Path(found[0]["original"]).name
                done = subprocess.run([sys.executable, "-I", "-X", "utf8", str(TOOLS / "delete_guard.py"), "--restore", str(old)], capture_output=True, encoding="utf-8", errors="replace", cwd=cwd, timeout=60)
                back = pathlib.Path(found[0]["original"])
                check(f"598 opened by {how}, {what}: the old words come back beside the new ones", done.returncode == 0 and back.is_file() and back.read_text(encoding="utf-8") == "old words\n"
                      and note.read_text(encoding="utf-8") == now, done.stdout + done.stderr)
                back.unlink(missing_ok=True)
        note.write_text("old words\n", encoding="utf-8")
        before = len(common.trash_entries(top))
        got = [said(hints, "link", "other", f) for f in (away, ways["link"] / ".dw_trash/note.txt", ways["link"] / "src/none.txt") if "link" in ways]
        check("598 a file beside the project, one in the recycle folder and a new one: nothing is kept, as ever", set(got) <= {None} and len(common.trash_entries(top)) == before, got)
        if "link" in ways:
            hints.KEEP_MOST = 1
            got = said(hints, "link", "big", ways["link"] / "src/note.txt")
            check("598 through a link too, one that cannot be kept waits", bool(got) and got["stop"] and "找不回來" in got["text"], got)
            broken = mutant(TOOLS / "rule_hints.py", [("below(top, given_name) if given_name.is_file() else None", "given_name if given_name.is_file() and top in given_name.parents else None")], "p598_old")
            if broken is not None:
                before = len(kept())
                said(broken, "link", "broken", ways["link"] / "src/note.txt")
                killed("598 old version: the names as they are written", len(kept()) == before)
    finally:
        through_unlink(tmp, "p598_old")


def test_610_598_a_name_in_tmp(tmp):
    """Git Bash on Windows: /tmp is the temporary folder of the user. A link there to the project: what is written over is kept, a new tool of the project is one."""
    if os.name != "nt":
        return check("598 /tmp: only Git Bash on Windows has another name for it", load_tool_240("have_it").here("/tmp/x", True) == "/tmp/x", "")
    top, ways = through_project(tmp, "p598_tmp", {"src/note.txt": "old words\n"})
    common, hints, have = load_tool_240("_common"), load_tool_240("rule_hints"), load_tool_240("have_it")
    if "link" not in ways:
        return
    was = {k: os.environ.get(k) for k in ("TEMP", "TMP")}
    write = lambda hints, tool, name: hints.before_work(tool, {"command": f"echo new > {name}"}, {"session_id": f"{tool} {id(hints)}", "cwd": str(top), "transcript_path": None, "agent_id": None})  # noqa: E731
    try:
        os.environ.update(TEMP=str(ways["link"].parent), TMP=str(ways["link"].parent))
        got = write(hints, "Bash", "/tmp/link/src/note.txt")
        found = common.trash_entries(top)
        check("598 /tmp: the old version is kept, nobody is asked", got is None and [pathlib.Path(e["original"]).parent for e in found] == [top / "src"], (got, found))
        write(hints, "PowerShell", "/tmp/link/src/note.txt")
        check("598 /tmp: in PowerShell it is a folder of the disk", len(common.trash_entries(top)) == len(found), common.trash_entries(top))
        new = lambda name, bash=True: [p.name for p in have.new_things({}, f"echo x > {name}", str(top), (top,), bash)]  # noqa: E731
        check("598 /tmp: a new tool of the project, and one that is thrown away", [new("/tmp/link/src/tool.py"), new("/tmp/tool.py"), new("/tmp/link/src/tool.py", False)] == [["tool.py"], [], []],
              [new("/tmp/link/src/tool.py"), new("/tmp/tool.py"), new("/tmp/link/src/tool.py", False)])
        broken = mutant(TOOLS / "rule_hints.py", [(', bool(command) and tool != "PowerShell")', ")")], "p598_tmp")
        if broken is not None:
            write(broken, "Bash", "/tmp/link/src/note.txt")
            killed("598 /tmp: as a folder of the disk", len(common.trash_entries(top)) == len(found))
    finally:
        for key, value in was.items():
            os.environ.pop(key, None) if value is None else os.environ.__setitem__(key, value)
        through_unlink(tmp, "p598_tmp")


def test_610_598_what_is_written_into_the_list(tmp):
    """The to-do list, the plan and the log are looked at when they are written; through a link they were not known for what they are."""
    line = "# R\n\n## TODO\n一段話 - [ ] 存檔 owner=a due=2099-01-01\n"
    top, ways = through_project(tmp, "p598_list", {"DIRECTOR/RESUME_STATE.md": "# R\n", "src/RESUME_STATE.md": "# R\n"}, {"runtime": {"stop_gate": {"todo_file": "RESUME_STATE.md"}}}, git=True)
    try:
        hints = load_tool_240("rule_hints")
        told = {}
        for how, cwd in ways.items():
            if how != "link to src":
                call = {"tool_name": "Write", "session_id": f"s {how}", "cwd": str(cwd), "tool_input": {"file_path": str(cwd / "DIRECTOR/RESUME_STATE.md"), "content": line}}
                told[how] = [x for x in hints.hook_lines("PreToolUse", call, str(cwd)) if "TODO_INLINE" in x]
        check("598 the list is known however the project was opened, in the same words", len(told["whole"]) == 1 and all(x == told["whole"] for x in told.values()), told)
        gate, state, now = load_tool_240("stop_gate"), top / "DIRECTOR/.dw_state", datetime.datetime.now().astimezone()
        check("598 a file of that name in another folder is not the list", gate.written_lines(state, ways.get("link", top) / "src/RESUME_STATE.md", line, now) == [], "")
        broken = mutant(TOOLS / "stop_gate.py", [("rt.whole(path) == rt.whole(place)", "os.path.normcase(os.path.abspath(path)) == os.path.normcase(os.path.abspath(place))")], "p598_list")
        if broken is not None and "link" in ways:
            killed("598 list: the names as they are written", not broken.written_lines(state, ways["link"] / "DIRECTOR/RESUME_STATE.md", line, now))
    finally:
        through_unlink(tmp, "p598_list")


def test_610_598_what_is_work(tmp):
    """What the check before an answer takes for work, from the calls as they are made: the same however the project was opened, for the guard gives it whole names."""
    gate = load_tool_240("stop_gate")
    for name, git in (("p598_git", True), ("p598_plain", False)):
        top, ways = through_project(tmp, name, {"src/guide.md": "# guide\n", "DIRECTOR/TODO.md": "# todo\n", "DIRECTOR/orders/WO-1.md": "# WO\n"}, {"runtime": {"stop_gate": {"todo_file": "TODO.md"}}}, git)
        try:
            (top / "src/app.py").write_text("x = 2\n", encoding="utf-8")
            settings, base = gate.rt.load_runtime(str(top / "DIRECTOR/director_work.json"))
            got, at = {}, datetime.datetime.now(datetime.timezone.utc)
            for how, cwd in ways.items():
                src = "" if how == "link to src" else "src/"
                calls = {rel: ("Write", {"file_path": str(cwd / (src + rel)), "content": "x"}) for rel in ("app.py", "guide.md", "run.log")}
                calls.update({} if how == "link to src" else {rel: ("Write", {"file_path": str(cwd / rel), "content": "x"}) for rel in ("DIRECTOR/TODO.md", "DIRECTOR/orders/WO-1.md")})
                calls["changed, then run"] = ("Bash", {"command": f"sed -i s/1/2/ {src}app.py && python {src}app.py"})
                for what, (tool, given) in calls.items():
                    did = gate.Did(tool, given, at, str(cwd))
                    did.end = at + datetime.timedelta(seconds=5)
                    gate.ASKED.clear()
                    work = gate.Work(settings, base, [did])
                    work.temp = set()  # the tests themselves run in a temporary folder
                    got.setdefault(what, {})[how] = [f.name for f in gate.last_change([did], work)[1]]
            want = {"app.py": ["app.py"], "guide.md": ["guide.md"], "run.log": [], "DIRECTOR/TODO.md": [], "DIRECTOR/orders/WO-1.md": [], "changed, then run": []}
            check(f"598 {name}: the same files are work however it was opened", all(rows == dict.fromkeys(rows, want[what]) for what, rows in got.items()) and set(got) == set(want), got)
        finally:
            through_unlink(tmp, name)


def test_610_598_a_new_tool_of_the_project(tmp):
    """A project that stands in a folder called temp: a new script of it is a new tool, also when it was opened through a link."""
    top, ways = through_project(tmp, "temp")
    try:
        def new(have):
            inside = (top / "DIRECTOR", top)
            made = {how: [p.name for p in have.new_things({"file_path": str(cwd / "n.py"), "content": "x"}, "", str(cwd), inside)] for how, cwd in ways.items()}
            return made, have.new_things({"file_path": str(top.parent / "n.py"), "content": "x"}, "", str(top), inside)
        got, beside = new(load_tool_240("have_it"))
        check("598 a new script of the project is seen however it was opened", all(x == ["n.py"] for x in got.values()), got)
        told = {}
        for how, cwd in ways.items():
            call = {"tool_name": "Write", "session_id": f"s {how}", "cwd": str(cwd), "tool_input": {"file_path": str(cwd / "n.py"), "content": "x = 1\n"}}
            told[how] = len("\n".join(load_tool_240("rule_hints").hook_lines("PreToolUse", call, str(cwd)))) > 800
        check("598 and it brings the list of what is there already", all(told.values()), told)
        check("598 a draft beside it in the temporary folder is not", beside == [], beside)
        broken = mutant(TOOLS / "have_it.py", [("any(below(top, path) for top in inside if top)", "any(pathlib.Path(top) in path.parents for top in inside if top)")], "p598_new")
        if broken is not None and "link" in ways:
            killed("598 new tool: the names as they are written", new(broken)[0]["link"] == [])
    finally:
        through_unlink(tmp, "temp")


def test_610_598_a_rule_that_is_there(tmp):
    """A rule written a second time into a paper of the Director is held back once, also through a link: the paper was known by its whole name only."""
    there = "每天收工前把草地的顏色和參考照片對一次，不像就記下來"
    top, ways = through_project(tmp, "p598_rule", {"DIRECTOR/PLAN.md": f"# 計劃\n\n- {there}\n", "AGENTS.md": "# 規則\n"})
    try:
        def found(have):
            return {how: [(pathlib.Path(p).name, kind, new) for p, kind, new, _ in
                          have.about_to({"file_path": str(cwd / "DIRECTOR/LESSONS.md"), "content": f"# 教訓\n\n- {there}\n"}, "", str(cwd), top / "DIRECTOR", str(cwd))]
                    for how, cwd in ways.items() if how != "link to src"}
        have = load_tool_240("have_it")
        got = found(have)
        check("598 a paper of the Director is one however the project was opened", all(x == [("LESSONS.md", "rule", [f"- {there}"])] for x in got.values()), got)
        held = {}
        for how, cwd in ways.items():
            if how != "link to src":
                (top / "DIRECTOR/talk.jsonl").touch()
                said = load_tool_240("rule_hints").before_work("Write", {"file_path": str(cwd / "DIRECTOR/LESSONS.md"), "content": f"# 教訓\n\n- {there}\n"},
                                                               {"session_id": f"s {how}", "cwd": str(cwd), "transcript_path": str(top / "DIRECTOR/talk.jsonl"), "agent_id": None})
                held[how] = bool(said) and said["stop"] and "HINT H-540" in said["text"] and "PLAN.md:3" in said["text"]
        check("598 and the same rule a second time is held back once", all(held.values()), held)
        cwd = ways.get("link", top)
        other = have.about_to({"file_path": str(cwd / "src/LESSONS.md"), "content": f"- {there}\n"}, "", str(cwd), top / "DIRECTOR", str(cwd))
        check("598 a paper of that name in another folder is not", other == [], other)
        broken = mutant(TOOLS / "have_it.py", [("whole(path.parent) == whole((pathlib.Path(folder) / pattern).parent)", "path.parent == (pathlib.Path(folder) / pattern).parent")], "p598_rule")
        if broken is not None and "link" in ways:
            killed("598 rule: the names as they are written", found(broken)["link"] == [])
    finally:
        through_unlink(tmp, "p598_rule")


def test_610_598_one_way_to_the_whole_name(tmp):
    """The two helpers: what is not there yet, a link in the project, a place nobody can ask about."""
    top, ways = through_project(tmp, "p598_name")
    rt, away = load_tool_240("_runtime"), top.parent / "away"
    away.mkdir()
    try:
        for how, cwd in ways.items():
            real = top / "src" if how == "link to src" else top
            got = [rt.below(top, cwd / "not/yet/there.txt"), rt.whole(cwd / "not/yet/there.txt")]
            check(f"598 opened by {how}: a file that is not there yet", got == [real / "not/yet/there.txt"] * 2, got)
        check("598 beside the project, and the project itself, is not in it", [rt.below(top, p) for p in (away / "a.txt", top, top.parent / "my_long_project2" / "a.txt")] == [None] * 3, "")
        if "link" in ways and not ki329_link(top / "inner", away):
            try:
                got = [rt.below(top, p / "inner/a.txt") for p in (top, ways["link"])]
                check("598 a link in the project is a part of it, by either name", got == [top / "inner/a.txt"] * 2, got)
            finally:
                ki329_unlink(top / "inner")
        gone, asked = pathlib.Path(top.anchor, "no such place 598", "a", "b", "c.txt"), []
        real_path = os.path.realpath

        def refused(path, **more):
            asked.append(str(path))
            raise OSError(64, "the network name is no longer available")
        rt.below(top, gone)
        os.path.realpath = refused
        try:
            got = rt.whole(gone), rt.whole("a\0b"), rt.below(top, gone), rt.below(top, top / "src/app.py")
        finally:
            os.path.realpath = real_path
        check("598 nobody can say: the name as it was given, and no error", got == (gone, pathlib.Path("a\0b"), None, top / "src/app.py"), got)
        check("598 no further than what is there", not any("598" in path and path.endswith(("a", "b")) for path in asked if "\0" not in path), asked)
    finally:
        through_unlink(tmp, "p598_name")

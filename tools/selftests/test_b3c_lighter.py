"""6.0.0 乙3c the same answers with less work (KI-387, 389-391, 393, 401, 407)."""


def test_b3c_no_git_is_not_asked(tmp):
    """KI-387: a folder that git has nothing to say about costs no git process; a bare repository is still asked about, and a machine without
    git can hand over a project that is no checkout (B14)."""
    plain, bare = tmp / "b3c_plain" / "sub", tmp / "b3c_bare"
    plain.mkdir(parents=True)
    for name in ("objects", "refs"):
        (bare / name).mkdir(parents=True)
    (bare / "HEAD").write_text("ref: refs/heads/main\n", encoding="utf-8")
    consent, asked = load_tool_240("consent"), []

    def git(call, **kw):
        asked.append(call[2])
        return types.SimpleNamespace(returncode=0, stdout=str(bare).encode("utf-8"))
    consent.subprocess = types.SimpleNamespace(run=git, SubprocessError=subprocess.SubprocessError)
    check("b3c 387 no repository above: git is not started", consent.git_folder(plain) is None and not asked, asked)
    check("b3c 387 a bare repository: git is asked", consent.git_folder(bare) == bare and asked == [str(bare)], asked)
    handoff = load_tool_240("handoff")
    handoff.shutil = types.SimpleNamespace(which=lambda name: None)

    def none(*a, **k):
        raise FileNotFoundError("git")
    handoff.subprocess = types.SimpleNamespace(run=none)
    check("b3c B14 no git and no checkout: nothing to list", handoff.default_repo(plain) == [])
    (plain.parent / ".git").mkdir()
    try:
        said = handoff.default_repo(plain)
    except handoff.Invalid as error:
        said = str(error)
    check("b3c B14 no git, but it is a checkout: said, not read as clean", "did not start" in str(said), said)


def test_b3c_the_repository_is_found_as_git_finds_it(tmp):
    """KI-387: a checkout, a linked worktree and a submodule (.git is a file there) and folders deep inside them: the answer read from the
    files is git's own; so are the remotes and the addresses a push goes to, asked in one call and once for one line."""
    top, tree, inner = tmp / "b3c_repo", tmp / "b3c_tree", tmp / "b3c_inner"
    deep = pathlib.Path("a 夾/b/c")
    git = lambda where, *a: subprocess.run(["git", "-c", "user.name=t", "-c", "user.email=t@example.invalid", "-c", "protocol.file.allow=always", *a], cwd=where,  # noqa: E731
                                           check=True, capture_output=True, encoding="utf-8").stdout.strip()
    for folder in (inner, top):
        folder.mkdir()
        git(folder, "init", "-q")
        git(folder, "commit", "-q", "--allow-empty", "-m", "x")
    git(top, "submodule", "add", "-q", inner.as_posix(), "sub")
    git(top, "worktree", "add", "-q", str(tree))
    check("b3c 387 .git is a file in both", (tree / ".git").is_file() and (top / "sub/.git").is_file())
    consent, guard = load_tool_240("consent"), load_tool_240("hook_guard")
    consent.subprocess = types.SimpleNamespace(run=lambda *a, **k: 1 / 0, SubprocessError=subprocess.SubprocessError)
    for where in (top, tree, top / "sub"):
        for folder in (where, where / deep):
            folder.mkdir(parents=True, exist_ok=True)
            asked = git(folder, "rev-parse", "--path-format=absolute", "--git-common-dir")
            found = consent.git_folder(folder)
            check(f"b3c 387 found without git: {folder.relative_to(tmp).as_posix()}", found and os.path.samefile(found, asked), f"{found} {asked}")
    for name, url in (("one", "https://example.invalid/a.git"), ("two", "C" + ":/with space/b (push).git"), ("short", "gh" + ":me/c.git")):
        git(top, "remote", "add", name, url)
    git(top, "remote", "set-url", "--add", "--push", "one", "https://example.invalid/push.git")
    git(top, "remote", "set-url", "--add", "--push", "one", "https://example.invalid/second.git")
    git(top, "config", "url.https://example.invalid/.insteadOf", "gh:")
    git(top, "config", "remote.bare.fetch", "+refs/heads/*:refs/remotes/bare/*")
    names = git(top, "remote").split()
    check("b3c 387 the remotes and where a push goes", guard.push_urls(top) == {n: git(top, "remote", "get-url", "--push", n) for n in names} and len(names) == 4, guard.push_urls(top))
    calls, run_ = [], subprocess.run
    guard.subprocess = types.SimpleNamespace(run=lambda a, *b, **k: calls.append(tuple(a)) or run_(a, *b, **k), **{n: getattr(subprocess, n) for n in (
        "SubprocessError", "TimeoutExpired", "DEVNULL")})
    line = "git push one main && git push one dev"
    ask = lambda: guard.released({"tool_name": "Bash", "tool_input": {"command": line}, "cwd": str(top), "session_id": "x"}, line, "bash")  # noqa: E731
    out = ask()
    check("b3c 387 one line: no question twice, and nothing let through", out[0] == line and calls and len(calls) == len(set(calls)), calls)
    before = len(calls)
    ask()
    check("b3c 387 the next line asks again", len(calls) == 2 * before and not guard.ROUND, calls)


def test_b3c_the_projects_own_wake_margin(tmp):
    """KI-323, 乙3a B5: a project whose user said one minute wakes one minute after the reset, in every tool that works it out; without a line of
    the project that says so DW's two minutes hold."""
    top = tmp / "b3c_margin"
    rule = lambda use, source="CLAUDE.md:2": {"rule": "wake_margin", "use": use, "source": source}  # noqa: E731

    def go(*rows, block=None):
        f502_write(top, {"CLAUDE.md": "# 規則\n額度重置後 1 分鐘就醒。\n", "DIRECTOR/director_work.json": json.dumps(
            {"schema_version": 1, "runtime": {"stop_gate": block or {}}, "project_rules": list(rows)})})
        given = ("--config", top / "DIRECTOR/director_work.json", "--now", "2026-12-04T12:00:00Z")
        gate = run("stop_gate.py", "wake", "--window", "5h", "--reset", "2026-12-04T16:00:00Z", *given, cwd=top)[1]
        plan = run("reset_time.py", "--official", "2026-12-04T16:00:00Z", *given, cwd=top)[1]
        return re.search(r"WAKE_AT: \S+T(\d\d:\d\d)", gate).group(1), re.search(r"wake_at=\S+T(\d\d:\d\d)", plan).group(1), gate + LAST_RUN["stderr"]
    check("b3c margin: one minute, as the user said", go(rule("1"))[:2] == ("16:01", "16:01"), go(rule("1")))
    check("b3c margin: it comes before the number of the settings", go(rule("1 分鐘"), block={"wake_margin_min": 10})[:2] == ("16:01", "16:01"))
    check("b3c margin: no such line in the project: DW's own", go(rule("1", "CLAUDE.md:9"))[:2] == ("16:02", "16:03"))
    found = go(rule("0"))
    check("b3c margin: a number that cannot be is said, not used", found[:2] == ("16:02", "16:03") and "WAKE_MARGIN" in found[2], found)


def test_b3c_a_new_conversation_hears_of_the_handover(tmp):
    """B14 (KI-394): the setup that brings the work state back after a restart also wires the handover check of a new conversation. It says
    what does not match, never fails, says nothing to a subagent, and the way back to 5.1.0, which has no such hook, takes it out."""
    top = tmp / "b3c_new_talk"
    files = {f"DIRECTOR/{n}": f"# {n}\n" for n in ("BRIEF.md", "DECISION_REGISTER.md", "RESUME_STATE.md", "PO_PENDING.md", "DIRECTOR_LOG.md")}
    f502_write(top, {**files, "DIRECTOR/INDEX.md": "\n".join(f"- `{n.split('/')[1]}`" for n in files) + "\n", "DIRECTOR/director_work.json": '{"schema_version": 1}',
                     ".gitignore": ".claude/settings.local.json\n"})
    subprocess.run(["git", "init", "-q", str(top)], check=True)
    setup = ("setup_project_settings.py", "--repo", top, "--resume-inject", "DIRECTOR/RESUME_STATE.md")
    code, out = run(*setup, "--apply")
    settings = top / ".claude/settings.local.json"
    if not settings.is_file():
        return check("b3c B14 wired and tried by the setup", False, out)
    entries = json.loads(settings.read_text(encoding="utf-8"))["hooks"]["SessionStart"]
    check("b3c B14 wired and tried by the setup", code == 0 and "handoff=0" in out and [e["matcher"] for e in entries] == ["resume|compact", "startup|clear"], out + json.dumps(entries))
    check("b3c B14 a second run finds it in place", run(*setup)[0] == 0)
    command = shlex.split(entries[1]["hooks"][0]["command"])
    ask = lambda text: subprocess.run(command, input=text, capture_output=True, encoding="utf-8", cwd=top)  # noqa: E731
    talk = lambda who, **more: ask(json.dumps({"hook_event_name": "SessionStart", "source": "startup", "session_id": who, **more}))  # noqa: E731
    first = talk("a")
    check("b3c B14 no handover: nothing is said", first.returncode == 0 and first.stdout.strip() == "", first.stdout + first.stderr)
    run("handoff.py", "export", "--director", top / "DIRECTOR")
    (top / "DIRECTOR/DIRECTOR_LOG.md").write_text("# changed after the export\n", encoding="utf-8")
    check("b3c B14 a subagent hears nothing", talk("b", agent_id="x").stdout.strip() == "")
    second = talk("b")
    check("b3c B14 another conversation hears what does not match, and starts", second.returncode == 0 and "換了人接手" in second.stdout and "STALE" in second.stdout, second.stdout + second.stderr)
    broken = ask("[not json")
    check("b3c B14 a broken input stops nothing", broken.returncode == 0 and "沒跑成" in broken.stdout, broken.stdout + broken.stderr)
    install = load_tool_240("install")
    install.settings_back(TOOLS, top, lambda name: name != "handoff.py", True)
    left = json.loads(settings.read_text(encoding="utf-8"))["hooks"]["SessionStart"]
    check("b3c B14 the way back takes only this one out", [e["matcher"] for e in left] == ["resume|compact"], left)


def test_b3c_usage_is_counted_one_way(tmp):
    """KI-389: usage_report.py and usage_mix.py give the same number of calls and tokens for a session that was forked (its lines are copied into a
    second file) and for a call written on two lines with different numbers."""
    folder = tmp / "b3c_usage" / "proj"
    folder.mkdir(parents=True)

    def line(n, out, tool=None, call=None):
        content = [{"type": "tool_use", "id": f"t{n}", "name": "Read", "input": {"file_path": "a"}}] if tool else [{"type": "text", "text": "x"}]
        return json.dumps({"type": "assistant", "uuid": f"u{n}{out}", "timestamp": f"2026-12-01T10:0{n}:00Z", "message": {"id": call or f"m{n}",
                          "model": "claude-x", "content": content, "usage": {"input_tokens": 10, "cache_read_input_tokens": 1000, "output_tokens": out}}})
    result = json.dumps({"type": "user", "timestamp": "2026-12-01T10:01:30Z", "message": {"content": [{"type": "tool_result", "tool_use_id": "t1", "content": "12345"}]}})
    pressed = json.dumps({"type": "system", "subtype": "compact_boundary", "uuid": "c1", "timestamp": "2026-12-01T10:01:40Z"})
    shared = [line(1, 5), line(1, 70, tool=True), result, pressed]
    (folder / "a.jsonl").write_text("\n".join([*shared, line(2, 7)]) + "\n", encoding="utf-8")
    (folder / "b.jsonl").write_text("\n".join([*shared, line(3, 11)]) + "\n", encoding="utf-8")
    saved = tmp / "b3c_usage" / "out.json"
    code, out = run("usage_report.py", "--root", folder.parent, "--project-dir", "proj", "--json-out", saved)
    got = json.loads(saved.read_text(encoding="utf-8")) if code == 0 else {"totals": {}}
    check("b3c usage: a forked session's calls count once, each with its largest numbers", got["totals"] == {
        "calls": 3, "input": 30, "cache_read": 3000, "cache_create": 0, "output": 88}, out[:600])
    check("b3c usage: so do its tool call, result and compaction", (got.get("tool_calls"), got.get("tool_result_chars"), got.get("compactions"))
          == ({"Read": 1}, {"Read": 5}, 1), out[-600:])
    mix, seen, calls = load_tool_240("usage_mix"), set(), []
    pats = mix.load_patterns()[0]
    for path in sorted(folder.glob("*.jsonl")):
        calls += mix.read_calls(path, pats, seen=seen)[0]
    check("b3c usage: usage_mix.py counts the same", (len(calls), sum(c["ctx"] for c in calls)) == (3, 3030), calls)


def test_b3c_what_the_project_has(tmp):
    """KI-390: one look says of every thing what kind it is, what it is for and whether it is still in use, read from the files; the first look at
    a project that is there already only remembers, later ones say what came and went, once; the Director's answer is kept."""
    top, inventory = tmp / "b3c_map", load_tool_240("check_inventory")
    same = "\n".join(f"value_{n} = compute_{n}(first, second)" for n in range(12))
    f502_write(top, {
        "CLAUDE.md": "# Rules of the game\n", "DIRECTOR/orders/WO-1.md": "# WO-1 fix the bat\n", "DIRECTOR/PLAN.md": "# Plan\n", "DIRECTOR/director_work.json": '{"schema_version": 1}',
        "tools/safety_guard.py": '"""Stops a dangerous command."""\n' + same + "\n", "tools/yearly_restore.sh": "#!/bin/sh\n# restore the backup, once a year\n",
        "tools/new_name.py": '"""Counts things."""\n# 取代：old_count.py\n', "tools/old_count.py": '"""Counts things."""\n# 已被取代：new_name.py\n',
        "tools/kept_name.py": '"""The old name of new_name."""\n# 轉接：new_name.py\n', "archive/notes.md": "# Old notes\n",
        "docs/guide.md": "# Guide\nRun yearly_restore, safety_guard, new_name and kept_name.\n", "tests/test_bat.py": "def test_bat_hits_ball():\n    pass\n", "src/game.cs": "class A {}\n"})
    subprocess.run(["git", "init", "-q", str(top)], check=True)
    look = lambda *more: run("check_inventory.py", "map", "--repo", top, "--director", top / "DIRECTOR", *more)[1]  # noqa: E731
    rows = {r["name"]: (r["kind"], r["state"], bool(r["purpose"])) for r in json.loads(look("--json"))["rows"]}
    check("b3c map: kind, state and purpose of each, from the files", rows == {
        "CLAUDE.md": ("規則", "使用中", True), "DIRECTOR/orders/WO-1.md": ("工單", "使用中", True), "DIRECTOR/PLAN.md": ("清單", "使用中", True),
        "DIRECTOR/director_work.json": ("清單", "使用中", False), "tools/safety_guard.py": ("工具", "使用中", True), "tools/yearly_restore.sh": ("工具", "使用中", True),
        "tools/new_name.py": ("工具", "使用中", True), "tools/old_count.py": ("工具", "已被取代", True), "tools/kept_name.py": ("工具", "轉接", True),
        "archive/notes.md": ("文件", "封存", True), "docs/guide.md": ("文件", "使用中", True), "tests/test_bat.py": ("測試", "使用中", False),
        "tests/test_bat.py::test_bat_hits_ball": ("測試", "使用中", True)}, rows)
    first = look()
    check("b3c map: the first look is one line and says nothing about guards, old names kept or yearly tools", first.count("\n") <= 2 and "WARN" not in first and "FIRST" in first
          and "candidates=0" in first, first)
    f502_write(top, {"tools/second_guard.py": '"""Another check."""\n' + same + "\n", "tools/mystery.py": "x = 1\n", "docs/guide.md": "# Guide\nRun yearly_restore, safety_guard, "
                     "kept_name, second_guard and mystery. See [the list](gone.md).\n"})
    (top / "archive/notes.md").unlink()
    check("b3c map: --look tells what came and went and remembers nothing", "多了 2 項（工具 2），少了 1 項（文件 1）" in look("--look") and "多了 2 項" in look("--look"))
    later = look()
    check("b3c map: what came since, what has no purpose, the same lines, a link to nothing", all(x in later for x in (
        "UNCLASSIFIED 工具 tools/mystery.py", "2 個檔有相同的 12 行：tools/safety_guard.py:2、tools/second_guard.py:2", "gone.md")) and later.count("CANDIDATE") == 2, later)
    again = look()
    check("b3c map: said once", "WARN" not in again and "多了" not in again, again)
    which = re.search(r"CANDIDATE (\w+) 2 個檔", later)[1]
    code, out = run("check_inventory.py", "decided", which, "保留", "兩支守門要能單獨失敗", "--repo", top, "--director", top / "DIRECTOR")
    check("b3c map: the Director's answer is kept and it is not a candidate any more", code == 0 and which not in look("--all") and "decided=1" in look(), out)
    f502_write(top, {"tools/new_name.py": '"""Counts things."""\n', "src/use.py": "import old_count\n"})
    check("b3c map: replaced on one side only, and the old one still used", sum(x in look("--all") for x in ("沒寫「取代：old_count.py」", "已被取代，還有 1 個檔提到它")) == 2, look("--all")[-700:])
    empty = tmp / "b3c_map_empty"
    empty.mkdir()
    check("b3c map: an empty project hears nothing to do", run("check_inventory.py", "map", "--repo", empty)[0] == 3)
    ours, found, _ = inventory.the_map(TOOLS.parent)
    unsaid, open_ones = unanswered_here(TOOLS.parent, [r["name"] for r in ours if not r["purpose"]], found, inventory.answers(TOOLS / "INVENTORY_DECIDED.jsonl"))
    check("b3c map: DW itself has nothing without a kind and a purpose, and an answer for every candidate", len(ours) > 900 and not unsaid and not open_ones, (unsaid, open_ones))


def test_b3c_join_or_new(tmp):
    """KI-390: an order that adds a tool or a test hears which ones like it are there; one line answers; a plain fix or a thing unlike any hears nothing."""
    top, have = tmp / "b3c_join", load_tool_240("have_it")
    f502_write(top, {"tools/check_grass.py": "x\n", "tools/check_fence.py": "x\n", "tests/test_bat.py": "x\n", "src/a.cs": "x\n"})
    order = lambda *scope, more="": "# WO-9 看草\nSCOPE:\n" + "".join(f"- {s}\n" for s in scope) + more  # noqa: E731
    said = have.join_or_new(order("tools/check_grasses.py"), top)
    check("b3c join: the nearest ones of the same kind are named", len(said) == 1 and "tools/check_grass.py" in said[0] and "併入：" in said[0], said)
    check("b3c join: one line answers", have.join_or_new(order("tools/check_grasses.py", more="另開：量的東西不同\n"), top) == [])
    check("b3c join: changing what is there, source code, or a tool unlike any: nothing", [have.join_or_new(order(*s), top) for s in (
        ("tools/check_grass.py",), ("src/b.cs",), ("tools/zzz_pitch_speed_tracker.py",))] == [[], [], []])


def test_b3c_the_same_code_stays_the_same(tmp):
    """KI-389: a few small functions are in two tools on purpose (each tool also runs when it is copied out alone); the copies may not drift apart."""
    import ast  # noqa: PLC0415
    seen = {}
    for path in sorted(TOOLS.glob("*.py")):
        if path.name == "selftest.py":
            continue
        for node in ast.parse(path.read_text(encoding="utf-8")).body:
            if isinstance(node, ast.FunctionDef) and node.name in ("split_cells", "parse_list", "_ready_state_dir", "use_work_temp", "not_utf8"):
                node.body = node.body[1:] if ast.get_docstring(node) else node.body
                seen.setdefault(node.name, {})[path.name] = ast.dump(node)
    check("b3c copies: each of them is there more than once and all are the same", len(seen) == 5 and all(len(v) > 1 and len(set(v.values())) == 1 for v in seen.values()),
          {k: sorted(v) for k, v in seen.items() if len(set(v.values())) != 1 or len(v) < 2})


def test_b3c_branches_are_tried_before_the_merge(tmp):
    """KI-401: which lines of work collide is said before anybody merges, with whom and in which files; nothing of the project changes."""
    top = tmp / "b3c_try"
    f502_write(top, {"a.txt": "one\ntwo\nthree\n", "b.txt": "b\n"})
    git = lambda *args, at=top: subprocess.run(["git", "-C", str(at), "-c", "user.name=t", "-c", "user.email=t@example.invalid", "-c", "commit.gpgsign=false", *args],  # noqa: E731
                                               check=True, capture_output=True, encoding="utf-8").stdout
    git("init", "-q")
    git("add", "-A")
    git("commit", "-qm", "start")
    for name, text in (("line-a", {"a.txt": "ONE\ntwo\nthree\n"}), ("line-b", {"a.txt": "uno\ntwo\nthree\n"}), ("line-c", {"新.txt": "c\n"})):
        git("worktree", "add", "-q", "-b", name, tmp / f"b3c_{name}")
        f502_write(tmp / f"b3c_{name}", text)
        git("add", "-A", at=tmp / f"b3c_{name}")
        git("commit", "-qm", name, at=tmp / f"b3c_{name}")
    f502_write(tmp / "b3c_line-c", {"later.txt": "x\n"})
    before = git("for-each-ref"), git("status", "--porcelain"), git("count-objects")
    code, out = run("worktree.py", "try", top)
    if "NOT_CHECKED" in out:
        return check("b3c try: a git that cannot do it is said, not taken for a pass", code == 3, out)
    check("b3c try: who collides with whom, and where; the others go on", code == 1 and "MERGE_CONFLICT line-b with line-a: a.txt" in out and "fits=2（line-a、line-c）" in out, out)
    check("b3c try: what is not committed is named", "line-c 有 1 個檔還沒存檔" in out, out)
    code, out = run("worktree.py", "try", top, "line-b", "line-c")
    check("b3c try: the order is the caller's; no collision is said to be about text only", code == 0 and "fits=2（line-b、line-c）" in out and "還沒測" in out, out)
    check("b3c try: nothing of the project changed", before == (git("for-each-ref"), git("status", "--porcelain"), git("count-objects")))
    f502_write(top, {"a.txt": "eins\ntwo\nthree\n"})
    git("commit", "-qam", "trunk")
    code, out = run("worktree.py", "try", top, "line-a", "gone")
    check("b3c try: a branch that collides with the trunk itself, and one that is not there", code == 1 and "line-a with HEAD: a.txt" in out and "gone（沒有這條分支）" in out, out)
    code, out = run("worktree.py", "try", tmp / "b3c_line-a", "HEAD")
    check("b3c try: nothing to try is not a pass", run("worktree.py", "try", tmp)[0] == 3, out)


def test_b3c_the_same_check_is_not_run_twice(tmp):
    """KI-393: a check that passed is pointed at, not run again, while everything it depends on is the same; anything else and it runs."""
    top, out_dir = tmp / "b3c_reuse", tmp / "b3c_reuse_out"
    f502_write(top, {"check.py": "import os, pathlib\np = pathlib.Path(os.environ['B3C_LOG'])\np.write_text(p.read_text() + 'x' if p.exists() else 'x')\n"
                                 "raise SystemExit(pathlib.Path('code.txt').read_text().strip() != '0')\n", "code.txt": "0\n", ".gitignore": "build/\n", "build/a.bin": "1"})
    for args in (("init", "-q"), ("add", "-A"), ("-c", "user.name=t", "-c", "user.email=t@example.invalid", "-c", "commit.gpgsign=false", "commit", "-qm", "start")):
        subprocess.run(["git", "-C", str(top), *args], check=True, capture_output=True)
    counter = tmp / "b3c_reuse_ran.txt"
    env = dict(os.environ, B3C_LOG=str(counter), B3C_MODE="fast")

    def go(*more, label="own", script="check.py", **changed):
        before = len(counter.read_text()) if counter.exists() else 0
        done = subprocess.run([sys.executable, "-I", "-X", "utf8", str(TOOLS / "evidence_record.py"), "run", "--reuse", "--out-dir", str(out_dir), "--label", label,
                               "--cwd", str(top), "--uses", "build", "--uses-env", "B3C_MODE", *more, "--", sys.executable, script], capture_output=True, encoding="utf-8", env=dict(env, **changed))
        return len(counter.read_text()) - before, done.returncode, done.stdout + done.stderr
    first, second = go(), go()
    check("b3c reuse: it runs once, then the record is pointed at", first[:2] == (1, 0) and second[:2] == (0, 0) and "REUSED" in second[2], (first, second))
    check("b3c reuse: --fresh runs it", go("--fresh")[0] == 1)
    check("b3c reuse: another setting of the environment", go(B3C_MODE="slow")[0] == 1)
    for name, text in (("build/a.bin", "2"), ("new.txt", "n"), ("check.py", (top / "check.py").read_text(encoding="utf-8") + "# changed\n")):
        f502_write(top, {name: text})
        ran = go()[0], go()[0]
        check(f"b3c reuse: {name} changed: it runs, then it is known", ran == (1, 0), ran)
    f502_write(top, {"code.txt": "1\n"})
    check("b3c reuse: a failure is never pointed at", [go()[:2], go()[:2]] == [(1, 1), (1, 1)])
    f502_write(top, {"code.txt": "0\n"})
    ran = [go()[0] for _ in range(12)]
    check("b3c reuse: every tenth time it runs all the same", ran.count(1) == 1, ran)
    f502_write(top, {"touch.py": (top / "check.py").read_text(encoding="utf-8").replace("raise", "pathlib.Path('made.txt').write_text(p.read_text())\nraise", 1)})
    check("b3c reuse: a check that changes what it looks at is not reusable", [go(label="touch", script="touch.py")[0] for _ in range(2)] == [1, 1])
    (top / "made.txt").unlink()
    outside = subprocess.run([sys.executable, "-I", "-X", "utf8", str(TOOLS / "evidence_record.py"), "run", "--reuse", "--out-dir", str(out_dir), "--label", "x", "--cwd", str(tmp), "--",
                              sys.executable, "-c", "pass"], capture_output=True, encoding="utf-8", env=dict(env, GIT_CEILING_DIRECTORIES=str(tmp)))
    check("b3c reuse: outside git it always runs", outside.returncode == 0 and "REUSED" not in outside.stdout, outside.stdout)


def test_b3c_a_repeated_failure_says_what_failed(tmp):
    """KI-391: when a new test fails while it is run again, its failure is printed with the numbers, and two runs that failed on the same test with
    other numbers are still the same result."""
    folder = tmp / "b3c_repeat"
    f502_write(folder, {"suite.py": "import pathlib\np = pathlib.Path(__file__).with_name('n')\nn = int(p.read_text()) + 1 if p.exists() else 1\np.write_text(str(n))\n"
                                    "print('OK   test_a (KI-1, checks=2)')\nprint('FAIL test_b (KI-2)')\nprint(f'  - REG_FAILED test_b: 1 check(s) failed: two seconds at most: cpu {n}.5 s')\n"
                                    "print('  ~ a note')\nraise SystemExit(1)\n"})
    code, out = run("repeat_groups.py", "--count", "2", "--", sys.executable, folder / "suite.py")
    check("b3c repeat: which check failed, with its numbers", code == 1 and "FAIL test_b (KI-2): REG_FAILED test_b: 1 check(s) failed: two seconds at most: cpu 1.5 s" in out and "cpu 2.5 s" in out, out)
    check("b3c repeat: other numbers are not another result", "REPEAT: FAIL runs=2" in out and "a note" not in out, out)
    f502_write(folder, {"temp.py": "import os, pathlib, tempfile\npathlib.Path(__file__).with_name(f'place_{os.getpid()}').write_text(tempfile.gettempdir())\n"})
    code, out = run("repeat_groups.py", "--count", "3", "--jobs", "3", "--", sys.executable, folder / "temp.py")
    places = {p.read_text(encoding="utf-8") for p in folder.glob("place_*")}
    check("b3c repeat: each run has a temp folder of its own, gone afterwards", code == 0 and len(places) == 3 and not any(os.path.exists(p) for p in places), (out, places))
    f502_write(folder, {"loud.py": "print('FAIL expected by a test: shown\\n' * 8 + 'FAIL the real one: why')\nraise SystemExit(1)\n"})
    code, out = run("repeat_groups.py", "--count", "2", "--", sys.executable, folder / "loud.py")
    check("b3c repeat: a line shown eight times does not hide the real one", code == 1 and out.count("FAIL the real one: why") == 2 and out.count("expected by a test") == 2, out)


def test_b3c_a_day_that_ends_during_a_group(tmp):
    """KI-391: a group that failed while the day changed runs once more in its own folder and that run counts; without a new day the failure
    stays, and a group that fails on the new day too fails."""
    tool = load_tool_240("selftest")
    for name, days, good, runs, left in (("midnight", [1, 2, 2], [False, True], 2, 0), ("the same day", [1, 1], [False], 1, 1),
                                         ("wrong on both days", [1, 2, 2, 2], [False, False], 2, 1), ("passed at midnight", [1], [True], 1, 0)):
        clock, answers, folders = iter(days), iter(good), []
        tool.calendar_day = lambda clock=clock: next(clock)
        tool.optional_absent, tool.QUEUE, tool.ONLY, tool.total = lambda *a: [], None, None, 0
        for kept in (tool.failures, tool.RAN_GROUPS, tool.LATE):
            kept.clear()

        def group(folder):
            folders.append(folder)
            (folder / "made").mkdir()
            tool.check("the day", next(answers))
        place = tmp / ("b3c_day_" + name.replace(" ", "_"))
        place.mkdir()
        tool.guarded(group, place)
        check(f"b3c 391 {name}", len(folders) == runs and len(tool.failures) == left and tool.total == 1 and tool.RAN_GROUPS == ["group"],
              (folders, tool.failures, tool.total, tool.RAN_GROUPS))
    # 6.0.0: two groups that write the same name in the folder they share (tests of different files met in one run of the cloud)
    def writes(folder):
        (folder / "once").mkdir()
        tool.check("once", True)
    tool.calendar_day, tool.total = (lambda: 1), 0
    tool.failures.clear()
    for _ in range(2):
        tool.guarded(writes, tmp)
    check("b3c 391 two groups may use one name", not tool.failures and tool.total == 2, (tool.failures, tool.total))


def test_b3c_the_shares_of_the_new_tests_are_the_whole(tmp):
    """KI-391: --new --part K/N: every new test is in exactly one share, the last line says it is not the whole, a wrong K/N is no pass."""
    import argparse, contextlib
    tool, seen, bad = load_tool_240("regress_all"), [], []
    tool.subprocess = types.SimpleNamespace(DEVNULL=None, run=lambda argv, **k: seen.append(argv[argv.index("--only") + 1:]) or types.SimpleNamespace(
        returncode=0, stdout=f"REPEAT: {'FLAKY' if set(bad) & set(argv) else 'PASS'} runs=3\n", stderr=""))
    names = [f"test_{n}" for n in range(5)]

    def ask(part, only=(), jobs=1, last=True):
        out = _Out()
        with contextlib.redirect_stdout(out):
            code = tool.run_new(argparse.Namespace(since="1.0.0", only=list(only), part=part, registry=None, layer=[], count=3, jobs=jobs, timeout=9),
                                tmp, tmp / "r.json", [{"name": n, "added": "1.1.0"} for n in names] + [{"name": "test_old", "added": "1.0.0"}])
        lines = "".join(out.parts).strip().splitlines()
        return code, lines[-1] if last else lines
    said = [ask(f"{k}/3") for k in (1, 2, 3)]
    check("b3c 391 shares: together every new test once", sorted(sum(seen, [])) == names and len(seen) == 3, seen)
    check("b3c 391 shares: it says it is a share", all(code == 0 and last.endswith(f"part={k}/3 NOT_THE_WHOLE") for k, (code, last) in enumerate(said, 1)), said)
    check("b3c 391 shares: no share is the whole, as before", ask(None) == (0, "REGRESS: PASS new=5 runs=3") and seen[-1] == names, seen[-1])
    wrong = [ask(part) for part in ("0/2", "3/2", "2", "a/b")]
    check("b3c 391 shares: a wrong share is no pass", all(code == 2 and "FAIL" in last for code, last in wrong) and len(seen) == 4, wrong)
    check("b3c 391 shares: an empty share", ask("2/2", ["test_1"]) == (0, "REGRESS: PASS new=0 runs=0 part=2/2 NOT_THE_WHOLE"))
    del seen[:]
    code, lines = ask(None, jobs=6, last=False)
    told = [json.loads(line[9:]) for line in lines if line.startswith("REPEATED ")]
    check("b3c 499 more jobs than runs: the tests are dealt out, and each is named once as done", code == 0 and len(seen) == 2 and sorted(sum(seen, [])) == names
          and sorted(name for row in told for name in row["names"]) == names and {row["runs"] for row in told} == {3}, (seen, lines))
    bad.append("test_3")
    code, lines = ask(None, jobs=6, last=False)
    check("b3c 499 one flaky share: the whole is flaky, and its tests are not named as done", code == 1 and lines[-1].startswith("REGRESS: FLAKY") and not any("test_3" in line for line in lines if line.startswith("REPEATED ")), lines)
    flow = TOOLS.parent / ".github" / "workflows" / "selftest.yml"
    if flow.is_file():  # not in an installed copy
        text = flow.read_text(encoding="utf-8")
        shares = re.search(r'part: \["([^\]]*)"\][^\n]*new tests', text)
        got = shares.group(1).split('", "') if shares else []
        check("b3c 391 shares: the cloud runs all of them", got and got == [f"{k}/{len(got)}" for k in range(1, len(got) + 1)], got)

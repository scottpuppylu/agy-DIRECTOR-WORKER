"""6.0.0 KI-455 (with WEB-27): the Director who changes project files himself, with no order or with one nobody looked at, is told once for each order."""

B20D_ORDER = "# {0} x\n\n- WORK_ORDER_ID: {0}\n- DW_RULES: 6.0.0\n\nSCOPE:\n- {1}\n\n## 進度\n"


def b20d_project(tmp, name, orders=None, config=None, beside=False):
    """A project with commits; its DIRECTOR folder inside, or beside it as some projects have it."""
    root = tmp / name / "site"
    d7_git_repo(root)
    director = tmp / name / "site-DIRECTOR" if beside else root / "DIRECTOR"
    f502_write(root, {"app.js": "one\n", "page.html": "<p>\n", "docs/how.md": "x\n", "src/a.py": "a = 1\n", "src/b.py": "b = 1\n"})
    f502_write(director, {"director_work.json": json.dumps({"schema_version": 1, **(config or {})}), "DIRECTOR_LOG.md": "# log\n", **{f"orders/{n}.md": t for n, t in (orders or {}).items()}})
    git225(root, "add", "-A")
    git225(root, "commit", "-q", "-m", "start")
    if beside:
        load_tool_240("_runtime").remember_config(root, director / "director_work.json")
    long_ago = time.time() - 9000
    for path in (*root.rglob("*"), *director.rglob("*")):
        if path.is_file() and ".git" not in path.parts:
            os.utime(path, (long_ago, long_ago))
    return root, director


class B20Talk:
    """One conversation: each call really runs, with the hooks before and after it as the platform calls them."""

    def __init__(self, root, name="s", tool=None, **more):
        self.root, self.rules, self.more = root, tool or load_tool_240("rule_hints"), {"session_id": name, "cwd": str(root), **more}
        self.rules.GIT_WAIT = 60  # a busy test computer
        self.log = root.parent / f"{name}.jsonl"
        self.log.write_text(self.line("user", "改一下"), encoding="utf-8")
        self.n = 0

    def line(self, who, content):
        import datetime
        return json.dumps({"type": who, "timestamp": datetime.datetime.now(datetime.timezone.utc).isoformat(), "message": {"role": who, "content": content}}, ensure_ascii=False) + "\n"

    def note(self, who, content):
        with open(self.log, "a", encoding="utf-8") as fh:
            fh.write(self.line(who, content))

    def hook(self, event, base=None, **call):
        return [x for x in self.rules.hook_lines(event, {**self.more, "transcript_path": str(self.log), **call}, base or self.root) if "H-455" in x or "H-405" in x]

    def run(self, code, tool="Bash", said=None):
        """CODE is Python, run in the project; the hooks see it as the command python -c / a here-document would be (SAID: something else)."""
        self.n += 1
        given = {"command": said or f"python - <<'EOF'\n{code}\nEOF"}
        first = self.hook("PreToolUse", tool_name=tool, tool_input=given)
        self.note("assistant", [{"type": "tool_use", "id": f"t{self.n}", "name": tool, "input": given}])
        began = time.time()
        back = os.getcwd()
        os.chdir(self.root)
        try:
            exec(code, {})  # noqa: S102 - the lines of this file, run where the command would run
        finally:
            os.chdir(back)
        self.note("user", [{"type": "tool_result", "tool_use_id": f"t{self.n}", "content": "ok"}])
        return first + self.hook("PostToolUse", tool_name=tool, tool_input=given, duration_ms=int((time.time() - began) * 1000))

    def edit(self, path, text):
        (self.root / path).write_text(text, encoding="utf-8")
        return self.hook("PostToolUse", tool_name="Edit", tool_input={"file_path": str(self.root / path), "old_string": "one", "new_string": text}, duration_ms=5)

    def stop(self, base=None):
        return self.hook("Stop", base=base)


def b20d_put(path, text="two"):
    return f"open('{path}','a',encoding='utf-8').write('{text}\\n')"


def b20d_check(order):
    return run("dispatch_check.py", "--order", order)


def test_b20_director_hint_no_order(tmp):
    """KI-455: a file no open order holds: told right after the command, once; a new order, or a file it holds, changes that."""
    root, director = b20d_project(tmp, "none", {"WO-1": B20D_ORDER.format("WO-1", "src/a.py")})
    b20d_check(director / "orders/WO-1.md")
    talk = B20Talk(root)
    first = talk.run(b20d_put("app.js"))
    check("b20 455 a command changed a file no order holds: said right away", len(first) == 1 and "app.js" in first[0] and all(x in first[0] for x in ("SCOPE", "dw.py dispatch", "更新計畫")), first)
    check("b20 455 all of it is in the line", first and len(first[0]) < 200 and first[0].endswith("記一句"), first)
    check("b20 455 not again for every change", [talk.run(b20d_put("app.js")), talk.edit("page.html", "<b>"), talk.run(b20d_put("page.html"))] == [[], [], []])
    check("b20 455 a file its order holds is no matter", talk.run(b20d_put("src/a.py")) == [])
    check("b20 455 another conversation is told too, also for an edit", len(B20Talk(root, "t").edit("app.js", "three\n")) == 1)
    f502_write(director, {"orders/WO-2.md": B20D_ORDER.format("WO-2", "*.html")})
    late = talk.run(b20d_put("page.html"))
    check("b20 455 the new order holds it and nobody looked at it: said, with its number", len(late) == 1 and "WO-2 最後一次修改後沒跑過檢查" in late[0], late)
    check("b20 455 once for that order", talk.run(b20d_put("page.html")) == [])
    f502_write(director, {"DIRECTOR_LOG.md": "# log\n2026-01-01 | DISPATCH WO-1 rev=1 sha=x to=a\n2026-01-01 | DONE WO-1\n"})
    done = talk.run(b20d_put("src/a.py"))
    check("b20 455 an order that is done holds nothing", len(done) == 1 and "src/a.py" in done[0], done)
    tool = mutant(TOOLS / "rule_hints.py", [('        if event == "PostToolUse" and (command or is_write):  # KI-455\n', "        if False:\n")], "b20_no_455")
    if tool is not None:
        killed("rule_hints 455: nothing looks at the disk", B20Talk(root, "u", tool).run(b20d_put("app.js")) == [])


def test_b20_director_hint_order_not_checked(tmp):
    """KI-455: the order holds the file, but the check did not run since the order was last changed."""
    root, director = b20d_project(tmp, "late", {"WO-37-art": B20D_ORDER.format("WO-37", "app.js")})
    order, talk = director / "orders/WO-37-art.md", B20Talk(root)
    said = talk.run(b20d_put("app.js"))
    check("b20 455 written and never checked", len(said) == 1 and "WO-37" in said[0] and "沒跑過檢查" in said[0], said)
    b20d_check(order)
    check("b20 455 checked: quiet, in this conversation and in a new one", [talk.run(b20d_put("app.js")), B20Talk(root, "b").run(b20d_put("app.js"))] == [[], []])
    order.write_text(order.read_text(encoding="utf-8") + "- 多做一件\n", encoding="utf-8")
    ahead = time.time() + 30
    os.utime(order, (ahead, ahead))
    check("b20 455 changed after the check: said", len(B20Talk(root, "c").run(b20d_put("app.js"))) == 1)
    sha = load_tool_240("gate_check").order_hash(order.read_bytes())
    f502_write(director, {"DIRECTOR_LOG.md": f"# log\nDISPATCH WO-37 rev=1 sha={sha} to=x\n"})
    check("b20 455 only its time is newer, the text is what was sent: quiet", B20Talk(root, "d").run(b20d_put("app.js")) == [])
    for name, text in (("an order of an older version", B20D_ORDER.replace("6.0.0", "5.1.0").format("WO-3", "page.html")), ("a project's own numbers, which no record keeps", "# BR-3\nSCOPE:\n- page.html\n")):
        file = director / "orders" / ("WO-3.md" if "WO-3" in text else "BR-3.md")
        file.write_text(text, encoding="utf-8")
        check(f"b20 455 quiet: {name}", B20Talk(root, file.stem).run(b20d_put("page.html")) == [])
        file.unlink()
    older = mutant(TOOLS / "rule_hints.py", [("if when and (int(path.stat().st_mtime) <= when.timestamp() or", "if when and (True or")], "b20_455_any_check")
    if older is not None:
        f502_write(director, {"DIRECTOR_LOG.md": "# log\n"})
        killed("rule_hints 455: a check before the last change counts", B20Talk(root, "e", older).run(b20d_put("app.js")) == [])


def test_b20_director_hint_quiet(tmp):
    """KI-455: the cases in which nothing may be said."""
    root, director = b20d_project(tmp, "quiet", {"WO-1": B20D_ORDER.format("WO-1", "src/a.py")})
    b20d_check(director / "orders/WO-1.md")
    n = iter(range(99))
    new = lambda **more: B20Talk(root, f"q{next(n)}", **more)  # noqa: E731
    check("b20 455 quiet: a document and a DIRECTOR file", [new().run(b20d_put("docs/how.md")), new().run(b20d_put("DIRECTOR/PLAN.json"))] == [[], []])
    check("b20 455 quiet: a command that only names or reads it", [new().run("open('page.html').read()"), new().run("pass", said="grep -n one app.js page.html")] == [[], []])
    check("b20 455 quiet: a subagent", new(agent_id="a1").run(b20d_put("app.js")) == [])
    small, asks = new(), load_tool_240("consent")
    asks.small(str(root), ["app.js"], "改一個錯字", small.more["session_id"])
    check("b20 455 quiet: a small fix he recorded; another file is not that fix", [small.run(b20d_put("app.js")), len(small.run(b20d_put("page.html")))] == [[], 1])
    f502_write(root, {".gitignore": "out/\n", "out/made.js": "x\n"})
    check("b20 455 quiet: a file git ignores", new().run(b20d_put("out/made.js")) == [])
    git225(root, "add", "-A")
    git225(root, "commit", "-q", "-m", "clean")
    git225(root, "checkout", "-q", "-b", "side")
    f502_write(root, {"app.js": "from the side\n"})
    git225(root, "commit", "-q", "-am", "side")
    git225(root, "checkout", "-q", "main")
    git = lambda *words: f"import subprocess; subprocess.run({['git', '-c', 'user.name=t', '-c', 'user.email=t@example.invalid', *words]!r}, check=True)"  # noqa: E731
    check("b20 455 quiet: git brought it from another branch", new().run(git("checkout", "side", "--", "app.js"), said="git checkout side -- app.js") == [])
    check("b20 455 quiet: and its commit", new().run(git("commit", "-q", "-m", "take app.js"), said="git commit -m 'take app.js'") == [])
    check("b20 455 written and committed in one command is his change", len(new().run(b20d_put("app.js", "mine") + "\n" + git("commit", "-q", "-am", "x"))) == 1)
    empty = b20d_project(tmp, "new")[0]
    check("b20 455 quiet: a project with no order yet", [B20Talk(empty).run(b20d_put("app.js")), B20Talk(empty, "e").edit("app.js", "x\n"), B20Talk(empty).stop()] == [[], [], []])
    plain = tmp / "plain"
    d7_git_repo(plain)
    check("b20 455 quiet: a project without DW, and nothing is left in it", B20Talk(plain).run(b20d_put("app.js")) == [] and not (plain / ".dw_state" / "own_edits.json").exists())
    off = b20d_project(tmp, "off", {"WO-1": B20D_ORDER.format("WO-1", "src/a.py")}, {"runtime": {"hints": {"off": ["H-455"]}}})[0]
    check("b20 455 quiet: turned off", B20Talk(off).run(b20d_put("app.js")) == [])


def test_b20_director_hint_whose(tmp):
    """KI-455: who the Director is: as registered; a name that is no conversation registers nobody; a DIRECTOR folder beside the project."""
    order = {"WO-1": B20D_ORDER.format("WO-1", "src/a.py")}
    named = b20d_project(tmp, "ids", order, {"runtime": {"roles": {"director_sessions": ["dir-1"]}}})[0]
    check("b20 455 the registered one, not a worker", [len(B20Talk(named, "dir-1").run(b20d_put("app.js"))), B20Talk(named, "wk-1").run(b20d_put("app.js"))] == [1, []])
    for name, roles in (("a", {}), ("b", {"director_sessions": ["總監"]})):
        root, director = b20d_project(tmp, f"beside_{name}", order, {"runtime": {"roles": roles}}, beside=True)
        talk = B20Talk(root)
        said = talk.run(b20d_put("app.js"))
        check(f"b20 455 DIRECTOR beside the project: {roles}", len(said) == 1 and "app.js" in said[0], said)
        check(f"b20 455 DIRECTOR beside the project, once also over the end of a round: {roles}", [talk.stop(director), talk.run(b20d_put("app.js"))] == [[], []])
    alone = B20Talk(root, "nobody")
    alone.log.write_text(alone.line("assistant", "x"), encoding="utf-8")
    check("b20 455 a conversation in which the user wrote nothing is a worker's", alone.run(b20d_put("app.js")) == [])


def test_b20_director_hint_end_of_round(tmp):
    """KI-455: what a command changed without naming it is seen when the round ends; what a subagent or somebody else changed is not his."""
    root, director = b20d_project(tmp, "end", {"WO-1": B20D_ORDER.format("WO-1", "src/a.py")})
    b20d_check(director / "orders/WO-1.md")
    talk = B20Talk(root)
    check("b20 455 a script that names no file: nothing to see yet", talk.run(b20d_put("app.js"), said="python fix_all.py") == [])
    check("b20 455 it is said at the end of the round, once", ["app.js" in " ".join(talk.stop()), talk.stop()] == [True, []])
    check("b20 455 an old change is not looked at again", talk.run("pass", said="ls") + talk.stop() == [])
    def edge(name, tool=None):  # app.js changed so many seconds after his command began (START), or after it ended
        import datetime
        out = []
        for start, away in ((True, -0.3), (False, 0.3), (True, 0), (False, 0)):
            other = B20Talk(root, f"{name}{start}{away}", tool)
            other.run("pass", said="ls")
            line = json.loads(other.log.read_text(encoding="utf-8").splitlines()[1 if start else 2])
            at = datetime.datetime.fromisoformat(line["timestamp"]).timestamp() + away
            os.utime(root / "app.js", (at, at))
            out.append("app.js" in " ".join(other.stop()))
        os.utime(root / "app.js", (time.time() - 9000,) * 2)
        return out
    seen = edge("o")
    check("b20 455 changed while none of his commands ran, also just before or after one: not his", seen[:2] == [False, False], seen)
    check("b20 455 changed at the first or last moment of his command: his", seen[2:] == [True, True], seen)
    wide = edge("w", mutant(TOOLS / "rule_hints.py", [("EDGE = 0.05", "EDGE = 0.5")], "b20_455_wide_edge"))
    check("b20 455 mutation: half a second around a command takes what others changed for his", wide[:2] == [True, True], wide)
    busy = B20Talk(root, "p")
    helper = root.parent / "p/subagents/agent-1.jsonl"
    f502_write(root.parent, {"p/subagents/agent-1.jsonl": busy.line("user", "做")})
    busy.run(b20d_put("page.html"), said="python wait.py")
    os.utime(helper, (time.time() + 1, time.time() + 1))
    check("b20 455 changed while a subagent worked: nobody can tell, so nothing", busy.stop() == [])
    last = B20Talk(root, "r")
    last.run("pass", said="ls")
    last.stop()
    last.run(b20d_put("src/a.py"), said="python fix_all.py")
    f502_write(director, {"DIRECTOR_LOG.md": "# log\nDISPATCH WO-1 rev=1 sha=x to=a\nDONE WO-1\n"})
    check("b20 455 its order was closed in the same round: fine", last.stop() == [])


def test_b20_dispatch_line_by_a_program(tmp):
    """WEB-27: a DISPATCH line that a program put into the log counts for H-405; a line that was there, or was only read, does not."""
    for name, beside in (("inside", False), ("beside", True)):
        root, director = b20d_project(tmp, f"sent_{name}", {n: B20D_ORDER.format(n, "src/a.py") for n in ("WO-1", "WO-2", "WO-3")}, beside=beside)
        log = director / "DIRECTOR_LOG.md"
        log.write_text("# log\nDISPATCH WO-1 rev=1 sha=aa to=x\n", encoding="utf-8")
        put = lambda text: f"import pathlib\np=pathlib.Path({str(log)!r})\nwo='WO-'\np.write_text(p.read_text(encoding='utf-8')+{text},encoding='utf-8')"  # noqa: E731,B023
        talk = B20Talk(root)
        talk.run("pass", said="cat DIRECTOR_LOG.md")
        check(f"b20 405 {name}: a line that was there is not this round's", talk.stop(director) == [])
        talk.run(put("'2026-01-01 10:00 | DIS'+'PATCH '+wo+'2 rev=1 sha=bb to=x\\n'"))
        said = talk.stop(director)
        check(f"b20 405 {name}: a program wrote the line: named", len(said) == 1 and "H-405" in said[0] and "WO-2" in said[0] and "WO-1" not in said[0], said)
        check(f"b20 405 {name}: only in its own round", talk.stop(director) == [])
        talk.run(f"import pathlib\np=pathlib.Path({str(log)!r})\np.write_text(p.read_text(encoding='utf-8').replace('to=x','to=x ack'),encoding='utf-8')")
        check(f"b20 405 {name}: a word added to an old line sends nothing", talk.stop(director) == [])
        b20d_check(director / "orders/WO-3.md")
        talk.run(put("'DIS'+'PATCH '+wo+'3 rev=1 sha=cc to=x\\n'"))
        check(f"b20 405 {name}: checked before it went out: quiet", talk.stop(director) == [])
    blind = mutant(TOOLS / "rule_hints.py", [('            sent = quietly(orders_sent, payload, session, event == "PreToolUse")\n', "            sent = []\n")], "b20_405_text_only")
    if blind is not None:
        talk = B20Talk(root, "z", blind)
        log.write_text(log.read_text(encoding="utf-8").replace("sha=bb", "sha=b0"), encoding="utf-8")
        talk.run(put("'DIS'+'PATCH '+wo+'2 rev=2 sha=dd to=x\\n'"))
        killed("rule_hints 405: only the text of the command is read", talk.stop(director) == [])

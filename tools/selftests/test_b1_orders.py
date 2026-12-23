"""6.0.0 KI-344, KI-354, X-50: work handed out by chat is noticed when it changes a project file, a conversation nobody registered cannot get past
that, a core file waits for its order, and the Director may make a small fix himself. The user: "小東西甚至可以讓總監自己修"."""

ORDER_344 = "# WO-7 菜單\n\nSCOPE:\n- src/menu/**\n- `src/one file.py`\n\nFORBIDDEN:\n- src/pay/**\n"


def orders_repo(tmp, name, config=None):
    """A project that uses DW with one order out (WO-7) and one done (WO-6, all of src/)."""
    repo = tmp / name
    f502_write(repo, {"src/app.py": "x = 1\n", "src/menu/a.py": "", "src/core/save.py": "", "README.md": "", "tools/gen.py": "", ".gitignore": "out/\n",
                      "DIRECTOR/orders/WO-7-menu.md": ORDER_344, "DIRECTOR/orders/WO-6-all.md": "SCOPE:\n- src/**\n",
                      "DIRECTOR/DIRECTOR_LOG.md": "2026-12-20 | DISPATCH WO-6 rev=1 sha=a\n2026-12-21 | DONE WO-6\n2026-12-21 | DISPATCH WO-7 rev=1 sha=b\n",
                      "DIRECTOR/director_work.json": json.dumps(config or {})})
    subprocess.run(["git", "init", "-q"], cwd=repo, check=True, capture_output=True)
    return repo


def said_by(path, kind):
    path.write_text(json.dumps({"type": "user", "uuid": "u1", "origin": {"kind": kind}, "message": {"role": "user", "content": "把標題改成紅色"}}, ensure_ascii=False) + "\n",
                    encoding="utf-8")
    return str(path)


def test_b1_a_change_no_order_covers_stops_once(tmp):
    """A worker, a subagent and a conversation nobody registered: a project file outside every order that is out stops once, then goes on; what is
    covered, a document, a log, an ignored file, another project and the user's own conversation never stop. A core file stops every time."""
    guard = load_tool_240("hook_guard")
    repo = orders_repo(tmp, "b1_344", {"runtime": {"roles": {"core_files": ["src/core/**"]}}})
    him, peer = said_by(tmp / "b1_344_him.jsonl", "human"), said_by(tmp / "b1_344_peer.jsonl", "peer")
    count = iter(range(10 ** 6))

    def stop(files, worker=None, module=guard, who=None, **more):
        n = next(count)
        call = {"session_id": who or f"s{n}", "tool_use_id": f"t{n}", "cwd": str(repo), "tool_name": "Write", "tool_input": {}, **more}
        roles = module.project_roles(None, str(repo))
        got = module.order_stop(call, [files] if isinstance(files, str) else files, roles, worker)
        return got and got[2]
    never = [("covered by the order", "src/menu/deep/b.py", True), ("a name with a blank", "src/one file.py", True), ("a document", "notes.md", True), ("docs/", "docs/x.png", True),
             ("a DIRECTOR file", "DIRECTOR/x.json", True), ("the log of a run", "build.log", True), ("what git ignores", "out/app.js", True), ("another folder", str(tmp / "else/app.py"), True),
             ("the registered Director", "src/app.py", False), ("/dev/null", "/dev/null", True)]
    bad = [name for name, path, worker in never if stop(path, worker)]
    bad += ["the user's own conversation"] * bool(stop("src/app.py", transcript_path=him)) + ["nobody can tell"] * bool(stop("src/app.py"))
    check("b1 344: normal work goes on", not bad, bad)
    cases = {"a worker": dict(worker=True), "a subagent": dict(agent_id="a1", transcript_path=him), "a conversation nobody registered": dict(transcript_path=peer)}
    for name, more in cases.items():
        first, _, again = stop("src/app.py", who=name, **more), time.sleep(2.1), stop("src/app.py", who=name, **more)  # within 2 seconds: sent together
        check(f"b1 344: {name}: stopped once, says which file and both ways on", first and "src/app.py" in first and "補工單" in first and "再做一次" in first and not again, (first, again))
    check("b1 344: an order that is done covers nothing", stop("src/other.py", True) is not None)
    check("b1 344: one of two files is enough", stop(["src/menu/a.py", "tools/gen.py"], True) is not None)
    core = [stop("src/core/save.py", False, who="boss") for _ in range(2)] + [stop("src/core/save.py", transcript_path=him)]
    check("b1 344: a core file waits for its order, every time, for everybody", all(c and "核心檔" in c for c in core), core)
    note = json.dumps(load_tool_240("notices").read_box(repo / "DIRECTOR" / ".dw_state"), ensure_ascii=False)
    check("b1 344: the Director is told", "NO_ORDER" in note and "src/app.py" in note, note)
    (repo / "DIRECTOR/orders/WO-8-save.md").write_text("SCOPE:\n- src/core/save.py\n", encoding="utf-8")
    with open(repo / "DIRECTOR/DIRECTOR_LOG.md", "a", encoding="utf-8") as log:
        log.write("2026-12-22 | DISPATCH WO-8 rev=1 sha=c\n")
    check("b1 344: with its order the core file is changed", stop("src/core/save.py", True) is None)
    for name, old, new in (("done orders count", "    out = [wo.lower() for wo in pause.open_orders(text)]", "    out = ['wo-6', 'wo-7']"),):
        module = mutant(TOOLS / "scope_check.py", [(old, new)], "b1_344_done")
        if module is not None:
            killed(f"b1 344: {name}", [1] * (module.covering_order("src/other.py", [repo / "DIRECTOR"]) is not None))
    for name, old, new in (("nobody registered is let through", "        worker = bool(call.get(\"agent_id\")) or not load_consent().user_wrote(call.get(\"transcript_path\"))", "        worker = False"),
                           ("a core file is like the others", "    core = [f for f in found if f[4]]", "    core = []")):
        module = mutant(TOOLS / "hook_guard.py", [(old, new)], f"b1_344_{len(name)}")
        if module is not None:
            killed(f"b1 344: {name}", [1] * (stop("tools/gen.py", module=module, transcript_path=peer) is None or stop("src/core/save.py", False, module) is None))
    # the project says it does this another way
    (repo / "AGENTS.md").write_text("改檔不用工單\n", encoding="utf-8")
    (repo / "DIRECTOR/director_work.json").write_text(json.dumps({"project_rules": [{"rule": "order_first", "use": "off", "source": "AGENTS.md:1"}]}), encoding="utf-8")
    check("b1 344: the project's own rule wins", stop("src/app.py", True) is None)
    plain = tmp / "b1_344_plain"
    f502_write(plain, {"src/app.py": ""})
    subprocess.run(["git", "init", "-q"], cwd=plain, check=True, capture_output=True)
    check("b1 344: a project without DW", stop(str(plain / "src/app.py"), True) is None)


def test_b1_both_hooks_ask_for_the_order(tmp):
    """The installed hooks, by a file tool and by a shell line; a rule of an order in the project's own form; a linked worktree."""
    repo = orders_repo(tmp, "b1_344h", {"runtime": {"roles": {"director_sessions": ["boss"]}}})
    (repo / "DIRECTOR/orders/WO-7-menu.md").write_text("要動的檔案：`src/menu/`、tools/gen.py。\n", encoding="utf-8")
    sessions = tmp / "b1_344_sessions.json"
    sessions.write_text(json.dumps({"schema_version": 1, "default": "worker", "sessions": {"boss": "director"}}), encoding="utf-8")
    for argv in (["add", "-A"], ["-c", "user.name=t", "-c", "user.email=t@example.invalid", "commit", "-q", "-m", "x"], ["worktree", "add", "-q", str(tmp / "b1_344_wt"), "-b", "w"]):
        subprocess.run(["git", *argv], cwd=repo, check=True, capture_output=True)
    linked = tmp / "b1_344_wt"
    shutil.rmtree(linked / "DIRECTOR")  # the worker's copy has no DIRECTOR folder
    hooks = {"rules": ["--rules", str(TOOLS / "guard_rules.json"), "--sessions", str(sessions)], "pre-tool": ["--hook", "pre-tool", "--config", str(repo / "DIRECTOR/director_work.json")]}

    def run_hook(kind, tool, given, who, cwd=repo):
        done = subprocess.run([sys.executable, "-I", "-X", "utf8", str(TOOLS / "hook_guard.py"), *hooks[kind]], capture_output=True, encoding="utf-8", cwd=cwd, timeout=180,
                              input=json.dumps({"tool_name": tool, "tool_input": given, "session_id": who, "tool_use_id": f"{who}{time.time_ns()}", "cwd": str(cwd)}))
        return done.returncode, done.stderr
    for kind in hooks:
        got = [run_hook(kind, "Write", {"file_path": str(repo / "src/app.py"), "content": "x"}, f"w-{kind}") for wait in (0, 2.1) if not time.sleep(wait)]  # within 2 seconds: sent together
        check(f"b1 344 {kind}: a file tool stops once", got[0][0] == 2 and "[NO_ORDER]" in got[0][1] and got[1][0] == 0, got)
        check(f"b1 344 {kind}: a shell line, in a linked worktree", run_hook(kind, "Bash", {"command": "echo 1 > src/app.py"}, f"v-{kind}", linked)[0] == 2)
        fine = [run_hook(kind, tool, given, f"f-{kind}", cwd)[0] for tool, given, cwd in (("Bash", {"command": "echo 1 > src/menu/a.py"}, linked), ("Write", {"file_path": "tools/gen.py", "content": ""}, repo),
                                                                                       ("Bash", {"command": "git diff src/app.py"}, repo), ("Bash", {"command": "python -m pytest -q"}, repo))]
        check(f"b1 344 {kind}: what the order names, looking and testing go on", fine == [0, 0, 0, 0], fine)


def test_b1_the_director_makes_a_small_fix(tmp):
    """X-50: with the platform-neutral hook a Director session writes nothing but its own files; one it recorded as a small fix goes through, and
    its commit. Not: another file, a core file, a file that is not there, another conversation, the settings, a push, a delete, a commit of all."""
    config = {"runtime": {"roles": {"director_sessions": ["boss"], "core_files": ["src/core/**"]}}}
    repo, consent = orders_repo(tmp, "b1_x50", config), load_tool_240("consent")
    f502_write(repo, {".claude/settings.json": "{}"})

    def hook(tool, given, who="boss", **more):
        done = subprocess.run([sys.executable, "-I", "-X", "utf8", str(TOOLS / "hook_guard.py"), "--hook", "pre-tool", "--config", str(repo / "DIRECTOR/director_work.json")], timeout=180,
                              capture_output=True, encoding="utf-8", cwd=repo, input=json.dumps({"tool_name": tool, "tool_input": given, "session_id": who, "cwd": str(repo), **more}))
        return done.returncode, done.stderr
    write = lambda path: ("Edit", {"file_path": str(repo / path), "old_string": "1", "new_string": "2"})  # noqa: E731
    line = lambda text: ("Bash", {"command": text})  # noqa: E731
    code, out = hook(*write("src/app.py"))
    check("b1 x50: without a record it is stopped and told how", code == 2 and "consent.py" in out and "small --why" in out, out[-300:])
    refused = {}
    for name, files, why in (("a core file", ["src/core/save.py"], "改一個字"), ("not there", ["src/new.py"], "改一個字"), ("four files", ["README.md"] * 4, "改一個字"), ("no reason", ["src/app.py"], "x")):
        try:
            consent.small(str(repo), files, why, "boss")
            refused[name] = False
        except consent.NoConsent:
            refused[name] = True
    check("b1 x50: what is no small thing is not recorded", all(refused.values()), refused)
    done = subprocess.run([sys.executable, "-I", "-X", "utf8", str(TOOLS / "consent.py"), "small", "--why", "標題顏色改紅", "--session", "boss", "--cwd", str(repo), "src/app.py", ".claude/settings.json"],
                          capture_output=True, encoding="utf-8", cwd=repo)
    check("b1 x50: recorded", done.returncode == 0 and "SMALL" in done.stdout, done.stdout + done.stderr)
    goes = {name: hook(*call)[0] for name, call in (("the file", write("src/app.py")), ("add", line("git add src/app.py")), ("commit", line("git commit -m \"fix: red\" -- src/app.py")))}
    check("b1 x50: the fix and its commit go through", goes == {"the file": 0, "add": 0, "commit": 0}, goes)
    stops = {name: hook(*call, **more)[0] for name, call, more in (
        ("another file", write("src/menu/a.py"), {}), ("the settings", ("Write", {"file_path": str(repo / ".claude/settings.json"), "content": json.dumps({"disableAllHooks": True})}), {}),
        ("push", line("git push origin main"), {}), ("delete", line("rm src/app.py"), {}), ("commit all", line("git commit -a -m x"), {}), ("commit what is staged", line("git commit -m x"), {}),
        ("add all", line("git add -A"), {}), ("a merge", line("git merge x"), {}), ("two files at once", line("echo 1 | tee src/app.py src/menu/a.py"), {}), ("a subagent's", line("echo 1 > src/core/save.py"), {"agent_id": "a"}))}
    check("b1 x50: everything else stays stopped", set(stops.values()) == {2}, stops)
    check("b1 x50: it counts in that conversation only, for 12 hours", not consent.small_files(str(repo), "other") and len(consent.small_files(str(repo), "boss")) == 2
          and not consent.small_files(str(repo), "boss", datetime.datetime.now().astimezone() + datetime.timedelta(hours=13)))

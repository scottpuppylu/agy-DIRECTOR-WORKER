"""6.2.0: a project with an older DIRECTOR/ and the DIRECTOR/<name>/ it was set up with. The checks wrote in the second and the guards read the first."""


def two_620(tmp, name, remember=True):
    """DIRECTOR/ has a log and settings of its own, DIRECTOR/new/ is the one the repository was set up with and DIRECTOR/other/ is another line's."""
    repo = (tmp / name / "repo").resolve()
    order = "# WO-001\nWO: WO-001 rev 1\nSCOPE:\n- src/**\n"
    f502_write(repo, {"DIRECTOR/DIRECTOR_LOG.md": "x\n", "DIRECTOR/director_work.json": "{}", "DIRECTOR/new/director_work.json": "{}", "DIRECTOR/new/DIRECTOR_LOG.md": "x\n",
                      "DIRECTOR/new/orders/WO-001.md": order, "DIRECTOR/other/director_work.json": "{}", "src/a.py": "x\n", "lib/b.py": "x\n"})
    subprocess.run(["git", "init", "-q", str(repo)], check=True, capture_output=True)
    if remember:
        load_tool_240("_runtime").remember_config(repo, repo / "DIRECTOR/new/director_work.json")
    return repo


def wrong_620(runtime, repo, plain):
    """The places that are looked up wrong."""
    new = repo / "DIRECTOR/new/.dw_state"
    cases = {"top": (repo, new), "deep": (repo / "src", new), "the older DIRECTOR": (repo / "DIRECTOR", new), "itself": (repo / "DIRECTOR/new", new),
             "another line": (repo / "DIRECTOR/other", repo / "DIRECTOR/other/.dw_state"), "nothing remembered": (plain, plain / "DIRECTOR/.dw_state")}
    return [f"{name}: {runtime.project_state(folder)}" for name, (folder, want) in cases.items() if runtime.project_state(folder) != want]


def test_620_the_director_it_was_set_up_with(tmp):
    """Everybody reads and writes in the folder that was set up; without that, as before."""
    repo, plain = two_620(tmp, "k620a"), two_620(tmp, "k620b", remember=False)
    runtime = load_tool_240("_runtime")
    wrong = wrong_620(runtime, repo, plain)
    check("ki620 the folder that was set up", not wrong, wrong)
    module = mutant(TOOLS / "_runtime.py", [("(director if passed else set_up_below(director, folder))", "director")], "ki620_mutant")
    if module is not None:
        killed("ki620 the first DIRECTOR is taken", wrong_620(module, repo, plain))
    runtime.remember_config(plain, tmp / "k620b" / "gone.json")
    check("ki620 settings that are gone say nothing", runtime.project_state(plain) == plain / "DIRECTOR/.dw_state", runtime.project_state(plain))


def test_620_records_one_folder_too_high(tmp):
    """What was written in the older one is read on, once, and stays there."""
    repo = two_620(tmp, "k620c")
    f502_write(repo, {"DIRECTOR/.dw_state/a.jsonl": "one\n", "DIRECTOR/.dw_state/only.json": '{"x": 1}', "DIRECTOR/new/.dw_state/a.jsonl": "two\n"})
    runtime, new = load_tool_240("_runtime"), repo / "DIRECTOR/new/.dw_state"
    place = runtime.state_home(repo)
    lines = sorted((new / "a.jsonl").read_text(encoding="utf-8").split())
    only = json.loads((new / "only.json").read_text(encoding="utf-8")) if (new / "only.json").is_file() else None
    check("ki620 the older records are taken over", place == new and lines == ["one", "two"] and only == {"x": 1}, (place, lines, only))
    check("ki620 and stay where they were", (repo / "DIRECTOR/.dw_state/a.jsonl").read_text(encoding="utf-8") == "one\n")
    (new / "a.jsonl").write_text("two\n", encoding="utf-8")
    runtime.state_home(repo)
    check("ki620 only once", (new / "a.jsonl").read_text(encoding="utf-8") == "two\n")


def test_620_an_order_in_it_counts(tmp):
    """The guard finds the order without --config, a file no order names is still stopped, and X/** holds X."""
    repo = two_620(tmp, "k620d")
    guard, scope = load_tool_240("hook_guard"), load_tool_240("scope_check")
    place = guard.project_file(repo / "src/a.py")
    check("ki620 the guard looks where the orders are", place and repo / "DIRECTOR/new" in place[2] and repo / "DIRECTOR/other" not in place[2], place)
    check("ki620 the order holds the file", place and scope.covering_order("src/a.py", place[2]) is not None)
    check("ki620 a file no order names", place and scope.covering_order("lib/b.py", place[2]) is None)
    text = (repo / "DIRECTOR/new/orders/WO-001.md").read_text(encoding="utf-8")
    held = [rel for rel in ("src", "src/a.py", "src/deep/c.py", "srcs", "lib", "lib/src2", "sr") if scope.covers(text, rel)]
    check("ki620 X/** holds X and nothing beside it", held == ["src", "src/a.py", "src/deep/c.py"], held)

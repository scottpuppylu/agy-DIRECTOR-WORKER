"""6.0.0: selftest.py runs the groups of this folder, and what reads the suite as text sees them too."""


def test_600_groups_of_the_folder(tmp):
    """A file of selftests/ is found, run, counted, chosen by --changed, and known to the tools that look a test up by name; a name
    that is used twice, which would hide a group, ends the run."""
    here = "test_600_groups_of_the_folder"
    check("folder: its groups are groups of the run", here in main_groups(suite_source(TOOLS)))
    check("folder: a group sees the tools it names and the helpers of selftest.py",
          "regress_all" in tools_named(group_texts(suite_source(TOOLS))[here][1]))
    for tool, found in (("known_issues_check", lambda m: here in m.test_names(None, [TOOLS.parent])[0]),
                        ("rules_registry", lambda m: here in m.suite_tests(TOOLS.parent)),
                        ("guard_claims", lambda m: here in m.selftest_index(TOOLS / "selftest.py")[0] and here in m.selftest_index(TOOLS / "selftest.py")[1]),
                        ("regress_all", lambda m: m.defines(TOOLS / "selftest.py", here) and not m.defines(TOOLS / "selftest.py", here + "_x"))):
        check(f"folder: {tool}.py knows its tests", found(load_tool_240(tool)))
    small = tmp / "suite600"
    (small / "selftests").mkdir(parents=True)
    for tool in TOOLS.glob("*.py"):
        shutil.copy(tool, small / tool.name)

    def ran(text, *more):
        (small / "selftests" / "test_new.py").write_text(text, encoding="utf-8")
        done = subprocess.run([sys.executable, "-I", "-X", "utf8", str(small / "selftest.py"), *more], capture_output=True, encoding="utf-8", errors="replace",
                              env={k: v for k, v in os.environ.items() if k != "GIT_TRACE2_EVENT"}, stdin=subprocess.DEVNULL)
        return done.returncode, done.stdout + done.stderr
    one = "def test_600_new(tmp):\n    check('one', tmp.is_dir())\n    check('two', {})\n"
    good, bad = ran(one.format("True"), "--only", "test_600_new"), ran(one.format("False"), "--only", "test_600_new", "--jobs", "2")
    check("folder: its checks are counted", good[0] == 0 and "2/2 passed" in good[1], good[1][-400:])
    check("folder: a failed one fails the run, in a worker too", bad[0] == 1 and "1/2 passed" in bad[1], bad[1][-400:])
    twice = ran("def test_gate(tmp):\n    pass\n", "--only", "test_gate")
    check("folder: a name used twice ends the run", twice[0] == 1 and "test_gate" in twice[1] and "passed" not in twice[1], twice[1][-300:])

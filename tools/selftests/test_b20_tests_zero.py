"""6.0.0 KI-477: a run of no test at all is no pass, and one thing broken on purpose must turn the most important check red."""

B20_UNIT = "import unittest\n\n\nclass T(unittest.TestCase):\n    def test_a(self):\n        pass\n\n    @unittest.skip('later')\n    def test_b(self):\n        pass\n"


def b20_record(folder, out, *command, label="AC-1", more=()):
    """(exit code, output, the record) of evidence_record.py run."""
    before = set(out.glob("*.json")) if out.is_dir() else set()
    code, said = run("evidence_record.py", "run", "--out-dir", out, "--label", label, "--cwd", folder, *more, "--", sys.executable, *command)
    new = set(out.glob("*.json")) - before
    return code, said, json.loads(new.pop().read_text(encoding="utf-8")) if new else {}


def test_b20_tests_none_ran_is_no_pass(tmp):
    """A run that passed without a test is refused, with what to look at; the record is refused as evidence too."""
    project, out, ev = tmp / "has", tmp / "records", load_tool_240("evidence_record")
    f502_write(project, {"tests/test_a.py": B20_UNIT, "app.py": "print('Ran 0 tests in 0.000s')\n"})
    for name, command in (("a wrong pattern", ["app.py"]), ("all of them skipped", ["-m", "unittest", "tests.test_a.T.test_b"])):
        code, said, record = b20_record(project, out, *command)
        check(f"b20 477 no test ran: {name}", code == 5 and "~ WARN ZERO_TESTS AC-1" in said and "--zero-ok" in said and "ZERO_TESTS file=" in said.splitlines()[-1], (code, said))
        check(f"b20 477 it is no evidence: {name}", record.get("tests_ran") == 0 and any("一個測試都沒跑" in p for p in ev.record_problems(record)), record)
    code, said, record = b20_record(project, out, "app.py", more=("--zero-ok", "只看指令開不開得起來"))
    check("b20 477 no test was expected, with the reason", code == 0 and not ev.record_problems(record) and "只看指令開不開得起來" in said, (code, said))

    def ran(lines, program="npm"):
        count = ev.TestCount([program])
        for line in lines.splitlines():
            count.line(line)
        return count.ran
    for name, want, lines in (
            ("pytest, all left out", 0, "===== 12 deselected in 0.03s ====="), ("pytest, all skipped", 0, "======= 3 skipped, 1 warning in 0.10s ======="), ("pytest -q", 0, "no tests ran in 0.01s"),
            ("jest", 0, "No tests found, exiting with code 0"), ("vitest", 0, "No test files found, exiting with code 0"), ("node", 0, "\u2139 tests 0"), ("mocha", 0, "  0 passing (2ms)"),
            ("rspec", 0, "0 examples, 0 failures"), ("go", 0, "?   \texample.com/a\t[no test files]\nok  \texample.com/b\t0.002s [no tests to run]"),
            ("cargo", 0, "test result: ok. 0 passed; 0 failed; 0 ignored; 0 measured; 9 filtered out; finished in 0.00s"), ("dotnet", 0, "No test matches the given testcase filter `Name=x` in a.dll"),
            ("bun", 0, " 0 pass\n 0 fail"), ("selftest", 0, "selftest: 0/0 passed"),
            ("pytest", 5, "=== 4 passed, 1 failed, 2 skipped in 1.20s ==="), ("jest", 7, "Tests:       1 skipped, 7 passed, 8 total"), ("vitest", 3, " Tests  3 passed (3)"),
            ("cargo, a part without any", 4, "test result: ok. 4 passed; 0 failed; 0 ignored; 0 measured; 0 filtered out\ntest result: ok. 0 passed; 0 failed; 0 ignored; 0 measured; 0 filtered out"),
            ("go, one of them has tests", 1, "?   \ta/b\t[no test files]\nok  \ta/c\t0.31s"), ("colours", 2, "\x1b[32m2 passed\x1b[0m in 0.10s"), ("unittest", 2, "Ran 3 tests in 0.1s\n\nOK (skipped=1)")):
        check(f"b20 477 the summary of {name}", ran(lines) == want, (ran(lines), lines))


def test_b20_tests_none_ran_and_that_is_fine(tmp):
    """What has no tests is not held up: a normal run, other programs, words with a 0 in them, a project without a test file."""
    project, bare, out, ev = tmp / "has", tmp / "bare", tmp / "records", load_tool_240("evidence_record")
    f502_write(project, {"tests/test_a.py": B20_UNIT, "build.py": "print('built 0 files, 0 errors')\nprint('it would say: Ran 0 tests in 0.0s, but this is a build')\n"})
    f502_write(bare, {"main.py": "print('ok')\n", "run.py": "print('Ran 0 tests in 0.000s')\n"})
    code, said, record = b20_record(project, out, "-m", "unittest", "tests.test_a")
    check("b20 477 a normal run", code == 0 and record["tests_ran"] == 1 and "ZERO_TESTS" not in said and not ev.record_problems(record), (code, said))
    code, said, record = b20_record(project, out, "build.py")
    check("b20 477 a build that speaks of 0", code == 0 and "tests_ran" not in record and "tests=" not in said and "ZERO_TESTS" not in said, (code, said))
    code, said, record = b20_record(bare, out, "run.py")
    check("b20 477 a project without a test file goes on, and the record says so", code == 0 and not ev.record_problems(record) and "~ NOTE ZERO_TESTS" in said and record["zero_ok"], (code, said))
    f502_write(project, {".git/HEAD": "ref: refs/heads/a\n", "src/run.py": "print('Ran 0 tests in 0.000s')\n"})
    empty, old_path = tmp / "no_programs", os.environ["PATH"]
    empty.mkdir()
    os.environ["PATH"] = str(empty)  # a machine without git
    try:
        alone = b20_record(bare, out, "run.py")
        inside = b20_record(project / "src", out, "run.py")
    finally:
        os.environ["PATH"] = old_path
    check("b20 477 no git: a project without a test file goes on", alone[0] == 0 and "~ NOTE ZERO_TESTS" in alone[1] and alone[2]["zero_ok"], alone[:2])
    check("b20 477 no git: test files and none of them run is still refused, from a folder inside too", inside[0] == 5 and "~ WARN ZERO_TESTS" in inside[1], inside[:2])
    count = ev.TestCount(["cat", "old.log"])
    count.line("Ran 0 tests in 0.000s")
    check("b20 477 showing an old log is no run", count.ran is None)
    old = {k: v for k, v in record.items() if k not in ("tests_ran", "zero_ok")}
    check("b20 477 a record of an earlier version stays good", not ev.record_problems(old), ev.record_problems(old))


def b20_break(tmp, name, test, level="Strict", code_text="def fee(n):\n    if n > 10:\n        return 5\n    return 0\n", base_text="def fee(n):\n    return 0\n", more=("--break",)):
    """(exit code, output) of verify --rerun --break on a candidate that changed app.py; and that the repo is as it was."""
    root = tmp / name
    repo = root / "repo"
    f502_write(repo, {"app.py": base_text, "test_app.py": test})
    for args in (("init", "-q"), ("config", "user.name", "t"), ("config", "user.email", "t@example.invalid"), ("config", "core.autocrlf", "false")):
        p520_git(repo, *args)
    first = p520_commit(repo, "a")
    head = p520_commit(repo, "WO-1 fee", {"app.py": code_text})
    order, log = root / "WO-1.md", root / "log.md"
    argv = ["python", "-m", "unittest", "test_app"]
    f502_write(root, {"WO-1.md": f"# WO-1 fee\nGOVERNANCE = {level}\nREVISION = 1\nBASE_REF = {first}\nSCOPE:\n- app.py\nFORBIDDEN:\n- NONE\nCHECKS:\n- AC-1: {json.dumps(argv)}\n"})
    log.write_text(f"DISPATCH WO-1 rev=1 sha={hashlib.sha256(order.read_bytes()).hexdigest()}\n", encoding="utf-8")
    run("evidence_record.py", "run", "--out-dir", root / "out", "--label", "AC-1", "--order", order, "--cwd", repo, "--", *argv)
    p520_git(repo, "clean", "-fdq")
    code, said = run("evidence_record.py", "verify", next((root / "out").glob("*.json")), "--rerun", "--order", order, "--dispatch-log", log, "--repo", repo, "--candidate", head, *more)
    check(f"b20 477 the repo is untouched: {name}", p520_git(repo, "status", "--porcelain") == "" and p520_git(repo, "rev-parse", "HEAD") == head)
    return code, said


B20_REAL = "import unittest\nfrom app import fee\n\n\nclass T(unittest.TestCase):\n    def test_fee(self):\n        self.assertEqual([fee(1), fee(10), fee(11)], [0, 0, 5])\n"
B20_FAKE = "import unittest\nfrom app import fee\n\n\nclass T(unittest.TestCase):\n    def test_fee(self):\n        fee(1)\n        self.assertTrue(True)\n"


def test_b20_tests_break_one_on_purpose(tmp):
    """--break: a test that looks turns red, one that always passes is named; the result of the rerun stays the same."""
    code, said = b20_break(tmp, "real", B20_REAL)
    check("b20 477 a real test sees it", code == 0 and "BREAK: seen AC-1" in said and "CHECK_PROVES_NOTHING" not in said, (code, said))
    code, said = b20_break(tmp, "fake", B20_FAKE)
    check("b20 477 a test that always passes is named, only a reminder", code == 0 and "~ WARN CHECK_PROVES_NOTHING AC-1" in said and "app.py:2" in said and "test=passed" in said.splitlines()[-2], (code, said))
    code, said = b20_break(tmp, "named", B20_REAL, more=("--break", "app.py:3"))
    check("b20 477 the line that was named", code == 0 and "app.py:3 `return 5` → `return 6`" in said, (code, said))


def test_b20_tests_break_only_when_asked(tmp):
    """Not outside Strict, not without --break, not where nothing can be broken; a line nobody has is said."""
    code, said = b20_break(tmp, "standard", B20_FAKE, level="Standard")
    check("b20 477 not for a Standard order", code == 0 and "NOTE BREAK 沒做" in said and "PROVES_NOTHING" not in said, (code, said))
    code, said = b20_break(tmp, "unasked", B20_FAKE, more=())
    check("b20 477 without --break it is only offered", code == 0 and "NOTE BREAK 選用" in said and "PROVES_NOTHING" not in said, (code, said))
    code, said = b20_break(tmp, "words", B20_FAKE, code_text="def fee(n):\n    # the fee is 0 == free\n    return 0\n")
    check("b20 477 only a remark changed: not checked, no warning", code == 0 and "~ NOT_CHECKED BREAK" in said and "PROVES_NOTHING" not in said, (code, said))
    code, said = b20_break(tmp, "far", B20_FAKE, more=("--break", "app.py:99"))
    check("b20 477 a line that is not there", code == 0 and "~ NOT_CHECKED BREAK" in said, (code, said))

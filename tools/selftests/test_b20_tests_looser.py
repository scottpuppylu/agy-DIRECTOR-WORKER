"""6.0.0 KI-477: a change that makes a check easier to pass is listed for the Director, once; it judges nothing."""

B20_TEST = '''import unittest


class T(unittest.TestCase):
    def test_total(self):
        got = total([1, 2])
        self.assertEqual(got, 3)
        self.assertTrue(got > 0)

    def test_empty(self):
        self.assertEqual(total([]), 0)

    def test_fast(self):
        self.assertLess(seconds(total), 5)

    def test_tax(self):
        self.assertEqual(old_tax(100), 5)
'''
B20_CODE = "def total(rows):\n    return sum(rows)\n\n\ndef old_tax(n):\n    return n * 0.05\n"
B20_JS = "it('adds', () => {\n  expect(add(1, 2)).toBe(3)\n})\nit('waits', async () => {\n  await ready({ timeout: 5000 })\n})\n"
B20_CI = "jobs:\n  test:\n    steps:\n      - run: npm test\n"
B20_LOOSER_ORDER = "# WO-7 total\nBASE_REF = {base}\nSCOPE:\n- src/**\n- tests/**\n- .github/**\n- web/**\nFORBIDDEN:\n- NONE\n"


def b20_looser_project(tmp, name):
    root = tmp / name
    f502_write(root, {"src/total.py": B20_CODE, "tests/test_total.py": B20_TEST, "web/add.test.js": B20_JS, ".github/workflows/ci.yml": B20_CI, "src/settings.py": "TIMEOUT = 5\n"})
    p520_git(root, "init", "-q")
    p520_git(root, "config", "user.name", "selftest")
    p520_git(root, "config", "user.email", "selftest@example.invalid")
    base = p520_commit(root, "all")
    order = tmp / f"{name}_DIRECTOR/orders/WO-7.md"
    f502_write(order.parent, {"WO-7.md": B20_LOOSER_ORDER.format(base=base)})
    return root, order, base


def b20_looser(root, order, files, *more, commit=None):
    """(exit code, the CHECK_LOOSER lines, all of it) of scope_check.py after FILES changed (None: gone)."""
    base = p520_git(root, "rev-parse", "HEAD")
    for path, text in files.items():
        (root / path).unlink() if text is None else f502_write(root, {path: text})
    if commit:
        head = p520_commit(root, commit)
        more = ("--candidate", head, *more)
    code, out = run("scope_check.py", "--order", order, "--repo", root, *more)
    p520_git(root, "reset", "-q", "--hard", base)
    p520_git(root, "clean", "-fdq")
    return code, [line for line in out.splitlines() if "CHECK_LOOSER" in line], out


def test_b20_tests_a_check_made_easier_is_listed(tmp):
    """Each way of making a check easier is named with its file; the verdict and the exit code stay what they were."""
    root, order, _ = b20_looser_project(tmp, "easier")
    place, js, ci = "tests/test_total.py", "web/add.test.js", ".github/workflows/ci.yml"
    for name, want, files in (
            ("a test taken out", ["拿掉測試", "test_empty"], {place: B20_TEST.replace("    def test_empty(self):\n        self.assertEqual(total([]), 0)\n\n", "")}),
            ("a test that runs no more under its new name", ["拿掉測試", "test_empty"], {place: B20_TEST.replace("def test_empty", "def later_test_empty")}),
            ("a whole test file gone", ["拿掉測試", "test_total", "等 4 處"], {place: None}),
            ("skipped", ["跳過測試"], {place: B20_TEST.replace("    def test_empty", "    @unittest.skip('later')\n    def test_empty")}),
            ("only one left running", ["只跑其中一個"], {js: B20_JS.replace("it('adds'", "it.only('adds'")}),
            ("a wider limit", ["門檻放寬", "5 → 50"], {place: B20_TEST.replace("total), 5)", "total), 50)")}),
            ("a longer timeout", ["門檻放寬", "timeout 5000 → 60000"], {js: B20_JS.replace("5000", "60000")}),
            ("exact made loose", ["檢查變寬"], {place: B20_TEST.replace("self.assertEqual(got, 3)", "self.assertTrue(got)")}),
            ("exact made loose, the other language", ["檢查變寬"], {js: B20_JS.replace(".toBe(3)", ".toBeGreaterThan(0)")}),
            ("fewer checks in a test", ["測試裡的檢查變少", "test_total（2 → 1）"], {place: B20_TEST.replace("        self.assertEqual(got, 3)\n", "")}),
            ("a checker silenced", ["叫檢查工具不要管"], {"src/total.py": B20_CODE.replace("sum(rows)", "sum(rows)  # type: ignore")}),
            ("a step that may fail", ["失敗也算過"], {ci: B20_CI.replace("npm test", "npm test || true")})):
        code, lines, out = b20_looser(root, order, files)
        check(f"b20 477 listed once, the verdict stays: {name}", code == 0 and len(lines) == 1 and all(w in lines[0] for w in want)
              and next(iter(files)) in lines[0] and out.splitlines()[-1].startswith("SCOPE_CHECK: PASS"), (code, out[-900:]))
    code, lines, out = b20_looser(root, order, {"src/total.py": B20_CODE + "\n"}, commit="WO-7 total [skip ci]")
    check("b20 477 the build in the cloud was skipped", code == 0 and len(lines) == 1 and "跳過雲端檢查" in lines[0], out[-900:])


def test_b20_tests_honest_changes_are_not_listed(tmp):
    """Nothing is said about a stricter check, a new or a moved test, a test that went with what it tested, or a product's own timeout."""
    root, order, _ = b20_looser_project(tmp, "honest")
    place = "tests/test_total.py"
    tax = "\n    def test_tax(self):\n        self.assertEqual(old_tax(100), 5)\n"
    empty = "    def test_empty(self):\n        self.assertEqual(total([]), 0)\n\n"
    for name, files in (
            ("a stricter limit", {place: B20_TEST.replace("total), 5)", "total), 2)")}),
            ("a new test, more checks", {place: B20_TEST + "\n    def test_more(self):\n        self.assertEqual(total([5]), 5)\n"}),
            ("a function removed with its test", {"src/total.py": B20_CODE.split("\n\n\ndef old_tax")[0] + "\n", place: B20_TEST.replace(tax, "")}),
            ("a test in another file", {place: B20_TEST.replace(empty, ""), "tests/test_empty.py": "import unittest\n\n\nclass E(unittest.TestCase):\n" + empty}),
            ("another name", {place: B20_TEST.replace("test_empty", "test_nothing_to_add")}),
            ("another expected value", {place: B20_TEST.replace("got, 3)", "got, 4)")}),
            ("the product's own timeout", {"src/settings.py": "TIMEOUT = 50\n"}),
            ("words", {"src/notes.md": "it.skip( and # noqa and || true\n"}),
            ("a new test for one system", {place: B20_TEST + "\n    @unittest.skipIf(WINDOWS, 'no links')\n    def test_link(self):\n        self.assertTrue(link())\n"})):
        code, lines, out = b20_looser(root, order, files)
        check(f"b20 477 nothing is said: {name}", code == 0 and not lines, (code, lines, out[-900:]))


def test_b20_tests_explained_once(tmp):
    """The Director's reason behind the number ends it; an empty one does not, and what is loosened further is asked about again."""
    root, order, _ = b20_looser_project(tmp, "told")
    wide = {"tests/test_total.py": B20_TEST.replace("total), 5)", "total), 50)")}
    line = b20_looser(root, order, wide)[1][0]
    key = re.search(r"\bk[0-9a-f]{8}\b", line)[0]
    log = order.parent.parent / "DIRECTOR_LOG.md"
    _write_text(log, f"看過 {key}\n")
    check("b20 477 a number without a reason is no explanation", len(b20_looser(root, order, wide)[1]) == 1)
    _write_text(log, f"12-26 看過 {key} 雲端機器比較慢\n")
    code, lines, out = b20_looser(root, order, wide)
    check("b20 477 explained once, not listed again", code == 0 and not lines, out[-600:])
    check("b20 477 nor when it is committed", not b20_looser(root, order, wide, commit="WO-7 wider")[1])
    check("b20 477 made wider again: asked again", len(b20_looser(root, order, {"tests/test_total.py": B20_TEST.replace("total), 5)", "total), 500)")})[1]) == 1)

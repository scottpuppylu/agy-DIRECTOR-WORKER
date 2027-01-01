"""6.2.0: 69 reports were said at every stop, and two orders with the same opening words were one."""


REPORT_620 = "# TASK REPORT WO-1\n\nORDER: WO-1.md REVISION 1\nRESULT: PASS\nDONE: x\n"


def git_620(root, *args):
    subprocess.run(["git", "-C", str(root), "-c", "user.name=t", "-c", "user.email=t@example.invalid", *args], check=True, capture_output=True)


def reports_620(tmp, name, count):
    """A project with COUNT reports that did not pass; (dw, its state folder, say): say(n, **row) changes the record of report N."""
    dw, root = load_tool_240("dw"), tmp / name
    f502_write(root, {"DIRECTOR/DIRECTOR_LOG.md": "# log\n", "DIRECTOR/orders/WO-1.md": "# WO-1 x\n\nREVISION: 1\n- SCOPE: app.py\n"})
    git_620(root, "init", "-q"), git_620(root, "commit", "-q", "--allow-empty", "-m", "begin")
    state = root / ".dw_state"

    def say(n, **row):
        report, order = root / f"DIRECTOR/reports/r{n}.md", root / "DIRECTOR/orders/WO-1.md"
        f502_write(root, {f".dw_state/hand_in/{n}.json": json.dumps({"run": "r", "state": "done", "code": 1, "report": str(report), "order": str(order), "repo": str(root), "session": "s",
                                                                     "version": dw.version_of(report, order), "tries": 1, "ends": time.time() + 60, "todo": [f"what {n}"], "failed": [], **row})})
    for n in range(count):
        f502_write(root, {f"DIRECTOR/reports/r{n}.md": REPORT_620})
        say(n)
    begun = []
    dw.start = lambda report, *more: begun.append(report.name) or True
    return dw, root, state, say, begun


def test_620_a_result_is_said_once(tmp):
    """However many there are, and however often somebody commits; another result is said."""
    dw, root, state, say, begun = reports_620(tmp, "k620s", 60)
    first = dw.hand_in_lines(state, "s")
    check("ki620 many at once: three in full and one line", len(first) == 4 and "另外 57 份" in first[3] and all("項要處理" in x for x in first[:3]), first[:5])
    check("ki620 said once, also with 60", [dw.hand_in_lines(state, "s") for _ in range(3)] == [[], [], []])
    say(5, todo=["another"])
    check("ki620 another result is said", ["another" in x for x in dw.hand_in_lines(state, "s")] == [True])
    git_620(root, "commit", "-q", "--allow-empty", "-m", "n")
    check("ki620 a commit: looked at again, nothing said", dw.hand_in_lines(state, "s") == [] and len(begun) == 60, len(begun))
    say(7)
    check("ki620 and the same result after it is not said", dw.hand_in_lines(state, "s") == [])
    say(8, code=0, todo=[])
    say(9, todo=["worse"])
    check("ki620 a worse one is", ["worse" in x for x in dw.hand_in_lines(state, "s")] == [True])
    f502_write(root, {"DIRECTOR/reports/r3.md": REPORT_620 + "more\n"})
    said = dw.hand_in_lines(state, "s")
    check("ki620 written again: no pass until it is checked", len(said) == 1 and "還沒查到現在這一版" in said[0] and "r3.md" in said[0], said)
    module = mutant(TOOLS / "dw.py", [("        if mark != before:\n", "        if True:\n")], "ki620_said")
    if module is not None:
        module.start = lambda *a: True
        killed("ki620 it is said every time", len(module.hand_in_lines(state, "s")) > 0)


def test_620_an_old_report_is_left_alone(tmp):
    """One that did not pass a day ago is not checked again for a commit; one that passed is, and a new one is."""
    dw, root, state, say, begun = reports_620(tmp, "k620o", 3)
    say(1, code=0, todo=[])
    for n in (0, 1):
        os.utime(root / f"DIRECTOR/reports/r{n}.md", (time.time() - 2 * 86400,) * 2)
    dw.hand_in_lines(state, "s")
    git_620(root, "commit", "-q", "--allow-empty", "-m", "n")
    dw.hand_in_lines(state, "s")
    check("ki620 which are checked again", sorted(begun) == ["r1.md", "r2.md"], begun)


def test_620_two_orders_are_two_things(tmp):
    """The same opening with another order is not handed out a second time; the same order, or none, is."""
    hints, state = load_tool_240("rule_hints"), tmp / "k620h" / ".dw_state"
    opening = "LANG = zh-TW 你是這個專案的工作線，先讀完整份工單再動手，只改工單列出的檔，做完交報告，不准提交也不准推送，遇到問題先回報總監。工單："
    now = datetime.datetime.now().astimezone()
    hints._handed(state, opening + "orders/WO-041_grass.md", now)
    cases = {"another order": (opening + "orders/WO-042_switches.md", False), "the same order": (opening + "orders/WO-041_grass.md", True), "no order named": (opening, True),
             "the same number, written in another way": (opening + "WO-041", True)}
    wrong = [name for name, (text, want) in cases.items() if bool(hints.handed_before(state, text)) != want]
    check("ki620 the order says whether it is the same", not wrong, wrong)
    names = {"WO-042_switch_evidence.md": "WO-042", "WO_E23.md": "WO-E23", "WO-05B7R5": "WO-05B7R5", "two-WO-1": "", "nothing": "", "看 wo-7，再看 WO-8": "WO-7"}
    wrong = {text: hints.order_named(text) for text, want in names.items() if hints.order_named(text) != want}
    check("ki620 the name of an order", not wrong, wrong)

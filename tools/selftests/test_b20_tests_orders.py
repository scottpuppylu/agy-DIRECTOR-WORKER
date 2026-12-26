"""6.0.0 KI-477: what a new revision of an order asks less is listed; an order that went out three times without an answer is looked into first."""

B20_AC = """# WO-7 fee
GOVERNANCE = Standard
REVISION = {rev}
| ID | 類型 | 要求 | 驗證方法 | 預期 |
|---|---|---|---|---|
{rows}
"""
B20_ROWS = {"AC-1": "| AC-1 | AUTO | 費用算對 | `python -m unittest` | exit 0 |", "AC-2": "| AC-2 | AUTO | 夠快 | 量十次 | ≤ 200 ms，成功至少 95 % |", "AC-3": "| AC-3 | REVIEW | 版面清楚 | 看圖 | 字看得清楚 |"}


def b20_sent(tmp, name, rows, log_ack=True):
    """The output of gate_check.py --hash for revision 2 of an order whose revision 1 was looked at, went out, and was then written over."""
    root = tmp / re.sub(r"\W+", "_", name)
    order, log = root / "DIRECTOR/orders/WO-7.md", root / "DIRECTOR/DIRECTOR_LOG.md"
    f502_write(root, {"DIRECTOR/director_work.json": '{"schema_version": 1}', "DIRECTOR/DIRECTOR_LOG.md": "# log\n", "DIRECTOR/orders/WO-7.md": B20_AC.format(rev=1, rows="\n".join(B20_ROWS.values()))})
    out = run("gate_check.py", "--hash", order)[1]
    check(f"b20 477 order, first version says nothing: {name}", "AC_LOOSER" not in out and "NOT_CHECKED 和上一次" not in out, out)
    if log_ack:
        log.write_text(f"DISPATCH WO-7 rev=1 sha={load_tool_240('gate_check').order_hash(order.read_bytes())}\n", encoding="utf-8")
    _write_text(order, B20_AC.format(rev=2, rows="\n".join(rows)))
    return root, run("gate_check.py", "--hash", order)[1]


def test_b20_tests_an_order_that_asks_less(tmp):
    """Gone, a person instead of a program, a limit that lets more through, an empty result: named with the AC; explained once it is quiet."""
    for name, ac, want, rows in (
            ("one is gone", "AC-1", "整條不見了：費用算對", [B20_ROWS["AC-2"], B20_ROWS["AC-3"]]),
            ("a person looks now", "AC-1", "原本程式檢查，改成 PO", [B20_ROWS["AC-1"].replace("AUTO", "PO"), B20_ROWS["AC-2"], B20_ROWS["AC-3"]]),
            ("slower is fine now", "AC-2", "預期放寬：≤ 200 → ≤ 500", [B20_ROWS["AC-1"], B20_ROWS["AC-2"].replace("200", "500"), B20_ROWS["AC-3"]]),
            ("fewer have to work", "AC-2", "預期放寬：至少 95 → 至少 80", [B20_ROWS["AC-1"], B20_ROWS["AC-2"].replace("95", "80"), B20_ROWS["AC-3"]]),
            ("nothing is expected", "AC-3", "預期空掉了", [B20_ROWS["AC-1"], B20_ROWS["AC-2"], B20_ROWS["AC-3"].replace("字看得清楚", "")])):
        root, out = b20_sent(tmp, name, rows)
        lines = [x for x in out.splitlines() if "AC_LOOSER" in x]
        check(f"b20 477 order: {name}", len(lines) == 1 and f"WO-7 {ac}（和派出的 rev=1 比）{want}" in lines[0], out)
        with (root / "DIRECTOR/DIRECTOR_LOG.md").open("a", encoding="utf-8") as log:
            log.write(f"看過 {re.search(r'k[0-9a-f]{8}', lines[0] if lines else 'k00000000')[0]} 他說可以\n")
        check(f"b20 477 order, explained once: {name}", "AC_LOOSER" not in run("gate_check.py", "--hash", root / "DIRECTOR/orders/WO-7.md")[1])
    root = tmp / "one_is_gone"
    shutil.rmtree(root / "DIRECTOR/.dw_state")
    said = run("gate_check.py", "--hash", root / "DIRECTOR/orders/WO-7.md")
    check("b20 477 order: the version that went out is nowhere: said, not guessed", "~ NOTE NOT_CHECKED 和上一次派出的 rev=1" in said[1], said)


def test_b20_tests_an_order_that_asks_the_same(tmp):
    """Quiet: stricter, one more, another number for the same thing, a version that never went out; words that changed are only a note."""
    r = B20_ROWS
    for name, rows, sent in (("the same", list(r.values()), True), ("stricter", [r["AC-1"], r["AC-2"].replace("200", "100").replace("95", "99"), r["AC-3"].replace("REVIEW", "AUTO")], True), ("one more", [*r.values(), "| AC-4 | AUTO | 新的 | 跑 | exit 0 |"], True),
                             ("renumbered", [r["AC-2"].replace("AC-2", "AC-1"), r["AC-1"].replace("AC-1", "AC-2"), r["AC-3"]], True), ("never went out", [r["AC-3"]], False)):
        out = b20_sent(tmp, name, rows, sent)[1]
        check(f"b20 477 order quiet: {name}", "AC_LOOSER" not in out and "NOT_CHECKED 和上一次" not in out, out)
    out = b20_sent(tmp, "other words", [r["AC-1"].replace("費用算對", "費用和折扣算對"), r["AC-2"], r["AC-3"]])[1]
    check("b20 477 order: other words are one note", "AC_LOOSER" not in out and "~ NOTE WO-7 改寫過" in out and "AC-1" in out, out)


def test_b20_tests_sent_three_times(tmp):
    """Three times out and nobody answered: said with --log, --overdue and before it goes out again; not when somebody answered, with another
    version in a log that asks for no answer, or for another order."""
    a, b, c = ("a" * 64, "b" * 64, "c" * 64)
    line = lambda wo, sha, more="": f"2026-12-20 10:00 | DISPATCH {wo} rev=1 sha={sha}{more}\n"  # noqa: E731
    tmp = tmp / "b20_three_times"  # a project of its own: what is left at the top is found by the tests that come after
    log, by = tmp / "DIRECTOR/DIRECTOR_LOG.md", " | ACK_BY=2026-12-20T11:00:00+08:00"
    f502_write(tmp, {"DIRECTOR/director_work.json": '{"schema_version": 1}', "DIRECTOR/orders/WO-7.md": B20_AC.format(rev=1, rows=B20_ROWS["AC-1"]), "DIRECTOR/orders/WO-8.md": B20_AC.format(rev=1, rows=B20_ROWS["AC-1"]).replace("WO-7", "WO-8")})
    three = line("WO-7", a) * 3
    for name, text, want in (
            ("three times the same", three, True), ("three versions, each asks for an answer", line("WO-7", a, by) + line("WO-7", b, by) + line("WO-7", c, by), True), ("answered, then three more", three + "ACK WO-7\n" + three, True),
            ("twice", line("WO-7", a) * 2, False), ("answered", three + "2026-12-20 12:00 | ACK WO-7 | w1\n", False), ("taken up again", line("WO-7", a) * 2 + "RESUMED WO-7 | redo=NONE\n" + line("WO-7", a), False),
            ("three versions in a log without answers", line("WO-7", a) + line("WO-7", b) + line("WO-7", c), False), ("three orders", line("WO-7", a) + line("WO-8", a) + line("WO-9", a), False)):
        _write_text(log, text)
        code, out = run("dispatch_check.py", "--log", log)
        check(f"b20 477 three times: {name}", ("DISPATCH_SILENT" in out) == want and "DISPATCH_CHECK:" in out, (code, out))
    _write_text(log, three)
    check("b20 477 three times: --overdue says it", "WO-7 連派 3 次都沒有回應" in run("dispatch_check.py", "--log", log, "--overdue")[1])
    seven, eight = (run("dispatch_check.py", "--order", tmp / f"DIRECTOR/orders/WO-{n}.md", "--log", log)[1] for n in (7, 8))
    check("b20 477 three times: said before it goes out again, not for another order", "DISPATCH_SILENT" in seven and "DISPATCH_SILENT" not in eight, (seven[-900:], eight[-900:]))
    _write_text(log, three + f"看過 {re.search(r'k[0-9a-f]{8}', seven + ' k00000000')[0]} 對方那台關機，已問到\n")
    check("b20 477 three times: explained once", "DISPATCH_SILENT" not in run("dispatch_check.py", "--log", log)[1])

"""6.0.0 KI-458, KI-469: what was asked for or decided is not lost without a word, and a better way a worker offered gets an answer."""

B20L_DAY = datetime.date(2026, 12, 26)
B20L_HEAD = "## A. PO 決定\n| ID | 日期 | 決定 | 狀態 |\n|---|---|---|---|\n"
B20L_CLOSE = "# GATE VERDICT\nORDER: {0}.md REVISION 1\nVERDICT_ROUND: {1}\n\n## A. 判定\nPASS\n下一步：{2}\n\n{3}\n"


def b20l_row(ident, what, state="未生效", due="2099-01-01", owner="甲", proof=""):
    return f"| {ident} | {what} | 首頁 | {state} | {proof} | {owner} | {due} |\n"


def b20l_said(module, director, day=B20L_DAY, **more):
    """{code: the text of its line} of the reminders of these tests."""
    ours = ("REQUEST_ROW_GONE", "REQUEST_PUT_BACK", "REQUEST_NOBODY", "REQUEST_ORDER_DONE", "REQUEST_ID_UNKNOWN", "DECISION_ORDER_DONE", "HANDOVER_NOT_EMPTY", "BETTER_WAY_OPEN")
    found = module.look(director, today=day, words=False, **more)
    if set(ours) & set(found["stops"]):
        raise AssertionError(f"a reminder stops: {found['stops']}")
    return {line.split()[1]: line for line in found["lines"] if line.split()[1] in ours}


def b20l_commit(root, day, files):
    f502_write(root, files)
    p520_git(root, "add", "-A")
    subprocess.run(["git", "-C", str(root), "commit", "-q", "-m", "book"], check=True, capture_output=True, env={**os.environ, "GIT_COMMITTER_DATE": f"{day}T10:00:00", "GIT_AUTHOR_DATE": f"{day}T10:00:00"})


def test_b20_req_rows_do_not_get_lost(tmp):
    """KI-458: a row taken out, put back twice, with no order for a week, or left open when its orders closed is listed; the harmless ones are not."""
    root = p520_project(tmp / "b20l_rows", {"DIRECTOR/orders/WO-1.md": "# WO-1 做選單\nTRACES_TO = R-3, R-44\n", "DIRECTOR/orders/WO-2.md": "# WO-2 換字\nTRACES_TO = R-4, R-5\n",
                                            "DIRECTOR/orders/WO-3.md": "# WO-3 收尾\nTRACES_TO = R-5, DD-9\n"})
    director, module, book = root / "DIRECTOR", load_tool_240("request_ledger"), "DIRECTOR/REQUESTS.md"
    first = b20l_row("R-1", "換照片") + b20l_row("R-2", "新選單", due="2026-12-10") + b20l_row("R-3", "大按鈕") + b20l_row("R-4", "改字體") + b20l_row("R-5", "手機版") + b20l_row("R-6", "搬走的") + b20l_row("R-8", "沒人做的") + b20l_row("R-9", "做完就拿掉", "已生效", proof="1.0 看得到")
    b20l_commit(root, "2026-12-01", {book: P520_REQ + first})
    b20l_commit(root, "2026-12-09", {book: P520_REQ + first.replace("2026-12-10", "2026-12-20")})
    now = b20l_row("R-2", "新選單", due="2026-12-30") + b20l_row("R-3", "大按鈕") + b20l_row("R-4", "改字體") + b20l_row("R-5", "手機版") + b20l_row("R-7", "搬走的") + b20l_row("R-8", "沒人做的") + b20l_row("R-10", "剛登記")
    b20l_commit(root, "2026-12-24", {book: P520_REQ + now, "DIRECTOR/reviews/WO-1_VERDICT.md": B20L_CLOSE.format("WO-1", 1, "ACCEPT_AND_CLOSE", ""),
                                     "DIRECTOR/reviews/WO-2_VERDICT_1.md": B20L_CLOSE.format("WO-2", 1, "ACCEPT_AND_CLOSE", ""), "DIRECTOR/reviews/WO-2_VERDICT_2.md": B20L_CLOSE.format("WO-2", 2, "CONTINUE_SAME_WORKER", "")})
    said = b20l_said(module, director)
    want = {"REQUEST_ROW_GONE": ["R-1"], "REQUEST_PUT_BACK": ["R-2"], "REQUEST_NOBODY": ["R-2", "R-8"], "REQUEST_ORDER_DONE": ["R-3"], "REQUEST_ID_UNKNOWN": ["R-44"]}
    ids = {code: re.findall(r"R-\d+", line.split("：")[0]) for code, line in said.items()}
    check("b20 req 458 each kind is listed, and only what belongs there", ids == want, said)
    check("b20 req 458 an order that names a row nobody has", "WO-1 寫的 R-44" in said.get("REQUEST_ID_UNKNOWN", "") and "DD-9" not in said.get("REQUEST_ID_UNKNOWN", ""), said)
    keys = sorted({k for line in said.values() for k in re.findall(r"（k([0-9a-f]{8})）", line)})
    told = "\n".join(f"看過 k{k} 已經和使用者說過" for k in keys)
    f502_write(root, {book: P520_REQ + now + "\n" + told + "\n"})
    check("b20 req 458 explained once, not listed again", len(keys) == 6 and b20l_said(module, director) == {}, b20l_said(module, director))
    f502_write(root, {book: P520_REQ + now + "\n" + "\n".join(f"看過 k{k}" for k in keys) + "\n"})
    check("b20 req 458 a number with no reason explains nothing", len(b20l_said(module, director)) == 5)
    f502_write(root, {book: P520_REQ + now, "DIRECTOR/REQUESTS_ARCHIVE.md": P520_REQ + b20l_row("R-1", "換照片")})
    check("b20 req 458 a row in another table is only moved", "REQUEST_ROW_GONE" not in b20l_said(module, director))
    broken = mutant(TOOLS / "request_ledger.py", [("and known[i][\"open\"] and re.sub", "and known[i][\"open\"] and False and re.sub")], "b20l_gone")
    (director / "REQUESTS_ARCHIVE.md").unlink()
    if broken:
        killed("b20 req 458 a row taken out", [1] if "REQUEST_ROW_GONE" not in b20l_said(broken, director) else [])


def test_b20_req_records_outside_git(tmp):
    """KI-458: the records of some projects are in no git: what was seen on an earlier day is remembered; a slip corrected the same day is no loss."""
    director, module = tmp / "b20l_plain" / "DIRECTOR", load_tool_240("request_ledger")
    f502_write(director, {"DIRECTOR_LOG.md": "log\n", "DECISION_REGISTER.md": "# 決定\n", "REQUESTS.md": P520_REQ + b20l_row("R-1", "換照片") + b20l_row("R-2", "打錯的")})
    monday = datetime.date(2026, 12, 14)
    first = b20l_said(module, director, monday)
    f502_write(director, {"REQUESTS.md": P520_REQ + b20l_row("R-1", "換照片")})
    same_day = b20l_said(module, director, monday)
    check("b20 req 458 no git: nothing on the first day", first == {} and same_day == {}, (first, same_day))
    f502_write(director, {"REQUESTS.md": P520_REQ + b20l_row("R-3", "新的")})
    later = b20l_said(module, director, monday + datetime.timedelta(days=2))
    check("b20 req 458 no git: the row that was there is missed", "R-1 換照片" in later.get("REQUEST_ROW_GONE", ""), later)


def test_b20_req_decisions_of_a_closed_order(tmp):
    """KI-458: a decision that goes to an order (去處) and that its report never names is listed when it closes and in the hand-over; `left` shows it before."""
    rows = {"PO-1": "| PO-1 | 2026-12-06 | 指定打擊不要單獨一頁 | 去處：WO-20 |", "PO-2": "| PO-2 | 2026-12-06 | 字放大 | 去處：WO-20 |",
            "PO-3": "| PO-3 | 2026-12-06 | 換底色 | 去處：WO-20、WO-21 |", "PO-4": "| PO-4 | 2026-12-06 | 加音樂（去處：WO-20） | 取消 |",
            "PO-5": "| PO-5 | 2026-12-06 | WO-20 做得不錯，照這樣 | ACTIVE |", "PO-6": "| PO-6 | 2026-12-06 | 換圖示 | WO-21（下一輪） |"}
    root = p520_project(tmp / "b20l_dec", {"DIRECTOR/DECISION_REGISTER.md": B20L_HEAD + "\n".join(rows.values()) + "\n", "DIRECTOR/orders/WO-20-layout.md": "# WO-20 版面\n", "DIRECTOR/orders/WO-21-look.md": "# WO-21 外觀\nTRACES_TO = PO-5, PO-6\n",
                                           "DIRECTOR/REQUESTS.md": P520_REQ + b20l_row("R-1", "按鈕靠右", owner="WO-20", due="2099-01-01"), "DIRECTOR/reports/WO-20_TASK_REPORT.md": "RESULT: PASS\nPO-2 做好了，字放大到 18\n"})
    director, module = root / "DIRECTOR", load_tool_240("request_ledger")
    check("b20 req 458 the order is not closed: no reminder", b20l_said(module, director) == {}, b20l_said(module, director))
    code, out = run("request_ledger.py", "left", "--order", "WO-20", "--director", director)
    listed = lambda text: sorted(re.findall(r"^~ (?:WARN ORDER_ITEM_OPEN )?(\S+)", text, re.M))  # noqa: E731
    check("b20 req 458 what goes to an order, before it closes", code == 0 and listed(out) == ["PO-1", "PO-2", "PO-3", "R-1"] and re.search(r"WARN ORDER_ITEM_OPEN PO-1 ", out) and re.search(r"^~ PO-2 ", out, re.M), out)
    done = lambda text: run("dw.py", "done", _write_text(director / "reports" / "WO-20_TASK_REPORT.md", text), director / "orders" / "WO-20-layout.md", "--repo", root)[1]  # noqa: E731
    out = done("RESULT: PASS\nPO-2 做好了，字放大到 18\n")
    part = out.split("== 指派給這張單的要求和決定")[-1].split("\n== ")[0]
    check("b20 req 458 dw.py done shows what the report does not name", listed(part) == ["PO-1", "PO-3", "R-1"] and "PO-2" not in part, part)
    check("b20 req 458 it is only told", not re.search(r"^TODO dw done:.*指派給這張單", out, re.M), out[-600:])
    out = done("RESULT: PASS\nPO-1、PO-3、R-1 沒做，下一輪；PO-2 做好了\n")
    check("b20 req 458 dw.py done is quiet when all are named", "== 指派給這張單的要求和決定" in out and "ORDER_ITEM_OPEN" not in out, out[:900])
    done("RESULT: PASS\nPO-2 做好了，字放大到 18\n")
    code, out = run("request_ledger.py", "left", "--order", director / "orders" / "WO-21-look.md", "--director", director)
    check("b20 req 458 the ones its TRACES_TO names too, each once", code == 0 and listed(out) == ["PO-3", "PO-5", "PO-6"], out)
    draft = module.handover(director)
    check("b20 req 458 the hand-over says what is still open", "沒看到結案紀錄的工單 2 張，指派給它們的決定 4 條：WO-20（PO-1、PO-2、PO-3）；WO-21（PO-6）" in draft and "還沒結案" not in draft, draft)
    line = (re.search(r"「(\S+ \| DONE WO-20 結案)」", draft) or ["", ""])[1]
    _write_text(director / "DIRECTOR_LOG.md", line + "\n")
    check("b20 req 458 with the line it names the order is closed", line and "WO-20（" not in module.handover(director) and "工單 1 張" in module.handover(director), module.handover(director))
    _write_text(director / "DIRECTOR_LOG.md", "WO-20 結案。\n")
    check("b20 req 458 a sentence is no record", "WO-20（" in module.handover(director))
    _write_text(director / "DIRECTOR_LOG.md", "2026-12-20 | DISPATCH WO-20 rev=1 sha=" + "a" * 64 + "\n2026-12-21 | DONE WO-20 收工\n")
    said = b20l_said(module, director)
    check("b20 req 458 closed: the ones nobody spoke of", "WO-20：PO-1（" in said.get("DECISION_ORDER_DONE", "") and "R-1" in said.get("REQUEST_ORDER_DONE", ""), said)
    left = module.handover(director).split("## 還有什麼沒做")[1]
    check("b20 req 458 the hand-over does not say nothing", "指定打擊不要單獨一頁（PO-1；指派給 WO-20" in left and "沒有。" not in left and "PO-2" not in left and "PO-5" not in left, left)
    _write_text(director / "message.md", "<!-- dw: po-message -->\n# 交件\n\n## 你要的做到沒\n做好了。\n\n## 我替你決定了什麼\n沒有。\n\n## 還有什麼沒做\n\n沒有。\n")
    check("b20 req 458 the message says nothing is left: told", "message.md" in b20l_said(module, director).get("HANDOVER_NOT_EMPTY", ""), b20l_said(module, director))
    key = re.search(r"k([0-9a-f]{8})", said["DECISION_ORDER_DONE"])[1]
    _write_text(director / "DECISION_REGISTER.md", B20L_HEAD + "\n".join(rows.values()) + f"\n\n看過 k{key} 併進打線頁了\n")
    check("b20 req 458 explained once", "DECISION_ORDER_DONE" not in b20l_said(module, director) and "PO-1" not in module.handover(director))
    _write_text(director / "DECISION_REGISTER.md", B20L_HEAD + "\n".join(rows.values()) + "\n")
    _write_text(director / "DIRECTOR_LOG.md", "2026-12-21 | DONE WO-20 收工\n2026-12-22 | DISPATCH WO-20 rev=2 sha=" + "b" * 64 + "\n")
    check("b20 req 458 handed out again: open", "DECISION_ORDER_DONE" not in b20l_said(module, director))


def test_b20_req_a_better_way_gets_an_answer(tmp):
    """KI-469: 採用, 不採用 + why or 之後做 + a moment somebody can see, in the verdict of that order or the register; only then it is not listed."""
    root = p520_project(tmp / "b20l_better", {"DIRECTOR/orders/WO-7-menu.md": "# WO-7 選單\n"})
    director, module = root / "DIRECTOR", load_tool_240("request_ledger")
    way, head = "BETTER_WAY:\n- BW-1 改成用選的｜不會打錯｜多半天\n", "RESULT: PASS\n"
    cases = {  # name: (report, verdict, register, what it lacks or "")
        "nobody answered": (way, "", "", "還沒有人回"), "the verdict speaks of something else": (way, "選了 A。", "", "還沒有人回"), "no reason": (way, "- BW-1：不採用", "", "沒寫原因"),
        "no moment": (way, "- BW-1：之後做，有空再說", "", "沒寫看得到的叫醒時機"), "one of two": (way + "- BW-2 拿掉第三頁｜少一步｜改說明\n", "- BW-1：採用", "", "BW-2"),
        "another order's line": (way, "", "| DD-3 | WO-8 BW-1：採用 |\n", "還沒有人回"),
        "taken": (way, "- **BW-1**：採用，排進 WO-9", "", ""), "not taken, why": (way, "- BW-1：不採用，因為他要保留手寫", "", ""), "later, when": (way, "- BW-1：之後做，等 v2.1", "", ""),
        "in the register": (way, "", "| DD-3 | WO-7 BW-1：不採用，因為太貴 |\n", ""), "none offered": ("BETTER_WAY: NONE\n", "", "", ""),
        "the blank of the form": ("BETTER_WAY: <NONE 或更好的做法>\n- BW-1 <做法>｜<好在哪>｜<代價>\n", "", "", ""), "an old report": ("DECISIONS_NEEDED: 其實有更好的做法\n", "", "", "")}

    def wrong(tool):
        bad = []
        for name, (report, verdict, register, want) in cases.items():
            f502_write(director, {"reports/WO-7_TASK_REPORT.md": head + report, "DECISION_REGISTER.md": register, "reviews/WO-7_GATE_VERDICT.md": B20L_CLOSE.format("WO-7-menu", 1, "CONTINUE_SAME_WORKER", verdict)})
            line = b20l_said(tool, director).get("BETTER_WAY_OPEN", "")
            if bool(line) != bool(want) or want not in line or name == "one of two" and "WO-7 BW-1" in line:
                bad.append(f"{name}: {line}")
        return bad
    check("b20 req 469 a better way gets an answer", not (left := wrong(module)), "\n".join(left))
    broken = mutant(TOOLS / "request_ledger.py", [('if said.get(code, "x")]', "if False]")], "b20l_better")
    if broken:
        killed("b20 req 469 nobody answered", wrong(broken))

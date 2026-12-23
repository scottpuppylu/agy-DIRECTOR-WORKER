"""6.0.0 乙2b2: a number in the last line is not a check (KI-411): what was not looked at is said."""


def test_b2b2_what_was_not_compared_is_said(tmp):
    """UNUSED_SAFEGUARDS A5, A7, A8, A10, A12, A13, A14: each used to end with OK, or with nothing at all."""
    root = tmp / "not_compared"
    sha = "a" * 64
    f502_write(root, {"DIRECTOR/DIRECTOR_LOG.md": f"DISPATCH WO-1 rev=1 sha={sha}\n", "DIRECTOR/evidence/DELIVERY.json": "{broken",
                      "R/RESUME_STATE.md": "# R\n做到哪：x\n", "N/RESUME_STATE.md": "# R\nFIX_ROUNDS: NONE\n",
                      "PLAN.md": "| 項目 | 依據 |\n|---|---|\n| a | AR-001 |\n"})
    log = root / "DIRECTOR/DIRECTOR_LOG.md"
    code, out = run("dispatch_check.py", "--overdue", "--log", log)
    check("b2b2 A7 nobody was asked to answer by a time", code == 0 and "ACK_CHECK: NOT_CHECKED records_with_ack_by=0" in out, out[-300:])
    log.write_text(f"DISPATCH WO-1 rev=1 sha={sha} | ACK_BY=2099-01-01T00:00:00+08:00\n", encoding="utf-8")
    code, out = run("dispatch_check.py", "--overdue", "--log", log)
    check("b2b2 A7 one was, and there is time left", code == 0 and "ACK_CHECK: OK records_with_ack_by=1" in out, out[-300:])
    code, out = run("dispatch_check.py", "--dup", "做一個選單")
    check("b2b2 A8 nothing to compare with", "DUP_CHECK: NOT_CHECKED compared=0" in out, out[-300:])
    code, out = run("round_check.py", "--dir", root / "R")
    check("b2b2 A10 no file says how many rounds", code == 0 and "ROUNDS: NOT_CHECKED" in out, out[-300:])
    code, out = run("round_check.py", "--dir", root / "N")
    check("b2b2 A10 NONE is an answer", code == 0 and "ROUNDS: PASS" in out, out[-300:])
    plan = load_tool_240("plan_check")
    found, real = io.TextIOWrapper(io.BytesIO(), encoding="utf-8"), sys.stdout
    plan.check_plan = lambda *a: ([], [], dict(items=1, ar=2, open_ki=0, carried=0, disposed=0, research=0))
    try:
        sys.stdout = found
        plan.main([str(root / "PLAN.md")])
    finally:
        sys.stdout = real
    found.seek(0)
    said = found.read()
    check("b2b2 A5 conclusions named but not compared", "NOT_CHECKED PLAN: 2 條引用的結論沒有對過" in said, said[-300:])
    gate = load_tool_240("gate_check")
    check("b2b2 A12 a reminder that broke says so", "NOT_CHECKED" in " ".join(gate.project_notes("no_such_tool", "x"))
          and "NOT_CHECKED" in " ".join(gate.project_notes("have_it", "no_such_name", 1)))
    notes = []
    gate.coordinator_review_problems(root / "DIRECTOR", notes)
    check("b2b2 A13 a delivery record nobody can read", any("NOT_CHECKED COORDINATOR" in n for n in notes), str(notes))
    notes = []
    gate.unlisted_notes_400(root / "DIRECTOR", root, None, notes)
    check("b2b2 A14 no register to compare with", any("NOT_CHECKED unlisted" in n for n in notes), str(notes))


def test_b2b2_examples_that_must_go_through_are_tried(tmp):
    """docs/07, docs/02: the no-false-block examples of an order are judged by the guards, not only counted; a report field that says nothing is named."""
    root = tmp / "examples"
    head = "SCOPE:\n- tools/hook_guard.py\n\n## 不誤擋\n- 目的：不亂推\n"
    f502_write(root, {"good.md": head + "1. `git status`\n2. `git commit -m 'push later'`\n3. 看設定檔\n- 為什麼提醒不夠：推了收不回\n\n## 別的\n1. `git push --force`\n",
                      "bad.md": head + "1. `git status`\n2. `git push --force origin main`\n3. `ls`\n", "none.md": "SCOPE:\n- docs/a.md\n",
                      "words.md": head + "1. 看設定檔\n2. 讀紀錄\n3. 存檔\n"})
    for name, want, says in (("good", 0, "stopped=0"), ("bad", 1, "FALSE_BLOCK example 2"), ("none", 3, "NOT_CHECKED"), ("words", 3, "第 1、2、3 個例子")):
        code, out = run("rules_purpose_check.py", "order", root / f"{name}.md")
        check(f"b2b2 examples {name}", code == want and says in out, f"{code} {out[-300:]}")
    gate = load_tool_240("gate_check")
    for text, want in (("# R\nRISKS: 待確認\nNEXT: -\n", True), ("# R\nRISKS: 沒有，因為只改字\nNEXT: 無\nWAIT: 待確認的只有字型\n", False)):
        notes = []
        try:
            gate.check_match(text, "# WO-1\n".encode(), notes)
        except Exception:  # noqa: BLE001 - the order here is only a title; the note comes first
            pass
        check(f"b2b2 a report field that says nothing: {want}", any("REPORT_SAYS_NOTHING" in n for n in notes) == want, str(notes))

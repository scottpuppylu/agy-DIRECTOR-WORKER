"""6.0.0 乙3a (KI-404): the word lists that never stopped anything (items 19-42). Each looks at a fact now, or says plainly that it only knows some
words and what the Director reads himself. One that must be seen, one that must stay quiet."""


def test_b3a_word_lists_that_only_remind(tmp):
    """Items 23 to 29: known issues, what was said before, stopped work, dates, manual steps, plan rows, new things."""
    top = tmp / "b3a_lists"
    known, have, dates = load_tool_240("known_issues_check"), load_tool_240("have_it"), load_tool_240("check_future_time")
    check("b3a 23 a status that only holds the word is no status", [known.status_kind(x) for x in ("尚未修好", "not done", "done", "延後")] == [None, None, "done", "closed"])
    f502_write(top, {"DIRECTOR/DECISION_REGISTER.md": "## 總待辦\n| TODO-1 | a | 選單 | x | y | 未完成 |\n| TODO-2 | a | 音效 | x | y | 已完成 |\n",
                     "DIRECTOR/DIRECTOR_LOG.md": "x\n", "plan.md": "| 項目 | 狀態 |\n|---|---|\n| 選單 | 不知道誰在做 |\n| 音效 | WO-3 做中 |\n",
                     "say.md": "麻煩老闆把指令丟進黑色視窗\n", "log.md": "- 2031-03-05 交付給客戶\n", "planned.md": "- 預計 2031-03-05 交付給客戶\n"})
    rows = [w for w, _ in have.project_lines(top / "DIRECTOR")]
    check("b3a 25 未完成 is still to do, 已完成 is not", "TODO-1" in rows and "TODO-2" not in rows, rows)
    code, out = run("have_it.py", "find", "zzqqxx", "--director", top / "DIRECTOR")
    check("b3a 25 nothing found says which words were looked for", "只找了這些字：zzqqxx" in out, f"{code} {out}")
    out = run("check_future_time.py", "scan", top / "log.md")[1]
    check("b3a 26 a later date is asked about, a planned one is not", "是約定的日子就在同一行寫" in out
          and "WARN" not in run("check_future_time.py", "scan", top / "planned.md")[1], out)
    code, out = run("manual_step_scan.py", top / "say.md", "--summary")
    check("b3a 27 what the words do not hold is left to the reader, in so many words", code == 0 and "自己讀一遍" in out and out.startswith("MANUAL_SCAN: OK files=1"), out)
    code, out = run("plan_rows_check.py", top / "plan.md")
    check("b3a 28 a row that names no place, whatever it says", code == 0 and "PLAN_ROW_NO_PLACE 1 列" in out and "第 3 行" in out, out)
    (top / "plan.md").write_text("| 項目 | 狀態 |\n|---|---|\n| 音效 | WO-3 做中 |\n", encoding="utf-8")
    check("b3a 28 every row has its place: quiet", "PLAN_ROW_NO_PLACE" not in run("plan_rows_check.py", top / "plan.md")[1])
    prior, order = load_tool_240("prior_art_check"), "RESEARCH_CLASS = ROUTINE\nSCOPE:\n- src/old.py\n- src/swap.py\n\n把舊的那套換掉\n"
    f502_write(top, {"repo/src/old.py": "", "repo/orders/WO-1.md": order})
    (top / "repo/.git").mkdir()
    notes = lambda text: " ".join(prior.check(text, top / "repo/orders/WO-1.md")[1])  # noqa: E731
    check("b3a 29 a routine order that makes a new file is asked about", "not there yet (src/swap.py)" in notes(order), notes(order))
    check("b3a 29 a routine order on files that are there is not", "SUSPECT" not in notes(order.replace("- src/swap.py\n", "")))


def test_b3a_word_lists_in_reports_and_records(tmp):
    """Items 30, 32 to 35, 38, 39."""
    top = tmp / "b3a_records"
    top.mkdir(parents=True, exist_ok=True)
    rounds, scope, tree, report = (load_tool_240(n) for n in ("round_check", "scope_check", "proc_tree", "report_vs_audit"))
    body = "WHERE: x\n\n| 項目 | 這次怎麼跑 | 對照組怎麼跑 |\n|---|---|---|\n| a | b | c |\n"
    check("b3a 34 a table with other headings is one; an empty one is shown", "這次怎麼跑" in rounds.tables_in(body) and rounds.tables_in("no table") == ""
          and rounds.has_conditions_table(body) and not rounds.has_conditions_table(body.replace("| a | b | c |", "| a | b |  |")))  # 6.1.0 (KI-515)
    f502_write(top, {"WO-1.md": "WORKTREE = work/line-a\n", "WO-2.md": "WORKTREE = `work/line-a/`（和甲線同一個資料夾）\n", "WO-3.md": "WORKTREE = work/line-c\n"})
    seen = lambda n: scope.same_checkout(top / n, (top / n).read_text(encoding="utf-8"))  # noqa: E731
    check("b3a 38 one folder in two orders, whatever words are used", seen("WO-2.md") == ["WO-1"] and seen("WO-3.md") == [], f"{seen('WO-2.md')} {seen('WO-3.md')}")
    items = [("1", "gone", False, "錄影片段"), ("2", "gone", True, "render")]
    real, tree.interrupted = tree.interrupted, lambda *a: items
    (top / "R.md").write_text("x", encoding="utf-8")
    said = tree.interrupted_hint(top / "R.md")
    items.pop(0)
    check("b3a 35 work whose name it does not know is left to be read", "其他的讀一下是什麼工作" in said and "其他的" not in tree.interrupted_hint(top / "R.md"), said)
    tree.interrupted = real
    claim = report.claim_from("- `pytest -q` 沒有一項通過", "pytest -q", False)
    check("b3a 32 a sentence is no exit code, whatever words it has", claim["exit"] is None, claim)  # 6.1.0 (KI-515)
    failed = [{"kind": "result", "seq": 7, "ts": "2026-12-23T00:00:00Z", "tool": "Bash", "input": json.dumps({"command": "pytest -q"}), "result": {"status": "error"}}]
    match, report.matches = report.matches, lambda *a, **k: True
    wrong, _, note = report.check(claim, failed, datetime.timedelta(0), 5, "s")
    passed = report.check(dict(claim, passed=True), failed, datetime.timedelta(0), 5, "s")[0]
    exact = report.check(report.claim_from("- `pytest -q` exit=0", "pytest -q", False), failed, datetime.timedelta(0), 5, "s")[0]
    report.matches = match
    check("b3a 32 a run that failed and a line that does not say so: quoted; it stops under RESULT: PASS", wrong == [] and "沒有一項通過" in note and len(passed) == 1
          and "沒有一項通過" in passed[0] and len(exact) == 1 and "沒有一項通過" not in exact[0], f"{wrong} {note} {passed} {exact}")
    hints = load_tool_240("rule_hints")
    write = lambda text: " ".join(hints.for_event("PostToolUse", {"tool_name": "Write", "session_id": text, "tool_input":  # noqa: E731
                                  {"file_path": "DIRECTOR/PO_PENDING.md", "content": text}}, top, state_dir=top / "state"))
    guess = write("# 待決\n- 方案 A 還是方案 B？\n")
    check("b3a 30 nothing is guessed from the words: the line itself is shown and asked about (KI-485)", "H-183" in guess and "方案 A 還是方案 B" in guess and "嗎？" in guess
          and "H-183" in write("# 待決\n- 古い記録を消しますか\n") and "H-183" not in write("# 待決\n"), guess)
    heard, at = load_tool_240("heard"), datetime.datetime(2026, 12, 23, tzinfo=datetime.timezone.utc)
    line = heard.text_of([{"id": "m1", "at": at, "text": "字還是太小"}], at)
    check("b3a 24 the user's own words are shown, and the list of what was corrected is named", "字還是太小" in line and "ANTI_REPEAT_INDEX.md" in line, line)
    f502_write(top, {"old/DIRECTOR/director_work.json": '{"runtime":{"stop_gate":{"todo_file":"RESUME_STATE.md"}}}', "old/DIRECTOR/RESUME_STATE.md": "# 狀態\n## 還沒處理的事\n- 甲\n"})
    out = run("migrate_check.py", "--project", top / "old")[1]
    check("b3a 33 the sections there are, to choose from", "待辦在哪一段請自己看：狀態、還沒處理的事；是哪一段就把" in out, out)
    check("b3a 39 the groups are called an estimate", "估計" in (TOOLS / "quota_report.py").read_text(encoding="utf-8") and "groups=estimate" in (TOOLS / "usage_mix.py").read_text(encoding="utf-8"))

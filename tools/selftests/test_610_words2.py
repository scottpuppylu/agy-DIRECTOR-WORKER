"""6.1.0 KI-515, the rest: no list of words decides what a text means. The same thing in Chinese, English, Japanese or in other words gives one answer; what the
old lists caught is still caught by a field, a form or a file, or its own words are shown to whoever decides."""


def w612_read(out):
    """The Director read what the check printed and says why it is fine."""
    key, home = re.search(r'judged (J-[0-9a-f]{8}) 同意 --cwd "([^"]+)"', out).groups()
    return run("consent.py", "judged", key, "同意", "--cwd", home, "--note", "只說明看什麼")


def test_610_words2_a_changed_rule(tmp):
    """A6: every changed sentence of a rule file is listed with its words until the CHANGELOG names the file, or the Director read it."""
    repo = tmp / "w612_rules"
    f502_write(repo, {"docs/01_a.md": "# A\n先看畫面。\n", "CHANGELOG.md": "## 1.0.0\n對齊初衷：無\n", "tools/RULES_REGISTRY.json": "{}"})
    git = lambda *a: subprocess.run(["git", "-C", str(repo), "-c", "user.name=t", "-c", "user.email=t@example.invalid", *a], capture_output=True)  # noqa: E731
    git("init", "-q"), git("add", "-A"), git("commit", "-qm", "a")
    look = lambda: run("rule_change.py", "changelog", "--repo", repo, "--since", "HEAD")  # noqa: E731
    for name, text in {"zh": "請先給總監看過再送出。", "ja": "送る前に責任者が確認する。", "en": "Show it to the lead before it goes out.", "a word of the old list": "工作線不得自己推送。"}.items():
        _write_text(repo / "docs/01_a.md", "# A\n先看畫面。\n" + text + "\n")
        code, out = look()
        check(f"610-2 a6 {name}: listed with its words", code == 1 and "CHANGELOG_MISSING docs/01_a.md" in out and text.rstrip("。.") in out, out[-500:])
    _write_text(repo / "CHANGELOG.md", "## 1.0.0\n- docs/01_a.md 改了一句\n對齊初衷：無\n")
    code, out = look()
    check("610-2 a6 named in the CHANGELOG: in order", code == 0 and "CHANGELOG_MISSING" not in out, out[-500:])


def test_610_words2_what_a_blind_reviewer_reads(tmp):
    """A7, B14: a score and DW's own verdict values stop by their form; every other sentence, in any language, is shown and stops until the Director read it."""
    for n, (name, text) in enumerate({"zh": "這一張是我們最滿意的", "ja": "この版は問題ありません", "en": "please go easy on the hand", "harmless": "請看改善前和改善後的照片"}.items()):
        pack = ki68_pack(tmp / f"w612_pack{n}", "pack", text + "\n")
        look = lambda pack=pack: ki68_run("pack_check.py", "check", pack)  # noqa: E731
        code, out = look()
        check(f"610-2 a7 {name}: stopped until it is read, with its words", code == 1 and text in out and "judged J-" in out, out[-500:])
        w612_read(out)
        check(f"610-2 a7 {name}: read, it goes", look()[0] == 0, look()[1][-400:])
        _wt260(pack / "notes.md", text + "\n第 2 句\n")
        ki68_run("pack_check.py", "readme", pack)
        check(f"610-2 a7 {name}: other words are read again", look()[0] == 1)
    kinds = load_tool_240("pack_check").conclusion_kinds
    check("610-2 a7 the forms that stop", all(kinds(t) for t in ("8/10", "78/100", "PASS", "FAIL", "ART_PASS")) and not any(kinds(t) for t in ("看第 40 分的地方", "2/3 張", "the past", "改善前")))
    pack = ki68_pack(tmp / "w612_quiet", "pack")
    manifest = json.loads((pack / "manifest.json").read_text(encoding="utf-8"))
    manifest.pop("question")
    _wt260(pack / "manifest.json", json.dumps(manifest))
    code, out = ki68_run("pack_check.py", "check", pack)
    check("610-2 a7 pictures alone need nobody", code == 0, out[-400:])
    ask = _write_text(tmp / "w612_ask.md", "手指那邊不用太計較\n")
    code, out = run("dispatch_check.py", "--review-request", ask)
    check("610-2 b14 a request: its words and one question, no stop", code == 0 and "手指那邊不用太計較" in out and "warnings=0" in out, out)
    code, out = run("dispatch_check.py", "--review-request", ask, "--strict")
    check("610-2 b14 strict: until it is read", code == 1 and "手指那邊不用太計較" in out and "judged J-" in out, out)


def test_610_words2_pages_limits_and_rounds(tmp):
    """A9, B22, A11: what a program prints about its pages stops until every page is read, or the Director read the line; a limit is a comparison sign; the rounds are a field."""
    gate, safety = load_tool_240("gate_check"), load_tool_240("safety_gate")
    for text, want in (("```\n{\"items\": [], \"has_more\": true}\n```\n", True), ("```\npage 1 of 3\n```\n", True), ("API 範例裡寫著 has_more: true，這次不處理。\n", True),
                       ("```\npage 1 of 3\n```\nPAGES: 3/3\n", False), ("```\npage 1 of 3\n```\n最後一頁\n", True), ("全部讀完了\n", False)):
        sign = gate.unread_pages(text)
        check(f"610-2 a9 {text!r}", bool(sign) == want and (not sign or sign in text), sign)
    head = "| ID | type | requirement | how verified | expected |\n|---|---|---|---|---|\n"
    row = lambda expected: head + f"| AC-1 | AUTO | 夠快 | `python t.py` | {expected} |\n"  # noqa: E731
    less, words = gate.ac_loosened(row("≤ 200 ms"), row("≤ 300 ms"))
    check("610-2 b22 a comparison that lets more through", len(less) == 1 and "≤ 200" in less[0][1] and "≤ 300" in less[0][1], less)
    less, words = gate.ac_loosened(row("最多 200 ms"), row("二百から三百まで"))
    check("610-2 b22 a limit in words: old beside new", less == [] and "最多 200 ms" in words[0] and "二百から三百まで" in words[0], (less, words))
    config = {"strength": "strict", "stop_after_rounds": 1, "tests_first": False}
    says = lambda rule: " ".join(p for p in safety.order_problems("GOVERNANCE = Strict\n" + rule + "\n", tmp, config, []) if p.startswith("STOP_RULES"))  # noqa: E731
    for rule in ("STOP_RULES: 試到第十次還不行就停", "STOP_RULES: stop after ten times", "STOP_RULES: 量測做 10 輪取平均", "STOP_RULES: 同一根因最多 1 輪"):
        check(f"610-2 a11 no field: {rule}", "is not said" in says(rule) and rule[12:] in says(rule), says(rule))
    check("610-2 a11 the field decides", says("STOP_RULES: 量測做 10 輪取平均\nSTOP_AFTER_ROUNDS: 1") == "" and "allows 2 rounds" in says("STOP_RULES: 1 輪\n- STOP_AFTER_ROUNDS: 2"))
    module = mutant(TOOLS / "safety_gate.py", [("        if not rounds:", "        if False:")], "w612_rounds")
    if module is not None:
        try:
            module.order_problems("GOVERNANCE = Strict\nSTOP_RULES: 10 輪\n", tmp, config, [])
            killed("610-2 a11 a missing field", False)
        except AttributeError:
            killed("610-2 a11 a missing field", True)


def test_610_words2_scores_records_and_answers(tmp):
    """A15, B25, A16, A17: what is high and not done needs a decision whatever the phase says; a record is `field: what was looked at, result`; an answer is right by
    its letters, wrong by a fact, or read."""
    score = load_tool_240("completion").score_items
    warns = lambda **row: [w for w in score([{"id": "A", "score": "50", "visibility": "high", **row}], tmp)[2] if "owner decision" in w]  # noqa: E731
    check("610-2 a15 any words in the phase", all(warns(phase=p) for p in ("下一版再做", "次の版で", "after alpha", "phase two")))
    check("610-2 a15 a decision, no phase, or done: quiet", not warns(phase="下一版再做", decision="DD-3") and not warns(phase="") and not warns(phase="下一版再做", visibility="low"))
    inventory = load_tool_240("check_inventory")
    for text, want in (("frozen: frozen_check PASS", True), ("凍結清單：`tools/frozen_check.py` exit 0", True), ("frozen: frozen_check.py 2026-12-01", True), ("凍結清單：未查 2026-12-01", False),
                       ("frozen: まだ見ていない 2026-12-01", False), ("frozen: 還沒跑 frozen_check 2026-12-01", False), ("frozen: frozen_check.py 2026-12-01 還沒看完", False),
                       ("frozen: frozen_check PASS 2026-12-01", True), ("frozen: frozen_check TODO 2026-12-01", False), ("凍結的蝦子 PASS", False), ("frozen: frozen_check.py", False)):
        folder = tmp / "w612_inv"
        f502_write(folder, {"INDEX.md": text + "\n"})
        found = {item: where for item, where, _ in inventory.handoff_inventory([folder / "INDEX.md"])[0]}
        check(f"610-2 a16 {text}", bool(found["frozen"]) == want, found)
    right = load_tool_240("handoff").right
    for answer, key, want in (("WO-3、WO-4", "WO-4, WO-3", True), ("ＷＯ-3", "WO-3", True), ("版次 2", "LOCKED 版次 3", False), ("なし", "NONE", None), ("無", "NONE", True), ("WO-9", "NONE", False),
                              ("等使用者看完再決定", "PO 確認後定稿", None), ("PO 沒有確認配色", "PO 確認配色", None)):
        check(f"610-2 a17 {answer} for {key}", right(answer, key) is want, right(answer, key))


def test_610_words2_notes_that_quote(tmp):
    """B15, B16, B18, B19, B21, B24: a stopped thing is shown with its line; the language is the LANG line; what an agent may do is its tool list; a shared checkout
    is the first word of the field; likeness only sorts."""
    root = p520_project(tmp / "w612_stop")
    (root / "DIRECTOR" / "DECISION_REGISTER.md").write_text("| PO-1 | 停做：故事模式 |\n", encoding="utf-8")
    have = load_tool_240("have_it")
    for title in ("故事模式第二章", "把故事模式的按鈕移到別頁", "移除故事模式"):
        said = " ".join(have.order_notes(p520_order(root, "WO-1.md", title, ["src/a.py"])))
        check(f"610-2 b15 {title}: shown, and read by a person", "STOPPED_WORK" in said and title in said, said)
    hints, home = load_tool_240("rule_hints"), tmp / "w612_agents"
    f502_write(home, {".claude/agents/look.md": "---\nname: look\ntools: Read, Grep\n---\n", ".claude/agents/reader-writer.md": "---\nname: reader-writer\ntools: Read, Edit\n---\n"})
    check("610-2 b19 the tool list, not the name", hints.only_reads("look", home) and hints.only_reads("Explore", home) and not hints.only_reads("reader-writer", home)
          and not hints.only_reads("explorer-of-code", home))
    check("610-2 b16 only a LANG line names the language", hints.language_named("LANG = ja\nx") and not hints.language_named("請用繁體中文回報") and not hints.language_named("Answer in English."))
    shared = load_tool_240("scope_check").shared_mode
    for text, want in (("WORKTREE = 共用 <WS>/a\n", True), ("WORKTREE = `shared` <WS>/a\n", True), ("WORKTREE = <WS>/shared_ui_wt\n", False), ("WORKTREE = shared_ui/wt\n", False),
                       ("WORKTREE = shared/wt\n", False), ("WORKTREE = 獨立，不共用\n", False), ("WORKTREE = <WS>/a（共用；另一個人同時在改）\n", True), ("WORKTREE = `<WS>/a` (shared)\n", True),
                       ("WORKTREE = <WS>/a（獨立，不共用）\n", False)):
        check(f"610-2 b21 {text.strip()}", shared(text, False) == want)
    state = _write_text(tmp / "w612_state.md", "NEXT_STEP: 讓登入頁不要一直轉圈\n")
    code, out = run("dispatch_check.py", "--dup", "fix the endless spinner of the sign-in page", "--resume", state, "--strict")
    check("610-2 b24 the same work in other words: named as the nearest, no stop", code == 0 and "DUP_NEAR" in out and "不要一直轉圈" in out, out)
    orders = p520_project(tmp / "w612_num", {"DIRECTOR/orders/WO-07.md": "# WO-07 — 備份資料庫\nLANG = zh\n", "DIRECTOR/orders/WO-09-login.md": "# WO-09 — 登入\nLANG = zh\n"}) / "DIRECTOR/orders"
    same = load_tool_240("dispatch_check").same_number
    (orders / "WO-07.md").write_text("# WO-07 — 匯出資料表\n", encoding="utf-8")
    said = " ".join(same(orders / "WO-07.md"))
    check("610-2 b24 one word in common: both titles are shown", "備份資料庫" in said and "匯出資料表" in said, said)
    for name, want in (("WO-09_REPORT.md", False), ("WO-09-r2.md", False), ("WO-09-export-review-page.md", False), ("WO-09-preview.md", True), ("WO-09-匯入報告頁.md", True)):
        (orders / name).write_text("# WO-09 — 另一件\n", encoding="utf-8")
        check(f"610-2 b24 {name}", ("ORDER_NUMBER_TAKEN" in " ".join(same(orders / name))) == want, same(orders / name))
        (orders / name).unlink()


def test_610_words2_versions_and_tables(tmp):
    """B23, B26, C5: a version is what a field holds; a table is one by its filled rows; work that names the file it makes is redone, the rest is read."""
    install, folder = load_tool_240("install"), tmp / "w612_ver" / "DIRECTOR"
    for line, want in (("DW_RULES = 5.1.0", "sure"), ("VERSION: 5.1.0", "sure"), ("規則包：DIRECTOR-WORK 5.1.0", "sure"), ("# DIRECTOR-WORK v5.1.0", "sure"), ("we follow DIRECTOR-WORK 5.1.0", "maybe"), ("DW needs Python 3.11.0", ""),
                       ("規則包 5.1.0 起要寫這一行", ""), ("DW_RULES = 6.0.0", ""), ("sort order 5.1.0", "")):
        f502_write(folder, {"INDEX.md": line + "\n"})
        said = " ".join(install.old_versions(folder / "tools", "6.0.0"))
        check(f"610-2 b23 {line}", ("" if not said else "maybe" if install.NOT_SURE in said else "sure") == want, said)
    table = load_tool_240("round_check").has_conditions_table
    for name, rows, want in (("ja", "| 項目 | 今回 | お手本 |\n|---|---|---|\n| 入力 | 30 fps | 60 fps |\n", True), ("half filled", "| 項目 | 測試條件 | 參考條件 |\n|---|---|---|\n| 輸入 | 30 fps | |\n", False),
                             ("one column", "| 測試和參考 |\n|---|\n| x |\n", False), ("still a blank", "| a | 測試 | 參考 |\n|---|---|---|\n| <項目> | <填> | <填> |\n", False)):
        check(f"610-2 b26 {name}", table("WHERE: x\n\n" + rows) is want)
    items = load_tool_240("proc_tree").interrupted("## IN_FLIGHT\n- PID 7 started=1 錄影片段 done=a.done\n- PID 8 started=1 write notes about the import\n", tmp, lambda pid: None)
    check("610-2 c5 a named file is redone, whatever the work is called", [(pid, redo) for pid, _, redo, _ in items] == [(7, True), (8, False)], items)


def test_610_words2_records_and_lists(tmp):
    """C2, C3, C4, C6, C7: the fixed values of a field, open boxes, the ABSENT field and the marks [x] / DONE; what is written in other words stays in sight."""
    ledger, root = load_tool_240("request_ledger"), p520_project(tmp / "w612_led")
    director = root / "DIRECTOR"
    for cell, want in (("不用", True), ("保留（還要比對）", True), ("已放進", True), ("決定保留", False), ("backup", False), ("不用急", False), ("要らない", False)):
        check(f"610-2 c2 {cell}", ledger.settled(cell, director) == want)
    f502_write(root, {"以後想做的.md": "- [ ] 夜間模式\n", "notes/wish.md": "* [ ] night mode\n", "待辦頁面的設計.md": "# 設計\n一段字\n", "notes/done.md": "- [x] a\n", "DIRECTOR/orders/WO-1.md": "- [ ] a\n",
                      "DIRECTOR/RESUME_STATE.md": "## TODO\n- [ ] a\n"})
    loose = sorted(p.name for p in ledger.later_paths(director, {})[2])
    check("610-2 c3 open boxes nobody registered, by what is in the file", loose == ["wish.md", "以後想做的.md"], loose)
    for proof, want in (("沒有 `old_button` 在 src/a.js", [("old_button", "src/a.js")]), ("ABSENT: old_button in src/a.js", [("old_button", "src/a.js")]),
                        ("ABSENT: `two words` in `src/a.js`", [("two words", "src/a.js")]), ("the old button is gone", [])):
        got = [*ledger.ABSENT.findall(proof), *((a or b, c) for a, b, c in ledger.ABSENT_FIELD.findall(proof))]
        check(f"610-2 c4 {proof}", got == want, got)
    done = load_tool_240("resume_archive").DONE
    check("610-2 c6 the marks", all(done.match(t) for t in ("- [x] a", "- 2026-01-01 DONE: a", "DONE a")) and not any(done.match(t) for t in ("- 完成 a", "- 完成之前先問", "- [ ] a", "- DONENESS")))
    told = load_tool_240("migrate_check").told_of
    check("610-2 c7 the values of the log", told(["WO-1"], "2026-01-01 | DONE WO-1\n", director) == "done" and told(["WO-1"], "WO-1 完成一半\n", director) == "sent")
    old = tmp / "w612_old"
    f502_write(old, {"DIRECTOR/director_work.json": '{"schema_version": 1, "runtime": {"stop_gate": {"todo_file": "RESUME_STATE.md"}}}', "DIRECTOR/DIRECTOR_LOG.md": "# log\n",
                     "DIRECTOR/RESUME_STATE.md": "PROGRESS: a\nDOING: b\nNEXT_STEP: c\nCOMMS: d\nUPDATED: 2026-01-01 09:00\n\n## 還沒處理的事\n- [ ] 甲\n\n## 待辦流程的說明\n一段字\n"})
    code, out = run("migrate_check.py", "--project", old, "--write")
    text = (old / "DIRECTOR/RESUME_STATE.md").read_text(encoding="utf-8")
    check("610-2 c7 a list under another name: the headings are listed and nothing is renamed", "## TODO" not in text and "TODO 待辦流程" not in text, text)

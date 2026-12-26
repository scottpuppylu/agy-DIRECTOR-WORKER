"""6.0.0 KI-420, KI-423: a file nobody finds, or nobody can read, is NOT_CHECKED and never a pass."""


def b1_final(folder, rules=None, **files):
    """A DIRECTOR folder --final passes, with these papers in it; rules: the DW_RULES of its one order."""
    director = folder / "DIRECTOR"
    (director / "evidence" / "E2E").mkdir(parents=True)
    _write_text(director / "evidence" / "E2E" / "run.txt", "ENTRY_POINT: python -m tool run\nEXIT_CODE: 0\n")
    _write_text(director / "DECISION_REGISTER.md", "| ID | 決定 | 驗收案例 |\n|---|---|---|\n| DD-01 | DOMAIN_REVIEW 不適用：內部小工具 | tests/a.py |\n")
    delivery_ok_300(folder, director)
    _write_text(director / "MESSAGE.md", "<!-- dw: po-message -->\n## 你要的做到沒\n做好了。\n## 我替你決定了什麼\n沒有。\n## 還有什麼沒做\n沒有。\n")  # KI-399
    if rules:
        (director / "orders").mkdir(exist_ok=True)
        _write_text(director / "orders" / "WO-1.md", f"WO-1\nDW_RULES = {rules}\n")
    for name, text in files.items():
        _write_text(director / f"{name}.md", text)
    return director


def test_b1_a_paper_nobody_reads_is_not_checked(tmp):
    """gate_check --final: the ledger, the anti-repeat index and the plan. Not there, or there with nothing readable in it: NOT_CHECKED, which
    stops a project that works by DW 6 and is said in an older one. A project that has none says so with its source."""
    index = "# 索引\n\n| 編號 | 結論 | 範圍 |\n|---|---|---|\n"
    papers = {"KNOWN_ISSUES": KI410_HEAD + ki410_row("KI-001"), "ANTI_REPEAT_INDEX": index + "| AR-001 | 先查再做 | 地基 |\n"}

    def final(name, rules, **files):
        return run("gate_check.py", "--final", b1_final(tmp / name, rules, **files))
    code, out = final("whole", "6.0.0", **papers)
    check("b1 420: both papers there: passes and says how many entries", code == 0 and "共 1 條舊結論" in out, out)
    code, out = final("new", "6.0.0")
    check("b1 420: DW 6 project without them stops", code == 1 and "- NOT_CHECKED KNOWN_ISSUES.md" in out and "- NOT_CHECKED ANTI_REPEAT_INDEX.md" in out, out)
    code, out = final("old", "5.1.0")
    check("b1 420: an older project is told, not stopped", code == 0 and "? NOT_CHECKED KNOWN_ISSUES.md" in out and "? NOT_CHECKED ANTI_REPEAT_INDEX.md" in out, out)
    code, out = final("empty", "6.0.0", KNOWN_ISSUES=papers["KNOWN_ISSUES"], ANTI_REPEAT_INDEX=index)
    check("b1 420: an empty index is none yet, not unread", code == 0 and "共 0 條" in out, out)
    bad = {"index": dict(papers, ANTI_REPEAT_INDEX="| 編號 | 結論 |\n|---|---|\n| R1 | 先查再做 |\n"), "plan": dict(papers, PLAN="# 計畫\n\n- [ ] 先做 A\n"),
           "ledger": dict(papers, KNOWN_ISSUES="| 號 | 事 |\n|---|---|\n| 1 | 壞了 |\n")}
    for name, files in bad.items():
        code, out = final("unread_" + name, "6.0.0", **files)
        check(f"b1 420: {name} there, nothing in it can be read: stops", code == 1 and ("NOT_CHECKED" in out or "cannot be checked" in out), out)
    for name, use, ok in (("moved", "docs/INDEX.md", True), ("none", "off", True), ("lost", "docs/GONE.md", False)):
        folder = tmp / ("rule_" + name)
        director = b1_final(folder, "6.0.0", KNOWN_ISSUES=papers["KNOWN_ISSUES"])
        (folder / "docs").mkdir()
        _write_text(folder / "docs" / "INDEX.md", papers["ANTI_REPEAT_INDEX"])
        _write_text(folder / "CLAUDE.md", "使用者：「這個專案不用防重犯索引」\n")
        _write_text(folder / "director_work.json", json.dumps({"project_rules": [{"rule": "anti_repeat_file", "use": use, "source": "CLAUDE.md:1"}]}))
        code, out = run("gate_check.py", "--final", director)
        check(f"b1 420: the project's own row, {name}", (code == 0) == ok and (ok or "docs/GONE.md" in out), out)


def test_b1_old_conclusions_and_the_users_words(tmp):
    """plan_check: a foundation entry is only replaced with the user's own words; without the index or the ledger it says what it did not
    look at; a ledger too long to read at every step is said by tool_use."""
    index = _write_text(tmp / "INDEX.md", "| 編號 | 結論 | 範圍 |\n|---|---|---|\n| AR-001 | 先問的六件事 | 地基、全系列 |\n| AR-002 | 檔名規則 | 基板 |\n")
    for name, cell, bad in (("reason only", "取代 AR-001，因為比較快；違反：否", True), ("his words", "取代 AR-001，因為使用者：「這件可以不用問」；違反：否", False),
                            ("kept", "一致 AR-001；違反：否", False), ("an ordinary one", "取代 AR-002，因為新的證據；違反：否", False)):
        plan = pl410_plan(tmp, "PLAN_" + name.replace(" ", "_"), [pl410_item("WO-1", cell)])
        code, out = run("plan_check.py", plan, "--index", index)
        check(f"b1 420: foundation entry, {name}", ("PLAN_FOUNDATION_NO_WORDS" in out) == bad and code == int(bad), out)
    code, out = run("plan_check.py", pl410_plan(tmp, "PLAN_bare", [pl410_item("WO-1", "一致 AR-999；違反：否")]))
    check("b1 420: no index given: what was not looked at is said", "NOT_CHECKED AR" in out and "NOT_CHECKED KI" in out, out)
    use = load_tool_240("tool_use")
    (tmp / "big").mkdir()
    _write_text(tmp / "big" / "KNOWN_ISSUES.md", KI410_HEAD + ki410_row("KI-001"))
    small = use.ledger_note(tmp / "big", "dispatch", once=False)
    use.LEDGER_LIMIT = 100
    big = use.ledger_note(tmp / "big", "dispatch", once=False)
    check("b1 423: a ledger too big to read says so", "1 open" in str(small) and "NOT_CHECKED" in str(big), (small, big))


def test_b1_release_needs_its_ledger(tmp):
    """release.py: what a release needs and nobody finds stops it. 6.0.0 had no ledger, and the step said SKIP."""
    origin, base, config = rel_origin(tmp, "b1_423")
    cfg = ("--config", config)
    text = f"# CHANGELOG\n\n## 1.1.0（{rel_today()}）\n\n- KI-001、KI-002：修好了\n\n### 延後\n\n- 沒有（已知問題總表沒有未結的列）。\n\n## 1.0.0\n\n- first\n"

    def work(name, files=None, ledger=None):
        clone = rel_clone(origin, base / name)
        done = ki500_release_done(clone)
        rel_commit(clone, "1.1.0", dict({"CHANGELOG.md": text}, **(files or {})))
        if ledger is not None:
            (clone / "DIRECTOR").mkdir()
            rel_write(clone / "DIRECTOR" / "run1.log", "exit 0\n")
            rel_write(clone / "DIRECTOR" / "KNOWN_ISSUES.md", "# 表\n\n" + KI410_HEAD + "".join(row(done) if callable(row) else row for row in ledger))
        return run("release.py", "--repo", clone, *cfg), done, clone
    pack = {"tools/known_issues_check.py": (TOOLS / "known_issues_check.py").read_text(encoding="utf-8")}
    (code, out), _, _ = work("none", pack)
    check("b1 423: the rule pack without a ledger stops", code == 1 and "STEP FAIL: the known-issues ledger KNOWN_ISSUES.md is not there" in out, out)
    (code, out), _, _ = work("other")
    check("b1 423: another project that never had one still releases", "STEP ledger: SKIP" in out and "DRY_RUN" in out, out)
    first, second = str, lambda row: row.replace("KI-001", "KI-002")
    (code, out), _, _ = work("whole", pack, [first, second])
    check("b1 423: every row owned and done: goes on", "STEP ledger: OK" in out, [l for l in out.splitlines() if "KI" in l or "FAIL" in l])
    (code, out), _, _ = work("unowned", pack, [first, ki410_row("KI-002", owner="")])
    check("b1 423: a row nobody owns stops", code == 1 and "KI_UNOWNED KI-002" in out, out)
    (code, out), _, _ = work("short", pack, [first])
    check("b1 423: a KI of this version without a row stops", code == 1 and "KI_NOT_IN_LEDGER KI-002" in out and "KI_NOT_IN_LEDGER KI-001" not in out, out)
    code, out = run("release.py", "--repo", rel_clone(origin, base / "named"), *cfg, "--ledger", base / "gone.md")
    check("b1 423: a ledger named and not there stops", code == 1 and "gone.md is not there" in out, out)

    release = load_tool_240("release")
    job = types.SimpleNamespace(repo=work("lost")[2], remote="origin", releasing="1.1.0", previous_version=lambda version: "1.0.0")
    git_ = lambda *args: rel_git(job.repo, *args)  # noqa: E731

    def stopped(name, *args):
        job.known = {}  # each call is a run of its own: the tag comes in between
        try:
            getattr(release.Release, name)(job, *args)
        except release.Stop as stop:
            return str(stop)
        return ""
    git_("tag", "-d", "v1.0.0")
    check("b1 423: a check the previous release never had: no stop", stopped("lost", "tools/regress_all.py") == "")
    rel_write(job.repo / "tools" / "regress_all.py", "# x\n")
    git_("add", "-A")
    git_("commit", "-q", "-m", "old release")
    git_("tag", "v1.0.0")
    git_("rm", "-q", "tools/regress_all.py")
    git_("commit", "-q", "-m", "gone")
    check("b1 423: a check the previous release had and HEAD has not", "was in v1.0.0" in stopped("lost", "tools/regress_all.py"))
    check("b1 423: the previous release's tag is not here", "1.0.0" in stopped("no_tag", "1.0.0"))

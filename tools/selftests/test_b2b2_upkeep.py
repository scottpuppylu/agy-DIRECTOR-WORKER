"""6.0.0 where evidence is looked for, when an answer is late, the groups close to a change (rulings of 12-23 on KI-386, KI-391)."""


def test_b2b2_evidence_in_the_new_test_folder(tmp):
    """A test file of tools/selftests is found from the project's folder or a --repo; one that is nowhere still fails."""
    ledger = load_tool_240("known_issues_check")
    root = tmp / "b2b2_ledger"
    row = "| ID | 問題 | 變體層 | 來源 | 嚴重度 | 負責工單 | 狀態 | 證據 |\n|---|---|---|---|---|---|---|---|\n| KI-001 | x | base | a.md:1 | P2 | WO-1 | done-with-evidence | {} |\n"
    f502_write(root, {"notes/L.md": row.format("test_new_place.py"), "notes/M.md": row.format("test_nowhere.py"), "repo/tools/selftests/test_new_place.py": "x\n"})
    look = lambda name, **k: [p for p in ledger.check_ledger(root / "notes" / name, **k)[0] if "NOT_FOUND" in p]  # noqa: E731
    repo = {"base": str(root / "repo")}
    check("b2b2 evidence in tools/selftests of a repo", look("L.md", repos=repo) == [] and len(look("L.md")) == 1, look("L.md", repos=repo))
    check("b2b2 evidence that is nowhere fails", len(look("M.md", repos=repo, roots=[root / "repo"])) == 1)
    code, out = run("known_issues_check.py", root / "notes" / "L.md", cwd=root / "repo")
    check("b2b2 evidence from the folder it is run in", "NOT_FOUND" not in out and "KNOWN_ISSUES: PASS" in out, out)


def test_b2b2_an_answer_is_late_after_working_hours(tmp):
    """ACK_BY is 6 hours unless the project says otherwise; a pause and a usage stop do not count, other hours do."""
    import datetime
    late, gate, line = load_tool_240("dispatch_check"), load_tool_240("gate_check"), load_tool_240("usage_line")
    root = f502_write(tmp / "b2b2_ack", {"DIRECTOR/director_work.json": '{"schema_version": 1}', "DIRECTOR/o.md": "x"})
    hours = lambda: round((datetime.datetime.fromisoformat(gate.ack_by(root / "DIRECTOR/o.md")) - datetime.datetime.now().astimezone()).total_seconds() / 3600)  # noqa: E731
    first = hours()
    (root / "DIRECTOR/director_work.json").write_text('{"schema_version": 1, "ack_hours": 2}', encoding="utf-8")
    check("b2b2 ack 6 hours, or what the project says", (first, hours()) == (6, 2), first)
    day = datetime.datetime(2026, 1, 5, tzinfo=datetime.timezone.utc)
    at = lambda h: (day + datetime.timedelta(hours=h)).isoformat()  # noqa: E731
    sent = f"{at(8)} | DISPATCH WO-1 rev=1 sha={'a' * 64} | ACK_BY={at(14)}\n"
    due = lambda text, h, state=None: [wo for wo, _ in late.overdue(text, day + datetime.timedelta(hours=h), state)]  # noqa: E731
    pause = f"PAUSE on by=Director at={at(10)} reason=x\n"
    off = f"PAUSE off by=Director at={at(15)}\n"
    check("b2b2 ack no pause: late", due(sent, 14.5) == ["WO-1"] and due(sent, 13) == [])
    check("b2b2 ack five hours paused: five hours later", due(sent + pause + off, 18) == [] and due(sent + pause + off, 19.5) == ["WO-1"])
    check("b2b2 ack still paused: not late", due(sent + pause, 40) == [])
    check("b2b2 ack a pause before the dispatch or after the time does not count", due(pause + off + sent.replace(at(8), at(16)).replace(at(14), at(22)), 23) == ["WO-1"]
          and due(sent + pause.replace(at(10), at(16)) + off.replace(at(15), at(20)), 21) == ["WO-1"])
    check("b2b2 ack a pause of the hook", due(sent + f"PAUSE off by=Director at={at(15)} since={at(10)}\n", 18) == [])
    settings = {"usage": {"stop_pct": 95, "fields": {"five_hour_reset": "r"}}, "stop_gate": {"state_dir": "state"}}
    for state in ("OK", "STOP", "STOP"):
        line.note_stop({"r": at(15)}, {"state": state, "parts": {"five_hour_pct": 96}}, settings, root, day + datetime.timedelta(hours=10))
    kept = json.loads((root / "state" / late.STOPS).read_text(encoding="utf-8"))
    check("b2b2 ack a usage stop is kept once, to its reset", len(kept) == 1, kept)
    check("b2b2 ack a usage stop does not count", due(sent, 18, root / "state") == [] and due(sent, 19.5, root / "state") == ["WO-1"])
    line.note_stop({}, {"state": "STOP", "parts": {"five_hour_pct": 96}}, settings, root / "none", day)
    check("b2b2 ack no reset known: nothing kept", not (root / "none" / "state").exists())


def test_b2b2_groups_close_to_a_change(tmp):
    """--near: always the groups of the foundation, the groups that use what changed, and how many did not run; no release evidence."""
    known = set(group_texts(suite_source(TOOLS)))
    check("b2b2 near: every group of the foundation is there", not set(FOUNDATION) - known, str(set(FOUNDATION) - known))
    check("b2b2 near: the two that were missed are in it", {"test_hook_rules", "test_guard_modes"} <= set(FOUNDATION))
    repo = f502_tier_repo(tmp / "b2b2_near")
    (repo / "tools" / "beta.py").write_text("B = 2\n", encoding="utf-8")
    code, out = f502_tier_run(repo, "--near")
    check("b2b2 near: the changed tool's group, and what is left out", code == 0 and "ran=1 not_run=2 of 3 groups" in out and "另外有 2 組沒跑，雲端會跑" in out
          and "NOT_RELEASE_EVIDENCE" in out.strip().splitlines()[-1], out[-900:])
    code, out = f502_tier_run(repo, "--near", "--quick")
    check("b2b2 near: alone", code == 2 and "do not go together" in out, out[-300:])


def test_b2b2_a_changed_document_runs_who_reads_it(tmp):
    """--docs and --near run every group that reads the documents of this copy, not a fixed list: two groups that quote docs/03 and
    docs/07 were red in the cloud after --docs had passed."""
    del tmp
    quoted = {"test_must_read_slim_400", "test_ki_107_hook_latency_reported", "test_ki_256_bootstrap_readme_agree", "test_readme_check_300"}
    found = docs_groups(TOOLS)
    check("b2b2 docs: the groups that quote docs/03 and docs/07 run", quoted <= found, str(quoted - found))
    check("b2b2 docs: the fixed list is part of it", set(DOC_GROUPS) <= found)
    left = {"test_poll_hint", "test_hook_rules"} & found
    check("b2b2 docs: a group that reads no document stays out", not left and len(found) < len(main_groups(suite_source(TOOLS))) / 3, f"{left} {len(found)}")
    seen = {}
    was = git_lines, globals()["git_lines"]
    try:
        for name in ("docs/03_communication.md", "docs/07_quality_gates.md"):
            globals()["git_lines"] = near_groups.__globals__["git_lines"] = \
                lambda root, *args, name=name: [name] if args[0] == "diff" else []
            seen[name] = near_groups("any")[0]
    finally:
        near_groups.__globals__["git_lines"] = was[0]
        globals()["git_lines"] = was[1]
    check("b2b2 near: a changed document brings them too", all(quoted <= groups for groups in seen.values()), str({k: quoted - v for k, v in seen.items()}))

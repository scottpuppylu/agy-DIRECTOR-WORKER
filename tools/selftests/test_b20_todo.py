"""6.0.0 KI-443: the line of the template nobody filled in is no work that is left."""


LINE_B20 = "- [ ] <待辦> owner=<工單 ID> due=<YYYY-MM-DD>"


def test_b20_the_line_of_the_template_is_no_item(tmp):
    """A new project: RESUME_STATE.md is the template as it came, and every stop was blocked because of `<待辦>`. What still stops: a line with
    anything filled in, a real item beside it, no TODO section, no file."""
    text, gate = (TEMPLATES / "RESUME_STATE.md").read_text(encoding="utf-8"), load_tool_240("stop_gate")
    line = LINE_B20
    check("b20 443: the tool and the template have the same line", text.replace("\r\n", "\n").split("\n").count(line) == 1 and line == f"- [ ] {getattr(gate, 'TEMPLATE_ITEM', None)}", line)
    d, cfg, hook, evaluate = ki045_gate(tmp, "b20_443", KI045_USAGE)
    for turn in ("a1", "a2"):
        code, out, err = hook(text, {"session_id": turn, "last_assistant_message": "讀完了"})
        check(f"b20 443: the template as it came does not stop the end of a turn ({turn})", code == 0 and "STOP_GATE: PASS" in out and "all done" not in out, out + err)
    half = [("the work", "- [ ] 做登入頁 owner=<工單 ID> due=<YYYY-MM-DD>"), ("the order", "- [ ] <待辦> owner=WO-1 due=<YYYY-MM-DD>"),
            ("the date", "- [ ] <待辦> owner=<工單 ID> due=2026-12-31"), ("a real one beside it", f"{line}\n- [ ] 做登入頁 owner=WO-1 due=2026-12-31"),
            ("a note behind it", line + " 還沒開始")]
    for name, given in half:
        got = evaluate(gate, text.replace(line, given), "讀完了")
        check(f"b20 443 still stops: {name} is filled in", got["state"] == "BLOCK" and "N16: 還有事沒做完" in got["why"], str(got))
    for name, given in (("no TODO section", text.replace("## TODO", "## 之後")), ("the heading and the line are gone", text.split("## TODO")[0])):
        got = evaluate(gate, given, "讀完了")
        check(f"b20 443 still stops: {name}", got["state"] == "BLOCK" and "TODO_UNKNOWN" in got["why"], str(got))
    (d / "RS.md").unlink()
    got = evaluate(gate, None, "讀完了")
    check("b20 443 still stops: no file", got["state"] == "BLOCK" and "TODO_UNKNOWN" in got["why"], str(got))
    got = evaluate(gate, text.replace(line, line.replace("[ ]", "[x]")), "讀完了")
    check("b20 443: ticked, it is done as before", got["state"] == "PASS" and "all done" in got["why"], str(got))


def test_b20_the_other_readers_of_the_todo_list(tmp):
    """KI-443: setup_check, doctor and migrate_check on the template as it came, and with a real item."""
    text = (TEMPLATES / "RESUME_STATE.md").read_text(encoding="utf-8")
    line = LINE_B20
    for name, given, count in (("template", text, "0 item(s), 0 open"), ("real", text.replace(line, "- [ ] 做登入頁 owner=WO-1 due=2026-12-31"), "1 item(s), 1 open")):
        repo = tmp / f"b20_readers_{name}"
        folder = repo / "DIRECTOR"
        folder.mkdir(parents=True)
        subprocess.run(["git", "init", "-q", str(repo)], check=True, capture_output=True)
        _write_text(folder / "DIRECTOR_STATE.md", SETUP_CASES[0][1])
        _write_text(folder / "PO_PENDING.md", "## 未關閉\n" + PO_ENTRY)
        _write_text(folder / "RESUME_STATE.md", given)
        _write_text(folder / "director_work.json", '{"schema_version": 1, "window": 400000}')
        code, out = run("setup_check.py", folder)
        check(f"b20 443 {name} setup_check: the list is there", "TODO_MISSING" not in out, out[-600:])
        code, out = run("doctor.py", "--repo", repo, "--home", tmp / "b20_home")
        check(f"b20 443 {name} doctor: counts what there is", f"stop_gate todo: {count}" in out and "TODO_UNKNOWN" not in out, out[-900:])
        code, out = run("migrate_check.py", "--project", repo)
        check(f"b20 443 {name} migrate_check: nothing to repair in the list", "TODO_FORMAT" not in out, f"{code} {out[-900:]}")
        _write_text(folder / "RESUME_STATE.md", given.replace("## TODO", "## 之後"))
        code, out = run("setup_check.py", folder)
        check(f"b20 443 {name} setup_check: without the section it says so", "TODO_MISSING" in out, out[-600:])
        code, out = run("migrate_check.py", "--project", repo)
        check(f"b20 443 {name} migrate_check: without the section it says so", "TODO_FORMAT" in out, f"{code} {out[-900:]}")

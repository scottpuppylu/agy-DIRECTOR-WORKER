"""6.0.0: what the second look of the final acceptance found: evidence beside its report, a commit with a log line behind it, the newest decision first, and more."""


def test_fix12_evidence_beside_its_report(tmp):
    """B-7: evidence in `evidence/` beside the report, named so in the report, is found; one that lies nowhere still is not."""
    root = tmp / "fix12_proof"
    f502_write(root, {"DIRECTOR/director_work.json": '{"schema_version": 1}', "DIRECTOR/orders/WO-001.md": "# WO-001 x\n", "DIRECTOR/out/WO-001/evidence/AC-1.json": "{}",
                      "DIRECTOR/out/WO-001/REPORT.md": "RESULT: PASS\n| AC-1 | works | evidence/AC-1.json | PASS |\n", "proof/sub/AC-2.json": "{}"})
    entry, report, order = load_tool_240("dw"), root / "DIRECTOR/out/WO-001/REPORT.md", root / "DIRECTOR/orders/WO-001.md"
    find = lambda: entry.evidence_of(str(report), str(order), root / "DIRECTOR", root)  # noqa: E731
    want = (report.parent / "evidence").resolve()
    check("fix12 evidence: beside the report", find() == want, find())
    report.write_text("| AC-2 | works | proof\\sub\\AC-2.json | PASS |\n", encoding="utf-8")
    check("fix12 evidence: a path from the top of the repository", find() == (root / "proof/sub").resolve(), find())
    report.write_text("| AC-1 | works | evidence/AC-1.json | PASS |\n| AC-3 | works | evidence/AC-3.json | PASS |\n", encoding="utf-8")
    check("fix12 evidence: the folder with what there is; the check of the report names the one that lacks", find() == want, find())
    (want / "AC-1.json").unlink()
    check("fix12 evidence: gone is never found", isinstance(find(), entry.Skip), find())


def test_fix12_a_commit_with_a_look_behind_it(tmp):
    """B-1: `git commit ... && git log --oneline` and `| tail` are a small fix like the commit alone; what writes, and a variable set through env, waits."""
    spec, guard = load_tool_240("spec_gate"), load_tool_240("hook_guard")
    root = tmp / "fix12a"
    f502_write(root, {"DIRECTOR/director_work.json": "{}", "DIRECTOR/DIRECTOR_LOG.md": "# log\n", ".gitignore": "DIRECTOR/\n", "a.js": "one\ntwo\n", "b.js": "one\n"})
    for args in (("init", "-q", "-b", "main"), ("config", "core.autocrlf", "false"), ("add", "-A"), ("-c", "user.name=t", "-c", "user.email=t@example.invalid", "commit", "-q", "-m", "one")):
        subprocess.run(["git", *args], cwd=root, check=True, capture_output=True)
    (root / "a.js").write_text("one\n2\n", encoding="utf-8")
    ask = lambda command, tool="Bash": spec.small_fix({"tool_name": tool, "tool_input": {"command": command}, "cwd": str(root), "session_id": "s"}, root / "DIRECTOR", guard)  # noqa: E731
    for command, tool in (("git commit -am x && git log --oneline -1", "Bash"), ("git log --oneline -5; git commit -am x", "PowerShell"), ("git commit -am x 2>&1 | tail -3", "Bash"),
                          ("git commit -am x && echo done", "Bash"), ("git commit -am x | Select-Object -First 2", "PowerShell")):
        got = ask(command, tool)
        check(f"fix12 small: {command!r} runs", got[0], got)
    for command in ("git commit -am x && git log --output=b.js", "git commit -am x && git log --o=b.js", "git commit -am x && git diff --ext-diff", "git commit -am x | tee b.js",
                    "echo x > b.js; git commit -am x", "echo $(rm b.js); git commit -am x", "GIT_INDEX_FILE=i git commit -am x", "env GIT_INDEX_FILE=i git commit -am x",
                    "env GIT_CONFIG_COUNT=1 git commit -am x", "nohup env GIT_DIR=y git commit -am x"):
        got = ask(command)
        check(f"fix12 small: {command!r} waits", not got[0], got)


def test_fix12_the_newest_decision_first(tmp):
    """B-5: a decision written now is shown before old ones nobody has answered; five are shown, and the new one was not among them."""
    root, ledger = tmp / "fix12_new", load_tool_240("request_ledger")
    items = [f"- 東西 {n}" for n in range(9)]
    later = "| 代號 | 清單 | 內容 | 結果 | 依據 | 負責人 | 叫醒時機 |\n|---|---|---|---|---|---|---|\n" + "".join(
        f"| {ledger.later_key(line)} | BACKLOG.md | x | 有主 | 等 LO-{n} | 甲 | LO-{n} |\n" for n, line in enumerate(items))
    head = "# 登記\n\n| 編號 | 日期 | 決定 | 理由 | 狀態 |\n|---|---|---|---|---|\n" + "".join(f"| DD-0{n} | 2026-12-01 | 說到 LO-{n} | x | 有效 |\n" for n in range(8))
    f502_write(root, {"DIRECTOR/director_work.json": '{"requests": {"later_lists": ["BACKLOG.md"]}}', "DIRECTOR/DIRECTOR_LOG.md": "# log\n", "DIRECTOR/BACKLOG.md": "\n".join(items) + "\n",
                      "DIRECTOR/LATER.md": later, "DIRECTOR/DECISION_REGISTER.md": head, "DIRECTOR/REQUESTS.md": "# r\n"})
    director = root / "DIRECTOR"
    said = lambda: next((l for l in run("request_ledger.py", "check", "--director", director)[1].splitlines() if "DECISION_MENTIONS" in l), "")  # noqa: E731
    first = said()
    check("fix12 mentions: eight old ones, some shown", "等 8 項" in first and "LO-8" not in first, first)
    state = ledger.mentions_state(director)[0]
    kept = json.loads(state.read_text(encoding="utf-8"))
    state.write_text(json.dumps(dict(kept, seen={key: at - 60 for key, at in kept["seen"].items()})), encoding="utf-8")
    (director / "DECISION_REGISTER.md").write_text(head + "| DD-90 | 2026-12-02 | 取消 LO-8，整批不做 | x | 有效 |\n", encoding="utf-8")
    second = said()
    check("fix12 mentions: the new one is the first", "DECISION_MENTIONS DD-90 提到 LO-8" in second and "等 9 項" in second, second)
    check("fix12 mentions: and stays there", said() == second, second)


def test_fix12_an_order_that_went_out_by_its_number(tmp):
    """B-17: the log says `DISPATCH WO-001`, the file is WO-001-first.md: it went out, and its text does not change any more."""
    root = tmp / "fix12_out"
    f502_write(root, {"DIRECTOR/director_work.json": '{"schema_version": 1}', "DIRECTOR/orders/WO-001-first.md": "# WO-001 x\n", "DIRECTOR/orders/WO-010-ten.md": "# WO-010 x\n",
                      "DIRECTOR/DIRECTOR_LOG.md": "# log\nDISPATCH WO-001 rev=1 sha=" + "a" * 64 + "\n"})
    tool, orders = load_tool_240("have_it"), root / "DIRECTOR/orders"
    check("fix12 out: known by its number", tool.dispatched(root / "DIRECTOR", orders / "WO-001-first.md"))
    check("fix12 out: another number is another order", not tool.dispatched(root / "DIRECTOR", orders / "WO-010-ten.md"))
    (orders / "WO-001-second.md").write_text("# WO-001 y\n", encoding="utf-8")
    check("fix12 out: two files with one number: the number alone says nothing", not tool.dispatched(root / "DIRECTOR", orders / "WO-001-second.md"))


def test_fix12_the_tools_alone_do_not_go_back(tmp):
    """B-4: with a platform's edition, `install.py rollback --execute` changes nothing and prints the platform's own line; the platform's command goes through."""
    import contextlib  # noqa: PLC0415
    tool, to = load_tool_240("install"), tmp / "fix12_back" / "DIRECTOR" / "tools"
    f502_write(to.parent, {"tools/a.py": "x\n"})
    real, info = tool.backups_of, tool.neighbour("variant_info")
    own = info.own_command
    try:
        tool.backups_of = lambda to: [("5.1.0+agy.12", to)]
        info.own_command = lambda name, tools: ["x/agy_setup.py", "rollback"]
        for version in ("5.1.0+agy.12", "5.1.0", None):
            said = tool.platform_first(to, version)
            check(f"fix12 back: {version} is sent to the platform's command", said and "沒有動到任何檔" in said[0] and "agy_setup.py" in said[-1] and "--version 5.1.0+agy.12 --execute" in said[-1], said)
        out, code = io.TextIOWrapper(io.BytesIO(), encoding="utf-8", write_through=True), None
        with contextlib.redirect_stdout(out):
            code = tool.main(["rollback", "--to", str(to), "--version", "5.1.0+agy.12", "--execute"])
        check("fix12 back: exit 2, nothing changed", code == 2 and (to / "a.py").read_text(encoding="utf-8") == "x\n", out.buffer.getvalue().decode("utf-8"))
        info.own_command = lambda name, tools: None
        check("fix12 back: an edition without a command of its own goes on", tool.platform_first(to, "5.1.0") is None)
    finally:
        tool.backups_of, info.own_command = real, own

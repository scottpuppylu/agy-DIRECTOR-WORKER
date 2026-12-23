"""6.0.0 one way out for reminders, what waits for the same thing, one true record, handing in (KI-385, 386, 388, 394, 395, 396, 399, 400)."""


def b2b1_project(tmp, name, files=None):
    root = tmp / name
    f502_write(root, {"DIRECTOR/director_work.json": '{"schema_version": 1}', "DIRECTOR/DIRECTOR_LOG.md": "# log\n", **(files or {})})
    return root


def b2b1_day(days):
    import datetime
    return (datetime.date.today() + datetime.timedelta(days=days)).isoformat()


def test_b2b1_three_lines_at_most(tmp):
    """KI-388: at most three lines a call, the call's own first, the rest with the next calls, nothing lost, nothing when there is nothing."""
    rules, notices = load_tool_240("rule_hints"), load_tool_240("notices")
    root = b2b1_project(tmp, "b2b1_few")
    state, call = root / "DIRECTOR/.dw_state", {"tool_name": "Read", "tool_input": {"file_path": "a"}, "session_id": "s", "cwd": str(root)}
    check("b2b1 388 nothing to say is nothing", rules.hook_lines("PreToolUse", call, root, state_dir=state) == [] and not (state / "notices_rest.json").exists())
    notices.post(state, "project", "\n".join(f"~ WARN P{n} x" for n in range(4)))
    notices.post(state, "heard:s", "USER_SAID_MORE a\n  b", session="s")
    first = rules.hook_lines("PreToolUse", dict(call, tool_name="Bash", tool_input={"command": "python long.py &"}), root, state_dir=state)
    check("b2b1 388 three lines, the call's own first, then the user's words", len(first) == 3 and first[0].startswith("HINT H-186") and first[1].startswith("USER_SAID_MORE")
          and "另外 5 件" in first[2], first)
    seen = first[:2]
    for _ in range(6):
        more = rules.hook_lines("PreToolUse", call, root, state_dir=state)
        check("b2b1 388 never more than three", len(more) <= 3, more)
        seen += [line for line in more if not line.startswith("（另外")]
    check("b2b1 388 every line came once", sorted(seen[1:]) == sorted(["USER_SAID_MORE a", "  b", *(f"~ WARN P{n} x" for n in range(4))]), seen)
    notices.post(state, "project", "\n".join(f"~ WARN Q{n} x" for n in range(4)))
    pending = []
    lost = rules.hook_lines("PreToolUse", call, root, state_dir=state, pending=pending)
    again = rules.hook_lines("PreToolUse", call, root, state_dir=state, pending=[])
    check("b2b1 388 a hook that did not print takes nothing away", lost == again and len(lost) == 3, (lost, again))
    rules.delivered(pending, state)
    check("b2b1 388 printed: the rest comes next", rules.hook_lines("PreToolUse", call, root, state_dir=state)[0] == "~ WARN Q2 x")


def test_b2b1_problem_nobody_takes(tmp):
    """KI-395: the second day the same problem is there it asks for who or why not; answered, handled or another one it does not; report counts."""
    import datetime
    notices, state = load_tool_240("notices"), b2b1_project(tmp, "b2b1_track") / "DIRECTOR/.dw_state"
    day = lambda n: datetime.datetime(2026, 1, n, 10)  # noqa: E731
    line = "~ WARN WORK_UNCOMMITTED wt-a（3 檔）、wt-b（1 檔）：提交"
    ask = "還沒有人接"
    check("b2b1 395 the first day only the line", notices.track(state, [line], day(1)) == [line] and notices.track(state, [line], day(1)) == [line])
    check("b2b1 395 the second day asks who", ask in notices.track(state, [line], day(2))[0])
    other = "~ WARN WORK_UNCOMMITTED wt-c（1 檔）：提交"
    check("b2b1 395 another problem of the same check is new, the old one handled", notices.track(state, [other], day(3)) == [other])
    code, out = run("notices.py", "answer", "WORK_UNCOMMITTED", "--text", "乙接，等新版型", "--repo", state.parent)
    check("b2b1 395 the answer is kept", code == 0 and "KEPT" in out and notices.track(state, [other], day(4)) == [other], out)
    check("b2b1 395 an ordinary reminder is no problem", notices.track(state, ["HINT H-1: x"], day(5)) == ["HINT H-1: x"])
    code, out = run("notices.py", "report", "--repo", state.parent)
    check("b2b1 395 the report counts days and handled", code == 0 and "WORK_UNCOMMITTED 說過 4 天，處理掉 2 次" in out and "nobody_took=0" in out, out)
    for n in range(6, 12):
        notices.track(state, ["~ WARN NEVER_USED thing：x"], day(n))
    code, out = run("notices.py", "report", "--repo", state.parent)
    check("b2b1 395 a check nobody ever acted on is named, as advice", "never_handled=1" in out and "先改文字" in out and "由總監決定" in out, out)
    check("b2b1 395 an answer to nothing is refused", run("notices.py", "answer", "NO_SUCH", "--text", "x", "--repo", state.parent)[0] == 2)


def test_b2b1_waits_for_the_same(tmp):
    """KI-396: the real case, three lines waiting for memory and one for something else: the three are one group, first."""
    root = b2b1_project(tmp, "b2b1_waits", {
        "DIRECTOR/RESUME_STATE.md": "## TODO\n- [ ] 新莊建置 WAITING_ON: 記憶體 SINCE: 2026-01-01T09:00 CHECK_BY: 2026-01-02T10:00\n- [ ] 合併 WAITING_ON: WO-9 CHECK_BY: 2026-01-02T10:00\n"
                                    "- [x] 舊的 WAITING_ON: 記憶體 CHECK_BY: 2026-01-01T10:00\n",
        "DIRECTOR/line-a/RESUME_STATE.md": "- [ ] 拍圖 WAITING_ON: 記憶 體 SINCE: 2026-01-01T07:30\n", "DIRECTOR/line-b/RESUME_STATE.md": "- [ ] 掃描 BLOCKED 記憶體 UNBLOCK_AT: 2026-01-02T10:00\n"})
    code, out = run("request_ledger.py", "waits", "--director", root / "DIRECTOR")
    rows = out.splitlines()
    check("b2b1 396 three wait for memory: one group, first, since the oldest", code == 0 and "記憶" in rows[0] and "3 件，最久 2026-01-01 07:30" in rows[0] and "shared=1" in out, out)
    code, out = run("request_ledger.py", "check", "--director", root / "DIRECTOR")
    said = [line for line in out.splitlines() if "WAITS_SAME" in line]
    check("b2b1 396 the check says it, with what to do", len(said) == 1 and "3 件" in said[0] and "WO-9" not in said[0] and "直接開始" in said[0], out)


def test_b2b1_one_true_record(tmp):
    """KI-394: a copy that says another thing than the true record is listed; the same thing, or no word about it, is not."""
    root = b2b1_project(tmp, "b2b1_copy", {
        "DIRECTOR/DIRECTOR_LOG.md": "# log\n2026-01-02 10:00 | DONE WO-12\n",
        "DIRECTOR/REQUESTS.md": "| 編號 | 要求 | 在成品裡怎麼看到 | 狀態 | 證據 | 負責人 | 期限 |\n|---|---|---|---|---|---|---|\n| RQ-1 | 影子 | 近拍 | 未生效 | | 甲 | 2099-01-01 |\n",
        "DIRECTOR/DECISION_REGISTER.md": "| ID | 開立時間 | 待辦 | 來源 | 負責 | 狀態 | 理由 |\n|---|---|---|---|---|---|---|\n| TODO-1 | x | y | z | 甲 | done | |\n",
        "DIRECTOR/RESUME_STATE.md": "- [ ] WO-12 草地\n- [x] TODO-1 清單\n- [ ] WO-13 還沒派\n看 RQ-1 和 WO-12\n", "DIRECTOR/INDEX.md": "| ID | 狀態 |\n|---|---|\n| RQ-1 | 已完成 |\n"})
    code, out = run("request_ledger.py", "check", "--director", root / "DIRECTOR")
    said = " ".join(line for line in out.splitlines() if "COPY_DIFFERS" in line)
    check("b2b1 394 both stale copies are named with the true record", all(x in said for x in ("WO-12（RESUME_STATE.md:1 還沒做完，DIRECTOR_LOG.md 已結案）", "RQ-1（INDEX.md:3 寫做完了，REQUESTS.md 還沒）")), out)
    check("b2b1 394 what agrees or has no true record is not", "TODO-1" not in said and "WO-13" not in said, said)


def test_b2b1_dates_have_a_source(tmp):
    """KI-400: a day to come with no source is told in the middle and at the end; a source, the user's own day, a machine field or the past is not."""
    import datetime
    dates, rules, now = load_tool_240("check_future_time"), load_tool_240("rule_hints"), datetime.datetime.now().astimezone()
    soon = datetime.date.today() + datetime.timedelta(days=9)
    words, iso = f"{soon.month} 月 {soon.day} 日", soon.isoformat()
    check("b2b1 400 no source", [x[1] for x in dates.unsourced(f"預計 {iso} 完成\n{words}給你看\n", now)] == [iso, words])
    fine = [f"{iso} 截止（來源：主辦公告）", f"DD-12 定的 {iso}", f"額度 {iso} 重置", f"CHECK_BY: {iso}", f"你說的「{iso} 要用」", f"昨天 {b2b1_day(-1)} 做完", "正在做，卡在記憶體", f"```\n{iso}\n```"]
    check("b2b1 400 a source, a field, a quotation, the past, code", [t for t in fine if dates.unsourced(t, now)] == [])
    check("b2b1 400 the day the user wrote", dates.unsourced(f"{words}給你", now, f"{soon.month}/{soon.day} 要用") == [])
    root, path = b2b1_project(tmp, "b2b1_dates"), tmp / "b2b1_talk.jsonl"
    entry = lambda who, text: json.dumps({"type": who, "message": {"role": who, "content": [{"type": "text", "text": text}]}}, ensure_ascii=False)  # noqa: E731
    call = lambda user, text: (path.write_text("\n".join([entry("user", user), entry("assistant", text)]), encoding="utf-8"), rules.hook_lines(  # noqa: E731
        "PostToolUse", {"tool_name": "Read", "tool_input": {}, "session_id": user, "cwd": str(root), "transcript_path": str(path)}, root, state_dir=root / ".s"))[1]
    check("b2b1 400 told in the middle, once a round", ["H-400" in " ".join(call("做球場", f"預計 {iso} 完成")), call("做球場", f"預計 {iso} 完成")] == [True, []])
    check("b2b1 400 not for the user's own day", call(f"{iso} 要展示", f"趕 {iso} 完成") == [])
    end = rules.hook_lines("Stop", {"session_id": "e", "cwd": str(root), "last_assistant_message": f"{iso} 會好"}, root, state_dir=root / ".s")
    check("b2b1 400 told at the end", any("H-400" in line for line in end), end)


def test_b2b1_handing_in(tmp):
    """KI-399: the draft carries the three parts from the records; a part that is missing, a decision with no way back, one not told, or a day
    with no source does not go; a full one does."""
    register = "## B. 總監決定（可回退）\n| ID | 日期時間 | 決定 | 理由 | 影響範圍 | 回退方式 |\n|---|---|---|---|---|---|\n| DD-1 | 2026-01-02 | 影子改淡 | 他說光影很硬 | 球場 | 調回 0.8 |\n| DD-2 | 2026-01-02 | 舊的 | x | y | SUPERSEDED_BY DD-1 |\n"
    asks = "| 編號 | 要求 | 在成品裡怎麼看到 | 狀態 | 證據 | 負責人 | 期限 |\n|---|---|---|---|---|---|---|\n| RQ-1 | 光影很硬 | 近拍 | 已生效 | v1 | 甲 | |\n| RQ-2 | 草像地毯 | 近拍 | 未生效 | | 乙 | 2099-01-01 |\n"
    root = b2b1_project(tmp, "b2b1_hand", {"DIRECTOR/REQUESTS.md": asks, "DIRECTOR/DECISION_REGISTER.md": register})
    code, draft = run("request_ledger.py", "handover", "--director", root / "DIRECTOR")
    check("b2b1 399 the draft: three parts, his words, how to undo, what is left", code == 0 and all(x in draft for x in (
        "## 你要的做到沒", "| 光影很硬 | 已生效 |", "## 我替你決定了什麼", "DD-1 影子改淡", "「DD-1 改回去」", "## 還有什麼沒做", "- 草像地毯（未生效；負責：乙）")) and "DD-2" not in draft, draft)
    file = root / "DIRECTOR/message.md"
    gate = lambda text: (file.write_text(text, encoding="utf-8"), run("gate_check.py", "--po-message", file))[1]  # noqa: E731
    check("b2b1 399 a draft filled from the records passes", gate(draft)[0] == 0, gate(draft))
    bad = {"a part missing": draft.replace("## 還有什麼沒做", "## 其他"), "a part left empty": draft.split("## 還有什麼沒做")[0] + "## 還有什麼沒做\n",
           "no way back": draft.replace("「DD-1 改回去」（調回 0.8）", "很難說"), "a day with no source": draft + f"\n{b2b1_day(5)} 補完\n"}
    check("b2b1 399 400 what lacks something does not go", {n: gate(t)[0] for n, t in bad.items()} == dict.fromkeys(bad, 1))
    check("b2b1 399 nothing decided, said so, is fine", gate("<!-- dw: po-message -->\n## 你要的做到沒\n影子改好了。\n## 我替你決定了什麼\n沒有。\n## 還有什麼沒做\n沒有。\n")[0] == 0)
    ledger = load_tool_240("request_ledger")
    late = ledger.handover_problems(draft.replace("DD-1", "那個"), root / "DIRECTOR", __import__("datetime").date(2026, 1, 1))
    check("b2b1 399 a decision since the last time that he is not told", any("DD-1" in p for p in late), late)
    module, notes = load_tool_240("gate_check"), []
    file.unlink()
    f502_write(root, {"DIRECTOR/orders/WO-1.md": "DW_RULES = 6.0.0\n"})
    check("b2b1 399 the final gate asks for the message", any("PO_HANDOVER" in p for p in module.handover_check(root / "DIRECTOR", notes)), notes)
    f502_write(root, {"DIRECTOR/orders/WO-1.md": "DW_RULES = 5.1.0\n"})
    check("b2b1 399 an older project is reminded only", module.handover_check(root / "DIRECTOR", notes) == [] and any("只提醒" in n for n in notes), notes)


def test_b2b1_every_tool_counts(tmp):
    """KI-385: all tools of the table are in the count, read from the conversations; what is due is listed; ACK_BY comes by itself."""
    import datetime
    use = load_tool_240("tool_use")
    now = datetime.datetime.now(datetime.timezone.utc)
    root = b2b1_project(tmp, "b2b1_use", {"DIRECTOR/DIRECTOR_LOG.md": "DISPATCH WO-7 rev=1 sha=" + "a" * 64 + " | ACK_BY=2026-01-01T10:00:00+08:00\nDISPATCH WO-8 rev=1 sha=" + "b" * 64
                                          + " | ACK_BY=2026-01-01T10:00:00+08:00\nACK WO-8\n"})
    folder = tmp / "b2b1_projects" / load_tool_240("doctor").project_folder_name(root)
    say = lambda command, days: json.dumps({"timestamp": (now - datetime.timedelta(days=days)).isoformat(), "cwd": str(TOOLS.parent), "message": {"role": "assistant", "content": [  # noqa: E731
        {"type": "tool_use", "name": "Bash", "input": {"command": command}}]}})
    f502_write(folder, {"a.jsonl": say("python tools/line_brief.py x", 2) + "\n" + say("grep x tools/pack_check.py", 1) + "\n", "s/subagents/agent-b.jsonl": say("python tools/pack_check.py x", 50) + "\n"})
    lines = use.every_tool(root / "DIRECTOR", projects=folder.parent)
    text, rows = "\n".join(lines), use.table()
    libraries = {n for n, r in rows.items() if r["when"] == "library"}
    named = {n for line in lines[1:] for n in re.findall(r"(?<![\w])(\w+)(?=（|,|$)", line.split(": ", 1)[1])}
    check("b2b1 385 what ran is seen in the talk, also a subagent's; a tool only read is not run", "line_brief" not in named and "pack_check（50 天前）" in text, text)
    check("b2b1 385 every other tool is named, none left out", set(rows) - libraries - {"line_brief"} <= named and f"全部 {len(rows)} 支" in text, sorted(set(rows) - libraries - named))
    due = use.due(root / "DIRECTOR")
    check("b2b1 386 work nobody answered for is due", any("DUE_ACK WO-7：" in line for line in due), due)
    order = root / "WO-1.md"
    order.write_text("# WO-1 x\nREVISION = 1\n", encoding="utf-8")
    spec_brief_300(root)
    out = run("gate_check.py", "--hash", order)[1]
    check("b2b1 386 the dispatch line has its time to look", re.search(r"DISPATCH WO-1 rev=1 sha=[0-9a-f]{64} \| ACK_BY=\d{4}-\d\d-\d\dT", out) is not None, out)


def test_b2b1_health_and_open_programs(tmp):
    """KI-386: a rule file that is not loaded, a mode that is not the one in the settings, programs still open."""
    doctor, gate = load_tool_240("doctor"), load_tool_240("stop_gate")
    root = b2b1_project(tmp, "b2b1_health", {"CLAUDE.md": "@docs/there.md\n@docs/gone.md\nmail @someone and `@docs/code.md`\n", "docs/there.md": "x"})
    check("b2b1 386 an import that names no file", doctor.missing_imports(root) == [("CLAUDE.md", "docs/gone.md")])
    f502_write(tmp / "b2b1_modes" / doctor.project_folder_name(root), {"a.jsonl": '{"permissionMode":"plan"}\n{"permissionMode": "acceptEdits"}\n'})
    check("b2b1 386 the mode the user chose last", doctor.last_mode(root, tmp / "b2b1_modes") == "acceptEdits" and doctor.last_mode(tmp, tmp / "b2b1_modes") is None)
    at, talk = "2026-01-01T10:00:00Z", tmp / "b2b1_open.jsonl"
    use = lambda i, name, given: {"timestamp": at, "message": {"role": "assistant", "content": [{"type": "tool_use", "id": i, "name": name, "input": given}]}}  # noqa: E731
    got = lambda i: {"timestamp": at, "message": {"role": "user", "content": [{"type": "tool_result", "tool_use_id": i, "content": "ok"}]}}  # noqa: E731
    rows = [{"timestamp": at, "message": {"role": "user", "content": "開始"}}, use("1", "Bash", {"command": "python serve.py", "run_in_background": True}), got("1"), use("2", "mcp__B__preview_start", {"name": "web"}), got("2")]
    call = {"session_id": "s", "transcript_path": str(talk)}
    talk.write_text("\n".join(json.dumps(r) for r in rows), encoding="utf-8")
    first = gate.still_open(call, root / "DIRECTOR")
    check("b2b1 386 programs still open, once", len(first) == 1 and "2 個" in first[0] and "serve.py" in first[0] and gate.still_open(call, root / "DIRECTOR") == [], first)
    talk.write_text("\n".join(json.dumps(r) for r in [*rows[:3], {"timestamp": at, "message": {"role": "user", "content": "<task-notification><tool-use-id>1</tool-use-id><status>completed</status></task-notification>"}},
                                                     *rows[3:], use("3", "mcp__B__preview_stop", {}), got("3")]), encoding="utf-8")
    check("b2b1 386 ended and stopped: nothing", gate.still_open(dict(call, session_id="t"), root / "DIRECTOR") == [])

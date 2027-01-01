"""6.2.0 KI-651 to KI-654: a warning of the project that nobody deals with is listed when work goes out, a day later and not before, and holds nothing (DD-4188); what is over is no
longer said; a check that is switched off says which one does it now. Each test also runs the tool without the change and has to see the old fault."""


def l620_project(tmp, name, files=None, config=None):
    """A project whose lists hold nothing to warn about, with an order for DW 6 that is still open."""
    empty = {n: (TOOLS.parent / "templates" / n).read_text(encoding="utf-8") for n in ("KNOWN_ISSUES.md", "ANTI_REPEAT_INDEX.md", "FROZEN_LIST.md") if (TOOLS.parent / "templates" / n).is_file()}
    files = {"src/app.py": "x = 1\n", "DIRECTOR/director_work.json": json.dumps({"language": {"user": "zh-TW"}, **(config or {})}), **{f"DIRECTOR/{n}": text for n, text in empty.items()}, "DIRECTOR/REQUESTS.md":
        "| 編號 | 要求 | 在成品裡怎麼看到 | 狀態 | 證據 | 負責人 | 期限 |\n|---|---|---|---|---|---|---|\n| R-1 | 首頁要有標題 | 打開首頁 | 不做 | 使用者說不用 | 總監 | 2099-01-01 |\n", **(files or {})}
    root = tmp / name
    for rel, text in files.items():
        (root / rel).parent.mkdir(parents=True, exist_ok=True)
        (root / rel).write_text(text, encoding="utf-8")
    for words in (("init", "-q"), ("add", "-A"), ("commit", "-q", "-m", "start")):
        git225(root, *words)
    (root / "talk.jsonl").write_text(json.dumps({"type": "user", "uuid": "u-1", "message": {"role": "user", "content": "開始吧"}}) + "\n", encoding="utf-8")
    return root


L620_WORK = {"description": "首頁", "subagent_type": "general-purpose", "prompt": "負責：把首頁的標題換成新的字型，三種寬度各拍一張圖，寫出改了哪些檔案，完成條件是三張圖都看過沒有破版。"}


def l620_hand_out(root, hints=None, tool="Agent", given=None, **more):
    """What before_work says when work is handed out: its text when it holds the call, else ""."""
    said = (hints or load_tool_240("rule_hints")).before_work(tool, given or L620_WORK, {"transcript_path": str(root / "talk.jsonl"), "session_id": "s-1", "agent_id": None, "cwd": str(root), **more})
    return said["text"] if said and said["stop"] else ""


def l620_listed(root):
    """What is listed before work goes out of the warnings that were left lying."""
    return load_tool_240("notices").left_text(root / "DIRECTOR" / ".dw_state")


def l620_age(root, hours):
    """All that is open in the book was first seen HOURS ago."""
    path = root / "DIRECTOR" / ".dw_state" / "problems.json"
    book = json.loads(path.read_text(encoding="utf-8"))
    for row in book.values():
        row["since"] = {name: stamp - hours * 3600 for name, stamp in (row.get("since") or {}).items()}
    path.write_text(json.dumps(book), encoding="utf-8")
    return book


OVERDUE = "| 編號 | 要求 | 在成品裡怎麼看到 | 狀態 | 證據 | 負責人 | 期限 |\n|---|---|---|---|---|---|---|\n| R-7 | 手機版要能滑動 | 手機打開 | 未生效 | - | 總監 | 2026-01-01 |\n"


def test_620_651_a_warning_left_for_a_day_is_listed(tmp):
    """KI-651, the case of 2026-12-29: the same warning every round for weeks, passed over. It is listed before work goes out, with how long it lies there; work goes out."""
    import datetime
    root = l620_project(tmp, "l651", {"DIRECTOR/REQUESTS.md": OVERDUE})
    notices, state = load_tool_240("notices"), root / "DIRECTOR" / ".dw_state"
    order = root / "DIRECTOR/orders/WO-1.md"
    order.parent.mkdir(parents=True)
    order.write_text("LANG: zh-TW\n# WO-1 首頁標題\n把首頁的標題換成新的字型。\n完成條件：三種寬度各一張圖。\n", encoding="utf-8")
    sent = lambda module=None: run("dispatch_check.py", "--order", order, "--repo", root)  # noqa: E731
    listed = lambda: notices.left_text(state)  # noqa: E731
    check("651 the lists are looked at", notices.project_check(state))
    check("651 and it was said", "REQUEST_OVERDUE" in "\n".join(notices.take(state, "s-1")))
    l620_age(root, 23)
    check("651 23 hours: not listed", listed() == "", listed())
    before = sent()
    l620_age(root, 2)
    said = listed()
    check("651 25 hours: listed, with the thing, how long, and both ways on", all(w in said for w in ("WARNING_LEFT", "REQUEST_OVERDUE R-7", "放了 25 小時", "answer 代號", "--until")), said)
    check("651 work goes out", l620_hand_out(root) == "", l620_hand_out(root))
    code, out = sent()
    check(f"651 the check of an order lists it and ends as before ({before[0]}, {code})", code == before[0] and "~ WARN WARNING_LEFT" in out and "FAIL WARNING_LEFT" not in out and "WARNING_LEFT" not in before[1], out)
    day = lambda n: (datetime.date.today() + datetime.timedelta(days=n)).isoformat()  # noqa: E731
    answer = lambda *more: run("notices.py", "answer", "REQUEST_OVERDUE", *more, "--repo", root)  # noqa: E731
    for name, more in (("no reason", ("--text", " ", "--until", day(2))), ("a dash", ("--text", "—", "--until", day(2))), ("today", ("--text", "等素材", "--until", day(0))),
                       ("years away", ("--text", "等素材", "--until", day(400))), ("no date", ("--text", "等素材", "--until", "soon")), ("not named", ("--text", "等素材", "--until", day(2), "--item", "R-9"))):
        code, out = answer(*more)
        check(f"651 {name}: not kept, still listed", code == 2 and "NOT_KEPT" in out and "WARNING_LEFT" in listed(), out)
    code, out = answer("--text", "等使用者給手機的照片")
    check("651 a reason without a day: kept as before, and still listed", code == 0 and "KEPT" in out and "WARNING_LEFT" in listed(), out)
    code, out = answer("--text", "等使用者給手機的照片", "--until", day(2), "--item", "R-7")
    check("651 a reason and a day: not listed", code == 0 and listed() == "", out)
    book = json.loads((state / "problems.json").read_text(encoding="utf-8"))
    book["REQUEST_OVERDUE"]["waits"]["R-7"]["until"] = day(0)
    (state / "problems.json").write_text(json.dumps(book), encoding="utf-8")
    check("651 the day came: listed again, and it says so", "WARNING_LEFT" in listed() and "日期到了" in listed(), listed())
    book["REQUEST_OVERDUE"]["waits"]["R-7"].update(until=day(5), why=" ")
    (state / "problems.json").write_text(json.dumps(book), encoding="utf-8")
    check("651 a blank reason written into the file by hand is none", "WARNING_LEFT" in listed())
    (root / "DIRECTOR/REQUESTS.md").write_text(OVERDUE.replace("2026-01-01", "2099-01-01"), encoding="utf-8")
    check("651 dealt with a moment ago: looked at again, not listed", listed() == "", listed())
    check("651 and it is gone from the book", not json.loads((state / "problems.json").read_text(encoding="utf-8"))["REQUEST_OVERDUE"].get("open"))
    (root / "DIRECTOR/REQUESTS.md").write_text(OVERDUE, encoding="utf-8")
    notices.project_check(state, now=datetime.datetime.now() + datetime.timedelta(hours=1))
    l620_age(root, 30)
    (root / "DIRECTOR/REQUESTS.md").write_text(OVERDUE.replace("R-7", "R-8"), encoding="utf-8")
    check("651 another thing of the same kind has its own day", listed() == "", listed())


def test_620_the_half_hour_look_is_not_waited_for(tmp):
    """6.2.0: after a tool call the lists of the project were looked at while the user waited, 2 to 5 seconds of every half hour. Now in a program of its own."""
    root = l620_project(tmp, "apart", {"DIRECTOR/REQUESTS.md": OVERDUE})
    notices, state = load_tool_240("notices"), root / "DIRECTOR" / ".dw_state"
    asked_here = []
    notices.asked = lambda *a: asked_here.append(a) or []
    import unittest.mock
    begin, stands = subprocess.Popen, []
    with unittest.mock.patch.object(subprocess, "Popen", lambda *a, **k: stands.append(k.get("cwd")) or begin(*a, **k)):
        check("620 apart: it is started", notices.project_check(state, apart=True) and not asked_here, asked_here)
    check("620 apart: it stands outside the tools, so an update can replace them", len(stands) == 1 and pathlib.Path(stands[0]).resolve() not in (TOOLS, *TOOLS.parents), stands)
    ends = time.time() + 60
    while time.time() < ends and "REQUEST_OVERDUE" not in str(notices.read_box(state).get("project")):
        time.sleep(0.2)
    check("620 apart: what it finds is there for the next call", "REQUEST_OVERDUE" in str(notices.read_box(state).get("project")), notices.read_box(state))
    check("620 apart: once in half an hour", not notices.project_check(state, apart=True))
    for name in ("rule_hints.py", "stop_gate.py"):
        check(f"620 apart: {name} does not wait", "project_check(state, now=now, apart=True)" in (TOOLS / name).read_text(encoding="utf-8"))


def test_620_651_a_check_that_is_off_names_who_does_it(tmp):
    """KI-651: a project switched a check off and used its own; nobody looked whether that one still ran."""
    import datetime
    rule = {"rule": "order_first", "use": "off", "source": "CLAUDE.md:1"}
    root = l620_project(tmp, "l651off", {"CLAUDE.md": "這個專案自己查工單\n"}, {"project_rules": [rule]})
    runtime, notices, director = load_tool_240("_runtime"), load_tool_240("notices"), root / "DIRECTOR"
    write = lambda **more: (director / "director_work.json").write_text(json.dumps({"project_rules": [{**rule, **more}]}), encoding="utf-8")  # noqa: E731
    said = "\n".join(runtime.rules_off(director))
    check("651 off: no other check named", said.startswith("RULE_OFF_ALONE order_first：") and "instead" in said, said)
    check("651 off: it stays off", (runtime.project_rule("order_first", str(director)) or {}).get("use") == "off")
    write(instead="tools/own_orders.py")
    check("651 off: a check with nothing to show that it ran", "RULE_OFF_ALONE" in "\n".join(runtime.rules_off(director)))
    write(instead="tools/own_orders.py", evidence="own_orders.txt")
    check("651 off: the file is not there", "RULE_OFF_PROOF_OLD order_first" in "\n".join(runtime.rules_off(director)) and "不在" in "\n".join(runtime.rules_off(director)))
    (director / "own_orders.txt").write_text("ok\n", encoding="utf-8")
    check("651 off: a fresh file: nothing to say", runtime.rules_off(director) == [], runtime.rules_off(director))
    later = datetime.datetime.now() + datetime.timedelta(days=4)
    check("651 off: not written for four days", "超過 3 天沒更新" in "\n".join(runtime.rules_off(director, None, later)))
    write(instead="tools/own_orders.py", evidence="own_orders.txt", evidence_days=7)
    check("651 off: the project says how old it may be", runtime.rules_off(director, None, later) == [])
    write(use="CLAUDE.md")
    check("651 a rule done another way is not off", runtime.rules_off(director) == [])
    write()
    notices.project_check(director / ".dw_state")
    check("651 off: the first day it is said, not listed", not l620_listed(root) and "RULE_OFF_ALONE" in "\n".join(notices.take(director / ".dw_state", "s-1")))
    l620_age(root, 25)
    check("651 off: a day later it is listed", "RULE_OFF_ALONE order_first" in l620_listed(root))


def test_620_653_a_paper_nobody_can_read_is_not_ok(tmp):
    """KI-653: a plan that was registered and could not be read, and a list of known problems that was not there, were one line in a report that said OK."""
    root = l620_project(tmp, "l653", {"CLAUDE.md": "計畫在別處\n", "plans/PLAN.md": "| 甲 | 乙 |\n|---|---|\n| 1 | 2 |\n", "DIRECTOR/KNOWN_ISSUES.md": "x\n", "DIRECTOR/orders/WO-001.md": "DW_RULES = 6.0.0\n\n# WO-001\n"},
                        {"project_rules": [{"rule": "plan_file", "use": "plans/PLAN.md", "source": "CLAUDE.md:1"}]})
    gate, director = load_tool_240("gate_check"), root / "DIRECTOR"
    (director / "KNOWN_ISSUES.md").unlink()
    left = "\n".join(gate.papers_left(director))
    check("653 both are named, with what to do", "PAPER_NOT_READ" in left and "PLAN.md" in left and "PAPER_MISSING KNOWN_ISSUES.md" in left and "instead" in left, left)
    code, out = run("gate_check.py", "--papers", director)
    check("653 --papers does not say OK", "PAPERS: OK" not in out and "ISSUES.md" in out, out)
    (director / "director_work.json").write_text("{}", encoding="utf-8")
    code, out = run("gate_check.py", "--papers", director)
    check("653 only one that is not there: NOT_CHECKED, and the exit code of before", code == 0 and "PAPERS: NOT_CHECKED" in out and "missing=" in out, (code, out))
    (director / "DIRECTOR_STATE.md").write_text("x\n", encoding="utf-8")
    setup, out = load_tool_240("setup_check"), io.StringIO()
    setup.check_setup = lambda text, notes: []  # the state file itself is fine
    with contextlib.redirect_stdout(out):
        code = setup.main([str(director)])
    check("653 the set-up check says no OK over it either, with the exit code of before", code == 0 and out.getvalue().startswith("NOT_CHECKED setup") and "KNOWN_ISSUES.md" in out.getvalue(), out.getvalue())
    notices = load_tool_240("notices")
    notices.project_check(director / ".dw_state")
    check("653 the first day it is said, not listed", not l620_listed(root))
    l620_age(root, 25)
    check("653 a day later it is listed", "PAPER_MISSING" in l620_listed(root))
    old = l620_project(tmp, "l653old", {"DIRECTOR/orders/WO-001.md": "DW_RULES = 5.4.0\n\n# WO-001\n"})
    (old / "DIRECTOR/KNOWN_ISSUES.md").unlink(missing_ok=True)
    check("653 an older project that never had one is not asked", gate.papers_left(old / "DIRECTOR") == [], gate.papers_left(old / "DIRECTOR"))


def test_620_654_what_is_over_is_not_said(tmp):
    """KI-654: a list was filled and still called empty for hours; a subagent that had ended was still reported as working."""
    import datetime
    root = l620_project(tmp, "l654", {"DIRECTOR/REQUESTS.md": OVERDUE, "DIRECTOR/RESUME_STATE.md": "# state\n\nshort\n"})
    notices, state = load_tool_240("notices"), root / "DIRECTOR" / ".dw_state"
    found = notices.asked(root / "DIRECTOR")
    check("654 every list can be looked at", all(lines is not None for _, lines in found), found)
    (root / "DIRECTOR/RESUME_STATE.md").write_text("x" * 30000 + "\n", encoding="utf-8")
    check("654 the size of the resume file is really looked at", "RESUME_SIZE" in (notices.resume_size(root / "DIRECTOR", True) or ""))
    (root / "DIRECTOR/RESUME_STATE.md").write_text("# state\n", encoding="utf-8")
    earlier = datetime.datetime.now().astimezone() - datetime.timedelta(hours=1)
    notices.project_check(state, now=earlier)
    line = next(x for x in notices.read_box(state)["project"]["text"].splitlines() if "REQUEST_OVERDUE" in x)
    agent = "子代理 {} 已經做了 90 步。已提醒它做完手上這件"
    done, busy = root / "agent-done1.jsonl", root / "agent-busy1.jsonl"
    done.write_text(json.dumps({"type": "assistant", "message": {"stop_reason": "end_turn", "content": [{"type": "text", "text": "ok"}]}}) + "\n", encoding="utf-8")
    busy.write_text(json.dumps({"type": "assistant", "message": {"stop_reason": "tool_use", "content": [{"type": "tool_use", "id": "t", "name": "Bash", "input": {}}]}}) + "\n", encoding="utf-8")
    fill = lambda: [notices.post(state, f"long:{n}", agent.format(n), None, None, {"record": str(p)}) for n, p in (("done1", done), ("busy1", busy))]  # noqa: E731
    fill()
    said = "\n".join(notices.waiting(state, "s-1", 9)[k][1] for k in range(len(notices.waiting(state, "s-1", 9))))
    check("654 the one that ended is not said, the one at work is", "done1" not in said and "busy1" in said and "long:done1" not in notices.read_box(state), said)
    fill()
    notices.keep_rest(state, "s-1", [line, agent.format("done1"), agent.format("busy1"), "a line nobody can look at again"])
    (root / "DIRECTOR/REQUESTS.md").write_text(OVERDUE.replace("2026-01-01", "2099-01-01"), encoding="utf-8")
    os.utime(state / "lists_looked.txt", (earlier.timestamp(), earlier.timestamp()))
    shown, left = notices.few(state, "s-1", [])
    check("654 kept for later and over by now: gone", shown + left == [agent.format("busy1"), "a line nobody can look at again"], shown + left)
    old = mutant(TOOLS / "notices.py", [("    old = still_true(state_dir, old) if isinstance(old, list) and old else old\n", ""), ("not_over(state_dir, rows, now), now)", "rows, now)")], "654")
    fill()
    notices.keep_rest(state, "s-1", [line, agent.format("done1"), agent.format("busy1"), "a line nobody can look at again"])
    check("654 killed: without the second look both are said", old is None or line in sum(old.few(state, "s-1", [], 9), []) and any("done1" in t for _, t in old.waiting(state, "s-1", 9)))
    loud = mutant(TOOLS / "notices.py", [("tool.measure(path.read_bytes())", "tool.resume_facts(path)")], "654 size")
    check("654 killed: a look that never works is said by itself", loud is None or "LIST_NOT_READ" in str(loud.asked(root / "DIRECTOR")))


def test_620_640_a_call_is_not_its_own_double(tmp):
    """KI-640: with two guards in the settings the second one took the note of the first for an earlier dispatch, so nearly every first dispatch was sent back."""
    root = l620_project(tmp, "l640")
    hints, state = load_tool_240("rule_hints"), root / "DIRECTOR" / ".dw_state"
    first, again = l620_hand_out(root, hints, tool_use_id="t-1"), l620_hand_out(root, hints, tool_use_id="t-1")
    check("640 the same call at a second guard: nothing", first == again == "", (first, again))
    check("640 it is kept once", len(json.loads((state / "handed_out.json").read_text(encoding="utf-8"))) == 1)
    said = l620_hand_out(root, hints, tool_use_id="t-2")
    check("640 a second call with the same work is held", "交辦過一樣的事" in said, said)
    (state / "asked_first.json").unlink()
    with open(root / "talk.jsonl", "a", encoding="utf-8") as talk:
        talk.write(json.dumps({"type": "user", "message": {"role": "user", "content": [{"type": "tool_result", "tool_use_id": "t-1", "is_error": True, "content": "PreToolUse:Agent hook error"}]}}) + "\n")
    check("640 the first one was stopped, so nobody has the work: goes out", l620_hand_out(root, hints, tool_use_id="t-3") == "")
    check("640 and that one counts", "交辦過一樣的事" in l620_hand_out(root, hints, tool_use_id="t-4"))
    [(state / name).unlink(missing_ok=True) for name in ("asked_first.json", "handed_out.json", "rule_hints_rounds.json")]
    old = mutant(TOOLS / "rule_hints.py", [('            if call and row.get("id") == call:\n                continue\n', "")], "640")
    check("640 killed: without the look at the id the call is its own double", old is None or l620_hand_out(root, old, tool_use_id="t-9") == "" and "交辦過" in l620_hand_out(root, old, tool_use_id="t-9"))


def test_620_guard_words(tmp):
    """KI-646: the guard in another folder is asked about with Edit as with a shell line. KI-650: the stop says who can change it and gives him the line.
    KI-641: a question about a delete is told to name the paths, before it is asked."""
    guard, root = load_tool_240("hook_guard"), l620_project(tmp, "l646")
    copy = root / "work" / "tools" / "hook_guard.py"
    copy.parent.mkdir(parents=True)
    copy.write_text("x = 1\n", encoding="utf-8")
    ask = lambda tool, given, module=guard: module.asks_first({"tool_name": tool, "tool_input": given, "cwd": str(root), "session_id": "s-1", "transcript_path": str(root / "talk.jsonl")})  # noqa: E731
    edit = {"file_path": str(copy), "old_string": "x = 1", "new_string": "x = 2"}
    shell = {"command": "sed -i s/1/2/ work/tools/hook_guard.py"}
    check("646 Edit and the shell line are both asked about", (ask("Edit", edit) or [""])[0] == (ask("Bash", shell) or [""])[0] == "G00", (ask("Edit", edit), ask("Bash", shell)))
    check("646 Write too", (ask("Write", {"file_path": str(copy), "content": "x"}) or [""])[0] == "G00")
    check("646 another file is not", ask("Edit", dict(edit, file_path=str(root / "src/app.py"))) is None and ask("Edit", dict(edit, file_path=str(root / "tests/test_hook_guard.py"))) is None)
    old = mutant(TOOLS / "hook_guard.py", [("target in guarded or copied or self_write(", "target in guarded or self_write(")], "646")
    check("646 killed: by the whole path alone the copy goes through", old is None or ask("Edit", edit, old) is None)
    said = ask("Bash", {"command": "cp new.py work/tools/hook_guard.py"})[2]
    check("650 who can, and the line for him", "只有使用者自己能換" in said and "登記的那一行" not in said and f"{root.as_posix()}/new.py" in said and copy.as_posix() in said
          and ("Copy-Item" if os.name == "nt" else "cp '") in said, said)
    said = ask("Bash", {"command": "python - <<'E'\nopen('work/tools/hook_guard.py', 'w').write('x')\nE"})
    check("650 written by a program: where to put the new text, then the line", said is not None and "hook_guard_new.txt" in said[2] and copy.as_posix() in said[2], said)
    check("641 the stop of a delete says it", "每個完整路徑寫進問題" in guard.ask_text("delete", "x", []))
    hints = load_tool_240("rule_hints")
    question = lambda text: {"questions": [{"question": text, "header": "x", "options": [{"label": "好", "description": ""}, {"label": "不要", "description": ""}]}]}  # noqa: E731
    check("641 before he is asked: name every path", "完整路徑寫進問題" in l620_hand_out(root, hints, "AskUserQuestion", question("可以刪掉同畫面的 48,602 張圖嗎？")))
    (root / "DIRECTOR/.dw_state/asked_first.json").unlink(missing_ok=True), (root / "DIRECTOR/.dw_state/rule_hints_rounds.json").unlink(missing_ok=True)
    said = l620_hand_out(root, hints, "AskUserQuestion", question("可以刪掉 out/same/ 的 48,602 張圖嗎？"))
    check("641 with a path in it: not said", "完整路徑寫進問題" not in said and said, said)


def test_620_652_the_guard_is_where_the_settings_say(tmp):
    """KI-652: the rules stood in a folder with their version, every hook ran, and the report said seven protections were off."""
    doctor, repo = load_tool_240("doctor"), tmp / "l652"
    tools, home = repo / "adapters_of/x/tools", repo / "DIRECTOR/dw_tools/6.2.0/adapters/x"
    tools.mkdir(parents=True), home.mkdir(parents=True)
    (repo / "adapters_of/x/adapters/one").mkdir(parents=True)
    (repo / "adapters_of/x/adapters/one/VARIANT.json").write_text(json.dumps({"schema": "dw-variant/1", "name": "one", "hooks": [
        {"name": "a", "event": "PreToolUse", "path": "adapters/x/first_hook.py", "installed_as": "{director}/adapters/x/first_hook.py", "repair": "fix it"}]}), encoding="utf-8")
    (home / "first_hook.py").write_text("print(1)\n", encoding="utf-8")
    layer = lambda path, event="PreToolUse": [("local", {"hooks": {event: [{"matcher": "*", "hooks": [{"type": "command", "command": f'"python" -I "{path}" --x'}]}]}})]  # noqa: E731
    gaps = lambda layers, module=doctor: [g for g in module.variant_hook_gaps(repo, tools, repo / "DIRECTOR", tmp, layers) if g[0] == "NOT_ENFORCED"]  # noqa: E731
    real = (home / "first_hook.py").as_posix()
    check("652 wired in another folder: in force", gaps(layer(real)) == [], gaps(layer(real)))
    check("652 with the project folder as a variable", gaps(layer("$CLAUDE_PROJECT_DIR/DIRECTOR/dw_tools/6.2.0/adapters/x/first_hook.py")) == [])
    check("652 no settings file runs it: off", len(gaps([])) == 1 and "no settings file runs" in gaps([])[0][1], gaps([]))
    check("652 it runs at another moment: off", len(gaps(layer(real, "PostToolUse"))) == 1)
    check("652 wired and the file is gone: off, with that place", len(gaps(layer(real + ".gone/first_hook.py"))) == 1 and ".gone" in gaps(layer(real + ".gone/first_hook.py"))[0][1])
    (home / "first_hook.py").write_text("def (:\n", encoding="utf-8")
    check("652 wired and cannot run: off", len(gaps(layer(real))) == 1 and "cannot be run" in gaps(layer(real))[0][1], gaps(layer(real)))
    (home / "first_hook.py").write_text("print(1)\n", encoding="utf-8")
    old = mutant(TOOLS / "doctor.py", [('            wired = wired_scripts(layers, repo, entry["event"], re.split(r"[\\\\/]", entry["path"])[-1])\n', "            wired = []\n")], "652")
    check("652 killed: by the usual folder alone it is a false alarm", old is None or len(gaps(layer(real), old)) == 1)


def test_620_an_older_project_goes_on(tmp):
    """The set-up of 6.1.1, with a check switched off and nothing said about another one, a registered paper that is not there: the commands that passed still
    pass, also when its warnings were left lying for a day."""
    root = l620_project(tmp, "lold", {"CLAUDE.md": "這個專案自己查工單\n", "DIRECTOR/orders/WO-001.md": "DW_RULES = 5.4.0\nLANG = zh-TW\n\n# WO-001\n\n做首頁的標題\n換成新的字型\n拍三張圖\n", "DIRECTOR/DIRECTOR_LOG.md": "# log\n"},
                        {"project_rules": [{"rule": "order_first", "use": "off", "source": "CLAUDE.md:1"}, {"rule": "requests_file", "use": "off", "source": "CLAUDE.md:1"}]})
    director = root / "DIRECTOR"
    calls = {"papers": ("gate_check.py", "--papers", director), "log": ("dispatch_check.py", "--log", director / "DIRECTOR_LOG.md"), "strict": ("dispatch_check.py", "--log", director / "DIRECTOR_LOG.md", "--strict"),
             "requests": ("request_ledger.py", "check", "--director", director), "order": ("dispatch_check.py", "--order", director / "orders/WO-001.md")}
    codes = {name: run(*call)[0] for name, call in calls.items()}
    before = L620_CODES
    check("an older project: the exit codes of 6.1.1", codes == before, (codes, before))
    l620_age(root, 25)
    after = {name: run(*call)[0] for name, call in calls.items()}
    check("an older project: a day later too", after == before, (after, before))
    check("an older project: the warnings are listed and work goes out", "RULE_OFF_ALONE" in l620_listed(root) and l620_hand_out(root) == "", l620_hand_out(root))


L620_CODES = {"papers": 0, "log": 0, "strict": 0, "requests": 0, "order": 0}  # what the same calls gave with 6.1.1

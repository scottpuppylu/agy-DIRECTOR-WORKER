"""6.0.0 乙2b2: the reminders that save usage. Loaded by tools/selftest.py; the names it uses (check, run, TOOLS) come from there."""


def b2b2_hint(tmp, state, tool, given, response=None, session="s", **more):
    """What poll_hint.py says after one call; "" when it says nothing."""
    event = {"session_id": session, "tool_name": tool, "tool_input": given, "tool_response": response, "cwd": str(tmp), **more}
    done = subprocess.run([sys.executable, "-I", "-X", "utf8", str(TOOLS / "poll_hint.py"), "--state-dir", str(state)],
                          input=json.dumps(event), capture_output=True, encoding="utf-8")
    check("b2b2 looks: the hook never fails", done.returncode == 0, done.stderr[-300:])
    return json.loads(done.stdout)["hookSpecificOutput"]["additionalContext"] if done.stdout.strip() else ""


def test_b2b2_looks_at_running_work(tmp):
    """KI-426: the two ways of looking that nothing saw - the Read tool, and a wait in front of the look - and work in the background
    whose end is announced."""
    home = tmp / "looks"
    home.mkdir()
    state, log = home / "state", home / "run.log"

    def look(tool, given, response=None, add=True, **more):
        if add:
            with open(log, "a", encoding="utf-8") as fh:
                fh.write("one more line\n")
        return b2b2_hint(home, state, tool, given, response, **more)

    says = [look("Read", {"file_path": str(log)}, session="read") for _ in range(3)]
    check("b2b2 looks: the third Read of one log", says[:2] == ["", ""] and "第 3 次" in says[2], str(says))
    says = [look("Read", {"file_path": str(home / "a.py")}, session="code") for _ in range(4)]
    check("b2b2 looks: reading code again is no look", not any(says), str(says))
    says = [look("Read", {"file_path": str(log), "offset": n}, session="page") for n in (1, 2000, 4000, 6000)]
    check("b2b2 looks: further on in a long log is paging", not any(says), str(says))

    job = "Command running in background with ID: b1. Output is being written to: C" ":\\t\\tasks\\b1.output. You will be notified"
    look("Bash", {"command": "python slow.py", "run_in_background": True}, job, session="job")
    first = look("Bash", {"command": "tail -5 C" ":/t/tasks/b1.output"}, session="job")
    second = look("Read", {"file_path": "C" ":\\t\\tasks\\b1.output"}, session="job")
    check("b2b2 looks: the second look at work whose end is announced", first == "" and "第 2 次" in second and "wait_for.py" in second, f"{first} | {second}")
    look("Bash", {"command": "nohup python slow.py > run.log 2>&1", "run_in_background": True}, "", session="own")
    says = [look("Bash", {"command": "tail -5 run.log"}, session="own") for _ in range(2)]
    check("b2b2 looks: the log the background command writes itself", says[0] == "" and "第 2 次" in says[1], str(says))

    says = [look("Bash", {"command": f"cd x; sleep 45; tail -{n} run.log"}, session="wait", duration_ms=45_000) for n in (1, 2)]
    check("b2b2 looks: the second wait in front", says[0] == "" and "乾等" in says[1], str(says))
    check("b2b2 looks: once per half hour, not every time", not look("Bash", {"command": "sleep 60"}, session="wait", duration_ms=60_000))
    says = [look("Bash", {"command": "for i in $(seq 1 17); do grep -q done a.txt && break; sleep 10; done"}, session="loop", duration_ms=ms)
            for ms in (400, 500, 110_000, 120_000)]
    check("b2b2 looks: a loop counts by how long it really stood still", says[:3] == ["", "", ""] and "乾等" in says[3], str(says))
    says = [look("Bash", {"command": c, **more}, session="quiet", duration_ms=1000) for c, more in (
        ("sleep 2; tail run.log", {}), ("sleep 5", {}), ("sleep 300; tail other.log", {"run_in_background": True}),
        ("python tools/wait_for.py --file done.txt", {"run_in_background": True}), ("echo 'sleep 60'", {}), ("grep -n 'sleep 60' a.sh", {}))]
    check("b2b2 looks: a short wait, one in the background and the word in a text", not any(says), str(says))


def test_b2b2_normal_looks_stay_quiet(tmp):
    """KI-426: a fresh start, finding out why, the call's own output and a look beside other work bring no reminder."""
    home = tmp / "normal"
    home.mkdir()
    state, log, talk = home / "state", home / "run.log", home / "talk.jsonl"
    log.write_text("a\n" * 50, encoding="utf-8")
    say = lambda command, session, **more: b2b2_hint(home, state, "Bash", {"command": command}, "", session, **more)  # noqa: E731
    says = [say(c, "why") for c in ("tail -20 run.log", "grep -n FAIL run.log; head -40 run.log", "cat run.log | cut -c1-90", "head -9 run.log")]
    check("b2b2 normal: four views of a log nothing was added to", not any(says), str(says))
    says = [say("tail -20 run.log", "same") for _ in range(3)]
    check("b2b2 normal: the same view of the same log is still a look too many", says[:2] == ["", ""] and "第 3 次" in says[2], str(says))
    says = [say("python build.py > run.log 2>&1; tail -5 run.log", "own") for _ in range(4)]
    check("b2b2 normal: a log the call writes itself", not any(says), str(says))
    says = [say(f"python step{n}.py; tail -5 run.log", "beside") for n in range(4)]
    check("b2b2 normal: a look beside other work", not any(says), str(says))

    def add(kind, content, ahead=0, **more):
        when = (datetime.datetime.now(datetime.timezone.utc) + datetime.timedelta(seconds=ahead)).isoformat()
        with open(talk, "a", encoding="utf-8") as fh:
            fh.write(json.dumps({"type": kind, "timestamp": when, "message": {"role": "user", "content": content}, **more}, ensure_ascii=False) + "\n")

    def again(session):
        log.write_text(log.read_text(encoding="utf-8") + "more\n", encoding="utf-8")
        return say("tail -3 run.log", session, transcript_path=str(talk))

    add("user", [{"type": "tool_result", "content": "x"}])
    again("asked"), again("asked")
    add("user", "現在跑到哪了？", ahead=2)
    check("b2b2 normal: the user asked in between", again("asked") == "")
    talk.write_text("", encoding="utf-8")
    add("user", [{"type": "tool_result", "content": "現在跑到哪了？"}], ahead=2)
    says = [again("tool") for _ in range(3)]
    check("b2b2 normal: what a tool printed is not the user", "第 3 次" in says[2], str(says))
    b2b2_hint(home, state, "Bash", {"command": "python slow.py", "run_in_background": True}, "Output is being written to: C" ":\\t\\tasks\\b7.output", "ended")
    see = lambda n: b2b2_hint(home, state, "Bash", {"command": f"tail -{n} C" ":/t/tasks/b7.output"}, "", "ended", transcript_path=str(talk))  # noqa: E731
    see(1)
    add("user", "<task-notification><task-id>b7</task-id><output-file>C" ":\\t\\tasks\\b7.output</output-file></task-notification>", ahead=-60)
    check("b2b2 normal: the work has ended", see(2) == "")


def test_b2b2_the_weekly_line(tmp):
    """KI-426: poll_hint.py report says how much was looking again and how much was standing still."""
    log = tmp / "audit.jsonl"
    rows = [("tail -5 run.log", 300), ("tail -5 run.log", 300), ("sleep 45; tail -5 run.log", 45_100), ("python a.py; tail run.log", 900), ("ls", 20)]
    log.write_text("".join(json.dumps({"ts": f"2026-11-06T10:0{n}:00Z", "kind": "result", "tool": "Bash", "session_id": "s", "duration_ms": ms,
                                       "result": {}, "input": json.dumps({"command": c}), "command": c, "summary": c}) + "\n" for n, (c, ms) in enumerate(rows)), encoding="utf-8")
    code, out = run("poll_hint.py", "report", "--log", log)
    check("b2b2 weekly: again and stood still, each with its share", code == 0 and "2 of 5 commands (40.0%)" in out
          and "20 s or more: 1 (20.0%), 1 min" in out and out.strip().splitlines()[-1].startswith("POLL_REPORT:"), out[-600:])


def b2b2_talk(path, *calls, hours=0):
    """A conversation file with these tool calls, each (name, input)."""
    when = (datetime.datetime.now(datetime.timezone.utc) - datetime.timedelta(hours=hours)).isoformat()
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text("".join(json.dumps({"type": "assistant", "timestamp": when, "message": {"role": "assistant", "content": [
        {"type": "tool_use", "id": f"t{n}", "name": name, "input": given}]}}, ensure_ascii=False) + "\n" for n, (name, given) in enumerate(calls)), encoding="utf-8")
    return path


def test_b2b2_a_design_changed_and_nobody_asked_outside(tmp):
    """KI-403: a design or a decision changed and nothing was looked up outside: said once; a small repair, a lookup, another file: silence."""
    rules = load_tool_240("rule_hints")
    root = tmp / "design"
    f502_write(root, {"DIRECTOR/director_work.json": '{"schema_version": 1, "runtime": {"hints": {"design_files": ["DESIGN_", "DECISION_REGISTER"]}}}', "DIRECTOR/DIRECTOR_LOG.md": "# log\n", "docs/DESIGN_menu.md": "x\n"})
    none = b2b2_talk(tmp / "t" / "none.jsonl", ("Read", {"file_path": "WebSearch.md"}), ("Bash", {"command": "grep -n WebFetch a.md"}))
    big = "新的做法：" + "選單改成三層，先選場地再選球隊。" * 25

    def says(session, tool, given, talk=none, **more):
        call = {"tool_name": tool, "tool_input": given, "session_id": session, "cwd": str(root), "transcript_path": str(talk), **more}
        return [line for line in rules.hook_lines("PostToolUse", call, root, state_dir=root / "DIRECTOR/.dw_state") if "H-403" in line]

    design = {"file_path": str(root / "docs/DESIGN_menu.md"), "content": big}
    check("b2b2 403 a design written with no lookup", len(says("a", "Write", design)) == 1)
    check("b2b2 403 said once", says("a", "Write", design) == [])
    register = {"file_path": str(root / "DIRECTOR/DECISION_REGISTER.md"), "old_string": "| DD-1 | a |", "new_string": "| DD-1 | a |\n| DD-2 | 選單改三層 |"}
    check("b2b2 403 a new decision counts, however short", len(says("b", "Edit", register)) == 1)
    quiet = {
        "a small repair": ("Edit", {"file_path": str(root / "docs/DESIGN_menu.md"), "old_string": "三成", "new_string": "三層"}, none),
        "a decision reworded": ("Edit", {**register, "new_string": "| DD-1 | b |"}, none),
        "another kind of file": ("Write", {"file_path": str(root / "docs/notes.md"), "content": big}, none),
        "looked up on the web": ("Write", design, b2b2_talk(tmp / "t" / "web.jsonl", ("WebSearch", {"query": "menu depth"}))),
        "looked up with a command": ("Write", design, b2b2_talk(tmp / "t" / "gh.jsonl", ("Bash", {"command": "gh search repos menu"}))),
        "a conversation nobody can read": ("Write", design, tmp / "t" / "gone.jsonl"),
    }
    for n, (name, (tool, given, talk)) in enumerate(quiet.items()):
        check(f"b2b2 403 quiet: {name}", says(f"q{n}", tool, given, talk) == [], name)
    helper = b2b2_talk(tmp / "t" / "main.jsonl", ("Agent", {"prompt": "x"}))
    b2b2_talk(tmp / "t" / "main" / "subagents" / "agent-1.jsonl", ("WebFetch", {"url": "https://example.com"}))
    check("b2b2 403 quiet: a helper looked it up", says("h", "Write", design, helper) == [])
    earlier = b2b2_talk(tmp / "t" / "earlier.jsonl", ("WebSearch", {"query": "how strict should rules be"}), hours=0.3)
    with open(earlier, "a", encoding="utf-8") as talk:  # 12-22: looked up for one question; the user went on to another, five ideas and no lookup
        talk.write(json.dumps({"type": "user", "timestamp": datetime.datetime.now(datetime.timezone.utc).isoformat(), "message": {
            "role": "user", "content": "整個設計重新想一遍"}}, ensure_ascii=False) + "\n")
    check("b2b2 403 a lookup for the question before this one is not one for this", len(says("e", "Write", design, earlier)) == 1)
    check("b2b2 403 a lookup of yesterday is another matter", len(says("o", "Write", design, b2b2_talk(tmp / "t" / "old.jsonl", ("WebSearch", {}), hours=30))) == 1)
    (root / "docs/DESIGN_menu.md").write_text(big, encoding="utf-8")
    shell = f"cd docs && python - <<'E'\nopen('DESIGN_menu.md','w').write('''{big}''')\nE"
    check("b2b2 403 the same change by a command", len(says("s", "Bash", {"command": shell})) == 1)
    os.utime(root / "docs/DESIGN_menu.md", (1, 1))
    check("b2b2 403 quiet: a command that only names the file", says("r", "Bash", {"command": shell}) == [])


def test_b2b2_sent_again_and_what_went_out_unchecked(tmp):
    """KI-405: what is still open goes out again after a compaction; an order handed out that was never checked is named at the end of the turn."""
    rules, notices = load_tool_240("rule_hints"), load_tool_240("notices")
    root = tmp / "again"
    f502_write(root, {"DIRECTOR/director_work.json": '{"schema_version": 1}', "DIRECTOR/DIRECTOR_LOG.md": "# log\n", "DIRECTOR/RESUME_STATE.md": "# R\n做到哪：x\n",
                      "DIRECTOR/orders/WO-1.md": "# WO-1 x\n\n- WORK_ORDER_ID: WO-1\n"})
    state = root / "DIRECTOR/.dw_state"
    notices.post(state, "project", "~ WARN STILL_OPEN x")
    check("b2b2 405 given once", notices.take(state, "s") == ["~ WARN STILL_OPEN x"] and notices.take(state, "s") == [])

    def start(source, session="s"):
        done = subprocess.run([sys.executable, "-I", "-X", "utf8", str(TOOLS / "resume_inject.py"), "--file", str(root / "DIRECTOR/RESUME_STATE.md")],
                              input=json.dumps({"hook_event_name": "SessionStart", "source": source, "session_id": session}), capture_output=True, encoding="utf-8")
        return done.stdout
    check("b2b2 405 a resume does not repeat it", "STILL_OPEN" not in start("resume"))
    check("b2b2 405 after a compaction it goes out again", "STILL_OPEN" in start("compact"))
    notices.post(state, "project", "")
    check("b2b2 405 what was dealt with does not", "STILL_OPEN" not in start("compact"))

    def turn(session, *orders):
        for order in orders:
            rules.hook_lines("PostToolUse", {"tool_name": "Edit", "session_id": session, "cwd": str(root), "tool_input": {
                "file_path": str(root / "DIRECTOR/DIRECTOR_LOG.md"), "old_string": "", "new_string": f"DISPATCH {order} rev=1 sha={'a' * 64} to=x"}}, root, state_dir=state)
        return " ".join(line for line in rules.hook_lines("Stop", {"session_id": session, "cwd": str(root)}, root, state_dir=state) if "H-405" in line)
    check("b2b2 405 an order that was never checked", "WO-1" in turn("d", "WO-1"))
    check("b2b2 405 a turn that handed nothing out", turn("d") == "")
    run("dispatch_check.py", "--order", root / "DIRECTOR/orders/WO-1.md")
    check("b2b2 405 checked, then handed out", turn("e", "WO-1") == "")
    f502_write(root, {"DIRECTOR/orders/WO-2_menu.md": "# WO-2 x\n"})
    check("b2b2 405 an order with no file is not for this one", turn("g", "WO-22") == "")
    both = turn("f", "WO-1", "WO-2")
    check("b2b2 405 only the one that was not", "WO-2" in both and "WO-1、" not in both and "WO-1，" not in both, both)

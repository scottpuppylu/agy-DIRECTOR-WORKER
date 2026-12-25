"""6.0.0 N13: whether work was changed with nothing run or looked at since is read from the conversation, not from the words of the answer.
B2A_DONE has the same examples for two versions of stop_gate.py: what 5.1.0 stops here and this one lets through must be nothing."""

B2A_PLAN = "還有三個階段要做：\n- 做完後還有兩件收尾\n- 做完後的收尾：歸檔和清單"  # a real answer 5.1.0 stopped
B2A_CODE = "def f():\n    return 1\n"


def b2a_talk(root, calls, minutes=30, name="talk.jsonl", ended=True):
    """A conversation file: calls = [(tool, input, result, is it an error)]. A call that names a file `writes` it at its own time."""
    at = datetime.datetime.now(datetime.timezone.utc) - datetime.timedelta(minutes=minutes)
    rows = [{"type": "user", "timestamp": at.isoformat(), "message": {"role": "user", "content": "請做"}}]
    for n, (tool, given, result, failed) in enumerate(calls):
        start, end = at + datetime.timedelta(seconds=20 * n + 10), at + datetime.timedelta(seconds=20 * n + 15)
        given = dict(given)
        for path in given.pop("writes", []):
            f502_write(root, {path: f"x = {n}\n"})
            os.utime(root / path, ((start.timestamp() + end.timestamp()) / 2,) * 2)
        rows.append({"type": "assistant", "timestamp": start.isoformat(), "cwd": str(root), "message": {"role": "assistant", "content": [{"type": "tool_use", "id": f"{name}{n}", "name": tool, "input": given}]}})
        rows.append({"type": "user", "timestamp": end.isoformat(), "cwd": str(root), "message": {"role": "user", "content": [{"type": "tool_result", "tool_use_id": f"{name}{n}", "content": result, "is_error": failed}]}})
    if ended:
        rows.append({"type": "assistant", "timestamp": end.isoformat() if calls else at.isoformat(), "message": {"role": "assistant", "content": [{"type": "text", "text": "ok"}]}})
    return _write_text(root / name if name == "talk.jsonl" else root / name, "\n".join(json.dumps(r, ensure_ascii=False) for r in rows) + "\n")


def b2a_done_project(tmp, name):
    root = tmp / name
    f502_write(root, {"app.py": B2A_CODE, "web/index.html": "<p>舊</p>\n", "docs/guide.md": "說明\n", ".gitignore": "out/\ntalk*\nstate/\n", "DIRECTOR/RS.md": "## TODO\n- [x] a\n", "DIRECTOR/n.md": "x\n",
                      "DIRECTOR/director_work.json": json.dumps({"schema_version": 1, "runtime": {"stop_gate": {"todo_file": "RS.md", "wake_file": "RS.md", "state_dir": "state"}}})})
    p520_git(root, "init", "-q")
    p520_git(root, "config", "user.name", "selftest")
    p520_git(root, "config", "user.email", "selftest@example.invalid")
    p520_git(root, "add", "-A")
    p520_git(root, "commit", "-q", "-m", "all")
    return root


def b2a_done_cases(root):
    """{name: (calls, must a message that says it is finished stop)}."""
    loose, draft = root.parent / f"{root.name}_loose", root.parent / f"{root.name}_draft"  # the last one stands for the system's temporary folder
    for folder in (loose, draft, root / "DIRECTOR"):
        folder.mkdir(exist_ok=True)
    edit = ("Edit", {"file_path": str(root / "app.py"), "old_string": "return 1", "new_string": "return 2"}, "updated", False)
    write = ("Write", {"file_path": str(root / "new.py"), "content": B2A_CODE}, "created", False)
    page = ("Write", {"file_path": str(root / "web/index.html"), "content": "<p>新</p>"}, "created", False)
    run_ok, run_bad = ("Bash", {"command": "python -m pytest -q"}, "3 passed", False), ("Bash", {"command": "python -m pytest -q"}, "Exit code 1\n1 failed", True)
    look = ("Read", {"file_path": str(root / "docs/guide.md")}, "說明", False)
    status = ("Bash", {"command": "git status --short"}, " M app.py", False)
    here = ("Bash", {"command": "cat > app.py <<'EOF'\nx = 2\nEOF"}, "", False)
    inline = ("Bash", {"command": "python - <<'EOF'\nopen('app.py','w').write('x = 3')\nEOF"}, "", False)
    script = ("Bash", {"command": "python fix.py", "writes": ["app.py"]}, "", False)
    commit = ("Bash", {"command": "git commit -am 'x'"}, "1 file changed", False)
    later = ("Bash", {"command": "python -m pytest -q", "run_in_background": True}, "Command running in background with ID: b1", False)
    draft_run = ("Bash", {"command": f"cd {draft.as_posix()}; cat > p.py <<'EOF'\nx = 2\nEOF\npython p.py"}, "2", False)
    copy = ("Bash", {"command": f"mkdir -p {(loose / 'kept').as_posix()}; cp {(draft / 'p.py').as_posix()} {(loose / 'kept').as_posix()}/"}, "", False)
    bad = {"an edit": [edit], "a new file": [write], "a page": [page], "tests before the edit": [run_ok, edit], "the tests failed": [edit, run_bad], "only listed": [edit, status],
           "looked at another file": [write, look], "committed, not run": [edit, commit], "written by a here-document": [here], "written by inline code": [inline], "written by a script": [script],
           "the tests still run": [edit, later], "two pieces, the last not run": [edit, run_ok, page], "sed -i": [("Bash", {"command": "sed -i 's/1/2/' app.py"}, "", False)],
           "a document written anew": [("Write", {"file_path": str(root / "docs/guide.md"), "content": "x" * 900}, "ok", False)],
           "PowerShell": [("PowerShell", {"command": "Set-Content -Path app.py -Value 'x = 4'"}, "", False)],
           "a file git ignores": [("Write", {"file_path": str(root / "out/a.py"), "content": "x"}, "ok", False)],
           "a file outside every project": [("Write", {"file_path": str(loose / "a.py"), "content": "x"}, "ok", False)],
           "outside, where the line went": [("Bash", {"command": f"cd {loose.as_posix()}; cat > made.py <<'EOF'\nx = 2\nEOF"}, "", False)],
           "only a message was sent after it": [edit, ("mcp__ccd_session__send_message", {"text": "x"}, "sent", False)],
           "a draft nobody ran, copied": [("Write", {"file_path": str(draft / "p.py"), "content": "x"}, "ok", False), copy],
           "a draft changed after it was run, copied": [draft_run, ("Write", {"file_path": str(draft / "p.py"), "content": "y"}, "ok", False), copy],
           "a program in DIRECTOR": [("Write", {"file_path": str(root / "DIRECTOR/tools/board.py"), "content": "x"}, "ok", False)],
           "changed by one program, another ran": [("Bash", {"command": "sed -i 's/1/2/' app.py; python fix.py", "writes": ["new2.py"]}, "", False)]}
    good = {"nothing done": [], "only read": [look, status], "the tests ran after it": [edit, run_ok], "failed, mended, ran": [edit, run_bad, edit, run_ok],
            "written and run in one line": [("Bash", {"command": "cat > app.py <<'EOF'\nx = 2\nEOF\npython app.py"}, "2", False)],
            "a picture of it was opened": [page, ("Read", {"file_path": str(root / "out/shot.png")}, [{"type": "image", "source": {}}], False)],
            "a page was opened in the browser": [page, ("mcp__browser__navigate", {"url": "http://localhost"}, "ok", False)],
            "a wrong word in a document": [("Edit", {"file_path": str(root / "docs/guide.md"), "old_string": "說明", "new_string": "説明書"}, "ok", False)],
            "a wrong Chinese word in a page": [("Edit", {"file_path": str(root / "web/index.html"), "old_string": "<p>舊</p>", "new_string": "<p>新</p>"}, "ok", False)],
            "a small edit, read again": [edit, ("Bash", {"command": "git diff app.py"}, "-1 +2", False)],
            "a record in DIRECTOR": [("Write", {"file_path": str(root / "DIRECTOR/RS.md"), "content": "x"}, "ok", False)],
            "a script in the temporary folder": [("Write", {"file_path": str(draft / "a.py"), "content": "x"}, "ok", False)],
            "a script in a scratchpad": [("Write", {"file_path": str(loose / "scratchpad/a.py"), "content": "x"}, "ok", False)],
            "a script outside git, written and run": [("Write", {"file_path": str(loose / "a.py"), "content": "x"}, "ok", False), ("Bash", {"command": f"python {(loose / 'a.py').as_posix()}"}, "1", False)],
            "a handover outside git": [("Write", {"file_path": str(loose / "HANDOVER.md"), "content": "x" * 900}, "ok", False)],
            "a log and a copy outside git": [("Bash", {"command": f"cd {loose.as_posix()}; cp a.py a.py.bak-1; echo x > run.log"}, "", False)],
            "a record where the line went": [("Bash", {"command": f"cd {(root / 'DIRECTOR').as_posix()}; cat > TRACK.tsv <<'EOF'\na\nEOF"}, "", False)],
            "a draft that was run, copied": [draft_run, copy],
            "a new folder": [("Bash", {"command": f"mkdir -p {(loose / 'shots').as_posix()} 2>/dev/null"}, "", False)],
            "changed and run in one line": [("Bash", {"command": "sed -i 's/1/2/' app.py; python app.py"}, "2", False)],
            "a note git does not hold": [("Write", {"file_path": str(root / "NOTES.md"), "content": "x" * 900}, "ok", False)],
            "an edit that did not work": [("Edit", {"file_path": str(root / "app.py"), "old_string": "q", "new_string": "w"}, "not found", True)]}
    return {**{k: (v, True) for k, v in bad.items()}, **{k: (v, False) for k, v in good.items()}}


def b2a_done_stops(module, root, calls, message, stopped=None, **talk):
    """Does this version of stop_gate.py stop the message at the end of this conversation because of N13?"""
    module.temp_places = lambda: {(root.parent / f"{root.name}_draft").resolve()}  # the tests themselves run in the real one
    f502_write(root, {"app.py": B2A_CODE})  # as git has it, long ago
    os.utime(root / "app.py", (time.time() - 86400,) * 2)
    (root / "new2.py").unlink(missing_ok=True)
    path = b2a_talk(root, calls, **talk)
    settings, base = module.rt.load_runtime(str(root / "DIRECTOR/director_work.json"))
    more = {"stopped": stopped} if stopped else {}
    said = module.verdict(message, settings, base, datetime.datetime.now(datetime.timezone.utc), transcript=str(path), **more)
    return said["state"] == "BLOCK" and "N13" in said["why"], said


def test_b2a_done_is_read_from_what_was_done(tmp):
    """N13: every way to change the work with nothing run after it stops, whatever the words; every way to have checked it, or to have changed
    nothing, does not."""
    sg, root = load_tool_240("stop_gate"), b2a_done_project(tmp, "b2adone")
    cases = b2a_done_cases(root)

    def wrong(module):
        return [name for name, (calls, bad) in cases.items() if b2a_done_stops(module, root, calls, "全部做完了。" if bad else "全部做完了，今晚已上線。")[0] != bad]
    check("b2a n13 changed and not checked stops, checked or not changed does not", not (left := wrong(sg)), left)
    edit = cases["an edit"][0]
    sentences = json.loads((TOOLS / "samples" / "done_claim_sentences.json").read_text(encoding="utf-8"))
    missed = [s for _, s in sentences["block"] if not b2a_done_stops(sg, root, edit, s)[0]]
    check("b2a n13 every way to say it is finished stops after a change nobody checked", not missed, missed)
    false = [s for kind in ("block", "pass") for _, s in sentences[kind] if b2a_done_stops(sg, root, [], s)[0]]
    check("b2a n13 none of those sentences stops when nothing was changed", not false, false)
    broken = mutant(TOOLS / "stop_gate.py", [("    return {\"id\": f\"{rt.iso(did.at)}", "    return {} and {\"id\": f\"{rt.iso(did.at)}")], "b2an13")
    if broken:
        killed("b2a n13 the change is not looked for", len(wrong(broken)) > 10)


def test_b2a_done_two_real_answers(tmp):
    """N13: a list of what is left goes when nothing was changed; the same list with 今晚已上線 after a change nobody checked is stopped, once."""
    sg, root = load_tool_240("stop_gate"), b2a_done_project(tmp, "b2areal")
    cases = b2a_done_cases(root)
    check("b2a n13 a list of what is left to do is not stopped", not (said := b2a_done_stops(sg, root, cases["only read"][0], B2A_PLAN))[0], said)
    stop, said = b2a_done_stops(sg, root, cases["a page"][0], B2A_PLAN + "\n今晚已上線。")
    check("b2a n13 今晚已上線 after a change nobody checked is stopped, with the file and the ways on", stop and "index.html" in said["why"] and "沒測：原因" in said["why"], said)
    for text, ok in (("今晚已上線。\n沒測：網站要等部署才開得到", True), ("今晚已上線。\n- **沒測**：這台沒有瀏覽器", True), ("今晚已上線。\n沒測：無", False), ("今晚已上線。\n沒測：", False), ("今晚已上線，沒測到問題。", False)):
        check(f"b2a n13 {text.splitlines()[-1]}", b2a_done_stops(sg, root, cases["a page"][0], text)[0] != ok, text)
    path = b2a_talk(root, cases["a page"][0])
    call = {"hook_event_name": "Stop", "session_id": "real", "transcript_path": str(path), "cwd": str(root), "last_assistant_message": "今晚已上線。"}
    args = ["--hook", "stop", "--config", root / "DIRECTOR/director_work.json"]
    got = [sf_hook_400("stop_gate.py", args, dict(call, last_assistant_message=text), root) for text in ("今晚已上線。", "今晚已經上線了，請看。")]
    check("b2a n13 the hook stops once; another wording of the same change goes", [c for c, _ in got] == [2, 0] and "N13" in got[0][1], got)
    path = b2a_talk(root, cases["two pieces, the last not run"][0], minutes=5)
    again = sf_hook_400("stop_gate.py", args, call, root)
    check("b2a n13 a new change is asked about again", again[0] == 2 and "N13" in again[1], again)


def test_b2a_done_by_an_agent(tmp):
    """N13: what an agent of this conversation changed counts once it has ended; its own tests, or tests here afterwards, are the check."""
    sg, root = load_tool_240("stop_gate"), b2a_done_project(tmp, "b2aagent")
    cases = b2a_done_cases(root)
    ask = ("Agent", {"prompt": "x"}, "done", False)
    (root / "talk" / "subagents").mkdir(parents=True)

    def stops(theirs, mine=(ask,), ended=True):
        b2a_talk(root, theirs, minutes=20, name="talk/subagents/agent-1.jsonl", ended=ended)
        return b2a_done_stops(sg, root, list(mine), "全部做完了。", minutes=21 if len(mine) == 1 else 19)[0]
    check("b2a n13 the agent changed it and checked nothing", stops(cases["an edit"][0]))
    check("b2a n13 the agent ran the tests", not stops(cases["the tests ran after it"][0]))
    check("b2a n13 the tests ran here afterwards", not stops(cases["an edit"][0], (ask, cases["the tests ran after it"][0][1])))
    check("b2a n13 an agent still at work is not judged", not stops(cases["an edit"][0], ended=False))


def test_b2a_done_in_a_very_long_turn(tmp):
    """N13: the change is found however much the platform wrote into the file after it, back to where the turn began."""
    sg, root = load_tool_240("stop_gate"), b2a_done_project(tmp, "b2along")
    path = b2a_talk(root, b2a_done_cases(root)["an edit"][0])
    settings, base = sg.rt.load_runtime(str(root / "DIRECTOR/director_work.json"))
    lines = path.read_text(encoding="utf-8").splitlines()
    blob = json.dumps({"type": "api-request-blob", "message": {"role": "user", "content": "x" * (3 << 20)}})
    path.write_text("\n".join([*lines[:-1], *[blob] * 4, lines[-1]]) + "\n", encoding="utf-8")
    check("b2a n13 12 MB of something else after the change", bool(sg.unverified("全部做完了。", settings, base, str(path))))


def test_b2a_done_without_a_conversation(tmp):
    """N13: a platform that gives no conversation, or one of another form, keeps the check of 5.1.0: nothing gets looser where nothing can be read."""
    sg, root = load_tool_240("stop_gate"), b2a_done_project(tmp, "b2anone")
    settings, base = sg.rt.load_runtime(str(root / "DIRECTOR/director_work.json"))
    now = datetime.datetime.now(datetime.timezone.utc)
    other = _write_text(root / "talk2.jsonl", json.dumps({"type": "response_item", "payload": {"type": "function_call"}}) + "\n")
    for name, path in (("none", None), ("no such file", str(root / "no.jsonl")), ("another form", str(other))):
        check(f"b2a n13 {name}: done with nothing to show still stops", "N13" in (said := sg.verdict("全部做完了。", settings, base, now, transcript=path))["why"], said)
        check(f"b2a n13 {name}: a plan does not", "N13" not in sg.verdict("另外兩件做完再一起跟你報。", settings, base, now, transcript=path)["why"])


def fix8_shown_cases(root):
    """{name: (calls, the last message, must it stop)}: nothing of the work was changed, and the message says it is finished. The first ones 5.1.0 stopped."""
    ran = ("Bash", {"command": "python -m pytest -q"}, "collected 12 items\n12 passed in 3.41s", False)
    look, listed = ("Read", {"file_path": str(root / "docs/guide.md")}, "說明第一段", False), ("Bash", {"command": "ls DIRECTOR/old_report.md"}, "DIRECTOR/old_report.md", False)
    fence, done = "```{}\n{}\n```", "全部做完了。結果如下：\n"
    bad = {"an output nobody saw": ([look], done + fence.format("", "48 passed in 9.99s")), "what a command was given": ([("Bash", {"command": "echo fixture-argument-0473 > /dev/null"}, "", False)], done + fence.format("", "fixture-argument-0473")),
           "an old file": ([look], "全部做完了，結果在 old_report.md。"), "an old file that was only listed": ([listed], "全部做完了，結果在 old_report.md。"), "no call at all": ([], done + fence.format("text", "BUILD SUCCESSFUL in 4s")),
           "an output in a shell block": ([ran], done + fence.format("bash", "$ pytest -q\n48 passed in 9.99s")), "English": ([look], "All done. Output:\n" + fence.format("console", "48 passed in 9.99s")),
           "not finished": ([look], "還沒做完，現在停在這裡：\n" + fence.format("", "48 passed in 9.99s")), "an empty reason": ([look], done + fence.format("", "48 passed in 9.99s") + "\n出處：無"), "an old file beside a command": ([look], "全部做完了，結果在 old_report.md。\n" + fence.format("bash", "npm start"))}
    good = {"an earlier output": ([ran, look], done + fence.format("", "12 passed in 3.41s")), "a shortened one": ([ran], done + fence.format("", "...\ncollected 12 items ...")), "cut in the middle of a line": ([ran], done + fence.format("", "collected 12 it… ok")),
            "a line of a longer one": ([ran], done + fence.format("", "$ pytest\n12 passed in 3.41s")), "from a file that was read": ([look], done + fence.format("", "說明第一段")), "an old file that was read": ([look], "全部做完了，說明在 docs/guide.md。"),
            "an answer that explains": ([look], "先開終端機，輸出會像這樣：\n" + fence.format("", "Server started on port 3000")), "no output at all": ([look], "全部做完了。"), "a command to run": ([look], "全部做完了，要看就跑：\n" + fence.format("bash", "# 開起來\nnpm start")),
            "source code": ([look], "全部做完了，用法：\n" + fence.format("python", "print(total(3))")), "where it is from": ([look], done + fence.format("", "48 passed in 9.99s") + "\n出處：你昨天傳的截圖"),
            "not tested, and why": ([look], done + fence.format("", "48 passed in 9.99s") + "\n沒測：這台沒有瀏覽器"), "one real, one of its own": ([ran], done + fence.format("", "12 passed in 3.41s") + "\n" + fence.format("", "A -> B -> C")),
            "a file that a call wrote": ([("Bash", {"command": "python make.py", "writes": ["DIRECTOR/made.log"]}, "", False), look], "全部做完了，結果在 made.log。")}
    return {**{k: (*v, True) for k, v in bad.items()}, **{k: (*v, False) for k, v in good.items()}}


def test_fix8_a_proof_nobody_saw(tmp):
    """N13: done, with an output no tool of this conversation gave or an old file nobody opened as the proof, stops once, as 5.1.0 did; a real, shortened or
    given one, an explanation, and a record that cannot be read or has lost its beginning do not."""
    sg, root = load_tool_240("stop_gate"), b2a_done_project(tmp, "fix8shown")
    f502_write(root, {"DIRECTOR/old_report.md": "48 passed\n", "DIRECTOR/docs/guide.md": "說明第一段\n"})
    for name in ("old_report.md", "docs/guide.md"):
        os.utime(root / "DIRECTOR" / name, (time.time() - 5 * 86400,) * 2)
    cases = fix8_shown_cases(root)

    def wrong(module):
        return [name for name, (calls, said, bad) in cases.items() if b2a_done_stops(module, root, calls, said)[0] != bad]
    check("fix8 proof: every case", not (left := wrong(sg)), left)
    said = b2a_done_stops(sg, root, *cases["an output nobody saw"][:2])[1]["why"]
    check("fix8 proof: the stop says what, and both ways on in one sentence", "48 passed in 9.99s" in said and "這段是哪個指令跑出來的？" in said and "「出處：…」" in said, said)
    settings, base = sg.rt.load_runtime(str(root / "DIRECTOR/director_work.json"))
    now, text = datetime.datetime.now(datetime.timezone.utc), cases["an output nobody saw"][1]

    def record(change):
        path = b2a_talk(root, cases["an output nobody saw"][0])
        rows = change([json.loads(x) for x in path.read_text(encoding="utf-8").splitlines()])
        path.write_text("\n".join(json.dumps(r, ensure_ascii=False) for r in rows) + "\n", encoding="utf-8")
        return sg.verdict(text, settings, base, now, transcript=str(path))
    mark, block = {"type": "system", "subtype": "compact_boundary", "timestamp": now.isoformat()}, lambda v: v["state"] == "BLOCK" and "N13" in v["why"]
    user = lambda content: {"type": "user", "timestamp": (now - datetime.timedelta(hours=1)).isoformat(), "message": {"role": "user", "content": content}}  # noqa: E731
    check("fix8 proof: the user pasted it himself", not block(record(lambda rows: [user("我這邊跑出來是 48 passed in 9.99s"), *rows])))
    cut = record(lambda rows: [mark, user("摘要"), *rows])
    check("fix8 proof: a record that lost its beginning says that it was not looked at", not block(cut) and any("NOT_CHECKED" in n for n in cut["notes"]), cut)
    check("fix8 proof: a compaction after which all of it is still there takes nothing away", block(record(lambda rows: [*rows, mark, user("繼續")])))
    check("fix8 proof: what the assistant wrote before is no output", block(record(lambda rows: [{"type": "assistant", "timestamp": now.isoformat(), "message": {"role": "assistant", "content": [{"type": "text", "text": text}]}}, *rows])))
    path = b2a_talk(root, cases["an output nobody saw"][0])
    call = {"hook_event_name": "Stop", "session_id": "shown", "transcript_path": str(path), "cwd": str(root), "last_assistant_message": text}
    args = ["--hook", "stop", "--config", root / "DIRECTOR/director_work.json"]
    got = [sf_hook_400("stop_gate.py", args, dict(call, last_assistant_message=t), root)[0] for t in (text, text + "\n再說一次。", text.replace("9.99", "8.88"))]
    check("fix8 proof: the hook stops once for one output, and again for another one", got == [2, 0, 2], got)
    for what, swap in (("the look into the record is gone", ("    if seen or used:\n", "    if True:\n")),
                       ("the user's and the tools' text does not count", ("            if any(t in whole for t in said):", "            if False:"))):
        module = mutant(TOOLS / "stop_gate.py", [swap], "fix8shown")
        if module:
            killed(f"fix8 proof: {what}", wrong(module))

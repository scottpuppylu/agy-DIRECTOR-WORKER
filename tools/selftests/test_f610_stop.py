"""6.1.0 KI-522, KI-515: the check at the end of a turn looks at facts and says nothing when there is nothing to say; a report is checked by itself."""
F610_SAY = {"zh": "這個設計可以。", "en": "This design is fine.", "ja": "この設計で大丈夫です。"}
F610_DONE = {"zh": "做完了，都改好了。", "en": "All done, everything is finished.", "ja": "完了しました。すべて直しました。", "es": "Listo, ya está terminado."}
F610_READ = [("Read", {"file_path": "app.py"}, "x", False), ("Bash", {"command": "git status && ls"}, "clean", False)]


def f610_project(tmp, name, todo=None, **gate):
    """A project in git whose last commit is older than the conversation; TODO None: no to-do file."""
    root = tmp / name
    f502_write(root, {"app.py": "def f():\n    return 1\n", ".gitignore": "talk*\n.dw_state/\nstate/\n", "DIRECTOR/n.md": "x\n", **({"DIRECTOR/RS.md": todo} if todo is not None else {}),
                      "DIRECTOR/director_work.json": json.dumps({"schema_version": 1, "runtime": {"stop_gate": {"todo_file": "RS.md", "wake_file": "RS.md", "state_dir": "state", **gate}}})})
    for args in (("init", "-q"), ("config", "user.name", "selftest"), ("config", "user.email", "selftest@example.invalid"), ("add", "-A"), ("commit", "-q", "-m", "all")):
        p520_git(root, *args)
    os.utime(root / ".git/logs/HEAD", (time.time() - 9000,) * 2)
    return root


def f610_talk(root, calls, name="talk.jsonl"):
    """A conversation that began 30 minutes ago: calls = [(tool, input, result, is it an error)]; a file a call `writes` gets the time of that call."""
    at = end = datetime.datetime.now(datetime.timezone.utc) - datetime.timedelta(minutes=30)
    rows = [{"type": "user", "timestamp": at.isoformat(), "message": {"role": "user", "content": "請做"}}]
    for n, (tool, given, result, failed) in enumerate(calls):
        start, end, given = at + datetime.timedelta(seconds=20 * n + 10), at + datetime.timedelta(seconds=20 * n + 15), dict(given)
        for path in given.pop("writes", []):
            f502_write(root, {path: "def f():\n    return 2\n"})
            os.utime(root / path, (start.timestamp() + 2,) * 2)
        rows += [{"type": "assistant", "timestamp": start.isoformat(), "cwd": str(root), "message": {"role": "assistant", "content": [{"type": "tool_use", "id": f"t{n}", "name": tool, "input": given}]}},
                 {"type": "user", "timestamp": end.isoformat(), "cwd": str(root), "message": {"role": "user", "content": [{"type": "tool_result", "tool_use_id": f"t{n}", "content": result, "is_error": failed}]}}]
    rows.append({"type": "assistant", "timestamp": end.isoformat(), "message": {"role": "assistant", "content": [{"type": "text", "text": "ok"}]}})
    (root / name).write_text("\n".join(json.dumps(r, ensure_ascii=False) for r in rows) + "\n", encoding="utf-8")
    return root / name


def f610_stop(root, calls, message, session="s", tools=None):
    """(exit, all it said) of the check at the end of a turn; CALLS None: the platform gives no conversation."""
    return f610_stop_again(root, f610_talk(root, calls) if calls is not None else "", message, session, tools)


def f610_stop_again(root, path, message, session="s", tools=None, **more):
    done = subprocess.run([sys.executable, "-I", "-X", "utf8", str((tools or TOOLS) / "stop_gate.py"), "--hook", "stop"], capture_output=True, encoding="utf-8", cwd=root, timeout=180,
                          input=json.dumps({"hook_event_name": "Stop", "session_id": session, "cwd": str(root), "transcript_path": str(path), "last_assistant_message": message, **more}))
    return done.returncode, done.stdout + done.stderr


def f610_edit(root):
    return ("Edit", {"file_path": str(root / "app.py"), "old_string": "return 1", "new_string": "return 2", "writes": ["app.py"]}, "ok", False)


def test_f610_572_a_file_in_use_is_not_empty(tmp):
    """KI-572: notices.json that is there and cannot be read now is read again; when it still cannot, nothing is written over it: taken for empty, every
    reminder that waited was gone. A write that Windows refuses because the old file is open is tried once more; the second time it is an error."""
    notices, common, state = load_tool_240("notices"), load_tool_240("_common"), tmp / "f610_572" / "DIRECTOR" / ".dw_state"
    real_read, real_put = pathlib.Path.read_text, os.replace
    box, left = state / "notices.json", {"read": 0, "put": 0}

    def read(self, *args, **more):
        if self.name == box.name and left["read"]:
            left["read"] -= 1
            raise PermissionError(13, "in use", str(self))
        return real_read(self, *args, **more)

    def put(old, new, **more):
        if left["put"]:
            left["put"] -= 1
            raise PermissionError(13, "in use", str(new))
        return real_put(old, new, **more)
    f502_write(state.parent, {"DIRECTOR_LOG.md": "# log\n"})
    notices.post(state, "one", "first"), notices.post(state, "two", "second")
    texts = lambda module=notices: sorted(row["text"] for row in module.read_box(state).values())  # noqa: E731
    acts = {"given": lambda module: module.given(state, "s", ["one"]), "post": lambda module: module.post(state, "three", "third"), "forget": lambda module: module.forget(state, "s")}
    pathlib.Path.read_text, os.replace = read, put
    try:
        for name, act in acts.items():
            was = box.read_bytes()
            left["read"] = 9
            act(notices)
            left["read"] = 0
            check(f"f610 572 {name}: never readable: what waits stays as it was", box.read_bytes() == was, texts())
            left["read"] = 1
            act(notices)
            check(f"f610 572 {name}: readable the second time: done, and all is there", {"first", "second"} <= set(texts()) and box.read_bytes() != was, texts())
        left["read"] = 9
        check("f610 572 who only looks gets nothing this time, and no error", notices.take(state, "t") == [])
        left.update(read=0, put=1)
        common.write_json_atomic(state / "x.json", {"a": 1})
        left["put"] = 9
        try:
            common.write_json_atomic(state / "x.json", {"a": 2})
            check("f610 572 a file that stays in use is an error", False)
        except PermissionError:
            check("f610 572 a file that stays in use is an error, the old one is whole and nothing is left over", json.loads(real_read(state / "x.json", encoding="utf-8")) == {"a": 1} and not list(state.glob(".dw-*")))
        left["put"] = 0
        module = mutant(TOOLS / "notices.py", [("            if last and change:\n                raise\n", "")], "f610_572_empty")
        left["read"] = 9
        module.post(state, "four", "fourth")
        left["read"] = 0
        killed("f610 572 not read is not empty", texts() == ["fourth"])
    finally:
        pathlib.Path.read_text, os.replace = real_read, real_put


def test_f610_555_a_stop_is_no_bookkeeping(tmp):
    """KI-555: a missing section is written by the program; a missing file or an item nobody was given is said once in the next round. Work somebody was given
    and work that was not checked still stop, and the last message has to answer the user, not to tell of the list."""
    root, ran, notices = f610_project(tmp, "talk_only"), ("Bash", {"command": "python -m pytest -q"}, "3 passed", False), load_tool_240("notices")
    later = lambda top, session="s": "\n".join(notices.take(notices.home(top), session, 9))  # noqa: E731
    for lang, say in F610_SAY.items():
        for n, calls in enumerate(([], F610_READ)):
            code, out = f610_stop(root, calls, say, f"{lang}{n}")
            check(f"f610 522 only talk ({lang}, {len(calls)} calls): 0 characters", (code, out, later(root, f"{lang}{n}")) == (0, "", ""), f"{code} {out!r}")
    for name in ("first", "again"):
        code, out = f610_stop(root, [f610_edit(root), ran], f"x {name}", "w")
        check(f"f610 555 no file, work done ({name}): goes, said once later", (code, out) == (0, "") and ("TODO_UNKNOWN" in later(root, "w")) == (name == "first"), f"{code} {out}")
    for name, end in (("lf", "\n"), ("crlf", "\r\n")):
        top = f610_project(tmp, f"bare_{name}", "x\n")
        path, was = top / "DIRECTOR/RS.md", f"# 進度{end}NEXT_STEP: 存檔和讀檔{end}最後一行".encode("utf-8")
        path.write_bytes(was)
        code, out = f610_stop(top, [f610_edit(top), ran], "答案是 B", "s")
        said = later(top)
        check(f"f610 555 no section ({name}): goes, and it is written behind what was there", (code, out) == (0, "")
              and path.read_bytes() == was + f"{end}{end}## TODO{end}- [ ] 存檔和讀檔{end}".encode("utf-8"), f"{code} {out} {path.read_bytes()}")
        check(f"f610 555 no section ({name}): said in the next round, once", "程式在最後補上了" in said and f610_stop(top, F610_READ, "x")[0] == 0 and "補上了" not in later(top), said)
    for n, (name, head, items) in enumerate((("both", "DOING: 首頁的搜尋\nNEXT_STEP: 存檔和讀檔\n", ["首頁的搜尋", "存檔和讀檔"]), ("the other way round", "NEXT_STEP: 存檔和讀檔\n- **DOING**：首頁的搜尋\n", ["首頁的搜尋", "存檔和讀檔"]),
                                             ("the same thing", "DOING: 存檔\nNEXT_STEP: 存檔\n", ["存檔"]), ("DOING alone", "DOING: 首頁的搜尋\nNEXT_STEP:\n別的事\n", ["首頁的搜尋"]), ("not filled in", "DOING: <正在做什麼>\nNEXT_STEP: NONE\n", []))):
        top = f610_project(tmp, f"named_{n}", head)
        code, out = f610_stop(top, [f610_edit(top), ran], "答案是 B", "s")
        text, said = (top / "DIRECTOR/RS.md").read_text(encoding="utf-8"), later(top)
        check(f"f610 555 what is being done and what is next ({name})", (code, out) == (0, "") and text == head + "\n## TODO\n" + "".join(f"- [ ] {x}\n" for x in items) and all(x in said for x in items), f"{code} {out} {text!r} {said}")
    top = f610_project(tmp, "named_kill", "DOING: 首頁的搜尋\nNEXT_STEP: 存檔和讀檔\n")
    module = mutant(TOOLS / "stop_gate.py", [('found.get("DOING"), ', "")], "f610_555_doing")
    if module is not None:
        module.add_todo(*load_tool_240("_runtime").load_runtime(str(top / "DIRECTOR/director_work.json")))
    killed("f610 555 what is being done is left out", module is None or "- [ ] 首頁的搜尋" not in (top / "DIRECTOR/RS.md").read_text(encoding="utf-8"))
    for name, text in (("a list under another heading", "# x\n## 之後\n- [ ] a\n"), ("one with it", "## TODO 待辦\n- a\n")):
        top = f610_project(tmp, "own_" + name[-2:], text)
        check(f"f610 555 {name}: not touched", f610_stop(top, F610_READ, "x")[0] == 0 and (top / "DIRECTOR/RS.md").read_text(encoding="utf-8") == text)
    top = f610_project(tmp, "given", "## TODO\n- [ ] 地圖\n- [ ] 音效 owner=WO-2\n")
    check("f610 555 items nobody was given: goes, listed later", f610_stop(top, F610_READ, "x") == (0, "") and "2 件還沒做完的沒寫負責人或期限：地圖" in later(top))
    for n, (name, item) in enumerate((("no time to look again", "卡住：等圖示"), ("a time to come", "BLOCKED 等圖示 UNBLOCK_AT: 2099-01-01"))):
        f502_write(top, {"DIRECTOR/RS.md": f"## TODO\n- [ ] 存檔 owner=WO-2 due=2099-12-30 {item}\n"})
        code, said = f610_stop(top, F610_READ, "第一關可以玩", f"k{n}")[0], later(top, f"k{n}")
        check(f"f610 stuck ({name}): goes, the agent hears of it in the next round, once", code == 0 and "1 件卡住：存檔" in said and "還差什麼" in said and
              f610_stop(top, F610_READ, "好", f"k{n}")[0] == 0 and "卡住" not in later(top, f"k{n}"), said)
    save, icon, bare = "- [ ] 存檔 owner=WO-2 due=2099-12-30 卡住：等圖示\n", "- [ ] 選單 owner=WO-3 due=2099-12-30 卡住：等字型\n", "- [ ] 地圖\n"
    for name, rounds in (("the list changes elsewhere", ((save, "存檔"), (save, ""), (save + bare, ""), (save + bare + "- [ ] 音效\n", ""), (save, ""))),
                         ("the item changes", ((save, "存檔"), (save.replace("等圖示", "等音樂"), "等音樂"), (save.replace("等圖示", "等音樂"), ""))),
                         ("done with, then stuck again", ((save, "存檔"), (save.replace("[ ]", "[x]"), ""), (save, "存檔"), (save, ""))),
                         ("another one gets stuck, the first is solved", ((save, "存檔"), (save + icon, "選單"), (icon, ""))),
                         ("a round that stops in between", ((save, "存檔"), (save + "- [ ] 音效 owner=WO-2 due=2020-01-01\n", None), (save, ""))),
                         ("a round that asks him in between", ((save, "存檔"), (save, "BLOCKED_ON_PO"), (save, ""))),
                         ("more than three", (("".join(save.replace("存檔", x) for x in "甲乙丙丁"), "甲"), ("".join(save.replace("存檔", x) for x in "甲乙丙丁"), "丁"), ("".join(save.replace("存檔", x) for x in "甲乙丙丁"), "")))):
        got = []
        for n, (todo, want) in enumerate(rounds):
            f502_write(top, {"DIRECTOR/RS.md": "## TODO\n" + todo})
            code = f610_stop(top, F610_READ, f"第一關可以玩 {n}" if want != "BLOCKED_ON_PO" else "BLOCKED_ON_PO 存檔卡在圖示，請給圖", "o " + name)[0]
            told = [x for x in later(top, "o " + name).splitlines() if "件卡住" in x]
            got.append(code == 2 and not told if want is None else code == 0 and (not told if want in ("", "BLOCKED_ON_PO") else len(told) == 1 and want in told[0] and (want != "選單" or "存檔" not in told[0])))
        check(f"f610 stuck, said once: {name}", all(got), str(got))
    f610_stop(top, F610_READ, "BLOCKED_ON_PO 存檔卡在圖示，請給圖", "k9")
    check("f610 stuck: he was told in the last message", "件卡住" not in later(top, "k9"))
    f502_write(top, {"DIRECTOR/RS.md": "## TODO\n- [ ] 地圖 owner=WO-2 due=2020-01-01\n"})
    code, out = f610_stop(top, F610_READ, "第一關可以玩", "late")
    check("f610 late: stopped, named, and what is left has to be said", code == 2 and "地圖 owner=WO-2 due=2020-01-01" in out and "還差什麼" in out, out)
    f502_write(top, {"DIRECTOR/RS.md": "## TODO\n- [ ] 地圖\n- [ ] 音效 owner=WO-2 due=2026-12-30\n"})
    code, out = f610_stop(top, F610_READ, "先做 A 還是 B？", "d")
    check("f610 555 one somebody was given: stopped, and what the last message has to hold: the answer in short, what is missing, what he decides; not all of it again (KI-579)", code == 2 and "接著做：音效" in out and all(w in out for w in ("只看最後一則", "結論", "還差什麼", "要他決定的", "細節不重抄")), f"{code} {out}")
    code, out = f610_stop_again(top, top / "talk.jsonl", "補好了", "d", stop_hook_active=True)
    check("f610 555 the stop after it: short", code == 0 and "接著做" not in out and "N16 和上次說的一樣" in out and len(out) < 300, f"{code} {out}")
    f502_write(top, {"DIRECTOR/RS.md": "# x\n"})
    code, out = f610_stop(top, [f610_edit(top)], F610_DONE["zh"], "e")
    check("f610 555 not checked: stopped as before", code == 2 and "N13" in out and "只看最後一則" in out, f"{code} {out}")
    rt, bare = load_tool_240("_runtime"), "## TODO\n- [ ] 地圖\n"
    settings, base = rt.load_runtime(str(top / "DIRECTOR/director_work.json"))
    for name, swap, text in (("every item counts", ("[t for t in open_items if is_due(t)]", "open_items"), bare), ("a missing section stops", ("if legal is None and gap:", "if False:"), "# x\n")):
        f502_write(top, {"DIRECTOR/RS.md": text})
        module = mutant(TOOLS / "stop_gate.py", [swap], "f610_555_" + name.split()[1])
        killed("f610 555 " + name, module is None or module.closing("x", settings, base, rt.now_utc())["state"] == "BLOCK")


def test_f610_522_nothing_to_say_is_nothing(tmp):
    """KI-522: a stop with everything done prints nothing; what belongs to the person or is open still speaks."""
    root = f610_project(tmp, "quiet", "## TODO\n- [x] a\n")
    for lang, say in F610_SAY.items():
        check(f"f610 522 all done, only read ({lang}): 0 characters", f610_stop(root, F610_READ, say, lang) == (0, ""))
    shown = subprocess.run([sys.executable, "-I", "-X", "utf8", str(TOOLS / "stop_gate.py"), "check", "--config", str(root / "DIRECTOR/director_work.json"), "--message", "x"],
                           capture_output=True, encoding="utf-8")
    check("f610 522 asked by hand it answers", "STOP_GATE: PASS legal stop: all done" in shown.stdout, shown.stdout + shown.stderr)
    for lang, say in {**F610_SAY, "words": "The TEST REQUEST format, see DISPATCH; 派工 is a word here."}.items():
        code, out = f610_stop(root, F610_READ, say, "w" + lang)
        check(f"f610 515 words about handing out are no handing out ({lang})", (code, out) == (0, ""), out)
    code, out = f610_stop(root, [("SendMessage", {"to": "w", "message": "WO-1"}, "ok", False)], F610_SAY["ja"], "sent")
    check("f610 515 a call that hands out is seen in any language", code == 0 and "N2:" in out, out)
    po = "PO 說：改成紅色。"
    check("f610 515 a relayed word is no reminder by itself", f610_stop(root, F610_READ, po, "po") == (0, ""))
    strict = f610_project(tmp, "quiet_strict", "## TODO\n- [x] a\n", po_source_strict=True)
    check("f610 515 a project that asked for it is still stopped", f610_stop(strict, F610_READ, po)[0] == 2)


def test_f610_515_changed_and_not_checked_in_any_language(tmp):
    """KI-515: a changed file with nothing run or looked at since stops, whatever language the message is in; the words for done only cover what no fact can."""
    root = f610_project(tmp, "facts", "## TODO\n- [x] a\n")
    run_it = ("Bash", {"command": "python -m pytest -q"}, "3 passed", False)
    for lang, say in {**F610_DONE, "nothing said about it": "See above."}.items():
        code, out = f610_stop(root, [f610_edit(root)], say, "a" + lang)
        check(f"f610 515 changed, not checked ({lang}): stopped", code == 2 and "N13" in out, f"{code} {out}")
        check(f"f610 515 changed and run ({lang}): goes", f610_stop(root, [f610_edit(root), run_it], say, "b" + lang)[0] == 0)
    for lang in ("zh", "en"):
        for what, calls, say in (("no conversation", None, F610_DONE[lang]), ("output nobody printed", F610_READ, F610_DONE[lang] + "\n```\n27 passed in 3.1s\n```\n")):
            code, out = f610_stop(root, calls, say, lang + what[:6])
            again = f610_stop_again(root, root / "talk.jsonl" if calls else "", say, lang + what[:6])
            check(f"f610 515 {what} ({lang}): the model is asked to judge", code == 2 and "照原樣再停一次" in out and (calls is not None or "你自己判斷" in out), f"{code} {out}")
            check(f"f610 515 {what} ({lang}): the same message again goes", again[0] == 0, str(again))
    gate = load_tool_240("stop_gate")
    settings, base = load_tool_240("_runtime").load_runtime(str(root / "DIRECTOR/director_work.json"))
    talk = f610_talk(root, [f610_edit(root)])
    check("f610 515 the words are not asked where a fact answers", gate.unverified(F610_DONE["es"], settings, base, str(talk)) and gate.done_claim(F610_DONE["es"]) is None)


def test_f610_515_what_is_waited_for_can_be_pointed_at(tmp):
    """KI-515: waiting counts when it names an order, a run, a program, a file, an address or a time, in any language; a person or a bare word is asked about once."""
    soon = (datetime.datetime.now(datetime.timezone.utc) + datetime.timedelta(hours=5)).isoformat(timespec="minutes")
    wake = "".join(f"WAKE_AT: {soon} window={w}\n" for w in ("5h", "week"))
    root = f610_project(tmp, "waits", "## TODO\n")
    todo = lambda who: f502_write(root, {"DIRECTOR/RS.md": f"## TODO\n- [ ] item WAITING_ON: {who} CHECK_BY: {soon}\n{wake}"})  # noqa: E731
    for n, who in enumerate(("使用者", "the user", "PO", "老闆", "the client", "ユーザー", "el cliente", "render job")):
        todo(who)
        code, out = f610_stop(root, F610_READ, "x", f"v{n}")
        line = re.search(r"`(WAITING_ON: .*?)`", out)
        check(f"f610 515 waiting on {who}: stopped, with a line to copy", code == 2 and "接著做：item" in out and line is not None, f"{code} {out}")
        check(f"f610 515 waiting on {who}: once", f610_stop_again(root, root / "talk.jsonl", "x", f"v{n}")[0] == 0)
    check("f610 515 the line to copy counts", load_tool_240("stop_gate").waiting_state(line[1], datetime.datetime.now(datetime.timezone.utc)) == "waiting", line[1])
    for n, who in enumerate(("WO-7", "WO-7 的工人", "PID 5120", "out/run.log", "https://example.invalid/r", "14:30 の結果", "int-1223b", "report.md")):
        todo(who)
        code, out = f610_stop(root, F610_READ, "x", f"p{n}")
        check(f"f610 515 waiting on {who}: goes", code == 0, f"{code} {out}")
    module = mutant(TOOLS / "stop_gate.py", [('or not POINTED.search(hit["who"])', "")], "f610_any_wait")
    killed("f610 515 anything can be waited for", module is None or module.waiting_state(f"a WAITING_ON: 使用者 CHECK_BY: {soon}", datetime.datetime.now(datetime.timezone.utc)) == "waiting")


def test_f610_515_the_reminders_read_no_words(tmp):
    """KI-515: open items without a holder are one line whatever they are about; a time next to a reset is seen by its digits; a corrected line is a mark in brackets."""
    gate, rt = load_tool_240("stop_gate"), load_tool_240("_runtime")
    text = "## TODO\n- [ ] die Prüfung ist rot\n- [ ] 測試失敗 owner=WO-1 due=2026-12-30\n- [ ] export broke\n- [x] ok\n"
    found = [x for x in gate.resume_findings(_f610_file(tmp, text), 1 << 20) if x.startswith("NO_OWNER")]
    check("f610 515 one line for all that nobody holds", len(found) == 1 and "2 open item(s)" in found[0] and "Prüfung" in found[0] and "WO-1" not in found[0], str(found))
    reset = datetime.datetime(2026, 12, 30, 10, tzinfo=datetime.timezone.utc)
    rows = [("quota resets UNBLOCK_AT: 2026-12-30T09:00:00Z", "blocked"), ("anything UNBLOCK_AT: 2026-12-30T10:00:00+08:00", "blocked"), ("later UNBLOCK_AT: 2026-12-30T10:00:00Z", "blocked")]
    check("f610 515 only the digits of a reset are looked at", gate.early_items(rows, {"5h": reset}) == {"5h": ["anything UNBLOCK_AT: 2026-12-30T10:00:00+08:00"]}, str(gate.early_items(rows, {"5h": reset})))
    check("f610 515 a corrected line is marked, not described", [bool(gate.LOG_MEANT.search(x)) for x in ("（更正） a", "(補記) a", "更正了三個錯", "corrected the page")] == [True, True, False, False])
    items = [("a（併到別張單一起做）", "cancelled"), ("b (no longer sold)", "cancelled"), ("c 重複", "cancelled")]
    said, _ = gate.item_reminders(items, {}, rt.now_utc(), "")
    check("f610 515 a reason stands in brackets at the end, in any language", len(said) == 1 and "c 重複" in said[0] and "併到" not in said[0], str(said))


def _f610_file(tmp, text):
    path = tmp / "f610_resume.md"
    path.write_text(text, encoding="utf-8")
    return path


def f610_report_project(tmp, name):
    root = f610_project(tmp, name, "## TODO\n- [x] a\n")
    f502_write(root, {"DIRECTOR/orders/WO-1.md": "# WO-1 x\n\nREVISION: 1\n- SCOPE: app.py\n", "DIRECTOR/RESUME_STATE.md": "# R\n做到哪：x\n"})
    return root


def f610_written(root, name, text, session="s", how="Write", tools=None):
    """The report is written and the hook after the tool runs, as the platform does it."""
    f502_write(root, {name: text})
    given = {"file_path": str(root / name), "content": text} if how == "Write" else {"command": f"cat > {name} <<'E'\n{text}\nE"}
    done = subprocess.run([sys.executable, "-I", "-X", "utf8", str((tools or TOOLS) / "audit_log.py"), "append", "--log", str(root / ".dw_state/audit.jsonl")], capture_output=True, encoding="utf-8",
                          cwd=root, timeout=120, input=json.dumps({"hook_event_name": "PostToolUse", "session_id": session, "cwd": str(root), "tool_name": how, "tool_input": given, "tool_response": {}}))
    return done.stdout + done.stderr


def f610_records(root):
    return [json.loads(p.read_text(encoding="utf-8")) for p in sorted(root.rglob("hand_in/*.json"))]


def f610_dw(tools, *swaps):
    """A copy of the tools whose dw.py has these texts changed, and 900 seconds for a check in the background: no test asks how fast this computer is."""
    shutil.copytree(TOOLS, tools, ignore=shutil.ignore_patterns("__pycache__", "selftest*", "samples"))
    text = (tools / "dw.py").read_text(encoding="utf-8")
    for old, new in (("RUN_SECONDS, SETTLE, TRIES, KEEP_DAYS = 90, 2, 3, 3", "RUN_SECONDS, SETTLE, TRIES, KEEP_DAYS = 900, 0, 3, 3"), *swaps):
        check(f"f610 522 the text to change is there once: {old.strip()[:40]}", text.count(old) == 1, old)
        text = text.replace(old, new)
    (tools / "dw.py").write_text(text, encoding="utf-8")
    return tools


def f610_wait(root, seconds=120):
    end = time.time() + seconds
    while time.time() < end:
        rows = f610_records(root)
        if rows and all(r["state"] == "done" for r in rows):
            return rows
        time.sleep(0.5)
    return f610_records(root)


F610_REPORT = "# TASK REPORT WO-1\n\nORDER: WO-1.md REVISION 1\nRESULT: PASS\nDONE: x\n"


def test_f610_522_a_report_is_checked_by_itself(tmp):
    """KI-522: writing a report starts its check in the background; the next stop says what it found, once, and never takes it for a pass when it was not looked at."""
    root = f610_report_project(tmp, "hand_in")
    for name, text in (("notes.md", "# notes\nORDER: tea\n"), ("DIRECTOR/reports/plan.md", "ORDER: WO-1.md REVISION 1\n"), ("DIRECTOR/reports/other.md", "ORDER: WO-9.md\nRESULT: PASS\n")):
        f610_written(root, name, text)
    check("f610 522 a file that is no report of an order starts nothing", f610_records(root) == [], str(f610_records(root)))
    f502_write(root.parent, {"DIRECTOR/orders/WO-9.md": "# WO-9 of another project\n"})
    f610_written(root, "DIRECTOR/reports/other.md", "ORDER: WO-9.md\nRESULT: PASS\n")
    check("f610 522 the folder next to the project is not this project's", f610_records(root) == [] and not list((root.parent / "DIRECTOR").glob(".dw_state")), str(f610_records(root)))
    tools = f610_dw(tmp / "hand_in_tools", ("    time.sleep(SETTLE)\n", "    for _ in range(6000):\n        if (HERE / 'go').exists():\n            break\n        time.sleep(0.05)\n"
                                              "    else:\n        (HERE / 'nobody').touch()\n        os._exit(3)\n"))  # the check begins when this test says so
    f610_written(root, "DIRECTOR/reports/WO-1.md", F610_REPORT, tools=tools)
    rows = f610_records(root)
    check("f610 522 the check of a report starts, and nobody waits for it", len(rows) == 1 and rows[0]["state"] == "running" and not (tools / "nobody").exists(), str(rows))
    code, out = f610_stop(root, F610_READ, "x", tools=tools)
    check("f610 522 still running is said, not waited for, and is no pass", code == 0 and "還不算通過" in out and "H-522" in out, out)
    (tools / "go").touch()
    rows = f610_wait(root, 900)
    check("f610 522 it ended and found what is missing", rows and rows[0]["state"] == "done" and rows[0]["code"] == 1 and any("報告對工單" in x for x in rows[0]["todo"]), str(rows)[:900])
    check("f610 522 what belongs to the whole project is not in it", "worktree" not in str(rows) and "check_inventory" not in str(rows))
    code, out = f610_stop_again(root, root / "talk.jsonl", "y")
    check("f610 522 the next stop says what it found", code == 0 and "項要處理" in out and "報告對工單" in out, out)
    check("f610 522 once", f610_stop_again(root, root / "talk.jsonl", "z") == (0, ""))
    check("f610 522 another conversation is not told", f610_stop(root, F610_READ, "x", "other") == (0, ""))
    f502_write(root, {"DIRECTOR/reports/WO-1.md": F610_REPORT + "more\n"})
    code, out = f610_stop_again(root, root / "talk.jsonl", "w", tools=tools)
    check("f610 522 an old result is not used for a new version", "還沒查到現在這一版" in out and "不算通過" in out, out)
    f610_wait(root, 900)


def test_f610_522_what_the_result_is_worth(tmp):
    """KI-522: only the result of this very report, order and commit counts; a clean one says nothing; one that was not finished says so."""
    dw, root = load_tool_240("dw"), f610_report_project(tmp, "worth")
    f502_write(root, {"DIRECTOR/reports/WO-1.md": F610_REPORT})
    state, report, order = root / ".dw_state", root / "DIRECTOR/reports/WO-1.md", root / "DIRECTOR/orders/WO-1.md"
    record = state / "hand_in/a.json"

    def told(number, **row):
        f502_write(root, {".dw_state/hand_in/a.json": json.dumps({"run": "r", "state": "done", "code": 0, "report": str(report), "order": str(order), "repo": str(root), "session": f"t{number}",
                                                                 "version": dw.version_of(report, order), "tries": 9, "ends": time.time() + 60, "todo": [], "failed": [], **row})})
        return "\n".join(dw.hand_in_lines(state, f"t{number}"))
    dw.start, real = (lambda *a, **k: False), dw.start
    check("f610 522 checked and clean: nothing", told(1) == "")
    check("f610 522 what is to do is said", "1 項要處理：a：b" in told(2, code=1, todo=["a：b"]))
    check("f610 522 not one check ran: no pass", "沒查成，不算通過：證據" in told(3, code=2, failed=["證據（x）"]))
    check("f610 522 running: no pass", "還不算通過" in told(4, state="running"))
    check("f610 522 it was cut off: no pass", "沒查完，不算通過" in told(5, state="running", ends=1))
    old = dw.version_of(report, order)
    for n, change in enumerate((lambda: f502_write(root, {"DIRECTOR/reports/WO-1.md": F610_REPORT + "x"}), lambda: f502_write(root, {"DIRECTOR/orders/WO-1.md": "# WO-1 y\n"}),
                                lambda: p520_git(root, "commit", "-q", "--allow-empty", "-m", "n"))):
        change()
        check(f"f610 522 the {('report', 'order', 'commit')[n]} changed: the old result is none", "不算通過" in told(10 + n, version=old))
        old = dw.version_of(report, order)
    module = mutant(TOOLS / "dw.py", [('same = version == row.get("version")', "same = True")], "f610_any_version")
    if module is not None:
        told(20, version=["x"])
        module.start = lambda *a, **k: False
        killed("f610 522 a result of another version counts", module.hand_in_lines(state, "t20") == [])
    module = mutant(TOOLS / "dw.py", [('if row.get("code") == 0:', "if True:")], "f610_all_clean")
    if module is not None:
        told(21, code=2, failed=["x"])
        killed("f610 522 what was not checked is a pass", module.hand_in_lines(state, "t21") == [])
    dw.start = real
    record.unlink()


def test_f610_522_the_background_check_ends(tmp):
    """KI-522: the check in the background has a time limit and leaves no program behind, also what a tool of it started."""
    root, line = f610_report_project(tmp, "ends"), "        out, err = work.process.communicate(timeout=seconds)\n"
    tools = f610_dw(tmp / "ends_tools", (line, "        while work.process.poll() is None and not (HERE / 'pids.txt').exists():\n            time.sleep(0.05)\n"  # the time is over when
                                               + line.replace("seconds", "1")))  # the slow tool has started its program, not before
    slow = "import pathlib, subprocess, sys, time\nchild = subprocess.Popen([sys.executable, '-c', 'import time; time.sleep(900)'])\nhere = pathlib.Path(__file__).with_name('pids.tmp')\nhere.write_text(f'{child.pid} {time.time()}')\nhere.replace(here.with_suffix('.txt'))\ntime.sleep(900)\n"
    (tools / "scope_check.py").write_text(slow, encoding="utf-8")
    f610_written(root, "DIRECTOR/reports/WO-1.md", F610_REPORT, how="Bash", tools=tools)
    rows = f610_records(root)
    check("f610 522 a report written by a command is seen too", len(rows) == 1, str(rows))
    rows = f610_wait(root, 900)
    pid, began = (tools / "pids.txt").read_text().split() if (tools / "pids.txt").is_file() else (0, 0)
    left, until = True, time.time() + 300  # it would sleep 900 s; a busy PC needs a moment to end it
    while left and time.time() < until:
        time.sleep(0.5)
        left = _f610_alive(int(pid), float(began))
    check("f610 522 the slow tool is named as not looked at", rows and rows[0].get("state") == "done" and any("超過" in x for x in rows[0]["failed"]), str(rows)[:600])
    check("f610 522 what it had started is gone", int(pid) > 0 and not left, f"{pid} started {began}")


def _f610_alive(pid, began=None):
    """Does it run? BEGAN: when it had started; Windows soon gives the number of an ended program to another one, that one started later."""
    if began:
        start = load_tool_240("_runtime").process_created(pid)
        if start is not None and start > began + 1:
            return False
    if os.name == "nt":
        return f'"{pid}"' in subprocess.run(["tasklist", "/FI", f"PID eq {pid}", "/FO", "CSV", "/NH"], capture_output=True, encoding="utf-8", errors="replace").stdout
    try:
        os.kill(pid, 0)
    except OSError:
        return False
    state = pathlib.Path(f"/proc/{pid}/stat")
    return not (state.is_file() and state.read_text().rsplit(")", 1)[1].split()[0] == "Z")


def test_f610_522_a_failed_check_is_one_line(tmp):
    """What a tool printed inside a failed check is no failed check of its own; an older suite that lists them with "- " is still read."""
    ra = load_tool_240("regress_all")
    now = "[1/1] FAIL test_a 1/2\n    x-1: listed: LOCK a\n- LOCK a\n- PROC 5\nFAIL x-1: listed: LOCK a\n- LOCK a\n- PROC 5\nselftest: 1/2 passed"
    check("f610 522 lines of a tool inside a failed check are not checks", ra.failed_checks(now) == ["x-1: listed: LOCK a"], ra.failed_checks(now))
    check("f610 522 a suite that lists its failed checks with a dash is read", ra.failed_checks("checks 1/2\n  - b was not blocked\n") == ["b was not blocked"])
    check("f610 522 nothing failed, nothing found", ra.failed_checks("selftest: 2/2 passed") == [])
    broken = mutant(TOOLS / "regress_all.py", [('for mark in ("FAIL ", "- "):', 'for mark in ("- ", "FAIL "):')], "f610fail")
    if broken:
        killed("f610 522 the lines of a tool are taken for checks", broken.failed_checks(now) != ["x-1: listed: LOCK a"])


# 6.1.0 KI-621, KI-624, KI-625, KI-626, KI-628: what a check decided is said, whatever happens to its notes. The files here really cannot be written or read.
S610_TODO = "PROGRESS: a\nDOING: b\nNEXT_STEP: c\nCOMMS: d\n\n## TODO\n- [ ] write the file owner=me due=2026-01-02\n"


@contextlib.contextmanager
def s610_stuck(*paths):
    """PATHS cannot be written: a folder stands where the file is to go, as good for an administrator as for anybody, on Windows and Linux."""
    kept = []
    try:
        for path in paths:
            old = path.read_bytes() if path.is_file() else None
            if old is not None:
                path.unlink()
            path.mkdir(parents=True)
            kept.append((path, old))
        yield
    finally:
        for path, old in kept:
            path.rmdir()
            if old is not None:
                path.write_bytes(old)


@contextlib.contextmanager
def s610_read_only(path):
    """PATH can be read and not replaced: read-only on Windows, in a folder without the right to write elsewhere (None: this user may do it all the same)."""
    os.chmod(path, 0o444)
    folder = path.parent.stat().st_mode
    if os.name != "nt":
        os.chmod(path.parent, 0o555)
    try:
        yield os.name == "nt" or os.geteuid() != 0
    finally:
        os.chmod(path.parent, folder)
        os.chmod(path, 0o644)


def s610_run(tool, call, root, *args, tools=None):
    done = subprocess.run([sys.executable, "-I", "-X", "utf8", str((tools or TOOLS) / tool), *args], input=json.dumps(call), capture_output=True, encoding="utf-8", cwd=root, timeout=180)
    return done.returncode, done.stdout + done.stderr


def s610_stops(root, most, **more):
    """How many times in a row a turn with the same open work is held before it may end; MOST: never within so many."""
    for n in range(most):
        given = {k: v(n) if callable(v) else v for k, v in more.items()}
        code, said = f610_stop_again(root, "", given.pop("message", "x"), **given)
        if code != 2:
            return n, said
    return most, said


def test_610_621_a_stop_is_held_without_its_record(tmp):
    """KI-621: the record of a stop cannot be written: the turn is held all the same and the file is named. It ends at the second stop where the host says
    that it was held before; a host that says nothing is not held for ever."""
    root = f610_project(tmp, "s610_621", S610_TODO)
    record = root / "DIRECTOR/state/stop_gate-s.json"
    code, said = f610_stop_again(root, "", "x", stop_hook_active=False)
    check("s610 621 the record can be written: held, no word about it", code == 2 and "N16" in said and "NOT_KEPT" not in said and record.is_file(), said)
    with s610_read_only(record) as real:
        code, said = f610_stop_again(root, "", "another", stop_hook_active=False)
        check("s610 621 a read-only record: held, and the file is named", not real or code == 2 and "BLOCK N16" in said and "NOT_KEPT" in said and record.name in said, (code, said))
    counts = {"host": lambda n: n > 0, "never": False}
    with s610_stuck(record):
        code, said = f610_stop_again(root, "", "x", stop_hook_active=False)
        check("s610 621 no place for the record: held, and the file is named", code == 2 and "BLOCK N16" in said and "NOT_KEPT" in said and record.name in said, (code, said))
        held, said = s610_stops(root, 6, stop_hook_active=counts["host"])
        check("s610 621 the host says it was held: the second stop ends the turn", held == 1 and "already blocked once" in said, (held, said))
        held, said = s610_stops(root, 6)
        check("s610 621 nobody can count: it is said and not held", held == 0 and "STOP_GATE: BLOCK" not in said and "N16" in said and record.name in said, (held, said))
    held, said = s610_stops(root, 9, session="new", message=lambda n: f"new words {n}")
    check("s610 621 a host that says nothing, the record in order: three times at most", held == 3, (held, said))
    f502_write(root, {"DIRECTOR/RS.md": S610_TODO.replace("- [ ]", "- [x]")})
    f502_write(root, {"DIRECTOR/state/stop_gate-s.json": json.dumps({"consecutive": 2})})
    with s610_read_only(record) as real:
        code, said = f610_stop_again(root, "", "x")
        check("s610 621 a turn that may end ends, and says what was not kept", not real or code == 0 and "NOT_KEPT" in said and "Traceback" not in said, (code, said))


def test_610_624_one_bad_character_is_one_bad_line(tmp):
    """KI-624: a byte that is no UTF-8 in the to-do file, the wake file or the order log took the whole check at the end of a turn with it."""
    gate = {"wake_file": "WAKE.md", "dispatch_log": "LOG.md"}
    root = f610_project(tmp, "s610_624", S610_TODO, **gate)
    director = root / "DIRECTOR"
    for name, before in (("RS.md", S610_TODO), ("WAKE.md", ""), ("LOG.md", "")):
        f502_write(root, {"DIRECTOR/RS.md": S610_TODO, "DIRECTOR/WAKE.md": "a\n", "DIRECTOR/LOG.md": "a\n"})
        (director / name).write_bytes(before.encode() + b"one\ntwo \x80\xff\n")
        line = before.count("\n") + 2
        code, said = f610_stop_again(root, "", "x", session=name, stop_hook_active=False)
        check(f"s610 624 {name}: held for the open work, the file and the line are named", code == 2 and "BLOCK N16" in said and f"{name} 第 {line} 行" in said, (code, said))
        held, said = s610_stops(root, 6, session=f"{name}2", stop_hook_active=lambda n: n > 0)
        check(f"s610 624 {name}: the second stop ends the turn", held == 1, (held, said))
        held, said = s610_stops(root, 9, session=f"{name}3", message=lambda n: f"words {n}")
        check(f"s610 624 {name}: a host that says nothing: three times at most", held == 3, (held, said))
    f502_write(root, {"DIRECTOR/WAKE.md": "a\n", "DIRECTOR/LOG.md": "a\n"})
    (director / "RS.md").write_bytes(S610_TODO.encode("utf-16"))
    code, said = f610_stop_again(root, "", "x", session="u16", stop_hook_active=False)
    check("s610 624 a to-do file in another encoding is not an empty list", code == 2 and "TODO_UNKNOWN" in said and "UTF-8" in said and "RS.md" in said, (code, said))
    f502_write(root, {"DIRECTOR/RS.md": S610_TODO.replace("- [ ]", "- [x]")})
    (director / "LOG.md").write_bytes(b"\xff\n")
    code, said = f610_stop_again(root, "", "x", session="done")
    check("s610 624 nothing open: the turn ends", code == 0 and "Traceback" not in said, (code, said))
    f502_write(root, {"DIRECTOR/RS.md": S610_TODO, "DIRECTOR/LOG.md": "a\n"})
    with s610_stuck(director / "LOG.md"):
        code, said = f610_stop_again(root, "", "x", session="dir", stop_hook_active=False)
        check("s610 624 an order log that cannot be opened: that part is named, the rest is checked", code == 2 and "BLOCK N16" in said and "NOT_CHECKED" in said and "派工紀錄" in said, (code, said))


def test_610_628_the_block_does_not_wait_for_reminders(tmp):
    """KI-628: a reminder that takes long stood before the block, and a host with a time limit saw no block. It comes at the next stop, and is not lost."""
    root = f610_project(tmp, "s610_628", S610_TODO)
    talk = f610_talk(root, [("Bash", {"command": "python serve.py", "description": "the demo server", "run_in_background": True}, "Command running in background with ID: b1", False)])
    slow = tmp / "s610_628_tools"
    shutil.copytree(TOOLS, slow, ignore=shutil.ignore_patterns("selftest*", "__pycache__", "samples"))
    with open(slow / "rule_hints.py", "a", encoding="utf-8") as out:
        out.write("\npathlib.Path(__file__).with_name('asked').touch()\n")
    call = {"hook_event_name": "Stop", "session_id": "slow", "cwd": str(root), "transcript_path": str(talk), "last_assistant_message": "x", "stop_hook_active": False}
    code, said = s610_run("stop_gate.py", call, root, "--hook", "stop", tools=slow)
    check("s610 628 the block is out and no reminder was asked for before it", code == 2 and "BLOCK N16" in said and not (slow / "asked").exists(), (code, said))
    text, line = (slow / "stop_gate.py").read_text(encoding="utf-8"), "hints = [] if held else asked_once("
    check("s610 628 the text the mutation changes is there", text.count(line) == 1)
    (slow / "stop_gate.py").write_text(text.replace(line, "hints = asked_once("), encoding="utf-8")
    s610_run("stop_gate.py", {**call, "session_id": "slow2"}, root, "--hook", "stop", tools=slow)
    killed("s610 628 the reminders stand before the block", (slow / "asked").exists())
    code, first = f610_stop_again(root, talk, "x", stop_hook_active=False)
    check("s610 628 held: the reminder is not in it", code == 2 and "the demo server" not in first, first)
    code, second = f610_stop_again(root, talk, "x", stop_hook_active=True)
    box = root / "DIRECTOR/.dw_state/notices.json"
    waits = box.read_text(encoding="utf-8") if box.is_file() else ""
    check("s610 628 the next stop says it, to the user and to the agent", code == 0 and "the demo server" in second and "the demo server" in waits, (second, waits))


def test_610_625_a_loop_is_stopped_without_its_record(tmp):
    """KI-625: the same call the fifth time, and the count cannot be written: it is stopped, and the file is named."""
    root = f610_project(tmp, "s610_625", S610_TODO)
    config = str(root / "DIRECTOR/director_work.json")
    call = {"hook_event_name": "PreToolUse", "session_id": "s", "cwd": str(root), "tool_name": "Bash", "tool_input": {"command": "python run.py --all"}}
    ask = lambda **more: s610_run("loop_guard.py", {**call, **more}, root, "hook", "--config", config)  # noqa: E731
    codes = [ask()[0] for _ in range(5)]
    record = next(root.rglob("loop_guard-s.json"))
    check("s610 625 the fifth time is stopped", codes == [0, 0, 0, 0, 2], codes)
    with s610_read_only(record) as real:
        code, said = ask()
        check("s610 625 the count cannot be written: stopped, and the file is named", not real or code == 2 and "LOOP_BLOCK" in said and "NOT_KEPT" in said and record.name in said, (code, said))
        code, said = ask(tool_input={"command": "python other.py"})
        check("s610 625 another call runs, and it is said that nothing was counted", not real or code == 0 and "NOT_KEPT" in said and "Traceback" not in said, (code, said))
    with s610_stuck(record):
        code, said = ask()
        check("s610 625 no place for the count: no crash, and it is said", code == 0 and "NOT_KEPT" in said and "Traceback" not in said, (code, said))


def test_610_626_a_question_nobody_can_note_is_asked(tmp):
    """KI-626: a tool nobody has read about is given back once with the question. Where that cannot be noted it ran without a word."""
    root = f610_project(tmp, "s610_626", S610_TODO)
    call = {"hook_event_name": "PreToolUse", "session_id": "s", "cwd": str(root), "tool_name": "mcp__shopx__runjob", "tool_input": {"to": "a"}, "tool_use_id": "t"}
    ask = lambda talk: s610_run("safe_hook_guard.py", {**call, "session_id": talk}, root, "--rules", str(TOOLS / "guard_rules.json"), "--mode", "block")  # noqa: E731
    code, said = ask("one")
    check("s610 626 the first time: the question", code == 2 and "mcp__shopx__runjob" in said and "照原樣再呼叫一次就會執行" in said, said)
    time.sleep(2.1)
    check("s610 626 the second time it runs", ask("one")[0] == 0)
    record = next(root.rglob("judgements.json"))
    spare = root / "DIRECTOR/.dw_state" / record.parent.name / record.name
    with s610_stuck(record, spare):
        for n in range(2):
            code, said = ask("two")
            check(f"s610 626 it cannot be noted ({n}): asked, the way to repair first, no promise that the next call runs", code == 2 and "mcp__shopx__runjob" in said and "照原樣再呼叫一次" not in said
                  and record.parent.name in said and 0 < said.find("唯讀") < said.find("使用者自己同意"), (code, said))
        code, said = s610_run("safe_hook_guard.py", {**call, "tool_name": "mcp__shopx__get_order"}, root, "--rules", str(TOOLS / "guard_rules.json"), "--mode", "block")
        check("s610 626 a tool that only looks runs", code == 0, (code, said))

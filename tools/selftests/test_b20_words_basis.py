"""6.0.0 KI-485: every place that stops says in RULES_REGISTRY.json what it goes by; words with no way out do not pass. KI-486: the one form of a reminder."""


def test_b20_words_every_stop_says_what_it_goes_by(tmp):
    """The registry of DW itself passes; a stop with no entry, words with no way out, words called a fact, and a new rule without its basis do not; a registry of
    an older project is left alone."""
    tool, source = load_tool_240("rules_registry"), json.loads((TOOLS / "RULES_REGISTRY.json").read_text(encoding="utf-8"))
    repo = TOOLS.parent
    purposes = {k for k in source["stops"] if ":" not in k} - {r["id"] for r in source["rules"]}

    def wrong(change):
        data = json.loads(json.dumps(source))
        change(data)
        path, label = _write_text(tmp / "RULES_REGISTRY.json", json.dumps(data, ensure_ascii=False)), "/".join(tool.BASE_FILE)
        tool.registry_files, tool._label = lambda repo: [path], lambda path, repo: label
        return [str(p) for p in tool.all_basis_problems(repo, [{**r, "_file": label} for r in data["rules"]], purposes)]

    def spoil(data):
        stops = data["stops"]
        stops.pop("N13")
        stops["LOOP"].pop("basis")
        stops["FB_MISSING"].pop("read_exit")
        stops["check_future_time:future"].update(read_exit="mark:沒有這個記號")
        stops["manual_step_scan:steps"].update(other_languages="same")
    check("b20 words the registry passes", (left := wrong(lambda d: None)) == [], left[:5])
    found = wrong(spoil)
    for what, code, key in (("a stop nobody entered", "RULE_NO_BASIS", "N13"), ("a stop with no basis", "RULE_NO_BASIS", "LOOP"), ("words and no way out", "RULE_WORDS_NO_EXIT", "FB_MISSING"),
                            ("a mark its code does not read is no way out", "RULE_WORDS_NO_EXIT", "check_future_time:future"), ("words cannot be the same in every language", "RULE_", "manual_step_scan:steps")):
        check(f"b20 words {what}", any(p.startswith(code) and re.search(rf"\b{key}\b", p) for p in found), found[:8])
    check("b20 words an older registry is left alone", (left := wrong(lambda d: (d.pop("stops"), d.update(rules=[r for r in d["rules"] if r.get("added", "") < "6"])))) == [], left[:5])
    words = {k: v for k, v in source["stops"].items() if v["basis"] == "words"}
    check("b20 words each check by words says what it does in another language", words and all(len(v["other_languages"]) > 6 and v["read_exit"] for v in words.values()))


def test_b20_words_the_form_of_a_reminder(tmp):
    """hints.ask: why now, the words themselves, one question, what then, how to pass it over; the words are not cut to nothing and never translated."""
    hints = load_tool_240("hints")
    text = hints.ask("剛改了計畫：", "倉庫を片付ける\n担当は未定", "要派出去嗎？", "要就開工單", "不用就不理", user=True)
    check("b20 words one line, in this order", text == "剛改了計畫：「倉庫を片付ける 担当は未定」。要派出去嗎？要就開工單（用使用者的語言寫）；不用就不理", text)
    long = "始まり" + "あ" * 400 + "終わり"
    line = hints.line_of("H-1", hints.ask("現在：", long, "問？", "做。", "不用。"))
    check("b20 words long words keep both ends, and the question is still there", "始まり" in line and "終わり" in line and "中間略" in line and line.endswith("不用。") and len(line) <= hints.ASK_LIMIT, line)
    check("b20 words another line is as short as before", len(hints.line_of("H-1", "x" * 500)) == hints.LINE_LIMIT)
    check("b20 words nothing to quote", hints.ask("現在", "", "問？", "做") == "現在：問？做", hints.ask("現在", "", "問？", "做"))
    # and it reaches the model: what only the user saw when a turn ended waits for the next hook, once, three lines at most
    root, notices = tmp / "b20 send", load_tool_240("notices")
    f502_write(root, {"DIRECTOR/DIRECTOR_LOG.md": "# log\n", "DIRECTOR/director_work.json": json.dumps({"language": {"user": "zh-TW", "check": "warn"}, "runtime": {"stop_gate": {"todo_file": "RS.md", "wake_file": "RS.md"}, "hints": {"off": ["H-559"]}}})})
    config, state = root / "DIRECTOR" / "director_work.json", notices.home(root)
    f502_write(root, {f"DIRECTOR/.dw_state/{notices.TICK}": ""})  # 6.2.0: the half-hour look runs in a program of its own; what it finds came into the box here at a moment of chance

    def hook(tool, args, **more):
        call = {"session_id": "s", "cwd": str(root), **more}
        done = subprocess.run([sys.executable, "-I", "-X", "utf8", str(TOOLS / tool), *args, "--config", str(config)], input=json.dumps(call).encode("utf-8"), capture_output=True, cwd=str(root))
        return (done.stdout + done.stderr).decode("utf-8", "replace")

    def stop(todo, message="BLOCKED_ON_PO: x", **more):
        f502_write(root, {"DIRECTOR/RS.md": "## TODO\n" + todo + "\nWAKE_AT: 2099-01-01T00:00:00Z window=5h\n"})
        return hook("stop_gate.py", ["--hook", "stop"], last_assistant_message=message, **more)
    late = "- [ ] 等廠商 BLOCKED UNBLOCK_AT: 2020-01-0{}T00:00:00Z"
    first, second = stop(late.format(1)), stop(late.format(1))
    check("b20 send a time that came: said once to the user", "TIME:" in first and "TIME:" not in second and "STOP_GATE: PASS" in second, first + second)
    got = "\n".join(notices.take(state, "s", 9))
    check("b20 send the model still gets it after a second stop, without the state that is for the user", "TIME:" in got and "legal stop" not in got, got)
    stop(late.format(1))
    check("b20 send given once", not any("TIME:" in text for text in notices.take(state, "s", 9)))
    check("b20 send the line was changed: said again", "TIME:" in stop(late.format(2)) and any("TIME:" in text for text in notices.take(state, "s", 9)))
    out = stop("- [ ] 做登入頁 owner=WO-1 due=2099-12-31", "讀完了", stop_hook_active=True)
    check("b20 send a stop that was let go waits for the model", "already blocked once" in out and any("N16" in text for text in notices.take(state, "s", 9)), out)
    stop("- [x] a", "ok")
    said = "The page is ready and every button works now, please open it and have a look at the new layout when you have time."
    out = hook("lang_check.py", ["--hook", "stop"], last_assistant_message=said)
    check("b20 send the language of the reply waits for the model", "systemMessage" in out and any("上一則回覆" in text for text in notices.take(state, "s", 9)), out)
    notices.post(state, "many", "\n".join(f"事 {n}" for n in range(6)), session="s")
    talk = _write_text(root / "talk.jsonl", json.dumps({"type": "assistant", "message": {"role": "assistant", "content": [{"type": "text", "text": "好了，頁面可以看了。"}]}}, ensure_ascii=False) + "\n")
    out = [line for line in hook("lang_check.py", ["--hook", "prompt"], prompt="好", transcript_path=str(talk)).splitlines() if line.strip()]
    check("b20 send three lines at most with a new message", len(out) == 3 and "另外 4 件" in out[2], out)


def test_b20_514_language_is_read_not_matched(tmp):
    """6.0.1 KI-514, the user's words: no lists of characters or words in the program, that is never finished. What language a reply has to be in the model
    reads; the program counts the script, says it in one line and stops nothing: not a reply, a report or an order, with --po and with an older setting too."""
    import contextlib
    root = tmp / "b20 514"
    old = {"language": {"user": "zh-Hant-TW", "label": "繁體中文（台灣用語）", "check": "po_error", "min_ratio": 0.6, "min_units": 20}}
    f502_write(root, {"director_work.json": json.dumps(old), "new.json": json.dumps({"language": {**old["language"], "check": "warn"}}), "off.json": json.dumps({"language": {**old["language"], "check": "off"}})})
    texts = {"taiwan": "那群人把床搬到山峰下，灶上的粽子和菜肴都還熱著，晒乾的豆子也收好了。他說這是祕密，也是秘訣，別太痴迷。\n" * 3,
             "simplified": "这个网页还没做完，请先看一下结果，然后告诉我们要不要继续改。\n" * 4,
             "other words": "請把視頻的質量調高，再用默認的算法跑一次，把信息發到服務器。\n" * 4,
             "mixed": "我把 login page 的 button 改成 blue，並且跑過 smoke test，結果 all green，可以 review 了，謝謝。\n" * 4,
             "english": "The page is ready and every button works now, please open it and have a look at the new layout when you have time.\n" * 4}
    for name, text in texts.items():
        f502_write(root, {f"{name}.md": text})

    def told(module, config, text):
        """What the program says about TEXT: (the status, the exit code, what each hook prints)."""
        settings, out = module.load_config(root / config)[0], []
        talk = p520_transcript(root / "talk.jsonl", ("user", "好了嗎"), ("assistant", text))
        for kind in ("stop", "prompt"):
            said = io.StringIO()
            with contextlib.redirect_stdout(said):
                code = module.hook(kind, settings, None, json.dumps({"last_assistant_message": text, "transcript_path": str(talk)}).encode())
            out.append((code, said.getvalue()))
        got = module.analyze(text, settings, po=True)
        return got["status"], got["exit"], out

    def wrong(module):
        """The cases that are not as they should be: only the English one gets a line, and nothing is ever stopped."""
        left = []
        for config in ("director_work.json", "new.json", "off.json"):
            for name, text in texts.items():
                try:
                    status, code, hooks = told(module, config, text)
                except Exception as error:  # noqa: BLE001 - a mutant that breaks is wrong too
                    left.append(f"{config} {name}: {type(error).__name__}")
                    continue
                want = "SKIP" if config == "off.json" else "WARN" if name == "english" else "OK"
                line = want == "WARN"
                if status != want or code or any(c for c, _ in hooks) or any("decision" in out or "block" in out for _, out in hooks) or [bool(out.strip()) for _, out in hooks] != [line, line]:
                    left.append(f"{config} {name}: {status} {code} {hooks}")
        return left
    tool = load_tool_240("lang_check")
    check("b20 514 Taiwan's own characters, simplified ones, other words, English words in between: nothing; all in English: one line; never a stop", not (left := wrong(tool)), str(left)[:900])
    for name in texts:
        code, out = run("lang_check.py", root / f"{name}.md", "--po", "--config", root / "director_work.json")
        check(f"b20 514 --po lets it go: {name}", code == 0 and "ERROR" not in out, out)
    check("b20 514 no list of characters or words is left", not [k for k in json.loads((TOOLS / "vocabulary.json").read_text(encoding="utf-8")) if "lang" in k]
          and not (TOOLS / "lang_vocab_gen.py").exists() and not hasattr(tool, "vocabulary"))
    check("b20 514 the language of the user is still brought along", tool.load_config(root / "director_work.json") == ({**tool.load_config(root / "new.json")[0], "check": "po_error"}, []))
    stop = '    print(remind if kind == "prompt" else json.dumps({"systemMessage": remind}, ensure_ascii=False))'
    for name, swap in {"a stop again": (stop, stop.replace('{"systemMessage": remind}', '{"decision": "block", "reason": remind}')),
                       "a list again": ("    lines = notes + [f\"~ WARN {kind} {detail}\"", "    found += [(\"LANG_WORDS\", w) for w in \"群這\" if w in text]\n    lines = notes + [f\"~ WARN {kind} {detail}\""),
                       "an exit code again": ('"drift": bool(found), "exit": 0,', '"drift": bool(found), "exit": int(po and bool(found)),'),
                       "many English words again": ("LINE_SHARE = 0.15", "LINE_SHARE = 9"),
                       "no line at all": ("    if ratio < min_ratio or (start", "    if False and (start")}.items():
        module = mutant(TOOLS / "lang_check.py", [swap], "b20_514")
        if module:
            killed(f"b20 514 {name}", wrong(module))


def test_b20_words_the_user_is_shown_whole(tmp):
    """What the user said is shown long enough to be understood, in his own words."""
    heard, at = load_tool_240("heard"), datetime.datetime(2026, 12, 23, tzinfo=datetime.timezone.utc)
    check("b20 words 160 letters of a message", heard.LETTERS >= 160 and heard.LETTERS * heard.SHOWN + 450 <= load_tool_240("notices").MOST, heard.LETTERS)
    line = heard.text_of([{"id": "m1", "at": at, "text": "文字が小さすぎて読めない"}], at)
    check("b20 words his words, the question, his language", "文字が小さすぎて読めない" in line and "有新要求嗎" in line and "用他的語言" in line, line)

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
        stops["PO"].pop("basis")
        stops["BLIND_TEXT"].pop("read_exit")
        stops["gate_check:order_words"].update(read_exit="mark:沒有這個記號")
        stops["completion:score"].update(other_languages="same")
    check("b20 words the registry passes", (left := wrong(lambda d: None)) == [], left[:5])
    found = wrong(spoil)
    for what, code, key in (("a stop nobody entered", "RULE_NO_BASIS", "N13"), ("a stop with no basis", "RULE_NO_BASIS", "PO"), ("words and no way out", "RULE_WORDS_NO_EXIT", "BLIND_TEXT"),
                            ("a mark its code does not read is no way out", "RULE_WORDS_NO_EXIT", "gate_check:order_words"), ("words cannot be the same in every language", "RULE_", "completion:score")):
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


def test_b20_words_the_user_is_shown_whole(tmp):
    """What the user said is shown long enough to be understood, in his own words."""
    heard, at = load_tool_240("heard"), datetime.datetime(2026, 12, 23, tzinfo=datetime.timezone.utc)
    check("b20 words 160 letters of a message", heard.LETTERS >= 160 and heard.LETTERS * heard.SHOWN + 450 <= load_tool_240("notices").MOST, heard.LETTERS)
    line = heard.text_of([{"id": "m1", "at": at, "text": "文字が小さすぎて読めない"}], at)
    check("b20 words his words, the question, his language", "文字が小さすぎて読めない" in line and "有新要求嗎" in line and "用他的語言" in line, line)

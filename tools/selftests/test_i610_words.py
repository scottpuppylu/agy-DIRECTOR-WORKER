"""6.1.0 KI-511: every sentence the user said has a place when work is handed in. Loaded by tools/selftest.py."""

I610_ROW = "| R-1 | {} | 看得到 | 未生效 | | 甲 | 2099-01-01 |\n"


def i610_talk(tmp, name, said, rows=""):
    root = p520_project(tmp / name, {"DIRECTOR/REQUESTS.md": P520_REQ + rows, "DIRECTOR/director_work.json": "{}"})
    talk = tmp / f"{name}.jsonl"
    talk.write_text(said, encoding="utf-8")
    return root, root / "DIRECTOR", talk


def test_i610_511_each_sentence_has_a_place(tmp):
    """6.1.0 KI-511: three things asked in one message, one row written: the other two are listed when work is handed in, in his words, until the model
    says where each is written or that it is no request. Whether it said so and whether the row is there is all that is looked at."""
    said = (p520_said("很久以前說的一句話", -60 * 24 * 2, "user-old") + p520_said("登入頁的按鈕要放大一點，匯出的檔名要有日期。好，選單收起來要記得", -50, "user-0001")
            + p520_said("[Request interrupted by user]", -45, "user-stop") + p520_said("這是別的對話傳來的一句", -44, "peer-1", origin={"kind": "peer"})
            + p520_said("看一下<pasted_content>第一行。第二行。\n第三行</pasted_content>", -40, "user-0002"))
    root, director, talk = i610_talk(tmp, "i610w", said, I610_ROW.format("「登入頁的按鈕要放大一點」"))
    table, state = director / "REQUESTS.md", {"sessions": {"s1": {"transcript": str(talk)}}, "seen": {}}

    def wrong(heard):
        bad = []
        shutil.rmtree(director / ".dw_state", ignore_errors=True)
        (director / "PO.md").unlink(missing_ok=True)
        table.write_text(P520_REQ + I610_ROW.format("「登入頁的按鈕要放大一點」"), encoding="utf-8")
        talk.write_text(said, encoding="utf-8")
        (director / ".dw_state").mkdir()
        heard.save_state(director, json.loads(json.dumps(state)))
        text = heard.not_placed(director)
        rows = [line.strip() for line in text.splitlines() if line.startswith("  ") and "寫下落" not in line]
        bad += [] if rows == ["2 匯出的檔名要有日期。", "3 好，選單收起來要記得", "1 看一下", f"2 （貼上的內容，{len('<pasted_content>第一行。第二行。') + len('第三行</pasted_content>') + 1} 字）"] else [f"listed: {rows}"]
        keys = re.findall(r"^\[(\w+)\]", text, re.M)
        if len(keys) != 2:
            return [*bad, f"two messages: {text}"]
        bad += [] if "還有 4 句" in heard.not_placed(director, brief=True) else ["the short line"]
        line, lost = heard.place(director, [f"{keys[0]} 2=R-7 9=R-1", "ffff 1=-", keys[1]])
        bad += [] if len(lost) == 4 and "PLACED 0" in line and "4 句" in heard.not_placed(director, brief=True) else [f"no such row, sentence or message: {lost} {line}"]
        table.write_text(table.read_text(encoding="utf-8") + I610_ROW.format("匯出").replace("R-1", "R-2"), encoding="utf-8")
        line, lost = heard.place(director, [f"{keys[0]} 2=R-2 3=r-1+R-2", f"[{keys[1]}] 1,2=-"])
        bad += [] if not lost and "每一句都有下落" in line and heard.not_placed(director) == heard.not_placed(director, brief=True) == "" else [f"all placed, no word: {lost} {line}"]
        table.write_text(P520_REQ + I610_ROW.format("「登入頁的按鈕要放大一點」"), encoding="utf-8")
        text = heard.not_placed(director)
        bad += [] if text.count("R-2 找不到了") == 2 and "看一下" not in text else [f"the row is gone: {text}"]
        (director / "PO.md").write_text("<!-- dw: po-message -->\n# 交件\n", encoding="utf-8")
        bad += [] if "檔名" in heard.not_placed(director) and "檔名" in heard.not_placed(director) else ["handed in, and what has no place is forgotten"]
        heard.place(director, [f"{keys[0]} 2,3=-"])
        heard.not_placed(director)
        kept = heard.load_state(director).get("placed") or {}
        bad += [] if not kept.get("marks") and heard.not_placed(director) == "" else [f"handed in and all placed: {kept}"]
        with talk.open("a", encoding="utf-8") as fh:
            fh.write(p520_said("字再大一點可以嗎", 1, "user-0003"))
        text = heard.not_placed(director)
        bad += [] if "字再大一點" in text and "1 句" in text else [f"only what is new: {text}"]
        return bad
    check("i610 each sentence has a place", not (left := wrong(load_tool_240("heard"))), left)
    for what, swap in {"the row it names is not looked for": (' and i not in known]\n            if at is None', ' and False]\n            if at is None'),
                       "a mark is taken for any row": ('            gone = [i for i in at.split("+") if i != "-" and i not in known]', "            gone = []"),
                       "a quote is no place": ("len(flat(text)) >= QUOTED and flat(text) in said", "False"),
                       "handing in forgets the rest": ("    done = [t for t in sent if not first or t < (parse(first) or t)]", "    done = sent"),
                       "no end to how far back": ('(parse(m["at"]) or start) >= start', "True"),
                       "what the host wrote": (' and not NO_WORDS.match(m["text"])})', "})"),
                       "a pasted text is cut up": ('for m in BLOCK.finditer(text):', "for m in ():"),
                       "one sentence stands for all": ('    return [" ".join(p.split()) for p in [*out, text[last:]] if flat(p)]', '    return [" ".join(text.split())]')}.items():
        module = mutant(TOOLS / "heard.py", [swap], "i610w")
        if module:
            killed(f"i610 {what}", wrong(module))


def test_i610_511_sentences(tmp):
    """6.1.0 KI-511: where a message is cut, in any language: at its marks, not inside a number, a time or a file name; no word is looked at."""
    heard = load_tool_240("heard")
    for text, want in (("版本 2.5 在 10:30 出，改 a.py 就好", ["版本 2.5 在 10:30 出，", "改 a.py 就好"]), ("Make it blue. Then ship it!", ["Make it blue.", "Then ship it!"]),
                       ("ボタンを大きく。色は青", ["ボタンを大きく。", "色は青"]), ("嗯，好，那就這樣做", ["嗯，好，那就這樣做"]), ("一行的字\n二行的字", ["一行的字", "二行的字"]), ("。。。", []), ("", [])):
        check(f"i610 cut {text[:12]!r}", heard.sentences(text) == want, heard.sentences(text))
    many = heard.sentences("這是一句話。" * 200)
    check("i610 a long text is one", len(many) == 1 and "200 句" in many[0], many)


def test_i610_511_handed_in_with_the_list(tmp):
    """6.1.0 KI-511: `handover` prints the draft, and apart from it (not in a file it is written to) the sentences with no place; the line it gives runs
    as printed; `left` says how many in one line; no word when none is left; a project with no conversation is told that it could not look."""
    root, director, talk = i610_talk(tmp, "i610h", p520_said("匯出的檔名要有日期", -30, "user-0001"), I610_ROW.format("選單"))
    env = {k: v for k, v in os.environ.items() if k not in ("CLAUDE_CODE_SESSION_ID", "DW_SESSION_ROLE")}

    def tool(*args):
        done = subprocess.run([sys.executable, "-I", "-X", "utf8", str(TOOLS / "request_ledger.py"), *args, "--director", str(director)], cwd=root, env=env, capture_output=True, timeout=180)
        return done.returncode, done.stdout.decode("utf-8", "replace"), done.stderr.decode("utf-8", "replace")
    code, out, err = tool("handover")
    check("i610 no conversation", code == 0 and "NOT_CHECKED WORDS" in err and "WORDS" not in out, (out, err))
    load_tool_240("heard").save_state(director, {"sessions": {"s1": {"transcript": str(talk)}}, "seen": {}})
    code, out, err = tool("handover")
    check("i610 the list is beside the draft", code == 0 and "匯出的檔名要有日期" in err and "WORDS" not in out and out.startswith("<!-- dw: po-message -->"), (out, err))
    code, out, _ = tool("left", "--order", "WO-1")
    check("i610 one line at the end of an order", code == 0 and "還有 1 句沒寫下落" in out and "檔名" not in out, out)
    line = err.split("寫下落：", 1)[1].split("（也可以")[0].replace("python ", f'"{sys.executable}" ', 1)
    done = subprocess.run(line, shell=True, cwd=root, env=env, capture_output=True, timeout=180)
    check("i610 the line runs as printed", done.returncode == 0 and "每一句都有下落" in done.stdout.decode("utf-8", "replace"), (line, done.stdout, done.stderr))
    code, out, err = tool("handover")
    check("i610 nothing left, no word", code == 0 and not err.strip() and "沒寫下落" not in tool("left", "--order", "WO-1")[1] and "不是要求" not in out, (out, err))
    ledger, heard = load_tool_240("request_ledger"), load_tool_240("heard")
    heard.place(director, [re.search(r"--mark \"(\w+)", line)[1] + " 1=-"])
    code, out, err = tool("handover")
    part = out.split("## 我當成不是要求的話", 1)
    check("i610 what was put aside is shown to him", code == 0 and not err.strip() and len(part) == 2 and "「匯出的檔名要有日期」" in part[1] and len(part[1].strip().splitlines()) == 1, (out, err))
    check("i610 and is no part of what is not done", not any("不是要求" in p for p in ledger.handover_problems(out)) and ledger.handover_problems(out) == ledger.handover_problems(part[0]), ledger.handover_problems(out))
    long = heard.aside_part([f"「第 {n} 句話說得不短，要佔一點位子」（7f3a {n}）" for n in range(200)])
    check("i610 that line has a limit and counts the rest", len(long) < heard.ASIDE + 120 and re.search(r"，還有 \d+ 句\n$", long) and "這 200 句" in long, len(long))
    module = mutant(TOOLS / "heard.py", [('.get(str(n)) == "-"]', '.get(str(n)) == "?"]')], "i610aside")
    if module:
        killed("i610 put aside without a word", ["none"] if not module.at_handover(director)[0] else [])
    code, out, _ = tool("placed", "--mark", "zzzz 1=-")
    check("i610 a wrong one is said", code == 1 and "NOT_PLACED" in out, out)

    def from_when(heard):
        shutil.rmtree(director / ".dw_state", ignore_errors=True)
        (director / ".dw_state").mkdir()
        talk.write_text(p520_said("升級以前說的一句話", -60 * 24 * 5, "user-0008") + p520_said("升級以後說的第一句", -60 * 24 * 4, "user-0009"), encoding="utf-8")
        heard.hear(director, {"session_id": "s1", "transcript_path": str(talk), "cwd": str(root)})
        text = heard.not_placed(director)
        return [] if "升級以後" in text and "升級以前" not in text else [text]
    check("i610 it starts with what the first hook saw", not (bad := from_when(load_tool_240("heard"))), bad)
    module = mutant(TOOLS / "heard.py", [('            data["placed"] = {"from": entry["messages"][-1]["at"]}', "            pass")], "i610h")
    if module:
        killed("i610 it starts a day back", from_when(module))
    heard = load_tool_240("heard")
    talk.write_text("".join(p520_said("。".join(f"第 {n} 則第 {k} 句話" for k in range(40)), -30 + n, f"user-1{n}") for n in range(6)), encoding="utf-8")
    text = heard.not_placed(director)
    check("i610 a long list is cut and says so", "有 240 句" in text and "還有 90 句" in text and text.count("句話") == 150, text[-400:])


def test_i610_511_how_long_ago_he_said_it(tmp):
    """6.1.0 KI-511: after a compaction his last words look as if just said: one line says how long ago that was, the steps since and the files changed; not
    when little was done, not to a subagent, and not what a tool or another conversation said."""
    root, director, talk = i610_talk(tmp, "i610l", "")
    step = lambda n, name="Bash", **given: json.dumps({"type": "assistant", "uuid": f"a{n}", "message": {"role": "assistant", "content": [  # noqa: E731
        {"type": "tool_use", "id": f"t{n}", "name": name, "input": given or {"command": "ls"}}]}}) + "\n"
    said = p520_said("先做登入頁", -300, "user-0001") + step(90) + p520_said("選單的字放大", -51, "user-0002")
    work = "".join(step(n) for n in range(8)) + step(8, "Edit", file_path="/p/src/menu.py") + step(9, "Write", file_path="/p/a.md")
    after = p520_said("別的對話傳來的", -2, "peer-1", origin={"kind": "peer"}) + p520_said("[Request interrupted by user]", -1, "stop-1") + step(9, "Write", file_path="/p/a.md")
    call = {"session_id": "s1", "transcript_path": str(talk), "cwd": str(root), "source": "compact"}

    def wrong(heard):
        talk.write_text(said + work + after, encoding="utf-8")
        line, bad = heard.last_said(call), []
        bad += [] if all(w in line for w in ("51 分鐘前", "做了 10 步", "改過 2 個檔（menu.py、a.md）", "「選單的字放大」")) and len(line.splitlines()) == 1 else [f"the line: {line}"]
        bad += ["to a subagent"] if heard.last_said(dict(call, agent_id="a")) else []
        talk.write_text(said + step(1), encoding="utf-8")
        bad += ["he just said it"] if heard.last_said(call) else []
        return bad
    check("i610 how long ago he said it", not (left := wrong(load_tool_240("heard"))), left)
    for what, old, new in (("what was just said is old", "        if len(did) < STEPS:", "        if False:"), ("a step counted twice", "                did.add(one.get(\"id\"))", "                did.add(len(did))"),
                           ("a stop is his last word", ' and not NO_WORDS.match(m["text"])]\n            if said', "]\n            if said"), ("to a subagent", 'if call.get("agent_id") or not path:', "if not path:")):
        module = mutant(TOOLS / "heard.py", [(old, new)], "i610l")
        if module:
            killed(f"i610 {what}", wrong(module))
    talk.write_text(said + work + after, encoding="utf-8")
    f502_write(director, {"RESUME_STATE.md": "PROGRESS: a\nDOING: b\nNEXT_STEP: c\nCOMMS: d\n"})
    hook = lambda source: subprocess.run([sys.executable, "-I", "-X", "utf8", str(TOOLS / "resume_inject.py"), "--file", str(director / "RESUME_STATE.md")],  # noqa: E731
                                         input=json.dumps(dict(call, source=source)).encode(), capture_output=True, timeout=120).stdout.decode("utf-8")
    check("i610 with the text put back after a compaction, and only there", "LAST_SAID" in hook("compact") and "LAST_SAID" not in hook("resume"), hook("compact")[-500:])
    heard = load_tool_240("heard")
    heard.LOOKS = (300, 700)
    line = heard.last_said(call)
    check("i610 a long conversation is not read to its start", "很久以前" in line and "選單" not in line, line)
    check("i610 no conversation, no word", load_tool_240("heard").last_said({"transcript_path": str(tmp / "none.jsonl")}) == "")

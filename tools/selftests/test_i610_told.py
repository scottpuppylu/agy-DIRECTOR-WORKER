"""6.1.0 KI-511: what the user decided or corrected is in front of the model when a conversation starts, whole. Loaded by tools/selftest.py."""

I610_INDEX = """# 索引

| 編號 | 結論 | 出處(檔:行) | 範圍 |
|---|---|---|---|
| AR-001 | 【使用者】故事模式不做 | a.md:1 | 主線 |
| AR-002 | 【查證】音樂不循環 | b.md:1 | 聲音 |
| AR-003 | 【總監】先做選單【使用者】字要大 | c.md:1 | 選單 |
| AR-004 | 【使用者】按鈕用紅色 SUPERSEDED_BY AR-005 | d.md:1 | 選單 |
| AR-005 | 【使用者】按鈕用藍色 | d.md:2 | 選單 |

| 編號 | 使用者原話 | 規則 | 再犯次數 | 自動檢查 |
|---|---|---|---|---|
| US-01 | 我說過不要自己做手套 | 手套用現成的 | 2 | 無 |
| US-02 | <原話> | <以後怎麼做> | 1 | 無 |
"""
I610_REGISTER = """## A
| ID | 日期時間 | PO 原話 | 總監解讀 | 為什麼 | 來源 | 種類（一次性／原則） | 狀態 |
|---|---|---|---|---|---|---|---|
| PO-01 | 1 | 測試不用排隊 | x | x | x | 原則 | ACTIVE |
| PO-02 | 1 | 這次先用舊圖 | x | x | x | 一次性 | ACTIVE |
| PO-03 | 1 | 首頁放照片 | x | x | x | 原則 | SUPERSEDED_BY PO-04 |

## E
| ID | 日期時間 | 規則 | KIND | REASON | SCOPE | DECIDED_BY | REVIEW_AT | 狀態 |
|---|---|---|---|---|---|---|---|---|
| RULE-01 | 1 | 不付費 | SAFETY_FLOOR | x | x | PO（PO-01） | x | ACTIVE |
| RULE-02 | 1 | 圖先不做動畫 | TASTE_OR_PHASE | x | x | 總監 | x | ACTIVE |
"""


def i610_project(tmp, name, index=I610_INDEX, register=I610_REGISTER, config="{}"):
    root = tmp / name
    f502_write(root, {"DIRECTOR/director_work.json": config, "DIRECTOR/DIRECTOR_LOG.md": "# log\n", "DIRECTOR/ANTI_REPEAT_INDEX.md": index,
                      "DIRECTOR/DECISION_REGISTER.md": register, "DIRECTOR/RESUME_STATE.md": "PROGRESS: a\nDOING: b\nNEXT_STEP: c\nCOMMS: d\n"})
    return root


def test_i610_511_who_said_it_decides_what_is_told(tmp):
    """The user's rows go in whole and in his meaning only; what was found out, what holds for once, what was replaced and a blank row do not."""
    root = i610_project(tmp, "i610 rows")

    def wrong(have):
        his, rest, index = have.told_rows(root / "DIRECTOR")
        got = {key: what for key, what, *_ in his}
        want = {"AR-001": "故事模式不做", "AR-003": "字要大", "AR-005": "按鈕用藍色", "US-01": "手套用現成的", "PO-01": "測試不用排隊", "RULE-01": "不付費"}
        text = have.told_pick(his, rest, index)[0] or ""
        return [w for w in (got != want and f"rows {got}", rest != ["AR-002"] and f"rest {rest}", not text.splitlines()[1].startswith("US-01（講過 2 次）") and text,
                            len(text) > 400 and "longer than a start may be") if w]
    check("i610 511 who said it decides", not (left := wrong(load_tool_240("have_it"))), left)
    for what, old, new in (("a replaced one", ' or re.search(r"SUPERSEDED_BY\\s+[A-Z]+-\\d", " ".join(cells))', ""),
                           ("what was found out counts as his", "mine = words or TOLD_MARK in said", "mine = True"),
                           ("once counts for ever", 'mine = cell("種類") == "原則" or', 'mine = cell("種類") or'),
                           ("what he said again is not first", "-r[2] if r[2] >= 2 else 0, r[4]", "0, r[4]")):
        module = mutant(TOOLS / "have_it.py", [(old, new)], "i610rows")
        if module:
            killed(f"i610 511 {what}", wrong(module))


def i610_long(count, scope="x", first=""):
    head = "| 編號 | 結論 | 出處(檔:行) | 範圍 |\n|---|---|---|---|\n"
    return head + first + "".join(f"| AR-{n:03d} | 【使用者】第 {n} 件事照他說的做，{'字' * (400 if n == count - 3 else 30)} | a.md:{n} | {scope.format(n)} |\n" for n in range(1, count + 1))


def test_i610_511_nothing_is_dropped_in_silence(tmp):
    """A long index, 60, 300 or 1000 rows: all of the text is within its limit, the last lines too; what he said twice and what was decided last are in it, the
    rest is counted; a row that is cut says where the whole of it stands, and `told` prints all."""
    twice = "| 編號 | 使用者原話 | 規則 | 再犯次數 | 自動檢查 |\n|---|---|---|---|---|\n| US-09 | 說過 | 不要自己做手套 | 3 | 無 |\n" + "".join(
        f"| US-{n} | 說過 | 只發生過一次的第 {n} 件糾正，寫得長一點讓它佔位子 | 1 | 無 |\n" for n in range(100, 190)) + "\n"

    def wrong(have):
        out = []
        for count in (60, 300, 1000):
            root = i610_project(tmp, f"i610 long {count}", twice + i610_long(count))
            his, rest, index = have.told_rows(root / "DIRECTOR")
            text, over = have.told_pick(his, [f"AR-{n}" for n in range(5000, 5400)], index)
            shown = re.findall(r"^((?:AR|US|PO|RULE)-\d+)", text, re.M)
            cut = next((line for line in text.splitlines() if line.startswith(f"AR-{count - 3:03d}")), "")
            out += [w for w in (len(text) > 400 and f"{count}: {len(text)} long", len(shown) > 8 and "more than eight", len(shown) + len(over) != count + 93 and f"{count}: {len(shown)} and {len(over)}",
                                (shown[0] != "US-09" or f"AR-{count:03d}" not in shown or "AR-001" in shown) and f"{count}: not the last ones {shown}",
                                f"另有 {len(over)} 條" not in text and "not counted", len(cut) > 60 and f"cut: {cut}") if w]
        for size in range(1, 46):  # short rows and long ones
            text, over = have.told_pick([(f"AR-{n:03d}", "字" * size, 1, "a.md:1", (False, 100 - n)) for n in range(1, 101)], [], None)
            shown = len(re.findall(r"(?m)^AR-", text))
            out += [f"{size}: {len(text)} characters, {shown} rows"] if len(text) > 400 or shown > 8 or shown + len(over) != 100 else []
        return out
    check("i610 511 all are there or counted, within the limit", not (left := wrong(load_tool_240("have_it"))), left)
    for what, old, new in (("left out in silence", 'end = [f"另有 {len(over)} 條', 'end = [f"'), ("the last line is not counted", " - (62 if len(kept) + 1 < len(rows) else 0)", ""),
                           ("no eight", "if len(kept) == OFTEN and row == TOLD_ROW or len(line)", "if len(line)"),
                           ("the old ones stay", "-r[2] if r[2] >= 2 else 0, r[4]", "-r[2] if r[2] >= 2 else 0, r[4][0], -r[4][1]"), ("what he said twice is an old one", "-r[2] if r[2] >= 2 else 0, r[4]", "r[4], 0")):
        module = mutant(TOOLS / "have_it.py", [(old, new)], "i610long")
        if module:
            killed(f"i610 511 {what}", wrong(module))
    code, out = run("have_it.py", "told", "--director", tmp / "i610 long 300/DIRECTOR")
    check("i610 511 told prints every one whole", code == 0 and all(f"第 {n} 件事" in out for n in range(1, 301)) and "字" * 400 in out and "放不下" not in out, out[-400:])


def test_i610_511_one_conversation_has_a_limit(tmp):
    """Rows added all day: what one conversation gets stays within its limit, it says once when that is reached, and a compaction begins again."""
    root = i610_project(tmp, "i610 talk", i610_long(200))
    index, state = root / "DIRECTOR/ANTI_REPEAT_INDEX.md", root / "DIRECTOR/.dw_state"
    before = index.read_text(encoding="utf-8")

    def wrong(notices):
        shutil.rmtree(state, ignore_errors=True)
        index.write_text(before, encoding="utf-8")
        said = ["".join(notices.told(state, "s1"))]
        for n in range(12):
            index.write_text(index.read_text(encoding="utf-8") + "".join(f"| AR-{1000 + n * 40 + k} | 【使用者】後來又說的第 {n} {k} 件 | a.md:1 | x |\n" for k in range(40)), encoding="utf-8")
            said.append("".join(notices.told(state, "s1")))
        total = sum(map(len, said))
        return [w for w in (not 400 < total <= 1200 and f"{total} letters", sum("已經滿了" in s for s in said) != 1 and f"full: {said}",
                            "AR-1479" not in "".join(notices.told(state, "s1", again=True)) and "not again after a compaction") if w]
    check("i610 511 a conversation has a limit", not (left := wrong(load_tool_240("notices"))), left)
    for what, old, new in (("no limit", "TOLD_TALK - TOLD_FULL - used)", "10 ** 9)"), ("full, at every change", " and not full:", ":")):
        module = mutant(TOOLS / "notices.py", [(old, new)], "i610talk")
        if module:
            killed(f"i610 511 {what}", wrong(module))


def test_i610_511_a_register_with_other_columns(tmp):
    """A register whose columns are the project's own: read as the settings say, by the names of the columns; with no settings the project is told once, with
    settings to paste that fit its columns; settings that find nothing are told too."""
    register = ("# D\n\n| ID | 日期 | 決定 | 來源 |\n|---|---|---|---|\n| PO-01 | 1 | 首頁放大張的照片 | 對話 |\n| PO-02 | 1 | 不付費 | 對話 |\n\n| ID | 日期 | 決定 | 理由 |\n|---|---|---|---|\n| DD-01 | 1 | 先用舊圖 | 省時間，之後再換成新的那一套 |\n\n"
                "| ID | 時間 | PO 指示 | 落實 |\n|---|---|---|---|\n| PO-03 | 2 | 測試不用排隊，直接跑就好 | 已寫 |\n\n補記：\n\n| PO-04 | 3 | 改用綠色 | 已寫 |\n| PO-05 | 欄數不同 |\n")
    other = "| 編號 | 決定 | 誰決定 | 狀態 |\n|---|---|---|---|\n| 7 | 深色先不做 | 使用者 12-22 | 有效 |\n| 8 | 選單用紅色 | 使用者 12-22 | 作廢 |\n| 9 | 用新的字型 | 總監 | 有效 |\n"
    ours = [{"file": "DECISION_REGISTER.md", "id": "ID", "what": ["決定", "PO 指示"], "his": "PO-"},
            {"file": "docs/D.md", "id": "編號", "what": "決定", "who": "誰決定", "his": ["使用者"], "state": "狀態", "ended": ["作廢"]}]

    def wrong(have):
        root = i610_project(tmp, "i610 own", "", register, json.dumps({"have_it": {"decided": ours}}))
        f502_write(root, {"docs/D.md": other})
        got = {key: what for key, what, *_ in have.told_rows(root / "DIRECTOR")[0]}
        want = {"PO-01": "首頁放大張的照片", "PO-02": "不付費", "PO-03": "測試不用排隊，直接跑就好", "PO-04": "改用綠色", "7": "深色先不做"}
        return [] if got == want else [got]
    have = load_tool_240("have_it")
    root = i610_project(tmp, "i610 both", i610_long(30), "| ID | 決定 |\n|---|---|\n" + "".join(f"| PO-{n} | 這一次先這樣做的第 {n} 件事，下一次再看 |\n" for n in range(1, 90)),
                        json.dumps({"have_it": {"decided": [{"file": "DECISION_REGISTER.md", "id": "ID", "what": "決定", "his": "PO"}]}}))
    over = [r[0] for r in have.told_pick(*have.told_rows(root / "DIRECTOR"))[1]]
    check("i610 511 what is marked as his for good goes before such a register", "AR-030" not in over and all(f"PO-{n}" in over for n in range(1, 90)), over[:5])
    check("i610 511 columns by name", not (left := wrong(load_tool_240("have_it"))), left)
    for what, old, new in (("who said it", '.startswith(tuple(several(spec.get("his")) or ["\\0"]))', " != ''"), ("one that is over", 'mine = mine and not exact("state")', 'mine = mine and not ""'),
                           ("the column", 'what = exact("what")', "what = cells[-1]"),
                           ("rows below a blank line", "                above[1].append((n, got))", "                pass")):
        module = mutant(TOOLS / "have_it.py", [(old, new)], "i610own")
        if module:
            killed(f"i610 511 {what}", wrong(module))
    notices = load_tool_240("notices")
    root = i610_project(tmp, "i610 plain", "", register)
    check("i610 511 PO- numbers in a table with a column for the decision need no settings", [r[0] for r in have.told_rows(root / "DIRECTOR")[0]] == ["PO-01", "PO-02"], have.told_rows(root / "DIRECTOR")[0])
    register = register.replace("PO-", "HE-")
    root = i610_project(tmp, "i610 nosettings", "", register)
    state = root / "DIRECTOR/.dw_state"
    said = ["".join(notices.told(state, s)) for s in ("a", "a", "b")]
    check("i610 511 columns nobody knows: once", "看不出哪些是使用者定的" in said[0] and said[1:] == ["", ""], said)
    paste = json.JSONDecoder().raw_decode(said[0][said[0].index("{"):])[0]
    paste["have_it"]["decided"][0]["his"] = ["HE"]
    f502_write(root, {"DIRECTOR/director_work.json": json.dumps(paste)})
    text = "".join(notices.told(state, "b"))
    check("i610 511 what it gives to paste works", all(w in text for w in ("首頁放大張的照片", "不付費", "直接跑就好")) and "先用舊圖" not in text, (paste, text))
    check("i610 511 its register is watched", notices.told(state, "b") == [])
    f502_write(root, {"DIRECTOR/DECISION_REGISTER.md": register.replace("不付費", "一毛都不付")})
    check("i610 511 and a change in it is seen", "一毛都不付" in "".join(notices.told(state, "b")))
    f502_write(root, {"DIRECTOR/director_work.json": json.dumps({"have_it": {"decided": [dict(ours[0], what="結論")]}})})
    said = ["".join(notices.told(state, s)) for s in ("c", "d")]
    check("i610 511 settings that find nothing", "一條使用者的決定都沒讀到" in said[0] and "都沒讀到" not in said[1], said)


def test_i610_511_told_once_and_after_a_compaction(tmp):
    """Whole at the first message, nothing at the second, only the changed row after a change, whole again after a compaction; a subagent gets none."""
    root = i610_project(tmp, "i610 when")
    index = root / "DIRECTOR/ANTI_REPEAT_INDEX.md"
    say = lambda module, session="s1", **more: "\n".join(module.prompt_lines({"session_id": session, "cwd": str(root), "prompt": "做選單", **more}))  # noqa: E731
    start = lambda tool, *args, **call: subprocess.run([sys.executable, "-I", "-X", "utf8", str(TOOLS / tool), *map(str, args)],  # noqa: E731
                                                       input=json.dumps(call).encode(), capture_output=True, timeout=120).stdout.decode("utf-8")
    language, resume = load_tool_240("lang_check"), ("resume_inject.py", "--file", root / "DIRECTOR/RESUME_STATE.md")
    first, second = say(language), say(language)
    check("i610 511 the first message brings all, the second none", "故事模式不做" in first and "不付費" in first and "使用者定過" not in second, (first, second))
    check("i610 511 a subagent gets none", "使用者定過" not in say(language, "s2", agent_id="x"))
    index.write_text(index.read_text(encoding="utf-8").replace("按鈕用藍色", "按鈕用綠色"), encoding="utf-8")
    changed = say(language)
    check("i610 511 later only what changed", "按鈕用綠色" in changed and "剛改" in changed and "故事模式不做" not in changed, changed)
    check("i610 511 and that once", "使用者定過" not in say(language))
    index.write_text(index.read_text(encoding="utf-8").replace("故事模式不做", "故事模式不做 SUPERSEDED_BY AR-009"), encoding="utf-8")
    gone = say(language)
    check("i610 511 one that no longer holds is taken back", "不再算數" in gone and "AR-001" in gone and "AR-005" not in gone, gone)
    index.write_text(index.read_text(encoding="utf-8").replace(" SUPERSEDED_BY AR-009", ""), encoding="utf-8")
    check("i610 511 and comes back when it holds again", "AR-001 故事模式不做" in say(language))
    check("i610 511 going on in the same conversation says nothing", "使用者定過" not in start(*resume, source="resume", session_id="s1"))
    check("i610 511 after a compaction all again", "故事模式不做" in start(*resume, source="compact", session_id="s1"))
    check("i610 511 and the next message does not repeat it", "使用者定過" not in say(language))
    hook = ("handoff.py", "takeover", "--hook", "--director", root / "DIRECTOR")
    check("i610 511 a new conversation without a message hook", "故事模式不做" in start(*hook, source="startup", session_id="s3"))
    check("i610 511 which its first message does not repeat", "使用者定過" not in say(language, "s3"))
    notices, state = load_tool_240("notices"), root / "DIRECTOR/.dw_state"
    broken = mutant(TOOLS / "notices.py", [('        if book.get("mark") == mark:\n', '        if False:\n'), ('None if before is None else', 'None if True else')], "i610when")
    if broken:
        broken.told(state, "s4")
        killed("i610 511 all again at every message", bool(broken.told(state, "s4")))
    check("i610 511 no list, no error", notices.told(tmp / "nowhere/.dw_state", "s") == [])


def test_i610_511_other_indexes(tmp):
    """An index somewhere else, one in which nobody wrote who said it (told once to the project), and a blank one."""
    notices = load_tool_240("notices")
    root = i610_project(tmp, "i610 named", index="", register="", config=json.dumps({"have_it": {"lessons": "rules/OLD.md"}}))
    f502_write(root, {"DIRECTOR/rules/OLD.md": I610_INDEX})
    state = root / "DIRECTOR/.dw_state"
    check("i610 511 the index the settings name", "故事模式不做" in "".join(notices.told(state, "a")) and notices.told(state, "a") == [])
    f502_write(root, {"DIRECTOR/rules/OLD.md": I610_INDEX.replace("故事模式不做", "故事模式不做了")})
    check("i610 511 a change in it is seen", "故事模式不做了" in "".join(notices.told(state, "a")))
    root = i610_project(tmp, "i610 nobody", re.sub("【[^】]*】", "", I610_INDEX.split("\n\n| 編號 | 使用者原話")[0]) + "\n", "")
    state = root / "DIRECTOR/.dw_state"
    said = [notices.told(state, s) for s in ("a", "a", "b", "c")]
    check("i610 511 nobody wrote who said it: once to the project", "都沒標是誰說的" in "".join(said[0]) and said[1:] == [[], [], []], said)
    root = i610_project(tmp, "i610 blank", (TOOLS.parent / "templates/ANTI_REPEAT_INDEX.md").read_text(encoding="utf-8"),
                        (TOOLS.parent / "templates/DECISION_REGISTER.md").read_text(encoding="utf-8"))
    check("i610 511 the templates as they come say nothing", notices.told(root / "DIRECTOR/.dw_state", "a") == [], load_tool_240("have_it").told_rows(root / "DIRECTOR"))

"""6.0.0 the order before it goes out (KI-384, 392, 398, 420, 425) and the card the Director keeps up to date (KI-406)."""

B2A_ORDER = """# WO-7 台北球場的草地看起來像真的

```text
ISSUED_BY      = 總監 2026-12-23 10:00
PRIMARY_WORKER = session「甲」
MODEL / EFFORT = 較便宜但夠準的（只改貼圖） / medium
FALLBACK       = 同 session 新對話
GOVERNANCE     = Direct
BASE_REF       = main @ abc1234
REVISION       = 1
TRACES_TO      = DD-3
DW_RULES       = 6.0.0
RESEARCH_CLASS = ROUTINE
LANG           = zh-TW
```

**1. 為什麼做**
使用者說「草像地毯」（DD-3 太陽方位不變）。

**2. 做成怎樣算好**

| ID | 類型 | 測試層級 | 測試類型 | 要求 | 驗證方法 | 預期來源 | 預期 | 參考樣本 |
|---|---|---|---|---|---|---|---|---|
| AC-1 | REVIEW | 系統 | 視覺 | 近處看得到草葉 | 盲審看 3 張近拍 | SPEC | 3 張都看得到 | — |

**3. 已經知道什麼**
近處要有真的草葉（VERIFIED_LOCAL）。
想過：比過整片貼圖和近處長草，選近處長草；另外兩座球場同樣問題，下一張一起做。

| 檔案 | 看哪一段 | 這張要用的重點 | 哪一種 |
|---|---|---|---|
| `research/grass.md` | 第 3 節 | 近處要有真的草葉 | 必讀，已採用 |

**4. 能動和不能動**
SCOPE:
- Assets/Taipei/grass.mat
FORBIDDEN:
- NONE

**5. 怎麼看成品**
在比賽畫面看近拍，和實拍照片比。

**6. 誰做、做到哪先停**
- 這次只做：貼圖和近處的草
- 交接寫在：WORK/RESUME_STATE.md
- DELIVERABLES：commit
- STOP_AFTER_ROUNDS: 2
- STOP_RULES：同一根因 2 輪沒進展就停
"""


def b2a_order_project(tmp, name):
    root = tmp / name
    f502_write(root, {"Assets/Taipei/grass.mat": "a\n", "Assets/Tamsui/grass.mat": "b\n", "Assets/Tianmu/grass.mat": "c\n", "Assets/Street/road.mat": "d\n", "research/grass.md": "草\n",
                      "config/sun.json": '{"sun": "DD-3 太陽方位不變"}\n', "DIRECTOR/director_work.json": '{"schema_version": 1}', "DIRECTOR/DIRECTOR_LOG.md": "# log\n",
                      "DIRECTOR/DECISION_REGISTER.md": "| 編號 | 決定 | 原話 |\n|---|---|---|\n| DD-3 | 太陽往南 30 度 | 「太陽往南轉 30 度」 |\n",
                      "DIRECTOR/ANTI_REPEAT_INDEX.md": "# 索引\n\n| 編號 | 結論 | 出處(檔:行) | 範圍 | 為什麼 | 試過沒用的 | 靠什麼守住 |\n|---|---|---|---|---|---|---|\n"
                      "| AR-1 | 太亮的顏色退過 | grass.mat | 球場 | x | 無 | 無 |\n| AR-2 | 紀錄不能靠記得 | log.md | 地基 | x | 無 | 無 |\n| AR-3 | 音樂不循環 | bgm.ogg | 聲音 | x | 無 | 無 |\n\n"
                      "| 編號 | 使用者原話 | 規則 | 再犯次數 | 自動檢查 |\n|---|---|---|---|---|\n| US-1 | 草地不能只看近拍 | 草地要看玩家鏡頭 | 2 | 無 |\n",
                      "DIRECTOR/orders/WO-7.md": B2A_ORDER})
    for args in (("init", "-q"), ("config", "user.name", "selftest"), ("config", "user.email", "selftest@example.invalid"), ("add", "-A"), ("commit", "-q", "-m", "all")):
        p520_git(root, *args)
    return root


def b2a_send(root, text):
    path = root / "DIRECTOR/orders/WO-7.md"
    path.write_text(text, encoding="utf-8")
    return run("dispatch_check.py", "--order", path)


def test_b2a_one_command_reads_the_whole_order(tmp):
    """KI-384, KI-398: a blank order for DW 6 names every part that is missing and does not go; one that says 照他說的 or only runs a check goes;
    an older one is not held to the new parts."""
    root = b2a_order_project(tmp, "b2aorder")
    code, out = b2a_send(root, B2A_ORDER)
    check("b2a 384 a whole order goes with one command", code == 0 and "ORDER_FIELDS WO-7.md" in out, out[-1500:])
    template = (TOOLS.parent / "templates/WORK_ORDER.md").read_text(encoding="utf-8").split("\n---\n")[0]
    code, out = b2a_send(root, template)
    left = [w for w in ("想過: empty", "第 1 欄", "第 3 欄", "第 5 欄", "PRIMARY_WORKER", "SCOPE", "AC-1") if w not in out]
    check("b2a 384 a blank order: every blank part is named and it does not go", code == 1 and not left, (left, out[-2500:]))
    known = load_tool_240("gate_check").KNOWN
    check("569 what is known: the form, the document and the message ask for what others have in the same words",
          known in template and known in (TOOLS.parent / "docs/02_work_orders_gates.md").read_text(encoding="utf-8") and f"第 3 欄 已經知道什麼: empty（{known}）" in out, out[-1500:])
    line = next(l for l in B2A_ORDER.splitlines() if l.startswith("想過"))
    wrong = {}
    for words, ok in (("無", False), ("-", False), ("x", False), ("待確認", False), ("", False), ("不用", False), ("<比過哪些>", False),
                      ("照他說的：「草換成短一點的」", True), ("不用，只跑驗證", True), ("無障礙和一般兩種都比過，選一般", True)):
        code, out = b2a_send(root, B2A_ORDER.replace(line, f"想過：{words}"))
        if (code == 0) != ok:
            wrong[words] = out[-500:]
    check("b2a 398 blank words do not go, a reason does", not wrong, wrong)
    code, out = b2a_send(root, B2A_ORDER.replace("session「甲」", "待確認"))
    check("b2a 384 a worker still to be found is no worker", code == 1 and "PRIMARY_WORKER: 待確認" in out, out[-1500:])
    old = B2A_ORDER.replace(line + "\n", "").replace("DW_RULES       = 6.0.0", "DW_RULES       = 5.1.0").replace("- NONE", "- 其他相關的").replace("- Assets/Taipei/grass.mat\n", "- Assets/Taipei/\n")
    code, out = b2a_send(root, old)
    check("b2a 384 an older order is told, not held", code == 0 and "想過" not in out.split("ORDER_LOOKED_AT")[0].split("ORDER_FIELDS")[1] and "vague" in out, out[-1500:])
    code, out = b2a_send(root, B2A_ORDER.replace("- 這次只做：貼圖和近處的草\n", ""))
    check("b2a 425 no step named: said, not held", code == 0 and "WARN ORDER_STEP" in out, out[-1500:])
    plain = load_tool_240("gate_check")
    rule = next(r for r in plain.BLOCK_RULES if r["id"] == "ORDER_SAYS_NOTHING")
    check("b2a 398 what the rule must not stop", len(rule["negatives"]) >= 3 and not any(plain.thought_problems(n) for n in rule["negatives"]), rule)
    gate = mutant(TOOLS / "gate_check.py", [("    return problems + thought_problems(text)", "    return problems")], "b2a398")
    if gate:
        killed("b2a 398 the blank line is not looked at", not any("想過" in p for p in gate.check_order(B2A_ORDER.replace(line, "想過：無"), [])))


def test_b2a_what_is_like_it_and_what_was_found_before(tmp):
    """KI-392, KI-420: the grass of one ballpark names the grass of the other two; the old conclusions about it come first; the decision an order
    or a settings file names stands beside what the user said."""
    root = b2a_order_project(tmp, "b2alike")
    code, out = b2a_send(root, B2A_ORDER)
    like = next((l for l in out.splitlines() if "SIBLINGS" in l), "")
    check("b2a 392 the same thing in the other two places is named", all(w in like for w in ("Assets/Tamsui/grass.mat", "Assets/Tianmu/grass.mat")) and "road.mat" not in like, like or out)
    found = [l.split()[1] for l in out.splitlines() if l.startswith("  - ") and ("AR-" in l or "US-" in l)]
    check("b2a 420 what fits is picked, what happened twice first, the rest not", [re.sub(r"（.*", "", w) for w in found] == ["US-1", "AR-1"], out[-2500:])
    check("b2a 420 how many there are, by what they were looked for, and the foundation", "共 4 條" in out and "地基的共 1 條" in out, out[-2500:])
    none = b2a_send(root, B2A_ORDER.replace("Assets/Taipei/grass.mat", "Assets/Street/road.mat").replace("台北球場的草地看起來像真的", "柏油路面"))[1]
    check("b2a 420 nothing fits: said with the count", "對到 0 條（共 4 條，用這些找的：" in none, none[-2500:])
    pair = next((l for l in out.splitlines() if "DECISION" in l and "DD-3" in l and "太陽方位不變" in l), "")
    check("b2a 420 the decision beside the user's words, both to be read", "太陽往南轉 30 度" in pair, out)
    code, said = run("have_it.py", "decisions", root / "config/sun.json", "--director", root / "DIRECTOR")
    check("b2a 420 a settings file that names a decision too", code == 0 and "方位不變" in said and "太陽往南轉 30 度" in said, said)
    code, said = run("have_it.py", "lessons", "--director", root / "DIRECTOR", "--about", "地基 紀錄", "--foundation")
    check("b2a 420 a plan with no files yet, and the foundation in full", code == 0 and "地基 AR-2" in said, said)
    (root / "DIRECTOR/ANTI_REPEAT_INDEX.md").unlink()
    check("b2a 420 no index is not looked at, never fine", "NOT_CHECKED 以前的結論" in b2a_send(root, B2A_ORDER)[1])


def test_b2a_a_long_agent_is_told_once(tmp):
    """KI-425: past 150 answers, or compacted twice, a subagent is told once to finish, hand over and end, and the Director gets a note; a shorter
    one is not, nothing is stopped, and the ones that went on too long can be listed."""
    hints, root = load_tool_240("rule_hints"), tmp / "b2along2"
    f502_write(root, {"DIRECTOR/director_work.json": "{}", "DIRECTOR/DIRECTOR_LOG.md": "x\n"})
    folder, state = root / "talk/subagents", root / "DIRECTOR/.dw_state"
    folder.mkdir(parents=True)

    def agent(name, steps, squeezed=0):
        rows = [json.dumps({"type": "assistant", "message": {"id": f"msg_{name}{n}", "role": "assistant", "content": []}}) for n in range(steps) for _ in range(2)]  # one answer is several lines
        rows += [json.dumps({"type": "system", "subtype": "compact_boundary"})] * squeezed
        _write_text(folder / f"agent-{name}.jsonl", "\n".join(rows) + "\n")
        call = {"tool_name": "Read", "tool_input": {}, "session_id": "main", "agent_id": name, "transcript_path": str(root / "talk.jsonl"), "cwd": str(root)}
        return [hints.hook_lines("PreToolUse", call, root, state_dir=state) for _ in range(2)]
    told = {name: agent(name, *size) for name, size in (("short", (149,)), ("long", (200,)), ("squeezed", (30, 2)), ("once", (30, 1)))}
    check("b2a 425 the long ones are told, once", [bool(told[n][0]) for n in told] == [False, True, True, False] and not any(t[1] for t in told.values()), told)
    check("b2a 425 what to do, and that nothing is stopped", "寫交接、結束" in told["long"][0][0] and "不擋" in told["long"][0][0], told["long"])
    box = json.loads((state / "notices.json").read_text(encoding="utf-8"))
    check("b2a 425 the Director gets a note", {"long:long", "long:squeezed"} <= set(box), box)
    code, out = run("rule_hints.py", "long-agents", root)
    check("b2a 425 the ones that went on are listed", code == 0 and "agents=4 over=2" in out, out)


def test_b2a_no_model_name_in_the_rules(tmp):
    """KI-425: rules, templates and tool notes name no model and no model version; the records of the past do."""
    names = re.compile(r"\b(?:Opus|Sonnet|Haiku|Fable)\b|claude-(?:opus|sonnet|haiku)|\bGPT-\d|\bgemini-\d", re.I)
    root, found = TOOLS.parent, []
    for path in [root / "README.md", root / "BOOTSTRAP.md", *(root / "docs").glob("*.md"), *(root / "templates").rglob("*.md")]:
        if path.name[:3] in ("10_",):  # what happened
            continue
        found += [f"{path.name}:{n}: {line.strip()[:100]}" for n, line in enumerate(path.read_text(encoding="utf-8").splitlines(), 1) if names.search(line)]
    check("b2a 425 no model name in the rules", not found, found)


B2A_CARD = """# 專案初衷卡

- 專案：小站
- 模式：一般
- 狀態：LOCKED
- 版次：{rev}
- 使用者確認時間：2026-12-20 10:00
- 使用者確認原話：對，就是這個
- 一句話：給鄰居看的公告

| 編號 | 類別 | 內容（使用者的話） | 怎麼算做到 |
|---|---|---|---|
| B-1 | 給誰 | 鄰居 | 打得開 |
| B-2 | 一定要有 | {must} | 看得到 |
{more}
## 限制

- 不花錢

## 未決事項

- 無

## 現成方案調查

- 找過範本，用現成的

## 改版紀錄

- {note}
"""


def test_b2a_the_director_keeps_the_card(tmp):
    """KI-406: a new wish goes into the card with the user's words and the dispatch is not held; taking a 一定要有 away is asked; words he never said
    are not taken."""
    root = tmp / "b2acard"
    card = root / "DIRECTOR/BRIEF.md"
    talk = f502_write(root, {"DIRECTOR/x.md": "x\n"}) / "talk.jsonl"
    lines = [("user", "對，就是這個"), ("assistant", "好，我加上訂閱，你說過要深色的"), ("user", "再加一個可以訂閱的按鈕")]
    _write_text(talk, "\n".join(json.dumps({"type": role, "uuid": str(n), "timestamp": f"2026-12-20T1{n}:00:00Z", "message": {"role": role, "content": text}}, ensure_ascii=False)
                                for n, (role, text) in enumerate(lines)) + "\n")

    def write(rev, must="公告列表", more="", note="第一版"):
        _write_text(card, B2A_CARD.format(rev=rev, must=must, more=more, note=note))
    update = lambda quote: run("spec_gate.py", "approve", "--director", "--quote", quote, "--brief", card, "--transcript", talk)  # noqa: E731
    write(1)
    code, out = update("對，就是這個")
    check("b2a 406 the first version is the user's to confirm", code != 0 and "FIRST_VERSION" in out, out)
    check("b2a 406 the first version", run("spec_gate.py", "approve", "--brief", card)[0] == 0)
    wish = "再加一個可以訂閱的按鈕"
    more = "| B-3 | 一定要有 | 訂閱按鈕 | 按得到 |\n"
    write(2, more=more, note=f"加訂閱：「{wish}」")
    check("b2a 406 changed and not recorded: held", run("spec_gate.py", "check", "--brief", card)[0] == 1)
    code, out = update(wish)
    check("b2a 406 recorded by the Director, with what to tell the user", code == 0 and "TELL_THE_USER B-3 新增：訂閱按鈕" in out, out)
    check("b2a 406 and the dispatch goes", run("spec_gate.py", "check", "--brief", card)[0] == 0)
    record = json.loads(next((card.parent / "brief-history").glob("2-*.approval.json")).read_text(encoding="utf-8"))
    check("b2a 406 the record holds his words and who wrote it", record["quote"] == wish and record["source"] == "director" and record["verified"] is True, record)
    write(3, must="公告列表，新的在上面", more=more, note=f"「{wish}」")
    check("b2a 406 reworded goes, with both wordings", (got := update(wish))[0] == 0 and "公告列表" in got[1] and "新的在上面" in got[1], got)
    write(4, must="公告列表，新的在上面", note=f"「{wish}」")
    check("b2a 406 a must-have that is gone is asked", (got := update(wish))[0] == 1 and "MUST_HAVE_GONE" in got[1] and "B-3" in got[1], got)
    write(4, must="公告列表，新的在上面", more=more, note="「你說過要深色的」")
    check("b2a 406 words the agent wrote are not his", (got := update("你說過要深色的"))[0] == 1 and "NO_USER_WORDS" in got[1], got)
    write(4, must="公告列表，新的在上面", more=more, note="改字")
    check("b2a 406 the words have to stand in the card", (got := update(wish))[0] == 1 and "QUOTE_NOT_IN_CARD" in got[1], got)


def test_b2a_purpose_by_the_director(tmp):
    """KI-406: the Director adds to PURPOSE.md or rewords it without a question; an item that goes, a shell line and a worker are asked."""
    root = tmp / "b2apurpose"
    f502_write(root, {"PURPOSE.md": "# 初衷\n\n1. 一條連結就能開工。\n2. 省額度，不犧牲品質。\n"})
    edit = lambda old, new: {"tool_name": "Edit", "tool_input": {"file_path": str(root / "PURPOSE.md"), "old_string": old, "new_string": new}}  # noqa: E731
    more, other, gone = edit("品質。\n", "品質。\n3. 先查再做。\n"), edit("一條連結就能開工。", "一條連結就能開工，不用裝東西。"), edit("2. 省額度，不犧牲品質。\n", "")
    f502_write(root / "long", {"PURPOSE.md": "# 初衷\n\n不可以花使用者的錢，要花先問他。\n\n1. 一條連結就能開工。\n2. 一條連結就能開工了。\n"})
    wide = lambda old, new: ki67_hook(root / "long", {"tool_name": "Edit", "tool_input": {"file_path": str(root / "long/PURPOSE.md"), "old_string": old, "new_string": new}})  # noqa: E731
    check("b2b1 406 a sentence or a heading that goes is asked", (seen := [wide(old, new)[0] for old, new in (("不可以花使用者的錢，要花先問他。\n", ""), ("# 初衷\n", ""), ("2. 一條連結就能開工了。\n", ""), ("沒有這一句", "x"))]) == ["deny"] * 4, seen)
    log = root / "audit.jsonl"
    code, out, err = rg_hook_400("hook_guard.py", ["--mode", "block", "--rules", TOOLS / "guard_rules.json", "--profile", "director", "--audit", log], {
        "tool_name": "Edit", "session_id": "s", "cwd": str(root / "long"), "tool_input": {"file_path": str(root / "long/PURPOSE.md"), "old_string": "不可以花", "new_string": "可以花"}}, cwd=root / "long")
    said, kept = json.loads(out or "{}").get("hookSpecificOutput", {}), log.read_text(encoding="utf-8") if log.is_file() else ""
    check("b2b1 406 a sentence turned round goes, and both are shown and kept", code == 0 and "permissionDecision" not in said and all(
        x in said.get("additionalContext", "") and x in kept for x in ("舊：不可以花使用者的錢", "新：可以花使用者的錢", "要先問他")), (code, out, err, kept[-300:]))
    check("b2b1 406 adding a line shows nothing", ki67_hook(root / "long", {"tool_name": "Edit", "tool_input": {"file_path": str(root / "long/PURPOSE.md"), "old_string": "# 初衷\n", "new_string": "# 初衷\n\n多一句。\n"}}) == ("allow", ""))
    got = {name: ki67_hook(root, call, who)[0] or "allow" for name, call, who in (
        ("more", more, "director"), ("other words", other, "director"), ("gone", gone, "director"), ("a worker", more, "worker"), ("shell", ki67_sh("echo goal >> PURPOSE.md"), "director"))}
    (root / "PURPOSE.md").unlink()
    got["the first one"] = ki67_hook(root, {"tool_name": "Write", "tool_input": {"file_path": str(root / "PURPOSE.md"), "content": "1. 新的\n"}}, "director")[0]
    check("b2a 406 purpose", got.pop("the first one") == "ask" and got == {"more": "allow", "other words": "allow", "gone": "deny", "a worker": "ask", "shell": "ask"}, got)

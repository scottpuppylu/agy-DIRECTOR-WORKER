"""6.1.0 KI-529: what DW and the project already have is put before the model at the moment it is of use. What counts is what the host hands to the
model (hookSpecificOutput.additionalContext, or the plain words of a session's start), not what a hook prints."""


def u610_hook(tool, args, call, cwd):
    """(exit, the text the model gets, all of stdout) of one hook program as the host starts it."""
    done = subprocess.run([sys.executable, "-I", "-X", "utf8", str(TOOLS / tool), *map(str, args)], input=json.dumps(call), capture_output=True, encoding="utf-8",
                          errors="replace", cwd=cwd, timeout=120, env={k: v for k, v in os.environ.items() if k != "CLAUDE_CODE_SESSION_ID"})
    out = done.stdout.strip()
    if call.get("hook_event_name") == "SessionStart":
        return done.returncode, out, out + done.stderr
    try:
        return done.returncode, str((json.loads(out).get("hookSpecificOutput") or {}).get("additionalContext") or "") if out else "", out + done.stderr
    except (ValueError, AttributeError):
        return done.returncode, "", out + done.stderr  # plain words after a tool call: the user's screen, never the model


def u610_project(tmp, name, files=None, config=None):
    """A project with a DIRECTOR folder and one commit."""
    root = tmp / name
    (root / "DIRECTOR").mkdir(parents=True)
    (root / "DIRECTOR" / "director_work.json").write_text(json.dumps({"language": {"user": "zh-TW"}, **(config or {})}), encoding="utf-8")
    for rel, text in {"src/app.py": "x = 1\n", **(files or {})}.items():
        path = root / rel
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(text, encoding="utf-8")
    for words in (("init", "-q"), ("add", "-A"), ("commit", "-q", "-m", "start")):
        git225(root, *words)
    return root


def u610_after(root, tool, tool_input, **more):
    """What the model gets after this tool call, with the base's own hooks alone."""
    call = {"hook_event_name": "PostToolUse", "session_id": "s-1", "cwd": str(root), "tool_name": tool, "tool_input": tool_input, "tool_response": {"stdout": ""}, **more}
    return u610_hook("audit_log.py", ["append", "--log", root / ".git" / "audit.jsonl"], call, root)


def test_610_530_after_a_call_the_model_gets_the_reminder(tmp):
    """KI-530: a time later than now is written into a log. With the base alone the reminder was plain text, which a host shows to nobody but the user."""
    root = u610_project(tmp, "u530")
    line = "2031-05-01 10:00 PASS\n"
    code, told, out = u610_after(root, "Write", {"file_path": str(root / "DIRECTOR" / "DIRECTOR_LOG.md"), "content": line})
    check("530: the model gets H-179", code == 0 and "HINT H-179" in told, (code, out))
    code, told, out = u610_after(root, "Read", {"file_path": str(root / "src" / "app.py")})
    check("530: nothing to say is still no output at all", code == 0 and out == "", out)


def u610_have(root, asked, tools=None):
    done = subprocess.run([sys.executable, "-I", "-X", "utf8", str((tools or TOOLS) / "dw.py"), "have", asked, "--repo", str(root)], capture_output=True, encoding="utf-8",
                          errors="replace", cwd=root, timeout=120)
    return done.returncode, done.stdout + done.stderr


def test_610_532_one_question_finds_what_dw_itself_has(tmp):
    """KI-532, the case of 2026-12-27: the user said "you must keep thinking of better ways, first fix the rule"; the clause was in docs/01 all along, and
    a search of the project could not see DW's own files."""
    root = u610_project(tmp, "u532", {
        "DIRECTOR/PLAN.md": "# 計劃\n\n- 每天收工前把草地的顏色和參考照片對一次，不像就記下來\n",
        "DIRECTOR/DECISION_REGISTER.md": "# 決定\n\n| 編號 | 日期 | 決定 |\n| --- | --- | --- |\n| PO-01 | 2026-12-01 | 草地顏色以參考照片為準 |\n| PO-02 | 2026-12-02 | 停做：塑膠草地 |\n",
        "DIRECTOR/DW-5.1.0/tools/_runtime.py": "# old\n", "DIRECTOR/DW-5.1.0/tools/gate_check.py": "# old\n", "DIRECTOR/DW-5.1.0/tools/grass_old_tool.py": "# old\n",
        "DIRECTOR/DW-5.1.0/PURPOSE.md": "# 舊版\n\n草地顏色舊版規則\n", "DIRECTOR/DW-5.1.0/docs/01_old.md": "# 舊版\n\n草地顏色舊版規則\n",
        "src/grass_color.py": "x = 1\n"})
    code, out = u610_have(root, "你要一直發想，先把制度定下來")
    check("532: nothing alike in the words: said so, with the ways of working to choose from", code == 0 and "照意思挑" in out and "docs/01" in out and "dw.py dispatch" in out and len(out) < 2600, (code, out[:900]))
    code, out = u610_have(root, "動手前先發想：有沒有更好的做法")
    check("532: the clause that was there", code == 0 and "docs/01_roles_authority.md:12 " in out, (code, out[:900]))
    code, out = u610_have(root, "草地 顏色 grass_color")
    check("532: the project's rule, what the user said, the file", all(w in out for w in ("PLAN.md:3", "PO-01", "src/grass_color.py")), out[:1500])
    check("532: an older DW left in the project is not in use", "DW-5.1.0" not in out and "舊版" not in out, out[:1500])
    check("532: says what was and was not looked at", "CHECKED DW_HAVE: " in out and "NOT_CHECKED DW_HAVE: " in out and "條 DW " in out, out[-600:])
    code, out = u610_have(root, "塑膠草地 換一種")
    check("532: what the user stopped", "使用者叫停過的" in out, out[:900])
    loose = tmp / "loose" / "DIRECTOR"
    loose.mkdir(parents=True)
    for name in ("PLAN.md", "_bak_PLAN.md"):
        (loose / name).write_text("# 計劃\n\n- 草地顏色每天和照片對一次再收工\n", encoding="utf-8")
    (loose / "DIRECTOR_LOG.md").write_text("", encoding="utf-8")
    code, out = u610_have(loose.parent, "草地 顏色")
    check("532: a project folder that is no checkout; a copy put aside is not in use", "- PLAN.md:3" in out and "- _bak_PLAN.md" not in out, out[:900])
    lone = tmp / "lone"
    lone.mkdir()
    for path in [p for p in TOOLS.glob("*.*") if p.is_file() and p.name != "RULES_TEXT.jsonl"]:
        (lone / path.name).write_bytes(path.read_bytes())
    code, out = u610_have(root, "草地 顏色", lone)
    check("532: DW's text not beside the tools is said", code == 0 and "RULES_TEXT.jsonl" in out.partition("NOT_CHECKED DW_HAVE")[2], out[-500:])


def test_610_532_a_limit_reached_is_said(tmp):
    """KI-532: a walk stops at its limit; the answer said nothing of the rest."""
    have = load_tool_240("have_it")
    root = tmp / "plain"
    (root / "a").mkdir(parents=True)
    for n in range(6):
        (root / "a" / f"f{n}.txt").write_text("x", encoding="utf-8")
    have.scope.WALK_LIMIT, walk = 4, have.scope.walk
    have.scope.walk = lambda folder, limit=4: walk(folder, 4)
    result = have.look(["zebra"], None, root)
    check("532: the limit is in what was not looked at", any("第 4 個以後的檔案" in line for line in result["scope"]), result["scope"])
    check("532: and that DW itself was not", any("DW 自己的規則" in line for line in result["scope"]), result["scope"])


U610_HAVE = "總監發想制度：每件事都要先發想再動手，沒有發想紀錄不准派工"  # the words of that day


def u610_tokens(text):
    """No fewer than a model counts, by its characters: 1.4 for one of Chinese, a third for another."""
    wide = sum("\u3000" <= c <= "\uffef" for c in text)
    return round(wide * 1.4 + (len(text) - wide) / 3)


def u610_start(root, source="startup", session="s-1"):
    """What the model gets at the start (or after a compaction) with the base's own hooks."""
    call = {"hook_event_name": "SessionStart", "source": source, "session_id": session, "cwd": str(root), "transcript_path": str(root / "talk" / f"{session}.jsonl")}
    if source in ("startup", "clear"):
        return u610_hook("handoff.py", ["takeover", "--hook", "--director", root / "DIRECTOR"], call, root)
    return u610_hook("resume_inject.py", ["--file", root / "DIRECTOR" / "RESUME_STATE.md"], call, root)


def u610_work(root, tool, tool_input, session="s-1", **more):
    """What rule_hints.py gives the guard before the call: None or {"text", "stop", "key"}."""
    talk = root / "talk" / f"{session}.jsonl"
    talk.parent.mkdir(exist_ok=True)
    talk.touch()
    return load_tool_240("rule_hints").before_work(tool, tool_input, {"transcript_path": str(talk), "session_id": session, "agent_id": None, "cwd": str(root), **more})


def u610_before(root, tool, tool_input, session="s-1", **more):
    """"" or the reason the call is held back."""
    said = u610_work(root, tool, tool_input, session, **more)
    return said["text"] if said and said["stop"] else ""


def u610_event(root, event, tool, given, session="s-1"):
    """What rule_hints.py says at this hook."""
    call = {"hook_event_name": event, "session_id": session, "cwd": str(root), "tool_name": tool, "tool_input": given}
    talk = root / "talk" / f"{session}.jsonl"
    call.update({"transcript_path": str(talk)} if talk.is_file() else {})
    return u610_hook("rule_hints.py", ["event", event, "--repo", root], call, root)[2]


def u610_prompt(root, text, session="s-1"):
    """What the model gets with the user's message."""
    call = {"hook_event_name": "UserPromptSubmit", "session_id": session, "cwd": str(root), "prompt": text}
    return u610_hook("lang_check.py", ["--hook", "prompt"], call, root)[2]


def test_610_540_asked_before_it_is_written(tmp):
    """The trial of 2026-12-27 with a real model: asked after the writing, it changed one line and kept its own new set of rules. Asked before, with the
    thing itself in front of it, nothing is written yet. Once: the next writing passes."""
    root = u610_project(tmp, "u540", {"DIRECTOR/PLAN.md": "# 計劃\n\n1. 第二關的地圖\n", "AGENTS.md": "# 規則\n\n- 用繁體中文\n"})
    write = f"python - <<'EOF'\nimport pathlib\np = pathlib.Path('DIRECTOR/PLAN.md')\np.write_text(p.read_text(encoding='utf-8') + '''\n- {U610_HAVE}\n''', encoding='utf-8')\nEOF"
    told = u610_before(root, "Bash", {"command": write})
    check("540: held back, with the words of what is there", "還沒做" in told and "HINT H-540" in told and "PURPOSE.md:" in told and "先發想再動手" in told, told)
    check("540: a better way is the first way on", told.index("有更好的做法就直接寫") < told.index("用現成的") and "標成被取代" in told and "再做一次就會執行" in told, told)
    check("540: short", len(told) <= 330, (len(told), told))
    check("540: the second time it passes", u610_before(root, "Bash", {"command": write}) == "", "")
    told = u610_event(root, "PreToolUse", "Agent", {"prompt": "把地圖的制度定下來：先想有沒有更好的做法再動手，寫成規則。"}, "s-7")
    check("540: said before the work goes out", "主動發想 docs/01" in told, told)


def test_610_540_a_tool_that_is_there(tmp):
    root = u610_project(tmp, "u540t", {"AGENTS.md": "# 規則\n", "tools/build.py": '"""把遊戲打包成壓縮檔，檔名帶版本編號，放進 out 資料夾。"""\n'})
    given = {"file_path": "tools/unused_tools.py", "content": '"""哪些工具真的有在用：列出裝了卻沒跑過、多久沒用的工具。"""\nimport os\n'}
    told = u610_before(root, "Write", given)
    check("540: DW's own tool is named with what it does", "還沒做" in told and "tools/tool_use.py" in told, told)
    check("540: and passes", u610_before(root, "Write", given) == "", "")
    told = u610_before(root, "Bash", {"command": "cat > tools/pack_game.py <<'EOF'\n# 把遊戲打包成壓縮檔，檔名帶版本編號\nimport zipfile\nEOF"}, "s-3")
    check("540: the project's own tool too", "tools/build.py" in told, told)


def test_610_540_held_back_only_when_it_is_sure(tmp):
    """The one wrong stop in 918 replayed writes: a tool that starts the guard sooner was taken for the one that starts it safely. It is said, and nothing waits; the same tool
    in other words waits, and the passages that both hold are shown."""
    safe = '"""safe_hook_guard.py: starts hook_guard.py with the same options, and stands in for it when it is broken."""\n'
    root = u610_project(tmp, "u540s", {"AGENTS.md": "# 規則\n", "tools/safe_hook_guard.py": safe, "tools/build.py": '"""把遊戲打包成壓縮檔，檔名帶版本編號，放進 out 資料夾。"""\n'})
    fast = {"file_path": "tools/fast_start.py", "content": '"""fast_start.py: a hook that starts sooner, with the same checks and the same answers."""\n'}
    pack = {"file_path": "tools/pack_game.py", "content": '"""打包遊戲成壓縮檔，檔名帶版本編號。"""\n'}

    def wrong(name, old="", new=""):
        have = mutant(TOOLS / "have_it.py", [(old, new)], "u540s") if old else load_tool_240("have_it")
        if have is None:
            return None
        found = lambda given: have.there_already(have.about_to(given, "", str(root), root / "DIRECTOR", root), root / "DIRECTOR", root)  # noqa: E731
        near, same = found(fast), found(pack)
        return [] if not (near and near[2]) and same and same[2] and same[1][0][0] == "tools/build.py" else [name, near, same]
    check("540s: alike is not the same", not (left := wrong("as it is")), left)
    left = wrong("never sure", "sum(p in like[0][1][3].lower() for p in mine) >= 0.5 * len(mine)", "False")
    if left is not None:
        killed("540s nothing is sure", left)
    said = u610_work(root, "Write", fast, "s-8")
    check("540s: no stop", not said or not said["stop"], said)
    told = u610_before(root, "Write", pack, "s-9")
    lost = u610_work(root, "Write", pack, "s-10", transcript_path=str(root / "gone.jsonl"))
    check("540s: a conversation nobody can remember: nothing is held, and it does not say so", lost and not lost["stop"] and "沒有停" in lost["text"] and "再做一次" not in lost["text"], lost)
    check("540s: why, in the words of both", "兩邊都寫到" in told and "檔名帶版本編號" in told.partition("兩邊都寫到")[2] and "tools/build.py" in told, told)


def test_610_540_what_is_not_held_back(tmp):
    root = u610_project(tmp, "u540n", {"DIRECTOR/PLAN.md": f"# 計劃\n\n1. 第二關的地圖\n2. {U610_HAVE}\n", "AGENTS.md": "# 規則\n\n- 用繁體中文\n",
                                       "DIRECTOR/DECISION_REGISTER.md": "# 決定\n", "DIRECTOR/RESUME_STATE.md": "PROGRESS: x\n", "tools/build.py": "x = 1\n"})
    calls = {
        "a rule of the project's own": ("Bash", {"command": "echo '- 所有美術檔名用小寫加底線，每次改地圖要一起改小地圖' >> AGENTS.md"}),
        "code of the product": ("Write", {"file_path": "src/think.py", "content": f'"""{U610_HAVE}"""\n'}),
        "a page of the product": ("Write", {"file_path": "docs/story.md", "content": f"{U610_HAVE}\n"}),
        "how things stand": ("Bash", {"command": f"echo '- {U610_HAVE}' >> DIRECTOR/RESUME_STATE.md"}),
        "what the user decided": ("Bash", {"command": f"echo '| PO-02 | {U610_HAVE} |' >> DIRECTOR/DECISION_REGISTER.md"}),
        "the line that is changed": ("Edit", {"file_path": "DIRECTOR/PLAN.md", "old_string": f"2. {U610_HAVE}", "new_string": f"2. {U610_HAVE}，小修正除外"}),
        "one that points to what is there": ("Bash", {"command": f"echo '- {U610_HAVE}（照 PLAN.md、docs/01_roles_authority.md 和 PURPOSE.md）' >> AGENTS.md"}),
        "a tool that is changed": ("Edit", {"file_path": "tools/build.py", "old_string": "x = 1", "new_string": "# 找出蓋好的保護機制哪些沒接上、沒有人用\nx = 1"}),
        "a new tool of the product": ("Write", {"file_path": "tools/map_convert.py", "content": '"""把地圖檔轉成遊戲用的格式，檢查每一格都走得到。"""\n'}),
        "looking for it": ("Bash", {"command": f"grep -rn '{U610_HAVE}' DIRECTOR/PLAN.md AGENTS.md"}),
        "the list from DW's own form": ("Write", {"file_path": "DIRECTOR/IDEAS.md", "content": "# IDEAS（還沒變成工單的點子；採用時開工單，在狀態欄寫工單編號）\n"}),
    }
    for n, (what, (tool, given)) in enumerate(calls.items()):
        told = u610_before(root, tool, given, f"n-{n}")
        check(f"540: {what} is not held back", told == "", told)


def u610_talk(root, session, *said):
    """A conversation the user opened."""
    path = root / "talk" / f"{session}.jsonl"
    path.parent.mkdir(exist_ok=True)
    path.write_text("".join(json.dumps({"type": "user", "timestamp": "2026-12-27T01:00:00Z", "message": {"role": "user", "content": text}}, ensure_ascii=False) + "\n" for text in said), encoding="utf-8")


U610_ASK = "把第二關的地圖做出來，入口放在左下角，出口放在右上角，中間要有三條路可以走，做完把截圖放到 out 資料夾，回報哪些地方還沒做完，用繁體中文寫。"


def test_610_540_before_work_is_handed_over(tmp):
    """KI-531, L-067: held back only when the same work went out before. An order that is not there or that nobody checked: said, never a stop."""
    root = u610_project(tmp, "u540d", {"DIRECTOR/PLAN.md": "# 計劃\n", "DIRECTOR/DIRECTOR_LOG.md": "# 紀錄\n\nDISPATCH WO-3 rev=1\n",
                                       "DIRECTOR/orders/WO-7_map.md": "# WO-7 地圖第二關\n\nWORK_ORDER_ID: WO-7\n", "DIRECTOR/orders/WO-3_old.md": "# WO-3 舊的\n"})
    u610_talk(root, "s-1", "開始吧")
    hand = {"description": "做地圖", "prompt": f"做 WO-7。{U610_ASK}", "subagent_type": "general-purpose"}
    check("540: an order nobody checked goes out", u610_before(root, "Agent", hand) == "", "")
    event = lambda given: u610_event(root, "PreToolUse", "Agent", given, "s-9")  # noqa: E731
    told = event(hand)
    check("540: and is told so (KI-531)", "H-405" in told and "WO-7 還沒做派工前檢查" in told, told)
    told = u610_before(root, "Agent", {**hand, "description": "again"}, "s-2")
    check("540: the same work a second time, with when it went out", "交辦過一樣的事" in told and "WO-7" in told and u610_tokens(told) <= 220, told)
    check("540: the same call passes", u610_before(root, "Agent", {**hand, "description": "again"}, "s-2") == "", "")
    given = {"prompt": "做 WO-55，照工單做，做完回報。"}
    check("540: an order that is not there is said, and goes out", u610_before(root, "Agent", given, "s-6") == "" and "WO-55 沒有工單檔" in event(given), "")
    for what, given in (("one that went out before", {"prompt": "接著 WO-3 上次停的地方，先看它的交接，再把沒做完的兩項做完。" + "做完在同一個檔案補一行結果。" * 4}),
                        ("one that only reads", {"prompt": "找出哪些檔案用到舊的字型名稱，列出檔名和行號，不要改任何東西。" * 3, "subagent_type": "Explore"}),
                        ("work with no order", {"prompt": "幫主角做一副新的手套，皮革材質，五指分開，放進資產資料夾，再接到角色的手上，截兩張近照。做完列出改了哪些檔。"}),
                        ("research", {"prompt": "研究三個開源的輸入法怎麼處理聯想，各試一次，整理成比較表，最後提三個我們沒想過的做法。" * 2})):
        told = u610_before(root, "Agent", given, "s-4")
        check(f"540: {what} goes out", told == "", told)


def test_610_540_more_than_was_asked_holds_nothing_back(tmp):
    """The user, 2026-12-27: held back only for what is wrong; doing more is not held back."""
    root = u610_project(tmp, "u540m", {"DIRECTOR/PLAN.md": "# 計劃\n", "DIRECTOR/orders/WO-1.md": "# WO-1 選單\n\nWORK_ORDER_ID: WO-1\nSCOPE: src/menu.py\n", "DIRECTOR/DIRECTOR_LOG.md": "DISPATCH WO-1 rev=1\n",
                                       "DIRECTOR/PO_PENDING.md": "# 待決\n", "adr/0001.md": "# 存檔格式\n"})
    u610_talk(root, "m-1", "把選單做好")
    long = "每一關存一列，欄位有時間、位置、分數和道具；讀檔時一次讀進來，改動先記在記憶體，離開時才寫回去。" * 8
    for what, tool, given in (("a file no order names", "Edit", {"file_path": str(root / "src" / "app.py"), "old_string": "x = 1", "new_string": "x = 2"}),
                              ("another mistake mended on the way", "Bash", {"command": "sed -i 's/teh/the/' README.md && python -m pytest -q"}),
                              ("a new design", "Write", {"file_path": str(root / "adr" / "0002.md"), "content": f"# 存檔改用資料庫\n\n{long}"}),
                              ("an idea", "Write", {"file_path": str(root / "DIRECTOR" / "IDEAS.md"), "content": f"# 點子\n\n- {U610_HAVE}\n- 用風向決定草的方向\n"}),
                              ("a try-out", "Write", {"file_path": str(root / "prototype" / "wind.py"), "content": '"""試做：風把球吹歪"""\n'}),
                              ("words of the game", "Write", {"file_path": str(root / "assets" / "story.md"), "content": f"# 開場\n\n{U610_HAVE}\n"}),
                              ("a question for the user", "Edit", {"file_path": str(root / "DIRECTOR" / "PO_PENDING.md"), "old_string": "# 待決", "new_string": "# 待決\n\n| 1 | 主角的帽子要哪一頂 |"})):
        told = u610_before(root, tool, given, "m-1")
        check(f"540: {what}", told == "", told)


U610_HIS = ("# 決定\n\n| 編號 | 日期 | 種類 | PO 原話 | 規則 | DECIDED_BY |\n| --- | --- | --- | --- | --- | --- |\n"
            "| PO-01 | 2026-12-01 | 原則 | 比分面板固定放在左上角不要動 | 比分面板固定放在左上角，不要移動 | PO |\n"
            "| PO-02 | 2026-12-02 | 原則 | 草地顏色照參考照片 | 草地顏色照參考照片，不要自己調亮 | PO |\n")


def test_610_540_what_goes_against_his_words(tmp):
    """His words stand beside what is about to be done; whether they are opposed is read, not guessed; his newest word counts."""
    root = u610_project(tmp, "u540h", {"DIRECTOR/PLAN.md": "# 計劃\n", "DIRECTOR/DECISION_REGISTER.md": U610_HIS})
    u610_talk(root, "h-1", "繼續做")
    register = str(root / "DIRECTOR" / "DECISION_REGISTER.md")
    change = {"file_path": register, "old_string": "比分面板固定放在左上角，不要移動", "new_string": "比分面板放在右下角"}
    told = u610_before(root, "Edit", change, "h-1")
    check("540: a decision of his is about to be changed", "H-542" in told and "PO-01" in told and "左上角" in told and "先問他" in told and "右下角" in told, told)
    check("540: short", u610_tokens(told) <= 220, u610_tokens(told))
    check("540: read, and it passes", u610_before(root, "Edit", change, "h-1") == "", "")
    plan = {"file_path": str(root / "DIRECTOR" / "PLAN.md"), "content": "# 計劃\n\n- 比分面板移到畫面右下角，不要固定在左上角\n"}
    told = u610_before(root, "Write", plan, "h-2")
    check("540: a plan beside what he said", "H-542" in told and "PO-01" in told, told)
    root = u610_project(tmp, "u540h2", {"DIRECTOR/PLAN.md": "# 計劃\n", "DIRECTOR/DECISION_REGISTER.md": U610_HIS.replace("| 比分面板固定放在左上角，不要移動 |", "| 比分面板固定放在左上角，不要移動 SUPERSEDED_BY PO-03 |")
                                        + "| PO-03 | 2026-12-20 | 原則 | 面板改到右下角 | 比分面板移到畫面右下角，不要固定在左上角 | PO |\n"})
    u610_talk(root, "h-3", "繼續做")
    told = u610_before(root, "Write", {**plan, "file_path": str(root / "DIRECTOR" / "PLAN.md")}, "h-3")
    check("540: he changed his mind since: his newest word counts", told == "", told)
    root = u610_project(tmp, "u540h3", {"DIRECTOR/PLAN.md": "# 計劃\n", "DIRECTOR/DECISION_REGISTER.md": U610_HIS + "| PO-04 | 2026-12-03 | 決定 | 停做：塑膠草地 | | PO |\n"})
    u610_talk(root, "h-4", "比分面板移到右下角好了，不要固定在左上角")
    told = u610_before(root, "Write", {**plan, "file_path": str(root / "DIRECTOR" / "PLAN.md")}, "h-4")
    check("540: he said it just now", told == "", told)
    told = u610_before(root, "Agent", {"prompt": "把外野換成塑膠草地，顏色再亮一點，做完截三張圖。"}, "h-5")
    check("540: work he stopped", "H-542" in told and "停做：塑膠草地" in told, told)


def test_610_540_a_yes_to_one_thing_is_none_to_another(tmp):
    """H-185S: not whether somebody thought of it but whether he agreed: doing it again is no yes. Only his own message is."""
    root = u610_project(tmp, "u540y", {"DIRECTOR/PLAN.md": "# 計劃\n"}, {"runtime": {"hints": {"approval_patterns": [r"^\s*send_report\b"]}}})
    talk = root / "talk" / "y-1.jsonl"
    talk.parent.mkdir(exist_ok=True)
    row = lambda ident, role, text: json.dumps({"type": role, "uuid": ident, "timestamp": "2026-12-27T01:00:00Z", "sessionId": "y-1", "origin": {"kind": "human"} if role == "user" else None,  # noqa: E731
                                                "message": {"role": role, "content": text}}, ensure_ascii=False) + "\n"
    talk.write_text(row("user-0001", "user", "週報寄給小組就好") + row("asst-0001", "assistant", "老闆那邊也可以寄"), encoding="utf-8")

    def approve(ident, action):
        return subprocess.run([sys.executable, "-I", "-X", "utf8", str(TOOLS / "rule_hints.py"), "approve", "--message", ident, "--action", action, "--transcript", str(talk),
                               "--state-dir", str(root / "DIRECTOR" / ".dw_state")], capture_output=True, encoding="utf-8", errors="replace", cwd=root)
    check("540y: nothing was ever agreed to: other checks hold it", u610_before(root, "Bash", {"command": "send_report team"}, "y-1") == "", "")
    done = approve("user-0001", "send_report team")
    check("540y: his message is kept", done.returncode == 0, done.stdout + done.stderr)
    check("540y: within what he said", u610_before(root, "Bash", {"command": "send_report team"}, "y-1") == "", "")
    told = u610_before(root, "Bash", {"command": "send_report boss"}, "y-1")
    check("540y: his words, what is to be done, what is more", all(w in told for w in ("週報寄給小組就好", "send_report boss", "多出來的：boss", "問他", "其他工作照做")), told)
    for what, command in (("again", "send_report boss"), ("in a shell of its own", "bash -c 'send_report boss'"), ("behind another command", "cd out && send_report boss"), ("in two steps", "send_report team; send_report boss")):
        check(f"540y: {what}: still waits", "多出來的" in u610_before(root, "Bash", {"command": command}, "y-1"), command)
    check("540y: a subagent waits too", "多出來的" in u610_before(root, "Bash", {"command": "send_report boss"}, "y-1", agent_id="ag-1"), "")
    one, two = (u610_work(root, "Bash", {"command": "send_report boss"}, "y-1")["key"] for _ in "ab")
    check("540y: the guard says a key once: this one is never the same", one != two, (one, two))
    for ident in ("asst-0001", "user-0099"):
        done = approve(ident, "send_report boss")
        check(f"540y: {ident} is no word of his", done.returncode == 1 and "APPROVAL_NOT_KEPT" in done.stdout, done.stdout + done.stderr)
    subprocess.run([sys.executable, "-I", "-X", "utf8", str(TOOLS / "rule_hints.py"), "approve", "--action", "send_report boss", "--words", "老闆也寄", "--scope", "這次", "--source", "PO", "--state-dir",
                    str(root / "DIRECTOR" / ".dw_state")], capture_output=True, cwd=root)
    told = u610_before(root, "Bash", {"command": "send_report boss"}, "y-1")
    check("540y: words he never said cover nothing", "找不到他說過那句" in told, told)
    with open(talk, "a", encoding="utf-8") as fh:
        fh.write(row("user-0002", "user", "好，老闆那邊也寄一份"))
    check("540y: he said yes: kept, and it runs", approve("user-0002", "send_report boss").returncode == 0 and u610_before(root, "Bash", {"command": "send_report boss"}, "y-1") == "", "")
    for what, command in (("a file in the project", "echo hi > notes.txt"), ("the tests", "python -m pytest"), ("a commit", "git commit -am x")):
        check(f"540y: {what} never waits", u610_before(root, "Bash", {"command": command}, "y-1") == "", command)


def test_610_540_said_before_the_writing_not_at_the_end(tmp):
    """What a file of the records will show is said before it is written, not when the round is over; and not a second time after it."""
    root = u610_project(tmp, "u540w", {"DIRECTOR/PLAN.md": "# 計劃\n", "DIRECTOR/RESUME_STATE.md": "PROGRESS: x\n\n## TODO\n\n- [ ] 地圖\n- [ ] 換字型\n", "adr/0001.md": "# 存檔\n"})
    given = {"file_path": str(root / "DIRECTOR" / "RESUME_STATE.md"), "old_string": "- [ ] 換字型", "new_string": "- [-] 換字型"}
    told = u610_event(root, "PreToolUse", "Edit", given)
    check("540: an item about to be dropped without a reason", "TODO" in told and "換字型" in told, told)
    given = {"file_path": str(root / "DIRECTOR" / "DIRECTOR_LOG.md"), "content": "- PO 說要先做選單\n"}
    told = u610_event(root, "PreToolUse", "Write", given)
    check("540: a sentence about the user is not asked about for its words (6.2.0)", "先做選單" not in told, told)
    check("540: nothing is written yet, and it is not said again afterwards", not (root / "DIRECTOR" / "DIRECTOR_LOG.md").exists() and "PO_FILE" not in u610_event(root, "PostToolUse", "Write", given), "")
    long = "每一關存一列，欄位有時間、位置、分數和道具；讀檔時一次讀進來，改動先記在記憶體，離開時才寫回去。" * 8
    for rule, given in (("H-179", {"file_path": str(root / "DIRECTOR" / "DIRECTOR_LOG.md"), "content": "2031-05-01 10:00 PASS\n"}),
                        ("H-183", {"file_path": str(root / "DIRECTOR" / "PO_PENDING.md"), "content": "# 待決\n\n| 1 | 主角的帽子要哪一頂 |\n"}),
                        ("H-403", {"file_path": "DIRECTOR/DECISION_REGISTER.md", "content": f"# 決定\n\n{long}\n"})):
        u610_talk(root, f"w-{rule}", "繼續做")
        told = u610_event(root, "PreToolUse", "Write", given, f"w-{rule}")
        check(f"540: {rule} before the writing", f"HINT {rule}" in told, told)
        check(f"540: {rule} once", f"HINT {rule}" not in u610_event(root, "PostToolUse", "Write", given, f"w-{rule}"), "")
    for _ in range(8):
        u610_event(root, "PostToolUse", "SendMessage", {"message": "x"}, "w-9")
    check("540: the message over the limit, before it goes out", "H-178M" in u610_event(root, "PreToolUse", "SendMessage", {"message": "x"}, "w-9"), "")
    (root / "DIRECTOR" / ".dw_state").mkdir(exist_ok=True)
    late = [{"id": "wake-5h", "at": "2020-01-01T10:00:00+08:00", "by": "x", "done": False}]
    (root / "DIRECTOR" / ".dw_state" / "wake_timers.json").write_text(json.dumps({"timers": late}), encoding="utf-8")
    code, start, out = u610_start(root)
    check("540: a timer nobody closed is said at the start", code == 0 and "TIMER_OVERDUE" in start, out)


def test_610_540_a_new_reminder_says_its_moment(tmp):
    """One list, at the head of rule_hints.py: a reminder that is not in it, or stands there without a moment, turns the rule check red."""
    registry = ki_tool_module("rules_registry", "sw610")
    check("540: the list is whole", registry.unsaid_moments(TOOLS.parent) == [], registry.unsaid_moments(TOOLS.parent))
    (tmp / "sw" / "tools").mkdir(parents=True)
    source = (TOOLS / "rule_hints.py").read_text(encoding="utf-8")
    hints = tmp / "sw" / "tools" / "rule_hints.py"
    for what, text in (("not in the list", source), ("in it without a moment", source.replace("  H-182   182 ", "  H-999   999   a new one\n  H-182   182 ", 1))):
        hints.write_text(text + '\nNEW = ("H-999", "a new one")\n', encoding="utf-8")
        check(f"540: a new reminder {what}", [p[:24] for p in registry.unsaid_moments(tmp / "sw")] == ["REMINDER_NO_MOMENT H-999"], registry.unsaid_moments(tmp / "sw"))


def test_610_542_what_he_said_comes_first(tmp):
    """KI-542: he had to say the same principle five times: it was written down and never shown at the time it was of use."""
    his = ("# 決定\n\n| 編號 | 日期 | 種類 | PO 原話 | 規則 | DECIDED_BY |\n| --- | --- | --- | --- | --- | --- |\n"
           "| PO-07 | 2026-12-24 | 原則 | 瑣碎的事你自己定，重大的事才來找我 | 瑣事自己定，大事才問 | PO |\n"
           "| PO-08 | 2026-12-24 | 決定 | 草地顏色照參考照片 | 草地顏色照參考照片，不要自己調亮 | PO |\n")
    root = u610_project(tmp, "u542", {"DIRECTOR/PLAN.md": "# 計劃\n", "DIRECTOR/DECISION_REGISTER.md": his})
    cli = lambda name, *args: subprocess.run([sys.executable, "-I", "-X", "utf8", str(TOOLS / name), *args], capture_output=True, encoding="utf-8", errors="replace", cwd=root)  # noqa: E731
    event = lambda tool, given, session: u610_event(root, "PreToolUse", tool, given, session)  # noqa: E731
    told = event("Agent", {"prompt": "設計一套檢查流程：每一步列出瑣碎的事和重大的事要找誰，寫成文件。"}, "q-1")
    check("542: his words with the date when work is handed over", "H-544" in told and "瑣碎的事你自己定" in told and "2026-12-24" in told and "PO-07" in told, told)
    told = event("Agent", {"prompt": "把音效檔轉成單聲道。"}, "q-2")
    check("542: nothing of his is about it: quiet", "H-544" not in told, told)
    done = cli("have_it.py", "again", "PO-07")
    check("542: said again: counted", done.returncode == 0 and "times=2" in done.stdout, done.stdout + done.stderr)
    check("542: no such row", cli("have_it.py", "again", "PO-99").returncode == 2, "")
    start = u610_start(root, "startup", "q-3")
    check("542: what he had to say twice stands first at a start", "常用原則" in start[1] and start[1].index("PO-07") < start[1].index("PO-08") and start[1].count("PO-07") == 1, start[1][:1500])
    told = event("Agent", {"prompt": "把音效檔轉成雙聲道。"}, "q-4")
    check("542: work that nothing of his is about: not a word", "H-544" not in told, told)
    said = subprocess.run([sys.executable, "-I", "-X", "utf8", "-c", f"import sys; sys.path.insert(0, {str(TOOLS)!r}); sys.stdout.reconfigure(encoding='utf-8'); import request_ledger as r; "
                           f"print(r.said_before({str(root / 'DIRECTOR')!r}, '跟你說過了瑣碎的事你自己定，重大的事才來找我')); print(r.said_before({str(root / 'DIRECTOR')!r}, '幫我把字放大'))"],
                          capture_output=True, encoding="utf-8", errors="replace").stdout.splitlines()
    check("542: he says it once more: where it stood, why it was of no use, what else", len(said) == 2 and all(w in said[0] for w in ("PO-07", "DECISION_REGISTER.md:5", "為什麼沒用上", "同類的一起改", "again PO-07")), said)
    check("542: another message: quiet", said[-1:] == ["None"], said)
    told = u610_prompt(root, "跟你說過了瑣碎的事你自己定，重大的事才來找我", "q-5")
    check("542: and it reaches the model with his message", "HINT H-343" in told and "PO-07" in told and len(told.partition("現成的：")[0]) < 700, told)
    # case 7: asked to design something, his words come before the design begins
    told = u610_prompt(root, "幫我設計一套檢查流程，哪些瑣碎的事自己定、哪些重大的事才問", "q-6")
    check("542: with his request, before anything is made", "PO-07" in told and "瑣事自己定" in told, told)
    check("542: a message nothing is about", "HINT" not in u610_prompt(root, "音效改成單聲道", "q-7"), u610_prompt(root, "音效改成單聲道", "q-8"))
    # the plainest table of decisions, as a small project keeps it: number, date, decision
    plain = u610_project(tmp, "u542p", {"DIRECTOR/DECISION_REGISTER.md": "# 決定\n\n| 編號 | 日期 | 決定 |\n|---|---|---|\n| PO-03 | 2026-12-24 | 「瑣碎的事你自己定，重大的事才來找我」 |\n| DD-01 | 2026-12-24 | 地圖用方格 |\n"})
    told = u610_prompt(plain, "幫我設計一套檢查流程", "q-1")
    check("542: case 7, a request that shares no word with it: his principle is there before the design", "PO-03" in told and "瑣碎的事你自己定" in told and "DD-01" not in told, told)
    ended = "<task-notification>\n<status>completed</status>\n</task-notification>"
    first, second = u610_prompt(root, ended, "q-9"), u610_prompt(root, ended, "q-9")
    check("Q39: background work ended: say so to him, once", "主動跟使用者說一句" in first and "主動跟使用者說一句" not in second, (first, second))


def u610_rules():
    return load_tool_240("rule_hints")


def test_610_542_one_text_with_a_limit(tmp):
    """KI-542: four things have something to say at one call: one text, three sentences, 300 characters, what goes against his words first; a sentence once in a conversation."""
    rules, state = u610_rules(), tmp / "one" / ".dw_state"
    rows = [("H-541", "這種工作要量兩次" + "，" + "字" * 60, "K-1"), ("H-544", "他說過「顏色照照片」（PO-02，2026-12-02）" + "字" * 40, "PO-02"), ("H-405", "WO-7 還沒做派工前檢查", ""),
            ("H-542", "他說過「不要移動」；這次是「移動面板」", "PO-01"), ("H-529", "PLAN.md 多了一段" + "字" * 90, "")]
    said = rules.one_text(state, "s", rows, "做地圖")
    check("542: against his words, wrong, then what is there", said.index("不要移動") < said.index("派工前檢查") < said.index("顏色照照片"), said)
    check("542: the limit", len(said) <= 300 and "另有 2 條：dw.py have" in said, (len(said), said))
    again = rules.one_text(state, "s", rows, "做地圖")
    check("542: a sentence comes once, what goes against his words each time", "不要移動" in again and "顏色照照片" not in again and "派工前檢查" not in again, again)
    check("542: nothing left, nothing said", rules.one_text(state, "s", rows[2:3]) == "" and rules.one_text(state, "s", []) == "", "")
    rules.said_anew(state, "s")
    check("542: a compaction begins again", "派工前檢查" in rules.one_text(state, "s", rows[2:3]), "")
    many = [(f"H-54{n % 4 + 1}", f"第 {n} 句" + "字" * (n * 7 % 200), str(n)) for n in range(200)]
    check("542: ten times the rows, no longer text", all(len(rules.one_text(state, f"m{n}", many[n:n + k], "x" * 500)) <= 300 for n in range(0, 150, 7) for k in (1, 5, 50)), "")


def test_610_543_what_a_tool_prints_has_a_limit(tmp):
    """KI-543: a tool prints 1,500 characters at most: its result first, what is wrong or to do next whole, the rest in a file; programs get all of it."""
    run_time = load_tool_240("_runtime")
    text = "".join(f"row {n} ok\n" for n in range(900)) + "FAIL row 77: " + "why " * 40 + "\n" + "".join(f"row {n} ok\n" for n in range(900)) + "NEXT run the check again\nRESULT: FAIL rows=1801\n"
    said = run_time.shorter(text, "out/x.txt")
    check("543: the result first, the failure and the next step whole", said.startswith("RESULT: FAIL rows=1801\nFAIL row 77: " + "why " * 40) and "NEXT run the check again" in said and "out/x.txt" in said, said[:400])
    check("543: 1,500 characters", len(said) <= 1500, len(said))
    grown = [len(run_time.shorter("".join(f"row {n} ok\n" + (f"FAIL {n} is wrong\n" if n % 9 == 0 else "") for n in range(k)) + "END\n", "out/x.txt")) for k in (1000, 10000, 100000)]
    check("543: ten times the data, no longer text", max(grown) <= 1500, grown)
    short = "a\nb\n"
    check("543: a short one is left alone", run_time.shorter(short, "x") == short, "")
    root = u610_project(tmp, "u543", {"DIRECTOR/ANTI_REPEAT_INDEX.md": "# 索引\n\n| 編號 | 結論 | 出處(檔:行) | 範圍 |\n|---|---|---|---|\n" + "".join(f"| AR-{n:03d} | 【使用者】第 {n} 件事照他說的做{'字' * 20} | a.md:{n} | x |\n" for n in range(1, 301))})
    plain = {k: v for k, v in os.environ.items() if k not in ("DW_WHOLE_OUT", "CI", "CLAUDE_CODE_SESSION_ID", "DW_SESSION_ID", "CODEX_THREAD_ID")}

    def told(**env):
        return subprocess.run([sys.executable, "-I", "-X", "utf8", str(TOOLS / "have_it.py"), "told"], capture_output=True, encoding="utf-8", errors="replace", cwd=root, env={**plain, **env})
    done = told(DW_SESSION_ID="s-1")
    place = re.search(r"全文 \d+ 行在 (\S+?\.txt)", done.stdout)
    check("543: a tool of the project", done.returncode == 0 and len(done.stdout) <= 1500 and place and "第 300 件事" in pathlib.Path(place[1]).read_text(encoding="utf-8"), done.stdout[-600:] + done.stderr)
    second = told(DW_SESSION_ID="s-1").stdout
    check("543: the same again is one line", "和上次印的一樣" in second and len(second) < 700, second)
    check("543: another conversation gets it", "和上次印的一樣" not in told(DW_SESSION_ID="s-2").stdout, "")
    check("543: a program gets all of it", len(told(DW_WHOLE_OUT="1").stdout) > 5000, "")
    for _ in range(3):
        told(DW_SESSION_ID="s-3")
    check("543: the files do not pile up", len(list((root / "DIRECTOR" / ".dw_state" / "out").glob("*.txt"))) <= run_time.OUT_FILES + 1, "")
    for name in ("have_it", "dw", "request_ledger", "rule_hints", "rules_registry", "handoff", "gate_check", "release"):
        check(f"543: {name}.py goes out that way", "within(main" in (TOOLS / f"{name}.py").read_text(encoding="utf-8"), name)


def test_610_542_every_request_has_an_end_at_release(tmp):
    """KI-542: written down, said to be done, and a later change turned it back: the version for the user does not go out, and his words are printed. An ordinary look only tells."""
    root = p520_project(tmp / "u542r", {"src/ask.txt": "ask = big things only\n", "tests/ask.py": "import pathlib, sys\nsys.exit('big things only' not in pathlib.Path('src/ask.txt').read_text())\n",
                                        "DIRECTOR/DECISION_REGISTER.md": U610_HIS, "DIRECTOR/review.md": "看過了：第 3 頁沒有\n"})
    module, director = load_tool_240("request_ledger"), root / "DIRECTOR"
    good = "檢查 `python tests/ask.py`"

    def stops(state, proof, prove=True, due=""):
        _write_text(director / "REQUESTS.md", "# 要求\n\n| 編號 | 要求 | 在成品裡怎麼看到 | 狀態 | 證據 | 負責人 | 期限 |\n|---|---|---|---|---|---|---|\n"
                    f"| R-1 | 瑣碎的事你自己定 | 小問題不問 | {state} | {proof} | 甲 | {due} |\n")
        p520_git(root, "add", "-A")
        p520_git(root, "commit", "-q", "--allow-empty", "-m", "x")
        found = module.look(director, None, root, "HEAD", run=prove, prove=prove, words=False)
        return [c for c in found["stops"] if c.startswith("REQUEST_")], "\n".join(found["lines"])
    check("542r: a check that runs again", stops("已生效", good)[0] == [], stops("已生效", good))
    check("542r: somebody looked and wrote it down", stops("已生效", "看過成品，紀錄 review.md")[0] == [], "")
    got = stops("已生效", "我確定做好了")
    check("542r: only a word that it is done", got[0] == ["REQUEST_NOT_PROVED"] and "瑣碎的事你自己定" in got[1], got)
    check("542r: an ordinary look does not stop", stops("已生效", "我確定做好了", prove=False)[0] == [], "")
    check("542r: not done, nobody asked him", stops("未生效", "", due="2099-01-01")[0] == ["REQUEST_NOT_AGREED"], "")
    check("542r: he agreed that it waits", stops("未生效", "他同意延後 PO-02", due="2099-01-01")[0] == [], "")
    check("542r: his later words took its place", stops("不做", "被 PO-01 取代")[0] == [], "")
    check("542r: put aside without him", stops("不做", "太麻煩")[0] == ["REQUEST_NOT_AGREED"], "")
    _write_text(root / "src/ask.txt", "ask = everything\n")
    got = stops("已生效", good)
    check("542r: done, and a later change turned it back", "REQUEST_CHECK_FAILED" in got[0], got)
    have = load_tool_240("have_it")
    near = have.his_about_file(director, root, root / "src/ask.txt")
    _write_text(director / "REQUESTS.md", (director / "REQUESTS.md").read_text(encoding="utf-8").replace("小問題不問", "src/ask.txt 只列大事"))
    near = have.his_about_file(director, root, root / "src/ask.txt")
    check("542r: his request that this file is about, also when it is done", [r[0] for r in near] == ["R-1"] and have.his_about_file(director, root, root / "src/b.txt") == [], near)
    have.said_again(director, "PO-01")
    check("542r: how often he had to say it again", module.said_again_times(director, root)[0] == 1, module.said_again_times(director, root))
    p520_git(root, "tag", "-f", "v9.9.0")


def test_610_544_no_git_what_is_written_over_is_kept(tmp):
    """KI-541, KI-544: a folder without git is no reason to stop; then nothing brings a file back that is written over, so the program keeps the version of before."""
    ways = {"Write": ("Write", {"file_path": "notes.txt", "content": "new"}), "Edit": ("Edit", {"file_path": "notes.txt", "old_string": "old", "new_string": "new"}), "a redirection": ("Bash", {"command": "echo new > notes.txt"}),
            "a copy over it": ("Bash", {"command": "cp other.txt notes.txt"}), "a move into its folder": ("Bash", {"command": "mv in/notes.txt ."}),
            "a script": ("Bash", {"command": "python - <<'EOF'\nopen('notes.txt', 'w').write('new')\nEOF"})}
    hints, common = load_tool_240("rule_hints"), load_tool_240("_common")

    def plain(name, files):
        root = u610_project(tmp, name, files)
        (root / ".git").rename(root / "was_git")
        return root
    for n, (what, (tool, given)) in enumerate(ways.items()):
        root = plain(f"u544_{n}", {"notes.txt": "old words\n", "other.txt": "x\n", "in/notes.txt": "y\n"})
        said = [u610_work(root, tool, given, "n-1"), u610_work(root, tool, given, "n-1")]
        kept = [e for e in common.trash_entries(root) if pathlib.PurePath(e["original"]).name.startswith("notes.txt.old-")]
        check(f"544 {what}: goes on unasked, one old version", said == [None, None] and len(kept) == 1, (said, kept))
        (root / "notes.txt").write_text("new", encoding="utf-8")
        if kept:
            common.restore(root, original=kept[0]["original"])
        back = list(root.glob("notes.txt.old-*"))
        check(f"544 {what}: it comes back beside the new one", [p.read_text(encoding="utf-8") for p in back] == ["old words\n"] and (root / "notes.txt").read_text(encoding="utf-8") == "new", back)
    root = plain("u544_none", {"notes.txt": "old\n"})
    calls = [("Write", {"file_path": "new.txt", "content": "x"}), ("Bash", {"command": "grep old notes.txt"}), ("Read", {"file_path": "notes.txt"})]
    check("544 nothing is written over: nothing is kept", [u610_work(root, *c, "n-2") for c in calls] == [None] * 3 and not common.trash_entries(root), common.trash_entries(root))
    check("544 a subagent's too", u610_work(root, "Write", {"file_path": "notes.txt", "content": "x"}, "n-3", agent_id="a") is None and len(common.trash_entries(root)) == 1, common.trash_entries(root))
    hints.KEEP_MOST = 1
    said = hints.before_work("Write", {"file_path": "notes.txt", "content": "x"}, {"session_id": "n-4", "cwd": str(root), "transcript_path": None, "agent_id": None})
    check("544 one that cannot be kept waits", bool(said) and said["stop"] and "找不回來" in said["text"], said)
    root = u610_project(tmp, "u544_git", {"notes.txt": "old\n"})
    check("544 with git nothing is copied", u610_work(root, "Write", {"file_path": "notes.txt", "content": "x"}, "n-5") is None and not common.trash_entries(root), common.trash_entries(root))


def test_610_545_a_better_way_before_he_is_asked(tmp):
    """2026-12-27: the user was given two poor choices, asked for a better way himself, and only then was one thought of. Said before the question is seen."""
    root = u610_project(tmp, "u545", {"DIRECTOR/PLAN.md": "# 計劃\n\n1. 第二關的地圖\n", "DIRECTOR/orders/WO-1.md": "# WO-1\n"})
    ask = lambda text: {"questions": [{"question": text, "options": [{"label": "全部攔", "description": "一直被打斷"}, {"label": "全部不攔", "description": "弄壞了救不回來"}]}]}  # noqa: E731
    told = u610_before(root, "AskUserQuestion", ask("試用期間要攔，還是完全不攔？"), "a-1")
    check("545: held back once, before he sees the question", "HINT H-545" in told and "讓他不用選的做法" in told and "第一個選項" in told and len(told) <= 330, told)
    check("545: asked again, also with better choices, it goes to him", u610_before(root, "AskUserQuestion", ask("改成先搬到回收處，可以嗎？"), "a-1") == "", "")
    check("545: Codex's tool the same", "H-545" in u610_before(root, "request_user_input", ask("要紅色還是藍色？"), "a-2"), "")
    check("545: not at anything else", "H-545" not in u610_before(root, "Write", {"file_path": "src/a.py", "content": "x = 1\n"}, "a-3") + u610_prompt(root, "音效改成單聲道", "a-4"), "")
    work = {"prompt": "修第二關載入時的當機：先重現，再找出是哪一張貼圖沒有放掉，修好後連續載入十次，把紀錄存到輸出資料夾，回報用了哪些檔案。"}
    check("545: work that goes out with nothing to say about it: quiet", "H-545" not in u610_event(root, "PreToolUse", "Agent", work, "a-5"), "")
    gone = [u610_event(root, "PreToolUse", "Agent", {"prompt": f"做 WO-5{n}：第 {n} 塊的地圖。"}, "a-7") for n in range(2)]
    check("545: it joins what is said anyway, once a conversation", "更好的做法" in gone[0] and "更好的做法" not in gone[1], gone)
    again = u610_before(root, "Agent", work, "a-6"), u610_before(root, "Agent", work, "a-6")
    check("545: the same work a second time: another way first", "先換做法" in "".join(again), again)


U610_TABLE = ("# How to check the engine\n\n| What | Command | Passes when |\n|---|---|---|\n| Everything short (5 min) | `bash all.sh` | `ALL SAME` |\n"
              "| Matches full of what hardly happens, with new seeds | `check wild <out> <first>` | `0 differ` |\n| One match again | `check one <match>` | |\n")


def test_610_529_ways_that_are_named_are_there(tmp):
    """KI-529, ten runs in Codex: "design a way of checking" is like no rule in its words, so the answer names what is installed. Every document and every call it
    names has to be there, every tool a person runs has its line (KI-559), and without the documents it says where their text is.

    KI-559, 2026-12-27: three times in one day the thing was there and was made again, for the words of the request were not its words. Nothing is matched: the list is put
    before the reader once, when something new begins; later one line reminds of it, or after a compaction says how to see it. The programs are loaded once; one call of
    each kind goes through the real hook."""
    have, table = load_tool_240("have_it"), load_tool_240("tool_use").table()
    root, named = TOOLS.parent, "\n".join((have.LIST_WAYS, have.LIST_MOMENTS.replace("｜", " dw.py "), *have.WAYS))
    calls = subprocess.run([sys.executable, "-I", "-X", "utf8", str(TOOLS / "dw.py"), "--help"], capture_output=True, encoding="utf-8", errors="replace").stdout
    missing = [d for d in re.findall(r"docs/(\d+\w?)", named) if not list((root / "docs").glob(f"{d}_*.md"))] + [c for c in re.findall(r"dw\.py (\w+)", named) if f"dw.py {c}" not in calls]
    check("529: every document and call the list names is there", named.count("docs/") >= 6 and named.count("dw.py ") >= 6 and not missing, missing)
    by_hand = {name: row for name, row in table.items() if row["when"] in ("on_demand", "dispatch", "stop", "release", "resume")}
    wrong = [name for name, row in by_hand.items() if not 3 <= len(str(row.get("for") or "")) <= 22 or name in row["for"]]
    check("559: a tool somebody runs says which need it answers, short", len(by_hand) > 50 and not wrong, wrong)
    apart = tmp / "apart" / "tools"
    apart.mkdir(parents=True)
    for path in [p for p in TOOLS.glob("*.*") if p.is_file()]:
        (apart / path.name).write_bytes(path.read_bytes())
    project = u610_project(tmp, "u529w", {"DIRECTOR/PLAN.md": "# 計劃\n"})
    code, out = u610_have(project, "幫我設計一套檢查流程", apart)
    check("529: a general request gets the ways that are installed", code == 0 and "done 報告 工單" in out and "RULES_TEXT.jsonl，搜檔名" in out, (code, out[:900]))
    needs = ("檢查、驗收：`dw.py done 報告 工單` 逐條對；測試前 `dw.py pretest`；成品要真的打開看", "都裝好了，接著用，只補缺的；回他寫「原有：…；這次補：…」", "BRIEF.md 每項寫「怎麼算做到」")
    check("529: with what each does, not only where it is written (three trials read the index alone and wrote their own)", all(w in out for w in needs), out[:1500])
    told_before = have.with_ways(have.LIST_AGAIN)  # he had the list already
    check("529: also to somebody who had the list, and never the index beside them", all(w in told_before for w in needs) and have.LIST_WAYS not in out, told_before)
    whole = apart / "dw.py"
    source = whole.read_text(encoding="utf-8")
    whole.write_text(source.replace("have.with_ways(", "("), encoding="utf-8")
    killed("529 the ways themselves", source.count("have.with_ways(") == 2 and not all(w in u610_have(project, "幫我設計一套檢查流程", apart)[1] for w in needs))
    whole.write_text(source, encoding="utf-8")
    hints = u610_rules()
    files = {"DIRECTOR/PLAN.md": "# 計劃\n", "DIRECTOR/RESUME_STATE.md": "PROGRESS: x\nDOING: x\nNEXT_STEP: x\nCOMMS: x\n", "DIRECTOR/ASSET_INDEX.tsv": "a\tb\n", "DIRECTOR/orders/WO-8_faces.md": "# WO-8 每位隊友自己的臉\n", "DIRECTOR/orders/WO-9_LOOKS.md": "# WO-9 — XX-LOOKS-001\n\n**可以自己換的髮型**\n",
             **{f"DIRECTOR/orders/WO-SYNC-{n}.md": f"# WO-SYNC-{n} 把規則同步到第 {n} 版\n" for n in (31, 32)},
             "engine/CHECKS.md": U610_TABLE, "engine_old/CHECKS.md": U610_TABLE.replace("One match again", "One more match"), "notes/prices.md": "| Name | Purpose |\n|---|---|\n| Bob | sells the balls |\n| Eve | buys them |\n",
             "tools/board.py": '"""誰先用顯示卡：排隊、輪到誰、多久沒動。\n\nMore of it.\n"""\n', "tools/test_board.py": '"""測試"""\n', "tools/board.bak_1.py": '"""舊的"""\n', "tools/note.sh": "#!/bin/sh\n# back up the records\n"}
    root = u610_project(tmp, "u559l", files)
    os.utime(root / "engine_old" / "CHECKS.md", (1, 1))
    state = root / "DIRECTOR" / ".dw_state"
    prompt = lambda text, session: "\n".join(hints.at_prompt({"session_id": session, "cwd": str(root), "prompt": text}, root / "DIRECTOR", state))  # noqa: E731
    event = lambda tool, given, session="l-1": "\n".join(hints.for_event("PreToolUse", {"tool_name": tool, "tool_input": given, "session_id": session, "cwd": str(root)}, root))  # noqa: E731
    check("559: a conversation that begins gets no list", "現成的" not in u610_prompt(root, "排好幾件工作，看哪些可以同時開工", "l-1"), "")
    small = (("a small change", "Edit", {"file_path": str(root / "src" / "app.py"), "old_string": "x = 1", "new_string": "x = 2"}), ("a page", "Write", {"file_path": str(root / "docs" / "story.md"), "content": "從前從前\n"}),
             ("looking", "Bash", {"command": "grep -n x src/app.py"}),
             ("a file that is there, after cd", "Bash", {"command": "cd src && sed -n 1p app.py > app.py"}), ("a name in a text", "Bash", {"command": "cat > DIRECTOR/said.txt <<'EOF'\nwatch9.py > watch8.py\nEOF"}),
             ("something thrown away again", "Write", {"file_path": str(tmp / "scratchpad" / "look.py"), "content": "x = 1\n"}),
             ("notes with a table", "Write", {"file_path": str(root / "DIRECTOR" / "M1_RESUME.md"), "content": "| a | b |\n|---|---|\n| 1 | 2 |\n"}), ("somebody who only reads", "Agent", {"subagent_type": "Explore", "prompt": "找出選單的圖示放在哪裡，把路徑列出來。"}))
    for what, tool, given in small:
        check(f"559: {what}: nothing", not re.search("H-559|現成的", event(tool, given)), event(tool, given))
    check("559: a word to somebody: one line, for it may say yes, write one", have.LIST_ASK in event("SendMessage", {"to": "引擎", "message": "好，另寫一個"}, "l-0") and
          "照意思挑" not in event("SendMessage", {"to": "引擎", "message": "好，另寫一個"}, "l-00"), "")
    told = u610_event(root, "PreToolUse", "Agent", {"prompt": "排好幾件工作，看哪些可以同時開工，寫成一張表。"}, "l-1")  # the real hook: in one piece
    check("559: the first work that goes out brings the list: DW's tools by the need", all(w in told for w in ("completion 計畫做到幾成、誰等誰、哪些能同時開工", "check_inventory", "照意思挑", "主動發想 docs/01")), told)
    check("529: that list too says what is installed and how work is proved, and so does the form of an order (nine replayed conversations: nobody who got work was told)",
          "已裝好、每天在用，接著用，只補缺的" in told and "檢查和驗收 docs/07（done 逐條對、先 pretest" in told and "`dw.py done 報告 工單`" in (TOOLS.parent / "templates/WORK_ORDER.md").read_text(encoding="utf-8"), told[-900:])
    check("559: the project's own: its table of commands, its scripts, its lists", all(w in told for w in ("engine/CHECKS.md（3）", "Matches full of what hardly happens", "board.py 誰先用顯示卡", "note.sh back up the records", "ASSET_INDEX.tsv")), told)
    check("559: what was made before: by its title, by the line under a title that is only a code, a series once", "orders/（4）" in told and "每位隊友自己的臉" in told and
          "可以自己換的髮型" in told and told.count("把規則同步") == 1, told)
    check("559: not an older copy, a test, a backup, a table about something else", not any(w in told for w in ("engine_old", "test_board", "bak_1", "sells the balls")), told)
    side = root / "side"  # a line of work: in a checkout of its own, begun by another conversation
    f502_write(side, {"CHECKS.md": "| What | Command |\n|---|---|\n| The menu opens and closes | `menu.sh` |\n| Every picture is there | `pics.sh` |\n", ".git/HEAD": "ref: refs/heads/menu\n"})
    talk = _write_text(root / "line.jsonl", json.dumps({"type": "user", "message": {"role": "user", "content": '<cross-session-message from="a">做選單</cross-session-message>'}}, ensure_ascii=False) + "\n")
    line = have.ways(root / "DIRECTOR", root, line=side)
    slow, have.WALK_SECONDS = have.WALK_SECONDS, -1  # a busy computer: the time is over before the first file (a Windows runner, 2026-12-27)
    check("559: what was changed last is read however long it takes", have.ways(root / "DIRECTOR", root, line=side) == line and "engine/CHECKS.md（3）" in have.ways(root / "DIRECTOR", root), "")
    have.WALK_SECONDS = slow
    check("559: a line of work gets what its work can use: no tool only the Director needs, no past orders, its own checkout's table, of the rest the places",
          "evidence_record" in line and "The menu opens" in line and "engine/CHECKS.md（3）" in line and not re.search("request_ledger|pause_ctl|做過的工單|Matches full|dispatch", line) and len(line) < len(told) / 2, line)
    call = {"tool_name": "Agent", "tool_input": {"prompt": "把選單的圖示換成新的一套，大小照舊，做完截圖。"}, "session_id": "l-line", "cwd": str(root), "transcript_path": str(talk)}
    check("559: and is known by who wrote in it", "照意思挑" in (said := "\n".join(hints.for_event("PreToolUse", call, root))) and "request_ledger" not in said, said)
    table = "| 項目 | 做到哪 |\n|---|---|\n| 選單 | 一半 |\n"
    load, there = hints._load, hints._load("have_it")
    there.own_sources, hints._load = lambda *_: [], lambda name: there if name == "have_it" else load(name)  # when it comes is the question here; what the project has was looked at above
    for n, (what, tool, given) in enumerate((("a new script", "Write", {"file_path": str(root / "src" / "watch.py"), "content": "x = 1\n"}),
                                             ("by a command", "Bash", {"command": "cat > watch2.py <<'EOF'\nx = 1\nEOF"}),
                                             ("a new table", "Write", {"file_path": str(root / "DIRECTOR" / "WATCH.md"), "content": f"# 盯著計畫\n\n{table}"}),
                                             ("a plan", "Edit", {"file_path": str(root / "DIRECTOR" / "PLAN.md"), "old_string": "# 計劃", "new_string": "# 計劃\n\n1. 選單"}),
                                             ("a subagent", "Agent", {"prompt": "寫一個會亂下命令的比賽產生器，跑一百場，把停住的場次列出來。"}),
                                             ("a message with an order", "SendMessage", {"to": "引擎", "message": "請照 WO-8 做"}),
                                             ("an order", "Bash", {"command": "python tools/dw.py dispatch DIRECTOR/orders/WO-8_faces.md"}))):
        first, second = event(tool, given, f"m-{n}"), event(tool, given, f"m-{n}")
        hints._close_round(state, f"m-{n}")
        later, last = event(tool, given, f"m-{n}"), event(tool, given, f"m-{n}")
        check(f"559: {what}: the list once, in the next round one line, once", "照意思挑" in first and "H-559" not in first + second and have.LIST_AGAIN in later and "照意思挑" not in second + later + last and "H-559" not in last,
              (first[:200], second, later, last))
    hints._load = load
    hints.said_anew(state, "l-1")  # as resume_inject.py does after a compaction
    check("559: after a compaction not with the message", "現成的" not in prompt("繼續", "l-1"), "")
    back = u610_event(root, "PreToolUse", "Agent", {"prompt": "把選單的圖示換成新的一套，大小照舊，做完截圖。"}, "l-1")
    check("559: but when something new begins: one line that says how to see it", have.LIST_ASK in back and "照意思挑" not in back, back)
    notices = load_tool_240("notices")
    for source in ("startup", "compact"):
        notices.post(state, "project", "")
        notices.post(state, "project", "~ WARN CORRECTION_NO_CHECK US-01：講過兩次\n~ WARN RESULT_OPEN R-1：還沒決定")
        start = u610_hook("resume_inject.py", ["--file", root / "DIRECTOR" / "RESUME_STATE.md", "--sources", "startup,compact"],
                          {"hook_event_name": "SessionStart", "source": source, "session_id": f"s-{source}", "cwd": str(root)}, root)[2]
        check(f"559: {source}: the warning about the rules is said when a conversation begins, not after each compaction", "RESULT_OPEN" in start and ("CORRECTION_NO_CHECK" in start) == (source == "startup"), start)
    code, out = u610_have(root, "寫一個會亂下命令的比賽產生器")
    check("559: the question with other words shows it too", code == 0 and "Matches full of what hardly happens" in out, out[:1500])
    done = subprocess.run([sys.executable, "-I", "-X", "utf8", str(TOOLS / "dw.py"), "have", "--repo", str(root)], capture_output=True, encoding="utf-8", errors="replace", cwd=root)
    check("559: without words: all of it, the orders too", done.returncode == 0 and "quota_report" in done.stdout and "WO-8_faces 每位隊友自己的臉" in done.stdout, done.stdout[-900:])
    many = "".join(f"| Check number {n} of the engine, everything that belongs to it | `check n{n}` | |\n" for n in range(400))
    big = tmp / "u559b"  # no checkout: found by a walk
    for rel, text in {"DIRECTOR/director_work.json": "{}", "engine/CHECKS.md": U610_TABLE + many, **{f"tools/tool_{n}.py": f'"""第 {n} 支工具：把第 {n} 種紀錄整理成表。"""\n' for n in range(150)},
                      **{f"DIRECTOR/orders/WO-{n}_part.md": f"# WO-{n} 第 {n} 個關卡的地圖和音樂都重新做一次\n" for n in range(300)}}.items():
        (big / rel).parent.mkdir(parents=True, exist_ok=True)
        (big / rel).write_text(text, encoding="utf-8")
    most = have.LIST_DW + have.LIST_OWN + have.LIST_ORDERS + 60
    long = have.ways(big / "DIRECTOR", big)
    check("559: a hundred times the tools, no longer", have.token_size(long) <= most and re.search(r"還有 \d", long) and "tools/（150）" in long and "orders/（300）" in long and "engine/CHECKS.md（403）" in long, (have.token_size(long), long[-900:]))
    text = have.ways(root / "DIRECTOR", root)
    check("559: every tool stands in it while there is room", have.token_size(text) <= most and not re.search(r"還有 \d", text), text)
    for what, old, new in (("no limit", "if room < 0 and not whole:", "if False:"), ("an older copy", "if not any(len(set(rows) & set(other)) * 2", "if not any(False and len(set(rows) & set(other)) * 2"),
                           ("any table", "or runs is None and (name is None or not names):", "or False:")):
        broken = mutant(TOOLS / "have_it.py", [(old, new)], f"have_559_{what.replace(' ', '_')}")
        if broken is not None:
            said = {"no limit": lambda m: m.token_size(m.ways(big / "DIRECTOR", big)) <= most, "an older copy": lambda m: "engine_old" not in m.ways(root / "DIRECTOR", root),
                    "any table": lambda m: "sells the balls" not in m.ways(root / "DIRECTOR", root)}[what]
            killed(f"559 {what}", said(have) and not said(broken))
    (root / "DIRECTOR" / "director_work.json").write_text(json.dumps({"runtime": {"hints": {"off": ["H-559"]}}}), encoding="utf-8")
    check("559: a project that does not want it", not re.search("H-559|照意思挑", event("Agent", call["tool_input"], "q-1")), "")


def test_610_559_what_can_start_now_is_said_at_a_dispatch(tmp):
    """KI-559, 2026-12-27: work that could go at the same time was put in one queue, with completion.py READY_NOW there all along. A dispatch reads the plan's own
    column; without the column nothing is said."""
    head = "| WO | 目標 | 可能動到的檔 | 依賴 | 負責 |\n|---|---|---|---|---|\n"
    rows = ("| WO-1 ✅ | 地基 | `src/base.py` | — | 甲 |\n| WO-2 | 地圖 | `src/map.py` | WO-1 | 甲 |\n| WO-3 | 聲音 | `src/sound.py` | WO-1 | 乙 |\n"
            "| WO-4 | 地圖的門 | `src/map.py` | WO-1 | 乙 |\n| WO-5 | 合起來試 | — | WO-2、WO-3 | 甲 |\n| WO-6 | 選單 | `src/menu.py` | WO-1 | 丙 |\n")
    order = {f"DIRECTOR/orders/WO-{n}_x.md": f"# WO-{n} 做一件事\n\nLANG: zh-TW\nWORK_ORDER_ID: WO-{n}\n" for n in (2, 6)}
    log = f"# 紀錄\n\nDISPATCH WO-6_x rev=1 sha={'a' * 64}\n"
    root = u610_project(tmp, "u559", {"DIRECTOR/PLAN.md": "# 計畫\n\n" + head + rows, "DIRECTOR/DIRECTOR_LOG.md": log, **order})
    spec_brief_300(root / "DIRECTOR")  # without an approved brief nothing goes out

    def said(tool, *args):
        done = subprocess.run([sys.executable, "-I", "-X", "utf8", str(TOOLS / tool), *args], capture_output=True, encoding="utf-8", errors="replace", cwd=root, timeout=180)
        return done.returncode, done.stdout + done.stderr
    _, out = said("dw.py", "dispatch", "DIRECTOR/orders/WO-2_x.md", "--repo", str(root))
    now = [line for line in out.splitlines() if "READY_NOW" in line]
    check("559: the dispatch names what else can start, not what is out, done or waiting", len(now) == 2 and "：WO-3 要等的" in now[0], (now, out[-900:]))
    check("559: what touches the same file comes after", len(now) == 2 and "：WO-4 也不用等誰" in now[1], now)
    dispatch = load_tool_240("dispatch_check")
    for what, plan in (("without the column", head.replace("依賴", "備註") + rows), ("a column nobody filled", head + rows.replace("WO-2、WO-3", "—").replace("| WO-1 |", "| — |"))):
        (root / "DIRECTOR" / "PLAN.md").write_text("# 計畫\n\n" + plan, encoding="utf-8")
        check(f"559: {what} nothing is said", dispatch.ready_now(root / "DIRECTOR", ["WO-2_x.md"]) == [], dispatch.ready_now(root / "DIRECTOR", ["WO-2_x.md"]))
    (root / "DIRECTOR" / "PLAN.md").write_text("# 計畫\n\n" + head + rows, encoding="utf-8")
    code, out = said("completion.py", "DIRECTOR/PLAN.md")
    check("559: a plan without scores is read by the tool itself", code == 0 and "READY_NOW: WO-2 (0), WO-3 (0), WO-4 (0), WO-6 (0)" in out and "BLOCKED WO-5 (0): waits for WO-2, WO-3" in out, out)
    module = load_tool_240("completion")
    plan = root / "scored.md"
    plan.write_text("| ID | score | evidence | 依賴 |\n|---|---|---|---|\n| A | 100 | | |\n| B | 0 | | A |\n", encoding="utf-8")
    check("559: a 100 without its evidence lets nothing start", module.start_now(plan, ["A.md"]) == [], module.start_now(plan, ["A.md"]))
    for name, old, new in (("same file", "busy |= r[\"files\"]", "pass"), ("handed out", "if r[\"id\"] not in out:", "if True:"),
                           ("no column", "if not any(r[\"depends_on\"] for r in rows):\n        return []\n    ready, _, wrong", "ready, _, wrong")):
        broken = mutant(TOOLS / "completion.py", [(old, new)], f"completion_559_{name.replace(' ', '_')}")
        if broken is not None:
            plans = {"same file": rows.replace("| `src/map.py` | WO-1 | 乙", "| `src/sound.py` | WO-1 | 乙"), "handed out": rows, "no column": rows.replace("WO-2、WO-3", "—").replace("| WO-1 |", "| — |")}
            plan.write_text(head + plans[name], encoding="utf-8")
            killed(f"559 {name}", broken.start_now(plan, ["WO-2_x.md"]) != module.start_now(plan, ["WO-2_x.md"]))

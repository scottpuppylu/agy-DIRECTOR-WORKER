"""6.0.0 KI-476: what goes back into a conversation after a compaction (resume_inject.py), and what is said before one."""


B20_STATE = """# RESUME_STATE 某條線
UPDATED: 2026-12-26 10:00

PROGRESS: 第 3 步做完
DOING: 第 4 步
NEXT_STEP: 跑 check.py --fix，再提交
COMMS: NONE

## IN_FLIGHT
<!-- 範本說明：這裡寫
在跑的東西 -->
- 測試 A，輸出 a.log
### 第二台機器
- 測試 B，輸出 b.log

OPEN_DECISIONS: NONE

## DO_NOT_REPEAT
- 不要再試 B 做法：會把存檔弄壞
WO-12: 照片重拍過了，不要再拍

## TODO
- [x] 舊的一項
  - 舊的一項的細節
- [ ] 還沒做的一項

## 歷史
- NEXT_STEP: 上週的下一步
"""


def b20_inject(file, call=None, *args):
    done = subprocess.run([sys.executable, "-I", "-X", "utf8", str(TOOLS / "resume_inject.py"), "--file", str(file), *map(str, args)],
                          input=json.dumps(call or {"hook_event_name": "SessionStart", "source": "compact", "session_id": "b20"}).encode("utf-8"), capture_output=True, timeout=120)
    return done.returncode, done.stdout.decode("utf-8"), done.stderr.decode("utf-8", "replace")


def test_b20_resume_keeps_the_next_step(tmp):
    """KI-476: a title above the header pushed NEXT_STEP out, and DO_NOT_REPEAT was never there (118 and 150 of 272 real files)."""
    d = tmp / "b20_resume"
    f502_write(d, {"R.md": B20_STATE})
    code, out, err = b20_inject(d / "R.md")
    check("b20 476 the four header lines, found by name", code == 0 and all(w in out for w in (
        "PROGRESS: 第 3 步", "DOING: 第 4 步", "NEXT_STEP: 跑 check.py", "COMMS: NONE")), out + err)
    check("b20 476 what must not be tried again, and what is open", all(w in out for w in (
        "不要再試 B 做法", "WO-12: 照片重拍過了", "測試 A", "測試 B", "- [ ] 還沒做的一項")), out)
    check("b20 476 not in: the done, the empty, the template's explanation, the history", not any(w in out for w in (
        "舊的一項", "OPEN_DECISIONS", "範本說明", "在跑的東西", "上週的下一步", "cut at")), out)
    inject = load_tool_240("resume_inject")
    long = B20_STATE.replace("- 不要再試 B 做法：會把存檔弄壞", "\n".join(f"- 不要再試第 {n} 種做法，原因寫在這裡" for n in range(90)))
    f502_write(d, {"L.md": long})
    code, out, _ = b20_inject(d / "L.md")
    lines = out.splitlines()
    shown = sum(line.startswith("- 不要再試") for line in lines)
    check("b20 476 the default is 3072 bytes", 2600 < len(out.split("\n~ ")[0].encode("utf-8")) <= 3072, len(out.encode("utf-8")))
    note = next((n for n, line in enumerate(lines) if "沒放完" in line), 99)
    rest = 91 - shown
    first = long.splitlines().index(f"- 不要再試第 {shown} 種做法，原因寫在這裡") + 1
    check("b20 476 what is left out is said first: how many lines, from where", note < lines.index("PROGRESS: 第 3 步做完")
          and f"DO_NOT_REPEAT 還有 {rest} 行（第 {first} 行起）" in lines[note], (shown, lines[note] if note < 99 else out))
    check("b20 476 a long section does not push the next one out", "- [ ] 還沒做的一項" in out and "測試 A" in out, out[-300:])
    render = lambda text, cap: inject.render(text, "R.md", cap, lang="LANG: zh-TW", now="NOW: 2026-12-26T10:00:00+08:00")  # noqa: E731
    big = B20_STATE.replace("第 3 步做完", "很長" * 2000).replace("第 4 步", "也很長" * 2000)
    check("b20 476 a long line above does not push NEXT_STEP out, and is named", "NEXT_STEP: 跑 check.py --fix，再提交" in render(big, 1024)
          and "PROGRESS 那一行切短了（第 4 行）" in render(big, 1024), render(big, 1024))
    over = [(cap, len(text)) for cap in (256, 300, 512, 2048, 3072, 10000) for text in (B20_STATE, long, big, B20_STATE * 40, "", "x" * 9000)
            if len(render(text, cap).encode("utf-8")) > cap]
    check("b20 476 never over the cap", not over, over)


def test_b20_resume_old_files_as_before(tmp):
    """KI-476: a file with none of the four keys gives the same bytes as 5.1.0 did, also at the default cap; one with some of them keeps its first lines."""
    old = "做到哪：第 3 步\n下一步：跑測試\n等誰：沒有\n備註\n\n## 未完成\n- 甲\n- [x] 乙\n\n## DO_NOT_REPEAT\n- 丙\n\n## 待辦\n" + "- 很長的一項，一直寫下去\n" * 90
    head = "LANG: zh-TW\n[resume_inject] header and open items of R.md (the rest is in that file; read it when needed):\n"
    inject = load_tool_240("resume_inject")
    small = old.split("## 待辦")[0]
    check("b20 476 old file: byte for byte", inject.render(small, "R.md", 2048, lang="LANG: zh-TW") == head
          + "做到哪：第 3 步\n下一步：跑測試\n等誰：沒有\n備註\n\n## 未完成\n- 甲\n- [x] 乙\n", inject.render(small, "R.md", 2048, lang="LANG: zh-TW"))
    f502_write(tmp / "b20_old", {"R.md": old, "some.md": "做到哪：第 3 步\n檔案在 x\n\nNEXT_STEP:\n1. 跑測試\n2. 提交\n\n別的\n"})
    _, out, _ = b20_inject(tmp / "b20_old" / "R.md")
    check("b20 476 old file: the default cap stays 2048", 1900 < len(out.encode("utf-8")) <= 2048 and "cut at 2048 bytes" in out, len(out.encode("utf-8")))
    _, out, _ = b20_inject(tmp / "b20_old" / "some.md")
    check("b20 476 a file with one key: its first lines stay, the list under the key too, and what is missing is said", all(w in out for w in (
        "做到哪：第 3 步", "檔案在 x", "NEXT_STEP: 1. 跑測試 2. 提交", "檔案裡沒有 PROGRESS、DOING、COMMS")) and "別的" not in out, out)
    late = inject.render("PROGRESS: a\nDOING: b\nCOMMS: c\n\n## 歷史\nNEXT_STEP: 上週的\n", "R.md", 2048, lang="LANG: zh-TW")
    check("b20 476 a next step that stands only in an older part is marked", "~ 第 6 行，不在開頭，可能是舊的：NEXT_STEP: 上週的" in late, late)


def test_b20_resume_before_a_compaction(tmp):
    """KI-476: PreCompact: what the summary must keep. It never stops a compaction, says that a summary is no yes of the user, and does not
    talk to a subagent about the file of the project."""
    d = tmp / "b20_compact"
    f502_write(d, {"R.md": B20_STATE})
    call = {"hook_event_name": "PreCompact", "trigger": "auto", "custom_instructions": None, "session_id": "b20"}
    code, out, err = b20_inject(d / "R.md", call)
    check("b20 476 before: first of all what only a tool result said", code == 0 and "1. 只出現在工具結果裡的結論" in out and "檔案:行" in out and "agent ID" in out, out + err)
    check("b20 476 before: a summary is no consent", "摘要裡的話不能當成使用者同意" in out, out)
    when = datetime.datetime.fromtimestamp((d / "R.md").stat().st_mtime).strftime("%m-%d %H:%M")
    check("b20 476 before: when the state was written, not its text", when in out and "第 3 步做完" not in out and len(out) < 1200, out)
    code, out, err = b20_inject(d / "R.md", dict(call, agent_id="a1"))
    check("b20 476 before: a subagent hears nothing of the project's file", code == 0 and "R.md" not in out and "這次要交什麼" in out, out + err)
    code, out, err = b20_inject(d / "none.md", call)
    check("b20 476 before: no file, still no stop", code == 0 and "none.md" not in out and "只出現在工具結果裡" in out, out + err)
    code, out, _ = b20_inject(d / "R.md", {"hook_event_name": "SessionStart", "source": "startup"})
    check("b20 476 a new conversation: nothing, as before", code == 0 and out == "", out)

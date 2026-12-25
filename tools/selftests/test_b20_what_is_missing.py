"""6.0.0 KI-468, KI-478: a verdict form that asks what is missing gets a reminder while it is blank; the user's own words of the aim stay."""


def test_b20_missing_line_of_a_verdict(tmp):
    """The blank or untouched line of the form is a reminder, never a failure; an answer, NONE and a verdict from before the line say nothing."""
    module, form = load_tool_240("gate_check"), (TOOLS.parent / "templates" / "GATE_VERDICT.md").read_text(encoding="utf-8")
    line = next(x for x in form.splitlines() if x.startswith("- 少了什麼"))
    said = {}
    for name, text in {"form": line, "blank": "- 少了什麼：", "half": "- 少了什麼:   ", "answer": "- 少了什麼：訂單頁沒有退款", "none": "- 少了什麼：NONE", "quoted": "- 少了什麼：<b> 標籤沒關", "old": "- P2：", "talk": "他問少了什麼："}.items():
        for ending in ("\n", "\r\n"):
            notes = []
            problems = module.check_verdict(f"## C. 問題{ending}{text}{ending}{ending}## F. 停止狀態{ending}NO MERGE{ending}", notes)
            said[name, ending] = any("MISSING_NOT_SAID" in n for n in notes)
            check(f"b20 missing {name} is never a problem of its own", not any("MISSING_NOT_SAID" in p for p in problems), problems)
    want = {(name, ending): name in ("form", "blank", "half") for name, ending in said}
    check("b20 missing: reminded only while the form asks and nobody answered", said == want, said)


def test_b20_aim_in_the_users_words():
    """PURPOSE.md keeps both sentences of the user as he said them, and every round the Director reads that he thinks before each step."""
    aim = (TOOLS.parent / "PURPOSE.md").read_text(encoding="utf-8").split("\n## 目的\n", 1)[-1].split("\n## ", 1)[0]
    for words in ("最省額度最高效最省時間產出超越理想符合需求的高品質成果",
                  "因為我們的目標就是專案的上限取決於智能體的上限，不能取決於po的上限，除非po的上限更高我們另當別論，反正我說過很重要的都要放到dw6.0.0"):
        check(f"b20 aim: his words are kept: {words[:12]}", words in aim, aim[:300])
    tenth = next(x for x in (TOOLS.parent / "PURPOSE.md").read_text(encoding="utf-8").split("\n## 不能破壞的核心\n", 1)[-1].splitlines() if x.startswith("10. "))
    check("b20 aim: core 10 keeps his words about key words", "程式用關鍵字非常容易誤檔或沒有前後文不完整，這種文字類型的都給模型判斷，重要的是提示等等等，你自己發想思考" in tenth and "程式查事實" in tenth, tenth)
    line = next(x for x in (TOOLS.parent / "docs" / "01_roles_authority.md").read_text(encoding="utf-8").splitlines() if x.startswith("- **總監**"))
    check("b20 aim: the Director's line says to think before each step", "每一步" in line and "更好的做法" in line, line)


def test_b20_the_blank_forms_are_no_answer(tmp):
    """KI-469: the report and verdict forms as they are ship no better way and no answer to one; a filled pair is read."""
    book, (report, verdict) = load_tool_240("request_ledger"), [(TOOLS.parent / "templates" / f"{n}.md").read_text(encoding="utf-8") for n in ("TASK_REPORT", "GATE_VERDICT")]
    field = book.BETTER.search(report)
    check("b20 better way: the report form has the field, and no way of its own", field and not book.BETTER_ROW.match(field[1]), field)
    check("b20 better way: the verdict form left as it is answers nothing", not book.BETTER_ANSWER.findall(verdict), book.BETTER_ANSWER.findall(verdict))
    filled = verdict.replace("BW-<n>：採用｜不採用，因為…｜", "BW-1：不採用，因為要多裝一套｜")
    check("b20 better way: the same line filled in is an answer", [x[:2] for x in book.BETTER_ANSWER.findall(filled)] == [("BW-1", "不採用")], filled[-900:-600])

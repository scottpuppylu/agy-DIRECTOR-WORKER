"""6.0.0 KI-342: what is put off has an end, a cancelled moment names what waits for it, and what has no result does not go to the user."""

B2A_LIST = "# 精修清單\n\n## 試玩之後排\n\n| 日期 | 事情 |\n|---|---|\n| 12-01 | 草地顏色太亮 |\n| 12-02 | 看台少一排 |\n\n- 帽子邊緣有鋸齒\n\n```\n- 不是項目\n```\n"
B2A_HEAD = "| 代號 | 清單 | 內容 | 結果 | 依據 | 負責人 | 叫醒時機 |\n|---|---|---|---|---|---|---|\n"


def b2a_later(tmp, name, lists=("POLISH.md",)):
    root = p520_project(tmp / name, {"DIRECTOR/POLISH.md": B2A_LIST, "DIRECTOR/director_work.json": json.dumps({"requests": {"later_lists": list(lists)}})})
    return root, root / "DIRECTOR"


def b2a_ends(module, director, *ends):
    """LATER.md with one end (result, basis, owner, wake) for each item of POLISH.md, in order; None: that item is left out."""
    keys = [key for _, key, _, _ in module.later_items(B2A_LIST)]
    _write_text(director / "LATER.md", B2A_HEAD + "".join(f"| {key} | POLISH.md | x | {' | '.join(end)} |\n" for key, end in zip(keys, ends) if end))


def test_b2a_every_put_off_item_has_an_end(tmp):
    """KI-342: an item needs 已修 / 不做 / 有主 / 不是項目 with its cells; the code stays when only the progress at the end of a line changes."""
    root, director = b2a_later(tmp, "ends")
    done, no, mine, note = ("已修", "a1b2c3d", "", ""), ("不做", "DD-3 換了做法", "", ""), ("有主", "", "甲", "WO-9"), ("不是項目", "", "", "")

    def wrong(module):
        bad = []

        def case(name, want, *ends):
            b2a_ends(module, director, *ends)
            found = module.look(director, director / "director_work.json")
            got = [code for code in found["stops"] if code.startswith("LATER")]
            if got != want:
                bad.append(f"{name}: {got} {found['lines']}")
        case("every item has an end", [], done, no, mine)
        case("a line that explains", [], done, note, ("有主", "", "甲", "2099-01-01"))
        case("one item left out", ["LATER_NO_END"], done, no, None)
        case("nobody owns it", ["LATER_NO_END"], done, no, ("有主", "", "", "WO-9"))
        case("a blank word is no owner", ["LATER_NO_END"], done, no, ("有主", "", "待確認", "WO-9"))
        case("a moment nobody can see", ["LATER_NO_END"], done, no, ("有主", "", "甲", "有空的時候"))
        case("no reason", ["LATER_NO_END"], done, ("不做", "-", "", ""), mine)
        case("its day is past", ["LATER_WAKE_PASSED"], done, no, ("有主", "", "甲", "2020-01-01"))
        return bad
    module = load_tool_240("request_ledger")
    check("b2a 342 ends", not (left := wrong(module)), left)
    p520_git(root, "tag", "v1.2.0")
    b2a_ends(module, director, done, no, ("有主", "", "甲", "v1.2.0"))
    check("b2a 342 the version it waits for is out", "LATER_WAKE_PASSED" in module.look(director)["stops"])
    f502_write(root, {"DIRECTOR/DIRECTOR_LOG.md": "DONE WO-9\n"})
    b2a_ends(module, director, done, no, mine)
    check("b2a 342 the order it waits for is closed", "LATER_WAKE_PASSED" in module.look(director)["stops"])
    long = "- " + "草" * 130
    check("b2a 342 the code of an item", module.later_key(long + "（做到一半）") == module.later_key(long + "（快好了）") and module.later_key("- a") != module.later_key("- b"))
    code, out = run("request_ledger.py", "later", "--director", director)
    check("b2a 342 nothing open: no row to paste", code == 0 and "items=0" in out, out)
    (director / "LATER.md").unlink()
    code, out = run("request_ledger.py", "later", "--director", director)
    check("b2a 342 the rows to paste", code == 0 and "items=3" in out and "草地顏色太亮" in out and "不是項目 |" not in out, out)
    swaps = [("            say(\"LATER_NO_END\", f\"{where} {lack} {key}\")", "            pass")]
    broken = mutant(TOOLS / "request_ledger.py", swaps, "b2a342")
    if broken:
        killed("b2a 342 an item with no end is not said", wrong(broken))


def test_b2a_a_list_nobody_registered_is_not_looked_at(tmp):
    """KI-342, KI-411: a file named like a list and not registered, and a registered one that is gone, are said; a project says why a file is none."""
    module = load_tool_240("request_ledger")
    root, director = b2a_later(tmp, "loose", ("GONE.md",))
    f502_write(root, {"anim/BACKLOG_P6.md": "- [ ] a\n", "anim/待辦頁面的設計.md": "- a\n"})
    text = "\n".join(module.look(director)["lines"])
    check("b2a 342 both are said", "GONE.md（檔案不在）" in text and "BACKLOG_P6.md（有沒打勾的項目，沒有登記）" in text and "設計" not in text, text)
    _write_text(director / "director_work.json", json.dumps({"requests": {"later_lists": [], "later_ok": {"BACKLOG_*.md": "別人的筆記"}}}))
    found = module.look(director)
    check("b2a 342 the project's own words", not any(c.startswith("LATER") for c in found["stops"]) and "之後再做的清單（" not in "\n".join(found["scope"]), found)
    _write_text(director / "director_work.json", "{}")
    (root / "anim" / "BACKLOG_P6.md").unlink()
    check("b2a 342 nothing registered is said as not looked at", "之後再做的清單（" in "\n".join(module.look(director)["scope"]))
    table = "# 代號\t檔案\t簡述\t結果\t依據\t負責人\n" + "\n".join(f"{key}\tPOLISH.md\tx\t有主\tWO-9\t甲" for _, key, _, _ in module.later_items(B2A_LIST))
    f502_write(director, {"tools/out.tsv": table + "\n"})
    _write_text(director / "director_work.json", json.dumps({"requests": {"later_lists": ["POLISH.md"], "later_outcomes": "tools/out.tsv"}}))
    check("b2a 342 the project's own table of results", not any(c.startswith("LATER") for c in module.look(director)["stops"]), module.look(director)["lines"])


def test_b2a_what_waits_for_a_cancelled_moment(tmp):
    """KI-342: 「等試玩」 is cancelled in the register: the items that wait for it are listed by themselves; `waits` asks before the cancelling."""
    module = load_tool_240("request_ledger")
    root, director = b2a_later(tmp, "gone")
    head = "| ID | 決定 | 狀態 |\n|---|---|---|\n"
    b2a_ends(module, director, ("有主", "", "甲", "DD-7"), ("有主", "", "乙", "DD-8"), None)
    f502_write(root, {"DIRECTOR/REQUESTS.md": P520_REQ + "| R-1 | 換音樂 | DD-7 定案後聽得到 | 未生效 | | 甲 | 2099-01-01 |\n"})

    def said(register):
        _write_text(director / "DECISION_REGISTER.md", head + register)
        return [line for line in module.look(director)["lines"] if "LATER_WAKE_GONE" in line]
    check("b2a 342 nothing is cancelled", not said("| DD-7 | 試玩後定案 | ACTIVE |\n"))
    one = said("| DD-7 | 試玩後定案 | 取消 |\n")
    check("b2a 342 a cancelled decision names what waits for it", len(one) == 1 and "還有 2 件在等" in one[0] and "R-1" in one[0] and "POLISH.md:7" in one[0], one)
    check("b2a 342 so does one that replaces it", "DD-7 被 DD-9 取代" in "".join(said("| DD-7 | 試玩後定案 | ACTIVE |\n| DD-9 | 取代 DD-7：不試玩 | ACTIVE |\n")))
    word = said("| DD-9 | 使用者不試玩。停做：試玩 | ACTIVE |\n")
    check("b2a 342 so does a word: the item under the heading 試玩之後排", len(word) == 1 and "還有 1 件在等：POLISH.md:10" in word[0], word)
    code, out = run("request_ledger.py", "waits", "--on", "DD-7", "--director", director)
    check("b2a 342 asked before", code == 0 and "items=2" in out and "R-1" in out, out)
    broken = mutant(TOOLS / "request_ledger.py", [("        if left:\n            say(\"LATER_WAKE_GONE\"", "        if False:\n            say(\"LATER_WAKE_GONE\"")], "b2a342gone")
    if broken:
        _write_text(director / "DECISION_REGISTER.md", head + "| DD-7 | x | 取消 |\n")
        killed("b2a 342 a cancelled moment is not said", not any("LATER_WAKE_GONE" in line for line in broken.look(director)["lines"]))


def test_b2a_no_result_does_not_go_to_the_user(tmp):
    """release.py and gate_check.py --final: a request nobody owns stops the version for the user; a test version and an older project are told."""
    release = load_tool_240("release")
    root, director = b2a_later(tmp, "ship", ())
    f502_write(root, {"DIRECTOR/orders/WO-1.md": "WO-1\nDW_RULES = 6.0.0\n"})
    _write_text(director / "DECISION_REGISTER.md", "| 編號 | 日期 | 決定 |\n|---|---|---|\n| PO-7 | 2026-12-01 | 「音樂下一版再換」 |\n")  # 6.1.0 (KI-542): put off with his yes
    p520_commit(root, "order")
    good, bad = "| R-1 | 換音樂 | 開場聽得到 | 未生效 | PO-7 | 甲 | 2099-01-01 |\n", "| R-1 | 換音樂 | 開場聽得到 | 未生效 | | | 2099-01-01 |\n"

    def step(version, rows):
        if rows is None:
            (director / "REQUESTS.md").unlink()
        else:
            _write_text(director / "REQUESTS.md", P520_REQ + rows)
        job = types.SimpleNamespace(repo=root, director=director, releasing=version, target="HEAD", step=lambda *said: seen.append(said))
        seen = []
        try:
            release.Release.requests(job)
            return seen[0][1]
        except release.Stop as stop:
            return str(stop)
    got = {name: step(version, rows) for name, version, rows in (
        ("owned", "1.1.0", good), ("nobody", "1.1.0", bad), ("a platform version", "1.1.0-cld.1", bad), ("a test version", "1.1.0-beta.1", bad), ("no table", "1.1.0", None))}
    check("b2a 342 an owner and a date goes out", got["owned"] in ("OK", "WARN"), got)
    check("542: an owner and a date, and nothing of his that it may wait: stops", "REQUEST_NOT_AGREED" in step("1.1.0", good.replace("PO-7", "")))
    check("b2a 342 nobody owns it: stops, the platform versions too", "REQUEST_INCOMPLETE" in got["nobody"] and "REQUEST_INCOMPLETE" in got["a platform version"], got)
    check("b2a 342 a test version is told", got["a test version"] == "WARN", got)
    check("b2a 342 work handed out and no table: nobody looked", "REQUESTS_NONE" in got["no table"], got)
    gate = load_tool_240("gate_check")
    _write_text(director / "REQUESTS.md", P520_REQ + bad)
    check("b2a 342 --final stops", "NO_RESULT REQUEST_INCOMPLETE" in "".join(gate.no_result_problems(director, None, [])))
    f502_write(root, {"DIRECTOR/orders/WO-1.md": "WO-1\nDW_RULES = 5.1.0\n"})
    notes = []
    check("b2a 342 an older project is told", gate.no_result_problems(director, None, notes) == [] and "NO_RESULT" in "".join(notes), notes)
    _write_text(director / "REQUESTS.md", P520_REQ + good)
    f502_write(root, {"DIRECTOR/orders/WO-1.md": "WO-1\nDW_RULES = 6.0.0\n"})
    check("b2a 342 --final lets it go", gate.no_result_problems(director, None, []) == [])

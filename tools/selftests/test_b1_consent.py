"""6.0.0 KI-351, KI-352: what the user said, where, and what he said since."""


def test_b1_words_of_an_earlier_conversation(tmp):
    """spec_gate approve --from-chat, recorded afterwards in a new conversation. The record is there, so words that are nowhere in it are no
    approval (6.0.0 let them pass as UNVERIFIED for a while)."""
    old = {k: os.environ.get(k) for k in ("CLAUDE_CONFIG_DIR", "CLAUDE_CODE_SESSION_ID")}

    def approve(name, here, before=(), other=(), read=None, record=True):
        folder = tmp / f"b1_352_{name}"
        brief = spec_brief_300(folder / "DIRECTOR", KI210_CARD, approve=False)
        card = ki210_tool("Write", file_path=str(brief), content=KI210_CARD)
        for project in ("p", "q"):
            (folder / "home" / "projects" / project).mkdir(parents=True)
        for project, name_, rows in (("p", "sess-old", before), ("q", "sess-far", other), ("p", "sess-new", here)):
            if rows and (record or name_ != "sess-new"):
                ki031_transcript(folder / "home" / "projects" / project / f"{name_}.jsonl", [card if r == "card" else r for r in rows])
        os.environ.update(CLAUDE_CONFIG_DIR=str(folder / "home"), CLAUDE_CODE_SESSION_ID="sess-new")
        return run("spec_gate.py", "approve", "--brief", brief, "--from-chat", *(("--read", read) if read is not None else ()))
    now, yes = [ki031_user("繼續上次的工作"), ki031_agent("好")], [ki031_agent("卡：……這樣對嗎？"), "card", ki031_agent("卡：……這樣對嗎？"), ki031_user("核准規格")]
    try:
        code, out = approve("first", now, yes)
        asked = re.search(r"--read (\d+)", out)
        check("b1 352: said in an older conversation: what he said since is read first", code == 1 and asked and "繼續上次的工作" in out and "核准規格" in out and "sess-old" in out, out)
        code, out = approve("read", now, yes, read=asked.group(1) if asked else "0")
        check("b1 352: read, then it counts", code == 0 and "verified=true" in out, out)
        code, out = approve("later", [*now, ki031_user("等等，標題要改")], yes, read=asked.group(1) if asked else "0")
        check("b1 352: he said more since: read again", code == 1 and "標題要改" in out, out)
        for name, args in (("nowhere", (now, [ki031_user("你好"), ki031_agent("核准規格")])), ("another project", (now, (), yes))):
            code, out = approve(name.replace(" ", "_"), *args)
            check(f"b1 352: {name}: no approval, the words are listed", code == 1 and ("NO_USER_WORDS" in out or "SELF_APPROVAL" in out) and "SPEC_GATE: FAIL" in out, out)
        code, out = approve("no_record", now, record=False)
        check("b1 352: no record at all: UNVERIFIED, as in 5.1.0", code == 0 and "UNVERIFIED" in out, out)
    finally:
        for key, value in old.items():
            os.environ.pop(key, None) if value is None else os.environ.update({key: value})

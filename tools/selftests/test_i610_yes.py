"""6.1.0 KI-512: the yes to the card holds for the card he said it to, though the agent changed that card and put it back; and the program locks it."""
import json, pathlib, re

I610_YES = "內容對，可以開工"
I610_CARD = """# 專案初衷卡

- 專案：訂單總表
- 模式：小白
- 狀態：DRAFT
- 版次：1
- 使用者確認時間：NONE
- 使用者確認原話：NONE
- 一句話：每個月把三家店的檔合成一張表，給店長看

| 編號 | 類別 | 內容（使用者的話） | 怎麼算做到 |
|---|---|---|---|
| B-1 | 給誰 | 店長，月初對帳時用 | 打開就看得到每天每店的金額 |
| B-2 | 一定要有 | 一天一列、一家店一欄（待確認） | 列數等於當月天數 |
| B-3 | 絕對不要 | 改到原始檔 | 原始檔的時間沒變 |

## 限制

- 不花錢

## 未決事項

- 無

## 現成方案調查

- 找過試算表內建的合併 → 不合用，欄位不同

## 不問使用者、由總監決定的事

- 用 Python 做
"""
I610_MARK, I610_CLEAN, I610_MORE = "一家店一欄（待確認）", "一家店一欄", "一家店一欄，可疑的單照算"


class I610Talk:
    """A made-up conversation and its card: what he says, and what the agent writes. A shell change is on the disk only."""

    def __init__(self, tmp, name):
        self.root, self.n = tmp / name, 0
        self.card, self.log = self.root / "DIRECTOR/BRIEF.md", self.root / "chat.jsonl"
        self.card.parent.mkdir(parents=True)

    def add(self, row):
        self.n += 1
        row["timestamp"] = f"2026-01-01T00:{self.n:02d}:00.000Z"
        with self.log.open("a", encoding="utf-8") as fh:
            fh.write(json.dumps(row, ensure_ascii=False) + "\n")
        return self

    def says(self, text):
        return self.add({"type": "user", "origin": {"kind": "human"}, "message": {"role": "user", "content": text}})

    def agent(self, *blocks):
        return self.add({"type": "assistant", "message": {"role": "assistant", "content": list(blocks)}})

    def tool(self, name, **args):
        return self.agent({"type": "tool_use", "id": f"t{self.n}", "name": name, "input": dict(args, file_path=str(self.card))})

    def write(self, text):
        self.card.write_bytes(text.encode("utf-8"))  # write_text has no newline= before Python 3.10
        return self.tool("Write", content=text)

    def shell(self, old, new):
        text = self.card.read_text(encoding="utf-8")
        assert old in text, old
        self.card.write_bytes(text.replace(old, new, 1).encode("utf-8"))
        return self

    def edit(self, old, new):
        return self.shell(old, new).tool("Edit", old_string=old, new_string=new)

    def approve(self, gate, words=I610_YES, **more):
        out = []
        code = gate.run(self.card, approve=True, out=out.append, from_chat=True, transcript=str(self.log), words=words, **more)
        return code, "\n".join(out)


def test_i610_512_a_yes_holds_for_the_card_it_was_given_on(tmp):
    """A change made and taken back after his yes does not ask him again; every version that is not letter for letter the one he said yes to still does,
    and the answer names the rows. The three lock fields are written by the program, and the card is put back when it is not approved."""
    seen = [0]

    def talk(name):
        seen[0] += 1
        return I610Talk(tmp, f"{name}{seen[0]}")

    def wrong(gate):
        bad = []

        def want(what, got, code, *words, without=()):
            if got[0] != code or any(w not in got[1] for w in words) or any(w in got[1] for w in without):
                bad.append(f"{what}: {got}")
        t = talk("plain").write(I610_CARD).says(I610_YES)
        want("nothing changed", t.approve(gate), 0, "verified=true")
        text = t.card.read_text(encoding="utf-8")
        bad.extend([] if re.search(r"狀態：LOCKED\n", text) and re.search(r"確認時間：20\d\d-\d\d-\d\d \d\d:\d\d\n", text) and f"確認原話：{I610_YES}\n" in text else [f"the lock: {text[:200]}"])
        want("again, the same card", t.approve(gate), 0)
        want("changed and put back", talk("back").write(I610_CARD).says(I610_YES).edit(I610_MARK, I610_CLEAN).edit(I610_CLEAN, I610_MARK).approve(gate), 0, "verified=true")
        t = talk("changed").write(I610_CARD).says(I610_YES).edit(I610_MARK, I610_MORE)
        before = t.card.read_bytes()
        want("changed", t.approve(gate), 1, "STALE_WORDS", "B-2", "待確認", "可疑的單照算", without=("B-1",))
        bad.extend([] if t.card.read_bytes() == before else ["the card was not put back"])
        want("then put back", t.edit(I610_MORE, I610_MARK).approve(gate), 0)
        # what must still be asked
        want("yes to another version", talk("other").write(I610_CARD).edit(I610_MARK, I610_CLEAN).says(I610_YES).edit(I610_CLEAN, I610_MARK).approve(gate), 1, "STALE_WORDS")
        want("said before the card", talk("early").says(I610_YES).write(I610_CARD).approve(gate), 1, "STALE_WORDS")
        want("a change the record does not show", talk("shell").write(I610_CARD).says(I610_YES).shell("- 不花錢", "- 可以花錢").edit(I610_MARK, I610_CLEAN)
             .edit(I610_CLEAN, I610_MARK).approve(gate), 1, "STALE_WORDS", "可以花錢")
        t = talk("unseen")
        t.card.write_text(I610_CARD, encoding="utf-8")
        want("a card the record never showed", t.says(I610_YES).edit(I610_MARK, I610_CLEAN).edit(I610_CLEAN, I610_MARK).approve(gate), 1, "STALE_WORDS")
        want("he said more after it", talk("mind").write(I610_CARD).says(I610_YES).edit(I610_MARK, I610_CLEAN).says("等等，先不要").edit(I610_CLEAN, I610_MARK).approve(gate), 1, "READ_FIRST", "先不要")
        want("he did not say it", talk("nobody").write(I610_CARD).says("我再想想").approve(gate), 1, "NO_USER_WORDS")
        want("the agent said it", talk("self").write(I610_CARD).agent({"type": "text", "text": I610_YES}).approve(gate), 1, "SELF_APPROVAL")
        want("a must is missing", talk("gap").write(I610_CARD.replace("| B-1 | 給誰 | 店長，月初對帳時用 | 打開就看得到每天每店的金額 |\n", "")).says(I610_YES).approve(gate), 1, "INCOMPLETE_SPEC")
        return bad
    check("i610 512 a yes holds, and no other one does", not (left := wrong(load_tool_240("spec_gate"))), left)
    for what, old, new in (("never holds", "index < cut and (his is None or spec_core(his) != spec_core(now))", "index < cut"),
                           ("holds for any version", "(his is None or spec_core(his) != spec_core(now))", "(his is None)"),
                           ("holds for a card nobody saw", "(his is None or spec_core(his) != spec_core(now))", "(his is not None and spec_core(his) != spec_core(now))"),
                           ("the last version counts, not his", "        if index >= at:\n            break\n", ""),
                           ("the card is left locked", 'if before is not None and status != "PASS":', "if False:")):
        module = mutant(TOOLS / "spec_gate.py", [(old, new)], "i610yes")
        if module:
            killed(f"i610 512 {what}", wrong(module))
    gate = load_tool_240("spec_gate")
    card = tmp / "BRIEF.md"
    text = I610_CARD.replace("- 狀態：DRAFT", "<!-- 狀態：先寫\nDRAFT -->\n- 狀態：DRAFT  <!-- LOCKED 才算 -->").replace("\n", "\r\n")
    card.write_bytes(text.encode("utf-8-sig"))
    before = gate.lock_card(card, I610_YES)
    after = card.read_bytes().decode("utf-8")
    check("i610 512 only the three lines change", before == text.encode("utf-8-sig") and "<!-- 狀態：先寫\r\nDRAFT -->\r\n- 狀態：LOCKED\r\n" in after and
          sum(a != b for a, b in zip(before.decode("utf-8").split("\r\n"), after.split("\r\n"))) == 3 and len(after.split("\r\n")) == len(text.split("\r\n")), after[:300])
    card.write_text(I610_CARD.replace("- 使用者確認時間：NONE\n", ""), encoding="utf-8")
    check("i610 512 a card without the field is not touched", gate.lock_card(card, I610_YES) is None and "DRAFT" in card.read_text(encoding="utf-8"))

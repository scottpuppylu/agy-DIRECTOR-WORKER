#!/usr/bin/env python3
"""Manual-step scan (5.0.0, KI-040, P-06): find sentences in the rules pack that hand a technical step to the user
(the PO) instead of letting a tool or an agent do it. Run on the whole pack before a release.
5.2.0 (KI-383): a reminder. Whether a sentence hands over a step is read from words, so a hit never stops a release or a
CI run (exit 0); the lines are shown and the agent who releases reads them. The word lists get no more words.

  manual_step_scan.py [PATH ...] [--summary]

PATH: files or folders (folders: every *.md under them, and the docstrings / printed text of *.py files are NOT
scanned - only Markdown); default: README.md, docs/ and templates/ beside the tools folder, tools/README.md and
tools/guard_rules.json. A .json file is read for its "reason", "allowed", "purpose" and "why_not_remind" texts only,
reported as `<file>:<rule id>`.
Fenced code blocks, inline `code` and HTML comments are not read (they are commands for agents and tools, or notes).

A line is a hit (MANUAL_STEP) when it has one of:
  ASK_USER   請／叫／要 + 使用者／PO／你／您 + an action verb (跑、執行、貼、輸入、按、點、開、設定、改、刪、裝、置頂、
             合併、複製、重開、登入; 5.0.0 KI-258: 儲值、付款, but not 付款方式／付款資訊 and other nouns),
             or "ask the user to <verb>" / "have the user <verb>" (pay, top up too)
  MANUAL     手動 / by hand within 12 characters of 使用者／用戶／PO／你／您, or "the user ... manually" (手動 alone
             is often the agent's own work, such as 手動輪詢 log: that is not a step for the user)
  TERMINAL   貼到／貼進／貼在終端機 (paste into a terminal)
  HOOKS_UI   "Review hooks" or the /hooks command (the user approving hooks by hand)
  YOU_DO     要你做的事 (the PO_MESSAGE heading that invites manual steps; the heading is 要你決定的事)
  GUARD_OFF  (5.0.0 KI-043, P-07) advice to turn the guard off or hand-edit its rules: 停用／關掉／移除／跳過 + hook／
             門禁, "disable / remove / bypass the hook", 改／手改 + guard_rules／門禁規則表, "edit the rules table";
             read with inline code kept, so `guard_rules.json` in backticks still counts. A stuck report names the
             blocked step and asks the Director; the guard stays on and its rules change only by a work order.
A match is skipped when a negation stands in it or in the 8 characters before it (不、別、免、無須、沒有、no need,
never, not).
Decisions are not steps: a line with 要你決定、請選、請決定、請回覆 or 請確認 is never a manual-step hit, nor one with
點頭 that says the nod is given in the chat (對話、聊天、訊息、原話、chat、conversation, transcript: C1A ruling 12,
the nod is the user's own message); GUARD_OFF is checked on every line all the same. A line that has to name
such a step (for example the rule text of this scanner) carries `<!-- manual-step: ok <why> -->`; an ok marker without
a reason does not count.

Output: nothing and exit 0 when there is no hit (--summary adds `MANUAL_SCAN: OK files=n`). Hits: one line each,
`MANUAL_STEP <file>:<line> <kind> <text>`, then `MANUAL_SCAN: WARN files=n hits=n`, exit 0. A path that cannot be
read: exit 2.

Prior art: Vale (https://vale.sh, MIT) runs regex rule packs over prose and is already used by lang_check --plain;
textlint and alex do the same for Node. The rules here are a fixed, small list in Chinese and English, the gate must
run with the standard library on every variant's CI, and Vale is optional there, so this is a short scanner; a Vale
style with the same patterns can be added later without changing the rule list.
"""
import argparse
import json
import pathlib
import re
import sys

HERE = pathlib.Path(__file__).resolve().parent
VERBS = "跑|執行|貼|輸入|按|點|開|設定|改|刪|裝|安裝|置頂|合併|複製|重開|登入|手動"
# 5.0.0 C3L4 (KI-258): paying is the PO's decision, never a step to hand over; 付款方式 / 付款資訊 and the like
# name a thing (the payment method in a description), not the act
VERBS += "|儲值|付款(?!方式|資訊|明細|紀錄|記錄|頁|條件|期限|金額)"
PERSON = r"(?:使用者|用戶|PO|你|您)"
NEGATIONS = ("不", "別", "免", "無須", "無需", "沒有", "no need", "never", "not ", "don't", "do not")
RULES = (
    ("ASK_USER", re.compile(rf"(?:請|叫|要)\s*{PERSON}\s*(?:自己|本人|親自|手動|先|再|去|到|\s)*(?:{VERBS})")),
    ("ASK_USER", re.compile(r"(?i)\b(?:ask|tell|have|get) the (?:user|po|owner) to (?:run|paste|click|type|open|edit|"
                            r"set|delete|install|pin|merge|copy|restart|log ?in|approve|pay|top up)\b")),
    ("MANUAL", re.compile(rf"{PERSON}[^。；;.!?！？]{{0,12}}(?:手動|by hand)|(?:手動|by hand)[^。；;.!?！？]{{0,12}}"
                          rf"{PERSON}|(?i:(?:\bthe (?:user|po|owner)\b[^.;!?]{{0,30}}\bmanually\b))")),
    ("TERMINAL", re.compile(r"貼(?:到|進|在)終端機")),
    ("HOOKS_UI", re.compile(r"(?i)\breview hooks\b|(?<![\w/.-])/hooks\b")),
    ("YOU_DO", re.compile(r"要你做的事")),
)
GUARD_OFF = re.compile(
    r"(?i)(?:停用|關掉|關閉|移除|拿掉|卸載|卸除|跳過|繞過)\s*(?:這個|整個|the\s+)?(?:hook|hook_guard|門禁|守衛)"
    r"|\b(?:disable|remove|turn off|uninstall|bypass|skip)\s+(?:the\s+|this\s+)?(?:hook_guard|hooks?|guard)\b"
    r"|(?:手改|改掉|編輯|修改|改)\s*(?:一下\s*)?(?:guard_rules(?:\.json)?|門禁規則表?|規則表)"
    r"|(?:guard_rules(?:\.json)?|門禁規則表?)[^。；;.!?！？]{0,20}(?:改成|改為|設成|設為|拿掉|刪掉)"
    r"|\b(?:edit|change|modify)\s+(?:the\s+)?(?:guard_rules(?:\.json)?|rules table)")
DECISION = re.compile(r"要你決定|請選|請決定|請回覆|請確認")
# 5.0.0 C1A ruling 12: a nod (點頭) is a decision only as the user's own message in the chat (the transcript's
# user role), so the line has to say where the nod is given; a nod plus a click or a command is still a step.
NOD = re.compile(r"點頭")
CHAT = re.compile(r"(?i)對話|聊天|訊息|原話|transcript|\bchat\b|conversation")
OK_MARK = re.compile(r"<!--\s*manual-step:\s*ok\s+\S.*?-->")
FENCE = re.compile(r"^\s*(```|~~~)")
INLINE_CODE = re.compile(r"`[^`\n]*`")
COMMENT = re.compile(r"<!--.*?-->")


def default_paths():
    root = HERE.parent
    return [p for p in (root / "README.md", root / "docs", root / "templates", HERE / "README.md",
                        HERE / "guard_rules.json") if p.exists()]


def markdown_files(paths):
    for path in paths:
        path = pathlib.Path(path)
        if path.is_dir():
            yield from sorted(p for p in path.rglob("*.md") if p.is_file())
        else:
            yield path


def negated(prose, match):
    """True when the few characters before a match, or the match itself, say the step is NOT asked (不要請 PO 自己跑,
    使用者不必手動改, no need to ...)."""
    window = prose[max(0, match.start() - 8):match.end()].lower()
    return any(word in window for word in NEGATIONS)


def hits(text):
    """[(line number, kind, text)] of one Markdown text."""
    found, fence = [], None
    for n, line in enumerate(text.splitlines(), 1):
        mark = FENCE.match(line)
        if mark:
            fence = None if fence and line.strip().startswith(fence) else (fence or mark.group(1))
            continue
        if fence or OK_MARK.search(line):
            continue
        prose = COMMENT.sub(" ", INLINE_CODE.sub(" ", line))
        decision = DECISION.search(prose) or (NOD.search(prose) and CHAT.search(prose))
        kind = None if decision else next((kind for kind, rule in RULES for m in rule.finditer(prose)
                                           if not negated(prose, m)), None)
        # GUARD_OFF is never a decision: a decision word on the line does not let turn-it-off advice through
        plain = COMMENT.sub(" ", line).replace("`", "")
        kind = kind or next(("GUARD_OFF" for m in GUARD_OFF.finditer(plain) if not negated(plain, m)), None)
        if kind:
            found.append((n, kind, line.strip()[:160]))
    return found


JSON_PROSE = ("reason", "allowed", "purpose", "why_not_remind")


def json_texts(text):
    """[(rule id or key path, text)] of the prose strings of a rules file: "reason" and "allowed" (5.0.0 KI-043),
    "purpose" and "why_not_remind" (C1A ruling 15: the whole rules table is read, not only what a deny shows)."""
    out = []

    def walk(node, where):
        if isinstance(node, dict):
            here = node.get("id") if isinstance(node.get("id"), str) else where
            for key, value in node.items():
                if key in JSON_PROSE and isinstance(value, str):
                    out.append((here or key, value))
                else:
                    walk(value, here or (key if isinstance(value, dict) else where))
        elif isinstance(node, list):
            for item in node:
                walk(item, where)
    walk(json.loads(text), "")
    return out


def main(argv=None):
    sys.stdout.reconfigure(encoding="utf-8")
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("paths", nargs="*", metavar="PATH")
    ap.add_argument("--summary", action="store_true", help="print the MANUAL_SCAN line also when there is no hit")
    a = ap.parse_args(argv)
    paths = a.paths or default_paths()
    files, total = 0, 0
    for path in markdown_files(paths):
        try:
            text = path.read_text(encoding="utf-8-sig")
            found = ([(where, kind, line) for where, said in json_texts(text) for _, kind, line in hits(said)]
                     if path.suffix.lower() == ".json" else hits(text))
        except (OSError, UnicodeError, ValueError) as error:
            print(f"MANUAL_SCAN: INVALID cannot read {path} ({type(error).__name__})")
            return 2
        files += 1
        for n, kind, line in found:
            total += 1
            print(f"MANUAL_STEP {path.as_posix()}:{n} {kind} {line}")
    if not files:  # 5.0.0 C3W (R-1, KI-208 widened): nothing scanned is not a pass
        print(f"MANUAL_SCAN: EMPTY files=0 (no Markdown or rules file under {', '.join(map(str, paths))}; not a pass)")
        return 2
    if total:
        print(f"MANUAL_SCAN: WARN files={files} hits={total}")
        return 0
    if a.summary:
        print(f"MANUAL_SCAN: OK files={files}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())

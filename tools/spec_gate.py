#!/usr/bin/env python3
"""Spec gate (3.0.0, R6 + R7 + C1): no dispatch before the requirements are talked through and the user confirmed
them. Only reads, except `approve`, which writes one snapshot file. The same gate in general and beginner mode: it
does not depend on hook_guard (beginner mode installs no hook), gate_check.py --hash and dispatch_check.py --log run it.

  spec_gate.py check   [--brief DIRECTOR/BRIEF.md] [--snapshot-dir DIR]
  spec_gate.py approve [--brief DIRECTOR/BRIEF.md] [--snapshot-dir DIR] [--from-chat [--transcript FILE]]

--brief defaults to DIRECTOR/BRIEF.md under the current folder; --snapshot-dir to brief-history/ beside the brief.

The brief (templates/BRIEF.md) fails when any of these holds:
  NOT_LOCKED       `狀態：LOCKED` is missing (a draft is not a confirmed spec) or `版次` is not a number
  NO_CONFIRM_TIME  `使用者確認時間` is empty, NONE or a <placeholder>
  NO_CONFIRM_WORDS `使用者確認原話` (the user's own words when confirming) is empty, NONE or a <placeholder>
  OPEN_ITEMS       the `## 未決事項` section is missing, or one of its items starts with neither 已解決：
                   nor 暫緩： with the user's words in 「…」 (write `- 無` when there are none)
  INCOMPLETE_SPEC  R6's content is not written (review P1-2): `一句話` is empty or a <placeholder>; the B table has no
                   `給誰` row or no `一定要有` row; a B row's 內容 or 怎麼算做到 is empty or a <placeholder>; or the
                   `## 限制` section is missing or has no `- ` item other than a <placeholder> (`- 無` is an answer)
  NO_PRIOR_ART     the `## 現成方案調查` section (R7: what was searched, what is used, why not the others) is missing
                   or has no `- ` item other than a <placeholder> (the instruction text does not count)
  NOT_APPROVED     check only: no snapshot of this exact brief in the snapshot folder; `approve` writes it
  CHANGED          check only: snapshots exist, none of the latest 版次 is this brief: the brief changed after the
                   user confirmed it (or went back to an older approved 版次), so the spec goes back through the gate
                   (talk it over, 版次 +1, confirm again, approve again)
  REAPPROVE_WITHOUT_CONFIRM
                   approve only: snapshots exist and this brief is a new one, but its 版次 is not above the latest
                   snapshot's, or its 使用者確認時間 / 使用者確認原話 are the same as there: a changed brief is approved
                   again only after the user confirmed it again (an approve cannot wash a CHANGED away)

approve runs the same content checks and the REAPPROVE check; when they pass it writes <DIR>/<版次>-<sha256>.md atomically (the same file
`gate_check.py --brief --snapshot` writes; an identical file is kept) and prints the BRIEF_LOCKED line for
DIRECTOR_LOG.md. The sha256 reads CRLF as LF. These two are the only writers of the snapshot folder (5.0.0 KI-211):
hook_guard rule G45 stops every other write there (worker deny, Director ask).
5.0.0 KI-219 (總監 2026-12-12): a write G45 cannot see (a script file that writes there) is found afterwards. approve
and gate_check --snapshot also write <DIR>/HASHES.json (schema dw-brief-hashes/1: the sha256 of each snapshot and
approval record they wrote; a folder without the list takes in the snapshots and records already there the first
time). check reads it: APPROVAL_BROKEN when a listed file changed or is gone, a <版次>-<sha256>.md /
.approval.json is not listed (something else wrote it), a snapshot's content is not its name's hash, or the list
cannot be read. approve and gate_check --snapshot refuse to write while one is there, so they cannot take a stray
file in; only the snapshot and the record of the brief being approved may be written anew. The way out: put the
folder back as it was approved (git restore, a stray file moved out; G45 asks the user), then the user confirms
again and it is approved again. A folder with no list (written before 5.0.0) gets only the name check. Not seen: a
script that also rewrites HASHES.json.

5.0.0 (KI-031) approve --from-chat: the user says yes in the chat, the agent runs approve; nobody pastes a command.
The approval is still the user's: the tool checks the evidence before it writes anything.
  --transcript FILE  the host's chat record (Claude Code JSONL, or lines with role / content). `使用者確認原話` must
                     be in a user message (spaces, line breaks and 「」 ignored). Only text parts count: tool output
                     (tool_result), host <system-reminder> blocks, meta lines and side chains (a subagent's prompt is
                     the agent talking) do not. Words only in the agent's own messages: SELF_APPROVAL; nowhere:
                     NO_USER_WORDS; both FAIL with nothing written.
                     KI-209: the user's last mention of the words decides, and it must say them, not refuse or ask:
                     NEGATED_WORDS when the clause before them ends in a no (不 / 別 / 沒 / 未 / 勿 / 莫 / 甭, then only
                     words like 要 / 用 / 准 / 能 / 先 / 再 / 有: 「不要核准」「先別核准」「還沒有要核准」「要不要核准」;
                     don't / not / never), or they are asked (…嗎 / 呢, or a ？ right after them). A clause starts after
                     a line break or a 。，、；：！？ mark, so 「好，核准」「沒問題，核准」「不用改了，核准」 are a yes.
                     KI-210: only words said after the agent last wrote the spec part of the card count: the
                     transcript's Write / Edit / MultiEdit calls on this brief are replayed (from the first Write, and
                     back from the file for edits), and a call that changes 專案 / 模式 / 一句話 / 第一階段 / the B
                     table / 限制 (or writes a card without these words) is a spec change. Filling in LOCKED / 版次 /
                     time / words, 未決事項 settled by the user's answer, and the other sections are not. The words
                     must also be newer than the latest approval record of another card (recorded_at), when the
                     message has a time. Words only before that: STALE_WORDS, nothing written.
                     KI-223 (總監 2026-12-12): a card first written already LOCKED with these words (the yes to a
                     card shown in the chat) is the record of that yes, not a spec change: it is spared only the
                     "after the spec" rule. Only the yes in the user's most recent message before that write counts
                     (a message the user typed: tool output, host blocks such as <system-reminder> or
                     <task-notification> and "[Request interrupted by user]" are none), or the words said after the
                     write; an older yes is STALE_WORDS, nothing written. Not seen: a card written by a shell command.
  without it         the honest record: the words written on the card count, marked source=brief verified=false
                     status=UNVERIFIED (C1A ruling 11; the variant hooks give the transcript; base has none):
                     approve and check print a `~ UNVERIFIED` warning line, gate_check a WARN line; never a FAIL.
  unreadable         a --transcript that cannot be read (missing, locked, not UTF-8) is the same honest record, not a
                     block (KI-223, 總監 2026-12-12): a `~ NO_TRANSCRIPT` warning line and why=NO_TRANSCRIPT in the
                     record (the key the Antigravity hook writes), then the UNVERIFIED warning as above.
It writes <DIR>/<版次>-<sha256>.approval.json (schema dw-approval/1: brief sha256, sha256 of the words, confirm time,
source, verified, transcript path and sha256, message time, recorded_at from the clock) and prints an APPROVAL line.
check then also reads that record: APPROVAL_MISMATCH when its words hash is not the card's, APPROVAL_BROKEN when it
cannot be read. A card approved without --from-chat has no record; check does not ask for one.

5.0.0 (KI-214) the way to approve is the platform's: every message that says how to approve (NOT_APPROVED, CHANGED,
REAPPROVE_WITHOUT_CONFIRM, APPROVAL_BROKEN, APPROVAL_MISMATCH) or how to re-check an UNVERIFIED approval names the
way of this install, never one host's command. The base way: the agent runs approve --from-chat (the Claude Code,
Codex and DeepSeek hooks add the transcript). A variant whose agent may not run approve (Antigravity: its
PreInvocation hook approves) writes its own way in adapters/<name>/VARIANT.json beside tools/: "approval_how" (how
to approve) and "approval_verify" (how to re-check; without it approval_how is the re-check too). Variant code that
loads this file may set APPROVAL_HOW = {"approve": ..., "verify": ...} instead; it wins over VARIANT.json as a
whole (the two are not mixed). A value that is not a non-empty string, a VARIANT.json that cannot be read, two
that disagree, or a reinstall backup folder (.bak) leave the base way; gate_check and dispatch_check load this
file and print the same way.

Last line `SPEC_GATE: PASS|FAIL|INVALID brief=<path> ...`. Exit 0 PASS, 1 FAIL, 2 INVALID (the brief is missing,
empty or not UTF-8: no result is never a pass).
"""
import argparse
import datetime
import hashlib
import importlib.util
import json
import os
import pathlib
import re
import sys

PLACEHOLDER = re.compile(r"<(?!!--)[^<>\n]+>")
EMPTY = ("", "none", "無", "n/a", "na", "-", "—")


def load_common():
    spec = importlib.util.spec_from_file_location("dw_common", pathlib.Path(__file__).with_name("_common.py"))
    common = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(common)
    return common


def brief_hash(data):
    return hashlib.sha256(data.replace(b"\r\n", b"\n")).hexdigest()


def strip_comments(text):
    return re.sub(r"<!--.*?-->", "", text, flags=re.S)


def field(text, name):
    """The value of a `- name：value` line, or None when the line is missing."""
    m = re.search(rf"^\s*[-*]?\s*{name}\s*[:：][ \t]*(.*)$", text, re.M)
    return m.group(1).strip() if m else None


def filled(value):
    return value is not None and value.strip().lower() not in EMPTY and not PLACEHOLDER.search(value)


def section(text, title):
    """The lines of the `## title...` section up to the next `## ` heading, or None when it is missing."""
    m = re.search(rf"^##[ \t]+{title}[^\n]*\n(.*?)(?=^##[ \t]|\Z)", text, re.M | re.S)
    return m.group(1).splitlines() if m else None


def items(lines):
    return [re.sub(r"^\s*[-*]\s+", "", line).strip() for line in lines if re.match(r"^\s*[-*]\s+\S", line)]


def revision(text):
    m = re.search(r"^\s*[-*]?\s*版次\s*[:：]\s*(\d+)\s*$", text, re.M)
    return int(m.group(1)) if m else None


SNAPSHOT_NAME = re.compile(r"(\d+)-([0-9a-f]{64})\.md")
HISTORY_NAME = re.compile(r"\d+-[0-9a-f]{64}(?:\.md|\.approval\.json)")  # 5.0.0 KI-219: what approve writes
HASH_LIST = "HASHES.json"
UNLISTED = "HASHES.json 沒有它：不是 spec_gate approve／gate_check --snapshot 寫的"


def snapshots(folder):
    """[(版次, path)] of the <版次>-<sha256>.md snapshots in folder, ordered by the 版次 number (10 after 9)."""
    folder = pathlib.Path(folder)
    found = [(int(m.group(1)), path) for path in (folder.glob("*-*.md") if folder.is_dir() else [])
             if (m := SNAPSHOT_NAME.fullmatch(path.name))]
    return sorted(found, key=lambda pair: (pair[0], pair[1].name))


BASE_APPROVAL_HOW = {  # 5.0.0 KI-214: the base way; a variant names its own (module docstring)
    "approve": "代理跑 `spec_gate.py approve --from-chat`，有對話紀錄時加 `--transcript <對話紀錄>`",
    "verify": "有對話紀錄時跑 `spec_gate.py approve --from-chat --transcript <對話紀錄>`",
}
VARIANT_KEYS = {"approve": "approval_how", "verify": "approval_verify"}
APPROVAL_HOW = None  # variant code that loads this module: {"approve": ..., "verify": ...}; it wins


def variant_approval_how(tools_dir=None):
    """5.0.0 KI-214: {kind: text} that adapters/*/VARIANT.json beside the tools folder set. A file that cannot be read,
    a value that is not a non-empty string, two files that disagree and a reinstall backup folder give nothing."""
    folder = pathlib.Path(tools_dir) if tools_dir else pathlib.Path(__file__).resolve().parent
    found = {}
    for path in sorted(folder.parent.glob("adapters/*/VARIANT.json")):
        if ".bak-" in path.parent.name or path.parent.name.endswith(".bak"):
            continue
        try:
            data = json.loads(path.read_text(encoding="utf-8-sig"))
        except (OSError, UnicodeError, ValueError):
            continue
        for kind, key in VARIANT_KEYS.items():
            value = data.get(key) if isinstance(data, dict) else None
            if isinstance(value, str) and value.strip():
                found.setdefault(kind, set()).add(value.strip())
    return {kind: values.pop() for kind, values in found.items() if len(values) == 1}


def approval_how(kind):
    """5.0.0 KI-214: how this install approves ("approve") or re-checks an UNVERIFIED approval ("verify"):
    APPROVAL_HOW set by variant code, else adapters/*/VARIANT.json, else the base way. The first of these that names
    a way is taken whole (two sources are not mixed); one that names only how to approve re-checks the same way (its
    approval checks the chat itself)."""
    own = {}
    if isinstance(APPROVAL_HOW, dict):
        own = {kind: text.strip() for kind, text in APPROVAL_HOW.items()
               if kind in BASE_APPROVAL_HOW and isinstance(text, str) and text.strip()}
    own = own or variant_approval_how()
    if "approve" in own and "verify" not in own:
        own["verify"] = own["approve"]
    return own.get(kind) or BASE_APPROVAL_HOW[kind]


def reapprove_problem(data, folder):
    """3.0.0 review P1-1: None, or why approving this brief would wash a CHANGED away. With snapshots there, a brief
    that is not one of them needs a 版次 above the latest snapshot's and a confirm time and words of its own."""
    found = snapshots(folder)
    sha = brief_hash(data)
    latest_rev, latest = found[-1] if found else (None, None)
    if not found or any(rev == latest_rev and path.name.endswith(f"-{sha}.md") and brief_hash(path.read_bytes()) == sha
                        for rev, path in found):
        return None  # the latest approved brief itself: approve again keeps its file
    text = strip_comments(data.decode("utf-8-sig", errors="replace"))
    try:
        old = strip_comments(latest.read_bytes().decode("utf-8-sig"))
    except (OSError, UnicodeDecodeError):
        old = ""
    rev, why = revision(text), []
    if rev is None or rev <= latest_rev:
        why.append(f"版次 {rev} 沒有大於最近核准的 {latest_rev}")
    for name in ("使用者確認時間", "使用者確認原話"):
        if field(text, name) == field(old, name):
            why.append(f"{name}和 {latest.name} 一樣")
    if not why:
        return None
    return ("REAPPROVE_WITHOUT_CONFIRM: 初衷卡在核准之後改過，可是" + "、".join(why)
            + "；改過的需求要先給使用者看、版次 +1、記下這次確認的時間和原話，再核准（核准方法："
            + approval_how("approve") + "）")


def brief_rows(text):
    """[(B-n, cells)] of the B table's rows; rows inside ``` fences do not count."""
    text = re.sub(r"^[ \t]*```.*?^[ \t]*```[^\n]*$", "", text, flags=re.M | re.S)
    rows = []
    for line in text.splitlines():
        if line.lstrip().startswith("|"):
            cells = [cell.strip() for cell in line.strip().strip("|").split("|")]
            key = re.sub(r"[*`\s]", "", cells[0])
            if re.fullmatch(r"B-\d+", key):
                rows.append((key, cells))
    return rows


def spec_problems(text):
    """[(INCOMPLETE_SPEC, why)]: R6 items 1-4 (給誰, 一定要有, 絕對不要, 怎麼算做到) and the limits are written."""
    found = []
    if not filled(field(text, "一句話")):
        found.append(("INCOMPLETE_SPEC", "「一句話」沒填：用使用者自己的話寫這個東西是什麼、給誰用"))
    rows = brief_rows(text)
    for kind in ("給誰", "一定要有"):
        if not any(len(cells) > 1 and kind in cells[1] for _, cells in rows):
            found.append(("INCOMPLETE_SPEC", f"B 表沒有「{kind}」那一列"))
    for key, cells in rows:
        if len(cells) < 4 or not filled(cells[2]) or not filled(cells[3]):
            found.append(("INCOMPLETE_SPEC", f"{key} 的內容或「怎麼算做到」沒填（還是空的或 <…>）"))
    limits = section(text, "限制")
    if limits is None or not [item for item in items(limits) if item and not PLACEHOLDER.search(item)]:
        found.append(("INCOMPLETE_SPEC", "「## 限制」沒寫：預算、時間、平台、授權……使用者說過的限制；沒有就寫「- 無」"))
    return found


def content_problems(text):
    """[(code, plain-words reason)] for the brief's content; [] when it is a complete, confirmed spec."""
    text = strip_comments(text)
    found = []
    if not re.search(r"^\s*[-*]?\s*狀態\s*[:：]\s*LOCKED\s*$", text, re.M) or revision(text) is None:
        found.append(("NOT_LOCKED", "初衷卡還不是 LOCKED（或版次不是數字）：使用者還沒確認這份規格"))
    if not filled(field(text, "使用者確認時間")):
        found.append(("NO_CONFIRM_TIME", "沒有記使用者確認的時間（讀系統時鐘寫上）"))
    if not filled(field(text, "使用者確認原話")):
        found.append(("NO_CONFIRM_WORDS", "沒有記使用者確認時說的原話"))
    open_lines = section(text, "未決事項")
    if open_lines is None:
        found.append(("OPEN_ITEMS", "少了「## 未決事項」一節（沒有未決事項就寫「- 無」）"))
    else:
        listed = items(open_lines)
        if not listed:
            found.append(("OPEN_ITEMS", "「未決事項」是空的；沒有未決事項就寫「- 無」"))
        for item in listed:
            if item.lower() in EMPTY[1:]:
                continue
            settled = re.match(r"已解決[:：][ \t]*\S", item) or (  # review P2-1: the item starts with it
                re.match(r"暫緩[:：]", item) and re.search(r"「[^」]+」", item))
            if PLACEHOLDER.search(item) or not settled:
                found.append(("OPEN_ITEMS", f"未決事項還沒清掉：「{item[:60]}」（寫「已解決：…」，或「暫緩：使用者原話「…」」）"))
    found += spec_problems(text)
    prior = section(text, "現成方案調查")
    real = [item for item in items(prior or []) if filled(item)]
    if prior is None or not real:
        found.append(("NO_PRIOR_ART", "「現成方案調查」是空的：動手前先找現成的，寫下找了什麼、用哪個、不用的理由"))
    return found


def squash(text):
    """The words without spaces and outer quotes, for a match that ignores line breaks and 「」."""
    return re.sub(r"\s+", "", text or "").strip("「」『』“”\"'")


def message_texts(entry):
    """(role, text, time) of one transcript line, or None. Claude Code JSONL ({"type", "message": {"role",
    "content"}}) and plain {"role", "content"} lines; only text parts count (a tool_result is tool output, not the
    user), host-injected <system-reminder> blocks are dropped, and side chains (a subagent's prompt) are skipped."""
    if not isinstance(entry, dict) or entry.get("isSidechain") or entry.get("isMeta") or "toolUseResult" in entry:
        return None
    message = entry.get("message") if isinstance(entry.get("message"), dict) else entry
    role, content = message.get("role"), message.get("content")
    if role not in ("user", "assistant"):
        return None
    parts = [content] if isinstance(content, str) else [
        part.get("text", "") for part in content if isinstance(part, dict) and part.get("type") == "text"
    ] if isinstance(content, list) else []
    text = re.sub(r"<system-reminder>.*?</system-reminder>", " ", "\n".join(parts), flags=re.S)
    return role, text, entry.get("timestamp")


# 5.0.0 KI-223: what the host puts in a user line that the user did not type
HOST_BLOCKS = re.compile(r"<(task-notification|command-name|command-message|command-args|local-command-stdout|"
                         r"local-command-stderr|local-command-caveat)>.*?</\1>|\[Request interrupted by user[^\]]*\]",
                         re.S)


def user_spoke(entry):
    """5.0.0 KI-223: True when a transcript line is a message the user typed (message_texts, then host blocks out)."""
    found = message_texts(entry)
    return bool(found and found[0] == "user" and HOST_BLOCKS.sub(" ", found[1]).strip())


# 5.0.0 KI-209: a no right before the words (the no, then only words like 要 / 先 / 再 / 有 up to them), in Chinese or
# English (the text is squashed, so English words run together: "don'tapprove")
NEGATION = re.compile(r"(?:[不別别沒没未勿莫甭][要用准能可以必需想先再急著着會会太去來来幫帮給给就直接馬上马現在现立刻有]{0,6}"
                      r"|n't|n’t|not|never|dont)$", re.I)
STOPS = set("。．.!！?？;；,，、:：…~～")
QUOTES = "「『“\"'"


def asked(rest):
    """5.0.0 KI-209: True when the text right after the words asks (…嗎 / …呢, or a ？ is the next mark)."""
    if re.match(r"[」』”\"'了啦吧呀]*(?:嗎|吗|么|麼|呢)", rest):
        return True
    return next((char for char in rest if char in STOPS), "") in ("?", "？")


def flat(text):
    """5.0.0 KI-209: (the text squashed like squash() but with inner quotes kept, line-break positions in it)."""
    out, breaks = [], set()
    for char in text or "":
        if char in "\r\n":
            breaks.add(len(out))
        elif not char.isspace():
            out.append(char)
    return "".join(out), breaks


def load_runtime():
    spec = importlib.util.spec_from_file_location("dw_runtime", pathlib.Path(__file__).with_name("_runtime.py"))
    runtime = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(runtime)
    return runtime


def older(stamp, since):
    """5.0.0 KI-210: True when the message has a time and it is before since (an aware datetime, or None)."""
    when = load_runtime().parse_iso(stamp) if since is not None and isinstance(stamp, str) else None
    return when is not None and when < since


def spec_core(text):
    """5.0.0 KI-210: the part of the card the user confirms: 專案, 模式, 一句話, 第一階段, the B table and 限制."""
    text = strip_comments(text)
    heads = re.findall(r"^[ \t]*[-*]?[ \t]*((?:專案|模式|一句話|第一階段)[^:：\n]*[:：].*)$", text, re.M)
    return ([re.sub(r"\s+", " ", head).strip() for head in heads], brief_rows(text),
            items(section(text, "限制") or []))


LOCK_LINE = re.compile(r"^[ \t]*[-*]?[ \t]*(?:狀態|版次|使用者確認時間|使用者確認原話)[ \t]*[:：].*$", re.M)


def same_file(path, brief):
    try:
        return path and os.path.normcase(str(pathlib.Path(path).resolve())) == os.path.normcase(
            str(pathlib.Path(brief).resolve()))
    except (OSError, ValueError):
        return False


def brief_steps(entries, brief):
    """5.0.0 KI-210: [(line index, Write content or None, [(old, new, replace_all)])] of the agent's Write / Edit /
    MultiEdit calls on this brief in the transcript, in order."""
    steps = []
    for index, entry in enumerate(entries):
        message = entry.get("message") if isinstance(entry.get("message"), dict) else entry
        content = message.get("content")
        for part in content if isinstance(content, list) else []:
            if not isinstance(part, dict) or part.get("type") != "tool_use" or part.get("name") not in (
                    "Write", "Edit", "MultiEdit"):
                continue
            args = part.get("input") if isinstance(part.get("input"), dict) else {}
            if not same_file(args.get("file_path"), brief):
                continue
            if part["name"] == "Write":
                steps.append((index, str(args.get("content") or ""), []))
                continue
            edits = [args] if part["name"] == "Edit" else args.get("edits") if isinstance(args.get("edits"), list) else []
            steps.append((index, None, [(str(edit.get("old_string") or ""), str(edit.get("new_string") or ""),
                                         bool(edit.get("replace_all"))) for edit in edits if isinstance(edit, dict)]))
    return steps


def redo(text, edits, back=False):
    """The text with the edits made (back: taken back, last first), or None when one does not fit."""
    for old, new, every in reversed(edits) if back else edits:
        old, new = (new, old) if back else (old, new)
        if text is None or not old or old not in text:
            return None
        text = text.replace(old, new) if every else text.replace(old, new, 1)
    return text


def spec_written_at(entries, brief, want):
    """5.0.0 KI-210: (cut, locked). cut: the transcript line index of the agent's last write of the spec part of this
    card, or -1. KI-223 locked: the index of a write of a whole card already holding these words over no card the
    record showed (the card first written LOCKED), or -1; only when no spec change came after it."""
    steps = brief_steps(entries, brief)
    try:
        card = pathlib.Path(brief).read_bytes().decode("utf-8-sig")
    except (OSError, UnicodeDecodeError):
        card = None
    known = []  # (before, after) of each step, from the file back (a Write breaks the chain)
    for _, content, edits in reversed(steps):
        before = None if content is not None else redo(card, edits, back=True)
        known.insert(0, (before, card))
        card = before
    state, cut, locked = None, -1, -1
    for (index, content, edits), (back_before, back_after) in zip(steps, known):
        before = state if state is not None else back_before
        after = content if content is not None else redo(before, edits) if before is not None else None
        after = back_after if after is None and content is None else after
        if before is not None and after is not None:
            changed = spec_core(before) != spec_core(after)
        elif after is not None:  # a card written over one this record never showed: holds the yes, or is the spec
            changed = squash(field(strip_comments(after), "使用者確認原話")) != want
            locked = -1 if changed else index
        else:  # an edit with no known card around it: judged by its own text, lock lines left out
            changed = any(squash(LOCK_LINE.sub("", old)) != squash(LOCK_LINE.sub("", new)) for old, new, _ in edits)
        if changed:
            cut = index
        state = after
    return cut, (locked if locked > cut else -1)


def chat_evidence(words, transcript, brief=None, since=None):
    """5.0.0 KI-031: (evidence dict, None) when the user's own words are in a user message of the host transcript,
    else (None, problem line). The agent's own messages and tool output never count. KI-209: the user's last mention
    decides and must not be a no or a question. KI-210: with brief, only words after the agent last wrote the spec
    part of that card count; with since, only words said after that time (when the message has a time). KI-223: a
    card first written LOCKED takes only the yes of the user's latest message before that write, or one after it."""
    want = squash(words)
    path = pathlib.Path(transcript)
    try:
        data = path.read_bytes()
        lines = data.decode("utf-8-sig").splitlines()
    except (OSError, UnicodeDecodeError) as error:
        return None, f"NO_TRANSCRIPT: 讀不到對話紀錄 {path}（{type(error).__name__}）"
    entries = []
    for raw in lines:
        try:
            entry = json.loads(raw)
        except ValueError:
            continue
        if isinstance(entry, dict):
            entries.append(entry)
    cut, locked = spec_written_at(entries, brief, want) if brief is not None else (-1, -1)
    latest = max((at for at in range(max(locked, 0)) if user_spoke(entries[at])), default=-1)
    said_by, stance, stale, earlier = set(), None, False, False
    for index, entry in enumerate(entries):
        found = message_texts(entry)
        said, breaks = flat(found[1]) if found else ("", set())
        start = said.rfind(want) if want else -1
        if start < 0:
            continue
        if found[0] != "user":
            said_by.add(found[0])
            continue
        if index < cut or older(found[2], since):
            stale = True
            continue
        if index < locked and index != latest:  # KI-223: not the user's latest message before the LOCKED card
            earlier = True
            continue
        end = start + len(want)
        begin = max([0] + [at + 1 for at in range(start) if said[at] in STOPS] + [at for at in breaks if at <= start])
        clause = said[begin:start].rstrip(QUOTES)
        stance = (bool(NEGATION.search(clause) or asked(said[end:])), found)
    if stance and not stance[0]:
        return {"source": "transcript", "verified": True, "transcript": path.as_posix(),
                "transcript_sha256": hashlib.sha256(data).hexdigest(), "message_time": stance[1][2]}, None
    if stance:
        quoted = re.sub(r"\s+", " ", stance[1][1]).strip()
        return None, (f"NEGATED_WORDS: 使用者最後一次提到確認原話是「{quoted[:80]}」，這是否定或問句，不是確認；"
                      "要使用者在對話裡直接說出確認原話")
    if stale:
        return None, ("STALE_WORDS: 使用者說這句確認原話是在代理最後一次寫規格（初衷卡的一句話、B 表、限制）"
                      "之前，或在上一次核准之前；規格寫好給使用者看過之後，要使用者再確認一次")
    if earlier:
        return None, ("STALE_WORDS: 初衷卡第一次寫入就是 LOCKED，只認使用者在寫卡前最近一則訊息裡的確認原話（最近一次"
                      "核准）；這句是更早說的，之後使用者又說過別的話。把卡給使用者看，請他再確認一次")
    if said_by:
        return None, ("SELF_APPROVAL: 使用者確認原話只出現在代理自己的訊息裡，不是使用者說的；代理不能自己核准，"
                      "要使用者在對話裡親口確認")
    return None, ("NO_USER_WORDS: 對話紀錄裡找不到使用者說過的這句確認原話（工具輸出、子代理的提示都不算）；"
                  "原話要照使用者說的寫進初衷卡")


def approved_since(folder, rev, sha):
    """5.0.0 KI-210: when the latest approval record of another card (an earlier 版次) was written, or None."""
    times = []
    for record in sorted(pathlib.Path(folder).glob("*.approval.json")) if pathlib.Path(folder).is_dir() else []:
        if record.name == f"{rev}-{sha}.approval.json":
            continue
        try:
            data = json.loads(record.read_text(encoding="utf-8"))
        except (OSError, ValueError, UnicodeDecodeError):
            continue
        stamp = load_runtime().parse_iso(data.get("recorded_at")) if isinstance(data, dict) else None
        if stamp is not None:
            times.append(stamp)
    return max(times, default=None)


def approval_record(text, sha, rev, evidence):
    words = field(strip_comments(text), "使用者確認原話") or ""
    return dict({"schema": "dw-approval/1", "rev": rev, "brief_sha256": sha,
                 "words_sha256": hashlib.sha256(squash(words).encode("utf-8")).hexdigest(),
                 "confirm_time": field(strip_comments(text), "使用者確認時間"),
                 "recorded_at": datetime.datetime.now().astimezone().isoformat(timespec="seconds")}, **evidence)


def approval_problem(text, sha, rev, folder):
    """check: an approval record of this brief whose words hash is not the brief's (an edited record)."""
    target = pathlib.Path(folder) / f"{rev}-{sha}.approval.json"
    if not target.is_file():
        return None
    try:
        record = json.loads(target.read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return f"APPROVAL_BROKEN: 核准紀錄 {target.name} 讀不出來；要重新核准（核准方法：{approval_how('approve')}）"
    words = field(strip_comments(text), "使用者確認原話") or ""
    if record.get("words_sha256") != hashlib.sha256(squash(words).encode("utf-8")).hexdigest():
        return (f"APPROVAL_MISMATCH: 核准紀錄 {target.name} 記的原話不是卡上的原話；要重新核准（核准方法："
                f"{approval_how('approve')}）")
    return None


def history_files(folder):
    """5.0.0 KI-219: the names of the snapshots and approval records in folder."""
    folder = pathlib.Path(folder)
    return sorted(p.name for p in folder.iterdir() if HISTORY_NAME.fullmatch(p.name) and p.is_file()) if folder.is_dir() else []


def file_sha(path):
    return hashlib.sha256(pathlib.Path(path).read_bytes()).hexdigest()


def read_hash_list(folder):
    """5.0.0 KI-219: {name: sha256} of folder/HASHES.json; {} when there is none; None when it cannot be read (not
    JSON, another schema, a name that is no snapshot or record, a value that is no sha256)."""
    target = pathlib.Path(folder) / HASH_LIST
    if not target.exists():
        return {}
    try:
        data = json.loads(target.read_text(encoding="utf-8"))
    except (OSError, ValueError, UnicodeDecodeError):
        return None
    files = data.get("files") if isinstance(data, dict) and data.get("schema") == "dw-brief-hashes/1" else None
    if not isinstance(files, dict) or not all(isinstance(name, str) and HISTORY_NAME.fullmatch(name) and isinstance(sha, str)
                                              and re.fullmatch(r"[0-9a-f]{64}", sha) for name, sha in files.items()):
        return None
    return files


def record_hashes(folder, names):
    """5.0.0 KI-219: put these files of folder (with no list yet: every snapshot and record there too) with their
    sha256 into folder/HASHES.json, atomically. False, and nothing written, when the list cannot be read."""
    folder = pathlib.Path(folder)
    listed = read_hash_list(folder)
    if listed is None:
        return False
    files = dict(listed)
    for name in (list(names) if (folder / HASH_LIST).exists() else history_files(folder) + list(names)):
        if (folder / name).is_file():
            files[name] = file_sha(folder / name)
    body = json.dumps({"schema": "dw-brief-hashes/1", "files": dict(sorted(files.items()))}, ensure_ascii=False, indent=2)
    load_common().write_bytes_atomic(folder / HASH_LIST, (body + "\n").encode("utf-8"))
    return True


def history_problems(folder):
    """5.0.0 KI-219: {name: why} of what in folder was changed by anything but approve / gate_check --snapshot."""
    folder, found = pathlib.Path(folder), {}
    for name in history_files(folder):
        m = SNAPSHOT_NAME.fullmatch(name)
        try:
            if m and brief_hash((folder / name).read_bytes()) != m.group(2):
                found[name] = "內容不是檔名裡的雜湊"
        except OSError as error:
            found[name] = f"讀不出來（{type(error).__name__}）"
    if not (folder / HASH_LIST).exists():
        return found  # written before 5.0.0 KI-219: only the name check
    listed = read_hash_list(folder)
    if listed is None:
        found[HASH_LIST] = "讀不出來"
        return found
    for name, sha in sorted(listed.items()):
        try:
            if not (folder / name).is_file():
                found.setdefault(name, "HASHES.json 列了它，檔案卻不見了")
            elif file_sha(folder / name) != sha:
                found.setdefault(name, "內容和寫入時記下的雜湊不同")
        except OSError as error:
            found.setdefault(name, f"讀不出來（{type(error).__name__}）")
    for name in history_files(folder):
        if name not in listed:
            found.setdefault(name, UNLISTED)
    return found


def broken_line(name, why):
    return (f"APPROVAL_BROKEN: brief-history 被動過：{name}（{why}）；只有 spec_gate approve 和 gate_check --snapshot "
            "能寫這裡。請使用者決定：把它改回核准時的樣子（git restore，多出來的檔案移走），再重新確認、重新核准（核准方法："
            f"{approval_how('approve')}）")


def approve_blocked(folder, rev, sha):
    """5.0.0 KI-219: why approve / gate_check --snapshot may not write into folder now, or None. Allowed: the record of
    this brief (written anew) and its snapshot unless something else put it there (an unlisted snapshot would be
    taken in)."""
    for name, why in history_problems(folder).items():
        if name == f"{rev}-{sha}.approval.json" or name == f"{rev}-{sha}.md" and why != UNLISTED:
            continue
        return broken_line(name, why)
    return None


def unverified_line(name):
    return (f"UNVERIFIED: 核准紀錄 {name} 沒有對過對話紀錄（source=brief），只記下卡上寫的原話；"
            f"補驗：{approval_how('verify')}")


def approval_unverified(sha, rev, folder):
    """5.0.0 C1A ruling 11: True when this brief's approval record was written without a transcript (verified is
    not true): the gate warns, it does not fail."""
    target = pathlib.Path(folder) / f"{rev}-{sha}.approval.json"
    try:
        return target.is_file() and json.loads(target.read_text(encoding="utf-8")).get("verified") is not True
    except (OSError, ValueError, AttributeError):
        return False  # approval_problem reports a record that cannot be read


def check(brief, folder, approve=False, from_chat=False, transcript=None):
    """(status, lines). status PASS / FAIL / INVALID."""
    brief = pathlib.Path(brief)
    try:
        data = brief.read_bytes()
        text = data.decode("utf-8-sig")
    except (OSError, UnicodeDecodeError) as error:
        why = "file not found" if isinstance(error, FileNotFoundError) else type(error).__name__
        return "INVALID", [f"  - NO_BRIEF: 讀不到初衷卡 {brief}（{why}）；先和使用者談完需求，照 templates/BRIEF.md 寫"]
    if not text.strip():
        return "INVALID", [f"  - NO_BRIEF: 初衷卡 {brief} 是空的"]
    sha, rev = brief_hash(data), revision(strip_comments(text))
    lines = [f"  - {code}: {why}" for code, why in content_problems(text)]
    folder = pathlib.Path(folder)
    if not lines and approve:
        stale = reapprove_problem(data, folder)
        if stale:
            return "FAIL", [f"  - {stale}"]
        blocked = approve_blocked(folder, rev, sha)  # 5.0.0 KI-219: a folder changed by something else is not taken in
        if blocked:
            return "FAIL", [f"  - {blocked}"]
        evidence, unread = None, None
        if from_chat:  # 5.0.0 KI-031: check the user's words before anything is written
            if transcript:
                evidence, why = chat_evidence(field(strip_comments(text), "使用者確認原話"), transcript, brief,
                                              approved_since(folder, rev, sha))
                if why and why.startswith("NO_TRANSCRIPT"):  # KI-223 ruling: cannot be read -> recorded, no block
                    evidence, unread = {"source": "brief", "verified": False, "status": "UNVERIFIED",
                                        "why": "NO_TRANSCRIPT", "transcript": pathlib.Path(transcript).as_posix()}, why
                elif why:
                    return "FAIL", [f"  - {why}"]
            else:  # C1A ruling 11: no transcript to check the words against: recorded as UNVERIFIED, a warning
                evidence = {"source": "brief", "verified": False, "status": "UNVERIFIED"}
        target, written = write_snapshot(data, folder, f"{rev}-{sha}.md")
        lines.append(f"  SNAPSHOT {target} ({'written' if written else 'already there, kept'})")
        names = [target.name]
        if evidence is not None:
            record = pathlib.Path(folder) / f"{rev}-{sha}.approval.json"
            body = json.dumps(approval_record(text, sha, rev, evidence), ensure_ascii=False, indent=2) + "\n"
            load_common().write_bytes_atomic(record, body.encode("utf-8"))
            names.append(record.name)
        if not record_hashes(folder, names):  # 5.0.0 KI-219
            lines.append(f"  ~ {HASH_LIST} 讀不出來，這次寫的檔案沒有記進去；check 會判 APPROVAL_BROKEN")
        if evidence is not None:
            lines.append(f"  APPROVAL {record} source={evidence['source']} verified={str(evidence['verified']).lower()}"
                         + ("" if evidence["verified"] else " UNVERIFIED"))
            if unread:
                lines.append(f"  ~ {unread}；不擋，記成 UNVERIFIED（KI-223）")
            if not evidence["verified"]:
                lines.append(f"  ~ {unverified_line(record.name)}")
        lines.append(f"  BRIEF_LOCKED rev={rev} sha={sha} snapshot={folder.name}/{target.name}")
        return "PASS", lines
    if not lines:
        target = folder / f"{rev}-{sha}.md"
        found = snapshots(folder)
        approved = target.is_file() and brief_hash(target.read_bytes()) == sha
        if not approved or rev < found[-1][0]:  # only the latest 版次 counts (review P2-2)
            if found:
                lines.append(f"  - CHANGED: 初衷卡在確認之後又改過（最近核准的是 {found[-1][1].name}）；"
                             "需求改了要回到關卡：和使用者談、版次 +1、重新確認，再核准（核准方法："
                             + approval_how("approve") + "）")
            else:
                lines.append(f"  - NOT_APPROVED: {folder} 裡沒有這份初衷卡的快照；使用者在對話裡"
                             f"確認規格之後才能核准（核准方法：{approval_how('approve')}）")
        else:
            broken = approval_problem(text, sha, rev, folder)
            if broken:
                lines.append(f"  - {broken}")
        lines += [f"  - {broken_line(name, why)}" for name, why in history_problems(folder).items()]  # 5.0.0 KI-219
        if not lines and approval_unverified(sha, rev, folder):  # C1A ruling 11: a warning, never a failure
            return "PASS", [f"  ~ {unverified_line(f'{rev}-{sha}.approval.json')}"]
    return ("FAIL" if lines else "PASS"), lines


def write_snapshot(data, folder, name):
    target = pathlib.Path(folder) / name
    if target.is_file() and brief_hash(target.read_bytes()) == brief_hash(data):
        return target, False
    pathlib.Path(folder).mkdir(parents=True, exist_ok=True)
    return load_common().write_bytes_atomic(target, data), True


def default_folder(brief):
    return pathlib.Path(brief).parent / "brief-history"


def run(brief, folder=None, approve=False, out=print, from_chat=False, transcript=None):
    """Print the result lines and the SPEC_GATE line; return the exit code (0 / 1 / 2). For gate_check and
    dispatch_check, which load this file by path."""
    status, lines = check(brief, folder or default_folder(brief), approve, from_chat, transcript)
    for line in lines:
        out(line)
    out(f"SPEC_GATE: {status} brief={brief}" + ("" if status == "PASS" else " (不准派工：先把需求和規格談完、使用者確認)"))
    return {"PASS": 0, "FAIL": 1}.get(status, 2)


def main(argv=None):
    sys.stdout.reconfigure(encoding="utf-8")
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("action", choices=("check", "approve"))
    ap.add_argument("--brief", default="DIRECTOR/BRIEF.md", metavar="BRIEF.md")
    ap.add_argument("--snapshot-dir", metavar="DIR")
    ap.add_argument("--from-chat", action="store_true", help="5.0.0: approve from the user's words in the chat; "
                    "writes <版次>-<sha256>.approval.json beside the snapshot")
    ap.add_argument("--transcript", metavar="FILE", help="5.0.0: the host's chat record (JSONL); the user's words "
                    "must be in a user message there")
    a = ap.parse_args(argv)
    if (a.from_chat or a.transcript) and a.action != "approve":
        ap.error("--from-chat / --transcript go with approve")
    if a.transcript and not a.from_chat:
        ap.error("--transcript needs --from-chat")
    return run(a.brief, a.snapshot_dir, a.action == "approve", from_chat=a.from_chat, transcript=a.transcript)


if __name__ == "__main__":
    raise SystemExit(main())

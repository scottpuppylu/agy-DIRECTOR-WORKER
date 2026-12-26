#!/usr/bin/env python3
"""Spec gate (3.0.0, R6 + R7 + C1): no dispatch before the requirements are talked through and the user confirmed
them. Only reads, except `approve`, which writes one snapshot file. The same gate in general and beginner mode: it
does not depend on hook_guard (beginner mode installs no hook), gate_check.py --hash and dispatch_check.py --log run it.

  spec_gate.py check   [--brief DIRECTOR/BRIEF.md] [--snapshot-dir DIR]
  spec_gate.py approve [--brief DIRECTOR/BRIEF.md] [--snapshot-dir DIR] [--from-chat [--transcript FILE
                       [--reader MODULE]] [--words "<what the user said>"]]
  spec_gate.py approve --director --quote "<what the user said>" [--brief ...]     6.0.0 (KI-406): the user asked for more or something else;
                       the Director wrote it into the card (版次 +1, the words in 改版紀錄) and tells the user. The first version, and a card
                       that lost a 一定要有 or 絕對不要, still need --from-chat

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
and gate_check --snapshot also write <DIR>/HASHES/<file>.sha256 (KI-233: one small file per snapshot / approval record,
so two branches that each approve merge without a conflict; a HASHES.json written before is still read, the HASHES/
files win). The first time a folder gets a list, the snapshots and records already there are taken in only after each
record is checked (KI-234: valid dw-approval/1, its 版次 and hash are its name's, its snapshot is there; otherwise
APPROVAL_BROKEN and nothing written). check reads the list: APPROVAL_BROKEN when a listed file changed or is gone, a
<版次>-<sha256>.md / .approval.json is not listed (something else wrote it), a snapshot's content is not its name's
hash, or the list cannot be read; the message names every tool that may write there (KI-247: these two and the
history_writers of adapters/*/VARIANT.json). approve and gate_check --snapshot refuse to write while one is there, so
they cannot take a stray file in; only the snapshot and the record of the brief being approved may be written anew.
The way out: put the folder back as it was approved (git restore, a stray file moved out; G45 asks the user), then the
user confirms again and it is approved again. A folder with no list (written before 5.0.0) gets only the name check.
KI-232: one approve at a time per folder (dwlock guard <DIR>.guard beside it, wait 5 s; still busy: INVALID
HISTORY_BUSY, nothing written). KI-235 (ruling 8: findable, not blocking): in a git repository approve also appends the
hashes it recorded to <git common dir>/director-audit/brief-history.jsonl (audit_log chain, kind approval, keyed by
folder and branch); check warns AUDIT_GAP when a file that line lists is gone from HASHES/ (a script that deleted the
list with the files). Not seen: a script that rewrites HASHES/ and the audit log together.

5.0.0 (KI-031) approve --from-chat: the user says yes in the chat, the agent runs approve; nobody pastes a command.
The approval is still the user's: the tool checks the evidence before it writes anything.
  --transcript FILE  the host's chat record (Claude Code JSONL, or lines with role / content). `使用者確認原話` must
                     be in a user message (spaces, line breaks and 「」 ignored). Only text parts count: tool output
                     (tool_result), host <system-reminder> blocks, meta lines and side chains (a subagent's prompt is
                     the agent talking) do not. Words only in the agent's own messages: SELF_APPROVAL; nowhere:
                     NO_USER_WORDS; both FAIL with nothing written.
                     6.0.0 KI-372: what a sentence means is read by the agent, never guessed from its words here. The last
                     user message that holds the words is the one looked at. When it says more than the card's words, or
                     the user said something after it, approve stops with READ_FIRST and shows those messages whole;
                     the agent reads them and, when they do confirm the card, runs approve again with --read N (the
                     number shown). The record keeps the whole message and N. A no, a doubt, or a change: the card is
                     changed or the user is asked, and --read is not used.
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
                     5.0.0 S4 / KI-253 (總監 ruling 7): the transcript is read by tools/transcript_reader.py, and what
                     counts as the user's words is its is_user: what the user typed (a line that is only host blocks
                     is none, and host blocks inside a line are left out of the match), the answer typed in a question
                     box, and the option the user picked. An option the agent wrote and nobody picked is the agent's
                     words (SELF_APPROVAL). A picked option approves that option and no more: the card's words must be
                     the whole option (its label, or label and description; spaces and marks ignored), else
                     OPTION_SCOPE, nothing written; a match records kind=option_pick and the option, question and
                     description as "scope", and prints a SCOPE line.
                     6.1.0 (KI-512): a yes holds for the card it was given on. When the spec part now is letter for letter
                     the one the record shows at the moment he said it, a change made and taken back after it does not ask
                     him again. The record shows it only from a Write of the whole card in the same conversation, and the
                     edits after it; else, and when he confirmed another version, it is STALE_WORDS as before, with the
                     rows that differ, so that they are put back or he is asked about those only.
  --words TEXT       6.1.0 (KI-512): the program writes 狀態 LOCKED, the time and these words into the card itself, so nobody edits the
                     card after his yes. Every check runs as without it; not approved: the card is put back as it was.
  --reader MODULE    a platform reader for --transcript (a .py path, tools/<name>.py or a module name; default the
                     Claude Code reader): its read_messages / tool_calls give the messages and the Write / Edit calls
                     (TOOL_MAP names, PATH_FIELDS for the path; meta.seq puts them in one order), and its is_user can
                     only make the base rule stricter. One that cannot be loaded or has no read_messages: usage error
                     (exit 2). The record notes the reader.
                     6.0.0 (KI-352): not given, the program looks for the record of the conversation it runs in itself
                     (the session id the host gives its commands), so the plain command is enough; when the words are
                     not in it (said in an earlier conversation) the honest record below is made, not a block.
  without any        the honest record: the words written on the card count, marked source=brief verified=false
                     status=UNVERIFIED (C1A ruling 11; the variant hooks give the transcript; base has none):
                     approve and check print a `~ UNVERIFIED` warning line, gate_check a WARN line; never a FAIL.
  unreadable         a --transcript that cannot be read (missing, locked, not UTF-8) is the same honest record, not a
                     block (KI-223, 總監 2026-12-12): a `~ NO_TRANSCRIPT` warning line and why=NO_TRANSCRIPT in the
                     record (the key the Antigravity hook writes), then the UNVERIFIED warning as above.
  no sender          6.0.0 (KI-018): the words stand only in a typed line that does not say who sent it (an older Claude Code; a message of
                     another session looks the same): the same record with why=NO_SENDER. An option he picked is verified.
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

5.1.0 (KI-313) the gate switched off by the user: a platform hook that heard the user say so keeps
DIRECTOR/adapters/<name>/SPEC_GATE_SWITCH.json (kind `...-spec-gate-switch`, want off|on, verified, prompt,
recorded_at). switched_off() reads it for gate_check --hash and dispatch_check --log: they then print one
`SPEC_GATE: OFF` line instead of a FAIL for a card that is not settled or not approved (UNAPPROVED). The newest record
counts; one that is broken, unverified or without the user's words is no switch, and an approval record or history
that was tampered with stays a FAIL. This file's own check / approve answer about the card as before.

Last line `SPEC_GATE: PASS|FAIL|INVALID brief=<path> ...`. Exit 0 PASS, 1 FAIL, 2 INVALID (the brief is missing,
empty or not UTF-8: no result is never a pass).
"""
import argparse
import contextlib
import datetime
import difflib
import hashlib
import importlib.util
import json
import os
import pathlib
import re
import subprocess
import sys
import time

PLACEHOLDER = re.compile(r"<(?!!--)[^<>\n]+>")
EMPTY = ("", "none", "無", "n/a", "na", "-", "—")


def load_common():
    spec = importlib.util.spec_from_file_location("dw_common", pathlib.Path(__file__).with_name("_common.py"))
    common = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(common)
    return common


COMMON = load_common()


def brief_hash(data):
    return hashlib.sha256(data.replace(b"\r\n", b"\n")).hexdigest()


def strip_comments(text):
    """The card as it counts: no comments, and its English keys read as DW's own names (6.1.0, KI-515: the same card in any language)."""
    return re.sub(r"<!--.*?-->", "", COMMON.own_names(text, "brief"), flags=re.S)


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
HASH_DIR, HASH_SUFFIX = "HASHES", ".sha256"  # 5.0.0 KI-233: brief-history/HASHES/<name>.sha256
LEGACY_HASH_LIST = "HASHES.json"  # 5.0.0 KI-219 before KI-233 (one list file): read, never written
AUDIT_FILE, AUDIT_KIND = "brief-history.jsonl", "approval"  # 5.0.0 KI-235
UNLISTED = "HASHES/ 沒有它：不是能寫這裡的工具寫的"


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
                re.match(r"暫緩[:：]", item) and re.search(r"「[^」]+」|『[^』]+』|“[^”]+”|«[^»]+»|\"[^\"]+\"", item))
            if PLACEHOLDER.search(item) or not settled:
                found.append(("OPEN_ITEMS", f"未決事項還沒清掉：「{item[:200]}」（寫「已解決：…」，或「暫緩：使用者原話「…」」；意思是沒有未決事項，就寫「- 無」或「- —」）"))
    found += spec_problems(text)
    prior = section(text, "現成方案調查")
    real = [item for item in items(prior or []) if filled(item)]
    if prior is None or not real:
        found.append(("NO_PRIOR_ART", "「現成方案調查」是空的：動手前先找現成的，寫下找了什麼、用哪個、不用的理由"))
    return found


def draft_note(brief):
    """6.0.0 (KI-439): what is still to be filled in on a card that is being written, in one line, or "". Said while it is a draft (notices.py, at the
    next hook), because a field filled in after the user's yes makes that yes void and he is asked twice. Never a stop. Not a word about a card
    nobody began, one that is approved as it stands, what only his answer can settle, and in a project without this gate."""
    brief = pathlib.Path(brief)
    if not brief.is_file():
        return ""
    data = brief.read_bytes()
    text = strip_comments(data.decode("utf-8", "replace"))
    begun = filled(field(text, "一句話")) or any(len(cells) > 2 and filled(cells[2]) for _, cells in brief_rows(text))
    gaps = [why for code, why in content_problems(text) if code in ("INCOMPLETE_SPEC", "NO_PRIOR_ART")]
    if not items(section(text, "未決事項") or []):
        gaps.append("「未決事項」沒寫（沒有就寫「- 無」）")
    if not begun or not gaps or list(default_folder(brief).glob(f"*-{brief_hash(data)}.md")) or switched_off(brief, ["- INCOMPLETE_SPEC:"]):
        return ""
    more = f"；另外 {len(gaps) - 6} 項跑 spec_gate.py check 看" if len(gaps) > 6 else ""
    return (f"~ NOTE BRIEF_GAPS 初衷卡（{brief.name}）還缺 {len(gaps)} 項必填：{'；'.join(gaps[:6])}{more}。"
            "先補好再請使用者確認：他同意以後才補，那次同意就不算，要再問他一次。還在寫就寫完再看，補齊了不會再提")


def lone_item(text):
    """The one unmarked line below 未決事項, or None. "Nothing is open" can be written in any language, and one line may as well be an open question: the
    Director reads it (KI-485). Two lines or two sentences are a list of open items, and a `[ ]` is one: each says how it was settled."""
    lines = section(strip_comments(text), "未決事項") or []
    listed = items(lines)
    if len(listed) != 1 or sum(bool(line.strip()) for line in lines) != 1 or PLACEHOLDER.search(listed[0]) or re.search(r"\[[ xX~-]?\]", listed[0]):
        return None
    return listed[0] if len([s for s in re.split(r"[。．｡.!?！？;；]+(?:\s|$)|[。．｡！？；]", listed[0]) if s.strip()]) == 1 else None


def still_open(text, folder, offer=True):
    """(content_problems without the one line the Director read and gave a reason for, notes)."""
    found, item = content_problems(text), lone_item(text)
    mine = [why for code, why in found if code == "OPEN_ITEMS"]
    if len(mine) != 1 or item is None:
        return found, []
    try:
        spec = importlib.util.spec_from_file_location("dw_runtime", pathlib.Path(__file__).with_name("_runtime.py"))
        runtime = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(runtime)
        left, notes = runtime.director_read("open_items", pathlib.Path(folder).resolve().parent, [f"「未決事項」這一句：「{item}」"], bind=item, offer=offer)
    except Exception:  # noqa: BLE001 - nothing can be looked up: it is still open
        return found, []
    if not left:  # read by the Director; the user still sees the sentence itself when he is asked to confirm
        notes = [f"TELL_THE_USER 請使用者確認時，把「未決事項」這一句原文列給他看：「{item}」", *notes]
    return [(c, w) for c, w in found if c != "OPEN_ITEMS" or left], notes


def squash(text):
    """The words without spaces and outer quotes, for a match that ignores line breaks and 「」."""
    return re.sub(r"\s+", "", text or "").strip("「」『』“”\"'")


def load_transcript_reader():
    """5.0.0 S4 (KI-253): tools/transcript_reader.py beside this file (the one way the tools read a transcript)."""
    spec = importlib.util.spec_from_file_location("dw_transcript_reader",
                                                  pathlib.Path(__file__).with_name("transcript_reader.py"))
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def plain(text):
    """5.0.0 KI-253: the text with no spaces and no marks (letters, digits and CJK kept), to match a whole option."""
    return re.sub(r"[\W_]+", "", text or "")


def option_fit(want, message):
    """5.0.0 KI-253 (ruling 7): "whole" when the card's words are the picked option (its label, or label and
    description), "part" when they hold it or are a piece of it (the card says more or less than was picked), else
    None."""
    meta = message.get("meta") or {}
    label, description = str(meta.get("option") or message.get("content") or ""), str(meta.get("description") or "")
    said, whole = plain(want), [plain(label)] + ([plain(label + description)] if description else [])
    if not said:
        return None
    if said in whole:
        return "whole"
    if any(said in text or text in said for text in whole if text):
        return "part"
    return None


def load_runtime():
    spec = importlib.util.spec_from_file_location("dw_runtime", pathlib.Path(__file__).with_name("_runtime.py"))
    runtime = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(runtime)
    return runtime


def older(stamp, since):
    """5.0.0 KI-210: True when the message has a time and it is before since (an aware datetime, or None)."""
    when = load_runtime().parse_iso(stamp) if since is not None and isinstance(stamp, str) else None
    return when is not None and when < since


def card_then(calls, brief, at, fields=("file_path",)):
    """6.1.0 KI-512: the card as it was at the place AT, or None when this record does not show it: from a Write of the whole card on, never
    worked out back from the file, because a change the record does not show (a shell command) would then look as if he had seen it."""
    state = None
    for index, content, edits in brief_steps(calls, brief, fields):
        if index >= at:
            break
        state = content if content is not None else redo(state, edits) if state is not None else None
    return state


def differences(before, after):
    """What the spec part of the card says now and did not say then, one line each."""
    (heads, rows, limits), (heads2, rows2, limits2) = spec_core(before), spec_core(after)
    old, new = {str(k): [str(c) for c in v] for k, v in rows}, {str(k): [str(c) for c in v] for k, v in rows2}
    out = [f"{k}：他同意的是「{' / '.join(old[k][1:])}」，現在是「{' / '.join(new[k][1:])}」" for k in old if k in new and old[k] != new[k]]
    out += [f"{k} 不見了：「{' / '.join(old[k][1:])}」" for k in old if k not in new] + [f"{k} 是後來加的：「{' / '.join(new[k][1:])}」" for k in new if k not in old]
    out += [f"少了：{x}" for x in [*heads, *limits] if x not in [*heads2, *limits2]] + [f"多了：{x}" for x in [*heads2, *limits2] if x not in [*heads, *limits]]
    return [line[:400] for line in out]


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


def place(item, index):
    """5.0.0 S4: where a message or tool call stands in the transcript (meta.seq, else its index in its own list)."""
    seq = (item.get("meta") or {}).get("seq")
    return seq if isinstance(seq, int) and not isinstance(seq, bool) else index


def brief_steps(calls, brief, fields=("file_path",)):
    """5.0.0 KI-210: [(place, Write content or None, [(old, new, replace_all)])] of the agent's Write / Edit /
    MultiEdit calls on this brief, in order. calls: transcript_reader.tool_calls (S4: base tool names; fields: the
    input fields that hold the path)."""
    steps = []
    for at, call in enumerate(calls):
        name = call.get("name")
        if name not in ("Write", "Edit", "MultiEdit"):
            continue
        args = call.get("input") if isinstance(call.get("input"), dict) else {}
        if not any(same_file(args.get(key), brief) for key in fields):
            continue
        index = place(call, at)
        if name == "Write":
            steps.append((index, str(args.get("content") or ""), []))
            continue
        edits = [args] if name == "Edit" else args.get("edits") if isinstance(args.get("edits"), list) else []
        steps.append((index, None, [(str(edit.get("old_string") or ""), str(edit.get("new_string") or ""),
                                     bool(edit.get("replace_all"))) for edit in edits if isinstance(edit, dict)]))
    return sorted(steps, key=lambda step: step[0])


def redo(text, edits, back=False):
    """The text with the edits made (back: taken back, last first), or None when one does not fit."""
    for old, new, every in reversed(edits) if back else edits:
        old, new = (new, old) if back else (old, new)
        if text is None or not old or old not in text:
            return None
        text = text.replace(old, new) if every else text.replace(old, new, 1)
    return text


def spec_written_at(calls, brief, want, fields=("file_path",)):
    """5.0.0 KI-210: (cut, locked). cut: the place of the agent's last write of the spec part of this card, or -1.
    KI-223 locked: the place of a write of a whole card already holding these words over no card the record showed
    (the card first written LOCKED), or -1; only when no spec change came after it."""
    steps = brief_steps(calls, brief, fields)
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
            changed = any(squash(LOCK_LINE.sub("", COMMON.own_names(old, "brief"))) != squash(LOCK_LINE.sub("", COMMON.own_names(new, "brief"))) for old, new, _ in edits)
        if changed:
            cut = index
        state = after
    return cut, (locked if locked > cut else -1)


def streamed_sha(path):
    done = hashlib.sha256()
    with open(path, "rb") as fh:
        for part in iter(lambda: fh.read(1 << 20), b""):
            done.update(part)
    return done.hexdigest()


def chat_evidence(words, transcript, brief=None, since=None, reader=None, read=None):
    """5.0.0 KI-031: (evidence dict, None) when the user's own words are in a user message of the host transcript,
    else (None, problem line). The agent's own messages and tool output never count. KI-372: the user's last mention
    decides; more words in it, or later messages, must be read first (read: the number of the newest one read). KI-210: with brief, only words after the agent last wrote the spec
    part of that card count; with since, only words said after that time (when the message has a time). KI-223: a
    card first written LOCKED takes only the yes of the user's latest message before that write, or one after it.
    S4 / KI-253: read by transcript_reader (reader: a platform reader, default Claude Code); a picked option counts
    only when the words are that whole option."""
    want = squash(words)
    path = pathlib.Path(transcript)
    tr = load_transcript_reader()
    own = tr.load_reader(reader)  # ReaderError goes to the caller (main checks --reader first: exit 2)
    try:  # 6.0.0 (KI-427): a conversation can be over 2 GB: read once line by line, kept is what he said and where the agent wrote these words
        order = []
        for at, m in enumerate(tr.iter_messages(path, own, results=False)):
            if isinstance(m, dict) and (tr.is_user(m, own) or m.get("role") == "assistant" and want and want in squash(str(m.get("content") or ""))):
                order.append((place(m, at), m))
        order.sort(key=lambda p: p[0])
        fields = tr.path_fields(own)  # only the calls on this card are kept (KI-427), an empty one in the place of each other
        calls = [c if isinstance(c.get("input"), dict) and any(same_file(c["input"].get(key), brief) for key in fields) else {}
                 for c in tr.iter_tool_calls(path, own, ("Write", "Edit", "MultiEdit"))] if brief is not None else []
        cut, locked = spec_written_at(calls, brief, want, fields) if brief is not None else (-1, -1)
        now = pathlib.Path(brief).read_bytes().decode("utf-8-sig") if cut >= 0 and pathlib.Path(brief).is_file() else ""
        digest = streamed_sha(path)
    except (OSError, UnicodeDecodeError) as error:
        return None, f"NO_TRANSCRIPT: 讀不到對話紀錄 {path}（{type(error).__name__}）"
    except Exception as error:  # a platform reader that fails on this file: the transcript cannot be read
        return None, f"NO_TRANSCRIPT: 讀不出對話紀錄 {path}（reader {type(error).__name__}）"
    latest = max((at for at, m in order if at < max(locked, 0) and tr.is_user(m, own)), default=-1)
    said_by, stance, stale, earlier, at_last, his = set(), None, False, False, -1, None
    for index, message in order:
        user = tr.is_user(message, own)
        text = str(message.get("content") or "")
        found = (message.get("role"), tr.HOST_BLOCKS.sub(" ", text) if user else text, message.get("timestamp"))
        start = squash(found[1]).find(want) if want else -1
        pick = option_fit(want, message) if user and message.get("kind") == "option_pick" else None
        if start < 0 and pick is None:
            continue
        if not user:
            if found[0] == "assistant":
                said_by.add(found[0])
            continue
        if index < cut and not older(found[2], since):  # KI-512: given on this very spec, it still holds
            his = card_then(calls, brief, index, fields)
        if older(found[2], since) or index < cut and (his is None or spec_core(his) != spec_core(now)):
            stale = True
            continue
        if index < locked and index != latest:  # KI-223: not the user's latest message before the LOCKED card
            earlier = True
            continue
        stance, at_last = (pick or False, found, message), index
    if stance and stance[0] in (False, "whole"):  # KI-372: anything beside the card's words is read first
        after = [(at, m) for at, m in order if at > at_last and tr.is_user(m, own)]
        newest = max([at_last] + [at for at, _ in after])
        asks = re.search(r"[?？]", stance[1][1]) and not re.search(r"[?？]", want)  # 6.0.0: `核准規格？` asks, it does not say yes
        if (after or asks or stance[0] is False and plain(stance[1][1]) != plain(want)) and read not in (newest, "shown"):
            shown = "\n".join(f"    [{at}] {' '.join(tr.HOST_BLOCKS.sub(' ', str(m.get('content') or '')).split())[:600]}"
                              for at, m in [(at_last, stance[2]), *after[-10:]])
            return None, (f"READ_FIRST: 使用者說的不只是卡上那句確認原話，或之後又說了話；先讀完整原文：\n{shown}\n    讀完確定是核准這張卡，"
                          f"再跑一次並加 `--read {newest}`；是反對、要改或看不懂，就改卡或用選項卡問使用者，不要加")
        if own is tr.CLAUDE and (stance[2].get("meta") or {}).get("unmarked"):  # 6.0.0 (KI-018): another session's line looks the same
            return None, f"NO_SENDER: 對話紀錄 {path} 沒寫這句確認原話是誰送的；用選項卡請使用者點選一次，再跑一次就對得上"
        evidence = {"source": "transcript", "verified": True, "transcript": path.as_posix(),
                    "transcript_sha256": digest, "message_time": stance[1][2],
                    "said": " ".join(stance[1][1].split())[:2000], "read_upto": newest}
        if own is not tr.CLAUDE:
            evidence["reader"] = str(reader)
        if stance[0] == "whole":  # KI-253: approved is that option and no more
            meta = stance[2].get("meta") or {}
            evidence.update(kind="option_pick", scope={key: str(meta.get(key) or "") for key in (
                "option", "description", "question")})
        return evidence, None
    if stance and stance[0] == "part":
        meta = stance[2].get("meta") or {}
        return None, (f"OPTION_SCOPE: 使用者選的是選項「{meta.get('option') or stance[1][1]}」，卡上的確認原話卻不是這個"
                      "選項的全文（多寫或少寫了）；選項只核准它寫明的內容。把確認原話照選項寫，或請使用者用自己的話確認")
    if stale:
        return None, ("STALE_WORDS: 使用者說這句確認原話是在代理最後一次寫規格（初衷卡的一句話、B 表、限制）"
                      "之前，或在上一次核准之前；規格寫好給使用者看過之後，要使用者再確認一次"
                      + ("。他點頭以後，這幾處變了：\n" + "\n".join(f"    {line}" for line in differences(his, now)[:8])
                         + "\n    改回他同意的那版再跑一次就算數，不用再問；非改不可的，只拿這幾處問他" if his and spec_core(his) != spec_core(now) else ""))
    if earlier:
        return None, ("STALE_WORDS: 初衷卡第一次寫入就是 LOCKED，只認使用者在寫卡前最近一則訊息裡的確認原話（最近一次"
                      "核准）；這句是更早說的，之後使用者又說過別的話。把卡給使用者看，請他再確認一次")
    if said_by:
        return None, ("SELF_APPROVAL: 使用者確認原話只出現在代理自己的訊息裡（包括代理寫了、使用者沒選的選項），不是"
                      "使用者說的；代理不能自己核准，要使用者在對話裡親口確認")
    return None, ("NO_USER_WORDS: 對話紀錄裡找不到使用者說過的這句確認原話（工具輸出、子代理的提示都不算）；"
                  "原話要照使用者說的寫進初衷卡")


def earlier_evidence(words, transcript, brief, since, reader, read):
    """6.0.0 KI-352: chat_evidence in the older conversations of the project, for words that are not in this one. What he said here since
    then may change it, so it is read first, together with what he said there. Found nowhere: no approval."""
    path, want, tr, why = pathlib.Path(transcript), squash(words), load_transcript_reader(), None
    own, talk = tr.load_reader(reader), load_sibling("consent")
    here = [(place(m, at), m) for at, m in enumerate(tr.iter_messages(path, own, results=False)) if isinstance(m, dict) and tr.is_user(m, own)]
    for old in sorted(path.parent.glob("*.jsonl"), key=lambda p: -p.stat().st_mtime) if want else []:
        if old.name == path.name or not any(want in squash(m["text"]) for m in talk.said_since(old, 0)[0]):
            continue
        evidence, why = chat_evidence(words, old, brief, since, reader, "shown")
        if evidence is None:
            continue
        newest = max((at for at, _ in here), default=-1)
        if here and read != newest:
            there = chat_evidence(words, old, brief, since, reader)[1] or f"    （對話 {old.stem}）{evidence['said'][:600]}"
            shown = "\n".join(line for line in there.splitlines() if line.startswith("    ") and "--read" not in line)
            shown += "".join(f"\n    [{at}] {' '.join(tr.HOST_BLOCKS.sub(' ', str(m.get('content') or '')).split())[:600]}" for at, m in here[-10:])
            return None, (f"READ_FIRST: 這句確認原話是使用者在更早的對話（{old.stem}）說的，之後他在這個對話又說了話；先讀完整原文：\n{shown}\n    讀完確定是核准這張卡，"
                          f"再跑一次並加 `--read {newest}`；是反對、要改或看不懂，就改卡或用選項卡問使用者，不要加")
        return dict(evidence, read_upto=newest), None
    return None, why or ("NO_USER_WORDS: 這個對話和這個專案更早的對話裡，都找不到使用者說過卡上這句確認原話，不算同意："
                         f"「{' '.join(str(words).split())[:200]}」。照他真的說過的話寫；沒說過就把卡貼給他看、再問一次")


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
    """5.0.0 KI-233: line ends do not count (a checkout with core.autocrlf turns LF into CRLF; the content is the same)."""
    return brief_hash(pathlib.Path(path).read_bytes())


def load_sibling(name):
    spec = importlib.util.spec_from_file_location(f"dw_{name}", pathlib.Path(__file__).with_name(f"{name}.py"))
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


HELD = {}  # 5.0.0 KI-232: the folders this process holds the history lock of (the lock is taken once per folder)


@contextlib.contextmanager
def history_lock(folder):
    """5.0.0 KI-232: one writer of folder at a time. The look at the folder and the writes into it are one step under
    a guard file beside it, <folder>.guard (dwlock's O_EXCL guard: 5 s wait, a guard older than 30 s is stale).
    TimeoutError when another writer holds it longer. The same process may take it again (approve, then
    record_hashes)."""
    folder = pathlib.Path(folder)
    key = os.path.normcase(str(folder.resolve()))
    if HELD.get(key):
        HELD[key] += 1
        try:
            yield
        finally:
            HELD[key] -= 1
        return
    folder.parent.mkdir(parents=True, exist_ok=True)
    with load_sibling("dwlock").RegistryGuard(folder):
        HELD[key] = 1
        try:
            yield
        finally:
            HELD.pop(key, None)


def hash_name(name):
    return f"{HASH_DIR}/{name}{HASH_SUFFIX}"


def has_hash_list(folder):
    folder = pathlib.Path(folder)
    return (folder / HASH_DIR).exists() or (folder / LEGACY_HASH_LIST).exists()


def read_hash_list(folder):
    """5.0.0 KI-219 / KI-233: {name: sha256} from folder/HASHES/<name>.sha256 (one small file per snapshot or record,
    so two branches that approve never edit the same file and merge without a conflict) and from a HASHES.json that a
    5.0.0 build before KI-233 wrote (read only; HASHES/ wins). {} when there is neither; None when one cannot be read
    (not a folder, a file that is no <snapshot or record>.sha256, a value that is no sha256, a HASHES.json that is not
    dw-brief-hashes/1)."""
    folder, files = pathlib.Path(folder), {}
    legacy = folder / LEGACY_HASH_LIST
    if legacy.exists():
        try:
            data = json.loads(legacy.read_text(encoding="utf-8"))
        except (OSError, ValueError, UnicodeDecodeError):
            return None
        listed = data.get("files") if isinstance(data, dict) and data.get("schema") == "dw-brief-hashes/1" else None
        if not isinstance(listed, dict):
            return None
        files.update(listed)
    own = folder / HASH_DIR
    if own.exists():
        if not own.is_dir():
            return None
        for path in own.iterdir():
            if not (path.is_file() and path.name.endswith(HASH_SUFFIX)):
                return None
            try:
                files[path.name[:-len(HASH_SUFFIX)]] = path.read_text(encoding="ascii").strip()
            except (OSError, UnicodeDecodeError):
                return None
    if not all(isinstance(name, str) and HISTORY_NAME.fullmatch(name) and isinstance(sha, str)
               and re.fullmatch(r"[0-9a-f]{64}", sha) for name, sha in files.items()):
        return None
    return files


def audit_place(folder):
    """5.0.0 KI-235: (log, branch) for folder: <git common dir>/director-audit/brief-history.jsonl of the repository
    it is in (outside the working tree, so it is neither deleted nor committed with brief-history; every worktree of
    the repository shares it) and the branch checked out ("HEAD" when detached). (None, None) outside git."""
    here = pathlib.Path(folder).resolve()
    while not here.is_dir() and here.parent != here:
        here = here.parent
    try:
        done = subprocess.run(["git", "rev-parse", "--git-common-dir", "--abbrev-ref", "HEAD"], cwd=str(here),
                              capture_output=True, encoding="utf-8", timeout=20)
    except (OSError, subprocess.SubprocessError):
        return None, None
    out = done.stdout.splitlines()
    if done.returncode or len(out) < 2 or not out[0].strip():
        return None, None
    # the folder name comes from audit_log.DEFAULT_LOG: one formula for the action-log folder (pb2 test)
    return ((here / out[0].strip()).resolve() / load_sibling("audit_log").DEFAULT_LOG[0] / AUDIT_FILE,
            out[1].strip() or "HEAD")


def folder_key(folder):
    return os.path.normcase(pathlib.Path(folder).resolve().as_posix())


def audited_files(folder):
    """5.0.0 KI-235: (seq, {name: sha256}) of the last approval line for folder on this branch, or (None, {})."""
    log, branch = audit_place(folder)
    found = (None, {})
    try:
        lines = log.read_text(encoding="utf-8", errors="replace").splitlines() if log else []
    except OSError:
        return found
    for line in lines:
        try:
            entry = json.loads(line)
        except ValueError:
            continue
        result = entry.get("result") if isinstance(entry, dict) and entry.get("kind") == AUDIT_KIND else None
        if isinstance(result, dict) and isinstance(result.get("files"), dict) and isinstance(result.get("folder"), str)                 and os.path.normcase(result["folder"]) == folder_key(folder) and result.get("branch") == branch:
            found = (entry.get("seq"), result["files"])
    return found


def audit_gaps(folder):
    """5.0.0 KI-235 (ruling 8: found, not blocked): warning lines for each file the last approval line of this folder
    and branch listed that HASHES/ no longer lists (a hash list deleted with the files it held)."""
    seq, audited = audited_files(folder)
    listed = (read_hash_list(folder) or {}) if has_hash_list(folder) else {}
    return [f"  ~ AUDIT_GAP: {name} 的雜湊記在稽核紀錄（seq={seq}），{HASH_DIR}/ 卻沒有了：可能和紀錄一起被刪掉；不擋。"
            f"查原因看 git log -- {pathlib.Path(folder).as_posix()}，要還原用 git restore（KI-235）"
            for name in sorted(audited) if name not in listed]


def audit_hashes(folder, files):
    """5.0.0 KI-235: one kind=approval line on the audit chain with every hash folder lists now. None when written or
    outside git, else why not (the hashes are written all the same)."""
    log, branch = audit_place(folder)
    if log is None:
        return None
    try:
        load_sibling("audit_log").append_entry(log, {
            "session_id": None, "agent_id": None, "tool": None, "tool_use_id": None, "input": "", "kind": AUDIT_KIND,
            "rule": "KI-235", "reason": f"brief-history hashes {pathlib.Path(folder).name}", "duration_ms": None,
            "result": {"status": "recorded", "folder": pathlib.Path(folder).resolve().as_posix(), "branch": branch,
                       "files": dict(sorted(files.items()))}})
    except Exception as error:  # an audit line that cannot be written never stops the approval (ruling 8: no block)
        return f"{type(error).__name__}: {error}"
    return None


def record_hashes(folder, names, notes=None):
    """5.0.0 KI-219 / KI-233: put these files of folder (with no list yet: every snapshot and record there too, which
    approve_blocked has checked first, KI-234) into folder/HASHES/<name>.sha256 atomically, under the history lock,
    then one audit line with all the hashes (KI-235). False, and nothing written, when the list cannot be read. NOTES,
    a list, gets a line when the audit line could not be written."""
    folder = pathlib.Path(folder)
    with history_lock(folder):
        listed = read_hash_list(folder)
        if listed is None:
            return False
        files = dict(listed)
        common = load_common()
        for name in (list(names) if has_hash_list(folder) else history_files(folder) + list(names)):
            if (folder / name).is_file():
                files[name] = file_sha(folder / name)
                (folder / HASH_DIR).mkdir(exist_ok=True)
                common.write_bytes_atomic(folder / hash_name(name), (files[name] + "\n").encode("ascii"))
        why = audit_hashes(folder, files)
        if why and notes is not None:
            notes.append(f"  ~ AUDIT_NOT_WRITTEN: 核准的雜湊沒寫進稽核紀錄（{why}）；雜湊照寫，不擋（KI-235）")
    return True


def intake_problems(folder):
    """5.0.0 KI-234: {name: why} of the approval records an old folder (no hash list yet) holds that do not check out
    before they are taken in: not JSON / not dw-approval/1, a 版次 or sha256 that is not the file name's, or no
    snapshot of that brief beside it."""
    found = {}
    for name in history_files(folder):
        if not name.endswith(".approval.json"):
            continue
        rev, sha = name[:-len(".approval.json")].split("-", 1)
        try:
            data = json.loads((pathlib.Path(folder) / name).read_text(encoding="utf-8"))
        except (OSError, ValueError, UnicodeDecodeError):
            data = None
        if not isinstance(data, dict) or data.get("schema") != "dw-approval/1":
            found[name] = "舊核准紀錄讀不出來或不是 dw-approval/1"
        elif str(data.get("rev")) != rev or data.get("brief_sha256") != sha:
            found[name] = "舊核准紀錄裡的版次或雜湊和檔名不同"
        elif not (pathlib.Path(folder) / f"{rev}-{sha}.md").is_file():
            found[name] = "舊核准紀錄旁邊沒有那一版初衷卡的快照"
    return found


def history_problems(folder):
    """5.0.0 KI-219: {name: why} of what in folder was changed by anything but the snapshot writers."""
    folder, found = pathlib.Path(folder), {}
    for name in history_files(folder):
        m = SNAPSHOT_NAME.fullmatch(name)
        try:
            if m and brief_hash((folder / name).read_bytes()) != m.group(2):
                found[name] = "內容不是檔名裡的雜湊"
        except OSError as error:
            found[name] = f"讀不出來（{type(error).__name__}）"
    if not has_hash_list(folder):
        return found  # written before 5.0.0 KI-219: only the name check
    listed = read_hash_list(folder)
    if listed is None:
        found[HASH_DIR] = "讀不出來"
        return found
    for name, sha in sorted(listed.items()):
        try:
            if not (folder / name).is_file():
                found.setdefault(name, f"{HASH_DIR}/ 列了它，檔案卻不見了")
            elif file_sha(folder / name) != sha:
                found.setdefault(name, "內容和寫入時記下的雜湊不同")
        except OSError as error:
            found.setdefault(name, f"讀不出來（{type(error).__name__}）")
    for name in history_files(folder):
        if name not in listed:
            found.setdefault(name, UNLISTED)
    return found


BASE_HISTORY_WRITERS = ("spec_gate approve", "gate_check --snapshot")
HISTORY_WRITERS = None  # 5.0.0 KI-247: variant code that loads this module: its own writers, added to the base ones


def history_writers(tools_dir=None):
    """5.0.0 KI-247: every tool that may write brief-history: the base two, the ones variant code sets in
    HISTORY_WRITERS, and the "history_writers" lists of adapters/*/VARIANT.json (a reinstall backup folder, a file that
    cannot be read and a value that is no non-empty string give nothing)."""
    found = list(BASE_HISTORY_WRITERS)
    extra = list(HISTORY_WRITERS) if isinstance(HISTORY_WRITERS, (list, tuple)) else []
    folder = pathlib.Path(tools_dir) if tools_dir else pathlib.Path(__file__).resolve().parent
    for path in sorted(folder.parent.glob("adapters/*/VARIANT.json")):
        if ".bak-" in path.parent.name or path.parent.name.endswith(".bak"):
            continue
        try:
            data = json.loads(path.read_text(encoding="utf-8-sig"))
        except (OSError, UnicodeError, ValueError):
            continue
        value = data.get("history_writers") if isinstance(data, dict) else None
        extra += value if isinstance(value, list) else []
    for writer in extra:
        if isinstance(writer, str) and writer.strip() and writer.strip() not in found:
            found.append(writer.strip())
    return found


def broken_line(name, why):
    return (f"APPROVAL_BROKEN: brief-history 被動過：{name}（{why}）；只有這幾個工具能寫這裡："
            f"{'、'.join(history_writers())}。請使用者決定：把它改回核准時的樣子（git restore，多出來的檔案移走），"
            f"再重新確認、重新核准（核准方法：{approval_how('approve')}）")


def approve_blocked(folder, rev, sha):
    """5.0.0 KI-219: why approve / gate_check --snapshot may not write into folder now, or None. Allowed: the record of
    this brief (written anew) and its snapshot unless something else put it there (an unlisted snapshot would be
    taken in). KI-234: an old folder's records are checked before they are taken in."""
    problems = history_problems(folder)
    if not has_hash_list(folder):
        problems.update({name: why for name, why in intake_problems(folder).items() if name not in problems})
    for name, why in problems.items():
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


def check(brief, folder, approve=False, from_chat=False, transcript=None, reader=None, read=None, quote=None):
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
    folder = pathlib.Path(folder)
    unmet, notes = still_open(text, folder)
    lines = [f"  - {code}: {why}" for code, why in unmet]
    if not lines and approve:
        lines = [f"  ~ {n}" for n in notes]
        try:
            with history_lock(folder):  # 5.0.0 KI-232: the look and the writes are one step
                return approve_locked(brief, text, data, folder, sha, rev, lines, from_chat, transcript, reader, read, quote)
        except TimeoutError as error:
            return "INVALID", [f"  - HISTORY_BUSY: 另一個核准正在寫 {folder}（{error}）；等它寫完再跑一次"]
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
            return "PASS", [f"  ~ {unverified_line(f'{rev}-{sha}.approval.json')}"] + audit_gaps(folder)
        return ("FAIL" if lines else "PASS"), lines + [f"  ~ {n}" for n in notes] + audit_gaps(folder)  # 5.0.0 KI-235: warnings, never a failure
    return ("FAIL" if lines else "PASS"), lines + [f"  ~ {n}" for n in notes]


class OwnTranscript(str):
    """6.0.0 KI-352: a transcript the program found itself, not one it was told to read."""


def own_transcript():
    """The record of the conversation this command runs in, or None."""
    try:
        return OwnTranscript(load_sibling("consent").transcript_of(os.environ.get("CLAUDE_CODE_SESSION_ID")))
    except Exception:  # noqa: BLE001 - none: the honest record
        return None


def kept_rows(text):
    """{B id: (kind, what)} of the rows of a card that only the user takes away: 一定要有 and 絕對不要."""
    out = {}
    for line in strip_comments(text).splitlines():
        cells = [c.strip() for c in line.strip().strip("|").split("|")]
        if line.lstrip().startswith("|") and len(cells) >= 3 and re.fullmatch(r"[A-Z]+-\d+", cells[0]) and cells[1] in ("一定要有", "絕對不要"):
            out[cells[0]] = (cells[1], cells[2])
    return out


def director_update(brief, text, data, folder, sha, rev, quote, transcript, reader):
    """6.0.0 KI-406 (the user, 2026-12-22: the Director changes the card as he hears what the user wants): (evidence, None) when a card the user
    confirmed once gets a new 版次 with the user's own words, else (None, why). A 一定要有 / 絕對不要 that is gone is the user's to decide."""
    found = snapshots(folder)
    if not found:
        return None, "FIRST_VERSION: 第一版由使用者確認才開工（approve --from-chat）；之後的更新才由總監記原話存檔"
    latest_rev, latest = found[-1]
    if rev is None or rev <= latest_rev:
        return None, f"REVISION: 版次 {rev} 沒有大於最近核准的 {latest_rev}；更新一次加 1"
    before, after = kept_rows(latest.read_bytes().decode("utf-8-sig", "replace")), kept_rows(text)
    gone = [f"{key} {before[key][0]}：{before[key][1]}" for key in before if after.get(key, ("",))[0] != before[key][0]]
    if gone:
        return None, ("MUST_HAVE_GONE: 這次更新拿掉了使用者的「一定要有／絕對不要」：" + "；".join(gone)
                      + "。這要先問他；他同意後照他說的話更新卡，跑 approve --from-chat")
    want = squash(quote)
    if len(want) < 4 or want not in squash(strip_comments(text)):
        return None, "QUOTE_NOT_IN_CARD: 改版紀錄要寫這次依據他說的哪一句（原文照抄），--quote 給同一句"
    verified = False
    if transcript:
        tr, talk = load_transcript_reader(), load_sibling("consent")
        try:
            own = tr.load_reader(reader)
            said = [str(m.get("content") or "") for m in tr.iter_messages(pathlib.Path(transcript), own, results=False) if isinstance(m, dict) and tr.is_user(m, own)]
            verified = any(want in squash(tr.HOST_BLOCKS.sub(" ", s)) for s in said)
            if not verified and reader is None:
                verified = any(want in squash(m["text"]) for old in pathlib.Path(transcript).parent.glob("*.jsonl") for m in talk.said_since(old, 0)[0])
        except (OSError, ValueError):
            transcript = None
        if transcript and not verified:
            return None, f"NO_USER_WORDS: 對話裡找不到使用者說過「{quote[:80]}」；照他真的說過的話抄"
    changed = [f"{key}：「{before[key][1]}」改成「{after[key][1]}」" for key in before if key in after and before[key][1] != after[key][1]]
    changed += [f"{key} 新增：{after[key][1]}" for key in after if key not in before]
    return {"source": "director", "verified": verified, "quote": quote, "changed": changed, **({} if verified else {"status": "UNVERIFIED"})}, None


def approve_locked(brief, text, data, folder, sha, rev, lines, from_chat, transcript, reader, read=None, quote=None):
    """check's approve branch, run under history_lock."""
    if quote is not None:
        refused = approve_blocked(folder, rev, sha)
        update, why = (None, refused) if refused else director_update(brief, text, data, folder, sha, rev, quote, transcript, reader)
        if why:
            return "FAIL", [f"  - {why}"]
        return write_approval(brief, text, data, folder, sha, rev, lines + [f"  TELL_THE_USER {line}" for line in update["changed"]], update, None)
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
                                          approved_since(folder, rev, sha), reader, read)
            here = why
            if why and why.startswith("NO_USER_WORDS") and isinstance(transcript, OwnTranscript):  # KI-352: there is a record, so he is looked up in it
                evidence, why = earlier_evidence(field(strip_comments(text), "使用者確認原話"), transcript, brief, approved_since(folder, rev, sha), reader, read)
            if why and (why.startswith("NO_TRANSCRIPT") or why is here and why.startswith("NO_SENDER")):  # KI-223 ruling: cannot be read -> recorded, no block
                evidence, unread = {"source": "brief", "verified": False, "status": "UNVERIFIED",
                                    "why": why.split(":")[0], "transcript": pathlib.Path(transcript).as_posix()}, why
            elif why:
                return "FAIL", [f"  - {why}"]
        else:  # C1A ruling 11: no transcript to check the words against: recorded as UNVERIFIED, a warning
            evidence = {"source": "brief", "verified": False, "status": "UNVERIFIED"}
    return write_approval(brief, text, data, folder, sha, rev, lines, evidence, unread)


def write_approval(brief, text, data, folder, sha, rev, lines, evidence, unread):
    """The snapshot, the record and their hashes of an approval that was checked."""
    target, written = write_snapshot(data, folder, f"{rev}-{sha}.md")
    lines.append(f"  SNAPSHOT {target} ({'written' if written else 'already there, kept'})")
    names = [target.name]
    if evidence is not None:
        record = pathlib.Path(folder) / f"{rev}-{sha}.approval.json"
        body = json.dumps(approval_record(text, sha, rev, evidence), ensure_ascii=False, indent=2) + "\n"
        load_common().write_bytes_atomic(record, body.encode("utf-8"))
        names.append(record.name)
    fresh, notes = not has_hash_list(folder), []
    if not record_hashes(folder, names, notes):  # 5.0.0 KI-219
        lines.append(f"  ~ {HASH_DIR}/ 讀不出來，這次寫的檔案沒有記進去；check 會判 APPROVAL_BROKEN")
    elif fresh and len(history_files(folder)) > len(names):  # 5.0.0 KI-234
        lines.append(f"  INTAKE brief-history 第一次記雜湊：舊的 {len(history_files(folder)) - len(names)} 個檔核對過才收進來")
    lines += notes
    if evidence is not None:
        lines.append(f"  APPROVAL {record} source={evidence['source']} verified={str(evidence['verified']).lower()}"
                     + ("" if evidence["verified"] else " UNVERIFIED"))
        if evidence.get("kind") == "option_pick":  # 5.0.0 KI-253: what the pick approves, and no more
            scope = evidence["scope"]
            lines.append(f"  SCOPE option_pick 「{scope['option']}」"
                         + (f"（{scope['description']}）" if scope["description"] else "")
                         + f" 問題「{scope['question']}」；核准範圍只到這個選項寫明的內容")
        if evidence["verified"] and evidence["source"] != "director":
            keep_approval(folder, brief, text, rev, sha, evidence, lines)
        if unread:
            lines.append(f"  ~ {unread}；不擋，記成 UNVERIFIED（KI-223）")
        if not evidence["verified"]:
            lines.append(f"  ~ {unverified_line(record.name)}")
    lines.append(f"  BRIEF_LOCKED rev={rev} sha={sha} snapshot={folder.name}/{target.name}")
    return "PASS", lines


def keep_approval(folder, brief, text, rev, sha, evidence, lines):
    """5.0.0 C3W (KI-185, 總監 ruling on L5: approvals are kept in one place): a verified approval is also kept by
    rule_hints.record_approval in <repo>/.dw_state/approvals.json (repo: the git top of folder, else the brief's
    folder), so a later H-185 / H-185S reminder cites the user's words. Extra: any failure leaves approve as it was."""
    try:
        done = subprocess.run(["git", "rev-parse", "--show-toplevel"], cwd=str(folder), capture_output=True,
                              encoding="utf-8", timeout=20)
        top = done.stdout.strip() if done.returncode == 0 else ""
        root = pathlib.Path(top) if top else pathlib.Path(brief).resolve().parent
        scope = (f"BRIEF 版次 {rev}（sha {sha[:12]}）" + (f"；選項「{evidence['scope'].get('option')}」"
                 if evidence.get("kind") == "option_pick" else ""))
        load_sibling("rule_hints").record_approval(
            load_sibling("_runtime").state_home(root), f"spec_gate approve {pathlib.Path(brief).name} rev={rev}",
            field(strip_comments(text), "使用者確認原話") or "", scope,
            f"spec_gate approve --from-chat {evidence.get('message_time') or ''}".strip(),
            items=[f"{pathlib.Path(brief).name}@rev{rev}"])  # 5.0.0 R-4: the approval names what it settles
        lines.append(f"  KEPT approval in .dw_state/approvals.json (H-185)")
    except Exception:  # noqa: BLE001 - the approval record above is what counts
        pass


def write_snapshot(data, folder, name):
    target = pathlib.Path(folder) / name
    if target.is_file() and brief_hash(target.read_bytes()) == brief_hash(data):
        return target, False
    pathlib.Path(folder).mkdir(parents=True, exist_ok=True)
    return load_common().write_bytes_atomic(target, data), True


def default_folder(brief):
    return pathlib.Path(brief).parent / "brief-history"


def lock_card(brief, words):
    """6.1.0 KI-512: 狀態, 使用者確認時間 and 使用者確認原話 written by the program. The bytes from before (to put back), None when nothing was
    written: no such card, a field that is missing (the checks say so), or it holds these words already."""
    try:
        before = pathlib.Path(brief).read_bytes()
        text = before.decode("utf-8")
    except (OSError, UnicodeDecodeError):
        return None
    if field(strip_comments(text), "狀態") == "LOCKED" and squash(field(strip_comments(text), "使用者確認原話") or "") == squash(words):
        return None
    lines, inside = text.splitlines(keepends=True), False
    for name, value in (("狀態", "LOCKED"), ("使用者確認時間", datetime.datetime.now().strftime("%Y-%m-%d %H:%M")), ("使用者確認原話", " ".join(words.split()))):
        for n, line in enumerate(lines):
            shown = not inside and field(strip_comments(line), name) is not None
            inside = line.rfind("<!--") > line.rfind("-->") or inside and "-->" not in line
            if shown:
                lines[n] = re.match(r"[^:：]*[:：]", line)[0] + value + line[len(line.rstrip("\r\n")):]
                break
        else:
            return None
        inside = False
    load_common().write_bytes_atomic(pathlib.Path(brief), "".join(lines).encode("utf-8"))
    return before


def run(brief, folder=None, approve=False, out=print, from_chat=False, transcript=None, reader=None, read=None, quote=None, words=None):
    """Print the result lines and the SPEC_GATE line; return the exit code (0 / 1 / 2). For gate_check and
    dispatch_check, which load this file by path."""
    before, status = lock_card(brief, words) if words else None, None
    try:
        status, lines = check(brief, folder or default_folder(brief), approve, from_chat, transcript, reader, read, quote)
    finally:
        if before is not None and status != "PASS":
            load_common().write_bytes_atomic(pathlib.Path(brief), before)
    for line in lines:
        out(line)
    out(f"SPEC_GATE: {status} brief={brief}" + ("" if status == "PASS" else " (不准派工：先把需求和規格談完、使用者確認)"))
    return {"PASS": 0, "FAIL": 1}.get(status, 2)


UNAPPROVED = {"NO_BRIEF", "NOT_LOCKED", "NO_CONFIRM_TIME", "NO_CONFIRM_WORDS", "OPEN_ITEMS", "INCOMPLETE_SPEC",
              "NO_PRIOR_ART", "NOT_APPROVED", "CHANGED"}


def switched_off(brief, lines, folders=()):
    """5.1.0 (KI-313): the `SPEC_GATE: OFF ...` line when the user switched the gate off and every reason in lines
    (what run printed) is in UNAPPROVED, else None. 6.0.0 (KI-354): `only_session` in the switch file limits it to that
    conversation. folders: more DIRECTOR folders to look in beside the brief's."""
    codes = set(re.findall(r"^\s*- ([A-Z_]+):", "\n".join(lines), re.M))
    if not codes or not codes <= UNAPPROVED or history_problems(default_folder(brief)):
        return None
    newest = None
    for folder in {pathlib.Path(p).resolve() for p in (pathlib.Path(brief).parent, *folders)}:
        for path in folder.glob("adapters/*/SPEC_GATE_SWITCH.json"):
            if ".bak" in path.parent.name:
                continue
            try:
                data = json.loads(path.read_text(encoding="utf-8-sig"))
            except (OSError, ValueError):
                continue
            if not isinstance(data, dict) or not str(data.get("kind")).endswith("-spec-gate-switch"):
                continue
            if data.get("only_session") and data["only_session"] != os.environ.get("CLAUDE_CODE_SESSION_ID"):
                continue  # 6.0.0 (KI-354): switched off (or on) for one conversation, and this is not it
            words, stamp = " ".join(str(data.get("prompt") or "").split()), str(data.get("recorded_at") or data.get("ts") or "")
            off = data.get("want") == "off" and data.get("verified") is True and bool(words)
            if not off and data.get("want") != "on":
                continue
            when = load_runtime().parse_iso(stamp) or datetime.datetime.min.replace(tzinfo=datetime.timezone.utc)
            if newest is None or (when, not off) > newest[:2]:  # on and off at the same time: on
                newest = (when, not off, words, stamp)
    if newest is None:  # 6.0.0 (KI-365): the project wrote down that it does not use this gate, with its decision
        try:
            config = load_runtime().project_config(pathlib.Path(brief).resolve().parent)[0] if pathlib.Path(brief).parent.is_dir() else None
            why = load_sibling("tool_use").decided(config).get("spec_gate")
        except OSError:  # a copy of the tools without these two: nothing says the gate is off
            why = None
        return f"SPEC_GATE: NOT_USED 專案寫明不用規格閘門（tools_not_used：{why[:80]}）" if why else None
    if newest[1]:
        return None
    return f"SPEC_GATE: OFF 使用者已關閉規格閘門（原話：{newest[2][:80]}，{newest[3][:10] or '沒有日期'}）"


SMALL_LINES, SMALL_FILES, SMALL_TOTAL = 3, 3, 10  # 6.0.0: one change; files and lines of the small fixes nobody committed yet
SMALL_CHARS = 200  # a line that changes over a longer stretch counts as more than one
SMALL_STATE, SMALL_FRESH = "small_fixes.json", 600  # so many seconds a change counts though the file does not show it yet


def changed_lines(before, after):
    """How many lines differ, a long changed stretch counted by its length."""
    a, b = ([line.rstrip("\r") for line in text.split("\n")] for text in (before, after))
    while a and b and a[0] == b[0]:
        a, b = a[1:], b[1:]
    while a and b and a[-1] == b[-1]:
        a, b = a[:-1], b[:-1]
    if max(len(a), len(b)) > 3000:
        return max(len(a), len(b))
    count = 0
    for tag, i, j, k, m in difflib.SequenceMatcher(None, a, b, autojunk=False).get_opcodes():
        if tag != "equal":
            old, new = "\n".join(a[i:j]), "\n".join(b[k:m])
            same = len(os.path.commonprefix([old, new]))
            tail = len(os.path.commonprefix([old[same:][::-1], new[same:][::-1]]))
            count += max(j - i, m - k, -(-(max(len(old), len(new)) - same - tail) // SMALL_CHARS))
    return count


def git_out(folder, *args):
    """What a reading git command prints (bytes), or None."""
    done = subprocess.run(["git", "-C", str(folder), *args], capture_output=True, stdin=subprocess.DEVNULL, timeout=20)
    return done.stdout if done.returncode == 0 else None


def head_text(top, name):
    """The text of a file in the last commit, or None: not there, a link, or no text."""
    row = git_out(top, "ls-tree", "-z", "HEAD", "--", ":(literal,top)" + name)
    data = git_out(top, "show", f"HEAD:{name}") if row and row.split()[0] in (b"100644", b"100755") else None
    try:
        return None if data is None or b"\0" in data else data.decode("utf-8-sig")
    except UnicodeDecodeError:
        return None


def small_place(path, director, guard, config):
    """(top of the checkout, name in it, "") of a file a small fix may change, else (None, None, why not)."""
    real = os.path.realpath(path)
    top = git_out(os.path.dirname(real), "rev-parse", "--show-toplevel") if os.path.isfile(real) else None
    if not top:
        return None, None, f"{os.path.basename(str(path))} 不是 git 裡已經有的檔"
    top = os.path.realpath(top.decode("utf-8", "replace").strip())
    name = os.path.relpath(real, top).replace("\\", "/")
    if name.startswith("../") or os.path.normcase(real).startswith(os.path.normcase(os.path.realpath(director)) + os.sep):
        return None, None, f"{name} 是 DIRECTOR 的檔，不算小修"
    if any(guard.core_file(p, top, None, config) for p in {guard.rule_path(real, top), guard.rule_path(str(path), top)}):
        return None, None, f"{name} 是登記過的核心檔"
    return top, name, ""


def small_edit(call, director, guard, config):
    if "content" in call["tool_input"] or call.get("tool_name") not in ("Edit", "MultiEdit"):
        return None, "整份重寫不算小修"
    path, before, after = guard.edited(call) or (None, None, None)
    if after is None or before == after:
        return None, "看不出這次改了哪幾行"
    top, name, why = small_place(path, director, guard, config)
    kept = head_text(top, name) if top else None
    if kept is None:
        return None, why or f"{name} 不是 git 裡已經有的文字檔"
    lines = changed_lines(before, after)
    if lines > SMALL_LINES:
        return None, f"這次改 {lines} 行，超過 {SMALL_LINES} 行"
    where = load_runtime().state_home(director) / SMALL_STATE
    rows = json.loads(where.read_text(encoding="utf-8")) if where.is_file() else {}
    mark, head = hashlib.sha256(f"{before}\0{after}".encode("utf-8")).hexdigest()[:16], hashlib.sha256(kept.encode("utf-8")).hexdigest()[:16]
    left = {}
    for key, row in rows.items():  # what was committed or taken back since is not counted any more
        try:
            was = head_text(row["top"], row["name"])
            now = pathlib.Path(row["top"], row["name"]).read_text(encoding="utf-8-sig")
        except (OSError, ValueError):
            continue
        if was is None or hashlib.sha256(was.encode("utf-8")).hexdigest()[:16] != row["head"]:
            continue
        new = abs(time.time() - row["at"]) < SMALL_FRESH
        if new or changed_lines(was, now):
            left[key] = row if new else dict(row, lines=min(row["lines"], changed_lines(was, now)))
    own = left.get(f"{top}/{name}", {"top": top, "name": name, "head": head, "lines": 0})
    if own.get("last") != mark:  # the same change asked about twice counts once
        own = dict(own, lines=min(own["lines"] + lines, changed_lines(kept, after)), last=mark, at=int(time.time()))
    left[f"{top}/{name}"] = own
    total = sum(row["lines"] for row in left.values())
    if len(left) > SMALL_FILES or total > SMALL_TOTAL:
        return None, f"還沒提交的小修加起來 {len(left)} 個檔、{total} 行，超過 {SMALL_FILES} 個檔或 {SMALL_TOTAL} 行；先把前面的提交"
    if not os.environ.get("DW_HOOK_SAMPLE"):
        load_runtime().ready_state_dir(where.parent)
        load_common().write_json_atomic(where, left)
    return f"{name} 改 {lines} 行", ""


ONLY_SHOWS = ("echo", "printf", "head", "tail", "wc", "true", "write-output", "write-host", "select-object", "out-null", "out-string")


def commit_files(command, shell, cwd, guard):
    """(top, the files this line commits), or (None, why not): only git add / commit in plain words, beside reading git commands and cd."""
    line = guard.FIXED_TEXT[shell].sub("'text'", command)
    if guard.redirect_targets(guard.FD_DUP.sub(" ", line), shell):
        return None, "這一行還寫了別的檔"
    ahead = lambda words: words[:next((i for i, w in enumerate(words) if guard.command_name(str(w)) == "git"), 1)]  # noqa: E731 - env X=1 git ...
    if any(re.match(r"(?:\$env:)?[A-Za-z_]\w*=", str(w)) for _, words in guard.parse_seps(line, shell) for w in ahead(words)):
        return None, "這一行先設了變數"
    adds, commits, top = [], [], None
    for name, rest in guard.simple_commands(guard.FD_DUP.sub(" ", line), shell):
        words = [str(w) for w in rest]
        if name in ("cd", "set-location") and len(words) == 1 and not getattr(rest[0], "unknown", False):
            cwd = guard.arg_path(words[0], cwd)
            continue
        if name in ONLY_SHOWS and not any("{" in w or "$(" in w for w in words):  # git commit ... | tail -3
            continue
        if name != "git":
            return None, f"這一行還跑了 {name}"
        base, sub, i = cwd, None, 0
        while i < len(words) and words[i].startswith("-"):
            if words[i] == "-C" and i + 1 < len(words):
                base = guard.arg_path(words[i + 1], base)
            elif not (words[i] == "-c" and re.match(r"user\.(?:name|email)=", (words + [""])[i + 1])) and words[i] != "--no-pager":
                return None, f"git {words[i]}"
            i += 1 if words[i] == "--no-pager" else 2
        sub, args = (words[i] if i < len(words) else ""), words[i + 1:]
        if sub in ("status", "log", "diff", "show") and not any(re.match(r"--(?:o(?!neline$)|ext|textconv)|-o", w) for w in args):
            continue
        found = git_out(base, "rev-parse", "--show-toplevel") if sub in ("add", "commit") else None
        found = os.path.realpath(found.decode("utf-8", "replace").strip()) if found else None
        if not found or top not in (None, found):
            return None, f"git {sub}"
        top, specs, every, message = found, [], False, False
        k = 0
        while k < len(args):
            word = args[k]
            if word == "--":
                specs += args[k + 1:]
                break
            if sub == "commit" and word in ("-m", "--message", "-am"):
                message, every, k = True, every or word == "-am", k + 1
            elif sub == "commit" and re.match(r"-m.|--message=", word):
                message = True
            elif word in ("-a", "--all", "-A", "-u", "--update") and (sub == "add" or word in ("-a", "--all")):
                every = True
            elif word.startswith("-") and word not in ("-q", "--quiet", "-v", "--verbose", "-s", "--signoff"):
                return None, f"git {sub} {word}"
            elif not word.startswith("-"):
                specs.append(word)
            k += 1
        if any(getattr(w, "unknown", False) for w in rest if str(w) in specs) or sub == "commit" and not message:
            return None, f"git {sub} 的寫法看不出會提交哪些檔"
        asked = [] if not every and not specs else [p for p in (git_out(base, "status", "--porcelain=v1", "-z", "--no-renames", "--untracked-files=all",
                                                               "--", *specs) or b"").decode("utf-8", "replace").split("\0") if p]
        if sub == "add":
            adds += [p[3:] for p in asked]
        else:
            commits += [p[3:] for p in asked if p[:2] != "??"]
            if not specs:
                commits += [p for p in (git_out(top, "diff", "--cached", "--name-only", "--no-renames", "-z") or b"").decode("utf-8", "replace").split("\0") if p]
    return (top, sorted({*adds, *commits})) if top else (None, "")


def small_commit(call, director, guard, config):
    top, files = commit_files(call["tool_input"]["command"], "powershell" if call.get("tool_name") == "PowerShell" else "bash",
                              call.get("cwd") if isinstance(call.get("cwd"), str) else os.getcwd(), guard)
    if not top or not files:
        return None, files or "沒有東西要提交"
    total, way = 0, "；只提交小修的檔：git commit -m \"說明\" -- 檔名"
    if len(files) > SMALL_FILES:
        return None, f"這次提交 {len(files)} 個檔，超過 {SMALL_FILES} 個" + way
    for name in files:
        kept, why = head_text(top, name), small_place(os.path.join(top, name), director, guard, config)[2]
        if why or kept is None or os.path.islink(os.path.join(top, name)):
            return None, (why or f"{name} 不是 git 裡已經有的文字檔") + way
        now = pathlib.Path(top, name).read_text(encoding="utf-8-sig")
        staged = git_out(top, "show", f":{name}")
        total += max(changed_lines(kept, now), changed_lines(kept, (staged or b"").decode("utf-8-sig")))
    if total > SMALL_TOTAL:
        return None, f"這次提交改了 {total} 行，超過 {SMALL_TOTAL} 行" + way
    return f"提交 {len(files)} 個檔、{total} 行", ""


def small_fix(call, director, guard=None, config=None):
    """6.0.0: (True, lines to say) when this call is a small fix that runs before the card is approved, else (False, [why not]). A platform
    whose hook waits for the card asks it before it stops a call. Facts only: an Edit of a text file the last commit has, no core file
    (runtime.roles.core_files) and none of the six things the user is asked first; SMALL_LINES lines at most, and with the small fixes
    nobody committed yet SMALL_FILES files and SMALL_TOTAL lines; or a git add / commit of nothing else. Not for a subagent. call: the hook
    input in Claude Code's form (another platform translates its own). Said once per conversation. What cannot be read is no small fix."""
    given = call.get("tool_input") if isinstance(call.get("tool_input"), dict) else {}
    shell = call.get("tool_name") in ("Bash", "PowerShell") and isinstance(given.get("command"), str)
    if call.get("agent_id") or not shell and call.get("tool_name") not in ("Edit", "MultiEdit") or shell and not re.search(r"\bgit\b", given["command"]):
        return False, []
    guard = guard or load_sibling("hook_guard")
    try:
        config = config or load_runtime().config_for(director)
        if config:
            json.loads(pathlib.Path(config).read_text(encoding="utf-8-sig"))  # unreadable: which files are core files is not known
        done, why = (small_commit if shell else small_edit)(call, director, guard, config)
        if done and guard.asks_first(call, config=config):
            done, why = None, "這件事要先問使用者"
    except Exception as error:  # noqa: BLE001 - not known to be small: the gate goes on as before
        done, why = None, f"查不出來（{type(error).__name__}）"
    if not done:
        return False, [f"  不算小修：{why}。（已在 git 裡的檔、一次 {SMALL_LINES} 行以內，不用等初衷卡）"] if why else []
    line = f"SMALL_FIX: 需求還沒談定，這次只是小修（{done}），先放行。要做新東西或改得更多，就先和使用者談需求、寫初衷卡。這句只說一次。"
    if os.environ.get("DW_HOOK_SAMPLE"):
        return True, []
    hints = load_sibling("hints")
    return True, [line] if hints.first_in_round("SMALL_FIX", str(call.get("session_id") or "-"), load_runtime().state_home(director)) else []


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
    ap.add_argument("--reader", metavar="MODULE", help="5.0.0 S4: a platform reader for --transcript (.py path, "
                    "tools/<name>.py or module name; default the Claude Code reader)")
    ap.add_argument("--read", metavar="N", type=int, help="6.0.0: the user's messages up to number N are read and confirm the "
                    "card (READ_FIRST gives the number)")
    ap.add_argument("--director", action="store_true", help="6.0.0 (KI-406): approve a new 版次 the Director wrote from what the user said (--quote); "
                    "not the first one, and not one that takes a 一定要有 or 絕對不要 away")
    ap.add_argument("--quote", metavar="WORDS", help="the user's own words the change rests on; they stand in the card's 改版紀錄 too")
    ap.add_argument("--words", metavar="WORDS", help="6.1.0 (KI-512): what the user said when he confirmed the card; the program writes LOCKED, the time "
                    "and the words into it, and puts it back when it is not approved")
    a = ap.parse_args(argv)
    if a.words is not None and (not a.from_chat or not squash(a.words)):
        ap.error("--words goes with approve --from-chat and is not empty")
    if a.director != (a.quote is not None) or a.director and (a.action != "approve" or a.from_chat):
        ap.error("approve --director goes with --quote, and not with --from-chat")
    if a.read is not None and not a.from_chat:
        ap.error("--read goes with --from-chat")
    if (a.from_chat or a.transcript) and a.action != "approve":
        ap.error("--from-chat / --transcript go with approve")
    if a.transcript and not (a.from_chat or a.director):
        ap.error("--transcript needs --from-chat")
    if a.reader is not None:  # 5.0.0 S4: a reader that does not load is a usage error, never a silent default
        if not a.transcript:
            ap.error("--reader goes with --from-chat --transcript")
        tr = load_transcript_reader()
        try:
            tr.load_reader(a.reader)
        except tr.ReaderError as error:
            ap.error(str(error))
    if (a.from_chat or a.director) and not a.transcript:
        a.transcript = own_transcript()
    return run(a.brief, a.snapshot_dir, a.action == "approve", from_chat=a.from_chat, transcript=a.transcript,
               reader=a.reader, read=a.read, quote=a.quote, words=a.words)


if __name__ == "__main__":
    raise SystemExit(main())

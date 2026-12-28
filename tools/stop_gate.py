"""Closing check (4.0.0 N16, N17, N2): do not end a turn with doable work left, without a next wake time, or after a
dispatch with no check scheduled.

  python -I -X utf8 tools/stop_gate.py --hook stop [--config CFG] [--hook-format exit2|json] [--now ISO]
  python -I -X utf8 tools/stop_gate.py check [--config CFG] [--message TEXT] [--now ISO]
  python -I -X utf8 tools/stop_gate.py wake --window 5h|week --reset VALUE [--margin 2|3] [--write] [--config CFG]     (margin: CLI, then runtime.stop_gate.wake_margin_min, then 2)
  python -I -X utf8 tools/stop_gate.py wake --from-usage [--usage-file F] [--margin 2|3] [--write] [--config CFG]
  python -I -X utf8 tools/stop_gate.py leftovers [--config CFG]                      (4.0.0 B7 closing check)
  python -I -X utf8 tools/stop_gate.py timer-add --id ID --at ISO --what TEXT [--by WHO] [--config CFG]   (4.0.0 B8c)
  python -I -X utf8 tools/stop_gate.py timer-done --id ID [--config CFG]
  python -I -X utf8 tools/stop_gate.py timers [--config CFG]

The todo list comes from runtime.stop_gate: todo_json (a platform task list: a list, or {"todos"|"tasks": [...]},
items with status pending / in_progress / completed / blocked) or else the todo_heading section of todo_file
(RESUME_STATE.md): `- [ ] item` open, `- [x] item` done; an open item that says BLOCKED or 卡住 is blocked.
5.1.0 (KI-288): an item already handed to someone else is not work this session can do. `WAITING_ON: <order, worker or
job> CHECK_BY: <ISO time>` in its text makes it waiting: N16 does not name it until CHECK_BY; from then on it is open
again (go and check that worker). No CHECK_BY, an unreadable one, or a WAITING_ON that names nothing one can point at (6.1.0: an
order, a run, a PID, a file, an address, a time) keeps it open. A time without a zone is this computer's local time.
5.1.0 (KI-292): a BLOCKED item may say when to look again, `UNBLOCK_AT: <ISO time or date>`: from then on it is open
again, and all such items (a passed CHECK_BY too) are named in one line. With no readable time it stays blocked; those
are listed in one `~ NOTE` line. `- [-] item` is cancelled: not open, counted on its own, and one with no reason in its
text is a REMIND. A `- [ ]` in the middle of a line is an item nobody sees: `TODO_INLINE line <n>`, a REMIND.
6.1.0 (KI-555): a stop is no place for bookkeeping: nine of ten real runs were stopped for a heading, and then the last message told of the heading in
place of the answer. A list without its section gets it (add_todo); a missing file, an item with no owner or date and a wake time nobody can work out
are said once, at the start of the next round. Only a list that is damaged blocks as `TODO_UNKNOWN`. Every block ends with LAST_WORD.

The three legal stops (nothing else is a reason; waiting for background work, or for the user to open a session or
act, is not one):
  1. BLOCKED_ON_PO      the marker (runtime.stop_gate.legal_marker) is in the last message or in the todo file
  2. usage stop line    usage at or over runtime.usage.stop_pct (usage_line.py reads it)
  3. all done           no open item
Rules, in order:
  N16  open items with an owner and a date (is_due) that are not blocked or waiting and none of the legal stops: BLOCK, naming the next one
  N17  any such or blocked item (a legal stop too): the wake file must hold a future `WAKE_AT: <ISO> window=<name>` for every
       window in wake_windows; missing: BLOCK. Nothing is needed when all is done. 5.0.0 (KI-046): the default
       "auto" asks only for the windows the platform's usage record reports (reset_time.reported_windows: a plan
       with no 5-hour window is not asked for one); a usage record that cannot be read, or reports no window, makes
       any one future WAKE_AT enough, with `~ WARN WAKE_WINDOWS_UNKNOWN`, and its lack no block (KI-555). A list (["5h", "week"]) is used as written.
       KI-290: the week window only: when the RESET_AT (or WAKE_AT, not a poll= one) on record has passed, the next reset is worked out as that time
       + 7 days and this is a REMIND, labelled inferred (推算), never written to the file. Only a week with no readable reset time blocks.
       KI-291: items whose UNBLOCK_AT / CHECK_BY has the digits of a recorded reset with another offset (UTC read as local time): one REMIND line.
  N2   a call of this turn handed an order to another conversation and no wake is recorded: REMIND (never blocks);
       dispatch records past ACK_BY are listed too (runtime.stop_gate.dispatch_log, read by dispatch_check.py --overdue).
  PO   only with check --strict or runtime.stop_gate.po_source_strict: the last message cites a PO instruction with no
       source (dispatch_check.po_unsourced): BLOCK. A yes of the user is proved by consent.py, not here.
  report  (6.1.0, KI-522) the check of a report this conversation wrote (dw.py, in the background): what it found, or
       that this version is not checked yet; never a block, never taken for a pass.
  LOG_TIME  (KI-322) a record time among the last lines of the project's log (dispatch_log) or state files (todo_file, wake_file,
       runtime.leftovers.resume_file) is later than the clock, or more than an hour earlier than the line before it: REMIND, never a block. Ten minutes
       of slack; a plan, a deadline, a quoted line, code and a time inside the sentence are no record times (check_future_time.py). Fix the time, or
       write （更正） / （補記）, in brackets, on the line when it is meant.
  N13  6.0.0: read from the conversation, not from the words of the message: work of this conversation (or of an agent it started that has
       ended) was changed and since then nothing was run without an error, opened as a picture or a page, or, for a small change, read
       again: BLOCK, once per change. Ways on: do the check, or a line `沒測：<reason>` (UNVERIFIED: <reason>). Nothing changed: never. Not
       work: DIRECTOR records, what git ignores, logs, a note git does not hold, a word mended in a document. A message that says done and
       shows as proof an output that came back from no tool in this conversation, or an old file nothing here read or wrote: BLOCK, once; ways
       on: `出處：<where it is from>` (SOURCE:) or the line 沒測 (shown_from_nowhere). Below is what holds where no
       conversation can be read (no transcript_path, or a platform with another form):
       the last message says the work is done (runtime.stop_gate.done_claim; default: done, finished, completed, RESULT: PASS, 完成, 做完 and
       the like, not after a "not" / 未 / 沒) and shows no real output: BLOCK; the way out is the output, or saying what is still to do. Only "this
       work is finished now" counts: not a part, a plan, a condition, a question, a name for something, quoted words, code, a table header, another
       team's work, or a worker's claim you say is not checked yet (KI-289, KI-326). runtime.stop_gate.done_needs_output false turns it off.
       Real output is a ``` block (not a RESULT line) one of whose lines is in a tool result of the transcript (with no transcript any such block
       counts), or a file the message names that was written in this turn (after the last prompt in the transcript, else within
       runtime.stop_gate.output_fresh_s seconds, default 3600) or is an evidence record (evidence_record.py); a relative name is looked up from the
       config's folder, and from the current folder only when that is in the workspace (output_roots).
Block once: with stop_hook_active true in the input, or when this session was already blocked for the same last
message (state file in state_dir: session id + message hash), or after max_consecutive blocks in a row, a BLOCK
becomes a REMIND. Output: `STOP_GATE: PASS|BLOCK|REMIND <why>`, and `STOP_GATE: RUNNING <what>` for the user alone (KI-638); hook exit codes as in _runtime.py.

leftovers (4.0.0 B7, N6 closing check; L-400-01, L-400-23, L-400-14, L-400-06): lists what this piece of work has not cleaned up,
read only (it never deletes, frees or stops anything):
  TEMP <path>            a temp file under the base folder (runtime.leftovers.temp_globs; .dw-*.tmp is a cut atomic write)
  LOCK <slot> pid=<n> alive|dead class=.. purpose=.. since=..   a slot in runtime.locks.dir (dwlock.snapshot); alive = still held (dwlock.py
                         release frees it), dead = a stale file (dwlock.py status reclaims it)
  TIMER <id> at=<ISO> ...   a wake timer in runtime.stop_gate.timer_registry not marked done: cancel the platform timer when the work is over and
                         run timer-done; TIMER_PAST: its time has passed; TIMER_OVERDUE (KI-294): by more than a day, also a REMIND of the hook.
                         wake --write records its WAKE_AT as id wake-<window> (a past one is not listed); others use timer-add. No registry: a
                         NOT_AVAILABLE note; unreadable: a WARN note (notes are not counted).
  TIMER_FILE <folder> ... (KI-294) a second registry of the workspace (a run without --config) with timers still open, also a REMIND; a folder
                         with its own director_work.json is left alone
  PROC <pid> alive       a PID in runtime.stop_tree.pid_file that still runs (pause_ctl.py stop, or drop the line when it is meant to run on)
  DUP_HEADING <heading> x<n>   the same heading twice in runtime.leftovers.resume_file (merge them)
  NO_OWNER <n> ...       open items without owner= and due=, on one line (whatever they are about)
  RESUME_BIG <bytes>     the resume file is over runtime.leftovers.resume_max_bytes: move old parts with resume_archive.py (L-400-06)
  Last line `LEFTOVERS: CLEAN` (exit 0) or `LEFTOVERS: FOUND n` (exit 1), after a `NOW:` line from the clock.

wake: prints `RESET_AT: <ISO> window=<w>` and `WAKE_AT: <reset + 2-3 min> window=<w>` from the platform's official reset value, read by
tools/reset_time.py (Unix seconds or milliseconds, or ISO; without a zone: this computer's local time), each with ` local=<the same moment here>` at
its end. It never infers a reset time: an unreadable value, 0, or a time already past gives `RESET_AT: UNKNOWN window=<w>` and `WAKE_AT: <now + 30
min> window=<w> poll=30m`. --from-usage (KI-046): only the windows the usage record reports (`WINDOW_ABSENT window=<w>` for the others).
--write replaces that window's lines in the wake file and (KI-238) arms a one-time OS task at WAKE_AT through tools/wake_os.py (Task Scheduler /
cron / launchd; `WAKE_OS: ARMED task=...`; one per window), so the session is woken even when it is closed; `wake_os.py wakes` checks that it fired.
Off: runtime.stop_gate.wake_os false, DW_WAKE_OS=off or --no-os-wake; a --now run never arms. No scheduler: `WAKE_OS: NOT_RUN ...`, WAKE_AT stands.
Usage and the stop line come from usage_line.py (runtime.usage, its accounts map included: 4.0.0 B8c); OVER_EXEMPT
counts as the usage stop line.
"""
import argparse
import contextlib
import datetime
import hashlib
import importlib.util
import json
import os
import pathlib
import re
import subprocess
import sys
import tempfile


def sibling(name):
    spec = importlib.util.spec_from_file_location(f"dw{name}", pathlib.Path(__file__).with_name(f"{name}.py"))
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


rt = sibling("_runtime")
ASKED = {}  # 6.1.0 (KI-517), while the hook runs: {folder: what git says is changed there}, for the check of the work and the reminders after it
# 6.0.0 (KI-404): only what is written AS a mark (`item 卡住 等廠商`, as 5.1.0 took it, is one); a to-do about something that gets
# 卡住 stays a to-do
BLOCKED_MARK = re.compile(r"\bBLOCKED\b|卡住.*\bUNBLOCK_AT\s*[:：=]|^[\s*_`\[【（(]*卡住(?=[\s:：*_`\]】）)]|$)|卡住[*_`]*[:：]|(?<=\s)卡住(?=\s+等)")
STUCK = re.compile(r"卡住")


def is_blocked(text, base=None):
    """Is this to-do marked as one nobody can do now? The project's own marks (project_rules blocked_mark) win."""
    off, words = rt.rule_words("blocked_mark", base)
    if off:
        return bool(BLOCKED_MARK.search(text) or STUCK.search(text))
    return any(w in text for w in words) if words else bool(BLOCKED_MARK.search(text))
WAITING = re.compile(r"WAITING_ON\s*[:：]\s*(?P<who>\S.*?)[\s,，;；]+CHECK_BY\s*[:：]\s*"
                     r"(?P<at>\d{4}-\d\d-\d\d[T ]\d\d:\d\d[0-9:.]*(?:Z|[+-]\d\d:?\d\d)?)", re.I)
# 6.1.0 (KI-515): what is waited for can be pointed at: a name with letters and digits (an order, a run, a commit), a number of three digits or more
# (a PID), a date or a time, a web address, a path, a file. Whose words they are is not looked at: "the user" and "my boss" name nothing of these.
POINTED = re.compile(r"(?=[A-Za-z0-9_.-]*[A-Za-z])(?=[A-Za-z0-9_.-]*\d)[A-Za-z0-9_.-]{3,}|(?<!\d)\d{3,}(?!\d)|\d{1,2}[:/-]\d{1,2}|\w+://|\w[/\\]\w|\w\.[A-Za-z]\w{0,4}\b", re.A)
CHECKBOX = re.compile(r"^\s*[-*]\s+\[(?P<mark>[ xX~-])\]\s+(?P<text>.+?)\s*$")
TEMPLATE_ITEM = "<待辦> owner=<工單 ID> due=<YYYY-MM-DD>"  # 6.0.0 (KI-443): the line of templates/RESUME_STATE.md; as it came it is no item
# 5.1.0 (KI-291, KI-292): when a blocked or waiting item is to be looked at again
TIME_MARK = re.compile(r"\b(?:UNBLOCK_AT|CHECK_BY)\s*[:：=]\s*(?P<at>\d{4}-\d\d-\d\d(?:[T ]\d\d:\d\d[0-9:.]*"
                       r"(?:Z|[+-]\d\d:?\d\d)?)?)", re.I)
REASON_BEHIND = re.compile(r"[（(](?=[^（）()]*[^\W\d_]{2})(?!\s*(?:[A-Z]+-[\w.-]+[\s,、]*)+[)）])[^（）()]{2,}[)）]\s*$")  # words in brackets at the end, in any language; an ID alone is none
INLINE_BOX = re.compile(r"\S\s*[-*]\s+\[ \]\s+(?P<text>\S.*)$")
RESET_OR_WAKE = re.compile(r"^\s*(?:[-*]\s+)?(?P<kind>RESET_AT|WAKE_AT):\s*(?P<at>\S+)\s+window=(?P<window>\S+)")
WAKE_LINE = re.compile(r"^\s*(?:[-*]\s+)?WAKE_AT:\s*(?P<at>\S+)\s+window=(?P<window>\S+)")
UNKNOWN_POLL_MIN = 30
CONSECUTIVE = 3
# KI-515: the words for "done" (from here to CLAIM_UNCHECKED) are a floor under the facts, for the two cases no fact settles: a conversation that cannot
# be read, and output shown as proof that no tool printed. They stop once, the model judges what it meant, and nothing is added to them: work that was
# changed and not checked is found by `unverified`, in every language.
DONE_CLAIM = (r"\b(?:all done|done|finished|completed|complete|RESULT:\s*PASS)\b|已完成|完成了|全部完成|做完了?|"
              r"大功告成|搞定了|都(?:已經?)?[修改]好了|(?:工作|任務|工單)完成(?=\s*(?:[，,。.!！;；\n]|\Z))")
NOT_BEFORE = re.compile(r"(?:\bnot(?:\s+yet)?|n't(?:\s+yet)?|\bnever|\bun|尚未|還沒有?|未|沒有?|不)\s*$", re.I)
# 4.0.0 B9a (P2-4): a claim word that only says part of the work, or leads on to the next step, is not a done claim
PART_BEFORE = re.compile(r"(?:\bhalf|\bpartly|\bpartially|\bmostly|\balmost|\bnearly|\bnot quite|差不多|快要?|接近|"
                         r"部分|一半)\s*$", re.I)
PART_AFTER = re.compile(r"^\s*(?:了?一半|一部分|部分|大半|[;；,，:：]\s*(?:next|then|now|after that|接下來|下一步|"
                        r"然後|再來)|[.。]\s*(?:next|then)\b)", re.I)
SENTENCE_END = re.compile(r"[.!?。！？\n]")
# 5.1.0 (KI-289): only "this work is finished now" is a claim. Words that are not the writer's own statement (quotes,
# inline code, a table header) are taken out first (own_words); these say the claim word is about a part, a plan, a
# condition, or names a thing.
QUOTED = re.compile(r"`[^`\n]+`|「[^「」\n]*」|『[^『』\n]*』|“[^“”\n]*”|\"[^\"\n]*\"")
QUOTE_LABEL = re.compile(r"(?:結果|結論|狀態|總結|進度|status|result|summary|state)\s*[:：]\s*$", re.I)
TABLE_RULE = re.compile(r"^\s*\|?\s*:?-{2,}:?\s*(?:\|\s*:?-{2,}:?\s*)*\|?\s*$")
CLAUSE_END = re.compile(r"[,，;；:：、()（）|]|\s[-–—]+\s|——")
CLAIM_BEFORE = re.compile(  # right before the word: only a part / still to do / named as a word
    r"(?:(?<!不)[只僅光]|(?:(?<![重主首次緊])要|(?<![員大社協機])會|必須|應該|需要|打算|準備|預計|可以|(?<![功性職智效技才可])能|將|希望)"
    r"(?:[先再去全都]|一起|儘快|盡快|一次|全部|[再先去]?把[^,，。]{1,20})*|亂說|宣稱|聲稱|謊稱|假裝|[記標寫算當]成|標為|(?<!總)算|"
    r"(?:沒有?|未|別|不要)[先能]?把[^,，。]{1,20}|"
    r"\b(?:only|be|will|can|a|the|an|must|should|may|could|would|please|getting?|definition of))\s*$", re.I)
CLAIM_CONDITION = re.compile(
    r"(?:^\s*|[我先再還在要就請])等(?![級同於])|直到|如果|倘若|^\s*若|要是|一旦|除非|假如|是否|有沒有|"
    r"\b(?:until|once|when|if|unless|whether|as soon as)\b", re.I)
CLAIM_AFTER = re.compile(  # the word names a thing or a moment: 做完的樣子, 做完兩個字, 做完之前, done means
    r"^\s*(?:[嗎呢]|了?的(?!(?:項目|工作|部分|事項|事情|內容|有)?(?:如下)?\s*(?:[:：]|$))|這?[兩二三幾]個字|一詞|字樣|"
    r"不(?:是|等於|算|代表)|(?:[之以]前|前(?![端台面半後一二三四五六七八九十兩幾\s\d]))|時(?![間程鐘區段刻])|"
    r"(?:if|once|when|means|criteria|unless)\b)", re.I)
CLAIM_LATER = re.compile(  # what happens once it is done: 做完再報, 做完會附, 全部做完後，跑比較輪
    r"^\s*(?:再(?![訓生製現])|會(?![議話員計場])|就(?![緒地業])|才|要(?![件點求素])|可以|即可|卻|"
    r"[之以]?後(?![端台續製備勤])(?!.*(?:已|了|通過)))")
PLAN_LEAD = re.compile(r"會(?![議話員計場])|就做|接下來|下一步|之後|明天|打算|計畫|預計")
PAST = re.compile(r"已經?\s*$")
# 5.1.0 (KI-326): five more ways a sentence with a claim word does not say "my work is finished now". Each is judged
# with the claim word in place, and says no more than it names: a relayed "done" is let go only when the writer also
# says it is not checked yet, and someone else's work only when the words say it is someone else.
CLAIM_DENIED = re.compile(  # 不能說已完成, 沒有一項是做完了的, nothing is finished, can't say it's complete
    r"(?:(?:不能|不敢|不可以?|無法|沒辦法|不該|不應該|不會|別|不要)\s*(?:就|先|直接)?\s*(?:說|講|稱|當|報|寫|標)\S{0,4}|"
    r"沒有(?:任何)?[一半][項個件步條樣]\S{0,6}|"
    r"\b(?:nothing|none|neither|nobody)\b(?! (?:left|else|more)\b)(?:(?!\b(?:and|but|so|now)\b)[^,;])*|"
    r"\b(?:(?:can|could|would|will|do|did|should)(?:n't| ?not)|can't|rather not|never|too early to|refuse to)\s+"
    r"(?:yet\s+)?(?:say|call|claim|consider|mark|report)\b[^,;]*)$", re.I)
CLAIM_TARGET = re.compile(  # 預計下午三點全部完成, 目標是本週內做完
    r"(?:預計|預定|預期|打算|爭取|力拚|目標[是為])(?!\S*(?:的|現在|已|了))\S{0,16}$|"
    r"\b(?:aim|plan|hope|need|want|expect|try)\w*\s+to\s+(?:have|get)\b[^,;]*$", re.I)
CLAIM_AMOUNT = re.compile(  # 完成了七成, 完成了 40%
    r"^\s*(?:大?約|將近|快|不到|差不多)?\s*(?:[一二三四五六七八九]成|(?!100(?:\.0*)?\s*[%％])\d{1,3}(?:\.\d+)?\s*[%％]|"
    r"百分之(?!百))")
CLAIM_SHARE = re.compile(r"(?<![\d.])(?!100(?:\.0*)?\s*%)\d{1,3}(?:\.\d+)?\s*%\s*$")  # 60% complete
CLAIM_REST_OPEN = re.compile(  # 第一步做完了，還有三步; step 1 is done; steps 2 to 4 are still open
    r"^\s*[，,;；]\s*(?:但是?|不過|可是|but\s+)?(?:(?:還有|還剩|剩下?|尚有|其餘|其他)[^，,。]{0,12}(?:[步項個件條題段批]|沒|未|待)|"
    r"(?:(?!\b(?:no|nothing|none)\b)[^,;])*\b(?:still (?:open|to do|to come|pending|missing|not)|remains?|to go|"
    r"(?:is|are) (?:left|not))\b)", re.I)
WHOLE = re.compile(r"全部|全都|都|\b(?:all|every\w*)\b", re.I)
CLAIM_OTHERS = re.compile(
    r"(?:(?:隔壁|別的?|其他|另外?一?)(?:組|人|團隊|工人|工作線)|\b(?:the other|another|a different) (?:team|group|worker|"
    r"session|person)|\bsomeone else)(?!'s|的|\S*(?:要|提|交代|指定|問)|\s+(?:asked|wanted|requested|needs?|for)\b)"
    r"(?:(?!\b(?:I|we)\b|我)[^,;])*$", re.I)
CLAIM_RELAYED = re.compile(r"(?:[^\s，,]\s*(?:說|表示|回報|報告)|\b(?:says?|said|reports?|reported|claims?|claimed)\b)"
                           r"(?!\s*[:：]\s*$)[^，,]*$", re.I)
CLAIM_UNCHECKED = re.compile(
    r"(?:還沒有?|尚未|未)(?:去|來|能)?(?:核對|驗收|驗證|確認|檢查|查|看)|(?:正在|在|要|來|會|再|先|開始)(?:去)?(?:核對|驗收|驗證|確認|檢查)|"
    r"\b(?:not|n't) (?:yet )?(?:been )?(?:checked|verified|confirmed|reviewed)|\b(?:checking|verifying|reviewing) (?:it|that|this|them)\b|"
    r"\bwill (?:check|verify|review)\b", re.I)


def own_words(text):
    """5.1.0 (KI-289): the message with what is not the writer's own statement blanked out (same length): inline code
    and quoted words (kept when they are the whole line or follow a label such as 狀態：/ Status:), and the header row
    of a table. A ``` block and the body of a table stay as they are."""
    lines = text.replace("**", "").replace("~~", "").replace("\u2019", "'").split("\n")
    for n, line in enumerate(lines):
        below = lines[n + 1] if n + 1 < len(lines) and "|" in line else ""
        if TABLE_RULE.match(below):
            lines[n] = ""
            continue

        def blank(hit):
            alone = not line[:hit.start()].strip(" \t-*#>") and not line[hit.end():].strip(" \t.。!！")
            return hit.group(0) if alone or QUOTE_LABEL.search(line[:hit.start()]) else "＿" * len(hit.group(0))

        for _ in range(4):  # quotes inside quotes
            line, old = QUOTED.sub(blank, line), line
            if line == old:
                break
        lines[n] = line
    return "\n".join(lines)


def other_meaning(text, hit, lead, clause, rest):
    """5.1.0 (KI-326): True when the sentence denies the claim, sets it as a target, gives an amount below the whole,
    names what is still open, tells of someone else's work, or relays a claim the writer says is not checked."""
    if CLAIM_DENIED.search(clause) or CLAIM_TARGET.search(clause) or CLAIM_AMOUNT.match(rest) or \
            CLAIM_SHARE.search(clause):
        return True
    if CLAIM_REST_OPEN.match(rest) and not WHOLE.search(clause + hit.group(0)):
        return True
    if CLAIM_OTHERS.search(clause):
        return True
    return CLAIM_RELAYED.search(clause) is not None and CLAIM_UNCHECKED.search(text[hit.end():hit.end() + 60]) is not None


def claims_now(text, hit):
    """5.1.0 (KI-289): False when the sentence around the claim word says a part, a plan or a condition, or uses the
    word to name a thing; the judgement is made in the word's own clause and sentence only."""
    starts = [m.end() for m in SENTENCE_END.finditer(text, 0, hit.start())]
    lead = text[starts[-1] if starts else 0:hit.start()]
    end = SENTENCE_END.search(text, hit.end())
    rest = text[hit.end():end.start() if end else len(text)]
    clause = lead[max([m.end() for m in CLAUSE_END.finditer(lead)], default=0):]
    past = hit.group(0).startswith("已") or PAST.search(clause) is not None
    if hit.group(0).lower() == "complete" and re.search(r"\bto\s+$", clause, re.I):  # "two steps to complete"
        return False
    if other_meaning(text, hit, lead, clause, rest):
        return False
    if CLAIM_BEFORE.search(clause) and not past or CLAIM_CONDITION.search(clause) or CLAIM_AFTER.match(rest):
        return False
    if past:
        return True
    if CLAIM_LATER.match(rest):
        return False
    # "... I will do it first, 做完用新會話問": a bare 做完 that opens the next step of a plan
    bare = hit.group(0) == "做完" and not clause.strip() and re.match(r"\s*\w(?![^,，、]*了)", rest) is not None
    return not (bare and PLAN_LEAD.search(lead))


def done_claim(message, pattern=None):
    """4.0.0 B7 (N13): the first done-claim word in the message that no "not" / 未 / 沒 comes right before, or None.
    4.0.0 B9a: a word in a question (its sentence ends with ? / ？) or one that says part of the work ("half done",
    完成一半, "completed; next ...") is not a claim either. 5.1.0 (KI-289): nor is one that is quoted, a plan, a
    condition or a name for something (own_words, claims_now)."""
    try:
        claim = re.compile(pattern or DONE_CLAIM, re.I)
    except re.error:
        claim = re.compile(DONE_CLAIM, re.I)
    text = own_words(message or "")
    for hit in claim.finditer(text):
        before, after = text[max(0, hit.start() - 12):hit.start()], text[hit.end():hit.end() + 24]
        if NOT_BEFORE.search(before[-8:]) or PART_BEFORE.search(before) or PART_AFTER.search(after):
            continue
        end = SENTENCE_END.search(text, hit.end())
        if end and end.group(0) in "?？":
            continue
        if claims_now(text, hit):
            return hit.group(0)
    return None


def transcript_facts(path, limit=8 << 20):
    """(start of this turn, text of every non-assistant entry) from a JSONL transcript the platform names (Claude
    Code: transcript_path), or (None, None) when there is none or it cannot be read. The turn starts at the last
    user entry that is a prompt, not a tool result. Only the last `limit` bytes are read."""
    if not isinstance(path, str) or not path.strip():
        return None, None
    try:
        with open(path, "rb") as handle:
            handle.seek(0, 2)
            size = handle.tell()
            handle.seek(max(0, size - limit))
            raw = handle.read().decode("utf-8", "replace")
    except OSError:
        return None, None
    start, texts = None, []

    def strings(value):
        if isinstance(value, str):
            yield value
        elif isinstance(value, dict):
            for item in value.values():
                yield from strings(item)
        elif isinstance(value, list):
            for item in value:
                yield from strings(item)

    for line in raw.splitlines():
        try:
            entry = json.loads(line)
        except ValueError:
            continue
        if not isinstance(entry, dict):
            continue
        message = entry.get("message") if isinstance(entry.get("message"), dict) else {}
        role = message.get("role") or entry.get("type") or entry.get("role")
        if role == "assistant":
            continue
        texts.extend(strings(entry))
        content = message.get("content")
        prompt = isinstance(content, str) or isinstance(content, list) and content and not any(
            isinstance(c, dict) and c.get("type") == "tool_result" for c in content)
        if role == "user" and prompt:
            start = rt.parse_iso(entry.get("timestamp")) or start
    return start, "\n".join(texts)


def evidence_record(path):
    """True when the file is an evidence record (evidence_record.py: command, exit_code, artifacts)."""
    if path.suffix.lower() != ".json":
        return False
    try:
        data = json.loads(path.read_text(encoding="utf-8-sig"))
    except (OSError, ValueError):
        return False
    return isinstance(data, dict) and all(k in data for k in ("command", "exit_code", "artifacts"))


def output_roots(base):
    """4.0.0 B9c: the folders a relative file name in a closing message is looked up from. Always base (the folder of
    director_work.json). The current folder only when it lies in the workspace: inside base, or, when the config sits
    in a DIRECTOR folder (the <repo>/DIRECTOR/ and <repo>/../DIRECTOR/ layouts setup_project_settings looks for),
    inside the folder that holds DIRECTOR. B9a looked in any current folder, so a fresh README.md in an unrelated
    folder (another checkout the hook or a test was started from) counted as this turn's output."""
    base = pathlib.Path(base).resolve()
    roots = [base]
    home = base.parent if os.path.normcase(base.name) == os.path.normcase("DIRECTOR") else base
    if home.parent == home:  # a config folder right at a drive or file-system root: base only
        home = base
    try:
        cwd = pathlib.Path.cwd().resolve()
    except OSError:
        return roots
    inside = os.path.normcase(str(cwd)) + os.sep
    if cwd != base and inside.startswith(os.path.normcase(str(home)).rstrip(os.sep) + os.sep):
        roots.append(cwd)
    return roots


def real_output(message, settings, base, now, transcript=None):
    """4.0.0 B9a (P2-4): [(kind, what)] of the real output a closing message shows. A ``` block (not a RESULT
    line) counts when one of its lines is in a tool result of the transcript, or when there is no transcript to
    check against. A file it names counts when it was written in this turn (at or after the turn start: the last
    prompt in the transcript, else now - output_fresh_s) or is an evidence record; a file that merely exists is not
    output."""
    gate = sibling("gate_check")
    start, seen = transcript_facts(transcript)
    if start is None:
        start = now - datetime.timedelta(seconds=float(settings["stop_gate"].get("output_fresh_s") or 3600))
    found, roots = [], output_roots(base)
    for block in gate.OUTPUT_FENCE.finditer(message or ""):
        body = block.group(1)
        if not body.strip() or re.search(r"^[ \t]*RESULT[ \t]*:", body, re.M):
            continue
        lines = [x.strip() for x in body.splitlines() if len(x.strip()) >= 4]
        if seen is None or any(x in seen for x in lines):
            found.append(("output_block", (lines or [body.strip()])[0][:60]))
    for word in sorted(set(gate.FILE_WORD.findall(message or ""))):
        name = pathlib.Path(word.strip(".").replace("\\", "/"))
        for path in [name] if name.is_absolute() else [root / name for root in roots]:
            try:
                fresh = path.is_file() and (datetime.datetime.fromtimestamp(path.stat().st_mtime, datetime.timezone.utc)
                                            >= start - datetime.timedelta(seconds=2) or evidence_record(path))
            except (OSError, ValueError, OverflowError):
                fresh = False
            if fresh:
                found.append(("file", word))
                break
    return found


def output_missing(message, settings, base, now=None, transcript=None):
    """4.0.0 B7 (N13): the done-claim word when the message claims done and shows no real output (real_output),
    else None."""
    gate = settings["stop_gate"]
    if gate.get("done_needs_output") is False:
        return None
    claim = done_claim(message, gate.get("done_claim"))
    if claim is None:
        return None
    now = now or rt.now_utc()
    return None if real_output(message, settings, base, now, transcript) else claim


# ---- 6.0.0 N13 from facts: was something of the work changed, and was anything run or looked at after that. Nothing here reads what a message means. ----
WRITERS = ("Edit", "Write", "MultiEdit", "NotebookEdit")
DOC_FILES = (".md", ".rst", ".txt")
PROGRAMS = (".py", ".sh", ".ps1", ".bat", ".cmd", ".js", ".ts")
COPIES = {"cp", "copy", "copy-item", "cpi", "mv", "move", "move-item", "mi"}
NO_LOOK = re.compile(r"^mcp__ccd_|send_message|start_session")  # tools of the host and of messages: nothing of the work is seen in them
BACKUP = re.compile(r"\.bak[\w-]*$")  # a copy made before a change
DOC_BIG = 500  # characters changed in a document before it counts as a piece of work of its own
LOOKING = {"ls", "dir", "cat", "head", "tail", "grep", "egrep", "rg", "find", "echo", "printf", "cd", "pwd", "wc", "sed", "awk", "sort", "uniq", "diff", "cmp", "stat", "file",
           "which", "type", "mkdir", "touch", "cp", "mv", "rm", "rmdir", "ln", "tee", "chmod", "sleep", "export", "set", "unset", "test", "[", "true", "false", "date", "cut",
           "tr", "xargs", "basename", "dirname", "realpath", "env", "read", "git", "gh", "pushd", "popd", "source", "local", "kill", "taskkill", "tasklist", "ps", "for", "while"}
NOT_TESTED = re.compile(r"^[\s>*_`-]*(?:沒測|未測|UNVERIFIED|NOT TESTED)[*_`]*\s*[:：]\s*(?P<why>\S.*?)[*_`\s]*$", re.I | re.M)
NO_REASON = re.compile(r"[-—–.。?？\s]*|無|沒有|待確認|待補|未定|x+|n/?a|none|tbd|todo", re.I)
SEEN_BYTES, MOST_BYTES = 8 << 20, 96 << 20
STOPS_TASK = ("TaskStop", "KillShell", "KillBash")
RUNS_AT_MOST = datetime.timedelta(hours=3)  # KI-638: a program whose end nobody saw for this long (the computer was off) is waited for no more; of 800 real ones 8 in 1000 took longer than 2.2 hours
SHOWS = re.compile(r"(?:^|[\s;&|(])(?:cat|head|tail|sed|awk|e?grep|rg|diff|cmp|nl|less|more|type|get-content|gc|select-string|git(?:\s+-\S+(?:\s+\S+)?)*\s+(?:diff|show))(?=\s)", re.I)  # shows what stands in a file


class Did:
    """One tool call: when it started and ended, what it was given, whether it failed, what came back."""

    def __init__(self, name, given, at, cwd):
        self.name, self.given, self.at, self.cwd, self.end, self.failed, self.text, self.image, self.later = name, given, at, cwd, None, False, "", False, None


def last_lines(path, least, most=MOST_BYTES):
    """The lines of the end of a conversation, back to where this turn began (at least LEAST bytes, never more than MOST); the requests some
    platforms keep in the same file are left out, so a file of many gigabytes costs a few megabytes."""
    out, rest, read, begun = [], b"", 0, False
    with open(path, "rb") as handle:
        at = handle.seek(0, 2)
        while at > 0 and read < most and not (begun and read >= least):
            step = min(4 << 20, at)
            at, read = at - step, read + step
            handle.seek(at)
            lines = (handle.read(step) + rest).split(b"\n")
            rest = lines[0]
            for line in reversed(lines[1:] if at else lines):
                if b'"api-request-blob"' not in line[:400] and (b'"role"' in line or b"<task-notification>" in line):
                    out.append(line.decode("utf-8", "replace"))
                    begun = begun or b'"tool_result"' not in line and re.search(rb'"role":\s*"user"', line) is not None
    return out[::-1]


def calls_of(path, limit=SEEN_BYTES):
    """([Did] in order, start of the turn, is the last entry an answer with no tool call), or None when the file is not a conversation of
    role / content messages (a platform with another form, no file)."""
    if not isinstance(path, (str, pathlib.Path)) or not str(path).strip():
        return None
    try:
        lines = last_lines(path, limit)
    except OSError:
        return None
    calls, known, start, ended = {}, False, None, False
    for line in lines:
        note = re.search(r"<tool-use-id>([^<]+)</tool-use-id>.*?<status>(\w+)</status>(.*)", line) if "<task-notification>" in line else None
        if note and note[1] in calls and calls[note[1]].later:
            stamp = re.search(r'"timestamp":\s*"([^"]+)"', line)
            did = calls[note[1]]
            did.later, did.end = None, rt.parse_iso(stamp[1]) if stamp else did.end
            did.failed = note[2] != "completed" or re.search(r"exit code (?!0\b)\d", note[3][:600]) is not None
        if '"role"' not in line:
            continue
        try:
            entry = json.loads(line)
        except ValueError:
            continue
        message = entry.get("message") if isinstance(entry, dict) else None
        if not isinstance(message, dict) or message.get("role") not in ("user", "assistant"):
            continue
        known, at, content = True, rt.parse_iso(entry.get("timestamp") or ""), message.get("content")
        parts = [c for c in content if isinstance(c, dict)] if isinstance(content, list) else []
        if message["role"] == "assistant":
            ended = not any(c.get("type") == "tool_use" for c in parts)
        elif not any(c.get("type") == "tool_result" for c in parts):
            start, ended = at or start, False
        for c in parts:
            if c.get("type") == "tool_use" and at is not None:
                given = c.get("input") if isinstance(c.get("input"), dict) else {}
                calls[c.get("id")] = Did(str(c.get("name")), given, at, entry.get("cwd"))
            elif c.get("type") == "tool_result" and c.get("tool_use_id") in calls:
                did, inner = calls[c["tool_use_id"]], c.get("content")
                blocks = [b for b in inner if isinstance(b, dict)] if isinstance(inner, list) else []
                did.end, did.failed, did.image = at or did.at, c.get("is_error") is True, any(b.get("type") == "image" for b in blocks)
                did.text = inner if isinstance(inner, str) else "\n".join(str(b.get("text") or "") for b in blocks)
                did.later = did.given.get("run_in_background") is True or None
                if did.name in STOPS_TASK and not did.failed:  # KI-638: no notice comes for a program that was stopped: it has ended, and said nothing
                    task = str(did.given.get("task_id") or did.given.get("shell_id") or "")
                    for one in calls.values():
                        if task and one.later and re.search(rf"(?<!\w){re.escape(task)}(?!\w)", one.text):
                            one.later, one.failed, one.end = None, True, did.end
    return (list(calls.values()), start, ended) if known else None


def temp_places():
    """The system's temporary folders, as real paths."""
    names = {tempfile.gettempdir(), "/tmp", "/var/tmp", *(os.environ[k] for k in ("TEMP", "TMP", "TMPDIR") if os.environ.get(k))}
    return {pathlib.Path(n).resolve() for n in names if os.path.isabs(n)}


class Work:
    """Which files are part of the work: any file but a DIRECTOR record (a program there is work), what a run prints, a document git does not hold (a note, a handover)
    and what stands in the system's temporary folder or a scratchpad. A file outside git, or one git ignores, counts like any other."""

    def __init__(self, settings, base, calls=()):
        self.guard, base = sibling("hook_guard"), pathlib.Path(base).resolve()
        self.home = base.parent if base.name.upper() == "DIRECTOR" else base
        self.own = {rt.at(base, settings["stop_gate"][k]).resolve() for k in ("todo_file", "wake_file") if settings["stop_gate"].get(k)}
        self.known, self.temp = {}, temp_places()
        # a project that has git keeps its documents there; in one that has none, a document of the project's folder is work
        self.has_git = any((t / ".git").exists() for t in {self.top(pathlib.Path(c) / "x") for c in {c.cwd for c in calls if isinstance(c.cwd, str)}} if t)

    def top(self, path):
        return next((p for p in path.parents if (p / ".git").exists()), self.home if self.home in path.parents else None)

    def git(self, top, *args):
        try:
            out = subprocess.run(["git", "--no-optional-locks", "-c", "core.quotepath=off", "-C", str(top), *args], capture_output=True, timeout=15, stdin=subprocess.DEVNULL)
        except (OSError, subprocess.SubprocessError):
            return None
        return out.stdout.decode("utf-8", "replace") if out.returncode in (0, 1) else None

    def changed(self, top):
        """What git says is changed in TOP. The hook asks once: its own checks change nothing git would tell differently for the work."""
        kept, key = ASKED.get("changed", {}), os.path.normcase(str(top))
        if key not in kept:
            said = self.git(top, "status", "--porcelain", "-z", "--untracked-files=all")
            if said is None:  # no answer is not kept
                return None
            kept[key] = said
        return kept[key]

    def has(self, path):
        path = pathlib.Path(path)
        if path not in self.known:
            top = self.top(path)
            parts = [p.lower() for p in (path.relative_to(top) if top else path).parts]
            git, name, folders = top is not None and (top / ".git").exists(), path.name.lower(), [p.lower() for p in path.parts[:-1]]
            record = "director" in (parts[:-1] if git and top.name.lower() != "director" else folders) and not name.endswith(PROGRAMS)
            out = not parts or record or {".git", ".dw_state"} & set(parts[:-1]) or path in self.own or name.endswith(self.guard.RUN_OUTPUT) or BACKUP.search(name)
            if not out:
                doc = name.endswith(DOC_FILES)
                listed = (self.git(top, *(("ls-files",) if doc else ("check-ignore",)), "--", str(path)) or "").strip() if git else ""
                if doc:
                    out = not listed if git else top is None or self.has_git
                else:  # a file git ignores, or outside git, is work too, unless it is a draft; a checkout made inside a temporary folder is a checkout
                    held = [p.lower() for p in top.parts] if git and not listed else []
                    out = "scratchpad" in folders and "scratchpad" not in held[:-1] or any(t in path.parents and not (held and t in top.parents) for t in self.temp)
            self.known[path] = not out
        return self.known[path]

    def place(self, word, folder):
        """arg_path, with the way Git Bash writes a drive (one letter as the first folder)."""
        return self.guard.arg_path(re.sub(r"^/(?:cygdrive/)?([A-Za-z])(?=/|$)", r"\1:/", word) if os.name == "nt" else word, folder)

    def folders(self, did, commands):
        """The folders the relative names of a call can stand in: each one its line goes to, the last first, then where it began."""
        out = [did.cwd or os.getcwd()]
        for name, rest in commands:
            words = [w for w in rest if not w.startswith("-")] if name.lower() in self.guard.CD_WORDS else []
            if len(words) == 1:
                out += [f for w in dict.fromkeys((*(getattr(words[0], "alts", ()) or ()), words[0])) if os.path.isdir(f := self.place(w, out[-1]))][:1]
        return list(dict.fromkeys(reversed(out)))

    def paths(self, words, folders):
        """Where each written word is: in the first of the folders that has it, else in the first of them."""
        found = [[pathlib.Path(self.place(w, f)) for f in folders] for w in words if isinstance(w, str) and not re.search(r"[*?$]|^/dev/", w)]
        kept = [p for p in dict.fromkeys(next((p for p in some if p.exists()), some[0]) for some in found) if self.has(p)]
        return [p for p in kept if not any(p in other.parents for other in kept)]  # cp a.py folder/: the file, not its folder

    def files(self, did):
        """(files of the work this call wrote, commands in it that run something, where its line went, the files written by a command something
        was run after) of one call."""
        call = {"tool_name": did.name, "tool_input": did.given, "cwd": did.cwd}
        command, runs, folders, before, new = did.given.get("command"), 0, [did.cwd or os.getcwd()], [], set()
        if did.name in ("Bash", "PowerShell", "Monitor") and isinstance(command, str):
            shell = "powershell" if did.name == "PowerShell" else "bash"
            try:
                commands = list(self.guard.simple_commands(self.guard.strip_heredocs(command) if shell == "bash" else command, shell))
                writes = [self.guard.writes_file(n, r) for n, r in commands]
                ran = [n.lower() not in LOOKING and not re.match(r"[a-z]+-[a-z]+$", n.lower()) and not w for (n, _), w in zip(commands, writes)]
                runs, folders = sum(ran), self.folders(did, commands)
                new = {w for n, r in commands if n.lower() in self.guard.MAKE_DIRS for w in self.guard.made_words(n, r)}
                before = self.paths([w for k, (n, r) in enumerate(commands) if writes[k] and any(ran[k:]) for w in self.guard.written_words(n, r, did.cwd)], folders)
            except Exception:  # noqa: BLE001 - a line nobody can read did run something
                runs = runs or 1
        elif did.name not in WRITERS:
            return [], 0, folders, []
        try:
            words = self.guard.call_facts(call, list(WRITERS))[1]
            paths = self.paths([w for w in words if w not in new], folders)  # an empty folder is no work
        except Exception:  # noqa: BLE001
            paths = []
        return paths, runs, folders, before

    def copied(self, did, files):
        """Did this call only copy or move FILES here, their text as it was?"""
        command, shell = did.given.get("command"), "powershell" if did.name == "PowerShell" else "bash"
        if not isinstance(command, str):
            return False
        commands = list(self.guard.simple_commands(self.guard.strip_heredocs(command) if shell == "bash" else command, shell))
        words = [w for n, r in commands if n.lower() in COPIES for w in self.guard.written_words(n, r, did.cwd)]
        return bool(files) and set(files) <= set(self.paths(words, self.folders(did, commands)))

    def seen_before(self, calls, name):
        """Was the file of this NAME run or opened after it was last written, in CALLS (what came before it was copied)?"""
        for did in reversed(calls):
            if did.failed or did.end is None or name.lower() not in json.dumps(did.given, ensure_ascii=False).lower():
                continue
            if did.name == "Read" or did.name in ("Bash", "PowerShell") and self.files(did)[1]:
                return True
            if did.name in WRITERS or not self.copied(did, [p for p in self.files(did)[0] if p.name == name]) and any(
                    str(w).replace("\\", "/").lower().endswith(name.lower()) for w in self.guard.call_facts({"tool_name": did.name, "tool_input": did.given, "cwd": did.cwd}, list(WRITERS))[1]):
                return False
        return False

    def small(self, did, path):
        """Too small to be a piece of work: a document changed a little, or only Chinese words changed (no code can change by that)."""
        if did.name not in ("Edit", "MultiEdit"):
            return False
        edits = did.given.get("edits") if isinstance(did.given.get("edits"), list) else [did.given]
        size = 0
        for one in edits:
            old, new = str(one.get("old_string") or ""), str(one.get("new_string") or "")
            head = len(os.path.commonprefix([old, new]))
            tail = len(os.path.commonprefix([old[head:][::-1], new[head:][::-1]]))
            gone, come = old[head:len(old) - tail], new[head:len(new) - tail]
            size += max(len(gone), len(come))
            if not path.name.lower().endswith(DOC_FILES) and not re.fullmatch(r"[\u3400-\u9fff，。、；：！？]*", gone + come):
                return False
        return size < DOC_BIG

    def changed_since(self, did, folders):
        """Files of the work git sees as changed whose time lies inside this call: what a program it ran wrote without saying so. What a program
        wrote outside git is not seen; that it ran is all that is known."""
        first, last, out, rows = did.at.timestamp() - 0.5, (did.end or did.at).timestamp() + 0.5, [], []
        for top in dict.fromkeys(self.top(pathlib.Path(f) / "x") for f in folders):
            text = self.changed(top) if top and (top / ".git").exists() else None
            rows += [top / row[3:] for row in (text or "").split("\0") if len(row) > 3]
        for path in rows:
            try:
                if path.is_file() and first <= path.stat().st_mtime <= last and not path.name.lower().endswith(DOC_FILES) and self.has(path.resolve()):
                    out.append(path.resolve())
            except (OSError, ValueError):
                pass
        return out


def last_change(calls, work, now=None):
    """(the call, the files, None) of the last change of the work nothing was run or looked at after, or (None, [], None). From the end back, so a
    long conversation costs what its last piece of work costs. KI-638: a program started in the background after the change that has not ended may be the check
    under way: it is the third part until it ends, then it is judged like any other. One started before the change is none, nor one whose end the platform does not tell (end_unknown)."""
    looked, waits, oldest = [], None, (now or rt.now_utc()) - RUNS_AT_MOST
    for at in range(len(calls) - 1, -1, -1):
        did = calls[at]
        if did.end is None or did.failed and did.name in WRITERS:
            continue
        files, runs, folders, before = work.files(did)
        files = [f for f in files if not work.small(did, f)]
        if did.given.get("run_in_background") is True and did.later:
            if runs and not files and not did.failed and did.at >= oldest and did.given.get("end_unknown") is not True:
                waits = waits or did
            runs = 0  # still running: it has not said anything yet
        elif runs and not files and not did.failed:
            files = work.changed_since(did, folders)
            runs = 1 + (runs > 1) if files else runs
            if not files:
                return None, [], None
        if files and work.copied(did, files):  # a draft that was run or opened, now put in its place
            files = [f for f in files if not work.seen_before(calls[:at], f.name)]
        if files and before and not did.failed and not did.later and set(files) <= set(before):  # sed -i x.py, then python x.py, in one line
            files = [f for f in work.changed_since(did, folders) if f not in before]
            if not files:
                return None, [], None
        if files:
            if not did.failed and (runs > 1 or runs and "<<" in str(did.given.get("command")) and not re.search(r"(?:^|[\s;&|/])py(?:thon)?[\d.]*(?:\.exe)?\s[^\n|;&]*<<", str(did.given.get("command")))):
                return None, [], None  # wrote it, then ran it, in one line
            shown = [f for f in files if any(f.name in text for text in looked)]
            small = all(f.name.lower().endswith(DOC_FILES) for f in files) or did.name == "Edit" and len(str(did.given.get("new_string") or "")) < DOC_BIG
            return (None, [], None) if small and len(shown) == len(files) else (did, files, waits)
        if did.image and not did.failed or did.name.startswith("mcp__") and not NO_LOOK.search(did.name) and not did.failed:
            return None, [], None  # a picture, a page or an outside tool was looked at after the change
        if not did.failed and (did.name not in ("Bash", "PowerShell", "Glob") or SHOWS.search(str(did.given.get("command") or ""))):
            looked.append(json.dumps(did.given, ensure_ascii=False) + did.text[:20000])
    return None, [], None


def unverified(message, settings, base, transcript, now=None, under_way=None):
    """6.0.0 (N13): None when the conversation cannot be read; else {} or {"id", "files", "at"}: work of this conversation, or of an agent it
    started that has ended, changed with nothing run or looked at since, and this message does not say so or show it. KI-638: a change whose check may still
    run is not among them; the last one is added to the list UNDER_WAY, with that call as "runs", when it would have been one."""
    main = calls_of(transcript)
    if main is None:
        return None
    work, calls = Work(settings, base, main[0]), main[0]
    found = [last_change(calls, work, now)]
    agents = pathlib.Path(transcript).with_suffix("") / "subagents"
    since = (calls[0].at if calls else main[1] or rt.now_utc()).timestamp()
    newest = sorted((p for p in agents.glob("agent-*.jsonl") if p.stat().st_mtime >= since), key=lambda p: -p.stat().st_mtime)[:8] if agents.is_dir() else []
    for path in newest:
        theirs = calls_of(path, SEEN_BYTES // 4)
        did, files, runs = last_change(theirs[0], work, now) if theirs and theirs[2] else (None, [], None)
        since_then = last_change([did, *(c for c in calls if c.at > did.at)], work, now) if did else (None,)
        if did and since_then[0] is did:
            found.append((did, files, runs or since_then[2]))
    last = [max((f for f in found if f[0] and bool(f[2]) is waits), key=lambda f: f[0].at, default=None) for waits in (False, True)]
    if last[1] and under_way is not None and (fact := unshown(message, base, calls, *last[1][:2])):
        under_way.append({**fact, "runs": last[1][2]})
    return unshown(message, base, calls, *last[0][:2]) if last[0] else {}


def unshown(message, base, calls, did, files):
    """The change DID made to FILES as a fact of unverified(), or {} when MESSAGE says why nothing was run, or shows what came out."""
    said = NOT_TESTED.search(message or "")
    if said and not NO_REASON.fullmatch(said["why"]):
        return {}
    gate, names = sibling("gate_check"), {f.name for f in files}
    results = "\n".join(c.text for c in calls if c.at > did.at and c.name not in WRITERS)
    for block in gate.OUTPUT_FENCE.finditer(message or ""):
        if any(len(x.strip()) >= 4 and x.strip() in results for x in block.group(1).splitlines()):
            return {}
    for word in set(gate.FILE_WORD.findall(message or "")):
        name = pathlib.Path(word.strip(".").replace("\\", "/"))
        if name.name in names and name.suffix.lower() in DOC_FILES and len(names) == 1:
            return {}  # the document is the work, and the message says where it is
        for path in [name] if name.is_absolute() else [root / name for root in output_roots(base)]:
            try:
                if name.name not in names and path.is_file() and path.stat().st_mtime >= did.at.timestamp() - 2 and (evidence_record(path) or path.suffix.lower() not in CODE_FILES):
                    return {}
            except (OSError, ValueError):
                pass
    return {"id": f"{rt.iso(did.at)} {files[0].as_posix()}", "files": [f.name for f in files], "at": did.at}


def on_screen(text):
    """TEXT in one line, with what secret_mask.py finds in it taken out: before it is cut, so no half of a key is left (KI-638)."""
    return " ".join(sibling("secret_mask").mask(str(text or ""))[0].split())


def runs_line(fact):
    """KI-638: (which program and which change, the line for the user) of a change that is not stopped because its check may still run. Only what
    secret_mask.py leaves of the command, or the number of the job when that cannot be read."""
    runs, names = fact["runs"], "、".join(fact["files"][:3]) + (f" 等 {len(fact['files'])} 個檔案" if len(fact["files"]) > 3 else "")
    try:
        name = on_screen(runs.given.get("command"))
    except Exception:  # noqa: BLE001 - a command nobody could look through is not shown
        name = ""
    if not name:
        job = re.search(r"\bID:\s*([\w-]+)", runs.text)
        name = f"工作 {job[1]}" if job else "工作"
    return (hashlib.sha256(f"{rt.iso(runs.at)} {runs.given.get('command')} {fact['id']}".encode("utf-8", "replace")).hexdigest()[:12],
            f"背景的 {name[:60]}{'…' if len(name) > 60 else ''} 還在跑，{names} 的修改還沒驗證完")


FENCED = re.compile(r"^[ \t]*(`{3,})[ \t]*([\w+#.-]*)[^\n`]*\n(.*?)^[ \t]*\1", re.M | re.S)
SOURCE_TAGS = frozenset("py python js javascript ts typescript tsx jsx html css scss sql c cpp h cs csharp java go rust rs ruby rb php vue svg mermaid markdown md".split())
TO_RUN = frozenset("git gh npm npx pnpm yarn node python python3 py pip docker cargo go dotnet make cd ls cat cp mv rm mkdir curl bash sh pwsh powershell claude codex".split())
FROM_WHERE = re.compile(r"^[\s>*_`-]*(?:出處|來源|SOURCE)[*_`]*\s*[:：]\s*(?P<why>\S.*?)[*_`\s]*$", re.I | re.M)
LISTED_ONLY = re.compile(r"\s*(?:ls|dir|find|stat|get-childitem|gci|git\s+(?:status|add|ls-files))\b[^|;&\n]*", re.I)
ALL_BYTES = 512 << 20


def in_record(path, texts, names, most=ALL_BYTES):
    """(did one of TEXTS come from anybody but the assistant, the NAMES of files a call was given or the user named, is a part of the record gone). The
    whole file, a line at a time; only a line that holds one of them is parsed."""
    forms = lambda x: {json.dumps(x, ensure_ascii=plain)[1:-1].encode("utf-8") for plain in (True, False)}  # noqa: E731
    texts, names = [(t, forms(t)) for t in texts], [(n, forms(n)) for n in names]
    size, used, held = os.path.getsize(path), set(), False
    cut = size > most

    def strings(value):
        for item in value.values() if isinstance(value, dict) else value if isinstance(value, list) else ():
            yield from strings(item)
        if isinstance(value, str):
            yield value
    with open(path, "rb") as handle:
        handle.seek(max(0, size - most))
        for raw in handle:
            if b'"api-request-blob"' in raw[:400]:
                continue
            held = held or b'"tool_result"' in raw
            if not held and (b'"compact_boundary"' in raw or re.search(rb'"isCompactSummary":\s*true', raw)):
                cut = True  # what came before is not in this file
            said, near = ([x for x, how in rows if any(f in raw for f in how)] for rows in (texts, names))
            if not said and not near:
                continue
            try:
                entry = json.loads(raw)
            except ValueError:
                continue
            message = entry.get("message") if isinstance(entry, dict) and isinstance(entry.get("message"), dict) else {}
            if not isinstance(entry, dict):
                continue
            parts = [c for c in message.get("content") if isinstance(c, dict)] if isinstance(message.get("content"), list) else []
            if (message.get("role") or entry.get("type") or entry.get("role")) == "assistant":
                for c in parts:
                    given = c.get("input") if c.get("type") == "tool_use" and c.get("name") != "Glob" and isinstance(c.get("input"), dict) else {}
                    if not LISTED_ONLY.fullmatch(str(given.get("command") or "")):
                        used.update(n for n in near if any(n in x for x in strings(given)))
                continue
            whole = "\n".join(strings(entry))
            if any(t in whole for t in said):
                return True, used, cut
            answered = any(c.get("type") == "tool_result" for c in parts)
            used.update(n for n in near if n in whole and not answered or re.search(re.escape(n) + r"[:-]\d+[:-]", whole))  # the user, or a search that shows its lines
    return False, used, cut


def shown_from_nowhere(message, settings, base, transcript):
    """6.0.0 (N13): {} or {"id", "why"} of a message that shows as proof what this conversation never saw. {"cut": True}: not found, and a part of the
    record is gone, so nobody can tell. One proof that is real is enough. Source code and commands in a ``` block are no output.
    KI-485, the same in every language: a ``` block with a line in the form a test program prints its result in (evidence_record.result_line) that
    came back from no tool (nor from the user) is stopped for once. Any other block is only asked about ("remind": True): a summary by hand, a
    form or an example is nothing wrong. The words for "done" (Chinese, English) still stop as before: the floor under the facts."""
    if any(m and not NO_REASON.fullmatch(m["why"]) for m in (NOT_TESTED.search(message), FROM_WHERE.search(message))):
        return {}
    claim = done_claim(message, settings["stop_gate"].get("done_claim")) is not None
    blocks = []
    for block in FENCED.finditer(message):
        lines = [x.strip() for x in block[3].splitlines() if len(x.strip()) >= 4]
        if lines and block[2].lower() not in SOURCE_TAGS and not re.search(r"^[ \t]*RESULT[ \t]*:", block[3], re.M) and not all(x[0] == "#" or x.split()[0] in TO_RUN for x in lines):
            blocks.append(lines)
    result = sibling("evidence_record").result_line
    forms = [part for lines in blocks for part in map(result, lines) if part]
    form = next((f for f in forms if "exit" not in f.lower()), forms[0] if forms else None)
    named = sorted(set(sibling("gate_check").FILE_WORD.findall(FENCED.sub("", message)))) if claim or blocks else []
    if not blocks and not named:
        return {}
    calls, start, _ = calls_of(transcript)
    if form and "exit" in form.lower() and any(c.name in ("Bash", "PowerShell") and (start is None or c.at >= start) for c in calls):
        form = None  # the platform does not print the exit code of a run that went well: one written by hand behind a run is no made-up result
    if not (claim or form or any(start is None or c.at >= start for c in calls)):
        return {}  # nothing was run or changed in this turn: talk
    now, files, size = rt.now_utc().timestamp(), {}, os.path.getsize(transcript)
    turn = (start or (calls[0].at if calls else rt.now_utc())).timestamp() - 2
    for word in named:
        name = pathlib.Path(word.strip(".").replace("\\", "/"))
        for path in [name] if name.is_absolute() else [root / name for root in output_roots(base)]:
            try:
                if not path.is_file():
                    continue
                wrote = path.stat().st_mtime
                if form and not claim:  # the result itself stands in the file the message names, or the file proves nothing about it
                    if path.stat().st_size <= MOST_BYTES and form in path.read_text(encoding="utf-8", errors="replace"):
                        return {}
                    continue
                if wrote >= turn or evidence_record(path) or any(c.at.timestamp() - 2 <= wrote <= (now if c.later or c.end is None else c.end.timestamp()) + 2 for c in calls):
                    return {}
                files[name.name] = word
                if size > SEEN_BYTES and calls and began(transcript) <= wrote < calls[0].at.timestamp():
                    return {}  # written while this conversation ran, before the part whose calls are known
            except (OSError, ValueError, OverflowError):
                pass
    if not blocks and not files:
        return {}
    texts = {x for lines in blocks for line in lines for x in (line, *(p.strip() for p in re.split(r"…|\.{3,}|⋯", line) if len(p.strip()) >= 8 and p.strip() != line))} | ({form} if form and len(form) >= 4 else set())
    seen, used, cut = in_record(transcript, texts, files, ALL_BYTES if claim or form else MOST_BYTES)
    if seen or used:
        return {}
    if cut:
        return {"cut": True}
    if blocks and (form or not claim):
        words = form or " ⏎ ".join(blocks[0][:4])
        text = sibling("hints").ask("回覆裡貼的這段不是這個對話裡任何工具跑出來的：", words, "這段是哪個指令跑出來的？", "沒跑就去跑一次再貼；是手寫的、別處抄的，就在旁邊寫明",
                                    "用「出處：…」寫一行也可以；都不是就照原樣再停一次，會放行" if form else "給使用者照著做的指令或範例不用改")
        return {"id": hashlib.sha256(words.encode("utf-8")).hexdigest()[:16], "why": "N13: " + text, "text": text, "remind": not form}
    what = f"貼的輸出「{blocks[0][0][:60]}」不是這個對話裡任何工具跑出來的" if blocks else f"拿來當證明的 {'、'.join(list(files.values())[:3])} 是舊檔，這個對話沒有讀過也沒有寫過"
    return {"id": hashlib.sha256(what.encode("utf-8")).hexdigest()[:16], "why": f"N13: {what}。你自己判斷：是拿它證明做完了，就真的跑一次再貼，或寫一行「出處：從哪裡來的」「沒測：原因」；"
            "不是，就照原樣再停一次，會放行"}


def began(path):
    """When a conversation began (seconds), or infinity."""
    with open(path, "rb") as handle:
        found = re.search(rb'"timestamp":\s*"([^"]+)"', handle.read(1 << 16))
    at = rt.parse_iso(found[1].decode("ascii", "replace")) if found else None
    return at.timestamp() if at else float("inf")


CODE_FILES = (".py", ".js", ".ts", ".tsx", ".jsx", ".cs", ".c", ".cpp", ".h", ".java", ".go", ".rs", ".rb", ".php", ".html", ".css", ".sh", ".ps1", ".sql", *DOC_FILES)


def waiting_state(text, now):
    """5.1.0 (KI-288): "waiting" for an item handed to a worker or a background job whose CHECK_BY is still ahead,
    "due" once it has passed, None when the item does not say so (no CHECK_BY, an unreadable one, or nothing that can be pointed at: POINTED)."""
    hit = WAITING.search(text)
    stamp = rt.parse_iso(hit["at"], local=True) if hit else None
    if stamp is None or not POINTED.search(hit["who"]):
        return None
    return "waiting" if stamp > now else "due"


def item_time(text):
    """5.1.0 (KI-291, KI-292): the UNBLOCK_AT / CHECK_BY time of an item (no zone = local), or None."""
    mark = TIME_MARK.search(text)
    return rt.parse_iso(re.sub(r"(:\d\d[+-]\d\d)(\d\d)$", r"\1:\2", mark["at"]), local=True) if mark else None


def item_state(text, state, now):
    """The state of an unfinished item with its marks read in: a passed CHECK_BY makes a waiting item open again, a
    passed UNBLOCK_AT a blocked one (5.1.0, KI-292)."""
    waits = waiting_state(text, now)
    if waits is not None:
        return {"waiting": "waiting", "due": "open"}[waits]
    at = item_time(text) if state == "blocked" else None
    if at is not None:
        return "open" if at <= now else state
    return state


def inline_boxes(text, heading):
    """5.1.0 (KI-292): ["line <n>: <item>"] of every `- [ ]` in the middle of a line of the todo section (inline code,
    ``` blocks and comments left out): the reader takes one item per line, so nobody sees that one."""
    blank = lambda hit: re.sub(r"[^\n]", " ", hit.group(0))
    text = re.sub(r"<!--.*?(?:-->|\Z)|^[ \t]*```.*?(?:^[ \t]*```|\Z)", blank, text, flags=re.S | re.M)
    inside, out = False, []
    for n, line in enumerate(text.splitlines(), 1):
        if line.startswith("#"):
            inside = heading.lower() in line.lower()
            continue
        line = re.sub(r"`[^`]*`", blank, line)
        hit = INLINE_BOX.search(line) if inside else None
        if hit:
            out.append(f"line {n}: {hit['text'].strip()}")
    return out


def item_reminders(items, gate, now, todo_text):
    """5.1.0 (KI-292): (REMIND lines, notes) about how the items are written; one merged line per kind, none blocks."""
    remind, notes = [], []
    passed = [t for t, s in items if s == "open" and (item_time(t) or now) < now]
    if passed:
        remind.append(f"TIME: {len(passed)} 個項目等的時間到了，去看一次：能做就做，還要等就改寫新的時間：{short_list(passed)}")
    bare = [] if gate.get("todo_json") else [t for t, s in items if s == "cancelled" and not REASON_BEHIND.search(t)]
    if bare:
        remind.append(f"TODO: {len(bare)} 個取消的項目看不出原因：{short_list(bare)}。為什麼不做？寫在同一行最後的括號裡（什麼語言都可以）")
    inline = inline_boxes(todo_text, gate.get("todo_heading") or "TODO")
    if inline:
        remind.append(f"TODO_INLINE: `- [ ]` in the middle of a line is not read as an item; give each its own line: "
                      f"{short_list(inline)}")
    timeless = [t for t, s in items if s == "blocked" and item_time(t) is None]
    if timeless:
        notes.append(f"~ NOTE {len(timeless)} blocked item(s) with no UNBLOCK_AT (they stay blocked until someone "
                     f"changes them; `UNBLOCK_AT: <ISO time>` says when to look again): {short_list(timeless)}")
    return remind, notes


def words_in(path):
    """6.1.0 (KI-624): the text of PATH. One byte that is no UTF-8 is a mark in its line, not a file nobody can read: it took the whole closing check
    with it. A file in another encoding (UTF-16) is an OSError, like one that cannot be opened."""
    text = path.read_bytes().decode("utf-8-sig", errors="replace")
    if "\0" in text:
        raise OSError("not UTF-8 text, save it as UTF-8")
    return text.replace("\r\n", "\n").replace("\r", "\n")


def bad_lines(path):
    """[line number] of PATH that hold bytes which are no UTF-8; [] when there are none or it cannot be read."""
    out = []
    with contextlib.suppress(OSError):
        for n, line in enumerate(path.read_bytes().splitlines(), 1):
            try:
                line.decode("utf-8")
            except UnicodeDecodeError:
                out.append(n)
    return out


def tried(notes, what, look, instead):
    """6.1.0 (KI-624): LOOK(), or INSTEAD with a line in NOTES that says WHAT was not checked: one part that fails takes no other part with it."""
    try:
        return look()
    except Exception as error:  # noqa: BLE001 - said, and the other parts still decide
        notes.append(f"~ NOT_CHECKED {what}沒有查（{type(error).__name__}: {str(error)[:120]}）；其他的照查")
        return instead


def todo_items(settings, base, now=None):
    """(items, why): items [(text, state)] with state open / blocked / waiting / done / cancelled, or (None, why) when unreadable."""
    now = now or rt.now_utc()
    gate = settings["stop_gate"]
    if gate.get("todo_json"):
        path = rt.at(base, gate["todo_json"])
        try:
            data = json.loads(path.read_text(encoding="utf-8-sig"))
        except (OSError, ValueError) as error:
            return None, f"todo_json {path.name}: " + ("no such file yet (FileNotFoundError)" if isinstance(error, FileNotFoundError) else type(error).__name__)
        if isinstance(data, dict):
            data = data.get("todos", data.get("tasks"))
        if not isinstance(data, list):
            return None, f"todo_json {path.name}: no list of tasks"
        items = []
        for item in data:
            if not isinstance(item, dict):
                continue
            text = next((item[k] for k in ("content", "subject", "title", "description") if isinstance(item.get(k), str)), "?")
            status = str(item.get("status", "pending")).lower()
            state = "done" if status in ("completed", "done", "deleted") else \
                "cancelled" if status in ("cancelled", "canceled") else \
                "blocked" if status == "blocked" or item.get("blocked") or item.get("blockedBy") else "open"
            items.append((text, state if state in ("done", "cancelled") else item_state(text, state, now)))
        return items, None
    path = rt.at(base, gate["todo_file"])
    try:
        text = words_in(path)
    except OSError as error:
        return None, f"todo_file {path.name}: " + ("no such file yet (FileNotFoundError)" if isinstance(error, FileNotFoundError) else f"{type(error).__name__}: {error}" if not error.errno else type(error).__name__)
    heading, inside, items, seen = gate["todo_heading"], False, [], False
    for line in text.splitlines():
        if line.startswith("#"):
            inside = heading.lower() in line.lower()
            seen = seen or inside
            continue
        hit = CHECKBOX.match(line) if inside else None
        if hit and (hit["mark"], hit["text"]) != (" ", TEMPLATE_ITEM):  # one word filled in, or ticked, makes it an item
            body = hit["text"]
            state = {"-": "cancelled"}.get(hit["mark"]) or "done" if hit["mark"] in "xX-" else \
                item_state(body, "blocked" if is_blocked(body, base) else "open", now)
            items.append((body, state))
    if not seen:
        return None, f"todo_file {path.name}: no `{heading}` heading"
    return items, None


def wake_windows(settings, base, now):
    """{window: wake time} of the future WAKE_AT lines in the wake file (an unreadable file gives {})."""
    path = rt.at(base, settings["stop_gate"]["wake_file"])
    try:
        text = words_in(path)
    except OSError:
        return {}
    out = {}
    for line in text.splitlines():
        hit = WAKE_LINE.match(line)
        stamp = rt.parse_iso(hit["at"]) if hit else None
        if stamp is not None and stamp > now:
            out[hit["window"]] = stamp
    return out


def last_reset(settings, base, window, now):
    """5.1.0 (KI-290): the latest RESET_AT of the window in the wake file (else the latest WAKE_AT that is not a 30-minute
    poll) when it has passed; None when there is none, it cannot be read or it is still ahead."""
    try:
        text = words_in(rt.at(base, settings["stop_gate"]["wake_file"]))
    except OSError:
        return None
    found = {"RESET_AT": [], "WAKE_AT": []}
    for line in text.splitlines():
        hit = RESET_OR_WAKE.match(line)
        if hit is None or "poll=" in line:
            continue
        stamp = rt.parse_iso(hit["at"])
        if stamp is not None and hit["window"] == window:
            found[hit["kind"]].append(stamp)
    last = max(found["RESET_AT"] or found["WAKE_AT"], default=None)
    return last if last is not None and last <= now else None


def both(stamp):
    """5.1.0 (KI-291): a time for people: UTC, then the same moment in this computer's time."""
    return f"{rt.iso(stamp)} (local {sibling('reset_time').local_iso(stamp)})"


def next_resets(settings, base, now):
    """5.1.0 (KI-291): {window: the recorded reset still ahead}, from the RESET_AT lines of the wake file."""
    try:
        text = words_in(rt.at(base, settings["stop_gate"]["wake_file"]))
    except OSError:
        return {}
    hits = [m for m in map(RESET_OR_WAKE.match, text.splitlines()) if m and m["kind"] == "RESET_AT"]
    stamps = [(m["window"], rt.parse_iso(m["at"])) for m in hits]
    return {window: at for window, at in stamps if at is not None and at > now}


def early_items(items, resets):
    """5.1.0 (KI-291): {window: [item text]} of unfinished items whose time has a recorded reset's UTC digits and another offset (10:00Z written as
    10:00+08:00), so they are due before it. 6.1.0: what an item waits for is not guessed from its words."""
    out = {}
    for text, state in items:
        stamp = item_time(text) if state in ("open", "blocked", "waiting") else None
        if stamp is None or not stamp.utcoffset():
            continue
        digits = stamp.replace(tzinfo=datetime.timezone.utc)
        for window, reset in sorted(resets.items(), key=lambda pair: pair[1]):
            if stamp < reset and datetime.timedelta(0) <= digits - reset <= datetime.timedelta(hours=2):
                out.setdefault(window, []).append(text)
                break
    return out


def short_list(texts, most=3):
    """Item texts for one merged line: each cut to 60 characters, at most MOST of them, then a count."""
    more = f" (+{len(texts) - most} more)" if len(texts) > most else ""
    return "; ".join(t if len(t) <= 60 else t[:59] + "…" for t in texts[:most]) + more


def inferred_week(settings, base, now):
    """5.1.0 (KI-290): (last weekly reset, the next one worked out as last + 7 days, or more weeks on), or None. A
    worked-out time, never the platform's: every line that shows it says so."""
    last = last_reset(settings, base, "week", now)
    if last is None:
        return None
    week = datetime.timedelta(days=7)
    return last, last + week * ((now - last) // week + 1)


def needed_windows(settings, base):
    """5.0.0 (KI-046): (the windows N17 asks a WAKE_AT for, or None for "any one window", note or None).
    runtime.stop_gate.wake_windows "auto" (the default) takes the windows the usage record reports."""
    wanted = settings["stop_gate"].get("wake_windows", "auto")
    if wanted != "auto":
        return ([wanted] if isinstance(wanted, str) else list(wanted or [])), None
    data, why = sibling("usage_line").load_source(settings, base)
    reported, _ = sibling("reset_time").reported_windows(data if isinstance(data, dict) else {},
                                                         settings["usage"]["fields"])
    if reported:
        return reported, None
    why = why or "no 5h or week field"
    return None, (f"~ WARN WAKE_WINDOWS_UNKNOWN the usage record reports no quota window ({why}); any one future "
                  "WAKE_AT counts")


def usage_stop(settings, base, now=None):
    """(at or over the stop line, percent or None). 4.0.0 B8c: the source is usage_line.load_source (the current
    account's file when runtime.usage.accounts is set)."""
    line = sibling("usage_line")
    data, _ = line.load_source(settings, base)
    result = line.evaluate(data, settings, now)
    line.note_stop(data, result, settings, base, now)
    return result["state"] in ("STOP", "OVER_EXEMPT"), result["pct"]


def overdue_lines(settings, base, now):
    log = settings["stop_gate"].get("dispatch_log")
    if not log:
        return []
    try:
        text = words_in(rt.at(base, log))
    except FileNotFoundError:
        return []
    return [f"OVERDUE {wo} ack_by={rt.iso(at)}" for wo, at in sibling("dispatch_check").overdue(text, now, rt.at(base, settings["stop_gate"]["state_dir"]))]


PO_WORD = r"(?:(?<![A-Za-z0-9_])PO(?![A-Za-z0-9_]|-\d)|(?i:product owner)|產品負責人)"
PO_PAUSE = re.compile("|".join((  # 5.1.0 (KI-293): why the work stopped, not what to do next
    PO_WORD + r"[ \t]*(?:指示|要求|決定|交代|吩咐|說)的[ \t]*(?:暫停|停止|停工|收尾)(?!條件|規則|標準|使用|支援)",
    r"(?:(?:依照?|照|按照?|根據|遵照)[ \t]*)?" + PO_WORD + r"[ \t]*的?[ \t]*(?:指示|要求|決定)[ \t]*(?:暫停|停止|停工|收尾)(?:中|了)?"
    r"(?=[ \t]*(?:$|[。；;）)」』]|[，,、][ \t]*(?:等|沒有|目前|待)))",
    r"\b(?i:paused|stopped|on hold)[ \t]+(?i:by|per|at)[ \t]+(?:(?i:the)[ \t]+)?" + PO_WORD +
    r"(?i:'s[ \t]+(?:order|request|instruction|decision))?(?=[ \t]*(?:$|[.;)]))")))
RELAY_LEAD = re.compile(  # another session and a word for saying, right before its quoted words
    r"(?:總監|總管|協調者|會話|工作線|\b(?:session|worker|director|coordinator)\b)[^\n。；;「『“\"]{0,30}?"
    r"(?:說|回報|回覆|表示|寫道?|轉述|來訊|通知|\b(?:said|says|reported|wrote|replied|relayed)\b)[ \t]*[:：,，]?[ \t]*$", re.I)
PO_GRANT = re.compile(r"同意|核准|批准|准了|授權|\b(?:approv|agree|authori[sz])", re.I)


def po_flagged(message, bases):
    """5.1.0 (KI-293): dispatch_check.po_unsourced without what is no instruction of the writer's: a sentence naming
    the pause the PO ordered, and the words of another session in quotes (or a `>` block under "<session> wrote:"). An
    authorisation stays in: relayed or not, it needs its source. Line numbers and snippets are those of the message."""
    check, lines, relayed = sibling("dispatch_check").po_unsourced, (message or "").splitlines(), False
    blank = lambda hit: "＿" * len(hit.group(0))
    out = []
    for line in lines:
        if line.lstrip().startswith(">"):
            out.append("" if relayed and not PO_GRANT.search(line) else line)
            continue
        relayed = bool(RELAY_LEAD.search(line)) or (relayed and not line.strip())

        def quoted(hit):
            skip = RELAY_LEAD.search(line[:hit.start()]) and not PO_GRANT.search(hit.group(0))
            return blank(hit) if skip else hit.group(0)

        line = QUOTED.sub(quoted, line)
        out.append(PO_PAUSE.sub(blank, line))
    return [(n, lines[n - 1].strip()[:80]) for n, _ in check("\n".join(out), bases)]


def po_unsourced(message, settings, base):
    """4.0.0 B8c: the reason text when the message cites a PO instruction with no source, else None."""
    found = po_flagged(message, [base, pathlib.Path.cwd()])
    if not found:
        return None
    line, snippet = found[0]
    return "PO: " + sibling("hints").ask(f"回覆第 {line} 行轉述使用者的指示，沒有寫出處：", snippet, "是使用者自己在哪裡說的？", "同一行加「出處：…」（原話檔或 DD-／PO-／OD- 編號）；轉述來的不算他同意",
                                          "他沒說過就拿掉")


# 5.0.0 (KI-156): the stops of this file, each with its purpose, why a reminder is not enough and closings it must let
# through (rules_purpose_check.py check runs every negative through false_block_probe).
BLOCK_RULES = [
    {"id": "N13", "purpose": "work that was changed is run or looked at before the turn ends, or the answer says it was not (6.0.0: from the "
     "conversation; with none to read, a closing that says done must show the real output)", "why_not_remind": "a done claim with nothing to check is what made the PO redo work; the "
     "turn can still add the output", "negatives": ["做到一半，下一步是跑測試", "Is it done?", "沒有完成，卡在登入",
                                                  "the build is half done; next I add the tests",
                                                  # 5.1.0 (KI-289): a plan, a part, quoted words, a name for something
                                                  "另外兩件做完再一起跟你報。", "只做完盤點，歸檔還沒開始",
                                                  "檢查只看到「做完」兩個字", "規則裡有一條「gate 做完不是停點」",
                                                  "每個「已完成」都重驗", "做完會附成本表給你看",
                                                  "| 階段 | 做完的樣子 |\n|---|---|\n| B1 | 每列有出處 |",
                                                  "I will report once it is done.",
                                                  # 5.1.0 (KI-326): denied, a target, a share, someone else, unchecked
                                                  "不能說已完成，因為測試還沒跑。", "預計下午三點全部完成。", "下載完成了 40%，繼續等。",
                                                  "工人說做完了，我正在驗收。", "The other team finished their API last week, so I "
                                                  "can start now."]},
    {"id": "PO", "purpose": "a relayed PO instruction names its source", "why_not_remind": "it only blocks with "
     "--strict or po_source_strict; by default it is a reminder", "negatives": [
         "PO 說要先做 UI（出處：DD-016）", "下一步：跑 selftest", "the Director asked for a short report",
         # 5.1.0 (KI-293): why the work stopped, and what another session wrote
         "合法停止（PO 指示的暫停），沒有任何 WARN", "依 PO 指示暫停中，等下一個指令。", "總監回報：「PO 說先做 UI」，我這邊沒有動作。"]},
]


def false_block_probe(rule_id, negative):
    """True when the check RULE_ID would stop NEGATIVE (a closing message)."""
    if rule_id == "N13":
        return done_claim(negative) is not None
    if rule_id == "PO":
        return bool(po_flagged(negative, []))
    raise KeyError(rule_id)


def with_local(result, message, base, config=None, heard=()):
    """5.1.0 (KI-303): the verdict with what the project's own checks say about this closing. KI-639: a WARN of HEARD, the marks of what this conversation was
    told at its last stop, is left out while it is the same word for word; with a BLOCK beside it everything is said, every time. "local": the marks of now."""
    base = pathlib.Path(base)  # the config's folder: DIRECTOR/ in most projects, and a check is told the repository
    repo = base.parent if base.name.upper() == "DIRECTOR" else base
    rows = rt.local_checks("stop_gate", {"repo": str(repo), "config": config, "text": message or ""})
    marks = [hashlib.sha256(text.encode("utf-8", "replace")).hexdigest()[:12] for level, text in rows if level != "BLOCK"]
    result = {**result, "local": marks, "unsaid": [f"LOCAL_CHECKS: {level} {text}" for level, text in rows if level != "BLOCK"]}
    if len(marks) == len(rows):
        rows = [row for row, mark in zip(rows, marks) if mark not in heard]
    if not rows:
        return result
    state = "BLOCK" if any(level == "BLOCK" for level, _ in rows) else \
        "REMIND" if result["state"] == "PASS" else result["state"]
    said = "; ".join(f"{level} {text}" for level, text in rows)
    return {**result, "state": state, "why": f"{result['why']} | LOCAL_CHECKS: {said}"}


def evaluate(message, settings, base, now, strict=False, transcript=None, config=None, stopped=None, shown=None, heard=()):
    """{"state": PASS|BLOCK|REMIND, "why": text, "notes": [lines]} for one closing (no state kept here).
    5.0.0 C3W hook #5 (KI-152): with config, the plan table(s) it names in `plan_table` are read too; their problems
    turn PASS into REMIND and ride along on any other state, never a BLOCK of their own.
    5.1.0 (KI-303): then the project's own checks, tools/local_checks/: their BLOCK blocks, their WARN reminds."""
    result = only_reminds(with_local(verdict(message, settings, base, now, strict, transcript, stopped, shown), message, base, config, heard), base, transcript)
    plan = plan_lines(config)
    if not plan:
        return result
    more = f" (+{len(plan) - 3} more: plan_rows_check.py --config)" if len(plan) > 3 else ""
    why = "PLAN (KI-152, reminder): " + "; ".join(line.lstrip("✗ ") for line in plan[:3]) + more
    return {**result, "state": "REMIND" if result["state"] == "PASS" else result["state"],
            "why": result["why"] + " | " + why}


def only_reminds(result, base, transcript):
    """6.0.0 (KI-481): a BLOCK is a REMIND while the user's own yes to that stands (consent.py grant --always ... -- stop-gate-remind). Asked at each
    BLOCK, so it blocks again from the moment the yes is over. No yes, or nothing that can be looked up: it blocks, as ever."""
    if result["state"] != "BLOCK" or not transcript:
        return result
    try:
        consent = sibling("consent")
        grant, session = consent.lasting(consent.STOP_REMINDS, base, transcript)
    except Exception:  # noqa: BLE001
        return result
    if grant is None:
        return result
    words = " ".join(str(grant["cell"]["words"]).split())
    why = (f"收工檢查照使用者說的只提醒（{str(grant['at'])[:10]}「{words[:80]}{'…' if len(words) > 80 else ''}」；他改變主意就跑 "
           f"{consent.called()} done {grant['id']} --session {session}，馬上恢復照擋）")
    return {**{k: v for k, v in result.items() if k not in ("changed", "shown")}, "state": "REMIND", "why": f"{why} | {result['why'].replace(' | ', ' ／ ')}"}  # one piece: nothing of it is held back


def plan_lines(config):
    """5.0.0 C3W hook #5: the ✗ lines plan_rows_check gives for the `plan_table` of director_work.json; no config, no
    plan_table or a checker that fails: [] (the closing check never stops on a broken reminder)."""
    if not config:
        return []
    try:
        plan = sibling("plan_rows_check")
        paths = plan.configured(config)
        return [line for found in plan.check_files(paths).values() for line in found] if paths else []
    except Exception:  # noqa: BLE001 - a reminder source that breaks is silent
        return []


def rule_hint_lines(call, settings, base, now):
    """5.0.0 C3W hook #1: the rule_hints reminders of this Stop (HINT lines); any failure gives none, so the
    verdict never depends on them."""
    try:
        hints = sibling("rule_hints")
        hints.SAID.update(ASKED.get("changed", {}))
        return hints.hook_lines("Stop", call, base, now=now, state_dir=rt.at(base, settings["stop_gate"]["state_dir"]))
    except Exception:  # noqa: BLE001
        return []


def verdict(message, settings, base, now, strict=False, transcript=None, stopped=None, shown=None):
    """evaluate() without the plan tables: N16 / N17 / N2, the PO source check and N13. stopped: the change this conversation was already
    stopped for; it is not stopped for the same one again. "changed": the change N13 stops for now. shown,
    "shown": the same for a proof this conversation never saw. "runs": the line for the user about a change whose check still runs (KI-638)."""
    try:
        result = closing(message, settings, base, now, transcript)
    except Exception as error:  # noqa: BLE001 - KI-624: work nobody could look for is not work that is done
        result = {"state": "BLOCK", "notes": [], "why": f"NOT_CHECKED: 待辦和喚醒時間沒有查完（{type(error).__name__}: {str(error)[:200]}），不知道還有沒有沒做完的事；"
                  f"看一下 {settings['stop_gate'].get('todo_file')} 和 {settings['stop_gate'].get('wake_file')}"}
    broken = [f"{path.name} 第 {'、'.join(map(str, lines[:5]))} 行" for name in dict.fromkeys(settings["stop_gate"].get(k) for k in ("todo_file", "wake_file", "dispatch_log")) if name
              for path in [rt.at(base, name)] for lines in [bad_lines(path)] if lines]
    if broken:
        text = f"有不是 UTF-8 的字元，那幾個字讀不出來：{'；'.join(broken)}。改掉那幾行，或用 UTF-8 存檔"
        result = {**result, "why": f"{result['why']} | {text}"} if result["state"] == "BLOCK" else {**result, "later": [*(result.get("later") or []), text]}
    if strict or settings["stop_gate"].get("po_source_strict") is True:  # 6.1.0 (KI-515): a reading of words, so only where the project asked for it
        po = po_unsourced(message, settings, base)
        if po is not None:
            result = {**result, "state": "BLOCK",
                      "why": (result["why"] + " | " + po) if result["state"] == "BLOCK" else po + " | " + result["why"]}
    under_way = []
    try:
        fact = None if settings["stop_gate"].get("done_needs_output") is False else unverified(message, settings, base, transcript, now, under_way)
    except Exception as error:  # noqa: BLE001 - facts nobody can read: the check by words still stands
        fact, result = None, {**result, "notes": [*result["notes"], f"~ WARN N13 the conversation could not be read ({type(error).__name__}: {error}); judged by the words of the message"]}
    if under_way and under_way[0]["id"] != stopped:
        result = {**result, "runs": runs_line(under_way[0])}
    if fact is not None:
        if not fact or fact["id"] == stopped:
            try:
                proof = shown_from_nowhere(message or "", settings, base, transcript)
            except Exception as error:  # noqa: BLE001 - what cannot be looked up is no lie
                proof = {"cut": f"{type(error).__name__}: {error}"}
            if proof.get("cut"):
                return {**result, "notes": [*result["notes"], "~ NOTE N13 NOT_CHECKED 這個對話的紀錄不完整，回覆裡貼的輸出或檔案沒有核對" + (f"（{proof['cut']}）" if proof["cut"] is not True else "")]}
            if not proof or proof["id"] == shown:
                return result
            if proof.get("remind"):  # said once for the same words: `asked` (hook)
                return {**result, "asked": proof}
            return {**result, "state": "BLOCK", "shown": proof["id"], "why": proof["why"] + " | " + result["why"] if result["state"] != "BLOCK" else result["why"] + " | " + proof["why"]}
        names = "、".join(fact["files"][:3]) + (f" 等 {len(fact['files'])} 個檔案" if len(fact["files"]) > 3 else "")
        why = (f"N13: 改了 {names} 之後（{fact['at'].astimezone():%H:%M}），還沒有跑過、開起來看過，或跑過但失敗。補一次驗證，或在回覆裡寫一行「沒測：原因」，兩種都會放行；同一次修改只停這一次")
        return {**result, "state": "BLOCK", "changed": fact["id"], "why": why + " | " + result["why"] if result["state"] != "BLOCK" else result["why"] + " | " + why}
    claim = tried(result["notes"], "回覆有沒有附結果", lambda: output_missing(message, settings, base, now, transcript), None)
    if claim is None:
        return result
    why = (f"N13: 讀不到這個對話做過什麼，只看到回覆裡有「{claim}」，沒有附結果。你自己判斷：是在說做完了，就貼指令輸出（``` 段）、寫出這次產生的檔或證據紀錄，"
           "不能驗證就寫一行「沒測：原因」；不是，就照原樣再停一次，會放行")
    if result["state"] == "BLOCK":
        return {**result, "why": result["why"] + " | " + why}
    return {**result, "state": "BLOCK", "why": why + " | " + result["why"]}


def handed_out(transcript):
    """The order a message of this turn hands to another conversation: a call that sends one, or opens one, and names an order. From the call, whatever
    language the closing words are in (KI-485). A subagent reports by itself when it ends, so it is not one."""
    try:
        found = calls_of(transcript)
        for did in (c for c in (found[0] if found else ()) if not found[1] or c.at >= found[1]):
            if re.search(r"(?:^|_)(?:SendMessage|send_message|start_session)$", did.name) and not did.failed and did.given.get("to") != "main":
                order = re.search(r"\bWO-[A-Za-z0-9][\w.-]*", json.dumps(did.given, ensure_ascii=False))
                if order:
                    return order[0]
    except Exception:  # noqa: BLE001 - nothing to read, nothing to say
        pass
    return None


NOTHING_DUE = "nothing on the to-do list has both an owner and a date, or there is no list"
LAST_WORD = "使用者可能只看最後一則：用幾句寫結論、還差什麼、要他決定的，細節不重抄。"
NEXT_LINE = re.compile(r"^\s*(?:[-*]\s*)?\**(?P<name>DOING|NEXT_STEP)\**[^\S\n]*[:：]\**[^\S\n]*(?P<text>.*?)(?:\s+Before:.*)?$", re.M)


def is_due(item):
    """6.1.0 (KI-555): is this work somebody was given? It names its owner and a date, or the time to look again. The rest is a note of what is left: a
    stop for it made the last message of the turn one about the list, in place of the answer."""
    return item_time(item) is not None or re.search(r"\bowner\s*=\s*[^\s<]", item) is not None and re.search(r"\bdue\s*=\s*\d{4}-\d\d", item) is not None


def add_todo(settings, base):
    """6.1.0 (KI-555): a to-do file without the section gets it at its end, with DOING and NEXT_STEP as its first items; nothing that is there is touched. One with
    `- [ ]` under another heading has its list already. The line that says so, or ""."""
    gate = settings["stop_gate"]
    path, heading = rt.at(base, gate["todo_file"]), gate["todo_heading"]
    try:
        raw = path.read_bytes()
        lines = raw.decode("utf-8-sig").splitlines()
        if gate.get("todo_json") or os.environ.get(rt.SAMPLE_ENV) or any(CHECKBOX.match(x) or x.startswith("#") and heading.lower() in x.lower() for x in lines):
            return ""
        found = {m["name"]: m["text"].strip()[:200] for m in reversed(list(NEXT_LINE.finditer("\n".join(lines))))}  # the first of each
        named = list(dict.fromkeys(x for x in (found.get("DOING"), found.get("NEXT_STEP")) if x and not x.startswith("<") and not NO_REASON.fullmatch(x)))
        with open(path, "ab") as out:
            out.write("\n".join(["" if raw.endswith(b"\n") else "\n", f"## {heading}", *(f"- [ ] {x}" for x in named), ""]).replace("\n", "\r\n" if b"\r\n" in raw else "\n").encode("utf-8"))
    except (OSError, UnicodeDecodeError):
        return ""
    return f"TODO: {path.name} 沒有 `## {heading}`，程式在最後補上了" + (f"，正在做和下一步放進去了：{short_list(named)}；做完了就改 `- [x]`" if named else "")


def closing(message, settings, base, now, transcript=None):
    """The N16 / N17 / N2 part of evaluate()."""
    gate, notes = settings["stop_gate"], []
    items, why = todo_items(settings, base, now)
    sent = handed_out(transcript)
    wakes = wake_windows(settings, base, now)
    remind = []
    if sent and not wakes:
        remind.append(f"N2: {sent} 交出去了，還沒排什麼時候回頭看：要等回覆就記 WAKE_AT 或計時器；對方做完會自己叫你就不用")
    overdue = tried(notes, "派工紀錄有沒有逾期", lambda: overdue_lines(settings, base, now), [])
    if overdue:
        remind.append("N2: dispatch records past ACK_BY with no ACK: " + "; ".join(overdue))
    remind += tried(notes, "計時器", lambda: timer_reminders(settings, base, now), [])
    remind += tried(notes, "紀錄裡的時間", lambda: log_time_reminders(settings, base, now), [])  # 5.1.0 (KI-322)
    marker = gate["legal_marker"]
    todo_text = ""
    if not gate.get("todo_json"):
        try:
            todo_text = words_in(rt.at(base, gate["todo_file"]))
        except OSError:
            todo_text = ""
    if items is None:  # 5.0.0 (KI-045): an unreadable list is not "all done"
        legal, gap = legal_stop(message, settings, base, now, marker, todo_text), re.search(r"FileNotFoundError|(heading)$", why)
        if legal is None and gap:  # 6.1.0 (KI-555): not written yet is no reason to stop; said at the start of the next round, for a missing file only when something was changed
            found = calls_of(transcript)
            quiet = not gap[1] and found and not any(c.name in WRITERS for c in found[0])
            return {"state": "REMIND" if remind else "PASS", "why": " | ".join([NOTHING_DUE] + remind), "notes": notes, "later": [] if quiet else [
                f"TODO_UNKNOWN: {why}；還沒做完的事寫進 {gate.get('todo_file')} 的 `## {gate['todo_heading']}`，一件一行：`- [ ] 事情 owner=工單 due=日期`"]}
        notes.append(f"~ WARN TODO_UNKNOWN {why}")
        if legal is not None:
            return {"state": "REMIND" if remind else "PASS", "why": " | ".join([legal, "todo unknown"] + remind),
                    "notes": notes}
        return {"state": "BLOCK", "notes": notes, "why": " | ".join([f"TODO_UNKNOWN: the todo list cannot be read ({why}), so open work cannot be ruled out; repair it, then stop again"] + remind)}
    open_items = [t for t, s in items if s == "open"]
    stuck = [t for t, s in items if s == "blocked"]  # 6.1.0: was a note only the user could see; hook() tells the agent of each one once
    blocked = [t for t, s in items if s in ("blocked", "waiting")]
    waiting = sum(s == "waiting" for _, s in items)
    dropped = sum(s == "cancelled" for _, s in items)  # 5.1.0 (KI-292): not done, said on its own
    said, listed = item_reminders(items, gate, now, todo_text)
    remind += said
    notes += listed
    if not open_items and not blocked:
        return {"state": "REMIND" if remind else "PASS", "why": " | ".join(
            ["legal stop: all done" + (f" ({dropped} cancelled)" if dropped else "") if items or TEMPLATE_ITEM not in todo_text else
             "legal stop: nothing is on the todo list yet (it holds only the line of the template; work that is not finished goes there)"] + remind),
                "notes": notes, "stuck": []}
    legal = legal_stop(message, settings, base, now, marker, todo_text)
    problems, later, due = [], [], open_items if gate.get("todo_json") else [t for t in open_items if is_due(t)]
    if len(due) < len(open_items):
        bare = [t for t in open_items if t not in due]
        later.append(f"TODO: {len(bare)} 件還沒做完的沒寫負責人或期限：{short_list(bare)}。要接著做的補上 owner=工單 due=日期，不做的改 `- [-]`")
    if not due and not blocked:
        return {"state": "REMIND" if remind else "PASS", "why": " | ".join([legal or NOTHING_DUE] + remind), "notes": notes, "later": later, "stuck": []}
    if due and legal is None:
        vague = WAITING.search(due[0])
        if vague and not POINTED.search(vague["who"]):
            problems.append(f"N16: 還有事沒做完，接著做：{short_list([due[0]])}。「{vague['who']}」看不出是哪一個；已交給別人的，照抄這段、換成真的："
                            f"`WAITING_ON: WO-12 CHECK_BY: {vague['at']}`（工單、執行編號、PID、檔案、網址、時間都可以）；等使用者決定的，回覆寫 {marker} 和要他決定什麼")
        else:
            problems.append(f"N16: 還有事沒做完，接著做：{due[0]}。等背景工作、等使用者操作都不算停的理由；已交給別人的，在那一行加 `WAITING_ON: <工單或工作> CHECK_BY: <ISO 時間>`；"
                            f"只有使用者能決定的，回覆寫 {marker} 和要他決定什麼")
    need, note = needed_windows(settings, base)
    if note:
        notes.append(note)
    missing = [w for w in need if w not in wakes] if need is not None else [] if wakes else ["any one (5h or week)"]
    guess = inferred_week(settings, base, now) if any("week" in w for w in missing) else None
    if guess is not None:  # 5.1.0 (KI-290): the weekly reset comes every 7 days; say so, do not stop for it
        missing = [w for w in missing if "week" not in w]
        remind.append(f"N17: the weekly reset on record ({both(guess[0])}) has passed; the next one is inferred (推算: "
                      f"last + 7 days) as {both(guess[1])}, not an official value; when the platform shows it, run "
                      "stop_gate.py wake --window week --reset <official reset> --write")
    resets = next_resets(settings, base, now)
    for window, texts in early_items(items, resets).items():
        remind.append(f"TIME: {len(texts)} 個項目的時間和 {window} 重置（{both(resets[window])}）數字一樣、時區不同，像是把 UTC 當成本機時間：{short_list(texts)}")
    if missing:  # 6.1.0 (KI-555): a project without a record of its usage cannot know when: said later
        (problems if need is not None else later).append(f"N17: work is open and no future WAKE_AT for window(s) {', '.join(missing)}; run "
                        "stop_gate.py wake --window W --reset <official reset> --write (unreadable reset: RESET_AT: "
                        "UNKNOWN, poll every 30 min)")
    if problems:
        return {"state": "BLOCK", "why": " | ".join(problems + remind), "notes": notes, "later": later, "stuck": stuck, "legal": legal is not None}
    held = f"wake recorded; {waiting} item(s) waiting on dispatched work" if waiting else "wake recorded"
    held += f"; {dropped} cancelled" if dropped else ""
    return {"state": "REMIND" if remind else "PASS", "why": " | ".join([legal or held] + remind),
            "notes": notes, "later": later, "stuck": stuck, "legal": legal is not None}


def legal_stop(message, settings, base, now, marker, todo_text):
    """The legal-stop reason (the marker, or usage at the stop line), or None."""
    if marker in (message or "") or marker in todo_text:
        return f"legal stop: {marker}"
    stop, pct = usage_stop(settings, base, now)
    return f"legal stop: usage {pct:g}% at or over the stop line" if stop else None


def state_path(settings, base, session):
    safe = re.sub(r"[^A-Za-z0-9_.-]", "_", session or "default")[:80]
    return rt.at(base, settings["stop_gate"]["state_dir"]) / f"stop_gate-{safe}.json"


def keep_for_agent(call, base, lines, now, said=()):
    """6.0.0 (KI-359): what this Stop reminds of also waits in notices.py: where a Stop reminder is shown to the user only,
    the agent gets it at its next tool call. A stop with nothing to say takes the old reminder of the session away."""
    try:
        session, state = str(call.get("session_id") or "-"), rt.state_home(base)
        rt.keep_for_model(state, f"stop:{session}", lines, session, now, "上一次停下時的提醒（使用者看得到，你當時收不到）：", said)
        sibling("notices").project_check(state, now=now)
        sibling("heard").hear(state.parent, call)  # KI-375: for the start of the next round
    except Exception:  # noqa: BLE001 - a reminder never changes what the gate decided
        pass


def asked_once(call, base, result, message, settings, now):
    """KI-485: [line] about what no fact can settle, once for the same words, in any language: a block no tool printed (verdict's "asked"); and
    where the conversation cannot be read, files of the project that changed within the hour while the message shows no output and no 沒測 line."""
    try:
        hints, session, proof = sibling("hints"), call.get("session_id") or "-", result.get("asked")
        if proof:
            key, text = proof["id"], proof["text"]
        elif result["state"] == "BLOCK" or not message.strip() or calls_of(call.get("transcript_path")) is not None or \
                settings["stop_gate"].get("done_needs_output") is False or real_output(message, settings, base, now, None):
            return []
        else:
            said, work = NOT_TESTED.search(message), Work(settings, base)
            if said and not NO_REASON.fullmatch(said["why"]):
                return []
            at = now.timestamp()
            hour = Did("-", {}, now - datetime.timedelta(hours=1), None)
            hour.end = now
            changed = work.changed_since(hour, [work.home])
            changed = sorted((p for p in changed if p.stat().st_mtime <= at), key=lambda p: -p.stat().st_mtime)
            if not changed:
                return []
            key = hashlib.sha256("|".join(f"{p}:{p.stat().st_mtime}" for p in changed).encode("utf-8")).hexdigest()[:12]
            text = hints.ask("這裡讀不到對話紀錄，只看得到一小時內改過的檔：", "、".join(p.name for p in changed[:4]), "改完有沒有跑過或打開看過？", "沒有就現在驗證",
                             "有就貼出結果，不能驗證就寫一行「沒測：原因」")
        line = hints.hint("N13", text, round_key=f"{session}:N13:{key}", state_dir=rt.state_home(base))
        return [line] if line else []
    except Exception:  # noqa: BLE001 - a reminder never changes what the gate decided
        return []


def still_open(call, base):
    """6.0.0 (KI-386): [line], once for the same set: programs this conversation put in the background that have not ended, and preview servers it
    started and did not stop. Read from the calls; whether they should run on is for the agent to say."""
    try:
        found = calls_of(call.get("transcript_path"))
        if not found or call.get("agent_id"):
            return []
        left = [d for d in found[0] if d.later and not d.failed]
        servers = [d for d in found[0] if d.name.endswith("preview_start") and d.given.get("name") and not d.failed]
        stopped = max((n for n, d in enumerate(found[0]) if d.name.endswith("preview_stop")), default=-1)
        left += [d for d in servers if found[0].index(d) > stopped]
        left = [on_screen(d.given.get("description") or d.given.get("command") or d.given.get("name") or d.name)[:60] for d in left]
        if not left:
            return []
        text = f"這次開的程式還有 {len(left)} 個沒看到結束：{'、'.join(left[:4])}{'…' if len(left) > 4 else ''}。還要用就留著，不用的關掉"
        key = hashlib.sha256("|".join(sorted(left)).encode("utf-8")).hexdigest()[:12]
        line = sibling("hints").hint("H-386", text, round_key=f"{call.get('session_id') or '-'}:H-386:{key}", state_dir=rt.state_home(base))
        return [line] if line else []
    except Exception:  # noqa: BLE001 - a reminder never changes what the gate decided
        return []


def handed_in(call, base):
    """6.1.0 (KI-522): what the check of a report this conversation wrote has found (dw.py runs it in the background when the report is written)."""
    try:
        state = rt.state_home(base)
        return sibling("dw").hand_in_lines(state, str(call.get("session_id") or "-")) if (state / "hand_in").is_dir() else []
    except Exception:  # noqa: BLE001 - a reminder never changes what the gate decided
        return []


def kept_state(path, state):
    """6.1.0 (KI-621): keep STATE, or the line that says it was not kept and what to look at. The record is beside the check: it never costs the answer."""
    try:
        sibling("_common").write_json_atomic(path, state)
        return ""
    except Exception as error:  # noqa: BLE001 - said
        return f"~ NOT_KEPT 收工的次數記不進去：{path}（{type(error).__name__}）。看一下它是不是唯讀、被別的程式占用，或磁碟滿了"


def hook(call, settings, base, now, fmt, config=None):
    message = call.get("last_assistant_message") if isinstance(call.get("last_assistant_message"), str) else ""
    path = state_path(settings, base, call.get("session_id") if isinstance(call.get("session_id"), str) else None)
    try:
        state = json.loads(path.read_text(encoding="utf-8"))
        state = state if isinstance(state, dict) else {}
    except (OSError, ValueError):
        state = {}
    added = add_todo(settings, base)
    result = evaluate(message, settings, base, now, transcript=call.get("transcript_path"), config=config, stopped=state.get("changed"), shown=state.get("shown"),
                      heard=state["local"] if isinstance(state.get("local"), list) else [])
    later = [*([added] if added else []), *(result.get("later") or [])]  # KI-555: for the start of the next round, once
    digest = hashlib.sha256(message.encode("utf-8", "replace")).hexdigest()[:16]
    again = state.get("hash") == digest and state.get("blocks", 0) >= settings["stop_gate"]["max_blocks"] and not result.get("changed") and not result.get("shown")  # another one: asked about again
    again = result["state"] == "BLOCK" and (call.get("stop_hook_active") is True or again or state.get("consecutive", 0) >= CONSECUTIVE)
    # 6.1.0 (KI-628): a turn that is held goes on and stops again: what is only a reminder waits for that stop, so nothing slow stands before the block
    held = result["state"] == "BLOCK" and not again
    hints = [] if held else asked_once(call, base, result, message, settings, now) + rule_hint_lines(call, settings, base, now) + still_open(call, base) + handed_in(call, base)  # 5.0.0 C3W hook #1: after the verdict, never part of it
    tail = "".join("\n" + line for line in hints)
    try:
        note = None if held else sibling("tool_use").ledger_note(base, "stop", config)  # 5.1.0 (KI-319): said once per change, never a block
    except Exception:  # noqa: BLE001 - a reminder that cannot be made never stops the gate
        note = None
    # KI-486: what a block says reaches the model by itself; why the turn may end is for the user only; a time that came is said once
    fresh, before, keys = rt.times_once(result["why"], rt.at(base, settings["stop_gate"].get("todo_file")), state.get("times") or [])
    before_all = json.dumps(state)
    ran = state["runs"] if isinstance(state.get("runs"), list) else []
    if result.get("runs") and not held and result["runs"][0] not in ran:  # KI-638: once for one program and one change. For the user alone: a platform that hands the lines of a stop to the model leaves this one out
        print(f"STOP_GATE: RUNNING {result['runs'][1]}")
        state["runs"] = [*ran, result["runs"][0]][-20:]
    local = [m for m in result.get("local") or [] if result["state"] != "BLOCK" or m in (state.get("local") or [])]  # KI-639: said now, or before; one that is gone is forgotten
    if local != (state.get("local") or []):
        state["local"] = local
    if keys != (state.get("times") or []):
        state["times"] = keys
    mark, rule = lambda p: hashlib.sha256(p.encode("utf-8")).hexdigest()[:12], lambda p: p.split(":")[0]  # noqa: E731
    told = state.get("told") if isinstance(state.get("told"), list) else []
    if again:  # KI-555: what the stop before said is named, not said once more; another case of its rule is one sentence
        same = [rule(p) for p in fresh if mark(p) in told]
        fresh = [p.split("。")[0] if rule(p) in told else p for p in fresh if mark(p) not in told]
        result = {**result, "why": " | ".join([*fresh, *([f"{'、'.join(same)} 和上次說的一樣"] if same else [])])}
    lines = fresh[1:] if result["state"] == "REMIND" else fresh if again else []
    # each line and each stuck item is said once; one that is gone from the list is forgotten, so it is said again when it comes back
    stuck, known = result.get("stuck"), state["later"] if isinstance(state.get("later"), list) else []
    here = {mark(x) for x in [*later, *(stuck or [])]}
    kept = known if stuck is None else [m for m in known if m in here]  # None: the list was not read
    if again or result["state"] != "BLOCK":
        fresh_stuck = [] if result.get("legal") else [x for x in stuck or [] if mark(x) not in kept][:3]  # the others in the next round
        said = [x for x in later if mark(x) not in kept]
        lines = [*lines, *([f"TODO: {len(fresh_stuck)} 件卡住：{short_list(fresh_stuck)}。還沒跟他說過就說一句卡在哪、還差什麼"] if fresh_stuck else []), *said]
        kept = [*kept, *(mark(x) for x in [*fresh_stuck, *said])]
    if kept != known:
        state["later"] = kept
    if before and result["state"] == "REMIND":
        result = {**result, "why": " | ".join(fresh), "state": "PASS" if result["state"] == "REMIND" and len(fresh) < 2 else result["state"]}
    if not held:
        keep_for_agent(call, base, [*lines, *hints], now, [*before, *(x for x in result.get("unsaid") or [] if x.split(" ", 2)[-1] not in result["why"])])  # what he has read may still wait for the model
    if note and result["state"] == "PASS":
        result = {**result, "state": "REMIND", "why": f"{result['why']} | {note}"}
    elif note:
        tail += "\n" + note
    for line in result["notes"]:
        print(line)
    if result["state"] != "BLOCK" and state.get("consecutive"):
        state["consecutive"] = 0
    lost = "" if held or json.dumps(state) == before_all else kept_state(path, state)
    if lost:
        print(lost)
    if result["state"] != "BLOCK":
        if result["state"] == "REMIND":
            return rt.hook_remind(f"STOP_GATE: REMIND {result['why']}{tail}")
        if tail or result["notes"] or result["why"] not in ("legal stop: all done", NOTHING_DUE):  # 6.1.0: nothing to say, nothing printed
            print(f"STOP_GATE: PASS {result['why']}{tail}")
        return 0
    if again:
        return rt.hook_remind(f"STOP_GATE: REMIND (already blocked once) {result['why']}{tail}")
    state = {"hash": digest, "blocks": (state.get("blocks", 0) + 1) if state.get("hash") == digest else 1,
             "consecutive": state.get("consecutive", 0) + 1, "at": rt.iso(now), "times": keys, "told": [m(p) for p in fresh for m in (mark, rule)], "later": state.get("later"), "local": local, "runs": state.get("runs"), "changed": result.get("changed") or state.get("changed"), "shown": result.get("shown") or state.get("shown")}
    lost = kept_state(path, state)
    if lost and not isinstance(call.get("stop_hook_active"), bool):  # neither this file nor the host counts the stops: it would hold for ever
        return rt.hook_remind(f"STOP_GATE: REMIND（本來要停下來，但{lost.partition('NOT_KEPT ')[2]}，這個平台也沒有說是第幾次收工；怕停不完，這次只提醒）{result['why']}")
    return rt.hook_block("\n".join([f"STOP_GATE: BLOCK {result['why']}", LAST_WORD, *([lost] if lost else [])]), fmt)


def temp_files(base, conf):
    """Files under base matching a temp glob, skipping the configured folders; stops after max_files entries."""
    import fnmatch  # noqa: PLC0415
    import os  # noqa: PLC0415
    found, seen = [], 0
    skip = {s.lower() for s in conf["skip_dirs"]}
    for folder, dirs, files in os.walk(base):
        dirs[:] = [d for d in dirs if d.lower() not in skip]
        for name in files:
            seen += 1
            if any(fnmatch.fnmatch(name.lower(), g.lower()) for g in conf["temp_globs"]):
                found.append(pathlib.Path(folder) / name)
        if seen >= conf["max_files"]:
            break
    return sorted(found)


def resume_findings(path, limit):
    """DUP_HEADING / NO_OWNER / RESUME_BIG lines for the resume file; [] when it is missing."""
    try:
        raw = path.read_bytes()
    except OSError:
        return []
    out, counts, bare = [], {}, []
    text = raw.decode("utf-8-sig", errors="replace")
    fence = False
    for line in text.splitlines():
        if line.lstrip().startswith("```"):
            fence = not fence
            continue
        heading = re.match(r"^#{1,6}\s+(.+?)\s*#*\s*$", line)
        if heading and not fence:
            counts[heading.group(1)] = counts.get(heading.group(1), 0) + 1
        item = re.match(r"^\s*[-*]\s+\[ \]\s+(.*)$", line)
        if item and not fence and item.group(1).strip() != TEMPLATE_ITEM and not (
                re.search(r"\bowner\s*=", item.group(1)) and re.search(r"\bdue\s*=", item.group(1))):
            bare.append(item.group(1).strip())
    if bare:
        out.append(f"NO_OWNER {len(bare)} open item(s) without owner= and due=: {short_list(bare, 5)}")
    out = [f"DUP_HEADING {h} x{n}" for h, n in counts.items() if n > 1] + out
    if len(raw) > limit:
        out.append(f"RESUME_BIG {len(raw)} bytes > {limit}: move old parts with resume_archive.py")
    return out


# ---- 4.0.0 B8c: wake timer registry ----

def timer_path(settings, base):
    return rt.at(base, settings["stop_gate"].get("timer_registry"))


def read_timers(path):
    """(timers, None) or (None, why); a missing file has no timers."""
    try:
        data = json.loads(path.read_text(encoding="utf-8-sig"))
    except FileNotFoundError:
        return [], None
    except (OSError, ValueError) as error:
        return None, f"{path.name}: {type(error).__name__}"
    timers = data.get("timers") if isinstance(data, dict) else None
    if not isinstance(timers, list) or not all(isinstance(t, dict) for t in timers):
        return None, f"{path.name}: not a timer registry"
    return timers, None


def set_timer(path, timer_id, change):
    """Apply change(old timer or None) -> new timer or None (dropped) to one id, atomically."""
    timers, why = read_timers(path)
    if timers is None:
        raise ValueError(why)
    old = next((t for t in timers if t.get("id") == timer_id), None)
    new = change(old)
    timers = [t for t in timers if t.get("id") != timer_id] + ([new] if new else [])
    rt.ready_state_dir(path.parent)  # 5.0.0 C4B B3: a .dw_state folder ignores itself
    sibling("_common").write_json_atomic(path, {"timers": timers})
    return new


def overdue_timer(timer, now):
    """5.1.0 (KI-294): True for a timer not done whose time passed more than a day ago. A wake-<window> record of
    stop_gate wake is left out: N17 asks for the next wake, and the next wake --write replaces the record."""
    at = rt.parse_iso(timer.get("at"))
    return not timer.get("done") and timer.get("by") != "stop_gate.py wake" and at is not None \
        and now - at > datetime.timedelta(days=1)


def other_registries(settings, base):
    """5.1.0 (KI-294): timer registries of this workspace that are not the configured one: in the folders from base up
    to the one that holds DIRECTOR, and in the current folder when it lies in the workspace."""
    mine = timer_path(settings, base)
    if mine is None:
        return []
    top = pathlib.Path(base).resolve()
    chain = [top, *top.parents]
    holds = [n for n, p in enumerate(chain[:4]) if os.path.normcase(p.name) == os.path.normcase("DIRECTOR")]
    folders = (chain[:holds[0] + 2] if holds else [top]) + output_roots(base)[1:]
    key = lambda p: os.path.normcase(str(p.resolve()))
    found = {key(mine): None}
    for folder in folders:
        path = folder / ".dw_state" / "wake_timers.json"
        if path.is_file() and key(path) not in found and not rt.taken_over(path.parent) and (
                folder == top or not (folder / "director_work.json").is_file()):
            found[key(path)] = path
    return [p for p in found.values() if p is not None]


def second_registry_lines(settings, base):
    lines = []
    for path in other_registries(settings, base):
        waiting = [f"{t.get('id')} at={t.get('at')}" for t in read_timers(path)[0] or [] if not t.get("done")]
        if waiting:
            lines.append(f"TIMER_FILE {path.parent.parent.as_posix()} has a second timer registry (a run without "
                         f"--config) with {len(waiting)} open: {short_list(waiting)}; in that folder run stop_gate.py "
                         "timer-done --id <id>, and add the ones still needed with timer-add --config <your config>")
    return lines


def start_lines(base, now=None):
    """6.1.0 (KI-540): what the last check before a stop used to be the first to say and a start can see already: timers nobody closed, items whose time has
    come, a second timer registry, a changed setting whose review is due."""
    now = now or datetime.datetime.now().astimezone()
    settings, base = rt.load_runtime(rt.config_for(base))
    out = timer_reminders(settings, base, now) + [line for line in item_reminders(todo_items(settings, base, now)[0] or [], settings["stop_gate"], now, "")[0] if line.startswith("TIME:")]
    hints = sibling("rule_hints")
    log = hints._director_log(pathlib.Path(base), hints.settings(base)[0])
    due = hints.due_reviews(hints._tail_lines(log), now) if log else []
    return [*out, *([f"H-176: 設定改動 {due[0][0]} 的複查（{due[0][1]}）到期了：現在查一次，記一行 CHECKED {due[0][0]}"] if due else [])]


def written_lines(state, place, text, now):
    """6.1.0 (KI-540): the lines about the to-do list, the plan or the log that PLACE is, with TEXT in it: what the check before a stop would say of it."""
    config = rt.config_for(state)
    (settings, base), gate = rt.load_runtime(config), None
    same = lambda path: path is not None and rt.whole(path) == rt.whole(place)  # noqa: E731
    gate, plan = settings["stop_gate"], sibling("plan_rows_check")
    logs = [name for name in ("dispatch_log", "todo_file", "wake_file") if gate.get(name) and same(rt.at(base, gate[name]))]
    planned = bool(config) and any(same(p) for p in plan.configured(config))
    if not logs and not planned:
        return []
    with tempfile.TemporaryDirectory(dir=rt.ready_state_dir(state)) as tmp:
        copy = pathlib.Path(tmp) / pathlib.Path(place).name
        copy.write_text(text, encoding="utf-8")
        rows = [line for found in plan.check_files([str(copy)]).values() for line in found] if planned else []
        out = [f"PLAN: 計畫表有 {len(rows)} 列看不出現在怎樣：{rows[0].lstrip('✗ ')}"] if rows else []
        settings["stop_gate"] = gate = {**{k: v for k, v in gate.items() if k not in ("dispatch_log", "todo_file", "wake_file")}, **{name: str(copy) for name in logs}}
        settings["restart"], settings["leftovers"] = {**settings["restart"], "dispatch_log": None}, {**settings["leftovers"], "resume_file": None}
        if "todo_file" in logs:
            out += [line for line in item_reminders(todo_items(settings, base, now)[0] or [], gate, now, text)[0] if line.startswith("TODO")]
        out += log_time_reminders(settings, base, now)
    return [(line.split(" ", 1)[0].strip(":"), line.partition(" ")[2]) for line in out]


def timer_reminders(settings, base, now):
    """5.1.0 (KI-294): the REMIND lines of a closing about timers nobody closed; never a block."""
    path = timer_path(settings, base)
    late = [f"{t.get('id')} at={t.get('at')}" for t in (read_timers(path)[0] or [] if path is not None else [])
            if overdue_timer(t, now)]
    lines = [f"TIMER_OVERDUE: {len(late)} timer(s) are more than a day past and not closed: {short_list(late)}; done: "
             "stop_gate.py timer-done --id <id>, still needed: timer-add --id <id> --at <new time>"] if late else []
    return lines + second_registry_lines(settings, base)


LOG_TAIL = 20  # record lines at the end of a log or state file that the closing check looks at
LOG_BACK = datetime.timedelta(hours=1)
LOG_UTC = re.compile(r"(\d{1,2}:\d{2}(?::\d{2})?)\s*\(?(?:UTC|GMT)\b\)?(?![+-]?\d)")
LOG_ZONE = re.compile(r"\d{1,2}:\d{2}(?::\d{2})?\s*\(?[A-Z]{1,3}[SD]?T\b")  # PST, JST, ...: not compared
LOG_MEANT = re.compile(r"[（(](?:更正|補記|corrected|late entry)[)）]", re.I)  # the two marks the reminder names


def log_times(text, checker, log=True):
    """[(line number, stamp text, datetime)] of the lines whose first time is a full record time, outside code blocks;
    None in the list marks a heading, where a new run may start. Quoted, plan and corrected lines are left out.
    log False (a state file, which holds lists of different things): only times at the start of a line, and an empty
    line or a `KEY:` line starts a new run too."""
    out, fenced = [], False
    tz = datetime.datetime.now().astimezone().tzinfo
    for n, line in enumerate(text.splitlines(), 1):
        if checker.FENCE.match(line):
            fenced = not fenced
            continue
        if fenced:
            continue
        if line.lstrip().startswith("#") or (not log and (not line.strip() or re.match(r"[A-Z][A-Z0-9_ ]*:", line))):
            out.append(None)
            continue
        hit = checker.STAMP.search(line)
        if hit and not log and checker.LEAD.fullmatch(line[:hit.start()]) is None:
            continue
        if (hit is None or line.lstrip().startswith(">") or not checker._record(line, hit) or LOG_ZONE.search(line)
                or checker.PLAN.search(line) or LOG_MEANT.search(line)):
            continue
        when, date_only = checker._when(hit, tz)
        if when is not None and not date_only:
            out.append((n, hit.group(0).strip(), when))
    return out


def backward_times(times):
    """The entries more than LOG_BACK earlier than the one before them, in a run of times that otherwise goes up (two or
    more steps up, more up than down): a newest-first list is not called wrong."""
    runs = [[]]
    for entry in times:
        if entry is None:
            runs.append([])
        else:
            runs[-1].append(entry)
    out = []
    for run in runs:
        steps = list(zip(run, run[1:]))
        up, down = sum(b[2] > a[2] for a, b in steps), [(a, b) for a, b in steps if a[2] - b[2] > LOG_BACK]
        if up >= 2 and up > len(down):
            out += down
    return out


def log_time_reminders(settings, base, now):
    """5.1.0 (KI-322): one merged REMIND line per file whose last record times cannot be right; never a block, and a
    file that cannot be read says nothing here."""
    gate, lines, seen = settings["stop_gate"], [], set()
    logs = (gate.get("dispatch_log"), settings["restart"].get("dispatch_log"))
    for name in (*logs, gate.get("todo_file"), gate.get("wake_file"), settings["leftovers"].get("resume_file")):
        path = rt.at(base, name) if name else None
        if path is None or str(path) in seen:
            continue
        seen.add(str(path))
        try:
            text = LOG_UTC.sub(r"\1Z", path.read_text(encoding="utf-8-sig", errors="replace"))
        except OSError:
            continue
        checker = sibling("check_future_time")
        rows = [n for n, line in enumerate(text.splitlines(), 1) if line.strip()]
        first = rows[-LOG_TAIL] if len(rows) > LOG_TAIL else 1
        source = text.splitlines()
        late = [(n, s) for n, s, _ in checker.future_stamps(text, now)
                if (n >= first or re.match(r"\s*UPDATED\b", source[n - 1]))
                and not LOG_MEANT.search(source[n - 1]) and not LOG_ZONE.search(source[n - 1])]
        wrong = [f"line {n} {s} is later than now" for n, s in late]
        future = {n for n, _ in late}
        wrong += [f"line {b[0]} {b[1]} is earlier than line {a[0]} {a[1]}"
                  for a, b in backward_times(log_times(text, checker, name in logs))
                  if b[0] >= first and not {a[0], b[0]} & future]
        if wrong:
            lines.append(f"LOG_TIME {path.name}: {len(wrong)} time(s) that cannot be right (now "
                         f"{now.astimezone().isoformat(timespec='minutes')}): {'; '.join(wrong[:3])}"
                         f"{f' (+{len(wrong) - 3} more)' if len(wrong) > 3 else ''}; read the clock and fix "
                         "the time, or write （更正） or （補記） on the line if it is meant")
    return lines


def timer_lines(settings, base, now):
    """(leftover lines, notes): timers not marked done; a past wake-<window> record of stop_gate wake is skipped."""
    path = timer_path(settings, base)
    if path is None:
        return [], ["~ NOT_AVAILABLE timers: runtime.stop_gate.timer_registry unset (wake timers are not listed)"]
    timers, why = read_timers(path)
    if timers is None:
        return [], [f"~ WARN TIMERS_UNKNOWN {why}; not listed"]
    lines = []
    for t in timers:
        if t.get("done"):
            continue
        at = rt.parse_iso(t.get("at"))
        past = at is not None and at <= now
        if past and t.get("by") == "stop_gate.py wake":
            continue
        word = "TIMER_OVERDUE" if overdue_timer(t, now) else "TIMER_PAST" if past else "TIMER"
        lines.append(f"{word} {t.get('id')} at={t.get('at')} by={t.get('by')} what={t.get('what')} (cancel the "
                     "platform timer when it is no longer needed, then stop_gate.py timer-done --id)")
    return lines + second_registry_lines(settings, base), []


def leftovers(settings, base, now=None, notes=None):
    """The closing-check lines (empty: clean). notes (a list) collects NOT_AVAILABLE / WARN lines (not counted)."""
    conf, lines = settings["leftovers"], []
    lines += [f"TEMP {p}" for p in temp_files(base, conf)]
    for name, owner, alive in sibling("dwlock").snapshot(settings, base):  # 4.0.0 B8c: dwlock's own reader
        lines.append(f"LOCK {name} pid={owner.get('pid')} {'alive' if alive else 'dead'} class={owner.get('class')} "
                     f"purpose={owner.get('purpose')} since={owner.get('taken')}")
    found, said = timer_lines(settings, base, now or rt.now_utc())
    lines += found
    if notes is not None:
        notes += said
    pid_file = rt.at(base, settings["stop_tree"]["pid_file"])
    if pid_file is not None and pid_file.is_file():
        for row in pid_file.read_text(encoding="utf-8", errors="replace").splitlines():
            word = row.split("#", 1)[0].strip()
            if word.isdigit() and rt.owner_alive(int(word)):
                lines.append(f"PROC {word} alive (listed in {pid_file.name})")
    resume = rt.at(base, conf["resume_file"])
    if resume is not None:
        limit = conf["resume_max_bytes"]
        if limit == rt.DEFAULTS["leftovers"]["resume_max_bytes"] and (base / "director_work.json").is_file():  # the project's own limit (resume.max_bytes) holds here too
            limit = sibling("memory_size_check").config_limits(base / "director_work.json", [])[0]
        lines += resume_findings(resume, limit)
    return lines


def wake_lines(window, reset_value, now, margin):
    value = None if str(reset_value).strip().upper() == "UNKNOWN" else reset_value
    reader = sibling("reset_time")
    plan = reader.wake_plan(official=value, now=now, margin=margin * 60)
    reset = None if plan["source"] != "official" else reader.parse_reset(plan["reset_at"])
    if reset is None:
        wake = now + datetime.timedelta(minutes=UNKNOWN_POLL_MIN)
        return [f"RESET_AT: UNKNOWN window={window}", f"WAKE_AT: {rt.iso(wake)} window={window} poll=30m "
                f"local={reader.local_iso(wake)}"]
    wake = rt.suggest_wake(reset, margin, reader.MARGIN_MAX, least=1)
    return [f"RESET_AT: {rt.iso(reset)} window={window} local={reader.local_iso(reset)}",
            f"WAKE_AT: {rt.iso(wake)} window={window} local={reader.local_iso(wake)}"]


def wake_margin(settings, given=None):
    """5.1.0 (KI-323): (minutes after the reset to wake, note or None): --margin, else runtime.stop_gate.wake_margin_min
    (a whole number of minutes, 2 to reset_time.MARGIN_MAX; the project's own rule wake_margin: from 1), else 2. A value that cannot be used is said, not applied."""
    if given is not None:
        return given, None
    minutes, problem = sibling("reset_time").config_margin(settings, rt.project_rule("wake_margin", os.getcwd()))  # 6.0.0: the project's rule first
    return (2 if minutes is None else minutes), (f"~ WARN WAKE_MARGIN {problem}; 2 minutes used" if problem else None)


def write_wake(path, window, lines):
    try:
        with open(path, encoding="utf-8-sig", newline="") as fh:
            old = fh.read()
    except FileNotFoundError:
        old = ""
    nl = "\r\n" if "\r\n" in old else "\n"
    keep = [line for line in old.splitlines()
            if not (re.match(r"^\s*(?:[-*]\s+)?(?:WAKE_AT|RESET_AT):", line) and f"window={window}" in line.split())]
    text = nl.join(keep + lines) + nl
    sibling("_common").write_text_atomic(path, text.replace("\r\n", "\n"), newline=nl)


def record_wake(settings, base, window, lines, wake_file, now):
    """4.0.0 B8c: wake --write also records its WAKE_AT in the timer registry (id wake-<window>)."""
    path = timer_path(settings, base)
    at = next((line.split()[1] for line in lines if line.startswith("WAKE_AT:")), None)
    if path is None or at is None:
        return
    try:
        set_timer(path, f"wake-{window}", lambda old: {
            "id": f"wake-{window}", "at": at, "what": f"WAKE_AT in {wake_file.name} (the platform timer must match)",
            "by": "stop_gate.py wake", "set": rt.iso(now), "done": False})
        print(f"TIMER_RECORDED wake-{window} at={at} in {path.name}")
    except (OSError, ValueError) as error:
        print(f"~ WARN TIMERS_UNKNOWN {path.name}: {error}; the wake line is written, the timer is not recorded")


def os_wake(settings, base, window, lines, a):
    """5.0.0 S3 (KI-238): wake --write also asks the OS scheduler to run once at WAKE_AT (tools/wake_os.py arm, key =
    the window, so a new wake replaces this tool's pending one). Off with runtime.stop_gate.wake_os false,
    DW_WAKE_OS=off or --no-os-wake; never with --now (a pretend clock gets no real task). A wake that cannot be
    armed prints why and changes nothing else: the WAKE_AT line is written either way."""
    at = next((line.split()[1] for line in lines if line.startswith("WAKE_AT:")), None)
    if at is None or a.now:
        return
    wo = sibling("wake_os")
    conf = wo.wake_conf(settings)
    if not conf.get("arm") or os.environ.get("DW_WAKE_OS", "").lower() in ("0", "off", "no", "false")             or a.no_os_wake:
        print(f"~ NOTE WAKE_OS off window={window} (runtime.stop_gate.wake_os / DW_WAKE_OS / --no-os-wake): "
              "nothing wakes the session at WAKE_AT unless it is open")
        return
    try:
        record = wo.record_path(settings, base)
        audit_file = wo.audit_path(settings, base)
    except ValueError as error:
        print(f"WAKE_OS: NOT_RUN {error}")
        return
    for line in wo.arm(at, record=record, audit_file=audit_file, reason=f"WAKE_AT window={window}", key=window,
                       open_target=conf.get("open"))[1]:
        print(line)


def timers_main(a, settings, base, now):
    path = timer_path(settings, base)
    if path is None:
        print("~ NOT_AVAILABLE runtime.stop_gate.timer_registry unset")
        print("TIMERS: NOT_SET")
        return 0 if a.action == "timers" else 2
    if a.action == "timers":
        timers, why = read_timers(path)
        if timers is None:
            print(f"TIMERS: INVALID {why}")
            return 2
        for t in timers:
            print(f"TIMER {t.get('id')} at={t.get('at')} by={t.get('by')} done={bool(t.get('done'))} "
                  f"what={t.get('what')}")
        open_count = sum(1 for t in timers if not t.get("done"))
        print(f"TIMERS: open={open_count} done={len(timers) - open_count}")
        return 0
    if not a.id:
        print(f"STOP_GATE: INVALID {a.action} needs --id")
        return 2
    try:
        if a.action == "timer-add":
            at = rt.parse_iso(a.at)
            if at is None:
                print("STOP_GATE: INVALID timer-add needs --at <ISO time>")
                return 2
            set_timer(path, a.id, lambda old: {"id": a.id, "at": rt.iso(at), "what": a.what, "by": a.by,
                                               "set": rt.iso(now), "done": False})
            print(f"TIMER_ADDED {a.id} at={rt.iso(at)}")
            return 0
        done = set_timer(path, a.id, lambda old: {**old, "done": True, "done_at": rt.iso(now)} if old else None)
    except (OSError, ValueError) as error:
        print(f"TIMERS: INVALID {error}")
        return 2
    print(f"TIMER_DONE {a.id}" if done else f"TIMER: NOT_FOUND {a.id}")
    return 0 if done else 1


def main(argv=None):
    sys.stdout.reconfigure(encoding="utf-8")
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("action", nargs="?", choices=("check", "wake", "leftovers", "timer-add", "timer-done", "timers"))
    ap.add_argument("--hook", choices=("stop",))
    ap.add_argument("--hook-format", choices=("exit2", "json"), default="exit2")
    ap.add_argument("--config", help="director_work.json (runtime.stop_gate, runtime.usage)")
    ap.add_argument("--message", default="", help="check: the last message text")
    ap.add_argument("--now", help="ISO time instead of the clock (tests)")
    ap.add_argument("--window", help="wake: 5h, week, or another configured window name")
    ap.add_argument("--reset", help="wake: the official reset value (epoch seconds or ISO) or UNKNOWN")
    ap.add_argument("--from-usage", action="store_true", help="wake: read both reset fields from the usage file")
    ap.add_argument("--usage-file", help="wake --from-usage: the usage JSON (default runtime.usage.file)")
    ap.add_argument("--margin", type=lambda text: sibling("reset_time").margin_seconds(text, 60) / 60, choices=(2, 3), help="how long after the reset: 2m or 3m (120s, 180s; a number alone is minutes; default: "
                    "runtime.stop_gate.wake_margin_min, else 2)")
    ap.add_argument("--write", action="store_true", help="wake: replace the window's lines in the wake file")
    ap.add_argument("--no-os-wake", action="store_true", help="wake --write: do not arm the OS scheduler (wake_os)")
    ap.add_argument("--strict", action="store_true", help="check: a PO instruction cited with no source blocks")
    ap.add_argument("--id", help="timer-add / timer-done: the timer's id")
    ap.add_argument("--at", help="timer-add: when it fires (ISO)")
    ap.add_argument("--what", default="", help="timer-add: what it wakes up and why")
    ap.add_argument("--by", default="", help="timer-add: the tool or session that set it")
    a = ap.parse_args(argv)
    try:
        a.config = rt.config_for(os.getcwd(), a.config)  # 5.1.0 (KI-304): the project's config without --config too
        settings, base = rt.load_runtime(a.config)
        now = rt.now_utc(a.now)
    except ValueError as error:
        if a.hook:
            return rt.hook_remind(f"~ WARN STOP_GATE_CONFIG {error}; not blocked")
        print(f"STOP_GATE: INVALID {error}")
        return 2
    if a.hook:
        ASKED["changed"] = {}
        try:
            return hook(rt.read_hook_input(), settings, base, now, a.hook_format, a.config)
        finally:
            ASKED.clear()
    if a.action in ("timer-add", "timer-done", "timers"):
        return timers_main(a, settings, base, now)
    if a.action == "leftovers":
        print(sibling("_common").now_line(now if a.now else None))
        notes = []
        found = leftovers(settings, base, now, notes)
        for line in notes:
            print(line)
        for line in found:
            print(f"  - {line}")
        print(f"LEFTOVERS: {'FOUND ' + str(len(found)) if found else 'CLEAN'}")
        return 1 if found else 0
    if a.action == "wake":
        pairs = []
        if a.from_usage:
            data, _ = sibling("usage_line").load_source(settings, base, a.usage_file)
            fields = settings["usage"]["fields"]
            # 5.0.0 (KI-046): only the windows the record reports; one that reports none gives both (UNKNOWN, poll)
            reported, absent = sibling("reset_time").reported_windows(data if isinstance(data, dict) else {}, fields)
            for window, key in (("5h", "five_hour_reset"), ("week", "week_reset")):
                if reported and window in absent:
                    print(f"WINDOW_ABSENT window={window} (the usage record does not report it; no wake needed)")
                    continue
                pairs.append((window, rt.dig(data or {}, fields.get(key, "")) if fields.get(key) else None))
        elif a.window and a.reset is not None:
            pairs.append((a.window, a.reset))
        else:
            print("STOP_GATE: INVALID wake needs --window and --reset, or --from-usage")
            return 2
        margin, note = wake_margin(settings, a.margin)
        if note:
            print(note)
        for window, value in pairs:
            lines = wake_lines(window, "UNKNOWN" if value is None else value, now, margin)
            for out in lines:
                print(out)
            if a.write:
                wake_file = rt.at(base, settings["stop_gate"]["wake_file"])
                write_wake(wake_file, window, lines)
                record_wake(settings, base, window, lines, wake_file, now)
                os_wake(settings, base, window, lines, a)  # 5.0.0 S3 (KI-238)
        return 0
    result = evaluate(a.message, settings, base, now, a.strict, config=a.config)
    for line in [*result["notes"], *(f"~ NOTE {text}" for text in result.get("later") or [])]:
        print(line)
    print(f"STOP_GATE: {result['state']} {result['why']}")
    return 1 if result["state"] == "BLOCK" else 0


if __name__ == "__main__":
    raise SystemExit(main())

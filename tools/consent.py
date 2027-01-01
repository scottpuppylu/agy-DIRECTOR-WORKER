"""The user's words and what may be done because of them (6.0.0, KI-351, KI-372, KI-408, KI-410). The meaning is read by the
director; this program only shows the words, keeps what the director judged, and looks up facts. There is no list of words that mean yes or no in it, and none may be added.

  python -I -X utf8 tools/consent.py messages [--last N]                       the user's messages with their ids
  python -I -X utf8 tools/consent.py grant --message ID [--context ID ...] [--list FILE] -- git push origin main
  python -I -X utf8 tools/consent.py grant --message ID --for SESSION -- ...     it counts in that other conversation of his too
  python -I -X utf8 tools/consent.py grant --always --message ID [--session OLD-SESSION] [--rule FILE:LINE] -- git push origin main
  python -I -X utf8 tools/consent.py grant --always --message ID [--context ID] --words "HIS SENTENCE" -- scope --repo OWNER/NAME [--repo ...]
                                           --do 推送 [--do 標籤] [--do 發版] --check "CHECK COMMAND"      one yes for several repositories (KI-535)
                                           --do 測試分支 --branch "wip/*"      test branches of repositories he named: no check first (KI-541)
  python -I -X utf8 tools/consent.py checked BRANCH|TAG ... --to REMOTE --check "CHECK COMMAND"      for a scope: this commit passed, nothing private in it
  python -I -X utf8 tools/consent.py grant --after --message ID -- git push origin main      he said: send it when it is done
  python -I -X utf8 tools/consent.py ready GRANT-ID --ran TEXT                  the checks passed (TEXT: a piece of the command that ran)
  python -I -X utf8 tools/consent.py messages --find WORD                       his messages with that word, in every conversation here
  python -I -X utf8 tools/consent.py show [ID]                                 the part of his words nobody was shown yet, piece by piece
  python -I -X utf8 tools/consent.py read --upto ID --verdict 沒收回|不同意|不確定 [--words "HIS SENTENCE"] [--grant GRANT-ID ...]
  python -I -X utf8 tools/consent.py read --session A --from B --grant GRANT-ID --verdict 不同意      he took it back in conversation B (KI-496)
  python -I -X utf8 tools/consent.py done GRANT-ID                              the job is finished: the grant ends
  python -I -X utf8 tools/consent.py status                                     what is open, what is not read yet
  python -I -X utf8 tools/consent.py judged J-xxxxxxxx 同意|不同意|不確定 [--words "HIS SENTENCE"]    a text another tool showed you
  python -I -X utf8 tools/consent.py judged J-xxxxxxxx 同意 --note "WHY"      a check stopped at words: read, nothing is wrong (READ_AND_GO; KI-404)
  python -I -X utf8 tools/consent.py small --why "WHAT CHANGES" FILE [FILE ...]   the Director makes a small fix himself (at most 3 files, no core file)
  python -I -X utf8 tools/consent.py tool mcp__server__tool KIND ["WHAT IT DOES"]   what a tool (or mcp__server) is: see KINDS
  python -I -X utf8 tools/consent.py tool mcp__server 可還原 --asks TOOL,TOOL|無      a whole plug-in once: only these of its tools are asked about (KI-533)
  python -I -X utf8 tools/consent.py grant --message ID [--times N] -- mcp__server__tool [C-xxxxxxxx]     a tool that pays, sends or deletes
  common options: --transcript FILE, --session ID (default: CLAUDE_CODE_SESSION_ID), --cwd DIR

Which conversation a yes counts in (6.0.0, KI-418; as strict as 5.1.0): the one it was given in. A worker's conversation, one in which
the user himself wrote nothing, cannot use it: the worker reports, and the conversation the user speaks in does the step. There are three
exceptions: the same conversation continued in another file, a lasting yes (--always), and another conversation the user himself writes
in, once the director has read what he said there and recorded it for that one (`grant --for SESSION`, or a grant from a message
there). A subagent whose calls name the conversation it was started from belongs to that conversation; one that names a record of its
own does not (both measured on 5.1.0).

The consent cell (cell()): the ONE form in which a judgement about the user's words is kept, for every tool and every platform
version; no other file writes one of its own:
  judgement  同意 (agrees) | 不同意 (does not) | 不確定 (cannot tell). Only the first lets anything through; after the other two the
             user is asked again
             read: 沒收回 (6.1.0, KI-558) when what he said later takes nothing back; it rests on the words of the yes itself, not on those
  words      the sentence of his it rests on, checked to be in the text
  message    the id of the message (empty when the text comes from a file and is not in this conversation)
  covers     what it covers: the action, the grants, or the question he answered
  note, at   the director's own words, if any; when
Words that do not fit the limit of a text are never cut and let through: what was printed is kept, the rest is counted in
sentences with the command that shows it (show), and 同意 is refused until all of it was shown.

How it goes: the user says something; the director reads it and records which action it allows (grant), naming the message
by its id. The whole message is copied from the transcript by this program, never typed. When the action is about to run,
hook_guard.py asks check():
  1. the message is in the transcript of that conversation, a person sent it, and it still has the same text
  2. the command is the one of the grant: same kind, same repository, same remote (and the remote still has the address it
     had), same names; a branch to delete still ends at the same commit
  3. for a deletion: each name stands in the message, in a message the grant cites (--context: an option card, the list the
     user answered) or in a list file named in one of them (--list; its hash is kept); a folder holds no file that came after the grant
  4. the user has said nothing since, or every message since is read (read --upto): what he said may change the answer, so
     the director reads it first. All unread messages are shown at once, and one `read` serves every open grant.
His words once more (KI-509): "you may push twice" is recorded a second time from the same message, so a message is not used up. What he took
back is: once a judgement about an action was 不同意 or 不確定, neither that message nor an earlier one of that conversation is a yes to it any
more (taken_back). And before used words count again, what he wrote since in the other conversations of the project is shown (said_elsewhere):
a yes that was used up is in no reminder there, so nobody may have recorded that he took it back.
A grant is for one time (KI-418): for the commit there was when it was recorded, for one use (the same command again within RETRY
minutes is the same use). No clock ends it while the thing is what it was when he agreed (6.1.0, KI-541: the commit, the files of a deletion);
what nobody can compare (published, paid, sent, a protection loosened) ends HOURS hours after he said it. It also ends when it is done, when `read` says 不同意 or 不確定, or
when the thing itself changed (2). --times N: N uses, for a tool that pays, sends or deletes.

"Send it when it is done" (KI-418), `grant --after`: his yes to a push that is made once the work is done. No clock ends it. When the
checks have passed the director records `ready G-n --ran TEXT`: the program looks for that run in the record of the conversation (after the
last commit, no error, no NOT_CHECKED) and binds the commit to it. Changed since: the checks run again, he is not asked again. One use.

A lasting yes (KI-421), `grant --always`: the user said that this does not need asking any more ("main 以後直接推"). It rests on his
message like every grant, names the remote and branch (or the tool), counts in every conversation of the project and for its workers, on
later days and for later commits; what he said since is still read first. A branch can be deleted this way when he named it, a whole folder
cannot; what costs money needs the total he allowed (--limit) and the field that holds the amount (--field). What no grant lets through
(force, rewriting history) stays so. A line of the project's rule file is a clue, never the yes: anybody can
write one. `grant --always --rule AGENTS.md:12 -- COMMAND` without --message says what to ask him; `messages --find WORD` looks for what
he said in the older conversations of the project. The line must be committed, in the project's top folder and not DW's own text.

One yes for several repositories (6.1.0, KI-535), `grant --always ... -- scope`: he named a group of repositories and said that pushing, tags or releases
there need no asking any more. Compared is the address of the repository, not the date of the git settings; every folder, branch, later conversation and
subagent of the same host finds it. The program checks that each repository stands in his words or in what he answered, and prints one sentence for him to
see. Each step still needs a pass for that very commit (`checked`): the check named in the scope was run in that checkout after the commit was there and
did not fail, or `gh run view` says so for it ("workflow NAME"), and release.py's scan finds nothing private in the commits the remote does not have yet.
What he said later is read once for all of them, and 不同意 or 不確定 ends it in all of them. A push of test branches only does not wait for that reading
(KI-550): when he takes it back, the director records 不同意 at once, and it stops everywhere. Never in a scope: force, deleting, making something public, paying,
another repository. Limits: which steps his words mean is read by the director; the check is the one the director names, so he shows him the sentence; a file
that is not committed and lies there during the check is not noticed when it is gone afterwards; binary files are not looked into; the two config folders
of two accounts are two hosts.
What is never let through by any grant: hook_guard.py's own list (force, a published tag, the main branch, prune).

A message of pictures alone (6.1.0, KI-538) is listed and has to be read like any other, and no grant can rest on it: no program here sees what is in one.

Who is a person, in a Claude Code transcript: a user line or a mid-turn message (attachment queued_command) whose origin is
`human`, whatever device it was typed on; an answer to a question card; a tool call the user turned down. A message that is
only queued so far has no origin written: it counts as unread (stop and read it) but no grant can cite it. Notices of
background work and messages of other sessions and agents start with a tag of the host and are not a person's. A typed line that
says no origin (an older version writes none) may be another session's: it has to be read, and no grant can rest on it (KI-018) unless
the platform's own hook received it (own_proof); an answer he picked on a card can.

Speed: a transcript can be over 1 GB. The place of each cited message is kept, and only what was added since the last look
is read. When the place no longer fits (the conversation was compacted or continued in another file) the message is looked
for once by its id; not found means: record it again, never a yes.

Records: dw-consents/<session>.json in the git folder of the repository (shared by its worktrees, so a worker finds a lasting yes the
director recorded), or in .dw_state without git. Where .git cannot be written in (KI-440: the sandbox of Codex), they go to dw-consents in the
.dw_state of the project. Both are read, and of two copies the stricter counts. Whoever can run a command can write in both, so what a record
lets through counts only when the conversation shows the run of this program that made it, as it stands there now (the line 紀錄印 in its output; since
6.1.0 for .git too, KI-586; a lasting yes of 6.0.1, which printed none there, by its line GRANTED: recorded_line()). The run that ends a yes
prints a mark too: found in the conversation, the yes is over, whatever became of the record, and a conversation nobody can read holds no yes.
Limits of that: which later messages of his were read is believed as .git says it; a run whose output was cut off shows no mark; where the hook cannot write .git either, an end recorded in another conversation
than that of the yes is found from there only. Only a director records; hook_guard.py turns a worker's or a subagent's
grant / read away. Limits: a director who misreads the user is not caught here; the message is kept word for word, and
`status` lists what was let through because of which words, for the report. A platform whose hook input names no transcript
gets TRANSCRIPT_UNREADABLE: ask the user once before a step that cannot be undone.
"""
import argparse
import contextlib
import datetime
import functools
import hashlib
import importlib.util
import itertools
import json
import os
import pathlib
import re
import shlex
import subprocess
import sys
import time

HERE = pathlib.Path(__file__).resolve().parent
HOURS = 12  # how long a yes for one time counts after the user said it
RETRY = 10  # minutes in which the same approved command may run again (it failed the first time)
FOLDER = "dw-consents"
LISTS = "lists"  # in FOLDER: what was in a folder when the user agreed to delete it
TALKS, KEEP_TALKS = "talks", 60  # in FOLDER (KI-509): the conversations of the project he writes in, one small file each; its date is when he last did
ANSWERS = ("同意", "不同意", "不確定")  # the three judgements of the consent cell; only the first lets anything through
STANDS = "沒收回"  # read only (KI-558): his later words are about something else, the yes there was goes on
OLD_ANSWERS = {"仍有效": "同意", "改了": "不同意", "取消": "不同意"}  # what 5.1.0's `read --verdict` took: still understood
# what a tool of an MCP server does, as the director registers it -> must every call match a consent of the user?
KINDS = {"查詢": False, "可還原": False, "花錢": True, "送出": True, "刪除": True}
PAYS, DELETES = "花錢", "刪除"
KINDS_HELP = "查詢（只看）、可還原（改得回來）、花錢、送出（寄出、公開、改設定）、刪除"
JUDGED = "judgements.json"  # what the model was shown, when, and what it judged: one record for every tool that asks
KEEP_ROWS = 400
HEARD = 40  # messages of his kept of another conversation
TAGGED = re.compile(r"\s*<(?!pasted_content\b)[A-Za-z]")  # a block the host wrote; <pasted_content> is what the user pasted
CHUNK = 8 * 1024 * 1024
SHOWN = 600  # characters of one message in a text; what does not fit is counted and shown by `show`, never dropped
PIECE = 2000  # characters of his words one answer prints (KI-543): `show` goes on where it ended
SENTENCE = re.compile(r"[^。！？!?；;\n]*[。！？!?；;\n]+|[^。！？!?；;\n]+")
TOOL_ANSWER = re.compile(rb'"toolUseResult":\s*(?!null|\s)')
# what a line must hold to be worth parsing: most of a transcript is tool results and copies of requests
WORTH = (b'"type":"user"', b'"type": "user"', b'"role":"user"', b'"role": "user"', b'"queued_command"', b'"queue-operation"')


class NoConsent(Exception):
    """Why a grant cannot be made or used."""


def _load(name):
    spec = importlib.util.spec_from_file_location(f"dw_consent_{name}", HERE / f"{name}.py")
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


GUARD = []  # what reads a command line: hook_guard.py puts its own in when it asks


def line_reader():
    if not GUARD:
        GUARD.append(_load("hook_guard"))
    return GUARD[0]


@functools.lru_cache(maxsize=1)
def command():
    """[file, word, ...] of the command that keeps the records on this platform: `consent_command` in its VARIANT.json, else this file."""
    try:
        return _load("variant_info").consent_command() or [str(HERE / "consent.py")]
    except ValueError as error:
        print(f"~ WARN CONSENT_COMMAND {error}; {HERE.name}/consent.py is named instead", file=sys.stderr)
        return [str(HERE / "consent.py")]


def called():
    """Its short name in a sentence."""
    return " ".join([pathlib.Path(command()[0]).name, *command()[1:]])


def run_line():
    """The beginning of a line to copy."""
    return " ".join([f"python -I -X utf8 \"{command()[0]}\"".replace("\\", "/"), *command()[1:]])


def digest(text):
    return hashlib.sha256(text.encode("utf-8")).hexdigest()


def stamp_of(now=None):
    return (now or datetime.datetime.now().astimezone()).isoformat(timespec="seconds")


def squeezed(text):
    return "".join(text.split())


# ---- the consent cell (6.0.0): one form, written here and nowhere else ----

def cell(judgement, words, message, covers, note="", texts=(), now=None):
    """The consent cell; see the top of this file. texts: what the user wrote; the sentence must stand in one of them."""
    note = " ".join(x for x in (note.strip(), judgement if judgement in OLD_ANSWERS else "") if x)
    judgement = OLD_ANSWERS.get(judgement, judgement)
    if judgement not in ANSWERS:
        raise NoConsent(f"判斷只有三種：{'／'.join(ANSWERS)}。看到「{shown(judgement)}」，程式不猜意思；想說明的寫在 --note")
    if not words.strip():
        raise NoConsent("要寫依據的是他哪一句原話：--words \"那一句\"")
    if texts and not any(squeezed(words) in squeezed(t) for t in texts):
        raise NoConsent(f"「{shown(words)}」不在使用者那則訊息裡：--words 要照抄他的原話")
    if not covers.strip():
        raise NoConsent("要寫這個判斷涵蓋什麼")
    return {"judgement": judgement, "words": words.strip(), "message": message or "", "covers": covers.strip(), "note": note, "at": stamp_of(now)}


def agreed(row):
    """Does this cell let the thing through? 同意 only: 不同意, 不確定, no cell and anything else do not."""
    return isinstance(row, dict) and row.get("judgement") == ANSWERS[0]


def goes_on(row):
    """After this cell of `read`, does the yes there was still count?"""
    return agreed(row) or isinstance(row, dict) and row.get("judgement") == STANDS


def read_cell(verdict, sentence, last, about, note, texts, now):
    """The cell of `read` about the grants ABOUT, when LAST is the newest message read."""
    covers = "、".join(f"{g['id']} {g['action'].get('text') or ''}".strip() for g in about) or "沒有進行中的核准"
    if verdict != STANDS:
        return cell(verdict, sentence or last["text"], last["id"], covers, note, texts, now)
    words = "；".join(dict.fromkeys((g.get("cell") or {}).get("words") or g["message"]["text"] for g in about)) or covers
    return {**cell(ANSWERS[0], words, last["id"], covers, note, now=now), "judgement": STANDS}


def cell_line(row):
    """The cell on one line, for every text that shows it."""
    return (f"{row.get('judgement')}：{'依據仍是原本的' if row.get('judgement') == STANDS else ''}「{shown(row.get('words') or '', SHOWN)}」（訊息 {row.get('message') or '不在這個對話'}；涵蓋：{shown(row.get('covers') or '')}"
            + (f"；{shown(row['note'])}" if row.get("note") else "") + "）")


ASK_AGAIN = "先問使用者，他回答後再記一次"


# ---- what was shown of his words, and what was not ----

def reach(text, start, limit):
    """Where a piece of TEXT from START ends: at the end of a sentence, all of it when it fits."""
    if len(text) - start <= limit:
        return len(text)
    ends = [m.end() for m in SENTENCE.finditer(text) if start < m.end() <= start + limit]
    return ends[-1] if ends else start + limit


def rest(text, seen):
    """The number of sentences of TEXT after the first SEEN characters."""
    return sum(1 for m in SENTENCE.finditer(text[seen:]) if m.group(0).strip())


def piece(seen, ident, text, keep=True):
    """The beginning of a message for a text with a limit. What was printed is kept in SEEN; the rest is counted, not dropped."""
    end = reach(text, 0, SHOWN)
    if keep:
        seen[ident] = max(seen.get(ident, 0), end)
    left = rest(text, end)
    return text[:end].rstrip() + (f" ⟨還有 {left} 句沒顯示⟩" if left else "")


def unseen(seen, texts):
    """{id: number of sentences nobody was shown} of TEXTS {id: text}."""
    out = {ident: rest(text, seen.get(ident, 0)) for ident, text in texts.items()}
    return {ident: n for ident, n in out.items() if n}


def show_more(seen, texts):
    """The next piece of what was not shown yet, over all TEXTS in order; SEEN is brought up to date."""
    out, room = [], PIECE
    for ident, text in texts.items():
        start = seen.get(ident, 0)
        if room > 0 and rest(text, start):
            end = reach(text, start, room)
            out.append(f"[{ident}]{'（接續）' if start else ''} {text[start:end].strip()}")
            seen[ident], room = end, room - (end - start) if end == len(text) else 0  # one that is cut ends the page
    left = unseen(seen, texts)
    out.append(f"CONSENT: SHOWN 還有 {len(left)} 則、{sum(left.values())} 句沒看，再跑一次 show" if left else "CONSENT: SHOWN 全部看完了")
    return "\n".join(out)


def fitting(messages):
    """The last ones of MESSAGES that fit one answer; at least one. The others are counted by whoever prints them."""
    room, out = PIECE, []
    for m in reversed(messages):
        room -= min(len(m["text"]), SHOWN)
        if out and room < 0:
            break
        out.insert(0, m)
    return out


def shown_now(book, messages):
    """6.2.0 (KI-656): what nobody was shown yet of MESSAGES, shown here: the answer named the messages and sent the reader to another command for them."""
    texts = {m["id"]: m["text"] for m in messages}
    text = show_more(book["seen"], texts).rpartition("\nCONSENT: SHOWN")[0]
    left = unseen(book["seen"], texts)
    return text + ("\n" + not_seen_text(left) if left else "")


def not_seen_text(left, ident=""):
    return (f"他的話還有 {sum(left.values())} 句沒看過（訊息 {'、'.join(left)}），看完才能記「同意」：{run_line()} show"
            + (f" {ident}" if ident else "") + "（一次看不完就再跑）")


# ---- the transcript ----

_READER = []


def platform_reader():
    """The module of a platform whose transcript is not Claude Code's: "consent_reader": "adapters/<x>/<file>.py" in its
    VARIANT.json. It has spoken(entry) and may have words_of(entry), transcript_of(session), id_of(entry): the id of a line whoever wrote it, when that
    is not its "uuid"; readable(path): see place_of(), packed_of(session): the name of one that
    transcript_of() does not find because it is packed; and WORTH: bytes, one of which stands in every line that spoken() or words_of() can read. One JSON object a line.
    6.0.0, for a conversation whose lines are not in Claude Code's form: calls_of(entry): the tool calls and answers a line holds, [] for none, each
    {"id", "name", "input": {"command": ...}, "cwd"} or {"id", "text", "failed": True | False, "at": ISO time} (parts() is the built-in one); and
    same_host(kept, source): are both files conversations this platform itself keeps? Without them the tools say what they could not look at, and
    since 6.1.0 no consent counts without calls_of(): the run that recorded it must be seen (KI-586)."""
    if not _READER:
        named = [v for v in _load("variant_info").variant_values("consent_reader")[0].values() if isinstance(v, str)]
        module = None
        if named:
            spec = importlib.util.spec_from_file_location("dw_consent_reader", HERE.parent / named[0])
            module = importlib.util.module_from_spec(spec)
            spec.loader.exec_module(module)
        _READER.append(module)
    return _READER[0]


def place_of(path):
    """Where the conversation PATH can be read now. A platform may pack or move an old one: its reader says so with readable(path) (KI-584); the name that
    is kept stays PATH. A reader that cannot open it raises OSError, as for a file that is not there."""
    reader = platform_reader()
    return reader.readable(str(path)) if hasattr(reader, "readable") else path


def length(path):
    return os.path.getsize(place_of(path))


def unread_why(error):
    """An error of the system is named by its kind; one a platform's reader raised says what it could not do."""
    return str(error) if error.errno is None and str(error) else type(error).__name__


def worth(raw):
    """Can this line be something the user said? A platform's own lines have other fields than Claude Code's: its reader says which, or all are read."""
    words = getattr(platform_reader(), "WORTH", None) if platform_reader() else WORTH
    return not words or any(word in raw for word in words)


def text_of(content):
    if isinstance(content, str):
        return content
    return "\n".join(str(p.get("text") or "") for p in content or [] if isinstance(p, dict) and p.get("type") == "text")


def pictures(content):
    """How many pictures stand in this message; no program here reads what is in them."""
    return sum(1 for p in content if isinstance(p, dict) and p.get("type") == "image") if isinstance(content, list) else 0


def with_pictures(out, content):
    """KI-538: OUT, a message of his, says that it holds pictures. One of pictures alone had no text and was left out, so nobody read "do not push" in it.
    The text of a message that has some stays as it is: a grant keeps its hash."""
    count = pictures(content)
    if not count:
        return out
    return dict(out, pictures=count, **({} if out["text"] else {"text": f"（這一則只有 {count} 張圖片，沒有字：程式看不到圖裡寫什麼，請自己打開看）", "only_pictures": True}))


def look_too(message):
    """What stands behind the text of a message that also holds pictures."""
    return f"（另有 {message['pictures']} 張圖片，程式看不到圖裡寫什麼，請自己打開看）" if message.get("pictures") and not message.get("only_pictures") else ""


def spoken(entry):
    """{"id", "text", "sure", "at"} when this line of the transcript is something the user said or chose, else None.
    sure is False for a queued line that does not say yet who sent it; unmarked: a typed line that will never say it."""
    if platform_reader():
        return platform_reader().spoken(entry) if isinstance(entry, dict) else None
    if not isinstance(entry, dict) or entry.get("type") == "api-request-blob" or entry.get("isSidechain") \
            or entry.get("isMeta") or entry.get("isCompactSummary"):
        return None
    out = {"id": str(entry.get("uuid") or ""), "sure": True, "at": entry.get("timestamp")}
    attached = entry.get("attachment")
    if isinstance(attached, dict) and attached.get("type") == "queued_command":
        origin = attached.get("origin") if isinstance(attached.get("origin"), dict) else {}
        if origin.get("kind") != "human" or attached.get("isMeta"):
            return None
        return with_pictures(dict(out, text=text_of(attached.get("prompt")).strip(), id=out["id"] or str(attached.get("source_uuid") or "")), attached.get("prompt"))
    if entry.get("type") == "queue-operation":
        text = entry.get("content")
        if entry.get("operation") != "enqueue" or not isinstance(text, str) or not text.strip() or TAGGED.match(text):
            return None
        return dict(out, text=text.strip(), id="q-" + digest(f"{entry.get('timestamp')}{text}")[:12], sure=False)
    message = entry.get("message") if isinstance(entry.get("message"), dict) else entry
    if (message.get("role") or entry.get("type")) != "user":
        return None
    content, result = message.get("content"), entry.get("toolUseResult")
    if isinstance(result, dict) and isinstance(result.get("answers"), dict) and result["answers"]:  # a question card
        lines = [f"{q} -> {a}" for q, a in result["answers"].items()]
        notes = result.get("annotations") if isinstance(result.get("annotations"), dict) else {}
        lines += [str(v["notes"]) for v in notes.values() if isinstance(v, dict) and v.get("notes")]
        return dict(out, text="\n".join(lines), card=True)
    if entry.get("toolDenialKind") == "user-rejected":  # he pressed no, with or without words
        said = " ".join(str(p.get("content") or "") for p in content if isinstance(p, dict)) if isinstance(content, list) else ""
        return dict(out, text="（使用者拒絕了這一步）" + (said.split("the user said:", 1)[1].strip() if "the user said:" in said else ""))
    if result is not None:
        return None
    text = text_of(content).strip()
    if not text and not pictures(content):
        return None
    origin = entry.get("origin")
    if isinstance(origin, dict):
        if origin.get("kind") != "human":
            return None
    elif TAGGED.match(text) or "promptSource" in entry:
        return None  # an entry of a version that marks its origin and did not, or a line of the host
    return with_pictures(dict(out, text=text, **({} if isinstance(origin, dict) else {"unmarked": True})), content)


HEARD_BY = []


def own_proof(heard):
    """6.0.0: a platform whose hook is handed what the user types says so here: heard(transcript, the message as spoken() gives it) is True
    when that hook received this message in that conversation."""
    HEARD_BY.append(heard)


def from_him(said, message, path):
    """NoConsent when nothing says that the user sent this typed line."""
    if said.get("unmarked") and not any(heard(path, said) for heard in HEARD_BY):
        raise NoConsent(f"對話紀錄沒寫訊息 {message} 是誰送的（別的對話送來的也長一樣）：用選項卡問使用者一次，他點選的就算")


def lines_from(path, start=0):
    """(offset, raw line) of each whole line from START on; a last line that is still being written is left for later."""
    with open(place_of(path), "rb") as fh:
        fh.seek(start)
        for raw in fh:
            if not raw.endswith(b"\n"):
                return
            yield start, raw
            start += len(raw)


def entry_of(raw):
    try:
        data = json.loads(raw.decode("utf-8-sig", "replace"))
    except ValueError:
        return None
    return data if isinstance(data, dict) else None


def tool_said(raw):
    """Is this line what a tool answered, and neither his answer on a card nor his no? spoken() gives None for it."""
    return b'"tool_result"' in raw and b'"answers"' not in raw and b'"user-rejected"' not in raw and TOOL_ANSWER.search(raw) is not None


def said_since(path, start, stop=None):
    """(messages of the user from byte START on, each with its offset; the byte the next look starts at). STOP: not from there on.
    One line at a time, and what a tool answered is most of a conversation and is not parsed (6.0.0, KI-427: it can be over 2 GB)."""
    found, end = [], start
    for offset, raw in lines_from(path, start):
        if stop is not None and offset >= stop:
            break
        end = offset + len(raw)
        if len(raw) > 200 and b'"api-request-blob"' in raw[:400] or not worth(raw) or not platform_reader() and tool_said(raw):
            continue
        said = spoken(entry_of(raw))
        if said and said["text"]:
            found.append(dict(said, offset=offset))
    return found, end


def said_back(path, enough, since=None):
    """once(said_since(path, 0)[0])[-ENOUGH:] read from the end back, no further than those need (6.0.0, KI-427). When he said less, or
    nothing, that is known only at the start of the file: all of it is read, one line at a time. SINCE: a time; back to a message before it is enough."""
    end = stop = length(path)
    found, step, parse = [], CHUNK, _load("_runtime").parse_iso
    while stop > 0 and len(once(found)) < enough and not (since and found and (parse(found[0].get("at") or "") or since) < since):
        start = line_at(path, max(0, stop - step))[0]
        before, last = said_since(path, start, stop)
        end = last if stop == end else end  # a last line that is still being written is left for later
        found, stop, step = before + found, start, step * 2
    return once(found)[-enough:], end


def once(messages):
    """A sentence typed during work is written when it is queued, and again when it is handed over: the queued line is left
    out when a sure one with its text follows."""
    out = []
    for m in messages:
        if m["sure"]:
            twin = next((o for o in out if not o["sure"] and o["text"] == m["text"]), None)
            if twin is not None:
                out[out.index(twin)] = dict(m, was=twin["id"], offset=m["offset"])
                continue
        out.append(m)
    return out


def find(path, ident):
    """(offset, raw line) of the entry with this id, by reading the file backwards for it once; None when it is not there."""
    want = str(ident).encode("utf-8")
    if not re.fullmatch(rb"[0-9A-Za-z_-]{8,}", want):
        return None
    with open(place_of(path), "rb") as fh:
        end, seen = fh.seek(0, os.SEEK_END), None
        while end > 0:  # from the end: what is cited was mostly said lately
            start = max(0, end - CHUNK)
            fh.seek(start)
            data = fh.read(end - start + len(want))
            at = data.rfind(want)
            while at >= 0:
                line, raw = line_at(path, start + at)
                if line != seen:
                    seen, entry = line, entry_of(raw)
                    if entry and entry.get("type") != "api-request-blob" and (entry.get("uuid") == ident or same_id(entry, ident)):
                        return line, raw
                at = data.rfind(want, 0, at)
            end = start
    return None


def same_id(entry, ident):
    said = spoken(entry)
    if not said and hasattr(platform_reader(), "id_of"):  # the assistant's list: only the id is taken from here, who wrote it says spoken()
        return bool(ident) and str(platform_reader().id_of(entry) or "") == ident
    return bool(said) and said["id"] == ident


def line_at(path, offset):
    """(offset, raw bytes) of the line that holds byte OFFSET."""
    with open(place_of(path), "rb") as fh:
        start = offset
        while start > 0:
            back = max(0, start - 65536)
            fh.seek(back)
            block = fh.read(start - back)
            cut = block.rfind(b"\n")
            if cut >= 0:
                start = back + cut + 1
                break
            start = back
        fh.seek(start)
        return start, fh.readline()


class NotRead(NoConsent):
    """Nobody can tell from this conversation which commands ran: it is in a form no reader here knows."""


def parts(entry):
    """The tool calls and the answers of one entry in Claude Code's form."""
    message, out = entry.get("message"), []
    for part in message["content"] if isinstance(message, dict) and isinstance(message.get("content"), list) else ():
        if isinstance(part, dict) and part.get("type") == "tool_use":
            out.append({"id": part.get("id"), "name": part.get("name"), "input": part.get("input"), "cwd": entry.get("cwd"), "at": entry.get("timestamp") or ""})
        elif isinstance(part, dict) and part.get("type") == "tool_result":
            said = part.get("content")
            out.append({"id": part.get("tool_use_id"), "failed": bool(part.get("is_error")), "at": entry.get("timestamp") or "",
                        "text": said if isinstance(said, str) else "\n".join(x.get("text") or "" for x in said or () if isinstance(x, dict))})
    return out


def calls_in(path, start=0, word=b"", stop=None):
    """The calls and answers of the conversation from byte START on (STOP: not from there on), one at a time; WORD: a call is looked at only when its line holds it.
    A platform's own reader says what they are (calls_of); without it the lines must be in Claude Code's form, else NotRead."""
    own = getattr(platform_reader(), "calls_of", None) if platform_reader() else None
    if platform_reader() and own is None and not any(
            isinstance(m, dict) and m.get("role") for m in ((entry_of(raw) or {}).get("message") for _, raw in lines_from(path, 0) if b'"role"' in raw)):
        raise NotRead("這個平台的對話紀錄裡，程式讀不出跑過哪些指令（讀取模組沒有 calls_of）")
    for at, raw in lines_from(path, start):
        if stop is not None and at >= stop:
            return
        if own is None and (b'"api-request-blob"' in raw[:400] or not (b'"tool_use"' in raw and word in raw or b'"tool_result"' in raw)):
            continue
        yield from calls_of_line(raw, own)


def calls_of_line(raw, own):
    """The calls and answers one line holds; OWN: calls_of() of the platform."""
    entry = entry_of(raw)
    try:
        found = (own or parts)(entry) if entry else ()
    except Exception as error:  # noqa: BLE001 - a reader that breaks has read nothing
        raise NotRead(f"平台的讀取模組讀不懂對話紀錄（calls_of：{type(error).__name__}）") from None
    return [one for one in found or () if isinstance(one, dict)]


def calls_near(path, start, word, asked):
    """calls_in(), of the lines that hold WORD only, and behind one of them of each line until ASKED (the calls whose answer the caller still waits for) is empty:
    a use is looked for on every check, and nearly all of a long conversation has nothing of it (ki425)."""
    done, own = start, getattr(platform_reader(), "calls_of", None) if platform_reader() else None
    for spot, _ in spots(path, [word], start, length(path)):
        if spot < done:
            continue
        for at, raw in lines_from(path, max(done, line_at(path, spot)[0])):
            if at > spot and not asked:
                break
            done = at + len(raw)
            if own or b'"api-request-blob"' not in raw[:400] and (b'"tool_use"' in raw or b'"tool_result"' in raw):
                yield from calls_of_line(raw, own)


def words_of(entry):
    """What an entry says, whoever wrote it: the user's message, the assistant's text, a question card with its options."""
    said = spoken(entry)
    if said:
        return said["text"]
    if hasattr(platform_reader(), "words_of"):
        return platform_reader().words_of(entry)
    message = entry.get("message") if isinstance(entry.get("message"), dict) else entry
    out = [text_of(message.get("content"))]
    for part in message.get("content") if isinstance(message.get("content"), list) else []:
        if isinstance(part, dict) and part.get("type") == "tool_use" and "question" in json.dumps(list(part.get("input") or {})):
            out.append(json.dumps(part["input"], ensure_ascii=False))
    return "\n".join(x for x in out if x)


def cited(record, path):
    """The entry a citation {"id", "offset", "sha"} points at: at its place, else looked for once. NoConsent when it is not
    there or says something else now."""
    try:
        offset, raw = line_at(path, record["offset"]) if record["offset"] < length(path) else (None, b"")
    except OSError as error:
        raise NoConsent(f"讀不到對話紀錄（{unread_why(error)}）") from None
    entry = entry_of(raw) if offset == record["offset"] else None
    if not entry or not (entry.get("uuid") == record["id"] or same_id(entry, record["id"])):
        found = find(path, record["id"])
        if found is None:
            raise NoConsent(f"對話紀錄裡找不到訊息 {record['id']}：請重新記錄（{called()} messages，再 grant）")
        record["offset"], raw = found
        entry = entry_of(raw)
    if digest(words_of(entry)) != record["sha"]:
        raise NoConsent(f"訊息 {record['id']} 的文字和記錄的不同：請重新記錄")
    return entry


# ---- where the records are ----

def git_folder(folder):
    """The common git folder of FOLDER, read from its files: a git call that a busy PC made too slow gave no answer, the record
    was then looked for in another place and a yes the user had given did not count. git is asked for the rest."""
    if not any(os.environ.get(name) for name in ("GIT_DIR", "GIT_COMMON_DIR")):
        common = _load("_runtime").git_folders(folder)[1]
        if common is not None and (common / "HEAD").is_file() and (common / "objects").is_dir():
            return pathlib.Path(os.path.realpath(common))
        here = pathlib.Path(folder).resolve()
        if not any((p / ".git").exists() or (p / "HEAD").is_file() and (p / "objects").is_dir() for p in (here, *here.parents)):
            return None  # no .git and no bare repository above it: git has nothing to say, and every hook call paid for asking (KI-387)
    try:
        done = subprocess.run(["git", "-C", str(folder), "rev-parse", "--path-format=absolute", "--git-common-dir"],
                              capture_output=True, timeout=10)
    except (OSError, subprocess.SubprocessError):
        return None
    out = done.stdout.decode("utf-8", "replace").strip()
    return pathlib.Path(out) if done.returncode == 0 and out else None


def home(folder):
    """The folder the records of FOLDER's project are in."""
    common = git_folder(folder)
    if common:
        TOPS.setdefault(common / FOLDER, {})[str(folder)] = True
        return common / FOLDER
    place, passed = _runtime().state_home(folder) / FOLDER, _runtime().project_state(folder, passed=True)
    if passed:
        PASSED[place] = passed / FOLDER
    return place


def places(cwd, *others):
    """Every folder to look in or write to: the project's, and that of the repository the command works on."""
    return list(dict.fromkeys(home(f) for f in (cwd, *others) if f and os.path.isdir(f)))


def read_file(path):
    try:
        data = json.loads(pathlib.Path(path).read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return None
    if not isinstance(data, dict) or not isinstance(data.get("grants"), list):
        return None
    data.setdefault("seen", {})  # a book of 5.1.0 has none
    return data


def write_file(path, data):
    path = pathlib.Path(path)
    path.parent.mkdir(parents=True, exist_ok=True)
    _load("_common").write_json_atomic(path, data)


# 6.0.0 (KI-440): a sandbox may keep .git read-only (Codex, workspace-write). The record is then written beside it, in the state folder of the
# project. Every worker can write there, so nothing there is believed that lets something through, unless the conversation of the record shows
# that this program was run and printed the mark of it; what stops something counts as it stands.
TOPS = {}  # {records folder in a .git: {a folder it was asked for: True}}
PASSED = {}  # KI-521: {records folder: that of a DIRECTOR above it that is not taken for its project any more}: read, never written, and only what stops counts
ASIDE = []  # what this process had to write beside .git
RAN_IN = []  # the conversation the hook was called from: a record of another one may have been made there
PROOF = 8 * CHUNK  # how much of a conversation is looked through for one mark
MARKED = "紀錄印"
MOVES = {"id", "state", "first", "used", "spent", "held", "call", "ready", "last", "back", "stopped", "swept"}  # what changes in a grant after it was recorded


ENDS = (*ANSWERS[1:], "done")  # how the director ends a yes


class NoRoom(OSError):
    """A record can be written nowhere: not in .git and not in the state folder."""


def no_room(where=""):
    return (f"這裡寫不進去，記不下同意：.git 和專案的狀態資料夾都不行（{where}）。給這個對話寫入專案資料夾的權限，或告訴使用者、請他自己執行這一步；"
            "換寫法或再記一次都沒有用")


def no_way(error):
    """What to say of a PermissionError: KI-576: a conversation the sandbox of the platform does not let this program read is no folder it cannot write in."""
    where = str(error.filename or "")
    if not where or {".git", FOLDER, _runtime().STATE_DIR_NAME} & set(pathlib.PurePath(where).parts):
        return no_room(where or error)
    return (f"讀不到這一份紀錄：{where}（{type(error).__name__}，平台的沙箱可能不讓讀）。在沙箱外把同一行再跑一次；還是不行，就告訴使用者這一步還沒記下、卡在哪一份")


@functools.lru_cache(maxsize=1)
def _runtime():
    return _load("_runtime")


def stand_ins(place, write=False):
    """The folders that stand in for PLACE, a records folder in a .git: in the state folder of the main checkout, of the checkout that was asked
    about and of the other worktrees (WRITE: only of the first two). [] for a records folder that is in a state folder itself."""
    place = pathlib.Path(place)
    common, runtime = place.parent, _runtime()
    if not (common / "HEAD").is_file():
        return []
    tops = [common.parent] if common.name == ".git" else []
    tops += [runtime.git_folders(folder)[0] for folder in TOPS.get(place, ())]
    for mark in () if write else sorted(common.glob("worktrees/*/gitdir")):
        text = read_text(mark)
        tops += [(mark.parent / text.strip()).parent] if text and text.strip() else []
    out = []
    for top in dict.fromkeys(pathlib.Path(os.path.realpath(top)) for top in tops if top):
        own = runtime.project_state(top) if top.is_dir() else None
        out += [state / FOLDER for state in (own, top / runtime.STATE_DIR_NAME) if state]
        if write and own:
            out.pop()
    return list(dict.fromkeys(out))


def cannot_write(folder):
    """The OSError of making a file in FOLDER, or None. It is tried: on Windows os.access() says yes about a folder whose rights say no, and
    tempfile then goes on trying names without an end."""
    new = not folder.exists()
    try:
        folder.mkdir(parents=True, exist_ok=True)
        probe = folder / f".dw-try-{os.getpid()}-{time.monotonic_ns()}"
        os.close(os.open(probe, os.O_CREAT | os.O_EXCL | os.O_WRONLY))
        os.remove(probe)
    except OSError as error:
        if new:  # an administrator of Windows may make a folder where no file can be written: no empty one is left
            with contextlib.suppress(OSError):
                folder.rmdir()  # only an empty folder goes
        return error
    return None


def put(place, name, write):
    """write(path, beside) for NAME in the records folder PLACE, else in the first folder that stands in for it (BESIDE is then true).
    -> the path. The OSError of PLACE when there is no room anywhere."""
    place, first = pathlib.Path(place), None
    for beside, find in ((False, lambda: [place]), (True, lambda: stand_ins(place, True))):
        for spot in find():
            path = spot / name
            try:
                if beside:
                    _runtime().ready_state_dir(spot.parent)
                error = cannot_write(path.parent)
                if error is None:
                    write(path, beside)
                    ASIDE.extend([path] if beside else [])
                    return path
            except OSError as failed:
                error = failed
            first = first or error
    raise NoRoom(no_room(place)) from first


def full_house(place):
    """Can a record of PLACE be written nowhere? Asked of the folders that are there: nothing is made by asking."""
    def shut(folder):
        return cannot_write(next(p for p in (folder, *folder.parents) if p.is_dir())) is not None
    return shut(pathlib.Path(place)) and all(shut(spot) for spot in stand_ins(place, True))


def seal(session, *what):
    """The mark of a record: it is printed when the record is made beside .git and looked for in the conversation when it is used."""
    return digest(json.dumps([session, *what], ensure_ascii=False, sort_keys=True))[:20]


def seal_of(session, grant):
    """The mark of a grant: everything the director recorded, without what changes later and without the place of a message."""
    flat = lambda cite: {k: v for k, v in cite.items() if k != "offset"}  # noqa: E731
    return seal(session, "grant", dict({k: v for k, v in grant.items() if k not in MOVES}, message=flat(grant["message"]), context=[flat(c) for c in grant["context"]]))


def seal_line(mark):
    """What a command prints about a record it had to write beside .git; "" when it did not."""
    return "" if not ASIDE else (f"\n  {MARKED} {mark}\n  .git 寫不進去，改記在 {ASIDE[-1].parent}。上面那行是這筆紀錄的憑據，要留在輸出裡（不要接 head、tail）")


_PRINTED = {}


def run_printed(mark, place, start, stop, verb=""):
    """Is MARK in the answer to a run of this program, between these bytes of the conversation PLACE? A worker's text about it and a file that
    says so are no run. VERB: only a run of this one counts (one that records no yes, `checked`)."""
    names, guard, asked = {"consent.py", pathlib.Path(command()[0]).name}, line_reader(), {}
    for one in calls_in(place, line_at(place, max(0, start))[0], stop=stop):
        given = one.get("input") if isinstance(one.get("input"), dict) else {}
        if "name" in one and isinstance(given.get("command"), str) and any(name in given["command"] for name in names):
            asked[one.get("id")] = given["command"]
        elif "name" not in one and f"{MARKED} {mark}" in str(one.get("text") or "") and any(
                ran_verb(guard, asked.get(one.get("id"), ""), shell, verb) if verb else guard.consent_run(asked.get(one.get("id"), ""), shell) for shell in ("bash", "powershell")):
            return True
    return False


def ran_verb(guard, line, shell, verb):
    try:
        return any((guard.consent_words(name, args) or [""])[0] == verb for name, args in guard.simple_commands(line, shell))
    except Exception:  # noqa: BLE001 - a line nobody can read is no run
        return False


def printed(mark, size, path, by=None):
    """Did a run of this program print MARK in the conversation PATH (about SIZE bytes long at that time), or in the one it was run from
    (BY, RAN_IN) when the user himself writes there?"""
    places = [(path, size if type(size) is int and size >= 0 else None)]
    try:
        places += [(str(transcript_of(by)), None)] if by else []
    except (NoConsent, OSError):
        pass
    for place, at in dict.fromkeys(places + [(p, None) for p in RAN_IN]):
        if (mark, place) in _PRINTED:
            return True
        try:
            if real(place) != real(path) and not user_wrote(place):
                continue
            start = max(0, length(place) - PROOF if at is None else at - CHUNK // 8)
            if run_printed(mark, place, start, start + PROOF + CHUNK):
                _PRINTED[mark, place] = True
                return True
        except (NoConsent, OSError):
            continue
    return False


def seen_run(mark, path, by=None, start=0):
    """KI-586: did a run of this program print MARK anywhere in the conversation PATH from byte START on, or in the one it was run from (printed())?"""
    places = [(str(path), start)]
    with contextlib.suppress(NoConsent, OSError):
        places += [(str(transcript_of(by)), 0)] if by else []
    for place, first in dict.fromkeys(places + [(p, 0) for p in RAN_IN]):
        if (mark, place) in _PRINTED:
            return True
        with contextlib.suppress(NoConsent, OSError):
            if real(place) != real(path) and not user_wrote(place):
                continue
            size = length(place)
            for at, _ in spots(place, [mark.encode()], first if first < size else 0, size):
                if any(run_printed(mark, place, at - back, at + 1) for back in (4096, CHUNK // 32, CHUNK)):  # what was run stands right before it, mostly
                    _PRINTED[mark, place] = True
                    return True
    return False


SAME_THING = ("kind", "gone", "hard", "repo", "remote", "url", "names", "args", "head")  # what an action is, whatever stands there now


def recorded_line(book, grant):
    """Is this lasting yes the one the conversation shows a run of `grant` record, when its mark is not there (6.0.1 printed none; an output may have been
    cut)? The line GRANTED that run printed names the action and says that it is a lasting one; the action is worked out from that line again, now, and
    must be the one of the record. Which repository it was for stands in no such line: its folder must be named in that run or in where it was run."""
    action, path = grant["action"], book["transcript"]
    if not grant.get("always") or any(grant.get(key) for key in ("times", "limit", "field", "after", "ready")) or type(grant.get("size")) is not int:
        return False
    guard, line = line_reader(), f"CONSENT: GRANTED {grant['id']} {action.get('text')}（以後都算"
    names = {pathlib.Path(action["folder"]).name, *(p.name for p in [pathlib.Path(action["repo"] or "").parent] if action.get("repo"))} - {""}
    head, size = f"CONSENT: GRANTED {grant['id']} ".encode(), length(path)
    for at, _ in spots(path, [head], max(0, min(grant["size"], size) - CHUNK // 8), min(size, grant["size"] + PROOF)):
        asked = {}
        for one in calls_in(path, line_at(path, max(0, at - CHUNK // 8))[0], stop=at + 1):
            given = one.get("input") if isinstance(one.get("input"), dict) else {}
            if "name" in one:
                asked[one.get("id")] = (str(given.get("command") or ""), str(one.get("cwd") or ""))
                continue
            command, cwd = asked.get(one.get("id"), ("", ""))
            said = str(one.get("text") or "")
            if line not in said or MARKED in said.partition(line)[2].partition("CONSENT: GRANTED")[0]:
                continue  # not this one; or its mark was printed, and it is another one than that of the record
            if not any(guard.consent_run(command, shell) for shell in ("bash", "powershell")):
                continue
            if action.get("repo") and not any(re.search(rf"(?<![\w.-]){re.escape(n)}(?![\w-])", x) for n in names for x in (command, cwd, said)):
                continue
            now = resolve(shlex.split(str(action["text"])), action["folder"])
            return all(now.get(key) == action.get(key) for key in SAME_THING) and not (action.get("remote") and remote_changed(path, at))
    return False


def proved(book, grant):
    """KI-586: "" when the conversation shows that GRANT was recorded as it stands there now, else why it does not count. Its file in .git can be written by
    whoever can run a command: the action, how often, up to how much, until when and "lasting" were believed as they stood. What a platform records by
    itself (own_kind) has no run: it counts for the one thing it is, once, on the words he said when the conversation says he said them."""
    session, path = book["session"], book["transcript"]
    place = grant["message"].get("offset")
    try:
        length(path)
    except OSError as error:
        return f"讀不到對話紀錄（{unread_why(error)}），看不出這個同意是怎麼登記的，所以不算"
    try:
        if seen_run(seal_of(session, grant), path, grant.get("by"), place if type(place) is int and place >= 0 else 0):
            return ""
        next(calls_in(path, line_at(path, max(0, length(path) - CHUNK // 8))[0]), None)  # NotRead when nobody can tell what ran here
        if grant["action"]["kind"] in OWN_KINDS and grant["action"]["kind"] != STOP_REMINDS:
            said = spoken(cited(grant["message"], path))
            if said and said["at"] == grant["message"].get("at") and not any(grant.get(key) for key in ("always", "times", "limit", "after")):
                return ""
        elif recorded_line(book, grant):
            return ""
    except NotRead as error:
        return f"這個同意（{grant['id']}）不算：{error}，看不出登記它的那一次執行。這一步請使用者自己執行"
    except (NoConsent, OSError, ValueError, LookupError, TypeError):
        pass
    head, words = f"這個同意（{grant['id']}）和對話裡登記它的那一次執行對不上（紀錄被改過，或那次的輸出被截掉），所以不算。", recorded_words(book, grant)
    if not words:
        return head + f"找不到那一次執行，看不出當初記的是什麼：總監看使用者的原話（{called()} show {shown(str(grant['message'].get('id')), 60)}），照他同意的那件事重新記錄；不用再問使用者"
    return head + f"總監照當初那次重新記錄，輸出留完整，不用再問使用者：\n  {run_line()} {_load('_common').shell_words(words)}\n"


def recorded_words(book, grant):
    """The words of the run of `grant` that recorded this one, from the conversation and never from the record, which may name another action now:
    [] when no such run is there, or two that differ. With --session: the line works from another conversation too."""
    path, head, guard, asked, found = book["transcript"], f"CONSENT: GRANTED {grant['id']} ", line_reader(), {}, []
    try:
        for at, _ in spots(path, [head.encode()], 0, length(path)):
            for one in calls_in(path, line_at(path, max(0, at - CHUNK // 8))[0], stop=at + 1):
                given = one.get("input") if isinstance(one.get("input"), dict) else {}
                if "name" in one:
                    asked[one.get("id")] = str(given.get("command") or "")
                elif head in str(one.get("text") or ""):
                    for shell in ("bash", "powershell"):
                        runs = [w for name, args in guard.simple_commands(asked.get(one.get("id"), ""), shell) if (w := guard.consent_words(name, args) or [""])[0] == "grant"]
                        if len(runs) == 1 and not re.search(r"[$`]", " ".join(map(str, runs[0]))):
                            found.append([str(w) for w in runs[0]])
                            break
    except (NoConsent, OSError, ValueError, LookupError, TypeError):
        return []
    if not found or any(w != found[0] for w in found):
        return []
    words = found[0]
    return words if "--session" in words or "--transcript" in words else ["grant", "--session", str(book["session"]), *words[1:]]


def lasting_yes(folder, line):
    """Is LINE what an open lasting yes of this project was given for, written in another way (git push -u origin topic, git push origin topic)?"""
    grants = [g for b in books(places(str(folder))) for g in b["grants"] if g["state"] == "open" and g.get("always")]
    if not grants:
        return False
    now = resolve(shlex.split(line), str(folder))
    return any(all(now.get(key) == g["action"].get(key) for key in SAME_THING if key != "head") for g in grants)


def end_mark(session, grant, state):
    """What the run that ends GRANT prints. It is made of the grant alone, so it can be looked for when the record of the end is gone; a new yes is
    another grant and has another one."""
    return seal(session, "end", seal_of(session, grant), state)


def spots(path, words, start, stop):
    """(byte offset, word) of each of WORDS, all of one length, between these bytes of a file."""
    keep, buffer = len(next(iter(words))) - 1, bytearray(CHUNK // 8)  # one buffer, filled again and never copied: half the time of a new one each time (ki425)
    view, held = memoryview(buffer), 0
    with open(place_of(path), "rb", buffering=0) as fh:
        fh.seek(start)
        while start < stop:
            got = fh.readinto(view[held:held + min(len(buffer) - held, stop - start)])
            if not got:
                return
            base, end = start - held, held + got
            for word in words:
                at = buffer.find(word, 0, end)
                while at >= 0:
                    yield base + at, word
                    at = buffer.find(word, at + 1, end)
            held, start = min(keep, end), start + got
            view[:held] = bytes(view[end - held:end])


def ended_there(book, grant, source):
    """The state in which a run of this program left GRANT, looked up in the conversations and not in the record, or "" (KI-440: the end written
    beside .git can be deleted or changed back by anybody). It is looked for in the conversation of the grant, the one the hook was called from and
    those a lasting yes was asked about in. NoConsent when the first cannot be read: a yes nobody can look up is none."""
    session, own = book["session"], str(book["transcript"])
    marks, files = {end_mark(session, grant, state).encode(): state for state in ENDS}, {own: own, **({source: source} if source else {})}
    for name in dict.fromkeys([grant.get("by"), *(grant.get("for") or {}), *(book.get("others") or {})]):
        try:
            files.setdefault(str(transcript_of(name)), name) if name else None
        except (NoConsent, OSError):
            pass  # the host does not keep it any more
    swept = grant["swept"] = dict(grant.get("swept") or {})  # how far that was done, in the .git record only
    for place in files:
        try:
            stop = line_at(place, length(place))[0]
            start, before = swept.pop(place, None) or (0, "")
            start = start if start <= stop and mark(place, start) == before else 0
            for at, word in spots(place, marks, start, stop):
                try:
                    found = run_printed(word.decode(), place, at - CHUNK, at + 1)
                except NoConsent:
                    found = True  # the mark is there and nobody can tell who printed it
                if found:
                    grant["state"] = marks[word]
                    return grant["state"]
            swept[place] = [stop, mark(place, stop)]
        except OSError as error:
            if place == own:
                raise NoConsent(f"讀不到對話紀錄（{unread_why(error)}），看不出這個同意後來有沒有取消，所以不算") from None
    grant["swept"] = dict(list(swept.items())[-HEARD:])
    return ""


def used_there(book, grant):
    """Add to GRANT the uses the conversation shows: the record of a use stands where anybody can take it out (KI-586: in .git too). Where .git can be
    written the hook has counted each use already, so only a command that is this very one is taken for a use, not a line that names it."""
    if grant.get("always") and not grant.get("limit"):
        return
    loose = "unproven" in book or any(cannot_write(pathlib.Path(p)) for p in book["places"])
    path, size, action = book["transcript"], grant.get("size"), grant["action"]
    asked, when, cost = {}, [], 0
    text = re.compile(r"(?<!-- )" + re.escape(" ".join(str(action.get("text") or "").split())))  # after "-- " it is the run that recorded it
    try:
        start = line_at(path, size)[0] if type(size) is int and 0 <= size <= length(path) else 0
        word = max(re.findall(r"[\w.-]+", action["names"][0] if action["kind"] == "mcp" else str(action.get("text") or ""), re.A), key=len, default="").encode()
        for one in calls_near(path, start, word, asked) if word and (not platform_reader() or action["kind"] != "mcp" and hasattr(platform_reader(), "calls_of")) else calls_in(path, start):
            given = one.get("input") if isinstance(one.get("input"), dict) else {}
            if "name" in one:
                same = one["name"] == action["names"][0] and action.get("args") in (None, call_key(one["name"], given)) if action["kind"] == "mcp" \
                    else action.get("text") and text.search(" ".join(str(given.get("command") or "").split())) and (loose or runs_it(one, action["text"]))
                asked.update({one.get("id"): given} if same else {})
            elif one.get("id") in asked and one.get("failed") is not True and "BLOCKED by hook_guard" not in str(one.get("text") or ""):
                paid = asked.pop(one["id"]).get(grant.get("field"))
                when.append(one.get("at") or grant["at"])
                cost += paid if isinstance(paid, (int, float)) and not isinstance(paid, bool) else 0
    except OSError as error:
        raise NoConsent(f"讀不到對話紀錄（{unread_why(error)}），看不出這個同意用過沒有，所以不算") from None
    if when:
        if "first" not in (grant.get("held") or {"first": ""}):
            grant.pop("held")  # it says that this was only looked at, and it was done since
        stricter(grant, {"state": "open", "first": min(when, key=lambda at: _runtime().parse_iso(at) or datetime.datetime.now().astimezone()),
                         **({"used": len(when)} if grant.get("times") else {}), **({"spent": cost} if grant.get("limit") else {})}, False)


def runs_it(one, text):
    """Is TEXT, an action, one of the commands this call runs?"""
    try:
        return shlex.split(text) in ([name, *args] for name, args in line_reader().simple_commands(one["input"]["command"], "powershell" if one["name"] == "PowerShell" else "bash"))
    except Exception:  # noqa: BLE001 - not readable: the hook counted it when it let it through
        return False


def end_line(book, grant):
    """What the run that ended GRANT prints: the conversation then shows the end, whatever becomes of the record."""
    return f"\n  {grant['id']} 結束，{MARKED} {end_mark(book['session'], grant, grant['state'])}（這一行要留在輸出裡）"


def stricter(mine, other, newer):
    """MINE, a grant, with what its copy OTHER knows about its use and its end. NEWER: OTHER was written later."""
    parse = _runtime().parse_iso
    if mine["state"] == "open" and other["state"] != "open":
        mine.update({k: other[k] for k in ("state", "last", "back", "stopped") if k in other})
    elif withdrawn(other) is not None and withdrawn(mine) is None:  # taken back after it was used (KI-509)
        mine.update(last=other.get("last") or {"judgement": other["state"]}, back=other.get("back") or {})
    first = [x for x in (mine.get("first"), other.get("first")) if isinstance(x, str) and parse(x)]
    held = other.get("held") if newer and (other.get("held") or other.get("first")) else mine.get("held")
    if first:
        mine["first"] = min(first, key=parse)
        held = dict(held, first=mine["first"]) if held else held  # a look is no way to use a used yes again
    mine.pop("held", None)
    mine.update({"held": held} if held else {})
    for key in ("used", "spent"):
        if key in mine or key in other:
            mine[key] = max(mine.get(key) or 0, other.get(key) or 0)
    if mine.get("times") and (mine.get("used") or 0) >= mine["times"] and mine["state"] == "open":
        mine["state"] = "done"
    if other.get("call") and (newer or not mine.get("call")):
        mine["call"] = other["call"]


def fold(book, beside, folder):
    """BOOK (None: .git holds none of this conversation) with what its copy BESIDE .git says. See the top of this part: a grant, a "ready" and a
    message read count from there only with the run that made them; an end, a use and a no count as they stand. What has no such run (yet) is kept
    under "unproven" and goes back into that copy only."""
    session, out = beside["session"], json.loads(json.dumps(book)) if book else new_book(beside["session"], beside["transcript"], [folder])
    newer = len(beside["log"]) > len(out["log"])
    if newer and beside["transcript"] != out["transcript"] and same_host(beside["transcript"], out["transcript"]):
        out["transcript"], out["mark"] = beside["transcript"], ""  # the conversation goes on in another file
    out["places"] = list(dict.fromkeys(out["places"] + [p for p in beside["places"] if pathlib.Path(p).name == FOLDER]))
    path, left, fresh = out["transcript"], out.setdefault("unproven", {"grants": [], "log": []}), False
    mine, names = {seal_of(session, g): g for g in out["grants"]}, {}
    for other in beside["grants"]:
        mark = seal_of(session, other)
        if mark in mine:
            stricter(mine[mark], other, newer)
        elif not printed(mark, other.get("size"), path, other.get("by")):
            left["grants"].append(other)
            continue
        else:
            one = {k: v for k, v in other.items() if k not in ("ready", "swept")}
            if any(g["id"] == one["id"] for g in out["grants"]):
                one["id"] = f"G-{max(int(g['id'][2:]) for g in (*out['grants'], *beside['grants'])) + 1}"
            out["grants"].append(one)
            mine[mark], fresh = one, fresh or one["state"] == "open"
        names[other["id"]], now = mine[mark]["id"], other.get("ready")
        if now and now != mine[mark].get("ready") and (newer or not mine[mark].get("ready")) and printed(seal(session, "ready", mark, now), now.get("size"), path, now.get("by")):
            mine[mark]["ready"] = now
    known = [{k: v for k, v in row.items() if k != "ended"} for row in out["log"]]
    for row in beside["log"]:
        row = {k: names.get(v, v) if k in ("grant", "granted", "ready") and isinstance(v, str) else v for k, v in row.items()}
        if {k: v for k, v in row.items() if k != "ended"} in known:
            continue
        ids = [i for i in row.get("read") or () if i not in out["read"]]
        if ids and not printed(seal(session, "read", row["read"], row["cell"]), row.get("size"), path, row.get("by")):
            left["log"].append(row)
            continue
        out["read"].update({i: row["cell"] for i in ids})
        out["log"].append(row)
    out["log"].sort(key=lambda row: str(row.get("at") or ""))
    for name in (n for n in beside.get("others") or () if isinstance(n, str)):  # which conversations; what he said there is read again
        out.setdefault("others", {}).setdefault(name, {"looked": 0, "said": []})
    out["seen"] = {i: max(out["seen"].get(i, 0), beside["seen"].get(i, 0)) for i in {**out["seen"], **beside["seen"]}}
    if fresh or out["grants"] and out["looked"] is None:  # where the copy had read up to is not believed: all he said since the first open grant is looked up again
        out["looked"], out["mark"] = out["looked"] or 0, ""
        try:
            catch_up(out)
        except NoConsent:
            pass  # the question of the hook says so itself
    return out


def save(data):
    """The book of one conversation, in every place it is needed."""
    left = data.pop("unproven", None)

    def write(path, beside):
        write_file(path, dict(data, grants=[*data["grants"], *left["grants"]], log=[*data["log"], *left["log"]]) if beside and left else data)
    try:
        for place in data["places"]:
            put(place, f"{data['session']}.json", write)
    finally:
        data.update({"unproven": left} if left else {})


def books(folders):
    """The books in these folders and in those that stand in for them. One conversation has a book of its own in each repository it was first asked
    about there; the same book lies in every place it names. 6.1.0 (KI-565): two books of one conversation were taken for copies, and only the longer
    one was read: a yes for another repository was not found, and recording one could write over it."""
    out = {}  # the place a book was first found in, and its conversation -> the book

    def at(folder, session, beside=()):
        """The key of the book of this conversation that lies in FOLDER, or in one of the places a copy names."""
        spots = {os.path.normcase(str(p)) for p in (folder, *beside)}
        return next((key for key, book in out.items() if key[1] == session and spots & {key[0], *(os.path.normcase(str(p)) for p in book["places"])}),
                    (os.path.normcase(str(folder)), session))
    for folder in folders:
        for path in sorted(folder.glob("*.json")) if folder.is_dir() else []:
            data = read_file(path)
            key = at(folder, data.get("session"), data.get("places") or ()) if data else None
            if data and (key not in out or len(data["log"]) > len(out[key]["log"])):
                out[key] = data
    for folder, spare in ((folder, spare) for folder in folders for spare in stand_ins(folder)):
        for path in sorted(spare.glob("*.json")) if spare.is_dir() else []:
            data = read_file(path)
            try:
                if data:
                    key = at(folder, data["session"], [p for p in data["places"] if pathlib.Path(p).name == FOLDER])
                    out[key] = fold(out.get(key), data, folder)
            except (LookupError, TypeError, ValueError, AttributeError):
                pass  # not written by this program: it says nothing
    for folder in (f for f in folders if f in PASSED):
        for data in filter(None, map(read_file, sorted(PASSED[folder].glob("*.json")) if PASSED[folder].is_dir() else [])):
            with contextlib.suppress(LookupError, TypeError, ValueError, AttributeError):
                ended = [g if g["state"] != "open" else dict(g, state="done") for g in data["grants"] if g["state"] != "open" or g.get("first")]
                key = at(folder, data["session"])
                book = out.get(key) or new_book(data["session"], data["transcript"], [folder])
                mine = {seal_of(book["session"], g): g for g in book["grants"]}
                for grant in ended:  # what was used up or taken back there is no yes here
                    known = mine.get(seal_of(book["session"], grant))
                    if known:
                        stricter(known, grant, False)
                    else:
                        book["grants"].append(dict(grant, id=f"G-{max((int(g['id'][2:]) for g in book['grants']), default=0) + 1}"))
                    out[key] = book
    return list(out.values())


def lies(book, folder):
    return os.path.normcase(str(folder)) in {os.path.normcase(str(p)) for p in book["places"]}


def mark(path, offset):
    """What stands right before byte OFFSET, to see later whether the file is still the same up to there."""
    with open(place_of(path), "rb") as fh:
        fh.seek(max(0, offset - 400))
        return hashlib.sha256(fh.read(min(offset, 400))).hexdigest()[:16]


def with_context(path, offset, action, names):
    """6.2.0 (KI-656): the ids of the newest things said to him before byte OFFSET that together name all of NAMES, or []. Only what the director said to
    him or he said himself: a summary, a notice or the report of an agent is no list he was shown."""
    rest, out = list(names), []
    lines = [raw for at, raw in lines_from(path, line_at(path, max(0, offset - 8 * CHUNK))[0]) if at < offset and b'"api-request-blob"' not in raw[:400] and b'"tool_result"' not in raw]
    for raw in reversed(lines):
        entry = entry_of(raw)
        if not entry or not entry.get("uuid") or entry.get("isSidechain") or entry.get("isCompactSummary") or entry.get("type") != "assistant" and not (spoken(entry) or {}).get("sure"):
            continue
        text = words_of(entry)
        still = not_named(dict(action, names=rest), [text]) if text else rest
        if len(still) < len(rest):
            rest, out = still, [entry["uuid"], *out]
        if not rest:
            return out
        if len(out) == 3:
            break
    return []


def catch_up(book):
    """Read what was added to the conversation since the last look; the user's messages in it join the book."""
    path = book["transcript"]
    try:
        size = length(path)
    except OSError as error:
        raise NoConsent(f"讀不到對話紀錄（{unread_why(error)}）") from None
    if size < book["looked"] or mark(path, book["looked"]) != book.get("mark"):
        # compacted or continued: the place is not the one it was. Find the cited messages again and read on from the first
        rest = [g for g in book["grants"] if g["state"] == "open"]
        for g in rest:
            try:
                for record in (g["message"], *g["context"]):
                    cited(record, path)
            except NoConsent:
                g["state"] = "lost"  # not there any more, or another text: no yes; the other grants go on
        book["looked"], book["messages"] = min((g["message"]["offset"] for g in rest if g["state"] == "open"), default=size), []
    new, book["looked"] = said_since(path, book["looked"])
    book["mark"] = mark(path, book["looked"])
    known = {m["id"] for m in book["messages"]}
    merged = once(book["messages"] + [m for m in new if m["id"] not in known])
    changed = merged != book["messages"]
    book["messages"] = merged
    return changed


def unread(book, grant):
    """The user's messages after the one the grant rests on that the director has not read for it."""
    ids = {grant["message"]["id"], *(c["id"] for c in grant["context"])}
    done = set(book["read"])
    return [m for m in book["messages"] if m["offset"] > grant["message"]["offset"] and m["id"] not in ids
            and m["id"] not in done and m.get("was") not in done]


def pending(book):
    """Every message some open grant still waits for, oldest first."""
    found = {m["id"]: m for g in book["grants"] if g["state"] == "open" for m in unread(book, g)}
    return sorted(found.values(), key=lambda m: m["offset"])


# ---- the question the hook asks ----

class Listed(str):
    """The text of a list file: each of its lines is a name."""


def whole_name(text, word, path=False, folder=False):
    """WORD stands in TEXT as a whole name: main is not in main2, main/x or my-main. path: Windows compares without case. folder: ./old and
    old/ are old too, old/x is not. A name of one letter is also a word (a, "plan b"), so it counts only where it surely is a name: in
    quotes, as ./b, on its own line of a list, b/ on its own line (6.0.0)."""
    flat = lambda x: re.sub(r"\\+", "/", x)  # noqa: E731
    listed, text, word = isinstance(text, Listed), flat(text), flat(word)
    if not re.search(r"\w", word):
        return False  # a full stop, a slash or nothing at all stands in every text
    edge, case = "A-Za-z0-9_" if word.isascii() else r"\w", re.I if path and os.name == "nt" else 0
    here, end = (r"(?:\./)?", r"""(?:/(?=$|[\s。，、；：！？,;:!?)）」』】》"'`”’|>]|\.(?!\w)))?""") if folder else ("", "")
    name = here + re.escape(word) + end
    if max(len(re.sub(r"[\W_]", "", part)) for part in word.split("/")) < 2 and not re.match(r"[A-Za-z]:/", word):
        own = "" if listed else r"(?:[-*•]|\d+[.)、])[ \t]+"
        return bool(re.search(rf"""[`"'「『《【“‘]{name}[`"'」』》】”’]|^[ \t]*{own}{name}[ \t]*$""" + (
            rf"|^[ \t]*{re.escape(word)}/[ \t]*$|(?<![\w./#@-])\./{re.escape(word)}(?![\w/#@-]|\.\w)" if folder else ""), text, case | re.M))
    return bool(re.search(rf"(?<![{edge}./#@-])" + name + rf"(?![{edge}/#@-]|\.[A-Za-z0-9])", text, case))


def evidence(book, grant):
    """The texts a grant rests on, each checked against the transcript: the message, what it cites, its list file."""
    path = book["transcript"]
    entry = cited(grant["message"], path)
    said = spoken(entry)
    if not said or not said["sure"]:
        raise NoConsent(f"訊息 {grant['message']['id']} 不是使用者說的")
    from_him(said, grant["message"]["id"], path)
    texts = [words_of(entry)] + [words_of(cited(c, path)) for c in grant["context"]]
    if grant.get("list"):
        try:
            data = pathlib.Path(grant["list"]["path"]).read_bytes()
        except OSError as error:
            raise NoConsent(f"讀不到清單檔 {grant['list']['path']}（{type(error).__name__}）") from None
        if hashlib.sha256(data).hexdigest() != grant["list"]["sha"]:
            raise NoConsent(f"清單檔 {grant['list']['path']} 在核准後改過：把新的清單給使用者看，再重新記錄")
        if not any(whole_name(t, pathlib.Path(grant["list"]["path"]).name) for t in texts):
            raise NoConsent(f"引用的訊息都沒有提到清單檔 {pathlib.Path(grant['list']['path']).name}：請把提到它的那則也用 --context 帶上")
        texts.append(Listed(data.decode("utf-8-sig", "replace")))
    return texts


def fits(grant, action):
    """Is this the action of the grant? action: what hook_guard.consent_action gives. git branch -D (hard) needs a grant
    that says -D; -d stops by itself when commits would be lost."""
    mine = grant["action"]
    if grant.get("always") and mine.get("head") and action.get("head"):  # gh release create, each time with another version
        return mine["head"] == action["head"] and (mine["repo"] or mine["args"]) == (action["repo"] or action["args"])
    return all(mine.get(key) == action.get(key) for key in ("kind", "gone", "repo", "remote")) and mine.get("args") in (None, action.get("args")) \
        and set(action["names"]) <= set(mine["names"]) and (mine.get("hard") or not action.get("hard"))


def differs(grant, action):
    """What changed about the thing since the grant, or None."""
    mine = dict(grant["action"], **({"at": grant["ready"]["at"]} if grant.get("ready") else {}))
    if mine.get("url") != action.get("url"):
        return f"遠端 {action.get('remote')} 的網址在核准後改過（{mine.get('url')} -> {action.get('url')}）"
    moved = [n for n in action["names"] if (mine.get("at") or {}).get(n) != (action.get("at") or {}).get(n)]
    if moved and grant.get("ready"):
        return f"{'、'.join(moved)} 在檢查通過後又改過：再跑一次檢查，再記 {called()} ready {grant['id']} --ran <檢查指令>（不用再問使用者）"
    if moved and not grant.get("always"):
        return f"{'、'.join(moved)} 在使用者同意後多了新的提交，他看過的不是這一版：先告訴他多了什麼，他同意後再記一次"
    return None


def too_late(grant, now=None):
    """KI-418: why a yes for one time does not count any more, or ""."""
    if grant.get("always"):
        return ""
    parse = _load("_runtime").parse_iso
    now = now or datetime.datetime.now().astimezone()
    said, first = parse(grant["message"].get("at") or grant.get("at") or ""), parse(grant.get("first") or "")
    if grant.get("after") and not grant.get("ready"):
        return f"使用者說的是做完就發（{grant['id']}），還沒記檢查通過：檢查跑過後 {called()} ready {grant['id']} --ran <那個檢查指令裡的一段字>"
    if not grant.get("after") and (said is None or now - said > datetime.timedelta(hours=HOURS)):
        changed = unlike_then(grant, said)
        if changed:
            return changed
    if grant["action"]["kind"] != "mcp" and first is not None and now - first > datetime.timedelta(minutes=RETRY):
        return f"這個同意用過了（{grant['first']}）：同意一次只算一次，再問一次"
    return ""


def unlike_then(grant, said):
    """6.1.0 (KI-541): a yes he gave more than HOURS ago counts as long as the thing is what it was then: the commit of a push or a branch, the files of a
    deletion. Why it does not, or "". What nobody can compare (something published, paid, sent, a protection loosened) ends with the hours, as before."""
    action, made = grant["action"], _load("_runtime").parse_iso(grant.get("at") or "")
    old = f"使用者那句話超過 {HOURS} 小時了（{grant['message'].get('at') or '沒有時間'}），"
    again = "：把現在的狀況告訴他，他同意後再記一次。他說過以後都不用問的，用 --always 登記"
    files = [n for n in action["names"] if os.path.isabs(n)] if deletion(action) and action["kind"] in ("run", "worktree") else []
    if said is None or made is None or not (action["kind"] in ("push", "tag", "branch") or files or action["kind"] == "run" and action.get("at")):
        return old + "這一種看不出東西有沒有變" + again
    soon = made - said <= datetime.timedelta(hours=HOURS)
    since = (made if soon else said).timestamp()  # recorded in time: what stood there then. Recorded late: only what he can have seen
    if files:
        end = time.monotonic() + COMPARE
        for name in files:
            here, whole = inside(name, max(0, end - time.monotonic())) if os.path.isdir(name) and not os.path.islink(name) else ([""], True)
            for one in here:
                with contextlib.suppress(FileNotFoundError):
                    info = os.lstat(os.path.join(name, one) if one else name)
                    if max(info.st_mtime, info.st_ctime) > since + 2:
                        return old + f"{os.path.join(name, one) if one else name} 在那之後改過" + again
            if not whole:
                return old + f"{name} 裡的檔太多，看不出那之後有沒有改過" + again
    elif action["kind"] == "run":
        return "" if soon else old + "登記的時候已經看不出他當時看到的是什麼" + again
    elif not soon:
        guard = _load("hook_guard")
        for name, sha in (action.get("at") or {}).items():
            when = (guard.git_text(action["folder"], "log", "-1", "--format=%ct", sha) or "").strip() if sha else ""
            if not when.isdigit() or int(when) > since:
                return old + f"{name} 在那之後有新的提交（或看不出來）" + again
    return ""


def deletion(action):
    return action["kind"] in ("branch", "worktree") or bool(action.get("gone"))


def stands(action, name):
    """KI-580: (the ways to write this whole path from the top of the project and from the folder the command runs in, is it where it says).
    Both sides are compared as real places: below a link that leads elsewhere there is no such way, nor when the same words are another thing seen
    from the other folder."""
    here = action.get("folder")
    if not here or not os.path.isabs(name):
        return [], True
    top, place, ways, straight = _load("_runtime").git_folders(str(here))[0], real(name), [], True
    bases = [os.path.normpath(str(b)) for b in dict.fromkeys((str(top or here), str(here)))]
    for base in bases:
        full, low = os.path.normpath(name), os.path.normcase(base).rstrip("\\/") + os.sep
        if not os.path.normcase(full).startswith(low):
            continue
        way = full[len(low):]
        if real(base) / os.path.normcase(way) != place:
            straight = False
        elif not any(os.path.lexists(os.path.join(b, way)) and real(os.path.join(b, way)) != place for b in bases):
            ways.append(way.replace("\\", "/"))
    for word in (action.get("called") or {}).get(name, []):  # as the command writes it: the name may be the place its link leads to
        if not os.path.isabs(word) and re.search(r"[\\/]", word) and not re.search(r"[*?$%~]", word):
            straight = straight and os.path.normcase(os.path.normpath(os.path.join(real(here), word))) == str(place)
    return ways, straight


def only_one(top, name, place):
    """Is there no other file of this name in the project at TOP? Files git leaves out are not looked at; what git cannot say is no."""
    word = re.sub(r"([\[*?])", r"[\1]", name)
    found = _load("hook_guard").git_text(top, "-c", "core.quotepath=off", "ls-files", "-co", "-z", "--exclude-standard", "--", f":(glob{',icase' if os.name == 'nt' else ''})**/{word}")
    return found is not None and all(real(os.path.join(top, one)) == pathlib.Path(place) or not os.path.lexists(os.path.join(top, one)) for one in found.split("\0") if one)


def bare_counts(action, name):
    """KI-580: may the name of this file alone, without its folder, stand for it? Not below a link, and not when the project has another one. When git
    gives no answer (a busy PC), nothing is recorded; what was recorded was looked at then, so it still counts (`recorded`)."""
    here = action.get("folder")
    top = _load("_runtime").git_folders(str(here))[0] if here and os.path.isabs(name) and not os.path.isdir(name) else None
    if top is None:
        return True
    if not stands(action, name)[1] or real(name).parent == real(top):  # the file on top of the project is called so in full
        return stands(action, name)[1]
    try:
        return only_one(str(top), re.split(r"[\\/]", name.rstrip("\\/"))[-1], str(real(name)))
    except _load("hook_guard").GitSilent as error:
        if action.get("recorded"):
            return True
        raise NoConsent(f"git 沒有回答，看不出專案裡有沒有同名的檔，所以還沒記錄：再跑一次同一行。{error}") from None


def spelled(action, name):
    """[(a spelling of this target that counts as its name, compare it as a path)]. 6.0.0: of a folder only its name and its path are; `.`, `..`,
    `./`, `x/..`, `*`, `~` and `$PWD` say where somebody stands and stand in any text. A whole disk has none; the home folder and what it is in
    have only their full path."""
    ways, straight = stands(action, name)
    words = [name, *(w for w in (action.get("called") or {}).get(name, []) if straight or os.path.isabs(w)), *ways]  # below a link: only a whole path (KI-580)
    tree = action["kind"] == "worktree"
    if not os.path.isabs(name):
        return [(w, tree) for w in words]
    flat = lambda x: re.sub(r"^(?:\./+)+", "", re.sub(r"\\+", "/", x)).rstrip("/")  # noqa: E731
    full, mine = flat(name), flat(str(real(pathlib.Path.home())))
    if not full or re.fullmatch(r"[A-Za-z]:", full):
        return []
    if (mine + "/").lower().startswith(full.lower() + "/"):
        words = [name]
    own = full.rsplit("/", 1)[-1].lower()  # KI-437: '~$offer.docx' starts so because it is called so
    words = dict.fromkeys(w for w in map(flat, words) if re.search(r"\w", w.rsplit("/", 1)[-1]) and (w.lower() == own or not re.search(r"[*?$%~]", w[:1])))
    return [(w, tree or "/" in w) for w in words]  # Windows: Evidence/B.txt is evidence/b.txt; a bare name is compared as it is written


def own_way(action):
    """Does the project delete by another rule of its own? Then it is not asked for names here."""
    return bool(_load("_runtime").project_rule("delete_names", action.get("folder")))


def not_named(action, texts):
    """Names of a deletion that stand in none of the texts; none when the project deletes by another rule of its own."""
    if own_way(action):
        return []
    return [n for n in action["names"] if not any(whole_name(t, w, path, os.path.isabs(n)) and ("/" in w or bare_counts(action, n)) for w, path in spelled(action, n) for t in texts)]


def which_one(action, names, texts):
    """What to add when he did say a name, but it does not tell which file (KI-580)."""
    said = [n for n in names if any(whole_name(t, w, path, True) for w, path in spelled(action, n) if "/" not in w for t in texts)]
    return f"。他只說了檔名，專案裡還有同名的，或它在連結後面：問他是不是 {'、'.join(said)}" if said else ""


NOBODYS = {"__pycache__", ".pytest_cache", ".mypy_cache", ".ruff_cache", ".dw_state", FOLDER, ".dw_delete_guard.jsonl"}  # caches, and what DW itself writes when it asks
COMPARE = 6  # seconds the hook may look through the folders of one deletion


def inside(folder, seconds):
    """(the files under FOLDER by their paths in it, was all of it looked through), what is on top first. Links are not followed."""
    found, rows, end = [], [""], time.monotonic() + seconds
    for row in rows:
        if time.monotonic() > end:
            return found, False
        try:
            here = sorted(os.scandir(os.path.join(folder, row)), key=lambda e: e.name)
        except OSError:
            found.append(row + "?")  # cannot be read: the same mark both times
            continue
        for one in here:
            if one.name.lower() in NOBODYS:
                continue
            if one.is_dir(follow_symlinks=False):
                rows.append(row + one.name + "/")
            else:
                found.append(row + one.name)
    return found, True


def held_now(action, book):
    """{folder: {"files", "list", "whole"}} of the folders a deletion takes: what is in them when the yes is recorded. The names go into a file beside
    the book, called by its hash."""
    out = {}
    for name in (n for n in action["names"] if deletion(action) and os.path.isabs(n) and os.path.isdir(n)):
        files, whole = inside(name, 20 * COMPARE)
        text = json.dumps(files)
        for place in book["places"]:
            put(place, f"{LISTS}/{digest(text)}.json", lambda path, beside, text=text: _load("_common").write_text_atomic(path, text))
        out[name] = {"files": len(files), "list": digest(text), "whole": whole}
    return out


def came_since(grant, action, book):
    """What stops a deletion the user agreed to because of what is in its folders now, or "" (6.0.0): he agreed to what was there, one by one, so a
    file that came later is not his yes. A folder nobody can look through in time is compared as far as it goes, from the top."""
    end = time.monotonic() + COMPARE
    if own_way(action):
        return ""
    for name in (n for n in action["names"] if deletion(action) and os.path.isabs(n) and os.path.isdir(n)):
        held = (grant.get("holds") or {}).get(name)
        kept = next((t for t in (read_text(spot / LISTS / f"{held['list']}.json") for p in book["places"] for spot in (pathlib.Path(p), *stand_ins(p)))
                     if t and digest(t) == held["list"]), None) if held else None
        if kept is None:
            return (f"這個同意（{grant['id']}）沒有記下資料夾 {name} 裡有哪些檔，比不出後來有沒有多：用同一則訊息再記一次就好，不用再問使用者"
                    f"（{called()} grant --message {grant['message']['id']} -- 這個指令）")
        new = sorted(set(inside(name, max(0, end - time.monotonic()))[0]) - set(json.loads(kept))) if held["whole"] else []
        if new:
            return (f"資料夾 {name} 在使用者同意後多了 {len(new)} 個檔，不在他同意的範圍：{'、'.join(new[:8])}{'……' if len(new) > 8 else ''}。"
                    "先把多的搬到別處，再跑同一行（原本的同意還算）；要一起刪，先告訴他多了什麼，他同意後再記一次")
    return ""


def read_text(path):
    try:
        return pathlib.Path(path).read_text(encoding="utf-8")
    except (OSError, ValueError):
        return None


def who_names(path, offset, action, names):
    """[(id, text)] of the newest lines before byte OFFSET that name one of these, from the last 64 MB: what to cite."""
    found = []
    for at, raw in lines_from(path, line_at(path, max(0, offset - 8 * CHUNK))[0]):
        if at >= offset:
            break
        if b'"api-request-blob"' in raw[:400] or b'"tool_result"' in raw:
            continue
        entry = entry_of(raw)
        if not entry or not entry.get("uuid") or entry.get("isSidechain"):
            continue
        text = words_of(entry)
        if text and len(not_named(dict(action, names=names), [text])) < len(names):
            found.append((entry["uuid"], text))
    return found[-3:]


def real(path):
    """One spelling of a place on disk: links followed, one letter case where the disk has one."""
    return pathlib.Path(os.path.normcase(os.path.realpath(path)))


def host_projects():
    return pathlib.Path(os.environ.get("CLAUDE_CONFIG_DIR") or pathlib.Path.home() / ".claude") / "projects"


def same_host(kept, source):
    """Is KEPT, the conversation a yes was recorded from, one the host of this hook keeps? SOURCE is the transcript the hook was
    given. 6.0.0 (KI-380): both are compared as real places, and a project folder under projects/ that is a link (moved to
    another disk) counts with the folder it leads to: which links there are is the host's own listing, not a path somebody
    names. Any other place is still a file anybody can write. A platform's own reader answers for its own places (same_host)."""
    if hasattr(platform_reader(), "same_host"):
        return platform_reader().same_host(str(kept), str(source)) is True
    kept, given = real(kept), pathlib.Path(source)
    if kept.parent == real(source).parent:
        return True
    roots = lambda top: [real(root) for root in _load("hook_guard").transcript_roots(top)]
    top = next((p for p in given.parents if os.path.normcase(p.name) == "projects"), None)
    if top is not None:
        return real(top) in kept.parents or any(root in kept.parents for root in roots(top))
    known = roots(host_projects())  # the hook was given the real place of a linked folder
    return any(root in real(source).parents for root in known) and any(root in kept.parents for root in known)


def check(action, call, now=None):
    """(grant, "") when the user's words on record cover this action, else (None, why). The hook's question."""
    more = sends_more(action) if action["kind"] in ("push", "tag") and not action.get("gone") else ""
    if more:  # before anything is looked up: a yes for one time is not used up by it
        return None, more
    try:
        found, why = look_up(action, call, now) if action["kind"] != "mcp" else look_up_alone(action, call, now)
    except NoRoom as error:  # a use that cannot be written down would be a yes for ever
        return None, str(error)
    if found is None and why.startswith(NOTHING):
        shut = next((spot for spot in places(call.get("cwd") if isinstance(call.get("cwd"), str) else None, action.get("folder")) if full_house(spot)), None)
        why = no_room(shut) if shut else why
    if action["kind"] in ("push", "tag", "run") and not action.get("gone"):
        found, why = with_scope(action, call, found, why, now)
    return found, why


NOTHING = "沒有記錄使用者同意這個動作"


def look_up_alone(action, call, now=None):
    """look_up(), one at a time: a grant for one call must not serve two that start together."""
    audit = _load("audit_log")
    folder = home(action["folder"])
    if cannot_write(folder):
        spare = next((spot for spot in stand_ins(folder, True) if cannot_write(spot) is None), None)
        if spare is None:
            raise NoRoom(no_room(folder))
        folder = spare
    try:
        folder.mkdir(parents=True, exist_ok=True)
        with audit.locked(folder / "tools"):
            return look_up(action, call, now)
    except NoRoom:
        raise
    except (audit.AuditError, OSError) as error:
        return None, f"同意的紀錄現在讀不到（{type(error).__name__}）：再試一次"


def talk_in(book, source):
    """What he said in SOURCE, a conversation that is not the one of BOOK: kept in BOOK and read on from where the last look ended."""
    talk = book.setdefault("others", {}).setdefault(pathlib.Path(source).stem, {"looked": 0, "said": []})
    if talk["looked"] > length(source) or talk["looked"] and mark(source, talk["looked"]) != talk.get("mark"):
        talk.update(looked=0, said=[])
    new, talk["looked"] = said_since(source, talk["looked"]) if talk["looked"] else said_back(source, HEARD)
    talk["mark"], talk["said"] = mark(source, talk["looked"]), once(talk["said"] + new)[-HEARD:]
    return talk


def elsewhere(book, grant, call):
    """6.0.0 (KI-418): why this grant, given in the conversation of BOOK, does not count in the one CALL comes from, or "". Only what
    the user himself wrote there is looked at, never what it means: the dispatch of a worker is not his, and is no yes (as in 5.1.0)."""
    source = call["transcript_path"]
    if real(source) == real(book["transcript"]):
        return ""
    name, talk = pathlib.Path(source).stem, talk_in(book, source)
    since = _load("_runtime").parse_iso(grant["message"].get("at") or "")
    copied = {m["id"] for m in talk["said"]} & {grant["message"]["id"]}  # the same conversation, continued in another file
    if copied:
        first = next(m["offset"] for m in talk["said"] if m["id"] in copied)
        later = [m for m in talk["said"] if m["offset"] > first and m["id"] not in book["read"]]
    elif grant.get("always"):
        later = [m for m in talk["said"] if m["id"] not in book["read"] and (since is None or (_load("_runtime").parse_iso(m.get("at") or "") or since) >= since)]
    elif name in (grant.get("for") or {}):
        later = [m for m in talk["said"] if m["offset"] >= grant["for"][name] and m["id"] not in book["read"]]
    else:
        later = talk["said"]
        if not later:  # a worker's conversation: he wrote nothing there, so nothing there is his yes
            return (f"這個同意（{grant['id']}）是使用者在別的對話說的，只算那個對話；他沒有在這個對話說過話，工作線不能拿來用。"
                    "不要換寫法再試：回報總監，由使用者說話的那個對話執行")
    if not later:
        return ""  # all of it is read
    lines = "\n".join(f"  [{m['id']}] {m.get('at') or ''} {piece(book['seen'], m['id'], m['text'], not call.get('agent_id'))}{look_too(m)}" for m in later[-12:])
    more = f"（前面還有 {len(later) - 12} 則）\n" if len(later) > 12 else ""
    left = unseen(book["seen"], {m["id"]: m["text"] for m in later})
    newer = sum(1 for m in later if since is None or (_load("_runtime").parse_iso(m.get("at") or "") or since) >= since)
    if grant.get("always"):
        folder = at_home(book, grant)
        return (f"使用者登記過以後不用問（{grant['id']}），但他在這個對話說了 {len(later)} 則話，先讀完再做：\n{more}{lines}\n"
                + (f"有 {sum(left.values())} 句沒顯示：{called()} show {next(iter(left))} --session {name}{folder}\n" if left else "")
                + f"讀完記一格：{called()} read --session {book['session']}{folder} --upto {later[-1]['id']} --verdict 沒收回（和登記的不衝突）／不同意／不確定。後兩種：{ASK_AGAIN}")
    where = f"--session {name} --transcript \"{source.replace(chr(92), '/')}\""
    return (f"這個同意（{grant['id']}，「{shown((grant.get('cell') or {}).get('words') or grant['message']['text'], 120)}」）是在別的對話記的，使用者在這個對話也說過話"
            f"（{len(later)} 則，{newer} 則在同意之後），不能直接拿來用。他在這裡說的：\n{more}{lines}\n" + (f"有 {sum(left.values())} 句沒顯示：{called()} show {next(iter(left))} {where}\n" if left else "")
            + f"總監讀完：他在這裡同意的，用這裡的訊息記（{called()} grant {where} --message <編號> -- <指令>）；這裡的話和這件事無關，在記同意的對話再記一次並加 --for {name}。"
              f"不同意、不確定：{ASK_AGAIN}")


LOOKING = ("Read", "Grep", "Glob", "LS", "TodoWrite")


def only_checks(given, cwd):
    """Is this command one run of a guard or a consent program of this pack and nothing else? Then it did not do what it was asked about."""
    guard, line = _load("hook_guard"), given.get("command")
    if not isinstance(line, str) or re.search(r"[;&|<>`\n]|\$\(", re.sub(r"'[^']*'|\"[^\"`$]*\"", "", line)):
        return False
    found = [words for _, words in guard.parse_seps(line, "bash" if "\\" not in line else "powershell")]
    file = next((w for w in found[0][1:] if not w.startswith("-") and w != "utf8"), "") if len(found) == 1 and re.fullmatch(
        r"(?i)(?:.*[\\/])?(?:python[\d.]*|py)(?:\.exe)?", str(found[0][0])) else ""
    return re.search(r"(?:consent|guard)\.py$", file) is not None and real(HERE.parent) in real(pathlib.Path(cwd or ".", file)).parents


def looked_at(book, grant, action, call):
    """What is left of an earlier look (call["look"]: a platform that asks before it does the thing, 6.0.0) at this very action, or None. The one that
    does it takes it. A second look takes it only while the conversation shows that nothing else ran in between; else the first look was the use."""
    held = grant.get("held")
    if not held or held["names"] != list(action["names"]):
        return None
    if not call.get("look"):
        return held
    try:
        ran = [c for c in calls_in(held["transcript"], held["size"]) if "name" in c]
        clean = held["transcript"] == call["transcript_path"] and all(c["name"] in LOOKING or only_checks(c.get("input") or {}, c.get("cwd") or call.get("cwd")) for c in ran)
    except (NoConsent, OSError, AttributeError):
        clean = False
    if clean:
        return held
    grant.pop("held")
    grant.setdefault("first", held["at"])
    grant["spent"] = grant.get("spent", 0) + held["cost"] if "cost" in held else grant.get("spent", 0)
    if grant.get("times"):
        grant["used"] = grant.get("used", 0) + 1
        grant["state"] = "done" if grant["used"] >= grant["times"] else "open"
    return None


def over(grant):
    """Why a grant whose end only the conversation shows is no yes."""
    return f"這個同意（{grant['id']}）已經結束（{grant['state']}）：對話紀錄裡有總監記下結束的那一次執行。不照做：{ASK_AGAIN}（新的 grant）"


def keep_end(book):
    """save() of a book in which something ended; the answer is no whether it can be written or not."""
    try:
        save(book)
    except NoRoom:
        pass


def look_up(action, call, now=None):
    """What check() asks. call["look"] true: it is only asked whether this may run, by a platform that asks again when it runs or has nothing that
    does; the use is not taken then (looked_at)."""
    source = call.get("transcript_path")
    if not isinstance(source, str) or not os.path.isfile(source):
        return None, ("TRANSCRIPT_UNREADABLE 這個平台沒有給對話紀錄，程式查不到使用者的話：這一步救不回來，先問使用者一次，再請他自己執行")
    cwd = call.get("cwd") if isinstance(call.get("cwd"), str) else None
    why = NOTHING + ("" if action["kind"] == "mcp" else f"：使用者說過的話，用 {called()} messages 找到那則的編號，再 {called()} grant --message 編號 -- 這個指令")
    ident, RAN_IN[:] = call.get("tool_use_id"), [source]
    for book in books(places(cwd, action.get("folder"))):
        if not same_host(book["transcript"], source):  # not a conversation of this host: a file anybody can write is no transcript
            if platform_reader() and any(g["state"] == "open" and fits(g, action) for g in book["grants"]):
                why += f"。有一筆同意記在另一個資料夾的對話（{book['transcript']}），認不出那是不是這個平台自己的紀錄，所以沒有算"
            continue
        if any(isinstance(g.get("action"), dict) and g["action"].get("text") == action.get("text") for g in (book.get("unproven") or {}).get("grants", ())):
            why = (f"有一筆這個動作的同意記在 {_load('_runtime').STATE_DIR_NAME}（那時 .git 寫不進去），可是對話紀錄裡找不到記它的那一次執行，所以沒有算："
                   f"總監用同一則訊息再記一次，輸出要完整（{called()} grant --message 編號 -- 這個指令）")
        ended = next((g for g in reversed(book["grants"]) if fits(g, action)), None)
        if ended and ended["state"] in ANSWERS[1:] and ended.get("last"):
            why = f"總監讀過使用者後來的話，記的是{cell_line(ended['last'])}。不照做：{ASK_AGAIN}（新的 grant）"
            if ended["last"].get("from"):
                why = f"使用者在別的對話{'收回了' if ended['state'] == ANSWERS[1] else '又提到'}這個同意（{ended['id']}，對話 {ended['last']['from']}）。{why}"
            if "unproven" in book:  # the copy beside .git may be deleted by anybody: his no is written into .git as soon as it can be
                keep_end(book)
        elif ended and ended["state"] in ANSWERS[1:]:
            why = over(ended)
        elif ended and ended["state"] == STOPPED:
            why = (f"他說過以後都不用問，但專案{ended['stopped']['why']}時停用了：總監讀過那句原話，還算數就再登記一次"
                   f"（{called()} grant --always --message {ended['message']['id']} -- 這個指令）")
        for grant in reversed(book["grants"]):
            if ident and grant.get("call") == ident and fits(grant, action):
                return grant, ""  # two guards ask about one call: it is one use
            if grant["state"] != "open" or not fits(grant, action):
                continue
            wrong = proved(book, grant)
            if wrong:
                why = wrong
                continue
            now_ready = grant.get("ready")
            if now_ready and not seen_run(seal(book["session"], "ready", seal_of(book["session"], grant), now_ready), book["transcript"], now_ready.get("by")):
                grant.pop("ready")  # nobody sees the run that said the checks passed: too_late() says to record that again
            try:
                if ended_there(book, grant, source):
                    why = over(grant)
                else:
                    used_there(book, grant)
                    why = f"這個同意（{grant['id']}）用過了：同意一次只算一次，再問使用者一次" if grant["state"] != "open" else why
            except NoConsent as error:
                why = str(error)
                continue
            if grant["state"] != "open":
                keep_end(book)
                continue
            looked = looked_at(book, grant, action, call)
            if grant["state"] != "open":  # looked at once, and then it may have been done: that was the use
                why = (f"這個同意（{grant['id']}）先檢查過，之後跑過別的指令，程式看不出是不是已經做了，所以算用過了：做過就好；"
                       "還沒做，直接再問使用者一次")
                save(book)
                continue
            try:
                changed = catch_up(book)
                if grant["state"] != "open":
                    save(book)
                    raise NoConsent(f"對話紀錄裡找不到 {grant['id']} 引用的訊息（對話壓縮過或換了檔）：請重新記錄（{called()} messages，再 grant）")
                changed_what = too_late(dict(grant, first=None) if looked and "first" not in looked else grant, now) or differs(grant, action)
                if changed_what:
                    raise NoConsent(changed_what)
                if grant.get("limit"):
                    given = call.get("tool_input") if isinstance(call.get("tool_input"), dict) else {}
                    cost = given.get(grant["field"])
                    if isinstance(cost, bool) or not isinstance(cost, (int, float)) or cost < 0:
                        raise NoConsent(f"看不到這次要花多少（{grant['field']} 不是數字）：先問使用者")
                    if grant["spent"] + cost > grant["limit"]:
                        raise NoConsent(f"會超過使用者定的上限 {grant['limit']}（已用 {grant['spent']}，這次 {cost}）：先問使用者")
                texts = evidence(book, grant)
                left = not_named(dict(action, recorded=True), texts) if deletion(action) else []
                if left:
                    raise NoConsent(f"引用的訊息和清單都沒有提到 {'、'.join(left)}{which_one(action, left, texts)}")
                more = came_since(grant, action, book)
                if more:
                    raise NoConsent(more)
                other = elsewhere(book, grant, call)
                if other:
                    save(book)
                    raise NoConsent(other)
                waiting = unread(book, grant)
                said = unread_text(book, waiting, keep=not call.get("agent_id"),
                                   at="" if real(source) == real(book["transcript"]) else f"--session {book['session']} ") if waiting else ""
                if changed or waiting:
                    save(book)
                if waiting:
                    raise NoConsent(said)
            except NoConsent as error:
                why = str(error)
                break
            stamp = (now or datetime.datetime.now().astimezone()).isoformat(timespec="seconds")
            if call.get("look"):  # it is only asked whether it may run: the use is kept for the one that runs it
                if not looked:
                    grant["held"] = {"at": stamp, "names": list(action["names"]), "size": length(source), "transcript": source,
                                     **({"first": grant["first"]} if grant.get("first") else {}), **({"cost": call["tool_input"][grant["field"]]} if grant.get("limit") else {})}
                save(book)
                return grant, ""
            grant.pop("held", None) if looked else None
            book["log"].append({"at": stamp, "grant": grant["id"], "ran": action.get("text"), "by": call.get("session_id")})
            book["log"] = book["log"][-500:]
            grant.setdefault("first", stamp)
            grant["call"] = ident
            if grant.get("limit"):
                grant["spent"] += call["tool_input"][grant["field"]]
            if grant.get("times"):
                grant["used"] = grant.get("used", 0) + 1
                grant["state"] = "done" if grant["used"] >= grant["times"] else "open"
            save(book)
            return grant, ""
    return None, why


def unread_text(book, messages, keep=True, at=""):
    """The user's unread messages and the one command that goes on. What does not fit is counted, with the command that shows it;
    a judgement counts only when all of it was shown (mark_read)."""
    listed = fitting(messages)
    lines = "\n".join(f"  [{m['id']}] {m.get('at') or ''} {piece(book['seen'], m['id'], m['text'], keep)}{look_too(m)}" for m in listed)
    more = f"（前面還有 {len(messages) - len(listed)} 則沒列出）\n" if len(messages) > len(listed) else ""
    left = unseen(book["seen"], {m["id"]: m["text"] for m in messages})
    running = [f"{g['id']} {shown(g['action'].get('text') or '', 80)}" for g in book.get("grants") or () if g["state"] == "open"]
    here = {m["id"] for m in messages}  # 6.2.0 (KI-656): what an older grant still waits for goes with it, or the row below is refused for it
    older = [m for m in pending(book) if m["id"] not in here and m["offset"] <= messages[-1]["offset"]] if keep and not at and book.get("grants") else []
    older = [m for m in older if unseen(book["seen"], {m["id"]: m["text"]})]
    more += f"更早的核准還在等你讀的，也一起列（共 {len(older)} 則）：\n{shown_now(book, older)}\n這次核准之後說的：\n" if older else ""
    return (f"使用者在核准之後又說了 {len(messages)} 則話，先讀完再決定：\n{more}{lines}\n" + (not_seen_text(left) + "\n" if left and keep else "")
            + f"讀完記一格（全部一起記）：{called()} read {at}--upto {messages[-1]['id']} --verdict 沒收回（原本的同意還算）／不同意／不確定。"
              f"不同意、不確定都不放行：{ASK_AGAIN}" + (f"。他說的只是其中一筆，就加 --grant 編號：{'、'.join(running)}" if len(running) > 1 else ""))


# ---- the director's side ----

def transcript_of(session=None, given=None):
    """The transcript of this conversation: --transcript, else the file the host keeps under the session's id."""
    if given:
        path = pathlib.Path(given)
        if not path.is_file():
            raise NoConsent(f"沒有這個對話紀錄：{given}")
        if session and path.stem != session:
            raise NoConsent("只能記錄這個對話自己的訊息：--transcript 指到別的對話")
        return path.resolve()
    if not session or not re.fullmatch(r"[\w-]+", session):
        raise NoConsent("不知道是哪個對話：平台沒有給 session 編號，請用 --transcript 指定這個對話的紀錄檔")
    if hasattr(platform_reader(), "transcript_of"):
        given = platform_reader().transcript_of(session)
        if given and pathlib.Path(given).is_file():
            return pathlib.Path(given).resolve()
        given = platform_reader().packed_of(session) if hasattr(platform_reader(), "packed_of") else None
        if given:
            return pathlib.Path(given).resolve()  # the name it had: place_of() says where it is read
    top = host_projects()
    found = sorted(top.glob(f"*/{session}.jsonl"), key=lambda p: p.stat().st_mtime) if top.is_dir() else []
    if not found:
        raise NoConsent(f"讀不到這個對話的紀錄（{session}）：這個平台可能沒有；救不回來的動作請問使用者一次，再由他執行")
    return found[-1].resolve()


def new_book(session, transcript, folders=()):
    return {"schema_version": 1, "session": session, "transcript": str(transcript), "looked": None, "places": [str(f) for f in folders], "messages": [],
            "read": {}, "seen": {}, "grants": [], "log": []}


def made_in(transcript):
    """Where the run that makes a record will stand, for printed(): how long the conversation is now, and the one it is run from."""
    by = os.environ.get("CLAUDE_CODE_SESSION_ID")
    return {"size": length(transcript), **({"by": by} if by else {})}


def book_for(session, transcript, folders):
    session = session or transcript.stem
    mine = [b for b in books(folders) if b["session"] == session]  # KI-565: the repository the command works on comes last, and its own book first
    book = next((b for folder in reversed(folders) for b in mine if lies(b, folder)), None) or (mine or [new_book(session, transcript)])[0]
    book["transcript"] = str(transcript)
    book["places"] = list(dict.fromkeys(book["places"] + [str(f) for f in folders if not any(lies(b, f) for b in mine)]))
    return book


def place(path, ident):
    found = find(path, ident)
    if found is None:
        raise NoConsent(f"對話紀錄裡找不到訊息 {ident}：編號用 {called()} messages 查")
    entry = entry_of(found[1])
    return entry, {"id": ident, "offset": found[0], "sha": digest(words_of(entry)), "text": words_of(entry)[:2000]}


def tool_action(call, tool, given=None, key=None):
    """The call of an MCP tool as an action a grant can cover: the tool and, with GIVEN or KEY, exactly this input."""
    folder = call.get("cwd") if isinstance(call.get("cwd"), str) else os.getcwd()
    return {"kind": "mcp", "gone": False, "hard": False, "folder": folder, "repo": None, "remote": None, "url": None, "names": [tool], "at": {},
            "called": {}, "text": tool + (f" {key}" if key else ""), "args": key}


STOP_REMINDS = "stop-gate-remind"  # KI-481: the check before a stop (stop_gate.py) reminds and does not block


def stop_reminds(words, cwd):
    if words:
        raise NoConsent(f"{STOP_REMINDS} 後面不用寫別的")
    return {"kind": STOP_REMINDS, "gone": False, "hard": False, "folder": str(cwd), "repo": str(home(cwd)), "remote": None, "url": None, "names": [STOP_REMINDS], "at": {},
            "called": {}, "text": f"{STOP_REMINDS}（這個專案的收工檢查只提醒、不擋。他那句話要真的在說這件事，一般的「好」不算）", "args": None}


OWN_KINDS = {STOP_REMINDS: stop_reminds}


# ---- one lasting yes for several repositories (6.1.0, KI-535) ----
# He said it once and for a whole group: which repositories (their addresses), which steps, and what must be true each time. There is one record, in the
# project it was made in; a small file beside the conversations of the host points to it, so another folder, the next director and a subagent find it, and
# reading what he said since, or taking it back, is done once for all of it. The pointer is no proof: the message and the run that recorded it are looked up.

SCOPE = "scope"
TRIAL = "測試分支"
STEPS = {TRIAL: "把列出名稱的分支推上去", "推送": "把分支推上去", "標籤": "把標籤推上去", "發版": "gh release create"}
NEVER = "強制推送、刪除、改成公開、花錢、沒列出來的版本庫"
SAME_ANYWHERE = {"github.com", "gitlab.com", "bitbucket.org", "codeberg.org"}  # one path there is one repository, whatever way it is reached and whatever its letter case
RELEASE = "gh release create"
WORKFLOW = "workflow "
KEEP_CHECKED = 300
ALL_NEW = 300  # so many commits are all looked through when the remote does not answer


def address(url):
    """One spelling of where a repository is, without a name or password in it; "" when it cannot be told."""
    url = str(url or "").strip()
    if not url or re.search(r"[%\s?#]|(?:^|[/\\:])\.\.(?:[/\\]|$)", url) and "://" in url:
        return ""
    whole = re.fullmatch(r"(?i)(https?|ssh|git)://(?:([^/@]*)@)?([\w.-]+)(:\d+)?/(.+?)/*", url)
    short = None if whole else re.fullmatch(r"(?:([\w.-]+)@)?([\w.-]{2,}):(?!//)([^\\].*?)/*", url)
    if not whole and not short:
        return "file:" + real(url).as_posix() if os.path.isabs(url) else ""
    form, user, host, port, path = (whole[1].lower(), whole[2] or "", whole[3].lower(), whole[4] or "", whole[5]) if whole else ("scp", short[1] or "", short[2].lower(), "", short[3])
    path = re.sub(r"\.git$", "", path)
    if ".." in path.split("/"):
        return ""
    if host in SAME_ANYWHERE and form in ("https", "ssh", "scp") and port in ("", ":443" if form == "https" else ":22") and (form == "https" or user == "git"):
        return f"{host}/{path.strip('/').lower()}"
    return f"{form}://{user + '@' if form in ('ssh', 'scp') and user else ''}{host}{port}/{path}"


class Words(argparse.ArgumentParser):
    def error(self, message):
        raise NoConsent(f"範圍寫成：scope --repo <網址或資料夾> [--repo ...] --do 推送 --do 標籤 --do 發版 --check \"<檢查的指令>\"，"
                        f"只有測試分支的寫 scope --repo <網址或資料夾> --do {TRIAL} --branch \"wip/*\"（{message}）")


def scope_action(words, cwd):
    """The action of `grant --always ... -- scope ...`."""
    ap = Words(add_help=False, allow_abbrev=False)
    for name in ("--repo", "--do", "--check", "--branch"):
        ap.add_argument(name, action="append", required=name in ("--repo", "--do"), default=[])
    a = ap.parse_args(list(map(str, words)))
    wrong = [d for d in a.do if d not in STEPS]
    if wrong:
        raise NoConsent(f"「{'、'.join(wrong)}」不能放進範圍：只有 {'、'.join(STEPS)}。{NEVER}，每次都要先問")
    if bool(a.branch) != (TRIAL in a.do) or not a.check and set(a.do) != {TRIAL}:
        raise NoConsent(f"範圍寫成 --do 推送（標籤、發版）加 --check 每次要過的檢查，或 --do {TRIAL} 加 --branch 名稱（\"wip/*\" 或整個名字）")
    wide = [b for b in a.branch if not re.fullmatch(r"\w[\w.-]*(?:/[\w.-]+)*(?:/\*)?", b) or ".." in b or b.lower() in MAIN_LINES or b.startswith("refs/")]
    if wide:
        raise NoConsent(f"--branch 寫整個分支名，或「前面固定、最後是 /*」的一組（wip/*），不能是主線：{'、'.join(map(shown, wide))}")
    checks = list(dict.fromkeys(" ".join(c.split()) for c in a.check))
    if any(len(c) < 5 or c.startswith(WORKFLOW) and not c[len(WORKFLOW):].strip() for c in checks):
        raise NoConsent("--check 要寫檢查的指令開頭（python tools/selftest.py），雲端的寫 \"workflow 名稱\"")
    guard, urls = _load("hook_guard"), []
    for one in a.repo:
        if os.path.isdir(os.path.join(str(cwd), one)):
            found = {address(u) for u in guard.push_urls(os.path.join(str(cwd), one)).values()}
            if len(found) != 1:
                raise NoConsent(f"{one} {'有好幾個遠端' if found else '沒有遠端'}：改寫網址")
            urls += found
        else:
            urls.append(address(f"https://github.com/{one}" if re.fullmatch(r"[\w.-]+/[\w.-]+", one) else one))
        if not urls[-1]:
            raise NoConsent(f"看不出 {shown(one)} 是哪個版本庫：寫完整網址")
    urls, do = list(dict.fromkeys(urls)), [s for s in STEPS if s in a.do]
    said, trials = [f"推{TRIAL}（{'、'.join(a.branch)}）" if s == TRIAL else s for s in do], sorted(set(a.branch))
    text = (f"以後{'、'.join(said)}到 {'、'.join(urls)} 不用再問；" + (f"{'' if do[0] != TRIAL else TRIAL + '以外的，'}每一次都要這一版的檢查全過（{'、'.join(checks)}）、個資 0 筆才放行。" if checks else "")
            + f"不含：{NEVER}" + ("、主線" if "推送" not in do else "") + (f"、{'、'.join(s for s in STEPS if s not in do)}" if len(do) < len(STEPS) else ""))
    return {"kind": SCOPE, "gone": False, "hard": False, "folder": str(cwd), "repo": None, "remote": None, "url": None, "names": urls, "do": do, "checks": checks, **({"branches": trials} if trials else {}), "at": {}, "called": {},
            "text": text, "args": None}


OWN_KINDS[SCOPE] = scope_action


MAIN_LINES = ("main", "master", "trunk", "gh-pages")  # never a test branch; the main line of the remote is asked for besides (main_line)


def trial(scope, name):
    """Is this branch one of those a scope lists as test branches?"""
    return name.lower() not in MAIN_LINES and any(name == b or b.endswith("/*") and name.startswith(b[:-1]) for b in scope.get("branches") or ())


def main_line(top, url):
    """The branch the remote calls its main one, asked there; "" when it has none yet, None when it did not answer."""
    out = _answer(top, "--symref", str(url), "HEAD")
    found = re.search(r"^ref: refs/heads/(\S+)\s+HEAD$", out or "", re.M)
    return None if out is None else found[1] if found else ""


def named_by_him(action, texts, path, offset):
    """Only repositories his words point at: the address, owner/name or the name stands in his message or in what it answers. With the name alone
    the address comes from the settings of this PC, so then nobody may have changed them since he said it."""
    low, short = [t.lower() for t in texts], []
    last = lambda url: url.rsplit("/", 1)[-1]  # noqa: E731
    for url in action["names"]:
        bare = re.sub(r"^\w+:/*", "", url).lower()
        host, _, where = bare.partition("/")
        ways = [url.lower(), bare, f"https://{bare}", f"ssh://git@{bare}", f"git@{host}:{where}", *([where] if "/" in where else [])]
        if any(whole_name(t, w + end) for t in low for w in ways for end in ("", ".git", "/")):
            continue
        if any(whole_name(t, last(url).lower() + end) for t in low for end in ("", ".git")) and sum(last(u) == last(url) for u in action["names"]) == 1:
            short.append(url)
            continue
        raise NoConsent(f"他的話和他回答的那則都沒有提到 {url}：只能列他點得出的版本庫。先把網址列給他看，用他回答的那則登記（清單那則用 --context 帶上）")
    try:
        moved = bool(short) and remote_changed(path, offset)
    except NotRead:
        moved = True
    if moved:
        raise NoConsent(f"他只說了名字，之後有人動過 git 遠端設定（或看不出來有沒有）：先把完整網址給他看（{'、'.join(short)}），用他回答的那則登記")


def scope_home(source):
    """Beside the conversations of the host SOURCE is one of: where the pointers and what was checked are kept."""
    own = getattr(platform_reader(), "scope_home", None) if platform_reader() else None
    if own:
        return pathlib.Path(own(str(source)))
    top = next((p for p in pathlib.Path(source).resolve().parents if os.path.normcase(p.name) == "projects"), None)
    return (top.parent if top else pathlib.Path(source).resolve().parent) / "dw-scopes"


def point_to(book, grant, cwd):
    """Make the scope findable from every folder. Without it (nobody may write there) it counts in this project, and the record says so."""
    spot = scope_home(book["transcript"]) / f"{seal_of(book['session'], grant)}.json"
    try:
        error = cannot_write(spot.parent)
        if error:
            raise error
        _load("_common").write_json_atomic(spot, {"session": book["session"], "grant": grant["id"], "folder": str(cwd), "records": str(home(cwd))})
    except OSError as error:
        ONLY_HERE.append(f"別的資料夾查不到這筆：{spot.parent} 寫不進去（{type(error).__name__}）")


ONLY_HERE = []


def scopes(folders, source):
    """[(book, grant)] of the scopes that can be found from here, newest first; each once."""
    out = {}
    spots = [(folder, None) for folder in folders]
    for note in sorted(scope_home(source).glob("*.json")):
        try:
            data = json.loads(note.read_text(encoding="utf-8"))
            spots.append((home(data["folder"]) if os.path.isdir(data["folder"]) else pathlib.Path(data["records"]), data["session"]))
        except (OSError, ValueError, LookupError, TypeError):
            pass  # no pointer of this program
    for spot, session in dict.fromkeys(s for s in spots if s[0].name == FOLDER):
        for book in books([spot]):
            for grant in book["grants"] if session in (None, book["session"]) and same_host(book["transcript"], source) else ():
                if grant["action"].get("kind") == SCOPE:
                    out.setdefault(seal_of(book["session"], grant), (book, grant))
    return sorted(out.values(), key=lambda row: str(row[1]["at"]), reverse=True)


def at_home(book, grant):
    """" --cwd DIR" of the project that holds a scope: from another folder its record is not found by the name of the conversation alone."""
    if grant["action"]["kind"] != SCOPE:
        return ""
    folder = grant["action"]["folder"] if os.path.isdir(grant["action"]["folder"]) else str(pathlib.Path(book["places"][0]).parent.parent)
    return f" --cwd {_load('_common').shell_folder(folder)}"


def release_words(action):
    """{"url", "tag", "texts"} of a `gh release create` line, or why it cannot be judged (a text)."""
    words, out, i = [str(w) for w in (action.get("facts") or {}).get("words") or ()], {"url": "", "tag": "", "texts": []}, 2
    if not words or re.search(r"[$`*?]", " ".join(words)) or os.environ.get("GH_HOST") not in (None, "", "github.com"):
        return "發版的那一行有看不出內容的字（變數、反引號、萬用字元）"
    sure = False
    while i < len(words):
        name, eq, value = words[i].partition("=") if words[i].startswith("--") else (words[i], "", "")
        if name in ("-R", "--repo", "-t", "--title", "-n", "--notes", "-F", "--notes-file"):
            i += 0 if eq else 1
            value = value if eq else (words + [""])[i]
            if name in ("-R", "--repo"):
                out["url"] = address(value if "://" in value else f"https://{value if value.count('/') > 1 else 'github.com/' + value}")
            elif name in ("-F", "--notes-file"):
                text = read_text(os.path.join(action["folder"], value))
                if text is None:
                    return f"讀不到說明檔 {value}"
                out["texts"].append(text)
            else:
                out["texts"].append(value)
        elif name == "--verify-tag" and value in ("", "true"):
            sure = True
        elif not (name in ("--latest", "-p", "--prerelease", "-d", "--draft") or not name.startswith("-") and not out["tag"]):
            return f"「{shown(name, 60)}」不在能自動放行的寫法裡（附檔沒有查過個資，--target 會指到別的提交）"
        elif not name.startswith("-"):
            out["tag"] = name
        i += 1
    if not out["url"] or not out["tag"] or not sure:
        return "寫成 gh release create <標籤> --repo <擁有者/名稱> --verify-tag --title ... --notes-file ...，才看得出是哪個版本庫、哪一版"
    return out


def outside(scope, action):
    """Why ACTION is not in SCOPE (an action too), "" when it is. A recorded action has no "facts" any more: what cannot be told counts as in it."""
    if action.get("gone") or action.get("hard"):
        return "刪除"
    facts = action.get("facts")
    if action["kind"] in ("push", "tag"):
        url, tags = address(action.get("url")), set(action["names"] if facts is None and action["kind"] == "tag" else (facts or {}).get("tags") or ())
        need = {*(["標籤"] if tags else []), *("推送" for n in set(action["names"]) - tags if not trial(scope, n))}
    elif action["kind"] == "run" and action.get("head") == RELEASE:
        got, need = release_words(action) if facts else None, {"發版"}
        if isinstance(got, str):
            return got
        url = got["url"] if got else next((u for u in scope["names"] if u.rsplit("/", 1)[-1] in str(action.get("text")).lower()), "")
    else:
        return "這種動作"
    return "、".join(need - set(scope["do"])) or ("" if url and url in scope["names"] else f"版本庫 {url or '（看不出網址）'}")


def with_scope(action, call, found, why, now=None):
    """The answer of check() when a scope has something to say about this step. FOUND, WHY: what the records of single steps say."""
    source = call.get("transcript_path")
    if not isinstance(source, str) or not os.path.isfile(source):
        return found, why
    folders = places(call.get("cwd") if isinstance(call.get("cwd"), str) else None, action.get("folder"))
    known, near = scopes(folders, source), ""
    parse = _load("_runtime").parse_iso
    for book, grant in known:
        out = outside(grant["action"], action)
        if out:
            near = near or (f"他同意過一個範圍（{grant['id']}），這一步不在裡面：{out}。先問使用者" if address(action.get("url")) in grant["action"]["names"] or action.get("head") == RELEASE else "")
            continue
        no = withdrawn(grant)
        if no is not None:  # the newest word about this step
            if not found and not why.startswith(NOTHING):
                return None, why
            if found and (parse(no.get("at") or "") is None or parse(no["at"]) >= parse(found["at"])) or not found:
                return None, f"範圍同意 {grant['id']} 停了：總監讀過使用者後來的話，記的是{cell_line(no) if no else grant['state']}。不照做：{ASK_AGAIN}（新的 grant）"
            return found, why
        if found:
            return found, why
        if grant["state"] != "open":
            near = near or f"範圍同意 {grant['id']} 已經結束（{grant['state']}）"
            continue
        try:
            use_scope(book, grant, action, call, folders, known, now)
            return grant, ""
        except NoConsent as error:
            return None, str(error)
    return found, why if found or not near else near if why.startswith(NOTHING) else f"{why}\n{near}"


def use_scope(book, grant, action, call, folders, known, now=None):
    """Let ACTION through because of the scope GRANT, or NoConsent with what is missing."""
    source, parse = call["transcript_path"], _load("_runtime").parse_iso
    RAN_IN[:] = [source]
    if not printed(seal_of(book["session"], grant), grant.get("size"), book["transcript"], grant.get("by")):
        raise NoConsent(f"範圍同意 {grant['id']}：對話紀錄裡找不到總監記它的那一次執行，所以不算。用使用者的那則話再登記一次，輸出要完整")
    if ended_there(book, grant, source):
        keep_end(book)
        raise NoConsent(over(grant))
    catch_up(book)
    if grant["state"] != "open":
        save(book)
        raise NoConsent(f"對話紀錄裡找不到 {grant['id']} 引用的訊息：請重新記錄")
    evidence(book, grant)
    for _, one in alike([*books(folders), *(b for b, _ in known)], {"action": action}):
        no = withdrawn(one)
        if no is not None and (parse(no.get("at") or "") is None or parse(no["at"]) >= parse(grant["at"])):
            raise NoConsent(f"他同意過範圍（{grant['id']}），可是後來對這一步說過別的：{cell_line(no) if no else one['state']}。{ASK_AGAIN}")
    tried = action["kind"] == "push" and not (action.get("facts") or {}).get("tags") and all(trial(grant["action"], n) for n in action["names"])
    other = elsewhere(book, grant, call)  # also for a test branch: the conversation has to be known here, so that a no read there ends this one
    waiting = [] if other or tried else unread(book, grant)
    if (other or waiting) and not tried:  # KI-550: words nobody read yet do not hold up a test branch; a judgement 不同意 or 不確定 does, for all of them
        other = other or unread_text(book, waiting, not call.get("agent_id"), f"--session {book['session']}{at_home(book, grant)} ")
        save(book)
        raise NoConsent(other)
    try:
        alone(call, action)
        if tried and main_line(action["folder"], action["url"]) in (None, *action["names"]):
            raise NoConsent(f"範圍同意 {grant['id']} 只含{TRIAL}：{'、'.join(action['names'])} 是那邊的主線，或遠端沒有回答哪一支是主線。先問使用者")
        if not tried:
            all_checked(grant, action, source)
    except (OSError, ValueError, LookupError, RuntimeError, TypeError) as error:
        raise NoConsent(f"範圍同意 {grant['id']} 的條件現在查不到（{type(error).__name__}：{shown(str(error))}），所以還沒放行：再試一次") from None
    if grant.get("call") != call.get("tool_use_id") or not grant.get("call"):
        book["log"].append({"at": (now or datetime.datetime.now().astimezone()).isoformat(timespec="seconds"), "grant": grant["id"], "ran": action.get("text"), "by": call.get("session_id"),
                            "where": str(home(action["folder"]))})
        book["log"], grant["call"] = book["log"][-500:], call.get("tool_use_id")
    save(book)


def sends_more(action, scope=False):
    """Why this push takes along what nobody named, because of a setting of the repository, or "" (KI-539): for a yes to one push as for a SCOPE. For one
    push the setting must have something to take: annotated tags, a file of submodules. In a scope, which nobody looks at again, the setting is enough."""
    guard, more = _load("hook_guard"), {}
    sets = guard.git_text(action["folder"], "config", "--get-regexp", r"^(push\.(followtags|recursesubmodules|gpgsign|pushoption)|submodule\.recurse|remote\..*\.(mirror|receivepack|vcs))$") or ""
    for row in sets.splitlines():  # the last one of a name counts
        more[row.split()[0]] = row.split()[-1].lower() not in ("false", "no", "off", "0", "check")
    more = [name for name, on in more.items() if on and not (name.startswith("remote.") and name.split(".", 1)[1].rpartition(".")[0].lower() != str(action.get("remote")).lower())
            and not (name == "push.followtags" and (action.get("facts") or {}).get("no_tags"))]
    ats = [sha for sha in (action.get("at") or {}).values() if sha]
    if not scope:
        parts = any(guard.git_text(action["folder"], "cat-file", "-t", f"{sha}:.gitmodules") for sha in ats)
        more = [name for name in more if name not in ("push.gpgsign", "push.pushoption") and (parts or name not in ("push.recursesubmodules", "submodule.recurse"))]
    if more == ["push.followtags"] and not scope:
        tags = {t for sha in ats for kind, _, t in (
            line.partition(" ") for line in (guard.git_text(action["folder"], "for-each-ref", "--format=%(objecttype) %(refname:short)", "--merged", sha, "refs/tags") or "").splitlines()) if kind == "tag"}
        extra = sorted(tags - set(action["names"]))
        return f"這個專案設定了 push.followTags，這次推送會把標籤 {'、'.join(extra[:8])} 一起送上去，他沒有點名：寫成 git push --no-follow-tags <遠端> <分支>，標籤就不會跟著走" if extra else ""
    return f"這個專案的 git 設定 {'、'.join(more)} 會讓推送多送東西，查不到的不放行：先拿掉那個設定（git config --unset）" if more else ""


def alone(call, action):
    """NoConsent when something else on the line, or a setting of the repository, can change what goes out after it was looked at: a commit made first,
    a variable, another program. Reading, changing the folder and more pushes (each is asked about by itself) may stand there."""
    guard, given = _load("hook_guard"), call.get("tool_input") if isinstance(call.get("tool_input"), dict) else {}
    line, shell = given.get("command"), "powershell" if call.get("tool_name") == "PowerShell" else "bash"
    ask = "範圍同意只放行看得懂的一行：git push 或 gh release create 單獨寫（前面可以 cd），"
    if not isinstance(line, str) or re.search(r"[$`]|<\(", line):
        raise NoConsent(ask + "不要用變數、反引號")
    for _, words in guard.parse_seps(guard.READ_AWAY.sub(" ", line), shell):
        words = [str(w) for w in words]
        name = re.sub(r"\.exe$", "", words[0].lower()) if words else ""
        rest = words[3:] if words[1:2] == ["-C"] else words[1:]
        if not words or name in guard.CD_WORDS or name in guard.READ_ONLY or name == "git" and rest[:1] and (rest[0] == "push" or rest[0] in guard.READ_GIT) or name == "gh" and rest[:2] == ["release", "create"]:
            continue
        raise NoConsent(ask + f"「{shown(' '.join(words), 60)}」另外一行跑")
    more = sends_more(action, True)
    if more:
        raise NoConsent(more)


def _answer(top, *words):
    """What `git ls-remote` WORDS prints, or None: the remote did not answer."""
    env = dict(os.environ, GIT_TERMINAL_PROMPT="0", GCM_INTERACTIVE="never", GIT_SSH_COMMAND=os.environ.get("GIT_SSH_COMMAND") or "ssh -oBatchMode=yes -oConnectTimeout=20")
    try:
        done = subprocess.run(["git", "-C", str(top), "ls-remote", *words], capture_output=True, encoding="utf-8", errors="replace", timeout=60, stdin=subprocess.DEVNULL, env=env)
    except (OSError, subprocess.SubprocessError):
        return None
    return None if done.returncode else done.stdout


def public_already(top, url):
    """The commits the remote has now, asked there: what the local copy says about it may come from another address. None: it did not answer."""
    out = _answer(top, str(url))
    return None if out is None else sorted({line.split()[0] for line in out.splitlines() if re.match(r"[0-9a-f]{40,64}\s", line)})


def all_checked(grant, action, source):
    """NoConsent unless what goes out now, this very commit or tag, has passed every check of the scope and holds nothing private."""
    guard, at, url = _load("hook_guard"), dict(action.get("at") or {}), address(action.get("url"))
    if action["kind"] == "run":
        got = release_words(action)
        at, url = {got["tag"]: guard.git_text(action["folder"], "rev-parse", "-q", "--verify", f"refs/tags/{got['tag']}") or ""}, got["url"]
        left = private_in(action["folder"], at[got["tag"]] or "HEAD", got["texts"])
        if left:
            raise NoConsent(f"發版說明裡有不能公開的內容：{'；'.join(left[:5])}")
    line = f"{run_line()} checked {' '.join(at)} --to <遠端>" + "".join(f' --check "{c}"' for c in grant["action"]["checks"]) + f" --cwd {_load('_common').shell_folder(action['folder'])}"
    for name, sha in at.items():
        if not sha:
            raise NoConsent(f"這裡沒有 {name} 這個分支或標籤，看不出要發的是哪一版")
        row = next((r for r in (checked_row(spot, sha, url) for spot in (scope_home(source), home(action["folder"]))) if r), None)
        missing = [c for c in grant["action"]["checks"] if c not in ((row or {}).get("ran") or {})]
        if missing or not same_host(row["transcript"], source) or not was_checked(row):
            raise NoConsent(f"使用者同意過這個範圍（{grant['id']}），條件是檢查全過、個資 0 筆，不用再問他。{name}（{sha[:10]}）這一版還沒有檢查通過的紀錄：先在要發的那個資料夾跑 "
                            f"{'、'.join(grant['action']['checks'])}，單獨一行、不接 | 或 ;，過了再跑\n{line}")


def checked_row(spot, sha, url):
    try:
        row = json.loads((spot / "checked" / f"{sha}-{digest(url)[:8]}.json").read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return None
    return row if isinstance(row, dict) and row.get("sha") == sha and row.get("url") == url and isinstance(row.get("ran"), dict) and isinstance(row.get("transcript"), str) else None


def seal_checked(row):
    return seal(row.get("session"), "checked", {k: v for k, v in row.items() if k not in ("size", "by")})


def with_agents(path):
    """The conversation PATH and those of its subagents: what one of them ran stands in a file of its own."""
    own = pathlib.Path(path).with_suffix("") / "subagents"
    return [str(path), *(str(p) for p in sorted(own.rglob("agent-*.jsonl")) if own.is_dir())]


def last_calls(path):
    """[(call, is it still running)] of the end of one conversation file."""
    calls, over = [], set()
    with contextlib.suppress(OSError, NotRead):
        for one in calls_in(path, line_at(path, max(0, length(path) - 4 * CHUNK))[0]):
            given = one.get("input") if isinstance(one.get("input"), dict) else {}
            if "name" in one and isinstance(given.get("command"), str):
                calls.append(one)
            elif "name" not in one:
                over.add(one.get("id"))
    return [(one, one.get("id") not in over) for one in calls]


WAITS = (0, .5, 1, 2, 3, 4, 5)  # seconds between the looks of run_by_agent


def run_by_agent(*talks):
    """(which subagent runs this program now, or ""; is that sure) (6.1.0, KI-541). Only the director records what the user meant. The hook stops the line
    that surely does so; what it cannot tell from the text is looked up here, where it is a fact: whose call has begun and has no answer yet. Files of TALKS.
    KI-562: a host writes a call down only when the whole message with it is out, seconds after it began, so a subagent busy with something else is no
    answer before the conversation the user writes in had that time; and when it stays unclear nothing is recorded, but nobody is named as the one."""
    names, guard, parse = ("consent.py", pathlib.Path(command()[0]).name), _load("hook_guard"), _runtime().parse_iso
    kind = lambda one: "powershell" if one["name"] == "PowerShell" else "bash"  # noqa: E731
    alone = lambda one: one["input"].get("run_in_background") or one["name"] not in guard.SHELL_TOOLS or re.search(r"(?<![&>])&(?![&>\d])|Start-", one["input"]["command"])  # noqa: E731
    left = lambda one: (at := parse(one.get("at") or "")) and (datetime.datetime.now(datetime.timezone.utc) - at).total_seconds() > 1200  # noqa: E731 - no call waits that long: the subagent was ended in it
    for path in dict.fromkeys(str(p) for p in talks if p):
        fresh = datetime.datetime.now().timestamp() - 3600 * HOURS
        agents = [p for p in with_agents(path)[1:] if os.path.getmtime(p) > fresh]
        if not agents:
            continue
        read, who, apart = {}, [], []
        for n, wait in enumerate(WAITS):
            if n > 3 and not who and not apart:
                break  # nobody at work is seen: a terminal of the user, or a run in the background
            time.sleep(wait)
            for p in agents:
                size = os.path.getsize(p)
                if read.get(p, (None,))[0] != size:  # many long files: only what grew is read again
                    read[p] = size, [(one, runs, guard.consent_run(one["input"]["command"], kind(one)) if runs or alone(one) else None) for one, runs in last_calls(p) if not (runs and left(one))]
            mine = [one for one, runs in last_calls(path) if runs]
            sure = [p for p, (_, calls) in read.items() for _, runs, records in calls if records and runs]
            if sure:
                return pathlib.Path(sure[0]).stem, True
            # KI-685: one it started apart may be at work still, or be over for hours: only when the conversation the user writes in had the time above
            apart = [p for p, (_, calls) in read.items() for one, _, records in calls if records and not mine and alone(one)]
            if any(name in one["input"]["command"] for one in mine for name in names):
                who, apart = [], []
                break  # the conversation the user writes in runs it itself
            who = [p for p, (_, calls) in read.items() if any(runs for _, runs, _ in calls)]
        if who or apart:
            return pathlib.Path((apart or who)[0]).stem, bool(apart)
    return "", False


def was_checked(row):
    """Did a run of `consent.py checked` print this row, in the conversation it names or in one of its subagents?"""
    mark = seal_checked(row)
    for place in with_agents(row["transcript"]):
        with contextlib.suppress(OSError, NotRead):
            size = length(place)
            start = row["size"] if place == row["transcript"] and type(row.get("size")) is int and 0 <= row["size"] <= size else max(0, size - PROOF)
            if any(run_printed(mark, place, max(0, at - CHUNK), at + CHUNK, "checked") for at, _ in spots(place, [mark.encode()], max(0, start - CHUNK // 8), size)):
                return True
    return False


def private_in(folder, rev, texts):
    """What of TEXTS must not go public, by the rules of release.py; masked."""
    release = _load("release")
    secrets, privacy = release.secret_module(), release.privacy_module()
    rules, allows = privacy.rules_and_allows(pathlib.Path(folder), privacy.allow_text_of(folder, rev))
    return [f"{kind} {what}" for text in texts for line in text.splitlines() for kind, what in release.line_findings(line, secrets, privacy, rules, allows, trailer=True)]


def check_ran(path, check, commit, since, top):
    """{"command", "when"} of the last run of CHECK (of two in one second, the one written later) that says something about COMMIT, when it passed; else NoConsent.
    A check of this PC: the line begins the command, it ran in this checkout, nothing on the line hides that it failed, and it began after SINCE, when
    COMMIT was checked out. One in the cloud ("workflow NAME"): the answer of `gh run view` names the workflow, this commit and success."""
    guard, runtime, parse = _load("hook_guard"), _runtime(), _load("_runtime").parse_iso
    cloud, asked, runs, why = check[len(WORKFLOW):].strip() if check.startswith(WORKFLOW) else "", {}, [], "這個對話（和它的子代理）裡沒有它跑過的紀錄"
    early = since - datetime.timedelta(days=1)
    for one in (one for place in with_agents(path) if os.path.getmtime(place) >= early.timestamp() for one in calls_in(place)):
        given = one.get("input") if isinstance(one.get("input"), dict) else {}
        line = given.get("command")
        if "name" in one and isinstance(line, str) and "consent.py" not in line:
            shell, folder = "powershell" if one["name"] == "PowerShell" else "bash", one.get("cwd")
            try:
                pieces = [(sep, " ".join(map(str, words)), words) for sep, words in guard.parse_seps(line, shell)]
            except Exception:  # noqa: BLE001 - a line nobody can read is no run of the check
                continue
            for k, (sep, text, words) in enumerate(pieces):
                if words and guard.command_name(words[0]) in guard.CD_WORDS:
                    folder = guard.arg_path(str(words[1]), folder) if len(words) == 2 and folder else None
                if not (text + " ").startswith("gh run view " if cloud else check + " "):
                    continue
                if any(s.strip() not in ("", "&&", ";") for s, _, _ in pieces[:k + 1]) or any(s.strip() != "&&" for s, _, _ in pieces[k + 1:]):
                    why = "那一行後面還接了別的（| 或 ;），看不出它自己有沒有過：單獨跑"
                elif given.get("run_in_background"):
                    why = "那一次放在背景跑，紀錄裡沒有結果"
                elif not cloud and (not folder or not os.path.isdir(folder) or runtime.git_folders(folder)[0] is None or real(runtime.git_folders(folder)[0]) != real(top)):
                    why = f"那一次不是在 {top} 跑的"
                else:
                    asked[one.get("id")] = line, parse(one.get("at") or "")
        elif "name" not in one and one.get("id") in asked:
            text, at, (line, began) = str(one.get("text") or ""), parse(one.get("at") or ""), asked[one["id"]]
            if cloud:
                try:
                    data = json.loads(text)
                except ValueError:
                    data = None
                if not isinstance(data, dict) or data.get("headSha") != commit or data.get("workflowName") != cloud:
                    why = "雲端的要用 gh run view <編號> --json conclusion,headSha,workflowName，而且是這個提交的那一次"
                    continue
                good, told = data.get("conclusion") == "success", f"雲端的結果是 {data.get('conclusion') or '還沒跑完'}"
            else:
                good, told = "NOT_CHECKED" not in text and began is not None and began >= since, "最後一次開始跑的時候還不是這一版（或結果裡有 NOT_CHECKED）"
            runs.append((at or since, "最後一次沒有過" if one.get("failed") is not False else "" if good else told, {"command": line[:300], "when": one.get("at") or ""}))
    _, why, last = max(reversed(runs), key=lambda r: r[0]) if runs else (None, why, None)
    if why:
        raise NoConsent(f"檢查「{check}」不算過：{why}")
    return last


def checked(names, ran, remote, transcript, session, cwd, now=None):
    """Look up, for each of NAMES (branches, tags), that the checks RAN passed on it and that what is new for REMOTE holds nothing private; -> the rows."""
    guard, release = _load("hook_guard"), _load("release")
    guard.GIT_WAIT = max(guard.GIT_WAIT, 60)
    ask = lambda *args: (guard.git_text(top, *args) or "").strip()  # noqa: E731
    top = _runtime().git_folders(cwd)[0]
    if top is None:
        raise NoConsent("這裡不是 git 專案")
    urls = guard.push_urls(top)
    remote = remote or (next(iter(urls)) if len(urls) == 1 else "")
    if not address(urls.get(remote)):
        raise NoConsent(f"--to 要寫推到哪個遠端：{'、'.join(urls) or '這裡沒有遠端'}")
    if ask("status", "--porcelain", "--untracked-files=no"):
        raise NoConsent("還有改了沒提交的檔，檢查過的和要發的不是同一份：先提交，再跑檢查")
    commit, since = ask("rev-parse", "HEAD"), None
    for row in ask("log", "-g", "--format=%H %gd", "--date=unix", "HEAD").splitlines():
        sha, _, when = row.partition(" ")
        if sha != commit:
            break
        since = int(re.sub(r"\D", "", when.rpartition("{")[2]) or 0) or None
    if since is None:
        raise NoConsent("看不到這個資料夾什麼時候換到這一版（git reflog 沒有紀錄），沒辦法確定檢查跑的是它")
    since, out = datetime.datetime.fromtimestamp(since, datetime.timezone.utc), []
    shas = {}
    for name in names:
        found = [s for s in (ask("rev-parse", "-q", "--verify", f"refs/{kind}/{name}") for kind in ("heads", "tags")) if s]
        if len(found) != 1:
            raise NoConsent(f"{name} {'同時是分支和標籤' if found else '不是這裡的分支或標籤'}")
        if ask("rev-parse", found[0] + "^{commit}") != commit:
            raise NoConsent(f"{name} 不是現在這個資料夾的這一版（{commit[:10]}）：先切過去再跑檢查")
        shas[name] = found[0]
    passed = {c: check_ran(transcript, c, commit, since, top) for c in dict.fromkeys(" ".join(c.split()) for c in ran)}
    there = public_already(top, urls[remote])
    listed = subprocess.run(["git", "-C", str(top), "rev-list", "--ignore-missing", "--stdin"], input="\n".join([commit, *(f"^{sha}" for sha in there or ())]) + "\n", capture_output=True, encoding="utf-8", timeout=120)
    new = listed.stdout.split()
    if listed.returncode or there is None and len(new) > ALL_NEW:
        raise NoConsent(f"問不到遠端 {remote} 現在有什麼，{len(new)} 個提交裡哪些還沒公開看不出來：連得上再跑一次")
    try:
        left = []
        for one in new:
            problems, _, _ = release.scan(pathlib.Path(top), ask("rev-parse", "-q", "--verify", one + "^1") or None, one)
            left += [f"{one[:10]} {p}" for p in problems]
        for name, sha in shas.items():
            left += [f"{name} {p}" for p in private_in(top, commit, [ask("cat-file", "tag", sha)])] if sha != commit else []
    except Exception as error:  # noqa: BLE001 - a scan that broke is no pass
        raise NoConsent(f"個資檢查沒有跑完（{type(error).__name__}：{shown(str(error), 200)}），不算過") from None
    if left:
        raise NoConsent(f"有不能公開的內容 {len(left)} 筆：\n  " + "\n  ".join(left[:8]))
    for name, sha in shas.items():
        row = {"sha": sha, "name": name, "url": address(urls[remote]), "session": session or pathlib.Path(transcript).stem, "transcript": str(transcript), "ran": passed, "new": len(new),
               "at": stamp_of(now), **made_in(transcript)}
        file = f"checked/{sha}-{digest(row['url'])[:8]}.json"
        write = lambda path, beside=False, row=row: _load("_common").write_json_atomic(path, row)  # noqa: E731
        spot = scope_home(transcript) / file
        try:
            if cannot_write(spot.parent):
                raise OSError
            write(spot)
            for old in sorted(spot.parent.glob("*.json"), key=lambda p: p.stat().st_mtime)[:-KEEP_CHECKED]:
                old.unlink()
        except OSError:
            put(home(top), file, write)
        out.append(row)
    return out


def scope_lines(cwd, source, session):
    """For `status`: the scopes in force that were recorded in another conversation or folder and name a repository of this one."""
    guard = _load("hook_guard")
    mine = {address(u) for u in guard.push_urls(cwd).values()} if git_folder(cwd) else set()
    own = {seal_of(b["session"], g) for b in books(places(cwd)) if b["session"] == session for g in b["grants"] if g["action"].get("kind") == SCOPE}
    return "".join(f"\n別處登記的範圍同意也算：{g['id']}（對話 {b['session']}）{g['action']['text']}\n  使用者原話：{shown(g['cell']['words'])}" for b, g in scopes(places(cwd), source)
                   if g["state"] == "open" and mine & set(g["action"]["names"]) and seal_of(b["session"], g) not in own)


def read_scopes(cwd, source, session, upto, verdict, sentence, note, seen):
    """What he said is read once for a scope, wherever it is read: the same `read` for every scope found from here. -> lines to print.
    SEEN: what the director was shown of it here."""
    out, done = [], set()
    for book, grant in scopes(places(cwd), source):
        if grant["state"] != "open" or id(book) in done or any(real(home(cwd)) == real(p) for p in book["places"]) and book["session"] == session:
            continue
        done.add(id(book))
        for ident, end in seen.items():
            book["seen"][ident] = max(book["seen"].get(ident, 0), end)
        try:
            read, ended = mark_read(book, upto, verdict, sentence=sentence, note=note, there=None if book["session"] == session else session)
        except NoConsent as error:
            if "沒有說過這一則" not in str(error) and "沒有這則還沒讀的訊息" not in str(error):
                out.append(f"範圍同意 {grant['id']} 還沒記：{error}")
            continue
        out.append(f"範圍同意 {grant['id']}（對話 {book['session']}）也記了 {len(read)} 則" + (f"，結束：{'、'.join(ended)}。{ASK_AGAIN}" if ended else "，涵蓋的版本庫都算讀過")
                   + "".join(end_line(book, g) for g in book["grants"] if g["id"] in ended))
    return out


def lasting(kind, cwd, source):
    """(the yes to KIND, a setting of this project, and its conversation) or (None, ""). SOURCE: the transcript the hook was given. The newest record
    counts: over, it is a no. Without --always it holds for HOURS. Words of his that nobody read yet do not end it: it is named at every use."""
    action, found, RAN_IN[:] = OWN_KINDS[kind]([], cwd), None, [source]
    for book in books(places(cwd)):
        for grant in book["grants"] if same_host(book["transcript"], source) else ():
            if fits(grant, action) and (found is None or grant["at"] >= found[1]["at"]):
                found = (book, grant)
    if found is None or found[1]["state"] != "open" or too_late(found[1]) or proved(*found):
        return None, ""
    book, grant = found
    try:
        over_now = ended_there(book, grant, source)
        texts = evidence(book, grant)
    except (NoConsent, OSError):
        return None, ""
    if squeezed(grant["cell"]["words"]) not in squeezed(texts[0]):  # they are shown as his
        return None, ""
    save(book)  # how far it was looked through, and an end found there
    return (None, "") if over_now else (grant, book["session"])


def own_kind(kind, find):
    """A platform version adds an action of its own that needs the user's yes (6.0.0, KI-418), for this load of the file:
    find(words after KIND, cwd) -> the action, with the keys tool_action() gives and "kind" KIND, or NoConsent. It is recorded with
    grant(ID, [KIND, ...]) and asked with check(ACTION, call); every check of a grant stays as it is. KIND has a hyphen (spec-gate-off),
    so it is never one of the base. "gone" says that something is lost: then the user must have named it. No git remote has a part in it."""
    if not re.fullmatch(r"[a-z]+(?:-[a-z]+)+", kind) or not callable(find):
        raise ValueError(f"{kind}: 自己的動作種類用小寫英文，中間有連字號，並給一個找出動作的函式")
    if OWN_KINDS.get(kind, find) is not find:
        raise ValueError(f"{kind}: 已經登記過")
    OWN_KINDS[kind] = find


def resolve(words, cwd):
    """The action of a command line, as hook_guard.py understands it, with the facts about it now."""
    guard = _load("hook_guard")
    try:
        return action_of(guard, words, cwd)
    except guard.GitSilent as error:
        raise NoConsent(f"git 沒有回答，所以還沒記錄（不是查不到遠端或分支）：再跑一次同一行。{error}") from None


def action_of(guard, words, cwd):
    if words and words[0] in OWN_KINDS:
        action = OWN_KINDS[words[0]](list(words[1:]), cwd)
        if action.get("kind") != words[0]:
            raise NoConsent(f"{words[0]} 找到的是另一種動作：{action.get('kind')}")
        return action
    if words and re.fullmatch(r"mcp__\S+?__\S+", words[0]):
        if len(words) > 2 or len(words) == 2 and judgements(cwd)["rows"].get(words[1], {}).get("tool") != words[0]:
            raise NoConsent(f"沒有 {words[-1]} 這次呼叫：照提醒印的那一行跑（含 --cwd）")
        return tool_action({"cwd": str(cwd)}, words[0], key=words[1] if len(words) == 2 else None)
    guard.GIT_WAIT = max(guard.GIT_WAIT, 60)  # nobody waits for a hook here: a busy PC gets the time it needs
    line = " ".join(shlex.quote(w) for w in words)
    actions = [(text, action, note) for _, text, action, note, _, _ in guard.release_pieces(line, "bash", cwd) if action or note]
    if not actions:  # 6.0.0 (KI-418): a line that publishes or deletes files, or the change of one guarded file
        if len(words) == 2 and words[0] == "edit":
            return guard.consent_action(guard.edit_action(guard.arg_path(words[1], str(cwd)), str(cwd)), line)
        rules = guard.load_rules(str(HERE / "guard_rules.json"))
        found, note = guard.run_action(line, "bash", str(cwd), rules, "director")
        if found or note:
            actions = [(line, found, note)]
    if len(actions) != 1 or not actions[0][1]:
        raise NoConsent((actions[0][2] if actions else None)
                        or "只能記錄一個動作：git push <遠端> <分支或標籤>、git push <遠端> --delete <分支>、git branch -d <分支>、git worktree remove <路徑>、gh／npm 等發布指令、刪檔（寫完整檔名）")
    action = actions[0][1]
    why = guard.action_facts(action)
    if why:
        raise NoConsent(why)
    found = guard.consent_action(action, actions[0][0])
    if deletion(found):
        found["only_here"] = guard.only_here(action)
    return found


def grant(message, words, cwd, session=None, transcript=None, context=(), list_file=None, now=None, sentence=None, times=None, note="", also=(), always=False, rule=None, after=False,
          limit=None, field=None):
    """Record one grant; -> (book, grant). NoConsent says why not. sentence: the one of his sentences it rests on (needed when the
    message is longer than one text shows, and then all of it must have been shown). times: how often it may be used. also: other
    conversations of the user it counts in too, each with what he has said there so far read (--for, KI-418)."""
    path = transcript_of(session, transcript)
    action = resolve(words, cwd)
    action.pop("facts", None)  # of this one line, for a scope
    if action["kind"] == SCOPE and (not always or after or not sentence):
        raise NoConsent("範圍同意是長期的，要寫 --always，並用 --words \"那一句\" 寫出依據的是他哪一句")
    book = book_for(session, path, places(cwd, action.get("folder")))
    entry, cite = place(path, message)
    said = spoken(entry)
    if not said:
        raise NoConsent(f"訊息 {message} 不是使用者說的（可能是助理、背景通知或別的對話）")
    if not said["sure"]:
        raise NoConsent(f"訊息 {message} 還沒標明是誰送的：等這一輪交到你手上，再用 {called()} messages 看新的編號")
    from_him(said, message, path)
    if said.get("only_pictures"):
        raise NoConsent(f"訊息 {message} 只有圖片：圖裡寫什麼程式查不到，不能當同意的依據。看過圖，把你讀到的意思說給他聽，用他回答的那則登記")
    if said.get("card") and entry.get("sourceToolAssistantUUID"):  # the options of the card the user answered
        context = [*context, entry["sourceToolAssistantUUID"]]
    stored = [book, *(b for b in books(places(cwd, action.get("folder"))) if b["session"] != book["session"] or not any(lies(book, p) for p in b["places"]))]
    asked = {"action": action, "always": always}
    taken_back(stored, asked, message, said["at"])
    if len(said["text"]) > SHOWN:
        left = unseen(book["seen"], {message: said["text"]})
        if left:
            raise NoConsent(not_seen_text(left, message))
        if not sentence:
            raise NoConsent("這則很長，要寫依據的是哪一句：--words \"那一句\"")
    kept = cell("同意", sentence or said["text"], message, action.get("text") or "", note, [said["text"]], now)
    if after and (always or deletion(action) or action["kind"] == "mcp" or action["kind"] == "run" and not action.get("head")):
        raise NoConsent("「做完就發」只用在推送和發布，而且不能和 --always 一起寫")
    if always and (action["kind"] == "worktree" or action["kind"] == "run" and (not action.get("head") and not action["gone"] or any(
            os.path.isdir(n) for n in action["names"])) or action["kind"] == "mcp" and action.get("args")):
        raise NoConsent("刪整個資料夾、丟掉修改、改守門設定不能登記成以後都不用問：每次先列清單問" if deletion(action) or action["kind"] == "run" else "登記長期的要寫整個工具，不寫 C- 編號")
    kind = tool_kind(cwd, action["names"][0]) if always and action["kind"] == "mcp" else ""
    if kind in (None, DELETES):
        raise NoConsent("這個工具會刪東西，不能登記成以後都不用問：每次先列清單問" if kind else f"先登記這個工具是哪一類：{called()} tool")
    pays = kind == PAYS
    if pays and not (limit and limit > 0 and field):
        raise NoConsent("花錢的要有上限才能登記長期：--limit <他說的總額> --field <那個工具裡金額的欄位名>")
    if always:
        times = None
    elif action["kind"] == "mcp":
        times = times or 1
    covered = {}
    for name in also:
        there = transcript_of(name)
        parse = _load("_runtime").parse_iso
        since = parse(said["at"] or "")
        found = once(said_since(there, 0)[0])
        if not found:
            raise NoConsent(f"使用者沒有在 {name} 說過話（工作線）：只說過一次的同意不能給它用，由使用者說話的這個對話執行")
        texts = {m["id"]: m["text"] for m in found if since is None or (parse(m.get("at") or "") or since) >= since}
        if unseen(book["seen"], texts):
            text = show_more(book["seen"], texts)
            save(book)
            raise NoConsent(f"先讀他之後在 {name} 說的話；沒有收回的意思，再跑同一行：\n{text}")
        covered[name] = length(there)
    taken = [*book["grants"], *(book.get("unproven") or {}).get("grants", ())]
    record = {"id": f"G-{len(taken) + 1}", "state": "open", **made_in(path), "message": dict(cite, at=said["at"]), "action": action, "cell": kept,
              **({"times": times} if times else {}), **({"for": covered} if covered else {}), **({"always": True} if always else {}), **({"after": True} if after else {}),
              **({"limit": limit, "field": field, "spent": 0} if pays else {}),
              **({"rule": rule_line(cwd, rule)} if rule else {}),
              "context": [place(path, c)[1] for c in dict.fromkeys(context)],
              "at": (now or datetime.datetime.now().astimezone()).isoformat(timespec="seconds")}
    old = "" if after else too_late(record, now)
    if old:
        raise NoConsent(old)
    late = [c["id"] for c in record["context"] if c["offset"] > cite["offset"]]
    if late:
        raise NoConsent(f"{'、'.join(late)} 是使用者那則之後才出現的，他回答的時候還沒看到")
    if list_file:
        file = pathlib.Path(cwd, list_file).resolve()
        if not file.is_file():
            raise NoConsent(f"沒有這個清單檔：{file}")
        when = _load("_runtime").parse_iso(said["at"]) if isinstance(said["at"], str) else None
        if when is not None and file.stat().st_mtime > when.timestamp() + 2:
            raise NoConsent(f"清單檔 {file.name} 在使用者說完之後改過：把現在的清單給他看，再記錄他的回覆")
        record["list"] = {"path": str(file), "sha": hashlib.sha256(file.read_bytes()).hexdigest()}
    left = not_named(action, evidence(book, record)) if deletion(action) else evidence(book, record) and []
    if left:
        near = "\n".join(f"  [{i}] {shown(t, 120)}" for i, t in who_names(path, cite["offset"], action, left))
        listed = with_context(path, cite["offset"], action, left)
        if listed:  # 6.2.0 (KI-656): the whole line, so that the next try is the one that counts
            given = [("--message", message), *(("--context", c) for c in [*context, *listed]), *((("--session", session),) if session else ()), *((("--transcript", transcript),) if transcript else ()),
                     *((("--list", list_file),) if list_file else ()), *((("--words", sentence),) if sentence else ()), *((("--note", note),) if note else ()), *(("--for", x) for x in also), ("--cwd", cwd)]
            common = _load("_common")
            row = [(k, common.shell_word(str(v))) for k, v in given]
            near += ("\n這幾則合起來每個名字都有。先看過：是在他說可以之前就給他看的清單，他答的就是它，才照抄這一行：\n  "
                     + (f"{run_line()} grant " + " ".join(f"{k} {v}" for k, v in row) + " " + common.shell_words(words, "--") if all(v for _, v in row)
                        else "剛才那一行，加 " + " ".join(f"--context {c}" for c in listed)))
        raise NoConsent(f"刪除要點名：使用者那則和你引用的訊息都沒有提到 {'、'.join(left)}{which_one(action, left, evidence(book, record))}。列出名稱的那則（你的清單、選項卡）用 --context <編號> 帶上，"
                        "或用 --list <清單檔>" + (f"。之前提到它的有：\n{near}" if near else "。之前的對話也沒有提到：先列給使用者看"))
    if action["kind"] not in ("mcp", "run", *OWN_KINDS) and remote_moved(path, cite["offset"], action, record):
        raise NoConsent("使用者說完之後改過 git 遠端設定：先告訴使用者現在會推到哪裡，等他回覆再記錄")
    if action["kind"] == SCOPE:
        named_by_him(action, evidence(book, record), path, cite["offset"])
    before = next((g for g in reversed(book["grants"]) if g["message"]["id"] == message and g.get("holds") and set(action["names"]) & set(g["holds"])), None)
    more = came_since(before, dict(action, names=[n for n in action["names"] if n in before["holds"]]), book) if before else ""
    if more:  # the same words again are no yes to what came after them
        raise NoConsent(more)
    holds = held_now(action, book)
    record.update({"holds": holds} if holds else {})
    if book["looked"] is None or cite["offset"] < book["looked"] and not any(g["state"] == "open" for g in book["grants"]):
        book["looked"], book["messages"], book["mark"] = cite["offset"], [], mark(path, cite["offset"])
    elif cite["offset"] < min((m["offset"] for m in book["messages"]), default=book["looked"]):
        before, _ = said_since(path, cite["offset"])
        book["messages"] = once([m for m in before if m["id"] not in {x["id"] for x in book["messages"]} and m["offset"] < book["looked"]] + book["messages"])
    catch_up(book)
    said_elsewhere(stored, asked, record, path, cwd)
    book["grants"].append(record)
    book["log"].append({"at": record["at"], "granted": record["id"], "action": action.get("text"), "words": cite["text"][:300]})
    save(book)
    if action["kind"] == SCOPE:
        point_to(book, record, cwd)
    return book, record


def same_step(one, two):
    """Do two grants ask for the same step, however the line is written? The same kind of thing done to the same place, with a name in common: a yes
    to push and one to delete are two steps, whatever message they come from."""
    a, b = one["action"], two["action"]
    if SCOPE in (a["kind"], b["kind"]):
        return bool(set(a["names"]) & set(b["names"])) if a["kind"] == b["kind"] else not outside(*((a, b) if a["kind"] == SCOPE else (b, a)))
    kinds = [x["kind"].partition(":")[0] if x.get("gone") else x["kind"] for x in (a, b)]  # codex:[...] holds the words themselves
    if kinds[0] != kinds[1] or any(a.get(key) != b.get(key) for key in ("gone", "repo", "remote")):
        return False
    if a.get("head") and a["head"] == b.get("head") and (one.get("always") or two.get("always")):
        return True  # a lasting one is for every version
    if a.get("args") and b.get("args") and a["args"] != b["args"]:
        return False
    if set(a["names"]) & set(b["names"]):
        return True
    if not a.get("head") or a["head"] != b.get("head"):
        return False
    first, second = ([*itertools.takewhile(lambda w: not w.startswith("-"), x["names"][0].split())] for x in (a, b))  # gh release create v1 | --title ...
    return first[:len(second)] == second[:len(first)]


def withdrawn(grant):
    """The cell with which he took GRANT back ({}: only that it ended so is known), or None. A yes that was used up can be taken back too (KI-509):
    his words are then no yes to the next time."""
    last = grant.get("last")
    if grant["state"] in ANSWERS[1:]:
        return last or {}
    return last if last and not goes_on(last) else None


def alike(stored, asked):
    """[(book, grant)] of the grants there are for the step of ASKED, newest first in each book; also those only a copy beside .git holds."""
    out = []
    for book in stored:
        for grant in reversed([*book["grants"], *(book.get("unproven") or {}).get("grants", ())]):
            try:
                if same_step(grant, asked):
                    out.append((book, grant))
            except (LookupError, TypeError, AttributeError):
                pass  # not written by this program
    return out


def taken_back(stored, asked, message, at):
    """KI-509: NoConsent when he took back what MESSAGE (said AT) agreed to. In the conversation of the grant every earlier message is meant as well;
    in others only this message: what he says there about the same step is another yes."""
    parse = _load("_runtime").parse_iso
    said, own = parse(at or ""), stored[0]["session"]
    for book, grant in alike(stored, asked):
        same = grant["message"]["id"] == message
        if same and grant["state"] == "open":
            with contextlib.suppress(NoConsent):
                ended_there(book, grant, None)
        no = withdrawn(grant)
        if no is None:
            continue
        back = grant.get("back") or {}  # when he said it, and which others ended with it unnamed
        when = parse(back.get("said") or "")
        if not same and not (book["session"] == own and said and when and said < when and no.get("message") != message):
            continue
        where = f"在對話 {no['from']} " if no.get("from") else ""
        words = f"他{where}說「{shown(no['words'], SHOWN)}」，總監記的是{no['judgement']}" if no.get("words") else f"記的是{grant['state']}"
        raise NoConsent(
            f"這則話不能再拿來登記「{shown(grant['action'].get('text') or '', 120)}」：{grant['id']} 登記過，後來{words}。先問使用者；"
            f"他說可以，用他新的那則話登記（{called()} messages 找編號，再 grant --message 新的編號 -- 這個指令）"
            + (f"。那次沒寫是哪一筆，{'、'.join(back['together'])} 一起結束了；讀過那句話，他說的不是這一件，就先記：{run_line()} read --session {book['session']}"
               + (f" --from {no['from']}" if no.get("from") else "") + f" --upto {no['message']} --verdict 同意 --grant {grant['id']}，再登記一次" if grant["id"] in back.get("together", ()) else ""))


def note_talk(folders, session, path):
    """KI-509: he writes in the conversation SESSION, whose file is PATH. Kept where the records of the project are, once there are any."""
    for place in folders if re.fullmatch(r"[\w-]+", session) else ():
        spots = [spot for spot in (place, *stand_ins(place)) if spot.is_dir() and any(spot.glob("*.json"))]
        kept = next((spot / TALKS / f"{session}.json" for spot in spots if (spot / TALKS / f"{session}.json").is_file()), None)
        if kept:
            os.utime(kept)
        elif spots:
            new = put(place, f"{TALKS}/{session}.json", lambda path_, beside: _load("_common").write_text_atomic(path_, json.dumps({"transcript": str(path)})))
            for old in sorted(new.parent.glob("*.json"), key=lambda p: p.stat().st_mtime)[:-KEEP_TALKS]:
                old.unlink()


def talks(folders):
    """{session: (its file, when he last wrote there as far as a hook saw it)} of note_talk(), the newest first."""
    out = {}
    for spot in dict.fromkeys(spot for folder in folders for spot in (folder, *stand_ins(folder), *([PASSED[folder]] if folder in PASSED else []))):
        for note in (spot / TALKS).glob("*.json") if (spot / TALKS).is_dir() else ():
            try:
                file, at = json.loads(note.read_text(encoding="utf-8"))["transcript"], note.stat().st_mtime
                if at > out.get(note.stem, ("", 0))[1]:
                    out[note.stem] = (str(file), at)
            except (OSError, ValueError, LookupError, TypeError):
                pass
    return dict(sorted(out.items(), key=lambda row: -row[1][1]))


def said_elsewhere(stored, asked, record, path, cwd):
    """KI-509: NoConsent with what he wrote in the other conversations of the project since the message of RECORD, when that message was used for this
    step before and nobody was shown it yet. What it means is read by the model; the same line again goes on."""
    book, parse, message = stored[0], _load("_runtime").parse_iso, record["message"]
    before = [(b, g) for b, g in alike(stored, asked) if g["message"]["id"] == message["id"] and (
        g["state"] != "open" or g.get("first") and not g.get("always"))]
    times = [parse((g.get("stopped") or {}).get("at") or message.get("at") or "") for _, g in before]  # until it was stopped each reminder named it
    if not before or None in times:
        return
    since, mine, texts, where, closed = min(times), {m["id"] for m in book["messages"]} | {message["id"]}, {}, {}, []
    for name, (file, last) in talks(places(cwd, record["action"].get("folder"))).items():
        try:
            if max(last, os.path.getmtime(file) if os.path.isfile(file) else 0) < since.timestamp() - 60 or name == book["session"]:
                continue
            with contextlib.suppress(NoConsent, OSError):
                file = str(transcript_of(name))
            if real(file) == real(path):
                continue
            if not same_host(file, str(path)):
                closed.append(name)
                continue
            for m in said_back(file, sys.maxsize, since)[0]:
                if m["id"] not in mine and m["id"] not in book["read"] and not m.get("unmarked") and (parse(m.get("at") or "") or since) >= since:
                    texts[m["id"]], where[m["id"]] = m["text"], f"對話 {name}，{m.get('at') or ''}"
        except OSError:
            closed.append(name)
    if closed:
        record["not_checked"] = "；".join(filter(None, [record.get("not_checked"), f"他之後在 {'、'.join(closed)} 說了什麼讀不到"]))
    if not unseen(book["seen"], texts):
        return
    shown_now = show_more(book["seen"], texts).rpartition("\n")[0]
    for ident, place_ in where.items():
        shown_now = shown_now.replace(f"[{ident}]", f"  [{ident}]（{place_}）", 1)
    left = unseen(book["seen"], texts)
    save(book)
    old_book, old = before[0]
    raise NoConsent(
        f"他這則話已經用過一次（{old['id']}）。再用之前，先讀他之後在這個專案別的對話說的話：\n{shown_now}\n"
        + (f"還有 {sum(left.values())} 句沒顯示：再跑同一行就接著列。" if left else "沒有收回的意思：再跑同一行就會登記，不用再問使用者。")
        + f"是收回，或看不出來：{run_line()} read --session {old_book['session']} --from 那個對話 --grant {old['id']} --verdict 不同意（或 不確定）"
          f" --cwd {_load('_common').shell_folder(cwd)}（依據的不是他在那裡的最後一句，加 --words \"那一句\"）")


def rule_line(cwd, spec):
    """KI-421: {"file", "line", "text"} of a line of the project's rule file, or NoConsent: which one is not the project's own rule."""
    name, _, number = str(spec).replace("\\", "/").rpartition(":")
    change, guard = _load("rule_change"), _load("hook_guard")
    top = (guard.git_text(cwd, "rev-parse", "--show-toplevel") or "").strip()
    named = name.strip("./") in {n.strip(".") for n in change.PROJECT_RULE_NAMES}
    if not number.isdigit() or not top or not named:
        raise NoConsent(f"{spec}：只認專案最上層的規則檔，寫成 AGENTS.md:12。套件裡的、別的專案的副本不算")
    lines = (guard.git_text(top, "show", f"HEAD:{name}") or "").splitlines()
    text = lines[int(number) - 1].strip() if 0 < int(number) <= len(lines) else ""
    try:
        now = (pathlib.Path(top) / name).read_text(encoding="utf-8-sig", errors="replace").splitlines()
    except OSError:
        now = []
    if not text or text not in (line.strip() for line in now):
        raise NoConsent(f"{spec}：這一行還沒提交，或是空的")
    own = {squeezed(line) for folder in (HERE.parent / "templates", HERE.parent / "docs", HERE.parent) for path in sorted(folder.glob("*.md"))
           for line in path.read_text(encoding="utf-8-sig", errors="replace").splitlines()}
    if squeezed(text) in own:
        raise NoConsent(f"{spec}：這一行是 DW 自己的範本裝進去的，不是使用者定的規則")
    return {"file": name, "line": int(number), "text": text}


def ask_about(cwd, rule, words):
    """What to ask the user when a rule file says something and he is not on record saying it."""
    line = rule_line(cwd, rule)
    return (f"規則檔裡的字誰都能寫，要對得到使用者說過的話。先找舊對話：{called()} messages --find <關鍵字>，找到就用 --session、--message 帶上。"
            f"找不到，用白話問他一次：「你的規則檔 {line['file']} 寫了『{shown(line['text'], 160)}』，以後 `{' '.join(words)}` 都不用再問你，對嗎？」他說對，再用那則訊息登記")


def find_words(path, word):
    """[(session, message)] of the user in every conversation the host keeps beside PATH, newest file first."""
    out = []
    for file in sorted(pathlib.Path(path).parent.glob("*.jsonl"), key=lambda p: -p.stat().st_mtime):
        out += [(file.stem, m) for m in once(said_since(file, 0)[0]) if word.lower() in m["text"].lower()]
    return out


def user_wrote(path):
    """Did a person write anything in this conversation? True when nobody can tell."""
    if not isinstance(path, str) or not os.path.isfile(path):
        return True
    for _, raw in lines_from(path, 0):
        if worth(raw) and spoken(entry_of(raw) or {}):
            return True
    return False


def remote_changed(path, offset):
    """A git remote / config command was run in the conversation after byte OFFSET."""
    edit = _load("hook_guard").REMOTE_EDIT
    return any("name" in one and one["name"] not in ("Read", "Grep", "Glob") and edit.search(json.dumps(one.get("input"), ensure_ascii=False))
               for one in calls_in(path, offset, b"git"))


def remote_moved(path, offset, action, record):
    """remote_changed(); a conversation nobody can read says nothing, so then the settings file of the repository must be older than his message,
    and the record says what was not looked at (6.0.0)."""
    try:
        return remote_changed(path, offset)
    except NotRead as error:
        if not action.get("remote"):  # nothing goes to a remote
            return False
        said = _load("_runtime").parse_iso(record["message"].get("at") or "")
        files = [f for f in (pathlib.Path(action["repo"] or "", name) for name in ("config", "config.worktree")) if f.is_file()]
        if said is None or not files or any(f.stat().st_mtime > said.timestamp() + 2 for f in files):
            raise NoConsent(f"{error}；這個專案的 git 設定檔在使用者說完之後改過（或看不出時間），沒辦法確定會推到同一個地方：告訴使用者現在會推到哪裡，等他回覆再記錄") from None
        record["not_checked"] = f"{error}：只看了這個專案的 git 設定檔，在他說完之後沒改過；整台電腦共用的 git 設定沒查"
        return False


def usable(grant, now=None):
    """Can this yes still let something through, or will it when the work is done (--after)?"""
    return grant["state"] == "open" and bool(grant.get("after") and not grant.get("ready") or not too_late(grant, now))


def yes_key(book, grant):
    return f"{book['session']}/{grant['id']}/{grant.get('at')}"


def open_keys(folders, session):
    """yes_key() of each yes the records of other conversations than SESSION show as usable. The files are only read as they stand (no conversation
    is opened): the cheap look before others_open(). The yes to the check before a stop has a line of its own (notices.mode_check)."""
    out = set()
    for spot in dict.fromkeys(spot for folder in folders for spot in (folder, *stand_ins(folder))):
        for path in spot.glob("*.json") if spot.is_dir() else ():
            try:
                data = read_file(path) if path.stem != session and b'"open"' in path.read_bytes() else None
                out |= {yes_key(data, g) for g in data["grants"] if usable(g) and g["action"]["kind"] != STOP_REMINDS} if data else set()
            except (OSError, LookupError, TypeError, ValueError, AttributeError):
                pass  # not written by this program
    return out


def used_up(grant):
    """Used for the last time in the last HOURS, and his words may be recorded once more (KI-509)."""
    first = _load("_runtime").parse_iso(grant.get("first") or "")
    return bool(first) and not grant.get("always") and grant["state"] in ("open", "done") and withdrawn(grant) is None and not usable(grant) \
        and datetime.datetime.now().astimezone() - first < datetime.timedelta(hours=HOURS) and not too_late(dict(grant, first=None))


def end_there(book, grant, session, cwd):
    """One yes of another conversation for a text in SESSION: what it is, his words, and the line that takes it back."""
    left = "用過了，同一則話還能再登記一次" if used_up(grant) else "以後都算" if grant.get("always") else "做完就發，還沒做完" if grant.get("after") and not grant.get("ready") else \
        f"還能用 {grant['times'] - (grant.get('used') or 0)} 次" if grant.get("times") else f"用過一次，{RETRY} 分鐘內還能再跑" if grant.get("first") else "一次，還沒用"
    return (f"  {grant['id']} {shown(grant['action'].get('text') or '', 120)}（{left}）他說：「{shown((grant.get('cell') or {}).get('words') or grant['message']['text'], 120)}」\n"
            f"    收回：{run_line()} read --session {book['session']} --from {session} --grant {grant['id']} --verdict 不同意 --cwd {_load('_common').shell_folder(cwd)}")


def others_open(path, folders, session, cwd):
    """6.0.0 (KI-489, KI-496): the yeses recorded in other conversations that still let something through there, each with the command that ends it, for
    `status` and `read` in this one (PATH). Without this, a no that is read here alone leaves them open there. A lasting one is named when he wrote
    something here that nobody read about it (elsewhere); none is where he wrote nothing (a worker)."""
    out, once_only, wrote = [], [], None
    for book in books(folders):
        if book["session"] == session or real(book["transcript"]) == real(path):
            continue
        told = [why for g in book["grants"] if g["state"] == "open" and g.get("always") for why in [elsewhere(book, g, {"transcript_path": str(path)})] if why]
        if told:
            save(book)
            out += told
        for g in (g for g in book["grants"] if not g.get("always") and (usable(g) or used_up(g))):
            wrote = bool(said_back(path, 1)[0]) if wrote is None else wrote
            once_only += [end_there(book, g, session, cwd)] if wrote else []
    return "".join(f"\n別的對話登記的長期同意還有效：{why}" for why in out) + (
        "\n他在別的對話同意過、現在還用得出去或能再登記的（他在這裡說的話是要收回，就跑那一行；依據的不是他最後那句，加 --words \"那一句\"）：\n" + "\n".join(once_only) if once_only else "")


def mark_read(book, upto, verdict, only=(), now=None, sentence=None, note="", there=None):
    """Read every message up to UPTO. verdict: one of ANSWERS, about the grants there are, or STANDS: 同意 and STANDS = they still stand; the other two end
    them (or only those named). A grant that goes on needs every sentence of these messages shown first. -> (read, ended).
    THERE (KI-496): another conversation, he said it in that one; without UPTO it is the last thing he said there (that holds SENTENCE, if given)."""
    catch_up(book)
    if there and there != book["session"]:
        talk = talk_in(book, str(transcript_of(there)))
        last = next((m for m in reversed(talk["said"]) if (m["id"] == upto if upto else squeezed(sentence or "") in squeezed(m["text"]))), None)
        if last is None:
            raise NoConsent(f"使用者在 {there} 沒有說過這一則：{called()} messages --session {there}")
        return read_there(book, talk, last["id"], verdict, only, now, sentence, note)
    if not upto:
        raise NoConsent(f"--upto 是他說的哪一則：{called()} status 列出編號")
    for name, talk in book.get("others", {}).items():
        if not talk["looked"] and not talk["said"]:  # only its name was kept (fold)
            try:
                talk["said"] = once(said_back(str(transcript_of(name)), HEARD)[0])[-HEARD:]
            except (NoConsent, OSError):
                pass
    there = next((t for t in book.get("others", {}).values() if any(m["id"] == upto for m in t["said"])), None)
    if there is not None and not any(upto in (m["id"], m.get("was")) for m in book["messages"]):
        return read_there(book, there, upto, verdict, only, now, sentence, note)
    last = next((m for m in book["messages"] if upto in (m["id"], m.get("was"))), None)
    if last is None:
        raise NoConsent(f"沒有這則還沒讀的訊息：{upto}（用 {called()} status 看）")
    done = [m for m in book["messages"] if m["offset"] <= last["offset"] and m["id"] not in book["read"]]
    only = family(book, only)
    running = [g for g in book["grants"] if g["state"] == "open"]
    about = [g for g in running if (not only or g["id"] in only) and g["message"]["offset"] <= last["offset"] and g["message"]["id"] != last["id"]]
    if not sentence and verdict != STANDS and len(last["text"]) > SHOWN:
        raise NoConsent("最後那則很長，要寫依據的是哪一句：--words \"那一句\"")
    kept = read_cell(verdict, sentence, last, [g for g in book["grants"] if g in about or g["id"] in only], note, [m["text"] for m in book["messages"] if m["offset"] <= last["offset"]], now)
    ending = [] if goes_on(kept) else about
    swept = [g["id"] for g in book["grants"] if g in ending or g["state"] != "open" and withdrawn(g) is None and g["message"]["offset"] < last["offset"]]
    since = (done or [last])[0].get("at")  # one of the messages read with it may be his new yes: only what he said before all of them is taken back
    back = {**({"said": since} if since else {}), **({"together": swept} if len(swept) > 1 and not only else {})}
    left = unseen(book["seen"], {m["id"]: m["text"] for m in pending(book) if m["offset"] <= last["offset"]})
    if left and len(ending) < len(running):  # a stop needs nothing; what goes on needs all of it read
        text = shown_now(book, [m for m in pending(book) if m["offset"] <= last["offset"]])
        save(book)
        raise NoConsent(f"還沒記：這幾則他的話沒有給你看過，現在列在下面。讀完，沒有收回的意思就再跑同一行：\n{text}")
    for m in done:
        book["read"][m["id"]] = kept
    for g in about:
        g["last"] = kept
    for g in ending:
        g["state"], g["back"] = kept["judgement"], back
    judge_used(book, only, kept, back, last["offset"])
    ended = [g["id"] for g in ending]
    book["log"].append({"at": kept["at"], **made_in(book["transcript"]), "read": [m["id"] for m in done], "cell": kept, "ended": ended, "words": [m["text"][:300] for m in done]})
    save(book)
    return done, ended


def family(book, only):
    """ONLY, the grants named, and the open ones for the same step from the same message: his words were recorded once more (KI-509)."""
    named = [g for g in book["grants"] if g["id"] in only]
    return [*only, *(g["id"] for g in book["grants"] if g["state"] == "open" and g["id"] not in only and any(
        g["message"]["id"] == one["message"]["id"] and same_step(g, one) for one in named))]


def judge_used(book, only, kept, back, offset=None):
    """KI-509: what KEPT says about the grants that are not running any more (ONLY: the named ones; OFFSET: those said before it). A no is kept with
    them, so that the same words do not count again. 同意 for a named one that ended together with others: this one was not meant."""
    for g in book["grants"]:
        if g["state"] == "open" or only and g["id"] not in only or offset is not None and g["message"]["offset"] >= offset:
            continue
        no = withdrawn(g)
        if no is None and not goes_on(kept):
            g["last"], g["back"] = kept, back
        elif no and only and goes_on(kept) and g["id"] in (g.get("back") or {}).get("together", ()) and no.get("message") == kept["message"]:
            g["state"], g["last"] = "done", kept


def ran_after(path, text, since):
    """(command, end of its answer, when) of the last call in PATH whose command holds TEXT, whose answer came after SINCE and is no error."""
    asked, found = {}, None
    parse = _load("_runtime").parse_iso
    for one in calls_in(path):
        given = one.get("input") if isinstance(one.get("input"), dict) else {}
        if "name" in one and isinstance(given.get("command"), str) and text in given["command"] and "consent.py" not in given["command"] and called() not in given["command"]:
            asked[one.get("id")] = given
        elif "name" not in one and one.get("id") in asked:
            at = parse(one.get("at") or "")  # an answer that does not say whether it failed is no pass
            found = None if one.get("failed") is not False or at is None or at < since else (asked[one["id"]], str(one.get("text") or ""), one["at"])
    if found is None:
        raise NoConsent(f"這個對話裡沒有「{text}」在最後一次提交之後跑過、而且沒失敗的紀錄：先跑檢查")
    if found[0].get("run_in_background"):
        raise NoConsent("那一次是放在背景跑，紀錄裡沒有結果：--ran 指到讀出結果的那一次")
    if "NOT_CHECKED" in found[1]:
        raise NoConsent("那次檢查印了 NOT_CHECKED（沒查），不算通過")
    return found[0]["command"], found[1].strip()[-400:], found[2]


def ready(book, ident, text, transcript, cwd, now=None):
    """「做完就發」: the checks passed on what is there now. The program finds the run in the conversation's record and binds the commit to it."""
    grant = next((g for g in book["grants"] if g["id"] == ident and g.get("after") and g["state"] == "open"), None)
    if grant is None:
        raise NoConsent(f"沒有進行中的「做完就發」：{ident}")
    guard, folder = _load("hook_guard"), grant["action"]["folder"]
    left = (guard.git_text(folder, "status", "--porcelain", "--untracked-files=no") or "").strip()
    if left:
        raise NoConsent("還有改了沒提交的檔，檢查過的和要發的不是同一份：先提交，再跑檢查")
    action = resolve(shlex.split(grant["action"]["text"]), folder)
    if not all(action["at"].values()):
        raise NoConsent("這裡沒有要發的分支或標籤")
    stamp = max(int((guard.git_text(folder, "log", "-1", "--format=%ct", sha) or "0").strip() or 0) for sha in action["at"].values())
    command, said, at = ran_after(transcript, text, datetime.datetime.fromtimestamp(stamp, datetime.timezone.utc))
    grant["ready"] = {"at": action["at"], "ran": command[:300], "said": said, "when": at, **made_in(transcript)}
    book["log"].append({"at": (now or datetime.datetime.now().astimezone()).isoformat(timespec="seconds"), "ready": ident, "ran": command[:300]})
    save(book)
    return grant


def read_there(book, talk, upto, verdict, only=(), now=None, sentence=None, note=""):
    """mark_read() for what he said in another conversation, about the lasting grants of this one (KI-421) or those named (KI-496)."""
    last = next(m for m in talk["said"] if m["id"] == upto)
    done = [m for m in talk["said"] if m["offset"] <= last["offset"] and m["id"] not in book["read"]]
    only = family(book, only)
    about = [g for g in book["grants"] if g["state"] == "open" and (g["id"] in only if only else g.get("always"))]
    spent = [g for g in book["grants"] if g["id"] in only and g["state"] != "open" and (withdrawn(g) is None or (g.get("back") or {}).get("together"))]
    if only and not about and not spent:
        raise NoConsent(f"{'、'.join(only)} 不在進行中（{'、'.join(g['state'] for g in book['grants'] if g['id'] in only) or '沒有這一筆'}），不用再收回")
    kept = read_cell(verdict, sentence, last, about + spent, note, [m["text"] for m in talk["said"]], now)
    kept["from"] = next(name for name, one in book["others"].items() if one is talk)
    back = {**({"said": last["at"]} if last.get("at") else {}), **({"together": [g["id"] for g in about]} if len(about) > 1 and not only else {})}
    left = unseen(book["seen"], {m["id"]: m["text"] for m in done})
    if left and goes_on(kept):
        raise NoConsent(not_seen_text(left))
    for m in done:
        book["read"][m["id"]] = kept
    for g in about:
        g["last"] = kept
        g.update({} if goes_on(kept) else {"state": kept["judgement"], "back": back})
    if only:
        judge_used(book, only, kept, back)
    ended = [] if goes_on(kept) else [g["id"] for g in about + spent]
    book["log"].append({"at": kept["at"], **made_in(book["transcript"]), "read": [m["id"] for m in done], "cell": kept, "ended": ended, "words": [m["text"][:300] for m in done]})
    save(book)
    return done, ended


STOPPED = "停用"


def stop_lasting(folders, version, write=True):
    """6.0.0 (KI-422): the project goes back to a version that has no lasting yes: each open one is stopped, not deleted.
    ["<id> <command>"] of them. It stays stopped after the next upgrade: the director reads his sentence and records it again."""
    out = []
    for book in books(places(*folders)):
        found = [g for g in book["grants"] if g["state"] == "open" and g.get("always")]
        out += [f"{g['id']} {g['action'].get('text') or ''}".strip() for g in found]
        for g in found if write else ():
            g["state"] = STOPPED
            g["stopped"] = {"at": datetime.datetime.now().astimezone().isoformat(timespec="seconds"), "why": f"退回 {version}"}
        if write and (found or "unproven" in book):  # that version does not look beside .git: what ended there is written into .git too
            save(book)
    return out


def stopped(folders):
    """The lasting yeses a rollback stopped and nobody recorded again."""
    rows = [g for book in books(places(*folders)) for g in book["grants"] if g.get("always")]
    again = {g["action"].get("text") for g in rows if g["state"] == "open"}
    return [f"{g['id']} {g['action'].get('text') or ''}".strip() for g in rows if g["state"] == STOPPED and g["action"].get("text") not in again]


def transcript_there():
    """A conversation of this host to start from where no hook gave one: the one this runs in, else the folder they are in."""
    try:
        return str(transcript_of(os.environ.get("CLAUDE_CODE_SESSION_ID")))
    except (NoConsent, OSError):
        return ""


def used(folder, last=12):
    """What was let through in this project and the words it rests on: note lines for the final report (gate_check --final)."""
    out, here, start = [], places(str(folder)), transcript_there()
    rows = [(b, g, None) for b in books(here) for g in b["grants"]]
    known = {seal_of(b["session"], g) for b, g, _ in rows}
    rows += [(b, g, set(map(str, here))) for b, g in (scopes(here, start) if start else ()) if seal_of(b["session"], g) not in known]
    for book, g, only in rows:  # ONLY: a scope recorded in another project; what it let through here
        ran = [row for row in book["log"] if row.get("grant") == g["id"] and (only is None or row.get("where") in only)]
        if ran:
            out.append((ran[-1]["at"], f"~ 依使用者的話做過：{ran[-1].get('ran') or g['action']['text']}（{ran[-1]['at']}，{len(ran)} 次）"
                                       f" 原話：「{shown((g.get('cell') or {}).get('words') or g['message']['text'], 160)}」"))
    out = [line for _, line in sorted(out)]
    return out if len(out) <= last else [f"~ 更早還有 {len(out) - last} 項：{called()} status", *out[-last:]]


def standing(folder):
    """The open grants of this project as {action, words, scope, source, at}, for the reminder not to ask twice."""
    return [{"action": g["action"]["text"], "words": g["message"]["text"][:200], "scope": g["action"]["text"], "at": g["at"],
             "source": f"{called()} {g['id']}"} for b in books(places(str(folder))) for g in b["grants"] if g["state"] == "open"]


# ---- what the model judged (6.0.0, KI-408, KI-410): one record for every tool that asks ----

def judgements(cwd):
    """{"rows": {key: row}, "asked": {conversation: {tool: ...}}} of the project of CWD; empty when there is none."""
    place = home(cwd)
    data, new = judged_file(place / JUDGED), False
    JUDGED_WAS[str(place / JUDGED)] = json.dumps(data)
    for spare in stand_ins(place):
        if (spare / JUDGED).is_file():
            try:
                new = fold_judged(data, judged_file(spare / JUDGED)) or new
            except (LookupError, TypeError, ValueError, AttributeError):
                pass  # not written by this program
    if place in PASSED:
        for key, row in judged_file(PASSED[place] / JUDGED)["rows"].items():
            if isinstance(row, dict) and row.get("judgement") in STRICT and row["judgement"] != ANSWERS[0] and KINDS.get(row["judgement"]) is not False:
                data["rows"].setdefault(key, row)
    if new and cannot_write(place) is None:  # looked up once: from now on it stands in .git
        try:
            write_judged(place / JUDGED, {k: v for k, v in data.items() if k != "unproven"})
        except OSError:
            pass
    return data


JUDGED_WAS = {}  # what each of these files said when this program read it


def write_judged(path, data):
    """6.2.0: two tools at work at once each wrote the whole file, and the judgement of one was gone."""
    was = JUDGED_WAS.get(str(path))
    if was is None:
        return write_file(path, data)
    JUDGED_WAS[str(path)] = json.dumps(_load("_common").write_kept(path, data, json.loads(was)))


def judged_file(path):
    try:
        data = json.loads(path.read_text(encoding="utf-8"))
    except (OSError, ValueError):
        data = {}
    data = data if isinstance(data, dict) else {}
    return {"schema_version": 1, "rows": dict(data.get("rows") or {}), "asked": dict(data.get("asked") or {}), "small": [r for r in data.get("small") or [] if isinstance(r, dict)]}


STRICT = {name: n for names in ((ANSWERS[0], ANSWERS[2], ANSWERS[1]), ("查詢", "可還原", "送出", PAYS, DELETES)) for n, name in enumerate(names)}  # the more, the stricter


def seal_judged(key, row):
    """The mark of a judgement (KEY: of a row; "small": of a small fix), as seal_of() for a grant."""
    return seal(row.get("by"), key, {k: v for k, v in row.items() if k in ("judgement", "words", "note", "covers", "at", "files", "why", "session", "size")})


def believed(key, row):
    """Was this judgement, found beside .git, recorded by a run of this program in its conversation?"""
    try:
        return bool(row.get("by")) and printed(seal_judged(key, row), row.get("size"), str(transcript_of(row["by"])))
    except (NoConsent, OSError):
        return False


def fold_judged(data, beside):
    """DATA with what the copy BESIDE .git says, as fold() does it for a book; True when a run was found for something new in it."""
    new, left = False, data.setdefault("unproven", {"rows": {}, "small": []})
    for key, row in beside["rows"].items():
        mine, said = data["rows"].get(key), row.get("judgement")
        if mine and mine.get("judgement") in STRICT and (STRICT.get(said, -1), str(row.get("at"))) <= (STRICT[mine["judgement"]], str(mine.get("at"))):
            continue
        if said and (said == ANSWERS[0] or KINDS.get(said) is False or said not in STRICT):
            if believed(key, row):
                new = True
            else:
                left["rows"][key] = row
                row = {k: v for k, v in row.items() if k not in ("judgement", "words", "note", "covers")}
        seen = {i: max((mine or {}).get("seen", {}).get(i, 0), row.get("seen", {}).get(i, 0)) for i in {**(mine or {}).get("seen", {}), **row.get("seen", {})}}
        if not mine or row.get("judgement"):
            data["rows"][key] = mine = {**(mine or {}), **row}
        mine.update({"seen": seen} if seen else {})
    data["asked"] = {**beside["asked"], **{talk: {**(beside["asked"].get(talk) or {}), **rows} for talk, rows in data["asked"].items()}}
    for row in beside["small"]:
        if row not in data["small"]:
            if believed("small", row):
                data["small"].append(row)
                new = True
            else:
                left["small"].append(row)
    return new


def keep_judgements(cwd, data):
    """The rows nobody judged and the oldest conversations go first; what was judged about a tool stays."""
    rows = sorted(data["rows"].items(), key=lambda r: (bool(r[1].get("judgement")), r[1].get("at") or ""))
    data["rows"] = dict(rows[-KEEP_ROWS:])
    data["asked"] = dict(list(data["asked"].items())[-40:])
    data["small"] = data["small"][-40:]
    left = data.pop("unproven", None)

    def write(path, beside):
        more = {"rows": {**data["rows"], **{k: r for k, r in left["rows"].items() if not data["rows"].get(k, {}).get("judgement")}}, "small": [*left["small"], *data["small"]]} \
            if beside and left else {}
        write_judged(path, {**data, **more})
    try:
        return put(home(cwd), JUDGED, write)
    finally:
        data.update({"unproven": left} if left else {})


def ask_to_read(cwd, about, words, context=(), now=None):
    """6.0.0 (KI-408): (cell, text) of a text only the model can understand. cell: what it judged about exactly these words, then text
    is None; or None and the text to print: the words, the messages around them (context: [{"id", "text"}] of around()), and how to
    keep the judgement. The program never says what the words mean."""
    own = _load("_runtime").project_rule("consent_reading", cwd)  # the project's own rule wins
    if own:
        return cell(ANSWERS[0], words, "", about, f"{own['use']}（專案規則：{own['source']}）", now=now), None
    key = "J-" + digest(f"{about}\n{words}")[:8]
    data = judgements(cwd)
    row = data["rows"].get(key) or {}
    if row.get("judgement") in ANSWERS:
        return row, None
    row = {"about": about, "at": row.get("at") or stamp_of(now), "seen": dict(row.get("seen") or {}),
           "texts": {key: words.strip(), **{m["id"]: m["text"] for m in context}},
           "message": next((m["id"] for m in context if m.get("this")), "")}
    printed = "\n".join(f"  | {line}" for line in piece(row["seen"], key, words.strip()).splitlines())
    near = [f"  [{m['id']}] {piece(row['seen'], m['id'], m['text'])}" for m in context if not m.get("this")]
    if row["message"]:
        near.insert(0, f"  這句話所在的那則 [{row['message']}] {piece(row['seen'], row['message'], row['texts'][row['message']])}")
    data["rows"][key] = row
    try:
        keep_judgements(cwd, data)
    except OSError as error:
        return None, f"{about}\n  使用者的話：{words}\n  （{type(error).__name__}：判斷記錄寫不進 {home(cwd)}）"
    place = f"--cwd {_load('_common').shell_folder(cwd)}"
    left = unseen(row["seen"], row["texts"])
    lines = [about, printed, *(["  前後的話："] + near if near else []), *(["  " + not_seen_text(left, key) + " " + place] if left else []),
             f"  請讀完自己判斷，記一格（總監記）：同意／不同意／不確定。只有「同意」算數；不同意、不確定：{ASK_AGAIN}。",
             f"  {run_line()} judged {key} 同意|不同意|不確定 {place}（話很長時加 --words \"依據的那一句\"）"]
    return None, "\n".join(lines)


# KI-404: the checks that stop at words. No fact says whether the words mean it, so they go on stopping, and the Director who read them lets
# this one go with one line why. Closed list: a step the user is asked about first (money, publishing, deleting, looser safety, another
# direction, what he asked for) is never in it; that needs his own words (grant, ask_to_read).
READ_AND_GO = {
    "review_pack": "送審圖包的檔名和文字", "order_examples": "改防護的工單有沒有寫反例",
    "same_work": "看起來像同一件事的工作", "handover_checks": "交接前的四件事有沒有查過", "handover_answers": "交接小考的答案意思對不對",
    "report_words": "交件報告裡的字句", "survey": "找現成做法的候選和搜尋", "plan_words": "計畫表的理由和處理方式", "rule_text": "規則檔改過的句子是不是規則",
    "rule_row": "規則檔的句子要不要登記", "heavy_work": "用量到停止線時，這個指令是不是大工作",
    "repeat_call": "同樣的呼叫再來一次", "score_table": "完成度表寫的階段是不是延後", "outside_text": "檔案裡像在對 AI 下指令的字",
    "open_items": "初衷卡「未決事項」只有一句、沒有標記的那一句",
    "who_it_is": "名字裡有總監的名字、其實是另一個人"}
FOR_NOW = ("heavy_work", "repeat_call")  # true for now only: counts HOURS hours


def words_checks():
    """READ_AND_GO and the checks a platform version adds: "read_and_go": {"NAME": "WHAT IT IS"} in its VARIANT.json. The closed list above
    holds for them too. ValueError: it cannot be read, or it says something else about a check that is here already."""
    rows, (values, problems) = dict(READ_AND_GO), _load("variant_info").variant_values("read_and_go")
    if problems:
        raise ValueError("; ".join(problems))
    for name, more in values.items():
        if not isinstance(more, dict) or not all(re.fullmatch(r"[a-z][a-z0-9_]*", k) and isinstance(v, str) and v.strip() for k, v in more.items()):
            raise ValueError(f'{name}: read_and_go is written {{"check_name": "what it is"}}')
        for key, about in more.items():
            if rows.setdefault(key, about) != about:
                raise ValueError(f"{name}: read_and_go {key} is the name of another check already")
    return rows


def stopped_at(cwd, name, words, bind="", now=None):
    """(key, the Director's reason or None) of WORDS the check NAME stops at. BIND: the thing itself (its text or hash); when it changes he reads again."""
    rows = words_checks()
    if name not in rows:
        raise KeyError(f"no check is named {name} (read_and_go)")
    about, words = rows[name], _load("secret_mask").mask(words.strip())[0]
    key, data = "J-" + digest("\n".join((about, words, *([bind] if bind else []))))[:8], judgements(cwd)
    row = data["rows"].get(key)
    if row is None:
        row = data["rows"][key] = {"about": about, "check": name, "at": stamp_of(now), "seen": {key: len(words)}, "texts": {key: words}, "message": ""}
        keep_judgements(cwd, data)  # seen: the check prints them whole beside the key
    kept, now = _load("_runtime").parse_iso(row.get("at") or ""), now or datetime.datetime.now().astimezone()
    late = name in FOR_NOW and (kept is None or now - kept > datetime.timedelta(hours=HOURS))
    return key, row["note"] if agreed(row) and said_why(row.get("note")) and not late else None


def said_why(note):
    return isinstance(note, str) and not _load("gate_check").no_words(note)


def let_go(cwd, row, judgement, note, session, transcript=None):
    """KI-404: the Director lets words go that a check stopped at. His reason is written into the record of rule changes first; no record, no
    way past. Not from a conversation in which the user wrote nothing: that is a worker's."""
    if judgement != ANSWERS[0]:
        return
    if not said_why(note):
        raise NoConsent("要寫一句理由：--note \"為什麼這裡沒有問題\"")
    try:
        talk = transcript_of(session, transcript)
    except (NoConsent, OSError):
        if transcript:  # one was named and it is not this conversation's
            raise
        talk = None  # no conversation to look into on this platform: hook_guard.py looks at who runs it
    if talk is not None and not user_wrote(str(talk)):
        raise NoConsent("使用者沒在這個對話說過話，這是工作線：把這一段回報給總監，由他讀過再記")
    common, log = git_folder(cwd), _load("audit_log")
    path = log.default_log_path(common) if common else str(home(cwd) / "rule-changes.jsonl")
    if common and cannot_write(pathlib.Path(log.expand(path)).parent):  # KI-440: the record is still made, beside .git like the judgement itself
        path = next((str(spot / "rule-changes.jsonl") for spot in stand_ins(home(cwd), True) if cannot_write(spot) is None), path)
    try:
        pathlib.Path(log.expand(path)).parent.mkdir(parents=True, exist_ok=True)
        _load("rule_change").log_override(path, f"READ:{row['check']}", " ".join(note.split()), f"{row['about']}：{shown(next(iter(row['texts'].values())), 300)}",
                                          session)
    except (OSError, ValueError, log.AuditError) as error:
        raise NoConsent(f"規則改動紀錄寫不進去（{type(error).__name__}），沒有紀錄就不放行：{path}")
    return path


def judged(cwd, key, judgement, sentence=None, note="", now=None, session=None, transcript=None):
    """Keep the cell about a text ask_to_read or stopped_at showed. 同意 is refused until all of the words were shown."""
    data = judgements(cwd)
    row = data["rows"].get(key)
    if not row or not isinstance(row.get("texts"), dict):
        raise NoConsent(f"這個專案沒有 {key}：照提醒印的那一行跑（含 --cwd）")
    words = row["texts"].get(key, "")
    if not sentence and len(words) > SHOWN and not row.get("check"):
        raise NoConsent("這段話很長，要寫依據的是哪一句：--words \"那一句\"")
    kept = cell(judgement, sentence or words, row.get("message"), row["about"], note, list(row["texts"].values()), now)
    left = unseen(row.get("seen") or {}, row["texts"])
    if agreed(kept) and left:
        raise NoConsent(not_seen_text(left, key))
    if row.get("check"):
        row["log"] = let_go(cwd, row, kept["judgement"], note, session, transcript)
    row.update(kept, **by_run(session, transcript))
    keep_judgements(cwd, data)
    return row


def by_run(session, transcript=None):
    """The conversation a judgement is recorded in and how long it is now, for believed(); {} when nobody can tell."""
    try:
        return {"by": session, "size": length(transcript_of(session, transcript))} if session else {}
    except (NoConsent, OSError):
        return {}


def around(cwd, words, session=None):
    """The user's message that holds WORDS in this conversation (this: True) and those just before and after it: facts to read."""
    try:
        path = transcript_of(session or os.environ.get("CLAUDE_CODE_SESSION_ID"))
        said = once(said_since(path, line_at(path, max(0, length(path) - 4 * CHUNK))[0])[0])
    except (NoConsent, OSError):
        return []
    plain = squeezed(words)
    at = next((n for n in range(len(said) - 1, -1, -1) if plain and plain in squeezed(said[n]["text"])), None)
    return [] if at is None else [{"id": m["id"], "text": m["text"], "this": n == at} for n, m in enumerate(said) if at - 2 <= n <= at + 2]


# ---- what an MCP tool does (6.0.0, KI-410) ----

SMALL_FILES = 3


def small(cwd, files, why, session, now=None):
    """6.0.0 (X-50): the Director makes a small fix himself (a typo, a colour, one number): which files, and what he changes. Whether it is
    small he judges; looked up here: each file is there and named in full, there are few, and none is a core file of the project."""
    guard, why = _load("hook_guard"), " ".join(str(why or "").split())
    if not session:
        raise NoConsent("不知道是哪個對話（--session）")
    if len(why) < 4:
        raise NoConsent("--why 寫一句改了什麼")
    if not files or len(files) > SMALL_FILES:
        raise NoConsent(f"寫出要改的檔，最多 {SMALL_FILES} 個；更多就不是小東西，開工單")
    paths = [guard.arg_path(f, cwd) for f in files]
    gone = [f for f, p in zip(files, paths) if not os.path.isfile(p)]
    if gone:
        raise NoConsent(f"沒有這個檔：{'、'.join(gone)}（小東西是改已經有的檔，名字要寫完整）")
    core = [f for f, p in zip(files, paths) if guard.core_file(p, cwd)]
    if core:
        raise NoConsent(f"{'、'.join(core)} 是登記過的核心檔：開工單，不當小東西改")
    data = judgements(cwd)
    data["small"].append({"files": paths, "why": why[:300], "session": session, "at": stamp_of(now), **by_run(session)})
    keep_judgements(cwd, data)
    return paths


def small_files(cwd, session, now=None):
    """The files this conversation may fix by itself: recorded in the last HOURS hours."""
    since = (now or datetime.datetime.now().astimezone()) - datetime.timedelta(hours=HOURS)
    return {p for r in judgements(cwd)["small"] if session and r.get("session") == session and (_load("_runtime").parse_iso(r.get("at") or "") or since) > since for p in r.get("files") or []}


def tool_known(cwd, tool, kind, note="", now=None, session=None, transcript=None, asks=None):
    """What an MCP tool (or every other tool of its server: mcp__server) does, as the Director registers it: one of KINDS. ASKS (6.1.0, KI-533): the tools
    of a server to ask about all the same, each once in a conversation."""
    if not re.fullmatch(r"mcp__\S+", tool):
        raise NoConsent(f"{tool} 不是外掛工具的完整名稱（mcp__伺服器__工具，或 mcp__伺服器）")
    if kind not in KINDS:
        raise NoConsent(f"看到「{shown(kind)}」，要寫它是哪一類：{KINDS_HELP}")
    if asks is not None and (KINDS[kind] or "__" in tool[5:]):
        raise NoConsent("--asks 只用在整個外掛（mcp__伺服器）登記成「查詢」或「可還原」時")
    server, _, one = tool[5:].partition("__")
    asked = sorted({a.strip().rsplit("__", 1)[-1] for a in (asks or "").split(",")} - {"", "無"})
    acts = json.loads((HERE / "guard_rules.json").read_text(encoding="utf-8"))["mcp_read"].get(server, [])
    acts = [a for a in acts if a == one or not one and a not in asked]
    if kind == "查詢" and acts:
        raise NoConsent(f"{'、'.join(acts)} 不只是查詢（會改動、送出或執行任意程式），不能這樣登記" + ("" if one else "：列進 --asks"))
    data = judgements(cwd)
    data["rows"][tool] = {"about": "外掛工具", "at": stamp_of(now), "judgement": kind, "note": note.strip(), **({} if asks is None else {"asks": asked}), **by_run(session, transcript)}
    if EVERYWHERE.fullmatch(tool):
        rows = {**on_this_pc(), tool: data["rows"][tool]}  # as something else than 查詢 it is dropped when read: nowhere does it only look any more
        with contextlib.suppress(OSError):
            write_file(pathlib.Path.home() / ".claude" / FOLDER / JUDGED, {"rows": rows})
    return keep_judgements(cwd, data)


# A plug-in with one name in every project of this user: a connector of his account (its number) or a plug-in he installed. What a project names itself is
# not one: elsewhere that name may be something else.
EVERYWHERE = re.compile(r"mcp__([0-9a-f]{8}(-[0-9a-f]{4}){3}-[0-9a-f]{12}|plugin_(?:(?!__).)+)")


def on_this_pc():
    """{plug-in: row} of those the Director registered as only looking, in whatever project (6.1.0): read once for the computer, not once a project."""
    return {k: r for k, r in judged_file(pathlib.Path.home() / ".claude" / FOLDER / JUDGED)["rows"].items() if r.get("judgement") == "查詢" and EVERYWHERE.fullmatch(k)}


def tool_rows(cwd):
    """{tool or plug-in: row} that counts in the project of CWD; what the project says itself comes first."""
    return {**on_this_pc(), **{k: r for k, r in judgements(cwd)["rows"].items() if r.get("judgement") in KINDS}}


def tool_kind(cwd, tool, server=None):
    """The KIND registered for this tool, else for its server, else None."""
    rows = tool_rows(cwd)
    return next((rows[name]["judgement"] for name in (tool, server) if name in rows), None)


def tool_asks(cwd, server):
    """The tools to ask about of a server that was registered with its list, else None."""
    return tool_rows(cwd).get(server, {}).get("asks")


def call_key(tool, given):
    """The number of one call: the tool and exactly this input."""
    return "C-" + digest(f"{tool}\n{json.dumps(given or {}, ensure_ascii=False, sort_keys=True)}")[:8]


def tool_call(call, tool, now=None):
    """(True, "") when the user agreed to this call of a tool that pays, sends or deletes; else (False, what to do). Asked at every
    call: a grant covers this tool with this input (or, without a C- key, any input) and is used up by it."""
    cwd = call.get("cwd") if isinstance(call.get("cwd"), str) else os.getcwd()
    given = json.dumps(call.get("tool_input") or {}, ensure_ascii=False, sort_keys=True)
    key, data = call_key(tool, call.get("tool_input")), judgements(cwd)
    found, why = check(tool_action(call, tool, key=key), call, now)
    if found:
        return True, ""
    if key not in data["rows"]:
        data["rows"][key] = {"about": "外掛工具的一次呼叫", "tool": tool, "at": stamp_of(now)}
        try:
            keep_judgements(cwd, data)
        except NoRoom as error:
            return False, str(error)
    return False, (f"這次要送出的內容：{shown(given, SHOWN)}\n{why}\n使用者同意過這一次：總監記一格再照原樣呼叫 {run_line()} grant "
                   f"--message <編號> --cwd {_load('_common').shell_folder(cwd)} -- {_load('_common').shell_word(tool) or '這個工具的全名'} {key}（編號用 {called()} messages 看；同意好幾次就去掉 {key}，加 --times 次數）。"
                   f"不同意、不確定，或還沒問：{ASK_AGAIN}")


def same_answer(call, first):
    """Were this call and the FIRST one (its tool_use_id) made in the same assistant message, so nobody read the question yet?
    None when the transcript does not tell."""
    path, ident = call.get("transcript_path"), call.get("tool_use_id")
    if not (isinstance(path, str) and os.path.isfile(path) and ident and first):
        return None
    made = {}
    for _, raw in lines_from(path, line_at(path, max(0, length(path) - CHUNK // 8))[0]):
        for one in (ident, first):
            if b'"tool_use"' in raw and one.encode() in raw and one not in made:
                message = (entry_of(raw) or {}).get("message")
                if isinstance(message, dict) and any(isinstance(p, dict) and p.get("id") == one for p in message.get("content") or []):
                    made[one] = message.get("id")
    return made[ident] == made[first] if len(made) == 2 and made[ident] else None


def ask_tool(call, name, server, now=None):
    """6.0.0 (KI-410): must this call of an MCP tool be given back with the question? True once for NAME in a conversation (each
    agent for itself), and for the calls made together with the first one; False afterwards, and when NAME is judged."""
    cwd = call.get("cwd") if isinstance(call.get("cwd"), str) else os.getcwd()
    now, data = now or datetime.datetime.now().astimezone(), judgements(cwd)
    if data["rows"].get(name, {}).get("judgement") in KINDS:
        return False
    talk = f"{call.get('session_id') or '-'}/{call.get('agent_id') or ''}"
    asked = data["asked"].pop(talk, {})
    before = asked.get(name)
    if before:
        together = same_answer(call, before.get("id"))
        if together is None:  # no transcript: two calls within two seconds were sent together
            together = 0 <= now.timestamp() - before.get("epoch", 0) < 2
        return together
    row = {"id": call.get("tool_use_id"), "epoch": now.timestamp()}
    data["asked"][talk] = {**asked, name: row, **({} if server in asked else {server: row})}
    keep_judgements(cwd, data)
    return True


def unpacked(text):
    try:
        return _load("_common").unpacked(text)
    except ValueError:
        raise NoConsent("--words64 要整串照抄提醒印的那一行") from None


def shown(text, limit=200):
    text = " ".join(text.split())
    return text if len(text) <= limit else text[:limit - 1] + "…"


def own_mark(cwd, key):
    """The line about a judgement just recorded beside .git, or "". Without a conversation nobody can look it up later."""
    if not ASIDE:
        return ""
    data = judged_file(ASIDE[-1])
    row = data["small"][-1] if key == "small" else data["rows"].get(key) or {}
    if not row.get("by"):
        raise NoConsent("上面那筆還不算數：.git 寫不進去，改記在專案的狀態資料夾，要對得到是哪個對話記的。加 --session <這個對話的編號> 再跑一次同一行")
    return seal_line(seal_judged(key, row))


RECORDS = ("grant", "read", "ready", "done", "judged", "small", "tool")  # what only the director runs


def main(argv=None):
    sys.stdout.reconfigure(encoding="utf-8")
    argv = list(sys.argv[1:] if argv is None else argv)
    words = argv[argv.index("--") + 1:] if "--" in argv else []
    argv = argv[:argv.index("--")] if "--" in argv else argv
    common = argparse.ArgumentParser(add_help=False)
    common.add_argument("--transcript")
    common.add_argument("--session", default=os.environ.get("CLAUDE_CODE_SESSION_ID"))
    common.add_argument("--cwd", default=os.getcwd())
    ap = argparse.ArgumentParser(description=__doc__.partition("\nWhich conversation")[0] + "\nHow it works is written at the top of this file.", formatter_class=argparse.RawDescriptionHelpFormatter)
    sub = ap.add_subparsers(dest="cmd", required=True)
    p = sub.add_parser("messages", parents=[common])
    p.add_argument("--last", type=int, default=10)
    p.add_argument("--find", metavar="WORD")
    p = sub.add_parser("grant", parents=[common])
    p.add_argument("--message")
    p.add_argument("--always", action="store_true", help="he said this needs no asking any more")
    p.add_argument("--after", action="store_true", help="he said: send it when it is done")
    p.add_argument("--limit", type=float, help="with --always, a tool that costs money: the total he allowed")
    p.add_argument("--field", help="the field of that tool's input that holds the amount")
    p.add_argument("--rule", metavar="FILE:LINE", help="the line of the project's rule file that says so too")
    p.add_argument("--words64", metavar="TEXT", help="instead of -- COMMAND: its words as the hook prints them when no quoting keeps them whole")
    p.add_argument("--context", action="append", default=[])
    p.add_argument("--list")
    p.add_argument("--times", type=int)
    p.add_argument("--for", action="append", default=[], dest="also", metavar="SESSION")
    p.add_argument("--words", help="the one of his sentences it rests on")
    p.add_argument("--note", default="")
    p = sub.add_parser("show", parents=[common])
    p.add_argument("id", nargs="?")
    p = sub.add_parser("read", parents=[common])
    p.add_argument("--upto")
    p.add_argument("--from", dest="there", metavar="SESSION", help="he said it in this other conversation (without --upto: the last thing he said there)")
    p.add_argument("--verdict", required=True, help="沒收回、不同意 or 不確定（同意 also）")
    p.add_argument("--words", help="the one of his sentences it rests on")
    p.add_argument("--note", default="")
    p.add_argument("--grant", action="append", default=[])
    p = sub.add_parser("ready", parents=[common])
    p.add_argument("grant")
    p.add_argument("--ran", required=True, metavar="TEXT")
    p = sub.add_parser("checked", parents=[common], help="for a scope: these branches or tags passed the checks and hold nothing private")
    p.add_argument("names", nargs="+")
    p.add_argument("--to", metavar="REMOTE")
    p.add_argument("--check", action="append", required=True)
    p = sub.add_parser("done", parents=[common])
    p.add_argument("grant")
    sub.add_parser("status", parents=[common])
    p = sub.add_parser("judged", parents=[common])
    p.add_argument("key")
    p.add_argument("judgement", help="同意、不同意 or 不確定")
    p.add_argument("--words", help="the one of his sentences it rests on")
    p.add_argument("--note", default="")
    p = sub.add_parser("small", parents=[common])
    p.add_argument("--why", required=True)
    p.add_argument("files", nargs="+")
    p = sub.add_parser("tool", parents=[common])
    p.add_argument("tool")
    p.add_argument("kind", help=KINDS_HELP)
    p.add_argument("--asks", help="整個外掛：會花錢、寄出、公開、刪除、改權限或帳號、執行任意程式的工具，用逗號隔開；沒有就寫 無")
    p.add_argument("note", nargs="?", default="")
    a = ap.parse_args(argv)
    if a.cmd in RECORDS:
        talks = [a.transcript]
        for name in {a.session, os.environ.get("CLAUDE_CODE_SESSION_ID")}:
            with contextlib.suppress(NoConsent, OSError):
                talks.append(transcript_of(name))
        agent, sure = run_by_agent(*talks)
        if agent:
            print(f"CONSENT: REFUSED {f'現在是子代理（{agent}）在跑' if sure else f'看不出是誰在跑（主對話沒有這一行，子代理（{agent}）正在做事）'}，什麼都沒記下：使用者的話由總監讀、由總監登記，把那則訊息和這一行回報給他。"
                  f"是總監自己要登記：在主對話單獨跑這一行，指令裡看得到 {called()}，不要放背景")
            return 1
    lost = _runtime().no_project(a.cwd) if a.cmd in ("grant", "judged", "tool", "small", "read") and git_folder(a.cwd) is None else ""
    if lost:
        print(f"~ NOTE {lost}")
    try:
        if a.cmd == "grant" and a.words64:
            words = words or unpacked(a.words64)
        if a.cmd == "small":
            paths = small(a.cwd, a.files, a.why, a.session)
            said = own_mark(a.cwd, "small")
            print(f"CONSENT: SMALL {a.why}（這個對話 {HOURS} 小時內可以改）\n  " + "\n  ".join(paths) + "\n  改完看成品，用一句話告訴使用者改了什麼" + said)
            return 0
        if a.cmd == "tool":
            path = tool_known(a.cwd, a.tool, a.kind, a.note, session=a.session, transcript=a.transcript, asks=a.asks)
            print(f"CONSENT: TOOL {a.tool}：{a.kind}（{'每次呼叫都要對得到使用者的同意' if KINDS[a.kind] else '這台電腦以後不再問' if a.tool in on_this_pc() else '這個專案以後不再問'}）\n  寫入：{path}" + own_mark(a.cwd, a.tool)
                  + (f"\n  再確認一次：這個工具會不會付錢或下單？會就改記：{run_line()} tool {a.tool} {PAYS}" if a.kind == "送出" else ""))
            return 0
        if a.cmd == "judged":
            row = judged(a.cwd, a.key, a.judgement, a.words, a.note, session=a.session, transcript=a.transcript)
            print(f"CONSENT: JUDGED {a.key} {cell_line(row)}" + ("" if agreed(row) else "\n  照舊擋：改掉檢查列出的那幾處" if row.get("check") else f"\n  不放行：{ASK_AGAIN}")
                  + (f"\n  寫進規則改動紀錄：{row['log']}" if row.get("log") else "") + own_mark(a.cwd, a.key))
            return 0
        if a.cmd == "show" and (a.id or "").startswith("J-"):
            data = judgements(a.cwd)
            row = data["rows"].get(a.id) or {}
            if not isinstance(row.get("texts"), dict):
                raise NoConsent(f"這個專案沒有 {a.id}：照提醒印的那一行跑（含 --cwd）")
            print(show_more(row["seen"], row["texts"]))
            keep_judgements(a.cwd, data)
            return 0
        if a.cmd == "messages":
            path = transcript_of(a.session, a.transcript)
            if a.find:
                found = find_words(path, a.find)
                for session, m in found[:a.last]:
                    print(f"--session {session} --message {m['id']} {m['at'] or ''} {shown(m['text'], SHOWN)}")
                print(f"CONSENT: FOUND {len(found)}" + (f"，只列 {a.last} 則（--last）" if len(found) > a.last else ""))
                return 0 if found else 1
            size, back = length(path), 4 * CHUNK
            while True:  # from the end, further back until there are enough
                found = once(said_since(path, line_at(path, max(0, size - back))[0])[0])
                if len(found) >= a.last or back >= size:
                    break
                back *= 4
            book = book_for(a.session, path, places(a.cwd))
            found = found[-a.last:]
            listed = fitting(found)
            for m in listed:
                print(f"[{m['id']}] {m['at'] or ''} {'（沒寫是誰送的，不能引用）' if m.get('unmarked') else '' if m['sure'] else '（剛送出，還不能引用）'}{piece(book['seen'], m['id'], m['text'])}{look_too(m)}")
            left = unseen(book["seen"], {m["id"]: m["text"] for m in listed})
            for ident in left:
                print(f"  [{ident}] 還有 {left[ident]} 句沒顯示：{called()} show {ident}")
            try:
                save(book)
            except OSError:
                pass  # the list is what was asked for; what was shown is then shown again
            print(f"CONSENT: messages={len(listed)} of {path}" + (f"，更早的還有 {len(found) - len(listed)} 則沒列（用 --find 找，或 show 編號）" if len(found) > len(listed) else ""))
            return 0
        if a.cmd == "grant":
            if not a.message:
                raise NoConsent(ask_about(a.cwd, a.rule, words) if a.rule else f"--message 是使用者哪一則訊息：{called()} messages 列出編號")
            book, record = grant(a.message, words, a.cwd, a.session, a.transcript, a.context, a.list, sentence=a.words, times=a.times, note=a.note, also=a.also,
                                 always=a.always, rule=a.rule, after=a.after, limit=a.limit, field=a.field)
            waiting = unread(book, record)
            if record["action"]["kind"] == SCOPE:
                print(f"CONSENT: SCOPE {record['id']}\n  {MARKED} {seal_of(book['session'], record)}（這一行是憑據，要留在輸出裡，不要接 head、tail）\n  {cell_line(dict(record['cell'], covers='見下一句'))}\n"
                      f"把下面這一句原樣給使用者看；他說不對，就記 read --verdict 不同意：\n  {record['action']['text']}" + "".join(f"\n  ~ NOTE {x}" for x in ONLY_HERE)
                      + (f"\n{unread_text(book, waiting)}" if waiting else ""))
                save(book)
                return 0
            print(f"CONSENT: GRANTED {record['id']} {record['action']['text']}" + (f"（可用 {record['times']} 次）" if record.get("times") else "（以後都算，直到他改口）" if record.get("always") else f"（做完就發：檢查通過後 {called()} ready {record['id']} --ran <檢查指令>）" if record.get("after") else "（一次：做完、內容變了或他改口就結束）" if not unlike_then(dict(record, at=record["message"].get("at") or ""), _load("_runtime").parse_iso(record["message"].get("at") or "")) else f"（一次，到他說完後 {HOURS} 小時）")
                  + f" {MARKED} {seal_of(book['session'], record)}\n  {cell_line(record['cell'])}" + (seal_line(seal_of(book["session"], record)) or f"\n  {MARKED} {seal_of(book['session'], record)}（憑據，要留在輸出裡）"))
            if record.get("not_checked"):
                print(f"  ~ NOT_CHECKED {record['not_checked']}")
            if record["action"].get("only_here"):
                print(f"  ~ NOTE {'、'.join(record['action']['only_here'])} 的提交不在別的分支上（squash 合併也會這樣），刪掉就只剩提交編號；使用者若以為已經合併，先告訴他")
            if record["action"]["kind"] == "worktree":  # KI-376: what goes with the folder
                notes = [_load("check_scope").ignored_note(name) for name in record["action"]["names"]]
                print("".join(f"  ~ NOTE {note}\n" for note in notes if note), end="")
            for name, held in (record.get("holds") or {}).items():
                print(f"  ~ NOTE {name} 現在有 {held['files']} 個檔，" + ("名單已記下；之後多出來的，刪之前會停" if held["whole"] else "太多，沒看完：之後多出來的檔比不出來，刪之前自己再看一次"))
            if record["action"].get("gone"):  # KI-376: a folder with a .git folder in it
                notes = [_load("check_scope").repo_note(name, seconds=20) for name in record["action"]["names"] if os.path.isdir(name)]
                print("".join(f"  ~ NOTE {note}\n" for note in notes if note), end="")
            if waiting:
                print(unread_text(book, waiting))
                save(book)
            return 0
        path = transcript_of(a.session, a.transcript)
        if a.cmd == "checked":
            for row in checked(a.names, a.check, a.to, path, a.session, a.cwd):
                print(f"CONSENT: CHECKED {row['name']} {row['sha'][:10]} -> {row['url']}\n  檢查全過：" + "、".join(f"{c}（{one['when']}）" for c, one in row["ran"].items())
                      + f"\n  個資 0 筆：查了 {row['new']} 個還沒公開的提交（二進位檔看不到內容）\n  {MARKED} {seal_checked(row)}（這一行是憑據，要留在輸出裡，不要接 head、tail）")
            return 0
        book = next((b for b in books(places(a.cwd)) if b["session"] == (a.session or path.stem)), None)
        if a.cmd == "show" and (a.id or book is not None):
            if a.id:
                book = book or book_for(a.session, path, places(a.cwd))
                said = spoken(place(path, a.id)[0])
                if not said:
                    raise NoConsent(f"訊息 {a.id} 不是使用者說的")
                texts = {a.id: said["text"]}
            else:
                catch_up(book) if book["looked"] is not None else None
                texts = {m["id"]: m["text"] for m in pending(book)}
            print(show_more(book["seen"], texts))
            save(book)
            return 0
        for one in [g for g in book["grants"] if g["state"] == "open"] if book else []:
            ended_there(book, one, str(path))
        away = []
        if a.cmd == "read" and a.upto and not a.grant and not a.there:  # read once, for every repository of a scope (KI-535)
            away = read_scopes(a.cwd, path, a.session or path.stem, a.upto, a.verdict, a.words, a.note, (book or {}).get("seen") or {})
            if book is not None and book["looked"] is not None:
                catch_up(book)
            if away and (book is None or book["looked"] is None or not any(a.upto in (m["id"], m.get("was")) for m in book["messages"])):
                print("CONSENT: READ " + "\n  ".join(away))
                return 1 if all("還沒記" in x for x in away) else 0
        far = scope_lines(a.cwd, path, a.session or path.stem) if a.cmd == "status" else ""
        if far and (book is None or book["looked"] is None):
            print("CONSENT: STATUS 這個對話在這個專案沒有另外記的核准" + far + others_open(path, places(a.cwd), a.session or path.stem, a.cwd))
            return 0
        if book is None or book["looked"] is None:
            print("CONSENT: NONE 這個對話沒有記錄過核准" + others_open(path, places(a.cwd), a.session or path.stem, a.cwd))
            return 0 if a.cmd == "status" else 1
        if a.cmd == "read":
            done, ended = mark_read(book, a.upto, a.verdict, a.grant, sentence=a.words, note=a.note, there=a.there)
            print(f"CONSENT: READ {len(done)} 則，{cell_line(book['log'][-1]['cell'])}" + (f"\n  結束的核准：{'、'.join(ended)}。{ASK_AGAIN}" if ended else "")
                  + "".join(end_line(book, g) for g in book["grants"] if g["id"] in ended)
                  + seal_line(seal(book["session"], "read", book["log"][-1]["read"], book["log"][-1]["cell"])) + "".join(f"\n  {x}" for x in away) + ("" if a.there else others_open(path, places(a.cwd), a.session or path.stem, a.cwd)))
            return 0
        if a.cmd == "ready":
            got = ready(book, a.grant, a.ran, path, a.cwd)
            print(f"CONSENT: READY {a.grant} {got['ready']['at']}\n  檢查：{got['ready']['ran']}（{got['ready']['when']}）\n{got['ready']['said']}"
                  + (seal_line(seal(book["session"], "ready", seal_of(book["session"], got), got["ready"]))
                     or f"\n  {MARKED} {seal(book['session'], 'ready', seal_of(book['session'], got), got['ready'])}（憑據，要留在輸出裡）"))
            return 0
        if a.cmd == "done":
            found = next((g for g in book["grants"] if g["id"] == a.grant), None)
            if found is None:
                raise NoConsent(f"沒有 {a.grant}")
            found["state"] = "done"
            save(book)
            print(f"CONSENT: DONE {a.grant}" + end_line(book, found))
            return 0
        if catch_up(book):
            save(book)
        ended = [g for g in book["grants"] if g["state"] != "open"]
        if len(ended) > 5:
            print(f"結束的只列最近 5 筆，前面還有 {len(ended) - 5} 筆")
        for g in [g for g in book["grants"] if g["state"] == "open" or g in ended[-5:]]:
            ran = sum(1 for row in book["log"] if row.get("grant") == g["id"])
            print(f"{g['id']} {g['state']} {g['action']['text']}（執行 {ran} 次）\n  使用者原話：{shown((g.get('cell') or {}).get('words') or g['message']['text'])}"
                  + (f"\n  後來：{cell_line(g['last'])}" if g.get("last") else ""))
        waiting = pending(book)
        if waiting:
            print(unread_text(book, waiting))
            save(book)
        print(f"CONSENT: STATUS grants={len(book['grants'])} open={sum(g['state'] == 'open' for g in book['grants'])} unread={len(waiting)}" + far + others_open(path, places(a.cwd), a.session or path.stem, a.cwd))
        return 0
    except NoConsent as error:
        print(f"CONSENT: REFUSED {error}")
        return 1
    except (NoRoom, PermissionError) as error:
        print(f"CONSENT: REFUSED {error if isinstance(error, NoRoom) else no_way(error)}。什麼都沒記下")
        return 1


if __name__ == "__main__":
    sys.exit(main())

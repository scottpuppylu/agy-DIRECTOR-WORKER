"""Reminders that must reach the agent, also where the hook that made them cannot (6.0.0, KI-359). A library.

What a Stop hook prints in Claude Code goes to the user's screen and never into the conversation (official hooks page,
and measured: the text was in no request to the model), and a project may have no Stop hook at all. So a reminder is put
in a box in the state folder, and the next hook whose text does reach the agent hands it out: before or after a tool call
(rule_hints.py, called by hook_guard.py and audit_log.py) or at the start of a session (resume_inject.py).

  post(state_dir, source, text)      keep the latest text of a source (stop_gate, project, ...); "" takes it away
  take(state_dir, session)           the texts this session has not been given yet, marked as given (waiting() + given())
  home(folder)                       where the box of a project is
  project_check(state_dir)           every CHECK_EVERY seconds at most: look at the project's own lists
                                     (request_ledger.py, known_issues_check.py, the size of RESUME_STATE.md) and post
  still_open(state_dir, rows)        KI-479: what the project's lists said RECHECK seconds ago or more is looked at again before it is given: a line
                                     that is settled by now is not said. A check that fails, or a text no list makes, goes out as it is
  brief_check(state_dir)             KI-439: a card (BRIEF.md) that changed is read once: what it still lacks is posted (spec_gate.draft_note)
  mode_check(state_dir)              KI-481: while the check before a stop only reminds, one line says so in every conversation
  few(state_dir, who, lines)         KI-388, the one way out while work goes on: at most LINES lines a time, in the order given; the rest
                                     is kept for the next calls (keep_rest) and "另外 n 件" says so. Nothing to say: nothing
  told(state_dir, session, again)    KI-511: what the user decided or corrected, whole: once a conversation, once more after a compaction (AGAIN),
                                     else only the rows that are new or changed. Given by the hook of his message and of the start, never cut to three lines
                                     Measured on a made-up small project, short conversations, with the text of the hook put in the task (18 runs): 13 of 18
                                     decisions kept without it, 18 of 18 with it, with 6 or 300 decisions. Not measured: a long conversation
  track(state_dir, lines)            KI-395: counts what the project's lists report. A problem that is still there on another day asks for
                                     who does it or why nobody does; one that went away counts as handled
  left_text(state_dir)               6.2.0 (KI-651): the WARN lines about the same thing (its code and what it names) that nobody dealt with in WARN_HOURS,
                                     looked at again first; "" when there is none. dispatch_check.py prints it before work goes out and holds nothing.
                                     Dealt with, or `answer ... --until DAY`: it is gone; on that DAY it is back

  python -I -X utf8 tools/notices.py report [--repo DIR]                    each check: how often it spoke, how often what it named was handled, what
                                                                            nobody took. Advice only: nothing is switched off, no safety guard is in it
  python -I -X utf8 tools/notices.py answer CODE --text "who, or why not"   the answer to such a problem, kept until it goes away
                                     [--until YYYY-MM-DD] [--item NAME]     with a day, WAIT_MOST days away at most, it may wait until then; one thing or all of the code

A text is given once to a session, and again only when it changed; a text posted for one session goes to that one only. A subagent is never given one: it is about the
project, not about its task. Nothing here blocks, and no error leaves it.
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
import threading
import time

HERE = pathlib.Path(__file__).resolve().parent
BOX, TICK = "notices.json", "project_check.txt"
CHECK_EVERY = 1800
RECHECK = 600  # KI-479
MOST = 1500  # characters of one text
KEEP_SESSIONS = 20
KEEP_SOURCES = 40
LINES, REST, KEEP_REST = 3, "notices_rest.json", 60  # KI-388: lines a time; the ones kept for later, for the last 20 conversations
TOLD = "told.json"  # KI-511: what each conversation has of what the user decided
TOLD_TALK, TOLD_FULL, TOLD_LEAST = 1200, 100, 100  # characters of all of it until a compaction; kept for the line that says it is full; no list
#                                                                  in less room than this; lines at one tool call
PROBLEMS, IDLE = "problems.json", 5  # KI-395; a check that spoke this often about nothing anybody handled is named in the report
WARN_HOURS, WAIT_MOST, LOOK_SECONDS = 24, 90, 10  # KI-651; the last: how long a call waits for the second look
LOOKED = "lists_looked.txt"  # when the project's lists were last looked at
QUIET_HOURS = 2  # KI-654: a subagent that wrote nothing for so long is not at work
FIRST = ("heard:", "stop:", "brief")  # what the user said goes before how the last turn ended, then the card, then the project's lists
BRIEF_SEEN, MODE_SEEN = "brief_check.txt", "mode_check.txt"


def _load(name):
    spec = importlib.util.spec_from_file_location(f"dw_notices_{name}", HERE / f"{name}.py")
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def read_box(state_dir, change=False):
    return {k: v for k, v in read_json(pathlib.Path(state_dir) / BOX, change).items() if isinstance(v, dict)}


def write_box(state_dir, box):
    folder = pathlib.Path(state_dir)
    _load("_runtime").ready_state_dir(folder)
    keep(folder / BOX, box)


def digest(text):
    return hashlib.sha256(text.encode("utf-8")).hexdigest()[:16]


def home(folder):
    """The state folder of the project FOLDER belongs to: its DIRECTOR folder's .dw_state, or None (no such project). The
    same place whichever hook asks, so one box serves them all."""
    return _load("_runtime").project_state(folder)


def post(state_dir, source, text, now=None, session=None, about=None):
    """Keep TEXT as the one open reminder of SOURCE (of one SESSION only, when given). ABOUT: what over() looks at before it goes out. True when the box changed."""
    try:
        box, text = read_box(state_dir, True), str(text or "").strip()
        most = MOST * 4 if source.startswith("stop:") else MOST  # KI-481: no shorter than the block it stands for
        text = text if len(text) <= most else text[:most - 1] + "…"
        if (box.get(source) or {}).get("text", "") == text:
            return False
        box.pop(source, None)
        if text:
            box[source] = {"text": text, "at": (now or datetime.datetime.now().astimezone()).isoformat(timespec="seconds"),
                           "given": [], **({"session": session} if session else {}), **({"about": about} if about else {})}
        while len(box) > KEEP_SOURCES:
            box.pop(next(iter(box)))
        write_box(state_dir, box)
        return True
    except Exception:  # noqa: BLE001 - a reminder never costs the hook its job
        return False


def waiting(state_dir, session, most=2, now=None):
    """[(source, text)] SESSION has not been given yet, at most MOST of them, without what is settled by now (still_open)."""
    brief_check(state_dir, now)
    mode_check(state_dir, now)
    if not (pathlib.Path(state_dir) / BOX).is_file():
        return []
    rows = [(source, entry["text"]) for source, entry in read_box(state_dir).items()
            if isinstance(entry.get("text"), str) and session not in (entry.get("given") or [])
            and entry.get("session") in (None, session)]
    rows = still_open(state_dir, not_over(state_dir, rows, now), now)
    return sorted(rows, key=lambda row: next((n for n, name in enumerate(FIRST) if row[0].startswith(name)), len(FIRST)))[:most]


def ended(path, now=None):
    """Has the subagent whose record is PATH ended: its last word is an answer that starts no tool, the record is gone, or nothing was written for QUIET_HOURS."""
    path = pathlib.Path(path)
    if not path.is_file():
        return True
    if (now or datetime.datetime.now()).timestamp() - path.stat().st_mtime > QUIET_HOURS * 3600:
        return True
    with open(path, "rb") as handle:
        handle.seek(max(0, path.stat().st_size - 200_000))
        lines = handle.read().splitlines()
    for line in reversed(lines):
        try:
            entry = json.loads(line)
        except ValueError:
            continue
        if isinstance(entry, dict) and entry.get("type") in ("assistant", "user"):
            return entry["type"] == "assistant" and (entry.get("message") or {}).get("stop_reason") == "end_turn"
    return False


def over(source, entry, now=None):
    """6.2.0 (KI-654): is what this reminder says over by now? Only where that can be seen; anything else is no."""
    try:
        about = entry.get("about") or {}
        if source.startswith("long:"):
            if about.get("record"):
                return ended(about["record"], now)
            stamp = now or datetime.datetime.now().astimezone()  # kept by an older version, which did not write down whose record it is
            return ((stamp if stamp.tzinfo else stamp.astimezone()) - datetime.datetime.fromisoformat(entry["at"])).total_seconds() > QUIET_HOURS * 3600
        if source.startswith("no_order:") and about.get("files"):
            scope = _load("scope_check")
            return all(scope.covering_order(name, [pathlib.Path(f) for f in about["folders"]]) is not None for name in about["files"])
    except Exception:  # noqa: BLE001 - not known whether it is over: it is said
        pass
    return False


def not_over(state_dir, rows, now=None):
    """ROWS without the reminders that are over; those leave the box."""
    box = read_box(state_dir)
    gone = {source for source, _ in rows if over(source, box.get(source) or {}, now)}
    if gone:
        with contextlib.suppress(Exception):
            write_box(state_dir, {k: v for k, v in read_box(state_dir, True).items() if k not in gone})
    return [row for row in rows if row[0] not in gone]


def brief_check(state_dir, now=None):
    """KI-439: here, because every hook that can tell the Director something comes by; one look at the file's time when nothing changed."""
    try:
        state = pathlib.Path(state_dir)
        brief, seen = state.parent / "BRIEF.md", state / BRIEF_SEEN
        mark = f"{brief.stat().st_mtime_ns} {brief.stat().st_size}" if brief.is_file() else ""
        if mark == (seen.read_text(encoding="utf-8") if seen.is_file() else ""):
            return
        _load("_runtime").ready_state_dir(state)
        seen.write_text(mark, encoding="utf-8")  # first: a card that cannot be read is not read again at every call
        post(state, "brief", _load("spec_gate").draft_note(brief), now)
    except Exception:  # noqa: BLE001 - a reminder never costs the hook its job
        pass


def mode_check(state_dir, now=None):
    """KI-481: that the user had the check before a stop only remind is not forgotten. Looked up when a record of his words changed."""
    try:
        state = pathlib.Path(state_dir)
        common, seen = _load("_runtime").git_folders(state.parent)[1], state / MODE_SEEN
        files = [p for place in (common, state) if place for p in sorted((place / "dw-consents").glob("*.json"))]
        hour = f"{now or datetime.datetime.now():%Y%m%d%H}"  # a yes that is not a lasting one ends by itself
        mark = digest(json.dumps([hour, *([p.name, p.stat().st_mtime_ns] for p in files)])) if files else ""
        if mark == (seen.read_text(encoding="utf-8") if seen.is_file() else ""):
            return
        consent = _load("consent")
        rows = [(g, book["session"]) for book in consent.books(consent.places(str(state.parent))) for g in book["grants"] if g["action"].get("kind") == consent.STOP_REMINDS]
        row, session = max(rows, key=lambda r: r[0]["at"], default=(None, ""))  # the newest counts, as in consent.lasting()
        text = ""
        if row and row["state"] == "open" and not consent.too_late(row):
            day = datetime.datetime.fromisoformat(row["at"])
            text = (f"~ NOTE STOP_GATE 收工檢查：只提醒（{day.month} 月 {day.day} 日使用者同意：「{' '.join(row['cell']['words'].split())[:80]}」）。原本會擋的事照樣會列給你，要處理完；"
                    f"他要改回照擋，就跑 {consent.called()} done {row['id']} --session {session}")
        post(state, "stop_mode", text, now)
        _load("_runtime").ready_state_dir(state)
        seen.write_text(mark, encoding="utf-8")
    except Exception:  # noqa: BLE001 - a reminder never costs the hook its job
        pass


def given(state_dir, session, sources):
    """SESSION has the reminders of SOURCES now."""
    try:
        box = read_box(state_dir, True)
        for source in sources:
            if source in box:
                box[source]["given"] = ([*(box[source].get("given") or []), session])[-KEEP_SESSIONS:]
        write_box(state_dir, box)
    except Exception:  # noqa: BLE001
        pass


def forget(state_dir, session):
    """KI-405: SESSION was compacted, so it no longer has what it was given: what is still open goes out again."""
    try:
        box = read_box(state_dir, True)
        if any(session in (entry.get("given") or []) for entry in box.values()):
            for entry in box.values():
                entry["given"] = [s for s in entry.get("given") or [] if s != session]
            write_box(state_dir, box)
    except Exception:  # noqa: BLE001
        pass


def take(state_dir, session, most=2):
    """The texts of waiting(), marked as given."""
    try:
        rows = waiting(state_dir, session, most)
        if rows:
            given(state_dir, session, [source for source, _ in rows])
        return [text for _, text in rows]
    except Exception:  # noqa: BLE001
        return []


def told(state_dir, session, again=False):
    """[the text] for SESSION, or []. A file that did not change since costs one look at its time."""
    try:
        state = pathlib.Path(state_dir)
        director, book = state.parent, {} if again else read_json(state / TOLD).get(session) or {}
        base = [director / "director_work.json", director / "DECISION_REGISTER.md", *director.glob("ANTI_REPEAT_INDEX.md")]
        mark = file_marks([*base, *(book.get("files") or [])])
        if book.get("mark") == mark:
            return []
        have = _load("have_it")
        his, rest, index = have.told_rows(director)
        more = [str(p) for p in [index, *(have.place_of(director, spec) for spec in have.described(director))] if p and p not in base]  # the settings name them
        now, before, used = {r[0]: digest(r[1]) for r in his}, book.get("rows"), book.get("used") or 0
        fresh = None if before is None else {key for key in now if before.get(key) != now[key]}
        gone = [key for key in before or {} if key not in now]  # taken out or replaced: the conversation has it still
        back = f"之前給你的這幾條不再算數（拿掉了或已被取代）：{'、'.join(gone[:20])}{f' 等 {len(gone)} 條' if len(gone) > 20 else ''}" if gone else ""
        data = read_json(state / TOLD, True)
        data.pop(session, None)
        asked, notes = data.pop("asked", None) or [], {}
        if rest and not his:  # an index from before 6.1.0
            notes["index"] = f"~ NOTE {index.name} 的 {len(rest)} 條都沒標是誰說的：使用者定的，在結論前面寫 {have.TOLD_MARK}，以後開場會整份給你"
        if unread := have.told_unread(director, his):
            notes["register"] = unread
        news = [line for line in [back, *(said for name, said in notes.items() if name not in asked)] if line]  # a note once to the project
        room = min(have.TOLD_CHARS, TOLD_TALK - TOLD_FULL - used) - sum(len(line) + 1 for line in news)
        text, over = have.told_pick(his, rest, index, fresh, min(room, 300) if fresh is not None else room) if room >= TOLD_LEAST else (None, [r for r in his if fresh is None or r[0] in fresh])
        text, full = "\n".join(filter(None, [text, *news])), bool(book.get("full"))
        if over and room < TOLD_LEAST and not full:
            text, full = "\n".join(filter(None, [text, f"~ 使用者定過的事又有 {len(over)} 條新增或改動，這次對話能給的已經滿了：dw.py have \"要做的事\" 會挑出相關的"])), True
        if again or before is None:  # what a start says is not said again until the next compaction
            _load("rule_hints").said_anew(state, session, re.findall(r"(?m)^(\S+?)(?:（講過 \d+ 次）)? ", text or ""))
        data[session] = {"mark": file_marks([*base, *more]), "rows": now, "files": more, "used": used + len(text), "full": full}
        write_json(state, TOLD, {**dict(list(data.items())[-KEEP_SESSIONS:]), "asked": list(notes)})
        return [text] if text else []
    except Exception:  # noqa: BLE001 - a reminder never costs the hook its job
        return []


def file_marks(paths):
    return "|".join(f"{p.name} {p.stat().st_mtime_ns} {p.stat().st_size}" for p in dict.fromkeys(map(pathlib.Path, paths)) if p.is_file())


AS_READ = {}  # 6.2.0: {file: its text as it was read}; the base of _common.write_kept()


def keep(path, data):
    """Only what changed since read_json() goes into the file: two hooks of one moment took each other's notes away."""
    path = pathlib.Path(path)
    _load("_common").write_kept(path, data, json.loads(AS_READ.get(str(path)) or "null"))
    AS_READ[str(path)] = json.dumps(data, ensure_ascii=False)


def read_json(path, change=False):
    """What the file holds, {} when there is none. KI-572: one that is there and cannot be read now (another program has it open) is read again; for who
    writes it back (CHANGE) it is an error then, not empty, or all that waits in it would be gone."""
    path = pathlib.Path(path)
    for last in (False, True):
        try:
            data = json.loads(path.read_text(encoding="utf-8"))
            data = data if isinstance(data, dict) else {}
            AS_READ[str(path)] = json.dumps(data, ensure_ascii=False)
            return data
        except (FileNotFoundError, NotADirectoryError, ValueError):
            return {}
        except OSError:
            if last and change:
                raise
            time.sleep(0 if last else 0.2)
    return {}


def write_json(state_dir, name, data):
    _load("_runtime").ready_state_dir(pathlib.Path(state_dir))
    keep(pathlib.Path(state_dir) / name, data)


def few(state_dir, who, lines, most=LINES):
    """(the lines to show now, the ones to keep for WHO's next calls). LINES first, in their order, then what was kept before. Reads only."""
    old = read_json(pathlib.Path(state_dir) / REST).get(who)
    old = still_true(state_dir, old) if isinstance(old, list) and old else old
    rows = [row for text in lines for row in str(text).splitlines() if row.strip()]
    rows = list(dict.fromkeys([*rows, *(old if isinstance(old, list) else [])]))
    if len(rows) <= most:
        return rows, []
    left = rows[most - 1:]
    return [*rows[:most - 1], f"（另外 {len(left)} 件，接下來幾次工具呼叫會送到）"], left


def keep_rest(state_dir, who, left):
    """What few() left over is kept, or the old rest taken away. A file is only written when it changes."""
    try:
        data = read_json(pathlib.Path(state_dir) / REST, True)
        if data.get(who, []) == left:
            return
        data.pop(who, None)
        if left:
            data[who] = left[:KEEP_REST]
        write_json(state_dir, REST, dict(list(data.items())[-KEEP_SESSIONS:]))
    except Exception:  # noqa: BLE001 - a reminder never costs the hook its job
        pass


def still_true(state_dir, lines, now=None):
    """6.2.0 (KI-654): what was kept for later, without the lines that are over. The project's lists are looked at again when the last look is
    RECHECK seconds old; a line about a problem that is still there comes in its newest words."""
    try:
        state, stamp = pathlib.Path(state_dir), (now or datetime.datetime.now()).timestamp()
        if any(PROBLEM.match(str(line)) for line in lines):
            looked_at = state / LOOKED
            if not looked_at.is_file() or not 0 <= stamp - looked_at.stat().st_mtime < RECHECK:
                track_all(state, asked(state.parent, None, now), now)
        book, box, out = read_json(state / PROBLEMS), read_box(state), []
        for line in lines:
            hit, agent = PROBLEM.match(str(line)), LONG_LINE.match(str(line))
            row = book.get(hit[1]) if hit else None
            if row and not row.get("open"):
                continue
            if row and row.get("lines") and line not in row["lines"]:
                line = row["lines"][0]
            if agent and (f"long:{agent[1]}" not in box or over(f"long:{agent[1]}", box[f"long:{agent[1]}"], now)):
                continue
            out.append(line)
        return out
    except Exception:  # noqa: BLE001 - not known: it is said
        return lines


LONG_LINE = re.compile(r"子代理 ([\w-]+) 已經做了 ")
PROBLEM = re.compile(r"^~ (?:WARN|NOTE) ([A-Z][A-Z_]+)\s*([^：\n]*)")


def things(words):
    """What a line names, one by one: `US-04（3 次） 等 2 項` is US-04. A number by itself may change from day to day and says nothing about which thing it is."""
    words = re.sub(r"\s*等 \d+ 項\s*$", "", re.sub(r"[（(][^（()）]*[）)]", "", words).strip())
    return [re.sub(r"(?<![\w.-])\d+(?![\w.-])", "#", " ".join(w.split())) for w in words.split("、") if w.strip()] or ["-"]


def track(state_dir, lines, now=None):
    """LINES with a sentence behind each one that names the same thing as on an earlier day and that nobody answered. What a line is about
    is its code and the names before its colon; a code that says nothing any more, or only about other names, was handled."""
    return track_all(state_dir, [(None, list(lines))], now)


def track_all(state_dir, found, now=None):
    """track() for FOUND, [(which list, its lines, None when it could not be read)]: what a list that could not be read said before stays open.
    6.2.0 (KI-651): since when each thing a WARN names is there is kept too."""
    moment = now or datetime.datetime.now()
    day, stamp = moment.date().isoformat(), moment.timestamp()
    whole = [line for _, lines in found for line in lines or []]
    try:
        book = read_json(pathlib.Path(state_dir) / PROBLEMS, True)
        before, out, here, since = json.dumps(book), [], {}, {}
        for source, line in ((source, line) for source, lines in found for line in lines or []):
            hit = PROBLEM.match(line)
            if not hit:
                out.append(line)
                continue
            code, about = hit[1], sorted({w for w in re.split(r"[、,，;\s]+", re.sub(r"[（(][^（()）]*[）)]", " ", hit[2])) if re.search(r"[A-Za-z\u4e00-\u9fff]", w) and w != "等"})
            row = book.setdefault(code, {"days": 0, "handled": 0})
            if row.get("open") and row.get("about") and about and not set(about) & set(row["about"]) and code not in here:
                row.update(open=None, answer=None, handled=row["handled"] + 1)
            here.setdefault(code, []).append(line)
            if row.get("last") != day:
                row.update(days=row["days"] + 1, last=day)
            row.update(open=row.get("open") or day, about=about, **({"from": source} if source else {}))
            if line.startswith("~ WARN "):
                since.setdefault(code, {}).update({name: (row.get("since") or {}).get(name, stamp) for name in things(hit[2])})
            if row["open"] != day and not (row.get("answer") and not any(waits_over(w, moment) for w in (row.get("waits") or {}).values())):
                line += (f"（{row['open']} 起就在，還沒有人接：處理掉，或寫誰處理、為什麼不處理：notices.py answer {code} --text \"…\" --until 重看日期；放超過 {WARN_HOURS} 小時就派不出新工作）")
            out.append(line)
        read, lost = {source for source, lines in found if lines is not None}, {source for source, lines in found if lines is None}
        for code, row in book.items():
            source = row.get("from") or ("requests" if "requests" in read | lost else None)  # kept by an older version: the lists of the project
            if code not in here and source in read and not (row.get("from") is None and lost):
                if row.get("open"):
                    row.update(open=None, answer=None, handled=row["handled"] + 1)
                for key in ("since", "waits", "lines"):
                    row.pop(key, None)
            elif code in here:
                row["lines"], row["since"] = here[code], since.get(code, {})
                row["waits"] = {name: w for name, w in (row.get("waits") or {}).items() if name in row["since"]}
        if json.dumps(book) != before:
            write_json(state_dir, PROBLEMS, book)
        if "requests" in read | lost:
            looked_at = pathlib.Path(state_dir) / LOOKED
            _load("_runtime").ready_state_dir(looked_at.parent)
            looked_at.write_text("", encoding="utf-8")
            os.utime(looked_at, (stamp, stamp))
        return out
    except Exception:  # noqa: BLE001
        return whole


def waits_over(wait, now=None):
    """A reason to wait counts until its day, and only when it says something."""
    try:
        return not says_why(wait.get("why")) or (now or datetime.datetime.now()).date() >= datetime.date.fromisoformat(wait["until"])
    except (AttributeError, KeyError, TypeError, ValueError):
        return True


def says_why(text):
    ledger = _load("request_ledger")
    return isinstance(text, str) and not ledger.blank(text) and not ledger.NO_REASON.fullmatch(text)


def left_rows(state_dir, now=None):
    """[(code, thing, hours, what the line says, the reason to wait whose day came)] of the WARN lines that are WARN_HOURS old and not waited for."""
    out, moment = [], now or datetime.datetime.now()
    for code, row in read_json(pathlib.Path(state_dir) / PROBLEMS).items():
        for name, stamp in (row.get("since") or {}).items() if isinstance(row, dict) and row.get("open") else ():
            hours, wait = (moment.timestamp() - stamp) / 3600, (row.get("waits") or {}).get(name)
            if hours >= WARN_HOURS and (wait is None or waits_over(wait, moment)):
                line = next((x for x in row.get("lines") or [] if name in things(PROBLEM.match(x)[2])), "")
                out.append((code, name, int(hours), line.partition("：")[2], wait))
    return out


def left_text(state_dir, now=None, config=None):
    """6.2.0 (KI-651): what is said when work is handed out while a warning was left lying; "": nothing was. Costs one small file unless there is one.
    Is there one, the lists are looked at again first (KI-654): what was dealt with a minute ago is not said."""
    try:
        state = pathlib.Path(state_dir)
        rows = left_rows(state, now)
        if not rows:
            return ""
        got, unsure = [], ""
        if any(read_json(state / PROBLEMS)[row[0]].get("from") != "doctor" for row in rows):
            runner = threading.Thread(target=lambda: got.append(asked(state.parent, config, now)), daemon=True)
            runner.start()
            runner.join(LOOK_SECONDS)
            if got:
                track_all(state, got[0], now)
                rows = left_rows(state, now)
            unsure = "" if got else f"（{LOOK_SECONDS} 秒內沒重查完，照上一次查到的）"
        if not rows:
            return ""
        tool = f'python -I -X utf8 "{HERE.as_posix()}/notices.py"'
        said = [f"- {code} {name}（放了 {hours} 小時{'；當時寫先等到 ' + str(wait.get('until')) + '，日期到了' if isinstance(wait, dict) else ''}）：{' '.join(what.split())[:160]}"
                for code, name, hours, what, wait in rows]
        health = "PROTECTION_OFF 的修好後跑一次 dw.py health 才會消掉。" if any(row[0] == "PROTECTION_OFF" for row in rows) else ""
        return (f"WARNING_LEFT {len(rows)} 個警告放超過 {WARN_HOURS} 小時沒處理{unsure}（只列出來，照樣派）：\n" + "\n".join(said) +
                f"\n處理掉就不再列，程式會自己重查。{health}真的要等，寫原因和重看日期（最多 {WAIT_MOST} 天）：\n"
                f"  {tool} answer 代號 --item 名稱 --until YYYY-MM-DD --text \"為什麼先等\" --repo {_load('_common').shell_folder(state.parent)}\n"
                "不寫 --item 就是那個代號的全部。")
    except Exception:  # noqa: BLE001 - a reminder that cannot be made never stops the work
        return ""


def report(state_dir):
    """The lines of `report`: only counted facts. A hint about the call in hand has no fact that says whether it helped, and that is said."""
    book, out = read_json(pathlib.Path(state_dir) / PROBLEMS), []
    for code, row in sorted(book.items(), key=lambda x: (-x[1]["days"], x[0])):
        says = f"說過 {row['days']} 天，處理掉 {row['handled']} 次"
        if row.get("open"):
            says += f"；{row['open']} 起還在，" + (f"回答：{row['answer']}" if row.get("answer") else "沒有人接")
        if row["days"] >= IDLE and not row["handled"]:
            says += "。建議：先改文字，再縮小什麼時候說；要不要關由總監決定"
        out.append(f"  {code} {says}")
    for name, count in sorted(read_json(pathlib.Path(state_dir) / "hints_count.json").items(), key=lambda x: (-x[1], x[0])):
        out.append(f"  {name} 送到 {count} 次（有沒有用，沒有事實看得出來）")
    alone = sum(1 for row in book.values() if row.get("open") and not row.get("answer"))
    return out + [f"NOTICES: checks={len(book)} nobody_took={alone} never_handled={sum(1 for r in book.values() if r['days'] >= IDLE and not r['handled'])}"
                  + ("" if out else "（還沒有紀錄）")]


def count(state_dir, rule):
    """One more reminder RULE reached the agent."""
    try:
        data = read_json(pathlib.Path(state_dir) / "hints_count.json", True)
        data[str(rule)] = int(data.get(str(rule)) or 0) + 1
        write_json(state_dir, "hints_count.json", data)
    except Exception:  # noqa: BLE001
        pass


def resume_size(director, loud=False):
    """KI-357: one line when RESUME_STATE.md is over its size limits, or None. loud: a look that fails raises."""
    path = pathlib.Path(director) / "RESUME_STATE.md"
    if not path.is_file():
        return None
    try:
        tool = _load("memory_size_check")
        config = pathlib.Path(director) / "director_work.json"
        limits = tool.config_limits(config, []) if config.is_file() else (None, None)
        limits = [usual if own is None else own for own, usual in zip(limits, tool.LIMITS["resume"])]
        over = tool.over_limits(tool.measure(path.read_bytes()), *limits)  # 6.2.0 (KI-654): asked for a function that is not there, so it never spoke and no look was whole
    except Exception:  # noqa: BLE001
        if loud:
            raise
        return None
    return (f"~ WARN RESUME_SIZE {path.name} 超過上限（{'、'.join(over)}）：接續時會被截斷；先試跑 resume_archive.py，把舊段落原文搬到 "
            "RESUME_HISTORY（docs/06）") if over else None


LISTS = {"requests": "使用者的要求", "issues": "已知問題總表", "resume": "接續檔的大小", "due": "到期的事", "papers": "登記的檔", "rules": "關掉的檢查"}


def asked(director, config=None, now=None):
    """[(which list of LISTS, the lines it says now, None when it could not be read)]. note() and ledger_note() answer a failed look with the same
    None as "nothing is open"; here that is told apart, and said: a look that never works would be silence for good (KI-654)."""
    use, director = _load("tool_use"), pathlib.Path(director)
    off, today = use.decided(config or director / "director_work.json"), (now or datetime.datetime.now()).date()
    book = director / "KNOWN_ISSUES.md"

    def requests():
        found = [] if "request_ledger" in off else _load("request_ledger").look(director, config, today=today, quick=True, words=False)["lines"]
        return "\n".join(f"~ {line}" for line in found)

    def issues():
        said = use.ledger_note(director, "project", config, once=False)
        if said is None and book.is_file() and "known_issues_check" not in off:
            check = _load("known_issues_check")
            if check.open_rows(check.check_ledger(book)[3]):
                raise ValueError("there are open rows, and the note says none")
        return said

    looks = {"requests": requests, "issues": issues, "resume": lambda: resume_size(director, True), "due": lambda: "\n".join(use.due(director, config, now)),
             "papers": lambda: "\n".join(f"~ WARN {line}" for line in _load("gate_check").papers_left(director)),
             "rules": lambda: "\n".join(f"~ WARN {line}" for line in _load("_runtime").rules_off(director, config, now))}
    out, failed = [], []
    for name, find in looks.items():
        try:
            lines = (find() or "").splitlines()
            missed = [line for line in lines if re.match(r"~ NOTE DUE_\w+ 沒查", line)]
            failed += [f"{LISTS[name]}（{line.split()[2]}）" for line in missed]
            out.append((name, None if missed else lines))
        except Exception as error:  # noqa: BLE001
            failed.append(f"{LISTS[name]}（{type(error).__name__}）")
            out.append((name, None))
    return [*out, ("looks", [f"~ WARN LIST_NOT_READ {'、'.join(failed)}：這次沒查成，有沒有問題不知道；看是檔案還是工具壞了，修好會自己消失"] if failed else [])]


def looked(director, config=None, now=None):
    """(what the project's lists say now, whether every one of them could be read)."""
    found = asked(director, config, now)
    return [line for name, lines in found if name != "looks" for line in lines or []], all(lines is not None for _, lines in found)


def still_open(state_dir, rows, now=None):
    """KI-479: ROWS without what was settled since it was written down. Adapted from nudge_revalidate.go of OrchestratorInc/agent-orchestrator
    (Apache-2.0, commit a627e776), rewritten in Python: it only keeps a reminder back, and only when it is sure. Only the project's lists can be looked at again; all else, and all that is not sure, stays."""
    try:
        text = dict(rows).get("project")
        entry = read_box(state_dir).get("project") or {}
        stamp = now or datetime.datetime.now().astimezone()
        stamp = stamp if stamp.tzinfo else stamp.astimezone()
        if not text or (stamp - datetime.datetime.fromisoformat(entry.get("checked") or entry["at"])).total_seconds() < RECHECK:
            return rows
        box = read_box(state_dir, True)
        box["project"]["checked"] = stamp.isoformat(timespec="seconds")
        write_box(state_dir, box)  # before the look: one that takes too long for its hook is not done again at every call
        lines, whole = looked(pathlib.Path(state_dir).parent, None, now)
        fresh, kept, keep = {}, [], True
        for line in lines:
            hit = PROBLEM.match(line)
            if hit:
                fresh.setdefault(hit[1], []).append(line)
        for line in text.splitlines():
            hit = PROBLEM.match(line)
            if not hit:  # belongs to the line above it
                kept += [line] if keep else []
                continue
            keep = not whole or hit[1] in fresh
            if keep:
                old = re.search(r"（\d{4}-\d\d-\d\d 起就在，還沒有人接.*$", line)
                now_says = fresh[hit[1]].pop(0) if fresh.get(hit[1]) else None
                kept.append(now_says + (old[0] if old else "") if now_says else line)
        said = "\n".join(kept).strip()
        said = said if len(said) <= MOST else said[:MOST - 1] + "…"
        box = read_box(state_dir, True)
        if said:
            box["project"]["text"] = said
        else:
            box.pop("project", None)
        write_box(state_dir, box)
        return [(source, said if source == "project" else words) for source, words in rows if source != "project" or said]
    except Exception:  # noqa: BLE001 - not known whether it is settled: it is said
        return rows


def project_check(state_dir, config=None, now=None, apart=False):
    """Look at the project's lists when the last look is CHECK_EVERY seconds old; post what is open. True: it looked. APART (6.2.0): in a program of its own,
    for a hook the user waits for: the look took 2 to 5 seconds of every half hour; what it finds is said at the next call."""
    try:
        tick, stamp = pathlib.Path(state_dir) / TICK, (now or datetime.datetime.now()).timestamp()
        if tick.is_file() and 0 <= stamp - tick.stat().st_mtime < CHECK_EVERY:
            return False
        director = pathlib.Path(state_dir).parent
        _load("_runtime").ready_state_dir(tick.parent)
        tick.write_text("", encoding="utf-8")
        os.utime(tick, (stamp, stamp))
        if apart and abs(stamp - time.time()) < 60:
            import tempfile  # noqa: PLC0415 - only for this start
            own = {k: v for k, v in os.environ.items() if k != "GIT_TRACE2_EVENT"}  # its git calls are no part of what the caller traces
            how = {"creationflags": subprocess.CREATE_NO_WINDOW} if os.name == "nt" else {"start_new_session": True}
            subprocess.Popen([sys.executable, "-I", "-X", "utf8", str(HERE / "notices.py"), "look", "--repo", str(director.resolve())],
                             stdin=subprocess.DEVNULL, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, cwd=tempfile.gettempdir(), env=own, **how)  # in tools/ Windows would not let an update replace that folder
            return True
        return look(state_dir, config, now)
    except Exception:  # noqa: BLE001
        return False


def look(state_dir, config=None, now=None):
    """The look itself, whenever the last one was. True: it looked."""
    try:
        director = pathlib.Path(state_dir).parent
        found = asked(director, config, now)
        if "request_ledger" not in _load("tool_use").decided(config or director / "director_work.json"):
            _load("tool_use").record(director, "request_ledger")
        post(state_dir, "project", "\n".join(track_all(state_dir, found, now)), now)
        return True
    except Exception:  # noqa: BLE001
        return False


def main(argv=None):
    sys.stdout.reconfigure(encoding="utf-8")
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("action", choices=("report", "answer", "look"), help="look: what project_check starts in a program of its own")
    ap.add_argument("code", nargs="?", help="answer: the code of the problem, as the reminder names it")
    ap.add_argument("--text", help="answer: who does it, or why nobody does")
    ap.add_argument("--until", metavar="YYYY-MM-DD", help=f"answer: it waits until this day, {WAIT_MOST} days away at most; it is not listed meanwhile")
    ap.add_argument("--item", help="answer --until: only this one of the things the reminder names (default: all of them)")
    ap.add_argument("--repo", default=".", help="a folder of the project (default: the current one)")
    a = ap.parse_args(argv)
    state = home(a.repo)
    if state is None:
        print("NOTICES: NOT_RUN no DIRECTOR folder here")
        return 3
    if a.action == "report":
        print("\n".join(report(state)))
        return 0
    if a.action == "look":
        return 0 if look(state) else 1
    book = read_json(state / PROBLEMS)
    if not (a.code and (a.text or "").strip()) or not (book.get(a.code) or {}).get("open"):
        print(f"NOTICES: NOT_KEPT {'needs CODE and --text' if not (a.code and (a.text or '').strip()) else f'{a.code} is no open problem here'}")
        return 2
    row, text = book[a.code], " ".join(a.text.split())[:300]
    if a.until or a.item:
        try:
            until, today = datetime.date.fromisoformat(a.until or ""), datetime.date.today()
        except ValueError:
            until = today = None
        names = [name for name in row.get("since") or {} if a.item in (None, name)]
        why = ("--until 要是 YYYY-MM-DD" if until is None else f"--until 要在明天到 {today + datetime.timedelta(days=WAIT_MOST)} 之間" if not 0 < (until - today).days <= WAIT_MOST
               else "--text 沒寫原因" if not says_why(text) else f"--item 不是這幾個之一：{'、'.join(row.get('since') or {}) or '（沒有）'}" if not names else "")
        if why:
            print(f"NOTICES: NOT_KEPT {why}")
            return 2
        row["waits"] = {**(row.get("waits") or {}), **{name: {"why": text, "until": until.isoformat()} for name in names}}
    row["answer"] = text
    write_json(state, PROBLEMS, book)
    print(f"NOTICES: KEPT {a.code}：{text}" + (f"（{'、'.join(names)} 等到 {until}，到那天再問）" if a.until else f"（沒有寫 --until：放超過 {WARN_HOURS} 小時，派工照樣會停）" if row.get("since") else ""))
    return 0


if __name__ == "__main__":
    sys.exit(main())

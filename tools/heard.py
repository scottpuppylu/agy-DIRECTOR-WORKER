"""What the user said after the request table was last kept (6.0.0, KI-375). A library: request_ledger.py shows it.

A request nobody writes down is in no list, and every check of the list passes. A program cannot tell which sentence is a
request, and this one does not try: it has no list of words. It compares two facts: when DIRECTOR/REQUESTS.md was last
written, and when the user said something (consent.py reads that from the conversation: a person, whatever device). What he
said later is shown to the director, who reads it and adds a row, or records that it holds nothing new:

  python -I -X utf8 tools/request_ledger.py seen --upto <id> [--note 無新要求]

  hear(director, call, skip=None)   at a hook with the conversation in its input: read what was added, and put what nobody has
                                    seen in the box of notices.py, for the start of the next round. Each message is said once
  waiting(director, session=None)   ([messages since the table was kept or `seen` was recorded], readable, whole, old): old
                                    names the conversations of which only an earlier copy could be read
  seen(director, ident, note)       the director has read up to this message
  other_yeses(director, call, skip) KI-496: when he says something here, the yeses he gave in other conversations of the project that still let
                                    something through, his words and the line that takes one back; each once in a conversation. What his
                                    sentence means is read by the model: nothing here looks at it, and nothing is stopped
  not_placed(director)              6.1.0 (KI-511): when work is handed in, each sentence of his that nobody wrote a place for, in his words. A row kept
                                    says nothing about the other two things he asked for in the same message. Which sentence is a request is
                                    said by the model (request_ledger.py placed); here is only looked at whether it said so, and whether the row it
                                    names is there. "" when nothing is left
  at_handover(director)             (a part for the message to the user: the sentences that were said to be no request, "" for none; not_placed()).
                                    He sees what was put aside and can say that it was wrong. A record; it stops nothing
  last_said(call)                   6.1.0 (KI-511): one line for the text put back after a compaction: how long ago his last words were and what was done
                                    since. In the summary they look as if he had just said them. Counted, nothing is read into them
  place(director, marks)            what the model said: "7f3a 1=R-3 2,4=-"

Only for the director's conversation (runtime.roles, DW_SESSION_ROLE; without either, a conversation in a linked worktree is
a worker's); a subagent never. The first look of a hook reads the last FIRST_LOOK bytes of a conversation, later ones only
what was added; `check` by hand reads back as far as the table's last change. No conversation that can be read: said under NOT_CHECKED. It reminds, it never blocks, and no error leaves it.
"""
import contextlib
import datetime
import hashlib
import importlib.util
import json
import os
import pathlib
import re
import unicodedata

HERE = pathlib.Path(__file__).resolve().parent
STATE, LEDGER = "requests_heard.json", "REQUESTS.md"
FIRST_LOOK = 64 * 1024 * 1024
SHOWN, LETTERS, KEEP, KEEP_SESSIONS = 6, 160, 500, 10
KEEP_YESES, ROOM = 60, 1200  # KI-496: conversations; letters of one reminder (notices.py cuts a longer one, and a cut command is none)
UTC = datetime.timezone.utc


def _load(name):
    spec = importlib.util.spec_from_file_location(f"dw_heard_{name}", HERE / f"{name}.py")
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def state_file(director):
    return _load("_runtime").state_home(director) / STATE


AS_READ = {}  # 6.2.0: {director: the state as it was read}; only what changed since is written (_common.write_kept)


def load_state(director):
    try:
        data = json.loads(state_file(director).read_text(encoding="utf-8"))
    except (OSError, ValueError):
        data = {}
    data = data if isinstance(data, dict) else {}
    out = {"sessions": data.get("sessions") if isinstance(data.get("sessions"), dict) else {},
            "seen": data.get("seen") if isinstance(data.get("seen"), dict) else {},
            "yeses": data.get("yeses") if isinstance(data.get("yeses"), dict) else {},
            **({"placed": data["placed"]} if isinstance(data.get("placed"), dict) else {})}
    AS_READ[str(director)] = json.dumps(out, ensure_ascii=False)
    return out


def save_state(director, data):
    path = state_file(director)
    _load("_runtime").ready_state_dir(path.parent)
    while len(data["sessions"]) > KEEP_SESSIONS:
        data["sessions"].pop(next(iter(data["sessions"])))
    while len(data.get("yeses") or ()) > KEEP_YESES:
        data["yeses"].pop(next(iter(data["yeses"])))
    _load("_common").write_kept(path, data, json.loads(AS_READ.get(str(director)) or "null"))
    AS_READ[str(director)] = json.dumps(data, ensure_ascii=False)


def kept_at(director, data):
    """The time up to which the user's words are taken care of: the table was written, or `seen` was recorded."""
    try:
        times = [datetime.datetime.fromtimestamp(_load("request_ledger").listed(director).stat().st_mtime, UTC)]
    except OSError:
        return None  # no table: REQUESTS_NONE says so
    upto = _load("_runtime").parse_iso(data["seen"].get("said_at"))
    return max(times + ([upto] if upto else []))


def read_back(entry, path, consent, floor):
    """The part before a hook's first look, back to a message from before FLOOR or to the start of the file."""
    parse, back = _load("_runtime").parse_iso, FIRST_LOOK
    while not entry.get("whole", True):
        first = parse(entry["messages"][0]["at"]) if entry["messages"] else None
        if first and floor and first <= floor:
            entry["whole"] = True
            return
        back *= 4
        start = max(0, os.path.getsize(path) - back)
        entry.update(looked=consent.line_at(path, start)[0] if start else 0, messages=[], whole=start == 0)
        entry["mark"] = consent.mark(path, entry["looked"])
        catch_up(entry, path, consent)


def catch_up(entry, path, consent):
    """Read what was added to one conversation; its messages of the user join the entry."""
    size = os.path.getsize(path)
    if entry.get("looked") is None or size < entry["looked"] or consent.mark(path, entry["looked"]) != entry.get("mark"):
        start = max(0, size - FIRST_LOOK)
        entry["looked"] = consent.line_at(path, start)[0] if start else 0
        entry["whole"] = entry["looked"] == 0
    found, entry["looked"] = consent.said_since(path, entry["looked"])
    entry.update(mark=consent.mark(path, entry["looked"]), transcript=str(path))
    known = {m["id"] for m in entry.setdefault("messages", [])}
    entry["messages"] += [{"id": m["id"], "at": m["at"], "text": " ".join(m["text"].split())[:LETTERS]} for m in found
                          if m["sure"] and m["id"] and m["id"] not in known]
    entry["messages"] = entry["messages"][-KEEP:]


def newest(session, entry, consent):
    """(the conversation to read, is it an old copy). A platform whose consent_reader makes a readable copy of a conversation
    (transcript_of) makes it again: what the user said after the last hook or command is not in the old one. When it cannot,
    the old copy is read, and that is said."""
    try:
        reader = consent.platform_reader()
        if not hasattr(reader, "transcript_of"):
            return pathlib.Path(entry["transcript"]), False
        fresh = reader.transcript_of(session)
    except Exception:  # noqa: BLE001 - whatever it was, there is no new copy
        fresh = None
    return pathlib.Path(fresh or entry["transcript"]), not fresh


def later(entry, floor):
    """The messages of a conversation after FLOOR; one with no time counts as later."""
    parse = _load("_runtime").parse_iso
    return [m for m in entry.get("messages", []) if floor is not None and (parse(m["at"]) or datetime.datetime.max.replace(tzinfo=UTC)) > floor]


def of_director(director, call, wrote=lambda: False):
    """Is this the director's own conversation? A fact of the settings or the folder, not of what is said in it. WROTE: asked when the settings
    name nobody: did he write here himself (then a linked worktree is his too)?"""
    if call.get("agent_id") or not call.get("session_id") or not call.get("transcript_path"):
        return False
    try:
        data = json.loads((pathlib.Path(director) / "director_work.json").read_text(encoding="utf-8-sig"))
        roles = data.get("runtime", {}).get("roles", {})
    except (OSError, ValueError, AttributeError):
        roles = {}
    roles = roles if isinstance(roles, dict) else {}
    role = os.environ.get(str(roles.get("identity_env") or "DW_SESSION_ROLE"))
    if call["session_id"] in (roles.get("director_sessions") or []) or role == roles.get("director_value", "director"):
        return True
    if role or roles.get("director_sessions") or roles.get("identity_env"):
        return False
    if wrote():
        return True
    git = _load("check_scope").git
    code, out = git(call.get("cwd") or director, "rev-parse", "--path-format=absolute", "--git-dir", "--git-common-dir", timeout=10)
    folders = [os.path.normcase(os.path.normpath(p)) for p in out.splitlines()]
    return code != 0 or len(set(folders)) == 1


def when(at):
    found = _load("_runtime").parse_iso(at)
    return found.astimezone().strftime("%m-%d %H:%M") if found else "?"


def text_of(messages, floor, most=SHOWN):
    """The reminder: when, the first letters, and the one command that ends it."""
    rows = "\n".join(f"  [{when(m['at'])}] {m['text']}" for m in messages[-most:])
    more = f"（更早還有 {len(messages) - most} 則：request_ledger.py check）\n" if len(messages) > most else ""
    return (f"USER_SAID_MORE {LEDGER} 上次更新（{floor.astimezone():%m-%d %H:%M}）之後，使用者又說了 {len(messages)} 則話（原文在下面）：有新要求嗎？有就記一列；是以前糾正過的事，就把 ANTI_REPEAT_INDEX.md 那一列的次數加 1；用他的語言回答他\n"
            f"{more}{rows}\n  都不用記：python -I -X utf8 \"{(HERE / 'request_ledger.py').as_posix()}\" seen --upto {messages[-1]['id']} --note 無新要求")


def other_yeses(director, call, skip):
    """See the top. SKIP: what he just said, or True. The records are looked at first and mostly that is all: a conversation is opened only for a yes
    this one was not told about yet."""
    try:
        session, consent = str(call.get("session_id") or ""), _load("consent")
        if not skip or not session or call.get("agent_id") or isinstance(skip, str) and consent.TAGGED.match(skip):  # written by the host, not by him
            return
        cwd = call["cwd"] if isinstance(call.get("cwd"), str) and os.path.isdir(call["cwd"]) else str(director)
        folders, source = consent.places(cwd, str(director)), f"heard:yes:{session}"
        with contextlib.suppress(Exception):  # KI-509: a yes that was used up is in no reminder: what he says here is shown when its words are used again
            if of_director(director, call, lambda: True):
                consent.note_talk(folders, session, call["transcript_path"])
        data, open_now = load_state(director), consent.open_keys(folders, session)
        before = data["yeses"].get(session) or {}
        entry = {"said": list(before.get("said") or []), "posted": list(before.get("posted") or [])}
        if entry["posted"]:
            box = _load("notices").read_box(state_file(director).parent).get(source) or {}
            if session in (box.get("given") or []):  # handed out since
                entry = {"said": (entry["said"] + entry["posted"])[-KEEP:], "posted": []}

        def wrote():
            path = str(call.get("transcript_path"))
            start = max(0, os.path.getsize(path) - consent.CHUNK) if os.path.isfile(path) else None
            return start is not None and any(m["sure"] and not m.get("unmarked") for m in consent.said_since(path, consent.line_at(path, start)[0] if start else 0)[0])
        rows = []
        if open_now - set(entry["said"]) and of_director(director, call, wrote):
            found = [(book, g) for book in consent.books(folders) if book["session"] != session
                     for g in book["grants"] if consent.usable(g) and consent.yes_key(book, g) in open_now - set(entry["said"])]
            found.sort(key=lambda x: bool(x[1].get("first")) and not x[1].get("always") and not x[1].get("times"))  # KI-519: a yes nobody used yet comes first
            rows = [(consent.yes_key(book, g), consent.end_there(book, g, session, cwd)) for book, g in found]
        head = "OTHER_YES 他在別的對話同意過、現在還用得出去的："
        tail = "他這句如果是要收回或改變其中一筆，先跑那一行再回他：只在這裡回答「收回了」，那個對話照樣做得出去。無關就不用理，也不用跟他提。"
        shown = [line for n, (_, line) in enumerate(rows) if len(head + tail) + sum(len(x) + 1 for _, x in rows[:n + 1]) <= ROOM]
        more = [f"  還有 {len(rows) - len(shown)} 筆：{consent.run_line()} status --session {session} --cwd {_load('_common').shell_folder(cwd)}"] if len(shown) < len(rows) else []
        entry["posted"] = [key for key, _ in rows[:len(shown)]]  # KI-519: the rest comes with his next message
        if entry != {"said": before.get("said") or [], "posted": before.get("posted") or []}:
            data["yeses"].pop(session, None)
            data["yeses"][session] = entry
            _load("notices").post(state_file(director).parent, source, "\n".join([head, *shown, tail, *more]) if rows else "", session=session)
            save_state(director, data)
    except Exception:  # noqa: BLE001 - a reminder never costs the hook its job
        pass


def hear(director, call, skip=None):
    """Read on in the conversation of a hook and keep the reminder for the next round. skip: the text of the message this very
    round answers, or True for the newest one: the agent is only just reading it."""
    other_yeses(pathlib.Path(director), call, skip)
    try:
        director = pathlib.Path(director)
        if not _load("request_ledger").listed(director).is_file() or "request_ledger" in _load("tool_use").decided(director / "director_work.json") \
                or not of_director(director, call):
            return False
        session, data, notices = str(call["session_id"]), load_state(director), _load("notices")
        entry = data["sessions"].pop(session, {})
        data["sessions"][session] = entry  # the one used last is kept longest
        catch_up(entry, pathlib.Path(call["transcript_path"]), _load("consent"))
        if not (data.get("placed") or {}).get("from") and entry["messages"] and entry["messages"][-1]["at"]:
            data["placed"] = {"from": entry["messages"][-1]["at"]}  # KI-511: what he says from here on has to have a place
        floor, source = kept_at(director, data), f"heard:{session}"
        box = notices.read_box(state_file(director).parent).get(source) or {}
        if session in (box.get("given") or []):  # handed out since: those are said
            entry["said"] = (entry.get("said") or [])[-KEEP:] + (entry.get("posted") or [])
            entry["posted"] = []
        left = later(entry, floor)
        if skip and left and (skip is True or " ".join(str(skip).split()).startswith(left[-1]["text"])):
            left = left[:-1]
        said = set(entry.get("said") or [])
        new = [m for m in left if m["id"] not in said]
        entry["posted"] = [m["id"] for m in new]
        notices.post(state_file(director).parent, source, text_of(new, floor) if new else "", session=session)
        save_state(director, data)
        return True
    except Exception:  # noqa: BLE001 - a reminder never costs the hook its job
        return False


def this_talk(director, data, session=None):
    """No hook has run here: DATA gets the conversation this command is typed in, when it is about this project. False: there is none."""
    consent = _load("consent")
    here = _load("notices").home(os.getcwd())
    if here is None or here.parent != director.resolve():
        return False
    try:
        reader = consent.platform_reader()  # a platform with its own conversations finds the one of this project itself
        own = reader.this_session(os.getcwd())[0] if not session and hasattr(reader, "this_session") else None
        path = consent.transcript_of(session or own or os.environ.get("CLAUDE_CODE_SESSION_ID"))
    except Exception:  # noqa: BLE001 - NoConsent, or a host without one
        return False
    data["sessions"][path.stem] = {"transcript": str(path)}
    return True


def waiting(director, session=None):
    """(the user's messages nobody has taken care of, could a conversation be read, was all of it read, old copies)."""
    director, consent = pathlib.Path(director), _load("consent")
    data = load_state(director)
    known = bool(data["sessions"])
    if not known:
        if not this_talk(director, data, session):
            return [], False, False, []
    floor, out, readable, whole, copies = kept_at(director, data), [], False, True, []
    for name, entry in data["sessions"].items():
        try:
            path, old = newest(name, entry, consent)
            catch_up(entry, path, consent)
            read_back(entry, path, consent, floor)
        except (OSError, KeyError):
            continue
        copies += [name] * old
        readable = True
        whole = whole and bool(entry.get("whole", True))
        out += later(entry, floor)
    if readable and known:
        save_state(director, data)
    return sorted({m["id"]: m for m in out}.values(), key=lambda m: str(m["at"])), readable, whole, copies


def seen(director, ident, note=""):
    """Record that the director has read what the user said up to IDENT; the line that says so. LookupError: no such one."""
    left = waiting(director)[0]
    found = next((m for m in left if m["id"] == ident), None)
    if found is None:
        raise LookupError(f"沒有這則等著看的訊息：{ident}（編號看 request_ledger.py check 印的那一行）")
    data = load_state(director)
    now = datetime.datetime.now().astimezone().isoformat(timespec="seconds")
    data["seen"] = {"id": ident, "said_at": found["at"] or now, "at": now, "note": str(note or "")[:200]}
    save_state(director, data)
    done = left.index(found) + 1
    return f"SEEN {done} 則，到 {when(found['at'])} 為止" + (f"（{note}）" if note else "") + (f"；之後還有 {len(left) - done} 則" if len(left) > done else "")


# ---- 6.1.0 (KI-511): his last words after a compaction ----

STEPS = 5  # fewer since: he did just say it
LOOKS = (8 * 1024 * 1024, 256 * 1024 * 1024)  # bytes of the end that are read, the second when he said nothing in the first: a hook has no time for more
WRITERS = ("Edit", "Write", "NotebookEdit", "MultiEdit")


def last_said(call, now=None):
    """See the top. "" for a subagent, when little was done since, and when nothing can be read."""
    try:
        path, consent = call.get("transcript_path"), _load("consent")
        if call.get("agent_id") or not path:
            return ""
        size, said, back = os.path.getsize(path), [], 0
        for back in LOOKS if size > LOOKS[0] else LOOKS[:1]:
            start = consent.line_at(path, size - back)[0] if size > back else 0
            said = [m for m in consent.said_since(path, start)[0] if m["sure"] and m["at"] and not consent.TAGGED.match(m["text"]) and not NO_WORDS.match(m["text"])]
            if said:
                break
        if not said:
            return f"~ NOTE LAST_SAID 使用者最後一句是很久以前說的：這個對話最後 {back >> 20} MB 裡沒有他的話，摘要裡他的話都不是剛說的" if size > back else ""
        last, did, files = said[-1], set(), []
        for one in consent.calls_in(path, last["offset"]):
            if one.get("name"):
                did.add(one.get("id"))  # the last messages before a compaction are written again after it
                given = one["input"] if isinstance(one.get("input"), dict) else {}
                if one["name"] in WRITERS:
                    files.append(re.split(r"[\\/]", str(given.get("file_path") or given.get("notebook_path") or "?"))[-1])
        if len(did) < STEPS:
            return ""
        minutes = max(0, round(((now or datetime.datetime.now(UTC)) - _load("_runtime").parse_iso(last["at"])).total_seconds() / 60))
        ago, files = f"{minutes} 分鐘" if minutes < 120 else f"{round(minutes / 60)} 小時" if minutes < 2880 else f"{round(minutes / 1440)} 天", list(dict.fromkeys(files))
        return (f"~ NOTE LAST_SAID 使用者最後一句是 {ago}前說的，不是剛說的：之後已經做了 {len(did)} 步"
                + (f"，改過 {len(files)} 個檔（{'、'.join(files[-6:])}）" if files else "") + f"。原話：「{' '.join(last['text'].split())[:LETTERS]}」。先看它交代的做到哪，從那裡接著做")
    except Exception:  # noqa: BLE001 - a reminder never costs the hook its job
        return ""


# ---- 6.1.0 (KI-511): every sentence of his has a place ----

FIRST_DAYS = 1  # no hook ever ran here: no further back than this; else from the first message a hook of 6.1.0 saw (hear)
LONG, BIT, LISTED = 60, 400, 150  # sentences of one message (more is a text, read as a whole); letters of one that are shown; sentences shown at once
ASIDE = 1200  # letters of the line with what was said to be no request
QUOTED = 8  # letters: a shorter sentence stands in any table by chance
BLOCK = re.compile(r"<(pasted_content|system-reminder|attached_\w+|recent-project-folders)\b[^>]*>.*?(?:</\1[^>]*>|\Z)", re.S)  # put there by the host
NO_WORDS = re.compile(r"（使用者拒絕了這一步）\Z|\[Request interrupted by user")  # consent.py's own line for a no without words, and the host's


def flat(text):
    return "".join(c for c in unicodedata.normalize("NFKC", text).lower() if c.isalnum())


def clauses(text):
    """TEXT cut at its marks and new lines, in any language; a mark inside 2.5, 10:30 or a.py is none. Less than four letters go with what follows."""
    out, last = [], 0
    for n, c in enumerate(text):
        if c in "\n\r" or unicodedata.category(c) == "Po" and c not in "/\\@#%&*'’\"" and not (
                0 < n < len(text) - 1 and ord(c) < 128 and text[n - 1].isalnum() and text[n + 1].isalnum()):
            if c in "\n\r" or len(flat(text[last:n])) >= 4:
                out.append(text[last:n + 1])
                last = n + 1
    return [" ".join(p.split()) for p in [*out, text[last:]] if flat(p)]


def sentences(text):
    """What he typed, one by one; a pasted block is one, and so is a message of more than LONG."""
    out, last = [], 0
    for m in BLOCK.finditer(text):
        out += clauses(text[last:m.start()]) + ([f"（貼上的內容，{len(m[0])} 字）"] if m[1] == "pasted_content" else [])
        last = m.end()
    out += clauses(text[last:])
    return out if len(out) <= LONG else [f"（整則 {len(out)} 句、{len(text)} 字，要整則讀；開頭：{out[0][:60]}）"]


def places(director):
    """(the numbers a sentence can be given to: the rows and headings of the project's own tables and its orders; the letters of his table and the register)."""
    ledger, known, said = _load("request_ledger"), set(), ""
    own, director = _load("_runtime").registered, pathlib.Path(director)
    for n, path in enumerate([ledger.listed(director), director / ledger.REGISTER, *(own(rule, director) for rule in ("known_issues_file", "anti_repeat_file", "plan_file"))]):
        text = ledger.read(path) if path else ""
        said += flat(text) + " " if n < 2 else ""
        known.update(m[1].strip().strip("`*~").upper() for m in re.finditer(r"^\s*(?:\|\s*|#+\s+|[-*]\s+)([^\s|：:]*\d[^\s|：:]*)", text, re.M))
    known.update(i for path in director.glob("orders/**/*.md") for i in ledger.order_ids(path.name))
    return known, said


def words_of(director, data):
    """([{"id", "key", "at", "parts"}] of what he said since the last hand-over that has all its places, a conversation could be read)."""
    if not data["sessions"] and not this_talk(director, data):
        return [], False
    consent, parse = _load("consent"), _load("_runtime").parse_iso
    placed = data.setdefault("placed", {})
    start = parse(placed.get("from")) or datetime.datetime.now(UTC) - datetime.timedelta(days=FIRST_DAYS)
    placed["from"], found, readable = start.isoformat(), {}, False
    for name, entry in data["sessions"].items():
        try:
            rows = consent.said_back(newest(name, entry, consent)[0], KEEP, start)[0]
        except (OSError, KeyError):
            continue
        readable = True
        found.update({m["id"]: m for m in rows if m["sure"] and m["id"] and (parse(m["at"]) or start) >= start
                      and not consent.TAGGED.match(m["text"]) and not NO_WORDS.match(m["text"])})
    rows = sorted(found.values(), key=lambda m: str(m["at"]))
    codes = {m["id"]: hashlib.sha256(m["id"].encode("utf-8")).hexdigest() for m in rows}
    size = next(n for n in range(4, 65) if len({c[:n] for c in codes.values()}) == len(codes))
    return [{"id": m["id"], "key": codes[m["id"]][:size], "at": m["at"], "parts": parts} for m in rows if (parts := sentences(m["text"]))], readable


def open_words(director, rows, marks):
    """[(message, [(n, sentence, the place that is gone or "")])]: said to be nowhere, or in a place that is not there."""
    (known, said), out = places(director), []
    for m in rows:
        mine, left = marks.get(m["id"]) or {}, []
        for n, text in enumerate(m["parts"], 1):
            at = mine.get(str(n))
            gone = [i for i in (at or "").split("+") if i not in ("", "-") and i not in known]
            if at is None and not (len(flat(text)) >= QUOTED and flat(text) in said) or gone:
                left.append((n, text, "、".join(gone)))
        if left:
            out.append((m, left))
    return out


def not_placed(director, brief=False):
    """See the top. BRIEF: one line that counts them, for the end of one order."""
    return at_handover(director, brief)[1]


def at_handover(director, brief=False):
    director = pathlib.Path(director).resolve()
    data, parse = load_state(director), _load("_runtime").parse_iso
    rows, readable = words_of(director, data)
    if not readable:
        return "", "" if brief else "NOT_CHECKED WORDS 讀不到對話，使用者說的話有沒有每一句都處理，要自己回頭看"
    marks = data["placed"].setdefault("marks", {})
    left = open_words(director, rows, marks)
    total = sum(len(some) for _, some in left)
    ledger = f"python -I -X utf8 \"{(HERE / 'request_ledger.py').as_posix()}\""
    if brief:
        return "", f"~ 使用者說的話還有 {total} 句沒寫下落，交件前會列（{ledger} handover）" if total else ""
    sent = [t for t in (datetime.datetime.fromtimestamp(p.stat().st_mtime, UTC) for p in _load("request_ledger").messages_to_po(director)) if t > parse(data["placed"]["from"])]
    first = min((str(m["at"]) for m, _ in left), default="")
    done = [t for t in sent if not first or t < (parse(first) or t)]
    if done:  # handed in, and all he said before it has its place
        data["placed"]["from"] = done[-1].isoformat()
        for m in rows:
            if (parse(m["at"]) or done[-1]) < done[-1]:
                marks.pop(m["id"], None)
    save_state(director, data)
    aside = [f"「{text[:60]}{'…' if len(text) > 60 else ''}」（{m['key']} {n}）" for m in rows for n, text in enumerate(m["parts"], 1) if (marks.get(m["id"]) or {}).get(str(n)) == "-"]
    if not left:
        return aside_part(aside), ""
    lines, room = [], LISTED
    for m, some in left:
        if room <= 0:
            break
        lines.append(f"[{m['key']}] {when(m['at'])}")
        lines += [f"  {n} {text[:BIT]}{f'…（共 {len(text)} 字）' if len(text) > BIT else ''}{f'（{gone} 找不到了）' if gone else ''}" for n, text, gone in some[:room]]
        room -= len(some)
    key, some = left[0][0]["key"], left[0][1]
    return aside_part(aside), "\n".join([f"WORDS_NOT_PLACED 使用者說過的話有 {total} 句沒寫下落（從 {when(data['placed']['from'])} 起，原文在下面，他不用看這段）。一句一句讀：要做的，寫它記在哪一列（沒有就先記一列）；不是要求的寫 -：",
                      *lines, *([f"還有 {total - LISTED} 句，標完再跑一次就會列"] if total > LISTED else []),
                      f"  寫下落：{ledger} placed --director \"{director.as_posix()}\" --mark \"{key} {some[0][0]}=R-1\"（也可以 2,4=-；一句兩件事 3=R-1+R-2；--mark 可重複）"])


def aside_part(rows):
    """The part of the message, one line within ASIDE letters; the rest is counted. A heading of its own, so that no other part looks filled in."""
    if not rows:
        return ""
    shown = [row for n, row in enumerate(rows) if sum(len(r) + 1 for r in rows[:n + 1]) <= ASIDE]
    return (f"## 我當成不是要求的話\n\n這 {len(rows)} 句沒有另外處理，看錯了跟我說：{'、'.join(shown)}"
            + (f"，還有 {len(rows) - len(shown)} 句" if len(rows) > len(shown) else "") + "\n")


def place(director, given):
    """Keep what the model said of his sentences. (the line that says so, [what is wrong]). Only this is looked at: the sentence and the row are there."""
    director = pathlib.Path(director).resolve()
    data, wrong, kept = load_state(director), [], 0
    rows, _ = words_of(director, data)
    known, marks = places(director)[0], data.setdefault("placed", {}).setdefault("marks", {})
    for line in given:
        key, *pairs = line.replace("[", " ").replace("]", " ").split() or [""]
        m = next((m for m in rows if m["key"] == key.lower()), None)
        if m is None or not pairs:
            wrong.append(f"{line[:40]}：" + ("沒寫第幾句＝哪裡" if m else "沒有這則話"))
            continue
        for pair in pairs:
            numbers, _, at = pair.partition("=")
            at = at.upper()
            gone = [i for i in at.split("+") if i != "-" and i not in known]
            for n in numbers.split(","):
                if not n.isdigit() or not 1 <= int(n) <= len(m["parts"]):
                    wrong.append(f"{key} 沒有第 {n} 句")
                elif gone:
                    wrong.append(f"{key} 第 {n} 句：找不到 {'、'.join(gone) or '（沒寫哪一列）'}，先記一列")
                else:
                    marks.setdefault(m["id"], {})[str(int(n))] = at
                    kept += 1
    save_state(director, data)
    left = sum(len(some) for _, some in open_words(director, rows, marks))
    return f"PLACED {kept} 句" + (f"，還有 {left} 句沒寫" if left else "，每一句都有下落"), wrong

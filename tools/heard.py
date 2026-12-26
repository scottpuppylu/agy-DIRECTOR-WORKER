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

Only for the director's conversation (runtime.roles, DW_SESSION_ROLE; without either, a conversation in a linked worktree is
a worker's); a subagent never. The first look of a hook reads the last FIRST_LOOK bytes of a conversation, later ones only
what was added; `check` by hand reads back as far as the table's last change. No conversation that can be read: said under NOT_CHECKED. It reminds, it never blocks, and no error leaves it.
"""
import contextlib
import datetime
import importlib.util
import json
import os
import pathlib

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


def load_state(director):
    try:
        data = json.loads(state_file(director).read_text(encoding="utf-8"))
    except (OSError, ValueError):
        data = {}
    data = data if isinstance(data, dict) else {}
    return {"sessions": data.get("sessions") if isinstance(data.get("sessions"), dict) else {},
            "seen": data.get("seen") if isinstance(data.get("seen"), dict) else {},
            "yeses": data.get("yeses") if isinstance(data.get("yeses"), dict) else {}}


def save_state(director, data):
    path = state_file(director)
    _load("_runtime").ready_state_dir(path.parent)
    while len(data["sessions"]) > KEEP_SESSIONS:
        data["sessions"].pop(next(iter(data["sessions"])))
    while len(data.get("yeses") or ()) > KEEP_YESES:
        data["yeses"].pop(next(iter(data["yeses"])))
    _load("_common").write_json_atomic(path, data)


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


def waiting(director, session=None):
    """(the user's messages nobody has taken care of, could a conversation be read, was all of it read, old copies)."""
    director, consent = pathlib.Path(director), _load("consent")
    data = load_state(director)
    known = bool(data["sessions"])
    if not known:  # no hook has run here: the conversation this command is typed in, when it is about this project
        here = _load("notices").home(os.getcwd())
        if here is None or here.parent != director.resolve():
            return [], False, False, []
        try:
            reader = consent.platform_reader()  # a platform with its own conversations finds the one of this project itself
            own = reader.this_session(os.getcwd())[0] if not session and hasattr(reader, "this_session") else None
            path = consent.transcript_of(session or own or os.environ.get("CLAUDE_CODE_SESSION_ID"))
        except Exception:  # noqa: BLE001 - NoConsent, or a host without one
            return [], False, False, []
        data["sessions"][path.stem] = {"transcript": str(path)}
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

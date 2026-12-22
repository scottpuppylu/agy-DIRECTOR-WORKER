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

A text is given once to a session, and again only when it changed; a text posted for one session goes to that one only. A subagent is never given one: it is about the
project, not about its task. Nothing here blocks, and no error leaves it.
"""
import datetime
import hashlib
import importlib.util
import json
import os
import pathlib

HERE = pathlib.Path(__file__).resolve().parent
BOX, TICK = "notices.json", "project_check.txt"
CHECK_EVERY = 1800
MOST = 1500  # characters of one text
KEEP_SESSIONS = 20
KEEP_SOURCES = 40


def _load(name):
    spec = importlib.util.spec_from_file_location(f"dw_notices_{name}", HERE / f"{name}.py")
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def read_box(state_dir):
    try:
        data = json.loads((pathlib.Path(state_dir) / BOX).read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return {}
    return {k: v for k, v in data.items() if isinstance(v, dict)} if isinstance(data, dict) else {}


def write_box(state_dir, box):
    folder = pathlib.Path(state_dir)
    _load("_runtime").ready_state_dir(folder)
    _load("_common").write_json_atomic(folder / BOX, box)


def digest(text):
    return hashlib.sha256(text.encode("utf-8")).hexdigest()[:16]


def home(folder):
    """The state folder of the project FOLDER belongs to: its DIRECTOR folder's .dw_state, or None (no such project). The
    same place whichever hook asks, so one box serves them all."""
    folder = pathlib.Path(folder or ".").resolve()
    for place in [folder, *folder.parents]:
        for director in (place, place / "DIRECTOR"):
            if any((director / n).is_file() for n in ("director_work.json", "DIRECTOR_LOG.md")):
                return director / ".dw_state"
        if (place / ".git").exists():
            break
    return None


def post(state_dir, source, text, now=None, session=None):
    """Keep TEXT as the one open reminder of SOURCE (of one SESSION only, when given). True when the box changed."""
    try:
        box, text = read_box(state_dir), str(text or "").strip()
        text = text if len(text) <= MOST else text[:MOST - 1] + "…"
        if (box.get(source) or {}).get("text", "") == text:
            return False
        box.pop(source, None)
        if text:
            box[source] = {"text": text, "at": (now or datetime.datetime.now().astimezone()).isoformat(timespec="seconds"),
                           "given": [], **({"session": session} if session else {})}
        while len(box) > KEEP_SOURCES:
            box.pop(next(iter(box)))
        write_box(state_dir, box)
        return True
    except Exception:  # noqa: BLE001 - a reminder never costs the hook its job
        return False


def waiting(state_dir, session, most=2):
    """[(source, text)] SESSION has not been given yet, at most MOST of them. Reads only."""
    if not (pathlib.Path(state_dir) / BOX).is_file():
        return []
    return [(source, entry["text"]) for source, entry in read_box(state_dir).items()
            if isinstance(entry.get("text"), str) and session not in (entry.get("given") or [])
            and entry.get("session") in (None, session)][:most]


def given(state_dir, session, sources):
    """SESSION has the reminders of SOURCES now."""
    try:
        box = read_box(state_dir)
        for source in sources:
            if source in box:
                box[source]["given"] = ([*(box[source].get("given") or []), session])[-KEEP_SESSIONS:]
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


def resume_size(director):
    """KI-357: one line when RESUME_STATE.md is over its size limits, or None."""
    path = pathlib.Path(director) / "RESUME_STATE.md"
    if not path.is_file():
        return None
    try:
        tool = _load("memory_size_check")
        config = pathlib.Path(director) / "director_work.json"
        limits = tool.config_limits(config, []) if config.is_file() else (None, None)
        over = tool.over_limits(tool.resume_facts(path), *limits)
    except Exception:  # noqa: BLE001
        return None
    return (f"~ WARN RESUME_SIZE {path.name} 超過上限（{'、'.join(over)}）：接續時會被截斷；先試跑 resume_archive.py，把舊段落原文搬到 "
            "RESUME_HISTORY（docs/06）") if over else None


def project_check(state_dir, config=None, now=None):
    """Look at the project's lists when the last look is CHECK_EVERY seconds old; post what is open. True: it looked."""
    try:
        tick, stamp = pathlib.Path(state_dir) / TICK, (now or datetime.datetime.now()).timestamp()
        if tick.is_file() and 0 <= stamp - tick.stat().st_mtime < CHECK_EVERY:
            return False
        ledger, director = _load("request_ledger"), pathlib.Path(state_dir).parent
        _load("_runtime").ready_state_dir(tick.parent)
        tick.write_text("", encoding="utf-8")
        os.utime(tick, (stamp, stamp))
        found = [ledger.note(director, "project", config, once=False), _load("tool_use").ledger_note(director, "project", config, once=False),
                 resume_size(director)]
        post(state_dir, "project", "\n".join(x for x in found if x), now)
        return True
    except Exception:  # noqa: BLE001
        return False

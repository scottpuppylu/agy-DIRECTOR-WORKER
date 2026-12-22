#!/usr/bin/env python3
"""Antigravity conversations for the base tools/consent.py and tools/heard.py (6.0.0, KI-351, KI-372, KI-375).

The base reads a conversation as one JSON object a line, each with an id of its own, one file per conversation, all in one
folder. An Antigravity log (`<brain>/<conversation id>/.system_generated/logs/transcript.jsonl`) has none of the three: a step
has only a number, every file has the same name, and the answer to an ask_question lies in another step than its question.
So this module writes a copy in the shape the base reads:

  mirror(cid, log)        <state>/agy/projects/<conversation id>.jsonl, always built from the host's log and never from an
                          older copy, so a copy somebody edited is gone at the next look; the file is left alone when nothing
                          changed. A line: what the user typed, his ask_question answer, the agent's text and tool calls
  spoken(entry)           base contract: {"id", "text", "sure", "at"} when a line is something the user said or chose, else None.
                          A line whose id does not begin with agy- is Claude Code's: the base's own reading judges it (6.0.0)
  transcript_of(session)  base contract: the fresh copy of this conversation, found by its id; None when there is no log
  trusted(book, roots)    the guard's question: is the conversation a consent record cites really this copy, rebuilt just now
  has_user(log)           did a person type in this conversation (a subagent's has no such step)

What is the user's: a USER_EXPLICIT USER_INPUT step, and the answer line of an ask_question result. Host, system and subagent
steps, tool output and the agent's own text never are. No word is judged here (KI-372). <state> is the .dw_state folder of the
DIRECTOR folder this copy is installed in, else a folder of the temp directory (run from the rules package). Named in
VARIANT.json "consent_reader". Standard library only.
"""
import hashlib
import importlib.util
import json
import pathlib
import re
import tempfile

HERE = pathlib.Path(__file__).resolve().parent
READS_ONLY = {"view_file", "read_file", "view_file_outline", "view_code_item", "list_dir", "grep_search", "find_by_name"}
CID = re.compile(r"[0-9A-Za-z_-]{8,}")
_MODULES = {}


def _sibling(name):
    if name not in _MODULES:
        spec = importlib.util.spec_from_file_location(f"_agy_consent_{name}", HERE / f"{name}.py")
        module = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(module)
        _MODULES[name] = module
    return _MODULES[name]


def folder():
    """Where the copies are. Its name is "projects": base consent.same_host takes a folder of that name for the place
    the host keeps its conversations in, so a file anywhere else is never one of them."""
    root = HERE.parents[1]
    if any((root / name).is_file() for name in ("director_work.json", "DIRECTOR_LOG.md")):
        return root / ".dw_state" / "agy" / "projects"
    mark = hashlib.sha256(root.as_posix().lower().encode("utf-8")).hexdigest()[:12]
    return pathlib.Path(tempfile.gettempdir()) / f"dw-agy-{mark}" / "agy" / "projects"


def step_id(cid, step):
    return f"agy-{re.sub(r'[^0-9A-Za-z]', '', cid)[:8]}-{step.get('step_index')}"


def entries(cid, log):
    """The lines of the copy of conversation CID."""
    return lines_of(cid, _sibling("agy_audit").load_transcript_steps_with_sources(log)[0])


def lines_of(cid, steps):
    """The host's steps in the shape the base reads, in the order of the log."""
    ap, common = _sibling("agy_approval"), _sibling("agy_common")
    steps = [s for s in steps if isinstance(s, dict) and isinstance(s.get("step_index"), int)]
    out, answered = [], {}
    for at, step in enumerate(steps):
        text = step.get("content") if isinstance(step.get("content"), str) else ""
        line = {"uuid": step_id(cid, step), "timestamp": step.get("created_at")}
        if (step.get("source"), step.get("type")) == ap.USER_STEP:
            said = ap.user_text(text).strip()
            if said:
                out.append(dict(line, type="user", origin={"kind": "human"},
                                message={"role": "user", "content": [{"type": "text", "text": said}]}))
        elif step.get("type") == "PLANNER_RESPONSE" and step.get("source") == "MODEL":
            calls = [c for c in step.get("tool_calls") or [] if isinstance(c, dict)]
            for call, result in zip(calls, ap._results_of(steps, at, calls)):
                if call.get("name") == "ask_question":
                    answered[id(result)] = (call, line["uuid"])
            parts = [{"type": "text", "text": text}] if text.strip() else []
            parts += [{"type": "tool_use", "name": str(c.get("name")), "input": {"questions": ap._questions(c)}
                       if c.get("name") == "ask_question" else common.parse_raw_args(c)}
                      for c in calls if c.get("name") not in READS_ONLY]
            if parts:
                out.append(dict(line, type="assistant", message={"role": "assistant", "content": parts}))
        elif id(step) in answered:
            call, asked_in = answered[id(step)]
            questions, given = ap._questions(call), ap.ask_answers(call, text)
            if given and len(given) == len(questions):
                out.append(dict(line, type="user", origin={"kind": "human"}, sourceToolAssistantUUID=asked_in, message={"role": "user", "content": []},
                                toolUseResult={"answers": {str(q.get("question") or ""): a for q, (a, _) in zip(questions, given)}}))
    return out


def mirror(cid, log):
    """Build the copy of conversation CID from the host's LOG; its path."""
    if not CID.fullmatch(str(cid)):
        raise ValueError("no conversation id")
    data = "".join(json.dumps(e, ensure_ascii=False) + "\n" for e in entries(cid, log)).encode("utf-8")
    path = folder() / f"{cid}.jsonl"
    try:
        if path.read_bytes() == data:
            return path
    except OSError:
        pass
    common = _sibling("agy_common").load_base_tool("_common", here=HERE, prefix="_agy_consent_")
    runtime = _sibling("agy_common").load_base_tool("_runtime", here=HERE, prefix="_agy_consent_")
    runtime.ready_state_dir(path.parents[2])
    path.parent.mkdir(parents=True, exist_ok=True)
    common.write_bytes_atomic(path, data)
    return path


def log_of(cid, roots=()):
    """The host's log of a conversation: under ROOTS (brain folders) or the ones Antigravity uses in the user's home."""
    find = _sibling("agy_approval").transcript_for
    for given in ([r for r in roots if r], None):
        if given or given is None:
            path = find({"conversationId": cid}, given)[0]
            if path is not None:
                return path
    return None


def brain_of(log):
    """The brain folder a host log is in, or None."""
    parents = pathlib.Path(log).parents
    return parents[3] if len(parents) > 3 and parents[1].name == ".system_generated" else None


def _claude_code():
    """The base consent.py as it reads Claude Code's lines, with no platform reader: a project may be opened there too."""
    if "claude" not in _MODULES:
        module = _sibling("agy_common").load_base_tool("consent", here=HERE, prefix="_agy_consent_own_")
        module._READER[:] = [None]
        _MODULES["claude"] = module
    return _MODULES["claude"]


def spoken(entry):
    if not isinstance(entry, dict):
        return None
    if not str(entry.get("uuid") or "").startswith("agy-"):
        return _claude_code().spoken(entry)
    if entry.get("type") != "user":
        return None
    out = {"id": entry["uuid"], "sure": True, "at": entry.get("timestamp")}
    answers = (entry.get("toolUseResult") or {}).get("answers")
    if answers:
        return dict(out, text="\n".join(f"{q} -> {a}" for q, a in answers.items()), card=True)
    text = "\n".join(p.get("text") or "" for p in entry["message"]["content"]).strip()
    return dict(out, text=text) if text else None


def transcript_of(session):
    log = log_of(session)
    return mirror(session, log) if log else None


def trusted(book, roots=()):
    """True when BOOK (a consent record) cites the copy of its own conversation; the copy is rebuilt from the host's log now."""
    try:
        cid = str(book.get("session"))
        log = log_of(cid, roots) if CID.fullmatch(cid) else None
        return log is not None and mirror(cid, log).resolve() == pathlib.Path(book["transcript"]).resolve()
    except Exception:  # noqa: BLE001 - a conversation that cannot be rebuilt is no evidence
        return False


def has_user(log):
    ap = _sibling("agy_approval")
    with open(log, encoding="utf-8", errors="replace") as fh:
        for line in fh:
            if ap.USER_STEP[0] not in line:
                continue
            try:
                step = json.loads(line)
            except ValueError:
                continue
            if isinstance(step, dict) and (step.get("source"), step.get("type")) == ap.USER_STEP:
                return True
    return False

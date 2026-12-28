#!/usr/bin/env python3
"""Antigravity conversations for the base tools/consent.py and tools/heard.py (6.0.0, KI-351, KI-372, KI-375).

The base reads a conversation as one JSON object a line, each with an id of its own, one file per conversation, all in one
folder. An Antigravity log (`<brain>/<conversation id>/.system_generated/logs/transcript.jsonl`) has none of the three: a step
has only a number, every file has the same name, and the answer to an ask_question lies in another step than its question.
So this module writes a copy in the shape the base reads:

  mirror(cid, log)        <state>/agy/projects/<conversation id>.jsonl, always built from the host's log and never from an
                          older copy, so a copy somebody edited is gone at the next look; the file is left alone when nothing
                          changed. A line: what the user typed, his ask_question answer, the agent's text, its tool calls
                          under the base names and what came back (6.0.0: stop_gate and hook_guard read those too)
  spoken(entry)           base contract: {"id", "text", "sure", "at"} when a line is something the user said or chose, else None.
                          A line whose id does not begin with agy- is Claude Code's: the base's own reading judges it (6.0.0)
  calls_of(entry)         base contract: the tool calls and what came back in a line
  transcript_of(session)  base contract: the fresh copy of this conversation, found by its id; None when there is no log. A command the agent
                          runs is in the host's sandbox, which shuts the log of every other conversation (KI-586): then the copy this project
                          has is shown. That is for writing down only: what may run is judged by the guard, outside the sandbox (STRICT)
  same_host(kept, source) base contract: are both files copies of conversations this PC's Antigravity keeps, each built anew just now
  scope_home(source)      base contract: beside the host's own conversations, so a standing yes is found from every project (6.1.0, KI-535)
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
import os
import pathlib
import re
import tempfile
import time
import urllib.parse

HERE = pathlib.Path(__file__).resolve().parent
READS_ONLY = {"view_file", "read_file", "view_file_outline", "view_code_item", "list_dir", "grep_search", "find_by_name"}
CID = re.compile(r"[0-9A-Za-z_-]{8,}")
SAID_MOST = 20_000  # characters of one tool answer in the copy: what the base looks at
MADE = re.compile(r"^(?:Created file|File created)\b", re.M)  # the host's answer to a file tool that made a new file
# the host's own message when a command that went on in the background ends; <step>: the step_index of the call's result
ENDED = re.compile(r'content=Task id "(?P<cid>[\w-]+)/task-(?P<step>\d+)" finished with result:(?P<said>.*)', re.S)
# base worth(): one of these stands in every line spoken() can read (this copy's lines and Claude Code's); the rest is not parsed
WORTH = (b'"type": "user"', b'"type":"user"', b'"role": "user"', b'"role":"user"', b'"queued_command"', b'"queue-operation"')
_MODULES = {}
STRICT = []  # filled in by the guard: a log that cannot be opened is no conversation then
ROOTS = []  # brain folders besides the ones in the home of the user: the guard fills in the one the host named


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


def is_copy(path):
    """Is this the name of a copy, of this DIRECTOR folder or of another project's (6.1.0, KI-565: two repositories in one conversation)?"""
    path = pathlib.Path(path).resolve()
    top = path.parents[2] if len(path.parents) > 2 else path
    return path.parent == folder().resolve() or path.parts[-3:-1] == ("agy", "projects") and (
        top.name == ".dw_state" or top.parent == pathlib.Path(tempfile.gettempdir()).resolve() and top.name.startswith("dw-agy-"))


def step_id(cid, step):
    return f"agy-{re.sub(r'[^0-9A-Za-z]', '', cid)[:8]}-{step.get('step_index')}"


def entries(cid, log, tools=True):
    """The lines of the copy of conversation CID, one at a time."""
    return lines_of(cid, _sibling("agy_common").HostSteps(log), tools)


def lines_of(cid, steps, tools=True):
    """The host's steps in the shape the base reads, in the order of the log. TOOLS: also the tool calls with what came back, under the base
    names (stop_gate, hook_guard: what was made, changed, run); else only what was said. A command that goes on in the background says so
    and ends with the host's own message (task-<step> finished)."""
    ap, common, guard, audit = _sibling("agy_approval"), _sibling("agy_common"), _sibling("agy_guard_main"), _sibling("agy_audit")
    kinds, answered, running = getattr(steps, "kinds", None), {}, {}
    for at in range(len(steps)):
        kind = kinds[at] if kinds else None
        if kind == "GENERIC" and at not in answered:  # what a tool said is read with the call it belongs to
            continue
        step = steps[at]
        if not isinstance(step, dict) or not isinstance(step.get("step_index"), int):
            continue
        text = step.get("content") if isinstance(step.get("content"), str) else ""
        line = {"uuid": step_id(cid, step), "timestamp": step.get("created_at")}
        if (step.get("source"), step.get("type")) == ap.USER_STEP:
            said, held = ap.user_text(text).strip(), attached(step)
            if said or held:
                yield dict(line, type="user", origin={"kind": "human"}, message={"role": "user", "content": [*([{"type": "text", "text": said}] if said else []), *held]})
        elif step.get("type") == "PLANNER_RESPONSE" and step.get("source") == "MODEL":
            calls = [c for c in step.get("tool_calls") or [] if isinstance(c, dict)]
            parts, back = [{"type": "text", "text": text}] if text.strip() else [], []
            results = ap._results_of(steps, at, calls) if tools or any(c.get("name") == "ask_question" for c in calls) else []
            for k, call in enumerate(calls):
                result, ident = results[k] if k < len(results) else None, f"{line['uuid']}-{k}"
                if call.get("name") == "ask_question":
                    parts.append({"type": "tool_use", "id": ident, "name": "ask_question", "input": {"questions": ap._questions(call)}})
                    if result is not None:
                        answered[at + 1 + k] = (call, line["uuid"])
                    continue
                past = guard._normalize_call({"toolCall": call})[0] if tools else None
                if past is None:
                    if not tools and call.get("name") not in READS_ONLY:
                        parts.append({"type": "tool_use", "id": ident, "name": str(call.get("name")), "input": common.parse_raw_args(call)})
                    continue
                given, shell = past["tool_input"], past["tool_name"] in ("Bash", "PowerShell")
                parts.append({"type": "tool_use", "id": ident, "name": past["tool_name"], "input": given})
                if result is None:
                    continue
                told = result.get("content") if isinstance(result.get("content"), str) else ""
                outcome = audit.classify_step_outcome(result.get("status"), told, is_shell=shell)
                if outcome == ("result", "running"):
                    # end_unknown (KI-638): the host does say when it ends, but at a stop nothing here can show the user that it still runs: work that was
                    # only begun to be checked is held as before, not let go in silence
                    given.update(run_in_background=True, end_unknown=True)
                    running[str(result.get("step_index"))] = ident
                bad = outcome[0] == "failure" or outcome[1] == "unverified" and shell
                more = {"type": "create"} if past["tool_name"] == "Write" and MADE.search(told[:600]) else {}
                back.append(dict(line, uuid=f"{ident}-said", timestamp=result.get("created_at"), type="user", toolUseResult=more, message={
                    "role": "user", "content": [{"type": "tool_result", "tool_use_id": ident, "is_error": bad, "content": told[:SAID_MOST]}]}))
            if parts:
                folder = next((str(a[k]) for a in (common.parse_raw_args(c) for c in calls) for k in ("Cwd",) if a.get(k)), None)
                yield dict(line, type="assistant", **({"cwd": folder} if folder else {}), message={"role": "assistant", "content": parts})
            yield from back
        elif at in answered:
            call, asked_in = answered.pop(at)
            questions, given = ap._questions(call), ap.ask_answers(call, text)
            if given and len(given) == len(questions):
                yield dict(line, type="user", origin={"kind": "human"}, sourceToolAssistantUUID=asked_in, message={"role": "user", "content": []},
                           toolUseResult={"answers": {str(q.get("question") or ""): a for q, (a, _) in zip(questions, given)}})
        elif (step.get("source"), step.get("type")) == ("SYSTEM", "CHECKPOINT"):  # 6.1.0 (KI-517): the host's compaction; the base says again then what it says once
            yield dict(line, type="system", subtype="compact_boundary")
        elif tools and step.get("source") == "SYSTEM":
            ended = ENDED.search(text)
            ident = running.pop(ended.group("step"), None) if ended and ended.group("cid") == str(cid) else None
            if ident:
                code = common.exit_code_from(ended.group("said")[:2000])
                yield dict(line, type="queue-operation", operation="ended", content=f"<task-notification><tool-use-id>{ident}</tool-use-id>"
                           f"<status>{'completed' if code == 0 else 'failed'}</status>exit code {code}</task-notification>")


def attached(step):
    """6.1.0 (KI-538): what the user attached to this message, by the host's own `media` list: a picture, or another file by its name."""
    out = []
    for one in step.get("media") if isinstance(step.get("media"), list) else ():
        if isinstance(one, dict):
            name = str(one.get("uri") or "").replace("\\", "/").rpartition("/")[2]
            out.append({"type": "image"} if str(one.get("mime_type")).startswith("image/") else {"type": "document", "title": urllib.parse.unquote(name)[:120]})
    return out


def mirror(cid, log, path=None):
    """Build the copy of conversation CID from the host's LOG, a line at a time; its path. PATH: a copy another project has (is_copy)."""
    if not CID.fullmatch(str(cid)):
        raise ValueError("no conversation id")
    path = pathlib.Path(path) if path else folder() / f"{cid}.jsonl"
    _sibling("agy_common").load_base_tool("_runtime", here=HERE, prefix="_agy_consent_").ready_state_dir(path.parents[2])
    path.parent.mkdir(parents=True, exist_ok=True)
    handle, fresh = tempfile.mkstemp(prefix=f"{cid[:40]}.", suffix=".tmp", dir=path.parent)
    try:
        with os.fdopen(handle, "wb") as out:
            for entry in entries(cid, log):
                out.write(json.dumps(entry, ensure_ascii=False).encode("utf-8", "replace") + b"\n")
        if not _same(fresh, path):
            _replace(fresh, path)
    finally:
        pathlib.Path(fresh).unlink(missing_ok=True)
    return path


def _same(one, other):
    try:
        if os.path.getsize(one) != os.path.getsize(other):
            return False
        with open(one, "rb") as a, open(other, "rb") as b:
            while True:
                left, right = a.read(1 << 20), b.read(1 << 20)
                if left != right:
                    return False
                if not left:
                    return True
    except OSError:
        return False


def _replace(fresh, path):
    """os.replace; on Windows another reader may hold the copy for a moment."""
    for wait in (0.02, 0.05, 0.1, 0.2, 0.4, 0):
        try:
            return os.replace(fresh, path)
        except PermissionError:
            if not wait:
                raise
            time.sleep(wait)


def log_of(cid, roots=()):
    """The host's log of a conversation: under ROOTS (brain folders) or the ones Antigravity uses in the user's home."""
    find = _sibling("agy_approval").transcript_for
    for given in ([r for r in (*roots, *ROOTS) if r], None):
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
    if entry.get("type") != "user" or (entry.get("origin") or {}).get("kind") != "human":
        return None
    out = {"id": entry["uuid"], "sure": True, "at": entry.get("timestamp")}
    answers = (entry.get("toolUseResult") or {}).get("answers")
    if answers:
        return dict(out, text="\n".join(f"{q} -> {a}" for q, a in answers.items()), card=True)
    content = entry["message"]["content"]
    text = "\n".join(p.get("text") or "" for p in content).strip()
    files = [p["title"] for p in content if p.get("type") == "document"]
    if files and not text and not _claude_code().pictures(content):
        text = f"（這一則只有附檔，沒有字：{'、'.join(files)}；請自己打開看）"
    out = _claude_code().with_pictures(dict(out, text=text), content)  # 6.1.0 (KI-538): a message of pictures alone is his too
    return out if out["text"] else None


def calls_of(entry):
    """The tool calls and answers a line holds: the copy and Claude Code's own lines have the same form, so the base's reading is right for both."""
    return _claude_code().parts(entry)


def transcript_of(session):
    log = log_of(session)
    try:
        return mirror(session, log) if log else None
    except PermissionError:
        kept = folder() / f"{session}.jsonl"
        if STRICT or not CID.fullmatch(str(session)) or not kept.is_file():
            raise
        return kept


def rebuilt(path, roots=()):
    """Is PATH the copy of a conversation this host keeps? It is built anew from the host's log first, so what somebody wrote into it is gone."""
    path = pathlib.Path(path)
    if not CID.fullmatch(path.stem) or not is_copy(path) or not path.is_file():
        return False
    log = log_of(path.stem, roots)
    return log is not None and mirror(path.stem, log, path.resolve()).is_file()


def same_host(kept, source):
    try:
        return all(rebuilt(p) if is_copy(p) else _claude_code().same_host(kept, source) for p in {str(kept), str(source)})
    except Exception:  # noqa: BLE001 - a conversation that cannot be rebuilt is no evidence
        return False


def scope_home(source):
    brain = brain_of(log_of(pathlib.Path(source).stem) or "-") if is_copy(source) else None
    return brain.parent / "dw-scopes" if brain else _claude_code().scope_home(source)


def trusted(book, roots=()):
    """True when BOOK (a consent record) cites the copy of its own conversation; the copy is rebuilt from the host's log now."""
    try:
        return pathlib.Path(book["transcript"]).stem == str(book.get("session")) and rebuilt(book["transcript"], roots)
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

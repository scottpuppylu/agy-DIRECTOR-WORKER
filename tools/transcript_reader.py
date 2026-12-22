"""Read a host transcript as plain messages and tool calls (DIRECTOR-WORK 5.0.0, S4: KI-239, KI-253).

One shape for every platform, so the tools that read a transcript (spec_gate approve --from-chat, transcript_audit
blind, the rule hints) do not each parse a host format:

  read_messages(source, reader=None) -> [{"role", "content", "timestamp", "kind", "meta"}]
      role  user | assistant | tool | system
      kind  text | question_answer | option_pick | tool_result | system
  is_user(msg) -> bool          the user's own words (KI-253, 總監 ruling 7)
  tool_calls(source, reader=None) -> [{"name", "input", "timestamp", "meta"}]
  load_reader(name_or_path)     None or "claude": this module; else a platform reader module

The built-in reader reads Claude Code JSONL ({"type", "message": {"role", "content"}, "timestamp"} lines) and plain
{"role", "content"} lines. What it calls what:
  - a user line's typed text -> user / text. <system-reminder> blocks are dropped. A line whose text is only what the
    host put there (<task-notification>, <command-name> and the other slash-command blocks, "[Request interrupted by
    user]") stays user / text with meta.host = true, so is_user says no;
  - 6.0.0 KI-351: what the user types while the agent works is no user line but an attachment (queued_command) whose
    origin is human -> user / text (meta.queued); one of another session or of a background task is left out;
  - a user line whose origin is written and is not human (another session, a task) -> user / text with meta.host;
    an api-request-blob is a copy of a request and never read;
  - isMeta lines and side chains (a subagent's prompt and its turns, meta.sidechain) -> system / system; so is the
    summary the host writes when it compacts a conversation (isCompactSummary, KI-320): the agent wrote it, not the user;
  - a tool_result -> tool / tool_result (meta.tool_use_id, meta.is_error); so is the text of a user line that carries
    toolUseResult (tool output the host wrote as a user line);
  - an assistant line's text -> assistant / text; an AskUserQuestion tool_use -> assistant / text holding the question
    and every option the agent wrote (meta.question_id, meta.questions): the agent's options are its own words;
  - the answer to that AskUserQuestion (the tool_result with its id, not an error): each answer the user picked that
    is one of the options -> user / option_pick, content = the option's label (meta.question, meta.option,
    meta.description, meta.options); an answer typed in the box ("Other") -> user / question_answer. A multiSelect
    answer is split on ", " only when every piece is an option. Notes the user added to a pick -> question_answer.
Every message and tool call carries meta.seq, the index of its line among the transcript's JSON object lines, so a
caller can put messages and tool calls in one order.

is_user(msg): role user, kind text / question_answer / option_pick, not meta.host, content not empty. The scope of an
option_pick is the option it names and no more (spec_gate approve checks the card's words against that option).

A platform reader is a .py file (a path, or a name looked up as tools/<name>.py, then as a module on sys.path) with
read_messages(source) giving this shape. It may also give is_user(msg), tool_calls(source), TOOL_MAP ({platform tool
name: Read / Glob / Grep / Write / Edit / ...}) and PATH_FIELDS (input fields holding a path); the defaults are this
module's. A reader without read_messages, or one that cannot be loaded -> ReaderError.

Limits: the Claude Code format is not documented; the AskUserQuestion answer is read from toolUseResult.answers and,
failing that, from the result text ("question"="answer"). Standard library only; reads the transcript, writes nothing.
"""
import datetime
import importlib.util
import json
import pathlib
import re

ROLES = ("user", "assistant", "tool", "system")
KINDS = ("text", "question_answer", "option_pick", "tool_result", "system")
USER_KINDS = ("text", "question_answer", "option_pick")
QUESTION_TOOLS = ("AskUserQuestion",)  # the Claude Code tool whose answer the user picks or types
TOOL_MAP = {}  # Claude Code names are already the base names
PATH_FIELDS = ("file_path", "path", "notebook_path")
REMINDER = re.compile(r"<system-reminder>.*?</system-reminder>", re.S)
# 5.0.0 KI-223: what the host puts in a user line that the user did not type
HOST_BLOCKS = re.compile(r"<(task-notification|command-name|command-message|command-args|local-command-stdout|"
                         r"local-command-stderr|local-command-caveat)>.*?</\1>|\[Request interrupted by user[^\]]*\]",
                         re.S)
ANSWER_TEXT = re.compile(r'"((?:[^"\\]|\\.)*)"="((?:[^"\\]|\\.)*)"')


class ReaderError(Exception):
    """A reader that cannot be loaded or has no read_messages."""


def lines_of(source):
    """The JSON object lines of a transcript: a path, a list of dicts, or JSONL text with newlines. OSError /
    UnicodeDecodeError go to the caller (a transcript that cannot be read is the caller's verdict)."""
    if isinstance(source, (list, tuple)):
        return [entry for entry in source if isinstance(entry, dict)]
    if isinstance(source, bytes):
        text = source.decode("utf-8-sig")
    elif isinstance(source, str) and "\n" in source:
        text = source
    else:
        text = pathlib.Path(source).read_bytes().decode("utf-8-sig")
    entries = []
    for raw in text.splitlines():
        try:
            entry = json.loads(raw)
        except ValueError:
            continue
        if isinstance(entry, dict):
            entries.append(entry)
    return entries


COMPACT_TAIL = 48 * 1024 * 1024
ROOM, OFTEN_MIN = 80_000, 25  # tokens between the text left after a compaction and the threshold; minutes between two of them


def compactions(path, tail=COMPACT_TAIL):
    """6.0.0 (KI-360): [{"at", "before", "after"}] of the compactions in the last part of a Claude Code transcript: tokens
    when it started and at the first call after it (the summary plus everything that is always loaded)."""
    out = []
    with open(path, "rb") as fh:
        fh.seek(0, 2)
        size = fh.tell()
        fh.seek(max(0, size - tail))
        if size > tail:
            fh.readline()
        waiting = None
        for line in fh:
            if b'"compact_boundary"' in line:
                try:
                    entry = json.loads(line)
                except ValueError:
                    continue
                if entry.get("subtype") == "compact_boundary" and entry.get("timestamp"):
                    waiting = {"at": str(entry["timestamp"]), "before": (entry.get("compactMetadata") or {}).get("preTokens"), "after": None}
                    out.append(waiting)
            elif waiting is not None and b'"usage"' in line:
                try:
                    entry = json.loads(line)
                except ValueError:
                    continue
                usage = (entry.get("message") or {}).get("usage") if isinstance(entry.get("message"), dict) else None
                if usage and not entry.get("isSidechain"):
                    waiting["after"] = sum(int(usage.get(k) or 0) for k in ("input_tokens", "cache_read_input_tokens", "cache_creation_input_tokens"))
                    waiting = None
    return out


def compact_advice(marks):
    """One line when compactions come too often, or None: the last ones are under OFTEN_MIN minutes apart, or less than ROOM
    tokens lie between what stays after a compaction and the threshold. It says which threshold leaves room."""
    marks = [m for m in marks if m.get("before") and m.get("after")][-4:]
    if len(marks) < 3:
        return None
    def when(m):
        return datetime.datetime.fromisoformat(m["at"].replace("Z", "+00:00"))
    middle = lambda values: sorted(values)[len(values) // 2]  # noqa: E731
    gap = middle([(when(b) - when(a)).total_seconds() / 60 for a, b in zip(marks, marks[1:])])
    before, after = middle([m["before"] for m in marks]), middle([m["after"] for m in marks])
    if gap >= OFTEN_MIN and before - after >= ROOM:
        return None
    better = min(1_000_000, max((after + 200_000 + 49_999) // 50_000, before // 50_000 + 1) * 50_000)
    return (f"~ WARN COMPACT_TOO_OFTEN 最近 {len(marks)} 次壓縮約隔 {gap:.0f} 分鐘；壓縮後就有 {after // 1000}K（摘要加固定載入的內容），"
            f"離 {before // 1000}K 的門檻只剩 {max(0, before - after) // 1000}K：把門檻改成約 {better // 1000}K"
            f"（director_work.json 的 window，再跑 setup_project_settings.py --apply），或減少固定載入的內容（docs/04）")


def message_of(entry):
    return entry.get("message") if isinstance(entry.get("message"), dict) else entry


def parts_of(content):
    if isinstance(content, str):
        return [{"type": "text", "text": content}]
    return [part for part in content if isinstance(part, dict)] if isinstance(content, list) else []


def result_text(content):
    if isinstance(content, str):
        return content
    return "\n".join(part.get("text", "") for part in parts_of(content) if part.get("type") == "text")


def msg(role, content, entry, kind, **meta):
    return {"role": role, "content": content, "timestamp": entry.get("timestamp"), "kind": kind, "meta": meta}


def question_text(questions):
    """The AskUserQuestion as the agent wrote it: each question, then each option's label and description."""
    out = []
    for question in questions:
        out.append(str(question.get("question") or ""))
        for option in question.get("options") or []:
            if isinstance(option, dict):
                out.append(f"- {option.get('label') or ''}：{option.get('description') or ''}".rstrip("："))
    return "\n".join(out)


def questions_of(given):
    found = given.get("questions") if isinstance(given, dict) else None
    return [q for q in found if isinstance(q, dict)] if isinstance(found, list) else []


def answers_of(entry, part):
    """{question text: (answer text, notes)} of an AskUserQuestion result line."""
    result = entry.get("toolUseResult")
    answers, notes = {}, {}
    if isinstance(result, dict) and isinstance(result.get("answers"), dict):
        answers = {str(k): str(v) for k, v in result["answers"].items() if isinstance(v, (str, int, float))}
        extra = result.get("annotations") if isinstance(result.get("annotations"), dict) else {}
        notes = {str(k): str(v.get("notes") or "") for k, v in extra.items() if isinstance(v, dict)}
    if not answers:
        text = result_text(part.get("content"))
        answers = {q.replace('\\"', '"'): a.replace('\\"', '"') for q, a in ANSWER_TEXT.findall(text)}
    return {q: (a, notes.get(q, "")) for q, a in answers.items()}


def answer_messages(entry, part, asked, seq):
    """The user's answers to one AskUserQuestion, as option_pick / question_answer messages."""
    out = []
    for text, (answer, notes) in answers_of(entry, part).items():
        question = next((q for q in asked["questions"] if str(q.get("question") or "") == text), None)
        options = [o for o in (question or {}).get("options") or [] if isinstance(o, dict)]
        labels = {str(o.get("label") or ""): o for o in options}
        picks = [answer]
        if (question or {}).get("multiSelect") and answer not in labels:
            pieces = answer.split(", ")
            picks = pieces if all(piece in labels for piece in pieces) else [answer]
        common = {"seq": seq, "tool_use_id": part.get("tool_use_id"), "question": text,
                  "options": [str(o.get("label") or "") for o in options]}
        for pick in picks:
            if pick in labels:
                out.append(msg("user", pick, entry, "option_pick", option=pick,
                               description=str(labels[pick].get("description") or ""), **common))
            elif pick.strip():
                out.append(msg("user", pick, entry, "question_answer", **common))
        if notes.strip():
            out.append(msg("user", notes, entry, "question_answer", notes=True, **common))
    return out


def claude_messages(source):
    """The built-in reader: Claude Code JSONL (and plain role / content lines) as messages."""
    out, asked = [], {}
    for seq, entry in enumerate(lines_of(source)):
        if entry.get("type") == "api-request-blob":
            continue
        attached = entry.get("attachment")
        if entry.get("type") == "attachment" and isinstance(attached, dict):  # KI-351
            origin = attached.get("origin") if isinstance(attached.get("origin"), dict) else {}
            if attached.get("type") == "queued_command" and origin.get("kind") == "human" and not entry.get("isSidechain"):
                out.append(msg("user", result_text(attached.get("prompt")), entry, "text", seq=seq, queued=True))
            continue
        sender = entry["origin"].get("kind") if isinstance(entry.get("origin"), dict) else None
        message = message_of(entry)
        role = message.get("role") or entry.get("type")
        if entry.get("isMeta") or entry.get("isSidechain") or entry.get("isCompactSummary"):  # KI-320
            text = result_text(message.get("content"))
            out.append(msg("system", text, entry, "system", seq=seq, sidechain=bool(entry.get("isSidechain")),
                           was=role))
            continue
        if role == "system":
            out.append(msg("system", result_text(message.get("content")), entry, "system", seq=seq))
            continue
        if role not in ("user", "assistant"):
            continue
        texts = []
        for part in parts_of(message.get("content")):
            kind = part.get("type")
            if kind == "text":
                texts.append(str(part.get("text") or ""))
            elif kind == "tool_use" and role == "assistant" and part.get("name") in QUESTION_TOOLS:
                questions = questions_of(part.get("input"))
                asked[part.get("id")] = {"questions": questions}
                out.append(msg("assistant", question_text(questions), entry, "text", seq=seq,
                               question_id=part.get("id"), questions=questions))
            elif kind == "tool_result" and role == "user":
                known = asked.get(part.get("tool_use_id"))
                if known and not part.get("is_error"):
                    out.extend(answer_messages(entry, part, known, seq))
                out.append(msg("tool", result_text(part.get("content")), entry, "tool_result", seq=seq,
                               tool_use_id=part.get("tool_use_id"), is_error=bool(part.get("is_error"))))
        if not texts:
            continue
        text = REMINDER.sub(" ", "\n".join(texts))
        if role == "user" and "toolUseResult" in entry:  # a tool's output the host wrote as a user line
            out.append(msg("tool", text, entry, "tool_result", seq=seq, tool_use_id=None, is_error=False))
            continue
        if role == "assistant":
            out.append(msg("assistant", text, entry, "text", seq=seq))
            continue
        typed = HOST_BLOCKS.sub(" ", text).strip()
        if typed and sender in (None, "human"):
            out.append(msg("user", text, entry, "text", seq=seq))
        elif text.strip():
            out.append(msg("user", text, entry, "text", seq=seq, host=True))
    return out


def claude_tool_calls(source):
    """The built-in reader's tool calls: every assistant tool_use, in order (meta: seq, id, cwd, sidechain)."""
    out, seen = [], set()
    for seq, entry in enumerate(lines_of(source)):
        message = message_of(entry)
        if entry.get("type") == "api-request-blob" or (message.get("role") or entry.get("type")) != "assistant":
            continue
        for part in parts_of(message.get("content")):
            if part.get("type") != "tool_use" or (part.get("id") is not None and part.get("id") in seen):
                continue
            seen.add(part.get("id"))
            out.append({"name": str(part.get("name")), "input": part.get("input") if isinstance(part.get("input"), dict)
                        else {}, "timestamp": entry.get("timestamp"),
                        "meta": {"seq": seq, "id": part.get("id"), "cwd": entry.get("cwd"),
                                 "sidechain": bool(entry.get("isSidechain"))}})
    return out


def base_is_user(message):
    """KI-253 (ruling 7): the user's own words: what they typed, typed in a question box, or the option they picked."""
    return (isinstance(message, dict) and message.get("role") == "user" and message.get("kind") in USER_KINDS
            and not (message.get("meta") or {}).get("host") and bool(str(message.get("content") or "").strip()))


def is_user(message, reader=None):
    """The base rule; a platform reader's own is_user can only make it stricter."""
    own = getattr(reader, "is_user", None) if reader is not None and reader is not CLAUDE else None
    return base_is_user(message) and (own is None or bool(own(message)))


def read_messages(source, reader=None):
    reader = load_reader(reader)
    if reader is CLAUDE:
        return claude_messages(source)
    return [m for m in reader.read_messages(source) if isinstance(m, dict)]


def tool_calls(source, reader=None):
    """[{"name", "input", "timestamp", "meta"}]; a platform reader's names go through its TOOL_MAP (meta.tool keeps
    the platform's own name)."""
    reader = load_reader(reader)
    if reader is CLAUDE:
        return claude_tool_calls(source)
    own = getattr(reader, "tool_calls", None)
    found = own(source) if own else []
    names = tool_map(reader)
    out = []
    for call in found if isinstance(found, list) else []:
        if not isinstance(call, dict):
            continue
        name = str(call.get("name"))
        meta = dict(call.get("meta") or {}, tool=name)
        out.append({"name": names.get(name, name), "input": call.get("input") if isinstance(call.get("input"), dict)
                    else {}, "timestamp": call.get("timestamp"), "meta": meta})
    return out


def tool_map(reader):
    found = getattr(reader, "TOOL_MAP", None)
    return {str(k): str(v) for k, v in found.items()} if isinstance(found, dict) else {}


def path_fields(reader):
    found = getattr(reader, "PATH_FIELDS", None)
    return tuple(str(f) for f in found) if isinstance(found, (list, tuple)) and found else PATH_FIELDS


class BuiltIn:
    """The built-in Claude reader as a reader object (what load_reader gives for None / "claude")."""
    name = "claude"
    TOOL_MAP = TOOL_MAP
    PATH_FIELDS = PATH_FIELDS

    @staticmethod
    def read_messages(source):
        return claude_messages(source)

    @staticmethod
    def tool_calls(source):
        return claude_tool_calls(source)

    @staticmethod
    def is_user(message):
        return base_is_user(message)


CLAUDE = BuiltIn()


def load_reader(name_or_path=None):
    """The built-in reader (CLAUDE) for None / "claude"; else a platform reader module (a .py path, tools/<name>.py, or a module
    name). ReaderError when it cannot be loaded or has no read_messages."""
    if name_or_path is None or name_or_path is CLAUDE or (isinstance(name_or_path, str) and name_or_path in (
            "claude", "")):
        return CLAUDE
    if not isinstance(name_or_path, (str, pathlib.PurePath)) and callable(getattr(name_or_path, "read_messages", None)):
        return name_or_path
    text = str(name_or_path)
    path = pathlib.Path(text)
    if path.suffix != ".py":
        local = pathlib.Path(__file__).with_name(f"{text}.py")
        path = local if re.fullmatch(r"[A-Za-z_][A-Za-z0-9_]*", text) and local.is_file() else path
    try:
        if path.suffix == ".py":
            if not path.is_file():
                raise ReaderError(f"reader {text}: no such file")
            spec = importlib.util.spec_from_file_location(f"dw_reader_{path.stem}", path)
            module = importlib.util.module_from_spec(spec)
            spec.loader.exec_module(module)
        else:
            module = importlib.import_module(text)
    except ReaderError:
        raise
    except Exception as error:  # a reader that does not load is the caller's refusal, never a crash
        raise ReaderError(f"reader {text}: cannot load ({type(error).__name__}: {error})") from None
    if not callable(getattr(module, "read_messages", None)):
        raise ReaderError(f"reader {text}: has no read_messages(source)")
    return module


USAGE_KEYS = ("input_tokens", "cache_creation_input_tokens", "cache_read_input_tokens", "output_tokens")


def usage_number(value):
    """A usage value as a count: a non-negative number, else None (the caller counts it as 0 and says partial)."""
    return value if isinstance(value, (int, float)) and not isinstance(value, bool) and value >= 0 else None


def claude_usage_calls(source):
    """5.0.0 KI-190: the model calls of a Claude Code transcript, one per message id (its lines merged: the usage on
    one line, the tool calls on the next; each usage value is the largest seen)."""
    calls, by_id = [], {}
    for seq, entry in enumerate(lines_of(source)):
        if entry.get("type") != "assistant":
            continue
        message = message_of(entry)
        mid = message.get("id") or entry.get("requestId") or entry.get("uuid") or f"line-{seq}"
        tools = [{"name": str(part.get("name", "")), "input": part.get("input") if isinstance(part.get("input"), dict)
                  else {}} for part in parts_of(message.get("content")) if part.get("type") == "tool_use"]
        raw = message.get("usage") if isinstance(message.get("usage"), dict) else {}
        call = by_id.get(mid)
        if call is None:
            call = by_id[mid] = {"id": mid, "timestamp": entry.get("timestamp"), "model": message.get("model"),
                                 "usage": {key: 0 for key in USAGE_KEYS}, "tools": [],
                                 "meta": {"seq": seq, "sidechain": bool(entry.get("isSidechain")), "partial": []}}
            calls.append(call)
        call["tools"] += tools
        call["model"] = call["model"] or message.get("model")
        for key in USAGE_KEYS:
            value = usage_number(raw.get(key, 0))
            if value is None:
                call["meta"]["partial"].append(key)
            else:
                call["usage"][key] = max(call["usage"][key], value)
    return calls


def usage_calls(source, reader=None):
    """5.0.0 KI-190: [{"id", "timestamp", "model", "usage": {input_tokens, cache_creation_input_tokens,
    cache_read_input_tokens, output_tokens}, "tools": [{"name", "input"}], "meta": {"sidechain", "partial"}}].
    A platform reader gives these with usage_calls(source) (its tool names go through its TOOL_MAP); one without it
    -> ReaderError (its transcripts carry no usage this reader can give: the caller says NO_DATA, never 0)."""
    reader = load_reader(reader)
    if reader is CLAUDE:
        return claude_usage_calls(source)
    own = getattr(reader, "usage_calls", None)
    if not callable(own):
        raise ReaderError(f"reader {getattr(reader, '__name__', reader)}: has no usage_calls(source)")
    names, out = tool_map(reader), []
    for call in own(source) or []:
        if not isinstance(call, dict):
            continue
        raw = call.get("usage") if isinstance(call.get("usage"), dict) else {}
        usage, partial = {}, []
        for key in USAGE_KEYS:
            value = usage_number(raw.get(key, 0))
            usage[key] = value or 0
            partial += [key] if value is None else []
        tools = [{"name": names.get(str(t.get("name")), str(t.get("name"))),
                  "input": t.get("input") if isinstance(t.get("input"), dict) else {}}
                 for t in call.get("tools") or [] if isinstance(t, dict)]
        meta = dict(call.get("meta") or {})
        meta.update(sidechain=bool(meta.get("sidechain")), partial=partial)
        out.append({"id": call.get("id"), "timestamp": call.get("timestamp"), "model": call.get("model"),
                    "usage": usage, "tools": tools, "meta": meta})
    return out

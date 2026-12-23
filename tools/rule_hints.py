"""Reminders for the process rules (5.0.0 L5: KI-176, 178, 179, 180, 181, 182, 183, 185). They only remind: nothing
here blocks, asks or changes a tool call.

  rule_hints.for_event(event, payload, repo, *, state_dir=None, audit=None, now=None) -> list[str]

event is "Stop", "PostToolUse" or "PreToolUse"; payload is the hook input (session_id, tool_name, tool_input,
transcript_path); the answer is the `HINT <id>: <text>` lines to send (hints.hint: one line each, at most once a
round). A call that triggers nothing reads no big file and returns [] (the hook prints nothing: 0 tokens). B3W hooks
it into stop_gate.py (Stop), audit_log.py (PostToolUse) and hook_guard.py (PreToolUse, reminders only).

6.0.0 (KI-359): a text for the Stop event is shown to the user by some platforms and never reaches the agent, so the
reminders of Stop hooks and of the project's lists wait in notices.py and are handed out here, before or after a tool call.

A round is the work between two Stop events of a session, or ROUND_HOURS without one (6.0.0, KI-359: a project may have no
Stop hook): the small counters of a round (messages sent, files
edited, DISPATCH lines, dup checks) live in <state_dir>/rule_hints_rounds.json, and each Stop closes the round.
state_dir defaults to <repo>/.dw_state.

  id      KI    when                                                       event
  H-176   176   a CHECK_AT <time> <item> line of the director log is due and no CHECKED <item> line follows
                (once a day: each Stop is a new round)                                                 Stop
  H-178S  178   start_session in a round the PO did not open (a session message or an event started it)       PreToolUse
  H-178M  178   more than message_limit (8) messages sent to other sessions in one round       PostToolUse, Stop
  H-179   179   a record file (RESUME_STATE*, *LOG*.md) just written holds a time later than now       PostToolUse
  H-180P  180   a director session (runtime.roles) edited files this round and wrote no DISPATCH          Stop
  H-180D  180   a DISPATCH line written in a round with no `dispatch_check.py --dup` run                   PostToolUse
  H-181   181   a heavy build / capture command (heavy_patterns) with no live GO line on the go_board      PreToolUse
  H-182   182   an Agent / Task prompt without the project's language (language.user of director_work.json)
                                                                                                     PreToolUse
                (5.0.0 C4B B2: a variant adds its own subagent tools in adapters/<x>/VARIANT.json `agent_tools`, a
                list of {"tool": NAME, "prompt_field": FIELD or [FIELD, ...]}, e.g. Codex spawn_agent reads
                `message`; Agent / Task reading `prompt` always count; agent_tools(problems) lists bad entries)
  H-183   183   a PO_PENDING*.md line just written that the Director may decide alone (docs/06b list)      PostToolUse
  H-185   185   an action that was approved before (approvals.json, consent.py): cite the approval; the same kind of action
                beyond its scope: H-185S, the approval does not extend                                 PreToolUse
  H-343   343   the user's new message is much like a correction on record (said by lang_check.py --hook prompt)
  H-344   344   work handed over with no order named and no have_it.py look this round                  PreToolUse
  H-355   355   the text said before this tool call is not in the project's language                   PostToolUse
  H-403   403   a design or decision was just changed (design_files, design_min characters or more, or a new DD row; by an edit or by a
                command) and nothing was asked outside since the user last spoke (LOOK_HOURS at most): once a day for one file        PostToolUse
  H-420   420   director_work.json was just written and a file its project_rules name gives nothing when read     PostToolUse
  H-405   405   an order was handed out this round and dispatch_check.py --order never ran on it                     Stop
  H-177   177   (5.0.0 C3W hook #4) an IN_FLIGHT row of resume_file whose process is gone and done file missing
                (proc_tree.interrupted_hint); once a session for the same text, also from resume_inject       Stop

Settings: runtime.hints of director_work.json (<repo>/ or <repo>/DIRECTOR/): message_limit, go_board, heavy_patterns,
approval_patterns, self_decide, director_log, resume_file (RESUME_STATE.md), off (ids turned off: the legal way out of a reminder). Unset go_board,
no language block or no director role: those reminders stay silent.

Approvals (KI-185): record_approval(state_dir, action, words, scope, source, audit=None, session_id=None) keeps the
user's exact words (masked, <= 200 characters) and scope in <state_dir>/approvals.json and, with audit, one audit line
kind=rule_override (reason = source, result {"status": "override", "scope", "action", "words"}).
5.0.0 C3W (R-4, agentic-sop outcome.go): an approval names the items it settles (`items`: KI-..., WO-..., TODO-...,
OD-..., DD-...; given, or read from the scope and action). approval_covers(state_dir, item) is the approvals that name
the item; an item no approval names is not approved. An approval naming no item is kept and gets
`~ WARN APPROVAL_NO_ITEMS` (recorded, never blocked).

Transcript (KI-178): read_messages(path, tail_bytes) gives the S4 shape [{"role","content","timestamp","kind","meta"}]
through transcript_reader.py (5.0.0 C3W hook #6); is_user() is the reader's, plus host event tags it does not mark.

Hooks (5.0.0 C3W hook #1): hook_lines(event, payload, repo, ...) is for_event for a hook entry: any error gives [],
so a reminder can never change what the hook decides. stop_gate.py (Stop), audit_log.py append (PostToolUse) and
hook_guard.py --hook pre-tool (PreToolUse) call it once each; resume_inject.py calls resume_hint() (hook #4).

CLI:
  rule_hints.py event EVENT --repo DIR [--payload FILE|-] [--state-dir DIR] [--audit LOG] [--now ISO]
  rule_hints.py approve --action TEXT --words TEXT --scope TEXT --source TEXT [--state-dir DIR] [--audit LOG]
  rule_hints.py po-pending FILE [--self-decide JSON]        `~ WARN PO_PENDING_SELF file:line <case>` (status_gen)
  rule_hints.py check-at ITEM [--at ISO]                     the CHECK_AT lines (24h, 7d) for a setting change
"""
import argparse
import datetime
import hashlib
import importlib.util
import json
import os
import pathlib
import re
import sys

TOOLS = pathlib.Path(__file__).resolve().parent
ROUNDS = "rule_hints_rounds.json"
APPROVALS = "approvals.json"
TAIL_BYTES = 262144
ROUND_HOURS = 2
BLOCK_RULES = []  # reminders only
DEFAULTS = {
    "message_limit": 8,
    "go_board": None,
    "director_log": None,
    "resume_file": "RESUME_STATE.md",
    "heavy_patterns": [r"\bUnity(?:\.exe)?\b.*\s-batchmode\b", r"\bblender(?:\.exe)?\b.*\s(?:-b|--background)\b",
                       r"\bbvqa_render\.py\b", r"\b\w*capture\w*\.py\b"],
    "approval_patterns": [r"^\s*git\s+push\b", r"^\s*gh\s+(?:release|repo\s+(?:create|edit|delete)|pr\s+merge)\b",
                          r"^\s*(?:npm|pnpm|yarn)\s+publish\b", r"^\s*twine\s+upload\b", r"^\s*firebase\s+deploy\b",
                          r"^\s*vercel\b"],
    # KI-403: what counts as a design or a decision is the kind of file, not its words
    "design_files": [r"(?:^|/)DECISION_REGISTER[^/]*\.md$", r"(?:^|/)[^/]*(?:DESIGN|PLAN|PROPOSAL|設計|計劃|計畫|方案)[^/]*\.md$", r"(?:^|/)adr/[^/]+\.md$"],
    "design_min": 300,
    # docs/06b 總監自決清單: the cases the Director decides alone (reversible); words that send a line to the PO anyway
    "self_decide": {"cases": {"修正輪數或卡關": r"輪數|卡關|根因研究",
                              "技術方案選一個": r"方案\s*[ＡＢＣA-Z一二三]?\s*(?:還是|或|選)|選哪個方案|技術方案",
                              "門檻做不到": r"門檻.*(?:做不到|達不到|改量法|拆)",
                              "工單改版、拆單、補救單": r"工單.*(?:改版|拆單|補救)|拆單|補救單",
                              "外部研究範圍": r"外部研究|研究範圍|要不要研究",
                              "測試不穩、CI 逾時": r"測試不穩|flaky|CI\s*逾時|CI\s*timeout",
                              "新增自動行為": r"自動行為|預設開啟|預設關閉"},
                    "po_only": r"刪除|刪檔|公開|發布|付費|購買|使用者層|帳號|密碼|push"},
    "off": [],
}
SEND_TOOLS = re.compile(r"^(?:SendMessage|mcp__.*send_message)$")
START_TOOLS = re.compile(r"^(?:mcp__.*start_session)$")
AGENT_TOOLS = re.compile(r"^(?:Agent|Task)$")  # the default subagent tools; agent_tools() adds the variants' own
AGENT_PROMPT_FIELD = "prompt"
_AGENT_TABLE = {}  # tools folder -> {tool name: (prompt fields)}, read once a process
WRITE_TOOLS = re.compile(r"^(?:Write|Edit|MultiEdit|NotebookEdit|apply_patch|mcp__.*(?:write|edit|create_file)\w*)$")
RECORD_FILE = re.compile(r"(?:^|/)[^/]*(?:RESUME|(?<![a-z])LOG)[^/]*\.md$", re.I)  # not CHANGELOG / BLOG
PO_PENDING = re.compile(r"(?:^|/)PO_PENDING[^/]*\.md$", re.I)
DISPATCH = re.compile(r"(?m)^(?:[^|`\n]*\|[ \t]*)?DISPATCH[ \t]+WO-")
DISPATCHED = re.compile(r"(?m)^(?:[^|`\n]*\|[ \t]*)?DISPATCH[ \t]+(WO-[\w.-]*\w)")
LOOK_RUN = re.compile(r"\bhave_it(?:\.py)?\b")
ORDER_NAMED = re.compile(r"\b[A-Z]{2,}(?:-[A-Za-z]+)*-\d+|orders[\\/]|已有的東西|專案裡已經有的")
READ_ONLY_AGENTS = re.compile(r"(?i)explore|plan|review|guide|fetch|search")
MD_NAMED = re.compile(r"[^\s\"'<>|;&()=,]+\.md\b")
# asking how others do it: a search or a page fetched; driving a browser, a health check of a local server and `gh api` are other work
OUTSIDE = re.compile(r"^(?:WebSearch|WebFetch|web_search|web_fetch)$|^mcp__.*__(?:web_?(?:search|fetch)\w*|search_\w*doc\w*|search_repo|deep_?research\w*)$", re.I)
OUTSIDE_RUN = re.compile(r"\bgh\s+(?:search|repo\s+(?:view|clone))\b|\bgit\s+clone\s+(?:-\S+\s+)*https?://")
LOOK_HOURS, LOOK_BYTES = 6, 12_000_000
DUP_RUN = re.compile(r"\bdispatch_check(?:\.py)?\b.*\s--dup\b")
CHECK_AT = re.compile(r"^\s*(?:[-*|]\s*)?CHECK_AT\s+(\S+)\s+(\S+)")
CHECKED = re.compile(r"^\s*(?:[-*|]\s*)?(?:CHECKED|REVIEWED)\s+(\S+)")
GO_LINE = re.compile(r"^\s*GO\s+\S+\s+.*?(\d{4}-\d{2}-\d{2}[T ]\d{1,2}:\d{2}(?::\d{2})?(?:Z|[+-]\d{2}:?\d{2})?)\s+(\d+)\s*$")
SYSTEM_TAG = re.compile(r"^\s*<(?:side-sessions-event|task-notification|system-reminder|ci-monitor-event|"
                        r"command-|local-command|scheduled-task|teammate-message)", re.I)
LANG_WORDS = {"zh-tw": ["繁體中文", "繁中", "正體中文", "traditional chinese", "zh-tw", "zh_tw"],
              "zh-hant": ["繁體中文", "繁中", "traditional chinese", "zh-hant"],
              "zh-cn": ["简体中文", "簡體中文", "simplified chinese", "zh-cn"],
              "en": ["english", "in english"], "ja": ["日本語", "japanese"], "ko": ["한국어", "korean"]}


def agent_tools(problems=None, tools_dir=None):
    """5.0.0 C4B B2: {tool name: (prompt fields)} of the subagent tools H-182 reads: Agent and Task (field prompt) and
    every {"tool", "prompt_field"} entry of adapters/<x>/VARIANT.json `agent_tools` beside the tools folder (read with
    variant_info.variant_values). An entry that is not that shape is left out and, with problems (a list), named
    there; a variant entry for Agent / Task adds its fields to prompt."""
    folder = pathlib.Path(tools_dir) if tools_dir else TOOLS
    key = str(folder)
    if key in _AGENT_TABLE and problems is None:
        return _AGENT_TABLE[key]
    table = {"Agent": (AGENT_PROMPT_FIELD,), "Task": (AGENT_PROMPT_FIELD,)}
    notes = []
    try:
        spec = importlib.util.spec_from_file_location("dw_rule_hints_variant_info", folder / "variant_info.py")
        module = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(module)
        values, notes = module.variant_values("agent_tools", folder)
    except (OSError, ImportError, SyntaxError) as error:
        values, notes = {}, [f"variant_info.py cannot be read ({type(error).__name__})"]
    for name, entries in sorted(values.items()):
        for entry in entries if isinstance(entries, list) else [entries]:
            tool = entry.get("tool") if isinstance(entry, dict) else None
            fields = entry.get("prompt_field") if isinstance(entry, dict) else None
            fields = [fields] if isinstance(fields, str) else fields
            if not (isinstance(tool, str) and tool.strip() and isinstance(fields, list) and fields
                    and all(isinstance(f, str) and f.strip() for f in fields)):
                notes.append(f"{name}: agent_tools entry {entry!r} is not {{\"tool\": NAME, \"prompt_field\": FIELD "
                             "or [FIELD, ...]}")
                continue
            table[tool] = tuple(dict.fromkeys(table.get(tool, ()) + tuple(fields)))
    _AGENT_TABLE[key] = table
    if problems is not None:
        problems.extend(notes)
    return table


def agent_prompt(tool, tool_input):
    """The prompt text of a subagent call (the fields agent_tools names, joined), or None when tool is no subagent
    tool."""
    fields = agent_tools().get(tool)
    if not fields:
        return None
    return "\n".join(str(tool_input.get(field)) for field in fields if tool_input.get(field))


def _load(name):
    spec = importlib.util.spec_from_file_location(f"dw_rule_hints_{name}", TOOLS / f"{name}.py")
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def _ready_state_dir(folder):
    """5.0.0 C4B B3: _runtime.ready_state_dir (a .dw_state folder ignores itself); a .gitignore there that already
    holds `*` (or `!*`) needs no _runtime load (hooks run this on every write)."""
    folder = pathlib.Path(folder)
    try:
        lines = {x.strip() for x in (folder / ".gitignore").read_text(encoding="utf-8-sig").splitlines()}
    except (OSError, UnicodeDecodeError):
        lines = set()
    if folder.name == ".dw_state" and not lines & {"*", "!*"}:
        try:
            _load("_runtime").ready_state_dir(folder)
            return
        except Exception:  # noqa: BLE001 - the state write goes on; only the folder is needed
            pass
    folder.mkdir(parents=True, exist_ok=True)


# ---- settings, state -------------------------------------------------------------------------------------------

def _config_path(repo):
    for path in (pathlib.Path(repo) / "director_work.json", pathlib.Path(repo) / "DIRECTOR" / "director_work.json"):
        if path.is_file():
            return path
    return None


def settings(repo):
    """(runtime.hints merged over DEFAULTS, the language block or {}, runtime.roles or {})."""
    merged, language, roles = json.loads(json.dumps(DEFAULTS)), {}, {}
    path = _config_path(repo)
    if path:
        try:
            data = json.loads(path.read_text(encoding="utf-8"))
        except (OSError, ValueError):
            data = {}
        runtime = data.get("runtime") if isinstance(data.get("runtime"), dict) else {}
        for key, value in (runtime.get("hints") or {}).items():
            merged[key] = value
        language = data.get("language") if isinstance(data.get("language"), dict) else {}
        roles = runtime.get("roles") if isinstance(runtime.get("roles"), dict) else {}
    return merged, language, roles


def _read_json(path, default):
    try:
        data = json.loads(pathlib.Path(path).read_text(encoding="utf-8"))
        return data if isinstance(data, type(default)) else default
    except (OSError, ValueError):
        return default


def _write_json(path, data):
    try:
        path = pathlib.Path(path)
        _ready_state_dir(path.parent)  # 5.0.0 C4B B3
        temp = path.with_name(f"{path.name}.{os.getpid()}.tmp")
        with open(temp, "w", encoding="utf-8", newline="\n") as fh:
            fh.write(json.dumps(data, ensure_ascii=False))
        os.replace(temp, path)
    except OSError:
        pass


def _round(state_dir, session):
    rounds = _read_json(pathlib.Path(state_dir) / ROUNDS, {})
    entry = rounds.get(session) if isinstance(rounds.get(session), dict) else {"n": 0, "counts": {}}
    clock = datetime.datetime.now().timestamp()
    if entry.get("since") and clock - entry["since"] > ROUND_HOURS * 3600:
        entry = {"n": entry.get("n", 0) + 1, "counts": {}}
        rounds[session] = entry
    if not entry.get("since"):
        entry["since"] = clock
        rounds[session] = entry
        _write_json(pathlib.Path(state_dir) / ROUNDS, rounds)
    return rounds, entry


def _bump(state_dir, session, **add):
    rounds, entry = _round(state_dir, session)
    counts = entry.setdefault("counts", {})
    for key, value in add.items():
        counts[key] = counts.get(key, 0) + value
    rounds[session] = entry
    while len(rounds) > 50:
        rounds.pop(next(iter(rounds)))
    _write_json(pathlib.Path(state_dir) / ROUNDS, rounds)
    return entry


def _close_round(state_dir, session):
    rounds, entry = _round(state_dir, session)
    rounds[session] = {"n": entry.get("n", 0) + 1, "counts": {}}
    _write_json(pathlib.Path(state_dir) / ROUNDS, rounds)


# ---- transcript (S4 shape, read by transcript_reader.py: 5.0.0 C3W hook #6) ---------------------------------------

def read_messages(source, tail_bytes=None):
    """S4 messages of a transcript through transcript_reader.read_messages (only the last TAIL_BYTES when given;
    a cut first line is dropped)."""
    reader = _load("transcript_reader")
    if not tail_bytes:
        return reader.read_messages(source)
    path = pathlib.Path(source)
    with open(path, "rb") as fh:
        size = path.stat().st_size
        fh.seek(max(0, size - tail_bytes))
        raw = fh.read()
    lines = raw.decode("utf-8", errors="replace").splitlines()
    if size > tail_bytes:
        lines = lines[1:]  # the first line may be cut
    return reader.read_messages("\n".join(lines) + "\n")


def is_user(msg):
    """transcript_reader.is_user (S4, KI-253: not a host line, not empty), and not an event the host wrote as a user
    line that the reader does not mark yet (<side-sessions-event>, <ci-monitor-event>, <scheduled-task>,
    <teammate-message>, <system-reminder>): a reminder must not count those as the user speaking."""
    return bool(_load("transcript_reader").is_user(msg)) and not SYSTEM_TAG.match(str(msg.get("content") or ""))


def round_opened_by_user(messages):
    """True when the user spoke in the current round: the round's first message is the user's text, or the user
    answered a question in it. None when the transcript has no round start."""
    start = None
    for n in range(len(messages) - 1, -1, -1):
        msg = messages[n]
        if msg["role"] in ("user", "system") and msg["kind"] in ("text", "system", "option_pick"):
            start = n
            break
    if start is None:
        return None
    return is_user(messages[start]) or any(m["kind"] in ("question_answer", "option_pick") and is_user(m)
                                           for m in messages[start + 1:])


# ---- the reminders --------------------------------------------------------------------------------------------

def _new_text(tool_input):
    """The text a write tool call puts in the file (Write content, Edit new_string, MultiEdit edits)."""
    if not isinstance(tool_input, dict):
        return ""
    parts = [tool_input.get(k) for k in ("content", "new_string", "new_source", "text") if
             isinstance(tool_input.get(k), str)]
    for edit in tool_input.get("edits") or []:
        if isinstance(edit, dict) and isinstance(edit.get("new_string"), str):
            parts.append(edit["new_string"])
    return "\n".join(parts)


def _path_of(tool_input):
    if not isinstance(tool_input, dict):
        return ""
    for key in ("file_path", "path", "notebook_path", "filename"):
        if isinstance(tool_input.get(key), str):
            return tool_input[key].replace("\\", "/")
    return ""


def _now(now):
    return now or datetime.datetime.now(datetime.timezone.utc)


def _parse_time(text, tz=None):
    try:
        when = datetime.datetime.fromisoformat(text.replace("Z", "+00:00").replace(" ", "T"))
    except ValueError:
        return None
    return when if when.tzinfo else when.replace(tzinfo=tz or datetime.datetime.now().astimezone().tzinfo)


def _tail_lines(path, limit=TAIL_BYTES):
    try:
        size = path.stat().st_size
        with open(path, "rb") as fh:
            fh.seek(max(0, size - limit))
            return fh.read().decode("utf-8", errors="replace").splitlines()
    except OSError:
        return []


def check_at_lines(item, at=None):
    """The two lines a setting change leaves in the director log: review after 24 hours and after 7 days."""
    at = _now(at)
    return [f"CHECK_AT {(at + datetime.timedelta(hours=24)).isoformat(timespec='minutes')} {item} 24h",
            f"CHECK_AT {(at + datetime.timedelta(days=7)).isoformat(timespec='minutes')} {item} 7d"]


def due_reviews(lines, now):
    """[(item, at)] of CHECK_AT lines that are due and have no later CHECKED / REVIEWED line for the item."""
    due, done = [], {}
    for n, line in enumerate(lines):
        m = CHECKED.match(line)
        if m:
            done[m.group(1)] = n
    for n, line in enumerate(lines):
        m = CHECK_AT.match(line)
        if not m:
            continue
        at = _parse_time(m.group(1))
        if at and at <= now and done.get(m.group(2), -1) < n:
            due.append((m.group(2), m.group(1)))
    return due


def _director_log(repo, conf):
    if conf.get("director_log"):
        path = pathlib.Path(conf["director_log"])
        return path if path.is_absolute() else pathlib.Path(repo) / path
    for path in (pathlib.Path(repo) / "DIRECTOR" / "DIRECTOR_LOG.md", pathlib.Path(repo) / "DIRECTOR_LOG.md"):
        if path.is_file():
            return path
    return None


def _is_director(payload, roles):
    if payload.get("agent_id"):
        return False
    sid = payload.get("session_id")
    if isinstance(sid, str) and sid and sid in (roles.get("director_sessions") or []):
        return True
    env = roles.get("identity_env")
    return bool(env and os.environ.get(env) and os.environ.get(env) == roles.get("director_value", "director"))


def live_go(board, now):
    """True when the GO board has a GO line whose window (start .. start + minutes) holds NOW."""
    for line in _tail_lines(pathlib.Path(board), 65536):
        m = GO_LINE.match(line)
        if m:
            start = _parse_time(m.group(1))
            if start and start <= now <= start + datetime.timedelta(minutes=int(m.group(2))):
                return True
    return False


def language_named(prompt, language):
    """True when PROMPT states the project's language (a LANG line, the tag, or its common names)."""
    tag = str(language.get("user") or "").strip()
    if not tag:
        return True
    low = prompt.lower()
    if re.search(r"(?mi)^\s*LANG\s*[:=]", prompt):
        return True
    words = {tag.lower(), *LANG_WORDS.get(tag.lower(), []), *[str(w).lower() for w in language.get("names") or []]}
    if language.get("name"):
        words.add(str(language["name"]).lower())
    return any(w and w in low for w in words)


def po_pending_self_items(text, table=None):
    """[(line number, case)] of PO_PENDING lines that match a case the Director decides alone and name nothing that
    only the PO may decide (delete, publish, pay, user-level settings ...)."""
    table = table or DEFAULTS["self_decide"]
    out = []
    for n, line in enumerate(text.splitlines(), 1):
        if not line.strip() or re.search(table.get("po_only") or r"$^", line, re.I):
            continue
        for case, pattern in (table.get("cases") or {}).items():
            if re.search(pattern, line, re.I):
                out.append((n, case))
                break
    return out


def _mask(text):
    try:
        masked = _load("secret_mask").mask(text)
        return masked[0] if isinstance(masked, tuple) else masked
    except Exception:  # noqa: BLE001
        return re.sub(r"(?i)(gh[pousr]_|sk-|xox[bap]-)\S+", r"\1***", text)


def _norm(command):
    return re.sub(r"\s+", " ", str(command or "").strip())


ITEM_ID = re.compile(r"\b(?:KI|WO|TODO|OD|DD|PO|RULE|CARRY|AR|R)-\d+(?:-\d+)*\b")


def approval_items(items, *texts):
    """5.0.0 C3W (R-4): the item ids an approval settles: the ones given, else the ids written in its scope / action."""
    given = [str(i).strip() for i in (items or []) if str(i).strip()]
    found = given or [m.group(0) for text in texts for m in ITEM_ID.finditer(str(text or ""))]
    return list(dict.fromkeys(found))


def approval_covers(state_dir, item):
    """5.0.0 C3W (R-4): the kept approvals that name ITEM; [] means the item is not approved."""
    data = _read_json(pathlib.Path(state_dir) / APPROVALS, [])
    return [e for e in data if isinstance(e, dict) and str(item).strip() in (e.get("items") or [])]


def record_approval(state_dir, action, words, scope, source, audit=None, session_id=None, items=None):
    """Keep the user's approval of one ACTION (exact words, masked, <= 200 characters, its scope and the items it
    settles, R-4)."""
    entry = {"action": _norm(action), "words": _mask(str(words).strip())[:200], "scope": str(scope).strip(),
             "source": str(source).strip(), "at": _now(None).isoformat(timespec="seconds"),
             "items": approval_items(items, scope, action)}
    path = pathlib.Path(state_dir) / APPROVALS
    data = _read_json(path, [])
    data.append(entry)
    _write_json(path, data[-200:])
    if audit:
        try:
            _load("audit_log").append_event(audit, "rule_override", "H-185", entry["source"],
                                            {"status": "override", "scope": entry["scope"], "action": entry["action"],
                                             "words": entry["words"], "items": entry["items"]}, session_id)
        except Exception:  # noqa: BLE001 - the record is extra; the approval file is kept
            pass
    return entry


def _kind(command, patterns):
    for pattern in patterns:
        m = re.search(pattern, command)
        if m:
            return pattern
    return None


def approval_hint(state_dir, command, patterns, repo=None):
    """(rule id, text): H-185 citing an approval of this exact action, or H-185S saying the approval of the same kind does
    not extend to this one. None for other commands. 6.0.0 (KI-372): the open grants of consent.py count too."""
    path = pathlib.Path(state_dir) / APPROVALS
    action = _norm(command)
    kind = _kind(action, patterns)
    if not kind:
        return None
    approvals = _read_json(path, []) if path.is_file() else []
    try:
        approvals = [*approvals, *(_load("consent").standing(repo) if repo else [])]
    except Exception:  # noqa: BLE001 - a reminder
        pass
    for entry in reversed(approvals):
        if isinstance(entry, dict) and entry.get("action") == action:
            named = f"，項目：{'、'.join(entry['items'])}" if entry.get("items") else "，沒有點名項目"
            return "H-185", (f"這個動作 {entry['at']} 已核准（原話：「{entry['words']}」，範圍：{entry['scope']}{named}，出處 "
                    f"{entry['source']}），範圍內照做、不必重問；使用者之後說過別的，先讀那幾則")
    for entry in reversed(approvals):
        if isinstance(entry, dict) and _kind(entry.get("action", ""), patterns) == kind:
            return "H-185S", (f"上次核准只到「{entry['scope']}」（{entry['action']}），這次是 {action}：核准一次一件、"
                    f"不推廣，要另外問")
    return None


QUOTED = re.compile(r"'[^']*'|\"(?:[^\"\\\\]|\\\\.)*\"")
LOOSE = re.compile(r"(?<![&>|<\d])&(?![&>\d])|(?<![\w./-])(?:nohup|setsid|disown)(?![\w./-])")
SERVER = re.compile(r"http\.server|(?<![\w-])(?:serve|preview|dev|start|watch)(?![\w-])|--(?:port|watch)\b|localhost")


def outside_looks(transcript, now, hours=LOOK_HOURS):
    """How often this conversation and the subagents it started asked something outside since the user last spoke (what was looked up before
    that was for another question), HOURS at most: the calls that were made, not what a text says about them. None: it cannot be read."""
    if not transcript:
        return None
    path, count = pathlib.Path(transcript), 0
    if not path.is_file():
        return None
    since = now.timestamp() - hours * 3600
    said = [m.get("timestamp") for m in read_messages(path, TAIL_BYTES * 8) if is_user(m) and m.get("timestamp")]
    asked_at = datetime.datetime.fromisoformat(str(said[-1]).replace("Z", "+00:00")).timestamp() if said else since
    since = max(since, asked_at)

    def begun(file):
        try:
            with open(file, encoding="utf-8", errors="replace") as fh:
                return datetime.datetime.fromisoformat(str(json.loads(fh.readline()).get("timestamp")).replace("Z", "+00:00")).timestamp()
        except (OSError, ValueError, AttributeError):
            return 0
    helpers = [p for p in (path.with_suffix("") / "subagents").glob("*.jsonl") if p.stat().st_mtime >= since and begun(p) >= since]
    for n, file in enumerate([path, *helpers[:20]]):
        for line in _tail_lines(file, LOOK_BYTES if n == 0 else 1_000_000):
            if '"tool_use"' not in line:
                continue
            try:
                entry = json.loads(line)
                if datetime.datetime.fromisoformat(str(entry.get("timestamp")).replace("Z", "+00:00")).timestamp() < since:
                    continue
                blocks = entry["message"]["content"]
            except (ValueError, KeyError, TypeError):
                continue
            for block in blocks if isinstance(blocks, list) else []:
                if isinstance(block, dict) and block.get("type") == "tool_use":
                    asked = (block.get("input") or {}).get("command") if isinstance(block.get("input"), dict) else None
                    count += bool(OUTSIDE.search(str(block.get("name") or "")) or asked and OUTSIDE_RUN.search(str(asked)))
    return count


def design_changed(tool_input, command, cwd, conf, now):
    """The design or decision file this call changed by more than a small repair, or "". An edit is measured by what it adds; for a command the
    file it names was written within the last minute, and the command itself is long enough to hold more than a repair."""
    files, least = [re.compile(p, re.I) for p in conf.get("design_files") or []], int(conf.get("design_min") or 300)
    path = _path_of(tool_input)
    if path:
        new, old = _new_text(tool_input), str(tool_input.get("old_string") or "")
        if not any(p.search(path) for p in files):
            return ""
        rows = set(re.findall(r"\bDD-\d+", new)) - set(re.findall(r"\bDD-\d+", old))
        return path if len(new) - len(old) >= least or rows and "REGISTER" in path.upper() else ""
    if not command or len(command) < least:
        return ""
    here = [pathlib.Path(cwd or "."), *(pathlib.Path(cwd or ".", m.strip("\"'")) for m in re.findall(r"\bcd\s+(\"[^\"]+\"|'[^']+'|\S+)", command))]
    for name in dict.fromkeys(m.replace("\\", "/") for m in MD_NAMED.findall(command)):
        if any(p.search(name) for p in files):
            for folder in here:
                try:
                    if now.timestamp() - (folder / name).stat().st_mtime < 60:
                        return name
                except (OSError, ValueError):
                    continue
    return ""


def unchecked_orders(repo, orders):
    """The orders handed out this round whose file is there and dispatch_check.py --order never looked at it (its own record,
    orders_checked.json). An order with no file is another check's to say (KI-363)."""
    state = _load("notices").home(repo)
    known = _read_json(state / "orders_checked.json", {}) if state else {}
    there = lambda order: any(re.match(re.escape(order) + r"(?![0-9])", p.name) for p in (state.parent / "orders").glob("*.md")) if state else False  # noqa: E731
    return [order for order in orders if order not in known and there(order)]


def left_running(command, tool, tool_input):
    """6.0.0 (KI-361): the reminder for a Bash command that puts work behind (&, nohup) by itself: the platform gives no notice
    when that ends, so the wait for it never does. Not for work it waits for itself (wait), with run_in_background, with a
    preview server or a watcher, or with text in quotes or a here-document."""
    if tool != "Bash" or tool_input.get("run_in_background"):
        return None
    text = QUOTED.sub("''", command.split("<<", 1)[0])
    spot = LOOSE.search(text)
    if not spot or re.search(r"(?<![\w./-])wait(?![\w./-])", text[spot.start():]) or SERVER.search(text):
        return None
    return ("這個指令把工作丟到背景（& 或 nohup），平台不會通知它做完：要等結果就改用 run_in_background，"
            "或用 tools/wait_for.py 等（完成檔、程序結束、log 太久沒動、最長時間，到了會說是哪一個）")


LONG_STEPS, LONG_SQUEEZED = 150, 2  # KI-425: 13 of 94 agents went on past 100 steps and used 70% of what all of them used


def steps_from(path, at=0, last=""):
    """(answers of the agent, times its conversation was compacted, where the file ended, the last answer's id) from byte AT on."""
    steps = squeezed = 0
    with open(path, "rb") as handle:
        handle.seek(at)
        for line in handle:
            if not line.endswith(b"\n"):
                break
            at += len(line)
            if b'"api-request-blob"' in line[:400]:
                continue
            if b'"compact_boundary"' in line:
                squeezed += 1
            elif re.search(rb'"type":\s*"assistant"', line):
                found = re.search(rb'"id":\s*"(msg_[^"]+)"', line)
                mark = found.group(1).decode() if found else str(at)
                steps, last = steps + (mark != last), mark
    return steps, squeezed, at, last


def long_agent(payload, state_dir, now=None):
    """KI-425: [line] once for a subagent that has made LONG_STEPS answers or was compacted twice: finish the piece in hand, write the handover,
    end. The Director gets a note too. Only a reminder: nothing is stopped, and saving never waits for it."""
    agent, main = str(payload.get("agent_id") or ""), payload.get("transcript_path")
    if not re.fullmatch(r"[\w-]+", agent) or not isinstance(main, str):
        return []
    path = pathlib.Path(main)
    path = path if path.name == f"agent-{agent}.jsonl" else path.with_suffix("") / "subagents" / f"agent-{agent}.jsonl"
    if not path.is_file():
        return []
    book = pathlib.Path(state_dir) / "agent_steps.json"
    data = _read_json(book, {})
    old = data.get(agent) or {"steps": 0, "squeezed": 0, "at": 0, "last": "", "told": False}
    if old["told"] or path.stat().st_size - old["at"] < 200_000 and old["at"]:
        return []  # looked at again only when it has grown
    steps, squeezed, at, last = steps_from(path, old["at"], old["last"])
    new = {"steps": old["steps"] + steps, "squeezed": old["squeezed"] + squeezed, "at": at, "last": last, "told": False}
    new["told"] = new["steps"] >= LONG_STEPS or new["squeezed"] >= LONG_SQUEEZED
    data.pop(agent, None)
    _write_json(book, dict([*list(data.items())[-60:], (agent, new)]))
    if not new["told"]:
        return []
    size = f"已經做了 {new['steps']} 步" + (f"、壓縮過 {new['squeezed']} 次" if new["squeezed"] else "")
    notices = _load("notices")
    notices.post(notices.home(payload.get("cwd") or ".") or state_dir, f"long:{agent}", f"子代理 {agent} {size}。已提醒它做完手上這件、寫交接、結束；下一步開新的子代理接，不要用它接不相干的事（快做完就讓它做完）", now)
    return [f"HINT H-425 {size}：做完手上這件、寫交接、結束，剩下的寫進交接給下一位。快完成就做完；存檔照常，這行只提醒一次、不擋"]


def long_agents(folder, since=0):
    """[(steps, times compacted, file)] of every subagent conversation under FOLDER changed after SINCE, longest first."""
    found = [(*steps_from(p)[:2], p) for p in sorted(pathlib.Path(folder).rglob("agent-*.jsonl")) if p.stat().st_mtime >= since]
    return sorted(found, key=lambda x: (-x[0], x[2].name))


def for_event(event, payload, repo, *, state_dir=None, audit=None, now=None, pending=None):
    """The reminder lines for this hook event (empty when nothing triggers). 5.0.0 C4B B4: with pending (a list) the
    once-a-round lines are not marked shown: each goes into pending, and the caller hands them out and then calls
    delivered(pending, state_dir), so a hook whose output does not reach the model never uses a reminder up."""
    payload = payload if isinstance(payload, dict) else {}
    repo = pathlib.Path(repo or ".")
    state_dir = pathlib.Path(state_dir) if state_dir else _load("_runtime").state_home(repo)
    tool = str(payload.get("tool_name") or "")
    tool_input = payload.get("tool_input") if isinstance(payload.get("tool_input"), dict) else {}
    session = str(payload.get("session_id") or "-")
    now = _now(now)
    found = []  # (id, text)
    early = []  # lines already through hints.hint (H-177)
    command = str(tool_input.get("command") or "") if tool in ("Bash", "PowerShell") else ""
    is_write = bool(WRITE_TOOLS.match(tool))
    box = waiting_notes(event, payload, repo, session, pending, now)  # 6.0.0 (KI-359)
    if event == "PreToolUse" and payload.get("agent_id"):
        try:
            box = box + long_agent(payload, state_dir, now)  # KI-425
        except Exception:  # noqa: BLE001 - a reminder never costs the call
            pass
    if event == "PostToolUse" and not payload.get("agent_id"):
        box += middle_language(payload, repo, session, state_dir, audit, pending)  # 6.0.0 (KI-355)
        box += date_line(None, payload, session, state_dir, audit, pending)  # 6.0.0 (KI-400)
    # cheap gate: most calls trigger nothing and must not even read the settings
    if event == "PreToolUse" and not (START_TOOLS.match(tool) or SEND_TOOLS.match(tool) or tool in agent_tools() or command):
        return box
    if event == "PostToolUse" and not (SEND_TOOLS.match(tool) or is_write or (command and (DUP_RUN.search(command) or LOOK_RUN.search(command) or DISPATCH.search(command)
                                                                                 or len(command) > 299 and MD_NAMED.search(command)))):
        return box
    if event not in ("Stop", "PreToolUse", "PostToolUse"):
        return []
    conf, language, roles = settings(repo)
    off = set(conf.get("off") or [])
    if event == "PreToolUse":
        if START_TOOLS.match(tool) and payload.get("transcript_path"):
            try:
                opened = round_opened_by_user(read_messages(payload["transcript_path"], TAIL_BYTES))
            except OSError:
                opened = None
            if opened is False:
                found.append(("H-178S", "這一輪不是 PO 開口的（由其他 session 的訊息或事件開始）：start_session 只在 PO "
                                         "說話那輪開，先改成提議或等 PO"))
        others = bool(roles.get("director_sessions") or roles.get("identity_env")) and not _is_director(payload, roles)
        if not others and (START_TOOLS.match(tool) or agent_prompt(tool, tool_input) is not None):  # 6.0.0 (KI-344)
            found += no_order(tool, tool_input, state_dir, session, payload)
        if SEND_TOOLS.match(tool) and _is_director(payload, roles):
            found += new_words(tool_input, payload, state_dir, session)
        prompt = agent_prompt(tool, tool_input)  # 5.0.0 C4B B2: Agent / Task and the variants' subagent tools
        if prompt is not None and language.get("user"):
            if not language_named(prompt, language):
                found.append(("H-182", f"這個子代理提示詞沒寫語言要求（專案語言 {language['user']}）：子代理不會繼承"
                                       f"對話語言，請加一行 LANG = {language['user']}"))
        if command:
            if conf.get("go_board") and _kind(command, conf.get("heavy_patterns") or []):
                board = pathlib.Path(conf["go_board"])
                board = board if board.is_absolute() else repo / board
                if not live_go(board, now):
                    found.append(("H-181", "這是重度 build／擷取指令，排程看板上現在沒有有效的 GO：先送 TEST REQUEST、"
                                           "等 GO 再跑"))
            loose = left_running(command, tool, tool_input)  # 6.0.0 (KI-361)
            if loose:
                found.append(("H-186", loose))
            cited = approval_hint(state_dir, command, conf.get("approval_patterns") or [], repo)
            if cited:
                found.append(cited)
    elif event == "PostToolUse":
        if SEND_TOOLS.match(tool):
            entry = _bump(state_dir, session, sent=1)
            limit = int(conf.get("message_limit") or 8)
            if entry["counts"]["sent"] > limit:
                found.append(("H-178M", f"這一輪已送出 {entry['counts']['sent']} 則跨 session 訊息（上限 {limit}）："
                                        f"能寫檔就寫檔，一次講完"))
        if command and DUP_RUN.search(command):
            _bump(state_dir, session, dup=1)
        if command and LOOK_RUN.search(command):
            _bump(state_dir, session, look=1)
        design = "" if payload.get("agent_id") else design_changed(tool_input if is_write else {}, command, payload.get("cwd"), conf, now)
        if design and outside_looks(payload.get("transcript_path"), now) == 0:  # 6.0.0 (KI-403)
            found.append(("H-403", f"剛改了 {design.rsplit('/', 1)[-1]}，使用者上次說話之後，外部查詢 0 次：方向或做法有變，就先查別人怎麼做"
                                   "（要不要查由你判斷）；不查就在給使用者的方案寫「這次沒查外部做法」和原因"))
        handed = DISPATCHED.findall(_new_text(tool_input) if is_write else command if DISPATCH.search(command) else "")
        if handed:  # 6.0.0 (KI-405)
            rounds, entry = _round(state_dir, session)
            entry["orders"] = sorted({*(entry.get("orders") or []), *handed})[:20]
            rounds[session] = entry
            _write_json(pathlib.Path(state_dir) / ROUNDS, rounds)
        if is_write:
            path, text = _path_of(tool_input), _new_text(tool_input)
            dispatch = bool(DISPATCH.search(text))
            director_file = "/DIRECTOR/" in f"/{path}" or bool(RECORD_FILE.search(path) or PO_PENDING.search(path))
            entry = _bump(state_dir, session, dispatch=int(dispatch), edits=int(not director_file))
            if dispatch and not entry["counts"].get("dup"):
                found.append(("H-180D", "寫了 DISPATCH，但這一輪沒跑 dispatch_check.py --dup 查重：派工前先比對有沒有"
                                        "重複的工作"))
            if RECORD_FILE.search(path) and text:
                stamps = _load("check_future_time").future_stamps(text, now)
                if stamps:
                    found.append(("H-179", f"剛寫進 {path.rsplit('/', 1)[-1]} 的時間 {stamps[0][1]} 晚於現在：時間請讀"
                                           f"時鐘（date）再寫"))
            if path.rsplit("/", 1)[-1] == "director_work.json" and "project_rules" in text + str(payload.get("tool_response") or ""):  # KI-420
                unread = _load("gate_check").papers_read((pathlib.Path(payload.get("cwd") or ".") / path).resolve().parent)[0]
                if unread:
                    found.append(("H-420", f"剛登記的檔讀不出東西：{unread[0]}"))
            if PO_PENDING.search(path) and text:
                items = po_pending_self_items(text, conf.get("self_decide"))
                if items:
                    found.append(("H-183", f"PO 待決裡有總監可自決的事（{items[0][1]}，第 {items[0][0]} 行）：撤得回的事總監自己決定，"
                                           f"不丟 PO（docs/06b 自決清單）；這是照字猜的，請讀那一行再決定"))
    else:  # Stop
        if not payload.get("agent_id"):
            early += date_line(payload.get("last_assistant_message"), payload, session, state_dir, audit)  # 6.0.0 (KI-400)
        _, entry = _round(state_dir, session)
        counts = entry.get("counts") or {}
        limit = int(conf.get("message_limit") or 8)
        if counts.get("sent", 0) > limit:
            found.append(("H-178M", f"這一輪已送出 {counts['sent']} 則跨 session 訊息（上限 {limit}）：能寫檔就寫檔，"
                                    f"一次講完"))
        if counts.get("edits") and not counts.get("dispatch") and _is_director(payload, roles):
            found.append(("H-180P", f"這一輪總監改了 {counts['edits']} 個檔、沒有派工（DISPATCH）：實作請派工，"
                                    f"總監做規劃"))
        missed = unchecked_orders(repo, entry.get("orders") or [])
        if missed:  # 6.0.0 (KI-405)
            found.append(("H-405", f"這一輪派出 {'、'.join(missed[:5])}，沒跑過派工前檢查：現在補跑 dw.py dispatch <工單>，看有沒有做過、踩過、叫停過的"))
        if "H-177" not in off:  # 5.0.0 C3W hook #4: its own key (once a session for the same text), not the round's
            resume = pathlib.Path(conf.get("resume_file") or "RESUME_STATE.md")
            line = resume_hint(resume if resume.is_absolute() else repo / resume, session, state_dir, audit)
            if line:
                early.append(line)
        log = _director_log(repo, conf)
        if log:
            due = due_reviews(_tail_lines(log), now)
            if due:
                found.append(("H-176", f"設定改動 {due[0][0]} 的複查（{due[0][1]}）到期了，還沒有 CHECKED {due[0][0]} "
                                       f"行：請複查並記一行"))
    found = [(rule_id, text) for rule_id, text in found if rule_id not in off]
    lines = box + early
    if found:
        hints = _load("hints")
        round_key = f"{session}:{_round(state_dir, session)[1].get('n', 0)}"
    for rule_id, text in found:
        key = round_key
        if rule_id == "H-176":  # a due review shows once a day, not at every Stop until it is checked
            key = f"{session}:H-176:{now.astimezone().date().isoformat()}"
        elif rule_id == "H-403":  # one file, one day
            key = f"{session}:H-403:{design.rsplit('/', 1)[-1]}:{now.astimezone().date().isoformat()}"
        if pending is None:
            line = hints.hint(rule_id, text, round_key=key, state_dir=state_dir, audit=audit)
        else:  # 5.0.0 C4B B4: marked by delivered() once handed out
            line = hints.hint(rule_id, text, round_key=key, state_dir=state_dir, mark=False)
            if line:
                pending.append({"rule": rule_id, "text": text, "key": key, "audit": audit})
        if line:
            lines.append(line)
    if event == "Stop":
        _close_round(state_dir, session)
    return lines


def waiting_notes(event, payload, repo, session, pending=None, now=None):
    """6.0.0 (KI-359): the reminders kept in notices.py for this session, at a hook whose text reaches the agent. After a
    tool call it also has the project's lists looked at, every half hour (a project may have no Stop hook). A subagent
    gets none, nor does a session that runtime.roles does not name as a director."""
    if event not in ("PreToolUse", "PostToolUse") or payload.get("agent_id"):
        return []
    try:
        notices = _load("notices")
        state = notices.home(repo)
        if state is None:
            return []
        if event == "PostToolUse":
            if notices.project_check(state, now=now):
                _load("heard").hear(state.parent, payload, skip=True)  # KI-375: a project may have no Stop hook
        rows = notices.waiting(state, session)
        if not rows:
            return []
        roles = settings(repo)[2]
        if (roles.get("director_sessions") or roles.get("identity_env")) and not _is_director(payload, roles):
            return []
        if pending is None:
            notices.given(state, session, [source for source, _ in rows])
        else:
            pending.append({"box": str(state), "session": session, "sources": [source for source, _ in rows]})
        return [text for _, text in rows]
    except Exception:  # noqa: BLE001 - a reminder never costs the hook its job
        return []


def no_order(tool, tool_input, state_dir, session, payload):
    """6.0.0 (KI-344): [(id, text)] when work goes to someone with no order named, and nobody looked this round at what the
    project has already. Said once a round, about any such hand-over: whether it is new work is for the director to see."""
    if payload.get("agent_id") or READ_ONLY_AGENTS.search(str(tool_input.get("subagent_type") or "")):
        return []
    text = "\n".join(str(v) for v in tool_input.values() if isinstance(v, str))
    if len(text) < 80 or ORDER_NAMED.search(text) or _round(state_dir, session)[1].get("counts", {}).get("look"):
        return []
    return [("H-344", "這次交辦沒有工單編號，這一輪也沒查過專案裡已經有的：要做新東西就先跑 have_it.py find <字>，把結果附進去；"
                      "查東西、修小錯不用理這一行")]


def new_words(tool_input, payload, state_dir, session):
    """6.0.0 (KI-344): no_order for a message to another session: only in a round the user opened, and not when the message
    holds the user's own words (12 letters in a row)."""
    found = no_order("", tool_input, state_dir, session, payload)
    if not found or not payload.get("transcript_path"):
        return []
    messages = read_messages(payload["transcript_path"], TAIL_BYTES)
    if round_opened_by_user(messages) is not True:
        return []
    said = next((str(m.get("content") or "") for m in reversed(messages) if is_user(m)), "")
    text, said = re.sub(r"\s", "", str(tool_input.get("message") or "")), re.sub(r"\s", "", said)
    return [] if any(said[n:n + 12] in text for n in range(max(0, len(said) - 11))) and len(said) >= 12 else found


def middle_language(payload, repo, session, state_dir, audit=None, pending=None):
    """6.0.0 (KI-355): once a round, right after a tool call: the text said before it was in another language."""
    source = payload.get("transcript_path")
    if not isinstance(source, str) or not source:
        return []
    try:
        conf, language, _ = settings(repo)
        if not language.get("user") or "H-355" in (conf.get("off") or []):
            return []
        lang = _load("lang_check")
        use = lang.load_config(_config_path(repo))[0]
        if not use or use["check"] == "off":
            return []
        line = lang.middle_line(lang.round_texts(source, 65536)[-1:], use)
        if not line:
            return []
        key = f"{session}:{_round(state_dir, session)[1].get('n', 0)}"
        shown = _load("hints").hint("H-355", line, round_key=key, state_dir=state_dir, audit=audit, mark=pending is None)
        if shown and pending is not None:
            pending.append({"rule": "H-355", "text": line, "key": key, "audit": audit})
        return [shown] if shown else []
    except Exception:  # noqa: BLE001 - a reminder never costs the hook its job
        return []


def date_line(text, payload, session, state_dir, audit=None, pending=None):
    """6.0.0 (KI-400): once a round, when what the user reads (TEXT, or what was said before this tool call) names a day still to come and
    nothing says where it is from. What the user wrote himself is a source."""
    source = payload.get("transcript_path")
    try:
        if text is None:
            text = "\n".join(_load("lang_check").round_texts(source, 65536)[-1:]) if isinstance(source, str) and source else ""
        dates, now = _load("check_future_time"), datetime.datetime.now().astimezone()
        if not text or not dates.unsourced(text, now):
            return []
        said = "\n".join(str(m.get("content") or "") for m in read_messages(source, TAIL_BYTES) if is_user(m)) if source else ""
        found = dates.unsourced(text, now, said)
        if not found:
            return []
        line, key = f"{found[0][1]}：{dates.NO_SOURCE}", f"{session}:{_round(state_dir, session)[1].get('n', 0)}"
        shown = _load("hints").hint("H-400", line, round_key=key, state_dir=state_dir, audit=audit, mark=pending is None)
        if shown and pending is not None:
            pending.append({"rule": "H-400", "text": line, "key": key, "audit": audit})
        return [shown] if shown else []
    except Exception:  # noqa: BLE001 - a reminder never costs the hook its job
        return []


def resume_hint(resume_path, session, state_dir=None, audit=None):
    """5.0.0 C3W hook #4 (KI-177): `HINT H-177: ...` when proc_tree finds cut-off IN_FLIGHT work in resume_path, through
    hints.hint with a key of the session and the text (shown once a session until the text changes), else None."""
    text = _load("proc_tree").interrupted_hint(resume_path)
    if not text:
        return None
    digest = hashlib.sha256(text.encode("utf-8")).hexdigest()[:12]
    state_dir = pathlib.Path(state_dir) if state_dir else _load("_runtime").state_home(pathlib.Path(resume_path).parent)
    return _load("hints").hint("H-177", text, round_key=f"{session or '-'}:H-177:{digest}", state_dir=state_dir,
                               audit=audit)


def state_of(a):
    return _load("_runtime").at(pathlib.Path(getattr(a, "repo", None) or "."), a.state_dir)


def hook_lines(event, payload, repo, *, state_dir=None, audit=None, now=None, pending=None):
    """5.0.0 C3W hook #1: for_event for a hook entry; any error gives [] (a reminder never costs the hook its job).
    pending: see for_event (5.0.0 C4B B4). A sample run of setup or doctor gets none: what waits is for the conversation, and a line on a
    harmless sample looks like a broken hook."""
    if os.environ.get(_load("_runtime").SAMPLE_ENV):
        return []
    try:
        lines = for_event(event, payload, repo, state_dir=state_dir, audit=audit, now=now, pending=pending)
        return lines if event == "Stop" else three_lines(lines, payload, repo, state_dir, pending)
    except Exception:  # noqa: BLE001 - reminders only: a broken one is silent, the hook's own decision stands
        return []


def three_lines(lines, payload, repo, state_dir, pending):
    """6.0.0 (KI-388): at most three lines a call while work goes on: first what is about this very call, then what waited; the rest comes
    with the next calls. Kept once the hook has printed (pending) or right away."""
    notices = _load("notices")
    state = notices.home(repo) or pathlib.Path(state_dir or _load("_runtime").state_home(repo))
    who = str(payload.get("agent_id") or payload.get("session_id") or "-")
    shown, left = notices.few(state, who, sorted(lines, key=lambda line: not line.startswith("HINT ")))
    if pending is None:
        notices.keep_rest(state, who, left)
    else:
        pending.append({"rest": left, "box": str(state), "session": who})
    return shown


def delivered(pending, state_dir):
    """5.0.0 C4B B4: mark the lines of for_event(..., pending=...) as shown (once a round) after the hook handed them
    out. Any error is silent (a reminder never fails the hook)."""
    try:
        hints = _load("hints")
        for item in pending or []:
            if "rest" in item:
                _load("notices").keep_rest(item["box"], item["session"], item["rest"])
                continue
            if "box" in item:
                _load("notices").given(item["box"], item["session"], item["sources"])
                continue
            if hints.mark_shown(item["rule"], item["text"], round_key=item["key"], state_dir=state_dir, audit=item.get("audit")):
                _load("notices").count(state_dir, item["rule"])  # KI-395
    except Exception:  # noqa: BLE001 - see the docstring
        pass


def main(argv=None):
    sys.stdout.reconfigure(encoding="utf-8", errors="backslashreplace")
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    sub = ap.add_subparsers(dest="cmd", required=True)
    e = sub.add_parser("event", help="the reminder lines of one hook event")
    e.add_argument("event", choices=("Stop", "PostToolUse", "PreToolUse"))
    e.add_argument("--repo", default=".")
    e.add_argument("--payload", default="-")
    e.add_argument("--state-dir")
    e.add_argument("--audit")
    e.add_argument("--now")
    a_ = sub.add_parser("approve", help="keep the user's approval of one action")
    for name in ("--action", "--words", "--scope", "--source"):
        a_.add_argument(name, required=True)
    a_.add_argument("--state-dir", default=".dw_state")
    a_.add_argument("--audit")
    a_.add_argument("--session-id")
    a_.add_argument("--items", default="", help="5.0.0 R-4: comma-separated item ids this approval settles")
    v = sub.add_parser("covers", help="5.0.0 R-4: is ITEM named by a kept approval")
    v.add_argument("item")
    v.add_argument("--state-dir", default=".dw_state")
    p = sub.add_parser("po-pending", help="PO_PENDING lines the Director may decide alone")
    p.add_argument("files", nargs="+")
    p.add_argument("--self-decide", help="JSON {cases: {case: regex}, po_only: regex}")
    c = sub.add_parser("check-at", help="the CHECK_AT lines (24h, 7d) of a setting change")
    c.add_argument("item")
    c.add_argument("--at")
    g = sub.add_parser("long-agents", help="6.0.0 (KI-425): the subagents below FOLDER that made more than --over answers")
    g.add_argument("folder", nargs="+")
    g.add_argument("--over", type=int, default=LONG_STEPS)
    g.add_argument("--since", help="only files changed since this day (YYYY-MM-DD)")
    a = ap.parse_args(argv)
    if a.cmd == "long-agents":
        since = datetime.datetime.fromisoformat(a.since).timestamp() if a.since else 0
        rows = sorted((r for folder in a.folder for r in long_agents(folder, since)), key=lambda r: -r[0])
        long = [r for r in rows if r[0] > a.over or r[1] >= LONG_SQUEEZED]
        for steps, squeezed, path in long:
            print(f"  {steps} steps, compacted {squeezed}: {path.name}")
        print(f"LONG_AGENTS: {'NOT_CHECKED no agent file' if not rows else 'WARN' if long else 'OK'} agents={len(rows)} over={len(long)} limit={a.over}")
        return 0
    if a.cmd == "event":
        try:
            raw = _load("_runtime").hook_text() if a.payload == "-" else pathlib.Path(a.payload).read_text(encoding="utf-8")
            payload = json.loads(raw) if raw.strip() else {}
            now = _parse_time(a.now) if a.now else None
        except (OSError, ValueError):
            return 0  # a reminder never fails the hook
        for line in for_event(a.event, payload, a.repo, state_dir=state_of(a), audit=a.audit, now=now):
            print(line)
        return 0
    if a.cmd == "approve":
        entry = record_approval(state_of(a), a.action, a.words, a.scope, a.source, a.audit, a.session_id,
                                [i for i in a.items.split(",") if i.strip()])
        print(f"APPROVAL_KEPT action={entry['action']} scope={entry['scope']} items={','.join(entry['items']) or '-'}")
        if not entry["items"]:
            print("~ WARN APPROVAL_NO_ITEMS: this approval names no item (KI-/WO-/TODO-...); it settles nothing by "
                  "name, so no item counts as approved by it (5.0.0 R-4; recorded, not blocked)")
        return 0
    if a.cmd == "covers":
        found = approval_covers(state_of(a), a.item)
        for e in found:
            print(f"  APPROVED_BY {e.get('at')} 「{e.get('words')}」 scope={e.get('scope')}")
        print(f"COVERS: {'YES' if found else 'NO'} item={a.item} approvals={len(found)}")
        return 0 if found else 1
    if a.cmd == "po-pending":
        table = json.loads(pathlib.Path(a.self_decide).read_text(encoding="utf-8")) if a.self_decide else None
        warned = 0
        for name in a.files:
            path = pathlib.Path(name)
            try:
                text = path.read_text(encoding="utf-8")
            except OSError:
                print(f"~ SKIP {path.as_posix()}: not found")
                continue
            for n, case in po_pending_self_items(text, table):
                warned += 1
                print(f"~ WARN PO_PENDING_SELF {path.as_posix()}:{n} {case}")
        print(f"PO_PENDING_SELF: {'WARN' if warned else 'OK'} warnings={warned}")
        return 0
    for line in check_at_lines(a.item, _parse_time(a.at) if a.at else None):
        print(line)
    return 0


if __name__ == "__main__":
    sys.exit(main())

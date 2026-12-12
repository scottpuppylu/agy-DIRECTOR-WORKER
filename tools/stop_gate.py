"""Closing check (4.0.0 N16, N17, N2): do not end a turn with doable work left, without a next wake time, or after a
dispatch with no check scheduled.

  python -I -X utf8 tools/stop_gate.py --hook stop [--config CFG] [--hook-format exit2|json] [--now ISO]
  python -I -X utf8 tools/stop_gate.py check [--config CFG] [--message TEXT] [--now ISO]
  python -I -X utf8 tools/stop_gate.py wake --window 5h|week --reset VALUE [--margin 2|3] [--write] [--config CFG]
  python -I -X utf8 tools/stop_gate.py wake --from-usage [--usage-file F] [--margin 2|3] [--write] [--config CFG]
  python -I -X utf8 tools/stop_gate.py leftovers [--config CFG]                      (4.0.0 B7 closing check)
  python -I -X utf8 tools/stop_gate.py timer-add --id ID --at ISO --what TEXT [--by WHO] [--config CFG]   (4.0.0 B8c)
  python -I -X utf8 tools/stop_gate.py timer-done --id ID [--config CFG]
  python -I -X utf8 tools/stop_gate.py timers [--config CFG]

The todo list comes from runtime.stop_gate: todo_json (a platform task list: a list, or {"todos"|"tasks": [...]},
items with status pending / in_progress / completed / blocked) or else the todo_heading section of todo_file
(RESUME_STATE.md): `- [ ] item` open, `- [x] item` done; an open item that says BLOCKED or 卡住 is blocked.
5.0.0 (KI-045): a todo source that cannot be read (no file, no `TODO` heading, a broken task list) is not "all
done": the stop is BLOCKed once (`TODO_UNKNOWN`, saying to add the heading), unless a legal stop below applies; a guard
that cannot see the list must not wave the stop through. templates/RESUME_STATE.md has the `## TODO` section.

The three legal stops (nothing else is a reason; waiting for background work, or for the user to open a session or
act, is not one):
  1. BLOCKED_ON_PO      the marker (runtime.stop_gate.legal_marker) is in the last message or in the todo file
  2. usage stop line    usage at or over runtime.usage.stop_pct (usage_line.py reads it)
  3. all done           no open item
Rules, in order:
  N16  open items that are not blocked and none of the legal stops: BLOCK, naming the next doable item
  N17  any open item (a legal stop too): the wake file must hold a future `WAKE_AT: <ISO> window=<name>` for every
       window in wake_windows; missing: BLOCK. Nothing is needed when all is done. 5.0.0 (KI-046): the default
       "auto" asks only for the windows the platform's usage record reports (reset_time.reported_windows: a plan
       with no 5-hour window is not asked for one); a usage record that cannot be read, or reports no window, makes
       any one future WAKE_AT enough, with `~ WARN WAKE_WINDOWS_UNKNOWN`. A list (["5h", "week"]) is used as written.
  N2   the last message sent a request or dispatch (DISPATCH / SendMessage / 派工 / TEST REQUEST ...) and names no
       next check and no wake is recorded: REMIND (never blocks); dispatch records past ACK_BY are listed too
       (runtime.stop_gate.dispatch_log, read by dispatch_check.py --overdue).
  PO   (4.0.0 B8c) the last message cites a PO instruction with no source (dispatch_check.po_unsourced: PO 說 /
       PO 12-05：「...」 / per the PO ... and no 出處 / record id / existing file): REMIND; BLOCK with check --strict or
       runtime.stop_gate.po_source_strict (a relayed PO instruction is not an authorisation).
  N13  (4.0.0 B7, BREAKING) the last message says the work is done (runtime.stop_gate.done_claim; default: done,
       finished, completed, RESULT: PASS, 完成, 做完 and the like, not after a "not" / 未 / 沒) and shows no real
       output: BLOCK. runtime.stop_gate.done_needs_output false turns it off. 4.0.0 B9a: a claim word in a question
       ("Is it done?") or one that says part of the work ("half done", 完成一半, "completed; next ...") is not a
       claim. Real output is a ``` block (not a RESULT line) one of whose lines is in a tool result of the
       transcript (transcript_path in the hook input; with no transcript any such block counts), or a file the
       message names that was written in this turn (modified at or after the last prompt in the transcript, else
       within runtime.stop_gate.output_fresh_s seconds, default 3600) or that is an evidence record
       (evidence_record.py). A file that only exists, such as README.md, is not output. 4.0.0 B9c: a relative
       file name is looked up from the config's folder and from the current folder only when that folder is in the
       workspace (output_roots); a same-named fresh file in an unrelated current folder is not output.
Block once: with stop_hook_active true in the input, or when this session was already blocked for the same last
message (state file in state_dir: session id + message hash), or after max_consecutive blocks in a row, a BLOCK
becomes a REMIND. Output: `STOP_GATE: PASS|BLOCK|REMIND <why>`; hook exit codes as in _runtime.py.

leftovers (4.0.0 B7, N6 closing check; L-400-01, L-400-23, L-400-14, L-400-06): lists what this piece of work has not cleaned up,
read only (it never deletes, frees or stops anything):
  TEMP <path>            a temp file under the base folder (runtime.leftovers.temp_globs; .dw-*.tmp is a cut atomic write)
  LOCK <slot> pid=<n> alive|dead class=.. purpose=.. since=..   a slot in runtime.locks.dir, read with dwlock.py's
                         own reader (dwlock.snapshot, 4.0.0 B8c); alive = still held (free it with dwlock.py
                         release), dead = a stale file (dwlock.py status reclaims it)
  TIMER <id> at=<ISO> ...   (4.0.0 B8c) a wake timer in runtime.stop_gate.timer_registry not marked done: cancel the
                         platform timer when the work is over and run timer-done; TIMER_PAST: its time has passed.
                         stop_gate.py wake --write records its WAKE_AT there as id wake-<window> (a past one of those
                         is not listed); other wake tools add theirs with timer-add. Registry unset: a NOT_AVAILABLE
                         note; unreadable: a WARN note (notes are not counted).
  PROC <pid> alive       a PID in runtime.stop_tree.pid_file that still runs (stop it with pause_ctl.py stop, or drop
                         the line when it is meant to keep running)
  DUP_HEADING <heading> x<n>   the same heading twice in runtime.leftovers.resume_file (merge them)
  FAIL_NO_OWNER <line>   an open item that says FAIL / 失敗 without owner= and due=
  RESUME_BIG <bytes>     the resume file is over runtime.leftovers.resume_max_bytes: move old parts with
                         resume_archive.py (L-400-06)
  Last line `LEFTOVERS: CLEAN` (exit 0) or `LEFTOVERS: FOUND n` (exit 1), after a `NOW:` line from the clock.

wake --from-usage (5.0.0, KI-046) does only the windows the usage record reports (`WINDOW_ABSENT window=<w>` for
the others); a record that reports none gives both windows, UNKNOWN.
wake: prints `RESET_AT: <ISO> window=<w>` and `WAKE_AT: <reset + 2-3 min> window=<w>` from the platform's official
reset value, read by the shared R-13 reader tools/reset_time.py (Unix seconds or milliseconds, or ISO; an ISO time
without a zone is this computer's local time). It never infers a reset time: an unreadable value, 0, or a time already
past (the previous window) gives `RESET_AT: UNKNOWN window=<w>` and `WAKE_AT: <now + 30 min> window=<w> poll=30m`
(poll every 30 minutes).
--write replaces that window's lines in the wake file. 5.0.0 S3 (KI-238): it also arms a one-time OS task at WAKE_AT
through tools/wake_os.py (Task Scheduler / cron / launchd; `WAKE_OS: ARMED task=...`; one task per window, a new wake
replaces it) so the session is woken even when it is closed; `wake_os.py wakes` checks afterwards that it fired. Off:
runtime.stop_gate.wake_os false, DW_WAKE_OS=off or --no-os-wake; a --now run never arms. No scheduler: `WAKE_OS:
NOT_RUN ...` and the WAKE_AT line still stands.
Usage and the stop line come from usage_line.py (runtime.usage, its accounts map included: 4.0.0 B8c); OVER_EXEMPT
counts as the usage stop line.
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


def sibling(name):
    spec = importlib.util.spec_from_file_location(f"dw{name}", pathlib.Path(__file__).with_name(f"{name}.py"))
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


rt = sibling("_runtime")
BLOCKED_WORDS = re.compile(r"\bBLOCKED\b|卡住")
CHECKBOX = re.compile(r"^\s*[-*]\s+\[(?P<mark>[ xX~-])\]\s+(?P<text>.+?)\s*$")
WAKE_LINE = re.compile(r"^\s*(?:[-*]\s+)?WAKE_AT:\s*(?P<at>\S+)\s+window=(?P<window>\S+)")
SENT = re.compile(r"\bDISPATCH\s+\S|\bSendMessage\b|\bTEST REQUEST\b|\bsent (?:the )?(?:order|request|dispatch)|"
                  r"派工|已派|送出(?:工單|請求)|發出(?:工單|請求)", re.I)
SCHEDULED = re.compile(r"WAKE_AT|ScheduleWakeup|schedule[sd]? (?:a |the )?(?:next )?(?:check|wake)|next check|"
                       r"下次檢查|排(?:定|好)(?:檢查|喚醒)|喚醒時間", re.I)
UNKNOWN_POLL_MIN = 30
CONSECUTIVE = 3
DONE_CLAIM = (r"\b(?:all done|done|finished|completed|complete|RESULT:\s*PASS)\b|已完成|完成了|全部完成|做完了?|"
              r"大功告成")
NOT_BEFORE = re.compile(r"(?:\bnot(?:\s+yet)?|n't(?:\s+yet)?|\bnever|\bun|尚未|還沒有?|未|沒有?|不)\s*$", re.I)
# 4.0.0 B9a (P2-4): a claim word that only says part of the work, or leads on to the next step, is not a done claim
PART_BEFORE = re.compile(r"(?:\bhalf|\bpartly|\bpartially|\bmostly|\balmost|\bnearly|\bnot quite|差不多|快要?|接近|"
                         r"部分|一半)\s*$", re.I)
PART_AFTER = re.compile(r"^\s*(?:了?一半|一部分|部分|大半|[;；,，:：]\s*(?:next|then|now|after that|接下來|下一步|"
                        r"然後|再來)|[.。]\s*(?:next|then)\b)", re.I)
SENTENCE_END = re.compile(r"[.!?。！？\n]")


def done_claim(message, pattern=None):
    """4.0.0 B7 (N13): the first done-claim word in the message that no "not" / 未 / 沒 comes right before, or None.
    4.0.0 B9a: a word in a question (its sentence ends with ? / ？) or one that says part of the work ("half done",
    完成一半, "completed; next ...") is not a claim either."""
    try:
        claim = re.compile(pattern or DONE_CLAIM, re.I)
    except re.error:
        claim = re.compile(DONE_CLAIM, re.I)
    text = message or ""
    for hit in claim.finditer(text):
        before, after = text[max(0, hit.start() - 12):hit.start()], text[hit.end():hit.end() + 24]
        if NOT_BEFORE.search(before[-8:]) or PART_BEFORE.search(before) or PART_AFTER.search(after):
            continue
        end = SENTENCE_END.search(text, hit.end())
        if end and end.group(0) in "?？":
            continue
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


def todo_items(settings, base):
    """(items, why): items [(text, state)] with state open / blocked / done, or (None, why) when unreadable."""
    gate = settings["stop_gate"]
    if gate.get("todo_json"):
        path = rt.at(base, gate["todo_json"])
        try:
            data = json.loads(path.read_text(encoding="utf-8-sig"))
        except (OSError, ValueError) as error:
            return None, f"todo_json {path.name}: {type(error).__name__}"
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
            state = "done" if status in ("completed", "done", "deleted", "cancelled") else \
                "blocked" if status == "blocked" or item.get("blocked") or item.get("blockedBy") else "open"
            items.append((text, state))
        return items, None
    path = rt.at(base, gate["todo_file"])
    try:
        text = path.read_text(encoding="utf-8-sig")
    except OSError as error:
        return None, f"todo_file {path.name}: {type(error).__name__}"
    heading, inside, items, seen = gate["todo_heading"], False, [], False
    for line in text.splitlines():
        if line.startswith("#"):
            inside = heading.lower() in line.lower()
            seen = seen or inside
            continue
        hit = CHECKBOX.match(line) if inside else None
        if hit:
            body = hit["text"]
            state = "done" if hit["mark"] in "xX-" else "blocked" if BLOCKED_WORDS.search(body) else "open"
            items.append((body, state))
    if not seen:
        return None, f"todo_file {path.name}: no `{heading}` heading"
    return items, None


def wake_windows(settings, base, now):
    """{window: wake time} of the future WAKE_AT lines in the wake file (an unreadable file gives {})."""
    path = rt.at(base, settings["stop_gate"]["wake_file"])
    try:
        text = path.read_text(encoding="utf-8-sig")
    except OSError:
        return {}
    out = {}
    for line in text.splitlines():
        hit = WAKE_LINE.match(line)
        stamp = rt.parse_iso(hit["at"]) if hit else None
        if stamp is not None and stamp > now:
            out[hit["window"]] = stamp
    return out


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
    return result["state"] in ("STOP", "OVER_EXEMPT"), result["pct"]


def overdue_lines(settings, base, now):
    log = settings["stop_gate"].get("dispatch_log")
    if not log:
        return []
    try:
        text = rt.at(base, log).read_text(encoding="utf-8-sig")
    except OSError:
        return []
    return [f"OVERDUE {wo} ack_by={rt.iso(at)}" for wo, at in sibling("dispatch_check").overdue(text, now)]


def po_unsourced(message, settings, base):
    """4.0.0 B8c: the reason text when the message cites a PO instruction with no source, else None."""
    found = sibling("dispatch_check").po_unsourced(message or "", [base, pathlib.Path.cwd()])
    if not found:
        return None
    line, snippet = found[0]
    return (f"PO: the last message relays a PO instruction with no source (line {line}: {snippet}); name the PO "
            "原話檔 or the record line (出處: ..., DD- / PO- / OD-n); a relayed PO instruction is not an authorisation")


# 5.0.0 (KI-156): the stops of this file, each with its purpose, why a reminder is not enough and closings it must let
# through (rules_purpose_check.py check runs every negative through false_block_probe).
BLOCK_RULES = [
    {"id": "N13", "purpose": "a closing that says done must show the real output (a command block, a file or an "
     "evidence record)", "why_not_remind": "a done claim with nothing to check is what made the PO redo work; the "
     "turn can still add the output", "negatives": ["做到一半，下一步是跑測試", "Is it done?", "沒有完成，卡在登入",
                                                  "the build is half done; next I add the tests"]},
    {"id": "PO", "purpose": "a relayed PO instruction names its source", "why_not_remind": "it only blocks with "
     "--strict or po_source_strict; by default it is a reminder", "negatives": [
         "PO 說要先做 UI（出處：DD-016）", "下一步：跑 selftest", "the Director asked for a short report"]},
]


def false_block_probe(rule_id, negative):
    """True when the check RULE_ID would stop NEGATIVE (a closing message)."""
    if rule_id == "N13":
        return done_claim(negative) is not None
    if rule_id == "PO":
        return bool(sibling("dispatch_check").po_unsourced(negative, []))
    raise KeyError(rule_id)


def evaluate(message, settings, base, now, strict=False, transcript=None, config=None):
    """{"state": PASS|BLOCK|REMIND, "why": text, "notes": [lines]} for one closing (no state kept here).
    5.0.0 C3W hook #5 (KI-152): with config, the plan table(s) it names in `plan_table` are read too; their problems
    turn PASS into REMIND and ride along on any other state, never a BLOCK of their own."""
    result = verdict(message, settings, base, now, strict, transcript)
    plan = plan_lines(config)
    if not plan:
        return result
    more = f" (+{len(plan) - 3} more: plan_rows_check.py --config)" if len(plan) > 3 else ""
    why = "PLAN (KI-152, reminder): " + "; ".join(line.lstrip("✗ ") for line in plan[:3]) + more
    return {**result, "state": "REMIND" if result["state"] == "PASS" else result["state"],
            "why": result["why"] + " | " + why}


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
        return sibling("rule_hints").hook_lines("Stop", call, base, now=now,
                                                state_dir=rt.at(base, settings["stop_gate"]["state_dir"]))
    except Exception:  # noqa: BLE001
        return []


def verdict(message, settings, base, now, strict=False, transcript=None):
    """evaluate() without the plan tables: N16 / N17 / N2, the PO source check and N13."""
    result = closing(message, settings, base, now)
    po = po_unsourced(message, settings, base)
    if po is not None:
        if strict or settings["stop_gate"].get("po_source_strict") is True:
            result = {**result, "state": "BLOCK",
                      "why": (result["why"] + " | " + po) if result["state"] == "BLOCK" else po + " | " + result["why"]}
        elif result["state"] == "PASS":
            result = {**result, "state": "REMIND", "why": result["why"] + " | " + po}
        else:
            result = {**result, "why": result["why"] + " | " + po}
    claim = output_missing(message, settings, base, now, transcript)
    if claim is None:
        return result
    why = (f"N13: the last message says done ({claim!r}) and shows no real output; paste the command output in a "
           "``` block, or name a file written in this turn (log, screenshot) or an evidence record")
    if result["state"] == "BLOCK":
        return {**result, "why": result["why"] + " | " + why}
    return {**result, "state": "BLOCK", "why": why + " | " + result["why"]}


def closing(message, settings, base, now):
    """The N16 / N17 / N2 part of evaluate()."""
    gate, notes = settings["stop_gate"], []
    items, why = todo_items(settings, base)
    sent = bool(SENT.search(message or "")) and not SCHEDULED.search(message or "")
    wakes = wake_windows(settings, base, now)
    remind = []
    if sent and not wakes:
        remind.append("N2: a request or dispatch went out and no next check is scheduled; record WAKE_AT (or a "
                      "timer) to check its ACK")
    overdue = overdue_lines(settings, base, now)
    if overdue:
        remind.append("N2: dispatch records past ACK_BY with no ACK: " + "; ".join(overdue))
    marker = gate["legal_marker"]
    todo_text = ""
    if not gate.get("todo_json"):
        try:
            todo_text = rt.at(base, gate["todo_file"]).read_text(encoding="utf-8-sig")
        except OSError:
            todo_text = ""
    if items is None:  # 5.0.0 (KI-045): an unreadable list is not "all done"
        notes.append(f"~ WARN TODO_UNKNOWN {why}")
        legal = legal_stop(message, settings, base, now, marker, todo_text)
        if legal is not None:
            return {"state": "REMIND" if remind else "PASS", "why": " | ".join([legal, "todo unknown"] + remind),
                    "notes": notes}
        heading = gate.get("todo_heading") or "TODO"
        return {"state": "BLOCK", "notes": notes, "why": " | ".join([
            f"TODO_UNKNOWN: the todo list cannot be read ({why}), so open work cannot be ruled out; add a `## {heading}` "
            f"section to {gate.get('todo_file')} (`- [ ] item owner=<order> due=<date>`, `- [x]` when done; "
            "templates/RESUME_STATE.md has it) or set runtime.stop_gate.todo_json, then stop again"] + remind)}
    open_items = [t for t, s in items if s == "open"]
    blocked = [t for t, s in items if s == "blocked"]
    if not open_items and not blocked:
        return {"state": "REMIND" if remind else "PASS", "why": " | ".join(["legal stop: all done"] + remind),
                "notes": notes}
    legal = legal_stop(message, settings, base, now, marker, todo_text)
    problems = []
    if open_items and legal is None:
        problems.append(f"N16: open work left and no legal stop; next doable item: {open_items[0]} (the only legal "
                        f"stops: {marker}, usage stop line, all done; waiting for background work, or for the user "
                        "to open a session or act, is not one)")
    need, note = needed_windows(settings, base)
    if note:
        notes.append(note)
    missing = [w for w in need if w not in wakes] if need is not None else [] if wakes else ["any one (5h or week)"]
    if missing:
        problems.append(f"N17: work is open and no future WAKE_AT for window(s) {', '.join(missing)}; run "
                        "stop_gate.py wake --window W --reset <official reset> --write (unreadable reset: RESET_AT: "
                        "UNKNOWN, poll every 30 min)")
    if problems:
        return {"state": "BLOCK", "why": " | ".join(problems + remind), "notes": notes}
    return {"state": "REMIND" if remind else "PASS", "why": " | ".join([legal or "wake recorded"] + remind),
            "notes": notes}


def legal_stop(message, settings, base, now, marker, todo_text):
    """The legal-stop reason (the marker, or usage at the stop line), or None."""
    if marker in (message or "") or marker in todo_text:
        return f"legal stop: {marker}"
    stop, pct = usage_stop(settings, base, now)
    return f"legal stop: usage {pct:g}% at or over the stop line" if stop else None


def state_path(settings, base, session):
    safe = re.sub(r"[^A-Za-z0-9_.-]", "_", session or "default")[:80]
    return rt.at(base, settings["stop_gate"]["state_dir"]) / f"stop_gate-{safe}.json"


def hook(call, settings, base, now, fmt, config=None):
    message = call.get("last_assistant_message") if isinstance(call.get("last_assistant_message"), str) else ""
    result = evaluate(message, settings, base, now, transcript=call.get("transcript_path"), config=config)
    hints = rule_hint_lines(call, settings, base, now)  # 5.0.0 C3W hook #1: after the verdict, never part of it
    tail = "".join("\n" + line for line in hints)
    for line in result["notes"]:
        print(line)
    path = state_path(settings, base, call.get("session_id") if isinstance(call.get("session_id"), str) else None)
    try:
        state = json.loads(path.read_text(encoding="utf-8"))
        state = state if isinstance(state, dict) else {}
    except (OSError, ValueError):
        state = {}
    digest = hashlib.sha256(message.encode("utf-8", "replace")).hexdigest()[:16]
    if result["state"] != "BLOCK":
        if state.get("consecutive"):
            state["consecutive"] = 0
            sibling("_common").write_json_atomic(path, state)
        if result["state"] == "REMIND":
            return rt.hook_remind(f"STOP_GATE: REMIND {result['why']}{tail}")
        print(f"STOP_GATE: PASS {result['why']}{tail}")
        return 0
    max_blocks = settings["stop_gate"]["max_blocks"]
    again = state.get("hash") == digest and state.get("blocks", 0) >= max_blocks
    if call.get("stop_hook_active") is True or again or state.get("consecutive", 0) >= CONSECUTIVE:
        return rt.hook_remind(f"STOP_GATE: REMIND (already blocked once) {result['why']}{tail}")
    state = {"hash": digest, "blocks": (state.get("blocks", 0) + 1) if state.get("hash") == digest else 1,
             "consecutive": state.get("consecutive", 0) + 1, "at": rt.iso(now)}
    sibling("_common").write_json_atomic(path, state)
    return rt.hook_block(f"STOP_GATE: BLOCK {result['why']}{tail}", fmt)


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
    """DUP_HEADING / FAIL_NO_OWNER / RESUME_BIG lines for the resume file; [] when it is missing."""
    try:
        raw = path.read_bytes()
    except OSError:
        return []
    out, counts = [], {}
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
        if item and re.search(r"\bFAIL|失敗", item.group(1)) and not (
                re.search(r"\bowner\s*=", item.group(1)) and re.search(r"\bdue\s*=", item.group(1))):
            out.append(f"FAIL_NO_OWNER {item.group(1)[:120]} (add owner=<who> due=<ISO date>)")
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
        word = "TIMER_PAST" if past else "TIMER"
        lines.append(f"{word} {t.get('id')} at={t.get('at')} by={t.get('by')} what={t.get('what')} (cancel the "
                     "platform timer when it is no longer needed, then stop_gate.py timer-done --id)")
    return lines, []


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
        lines += resume_findings(resume, conf["resume_max_bytes"])
    return lines


def wake_lines(window, reset_value, now, margin):
    value = None if str(reset_value).strip().upper() == "UNKNOWN" else reset_value
    reader = sibling("reset_time")
    plan = reader.wake_plan(official=value, now=now, margin=margin * 60)
    reset = None if plan["source"] != "official" else reader.parse_reset(plan["reset_at"])
    if reset is None:
        wake = now + datetime.timedelta(minutes=UNKNOWN_POLL_MIN)
        return [f"RESET_AT: UNKNOWN window={window}", f"WAKE_AT: {rt.iso(wake)} window={window} poll=30m"]
    return [f"RESET_AT: {rt.iso(reset)} window={window}",
            f"WAKE_AT: {rt.iso(rt.suggest_wake(reset, margin))} window={window}"]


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
    ap.add_argument("--margin", type=int, default=2, choices=(2, 3), help="minutes after the reset (2 or 3)")
    ap.add_argument("--write", action="store_true", help="wake: replace the window's lines in the wake file")
    ap.add_argument("--no-os-wake", action="store_true", help="wake --write: do not arm the OS scheduler (wake_os)")
    ap.add_argument("--strict", action="store_true", help="check: a PO instruction cited with no source blocks")
    ap.add_argument("--id", help="timer-add / timer-done: the timer's id")
    ap.add_argument("--at", help="timer-add: when it fires (ISO)")
    ap.add_argument("--what", default="", help="timer-add: what it wakes up and why")
    ap.add_argument("--by", default="", help="timer-add: the tool or session that set it")
    a = ap.parse_args(argv)
    try:
        settings, base = rt.load_runtime(a.config)
        now = rt.now_utc(a.now)
    except ValueError as error:
        if a.hook:
            return rt.hook_remind(f"~ WARN STOP_GATE_CONFIG {error}; not blocked")
        print(f"STOP_GATE: INVALID {error}")
        return 2
    if a.hook:
        return hook(rt.read_hook_input(), settings, base, now, a.hook_format, a.config)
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
        for window, value in pairs:
            lines = wake_lines(window, "UNKNOWN" if value is None else value, now, a.margin)
            for out in lines:
                print(out)
            if a.write:
                wake_file = rt.at(base, settings["stop_gate"]["wake_file"])
                write_wake(wake_file, window, lines)
                record_wake(settings, base, window, lines, wake_file, now)
                os_wake(settings, base, window, lines, a)  # 5.0.0 S3 (KI-238)
        return 0
    result = evaluate(a.message, settings, base, now, a.strict, config=a.config)
    for line in result["notes"]:
        print(line)
    print(f"STOP_GATE: {result['state']} {result['why']}")
    return 1 if result["state"] == "BLOCK" else 0


if __name__ == "__main__":
    raise SystemExit(main())

#!/usr/bin/env python3
"""Antigravity lifecycle hook bridge (SessionStart / PostToolUse / PreInvocation / Stop, 6.1.1+agy.16).

Provides unified single-process PostToolUse dispatch (`post-tool --audit-log --inject-scan`),
SessionStart resume header injection (with P-LANG + N6 NOW line and optional N11 rules-load
recording via `doctor.py --rules-load-record`), PreInvocation queued-warning + compaction
re-injection + optional P-LANG prompt reminder, and Stop checks wiring base 4.0.0 hooks
(`lang_check --hook stop`, `stop_gate --hook stop`, `round_check --hook stop`) plus
worktree-aware RESUME_STATE freshness (G6).

5.0.0 KI-017: with `--brief`, PreInvocation also approves a LOCKED BRIEF.md from the chat record
(`agy_approval.py`): the card's 使用者確認原話 must appear in a USER_EXPLICIT step of this conversation's
host transcript (or in the answer to an ask_question), never in agent text; then it writes the same
snapshot + approval record `spec_gate.py approve` writes. Nobody runs a command by hand.

6.0.0 KI-359, KI-375, KI-343: PreInvocation is the one hook whose text is known to reach the model, so it alone hands out the
reminders kept in the base's notices.py and the queue of this bridge, and marks them after its answer is printed.
6.0.0 KI-404: a check that could not look is kept in UNCHECKED and said there too, once per conversation and cause; the start
of a session says when reminders cannot arrive. No error in here stops a turn.
"""
import argparse
import contextlib
import datetime
import glob
import hashlib
import io
import json
import os
import pathlib
import re
import subprocess
import sys

HERE = pathlib.Path(__file__).resolve().parent


def _load_common():
    import importlib.util
    spec = importlib.util.spec_from_file_location("_agy_bridge_common", HERE / "agy_common.py")
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


_COMMON = _load_common()

STOP_TERMINATION_REASONS = {"NO_TOOL_CALL", "MODEL_STOP", "END_TURN"}


def load_sibling(name):
    """Load sibling adapter or frozen base tool module cleanly."""
    return _COMMON.load_sibling(HERE, name, prefix="_agy_bridge_")


UNCHECKED = []  # (what, error) of this run: checks that could not look; main() hands them over (_COMMON.unchecked_new)
SEEN = {}  # the conversation of this run

safe_cid = _COMMON.safe_cid
queue_alert = _COMMON.queue_alert


MOMENT_OF = {"session-start": "SessionStart", "post-tool": "PostToolUse", "pre-invocation": "PreInvocation", "stop-check": "Stop"}


def read_stdin_json():
    """Parse JSON object from stdin, returning {} on empty or malformed input (malformed is said, KI-404)."""
    try:
        raw = _COMMON.hook_text()
        if not raw.strip():
            return {}
        data = json.loads(raw)
        if not isinstance(data, dict):
            raise ValueError("not a JSON object")
    except Exception as error:  # noqa: BLE001 - no error in here stops a turn
        UNCHECKED.append(("這個 hook 收到的內容（讀不懂，所以這一步沒有檢查也沒有記錄）", error))
        return {}
    SEEN["cid"], SEEN["payload"] = data.get("conversationId"), data
    return data


def _alive(pid):
    try:
        return _COMMON.load_base_tool("_runtime", here=HERE, prefix="_agy_bridge_").owner_alive(pid)
    except Exception:  # noqa: BLE001 - not known: leave that process its file
        return True


def drain_alerts(state_dir, conv_id):
    """(the queued messages of `conv_id`, the files that hold them). 6.0.0 (KI-359): a file is deleted by alerts_given(), once
    the hook has printed its answer; one left by a hook that ended before that is read again."""
    folder = pathlib.Path(state_dir)
    names = dict.fromkeys((safe_cid(conv_id), safe_cid(None)))  # `default`: queued by a hook that got no conversation id
    files = []
    for name in names:
        for left in sorted(folder.glob(f"draining_{glob.escape(name)}_*.jsonl")):
            pid = left.stem.rsplit("_", 1)[1]
            if pid.isdigit() and (int(pid) == os.getpid() or not _alive(int(pid))):
                files.append(left)
    for name in names:
        path = folder / f"pending_{name}.jsonl"
        if not path.is_file():
            continue
        tmp = folder / f"draining_{name}_{os.getpid()}.jsonl"
        try:
            if tmp in files:  # the same process number as a hook that died
                tmp.write_bytes(tmp.read_bytes() + path.read_bytes())
                path.unlink()
            else:
                os.replace(path, tmp)
                files.append(tmp)
        except OSError:
            pass
    messages = []
    for file in files:
        try:
            lines = file.read_text(encoding="utf-8", errors="replace").splitlines()
        except OSError:
            continue
        for line in lines:
            try:
                item = json.loads(line)
            except ValueError:
                continue
            if isinstance(item, dict) and isinstance(item.get("message"), str) and item["message"] not in messages:
                messages.append(item["message"])
    return messages, files


def alerts_given(files):
    for file in files:
        try:
            pathlib.Path(file).unlink()
        except OSError:
            pass


def render_resume_text(resume_path, max_bytes=None, config=None):
    """Render RESUME_STATE header + open sections via base `tools/resume_inject.py` (with LANG + NOW)."""
    ri = load_sibling("resume_inject")
    path = pathlib.Path(resume_path)
    try:
        text = path.read_text(encoding="utf-8-sig", errors="replace")
    except OSError as err:
        return f"[agy_hook_bridge] no RESUME_STATE read from {path.as_posix()} ({type(err).__name__}); inspect project state manually."
    lang_str = None
    if config:
        try:
            lc = load_sibling("lang_check")
            settings, problems = lc.load_config(config)
            if settings and not problems:
                lang_str = ri.lang_line(text, settings)
        except Exception as error:  # noqa: BLE001
            UNCHECKED.append(("對話語言的設定", error))
    now_str = ri.now_text() if hasattr(ri, "now_text") else None
    # 6.0.0 (KI-476): the base's own caps, 3 KB with the four header keys, a file without them as before
    max_bytes = max_bytes or (ri.MAX_BYTES if ri.header_rows(ri.uncommented(text)) else ri.OLD_MAX_BYTES)
    shown = ri.render(text, path.as_posix(), max_bytes, ri.DEFAULT_SECTIONS, lang=lang_str, now=now_str).rstrip(chr(10))
    # 6.0.0 (KI-405): the lines the base's own hook adds: a header older than the notes, what waits for the user, a wake that did not come
    more = [*ri.project_lines_of(path, text, config), ri.missed_wake_line(config)]
    return "\n".join([shown, *(line for line in more if line)])


def _extract_msg_text(obj):
    if not isinstance(obj, dict):
        return ""
    msg = obj.get("message") if isinstance(obj.get("message"), dict) else obj
    for key in ("content", "text", "response"):
        val = msg.get(key)
        if isinstance(val, str) and val.strip():
            return val
        if isinstance(val, list):
            parts = [b["text"] for b in val if isinstance(b, dict) and b.get("type") == "text" and isinstance(b.get("text"), str)]
            joined = chr(10).join(parts)
            if joined.strip():
                return joined
    return ""


def extract_last_assistant_message(payload):
    """Extract latest assistant reply from hook payload or Antigravity/Claude transcriptPath."""
    direct = payload.get("last_assistant_message")
    if isinstance(direct, str) and direct.strip():
        return direct
    tp = payload.get("transcriptPath") or payload.get("transcript_path")
    if not isinstance(tp, str) or not tp.strip():
        return ""
    p = pathlib.Path(tp)
    if not p.is_file():
        return ""
    try:
        raw = p.read_bytes()[-2_000_000:]
    except OSError:
        return ""
    entries = []
    for line in raw.decode("utf-8", errors="replace").splitlines():
        if not line.strip():
            continue
        try:
            obj = json.loads(line)
        except ValueError:
            continue
        if isinstance(obj, dict):
            entries.append(obj)
    parts = []
    for obj in reversed(entries):
        src = str(obj.get("source") or "").upper()
        typ = str(obj.get("type") or "").upper()
        msg = obj.get("message") if isinstance(obj.get("message"), dict) else obj
        role = str(msg.get("role") or "").lower()
        txt = _extract_msg_text(obj)
        # KI-452: a tool's answer is source MODEL too (type GENERIC, RUN_COMMAND, ...): a file or a log read, not a word of the reply
        is_assistant = typ in ("PLANNER_RESPONSE", "ASSISTANT_RESPONSE") or not typ and src == "MODEL" or role == "assistant"
        is_user = (src in ("USER_EXPLICIT", "USER") or typ == "USER_INPUT" or role == "user")
        if is_assistant and txt.strip():
            parts.append(txt)
        elif is_user and txt.strip() and parts:
            break
    return (chr(10) * 2).join(reversed(parts))


def _record_rules_load_via_doctor(log_path, session_id, agent_id, file_path=""):
    """Invoke frozen `tools/doctor.py --rules-load-record` (N11). Never raises or blocks."""
    try:
        doctor_py = _COMMON.find_base_tools(HERE) / "doctor.py"
        row = {"session_id": str(session_id or "default"), "agent_id": str(agent_id or "")}
        if file_path:
            row["file_path"] = str(file_path)
        done = subprocess.run(
            [sys.executable, "-B", "-I", "-X", "utf8", str(doctor_py), "--rules-load-record", str(log_path)],
            input=json.dumps(row, ensure_ascii=False),
            capture_output=True,
            text=True,
            encoding="utf-8",
            errors="replace",
            timeout=10,
        )
        if done.returncode:
            raise RuntimeError(f"exit {done.returncode}: {_last_line(done)}")
    except Exception as error:  # noqa: BLE001
        UNCHECKED.append(("規則檔載入紀錄（沒寫進去）", error))


def _last_line(done):
    return ([line.strip() for line in (done.stderr or done.stdout or "").splitlines() if line.strip()] or ["no output"])[-1]


def _has_valid_rule_trigger(rule_path):
    try:
        text = pathlib.Path(rule_path).read_text(encoding="utf-8-sig", errors="replace").replace(chr(13) + chr(10), chr(10))
    except OSError:
        return False
    lines = text.split(chr(10))
    if not lines or lines[0].strip() != "---":
        return False
    found_trigger = False
    for line in lines[1:]:
        s = line.strip()
        if s == "---":
            return found_trigger
        if re.match(r"^trigger\s*:\s*(always_on|model_decision|glob|manual)\s*(?:#.*)?$", s):
            found_trigger = True
    return False


def _discover_workspace_rules(repo_dir):
    rp = pathlib.Path(repo_dir)
    if not rp.is_dir():
        return []
    found = []
    for name in ("AGENTS.md", "GEMINI.md"):
        cand = rp / name
        if cand.is_file():
            found.append(name)
    for rel_dir in (".agent/rules", ".agents/rules"):
        rdir = rp / rel_dir
        if rdir.is_dir():
            for md in sorted(rdir.glob("*.md")):
                if md.is_file() and _has_valid_rule_trigger(md):
                    found.append(f"{rel_dir}/{md.name}")
    return found


def _scan_tail_step(path, step_idx, max_scan_bytes=2 * 1024 * 1024):
    return _COMMON.scan_tail_for_step(path, step_idx, require_generic=False, max_scan_bytes=max_scan_bytes)


def find_step_text(transcript_path, step_idx):
    """Extract step content for `step_idx` from tail, checking `transcript_full.jsonl` only if truncated."""
    if not transcript_path or step_idx is None:
        return ""
    tp = pathlib.Path(transcript_path)
    obj = _scan_tail_step(tp, step_idx)
    if obj is None:
        return ""
    if obj.get("truncated_fields"):
        full = tp.with_name("transcript_full.jsonl")
        if full.is_file() and full.resolve() != tp.resolve():
            full_obj = _scan_tail_step(full, step_idx)
            if full_obj is not None:
                obj = full_obj
    content = obj.get("content")
    return content if isinstance(content, str) else ""


def file_head_sha(path, nbytes=512):
    """Return SHA-256 hex digest of leading `nbytes` to detect rotation/truncation."""
    if nbytes <= 0:
        return None
    try:
        with open(path, "rb") as fh:
            return hashlib.sha256(fh.read(nbytes)).hexdigest()
    except OSError:
        return None


def _track_checkpoints_state(transcript_path, prev_count=0, prev_offset=0, prev_head_sha=None, prev_head_len=None):
    """Incrementally count CHECKPOINT steps with prefix-hash rotation detection."""
    if not transcript_path:
        return prev_count, prev_offset, prev_head_sha, prev_head_len or 0, False
    tp = pathlib.Path(transcript_path)
    if not tp.is_file():
        return 0, 0, None, 0, False
    try:
        size = tp.stat().st_size
    except OSError:
        return prev_count, prev_offset, prev_head_sha, prev_head_len or 0, False
    cmp_len = prev_head_len if (isinstance(prev_head_len, int) and prev_head_len > 0) else min(prev_offset, 512)
    cur_cmp_sha = file_head_sha(tp, cmp_len) if cmp_len > 0 else None
    rotated = bool(prev_offset > 0 and (size < prev_offset or (prev_head_sha and cur_cmp_sha and cur_cmp_sha != prev_head_sha)))
    if size == prev_offset and not rotated:
        out_len = prev_head_len if (isinstance(prev_head_len, int) and prev_head_len > 0) else min(prev_offset, 512)
        return prev_count, prev_offset, prev_head_sha or file_head_sha(tp, 512), out_len, False
    if rotated:
        prev_count, prev_offset = 0, 0
    added = 0
    new_offset = prev_offset
    try:
        with open(tp, "rb") as fh:
            fh.seek(prev_offset)
            raw = fh.read()
        last_nl = raw.rfind(b"\n")
        if last_nl >= 0:
            complete = raw[:last_nl + 1]
            new_offset = prev_offset + len(complete)
            for line in complete.splitlines():
                if b'"CHECKPOINT"' not in line:
                    continue
                try:
                    obj = json.loads(line.decode("utf-8", errors="replace"))
                except ValueError:
                    continue
                if isinstance(obj, dict) and obj.get("type") == "CHECKPOINT":
                    added += 1
    except OSError:
        out_len = prev_head_len if (isinstance(prev_head_len, int) and prev_head_len > 0) else min(prev_offset, 512)
        return prev_count, prev_offset, prev_head_sha, out_len, False
    new_head_len = min(new_offset, 512)
    new_head_sha = file_head_sha(tp, new_head_len) if new_head_len > 0 else None
    return prev_count + added, new_offset, new_head_sha, new_head_len, rotated


def track_checkpoints_incremental(transcript_path, prev_count=0, prev_offset=0, prev_head_sha=None, prev_head_len=None):
    cur, new_off, new_sha, _, rotated = _track_checkpoints_state(
        transcript_path, prev_count, prev_offset, prev_head_sha, prev_head_len
    )
    return cur, new_off, new_sha, rotated


def count_checkpoints_incremental(transcript_path, prev_count=0, prev_offset=0):
    cur, off, _, _ = track_checkpoints_incremental(transcript_path, prev_count, prev_offset, None)
    return cur, off


def count_checkpoints(transcript_path):
    return count_checkpoints_incremental(transcript_path, 0, 0)[0]


def _poll_line(args, payload, tool_name, tool_args, status, body):
    """6.0.0 (KI-426): what the base poll_hint.py says about this look at work that runs, or "". It runs in this process on the call in the
    base's shape: a look at a task (manage_task) is TaskOutput, a .txt opened with the read tool is the same look as Get-Content."""
    ph, low = _COMMON.load_base_tool("poll_hint", here=HERE, prefix="_agy_bridge_"), (tool_name or "").lower()
    event = _post_tool_hint_call(payload)
    if low == "manage_task" and str(tool_args.get("Action") or "").lower() in ("status", "get", "read", "view", "output"):
        event = {"tool_name": "TaskOutput", "tool_input": {"task_id": str(tool_args.get("TaskId") or "")}}
    given = dict((event or {}).get("tool_input") or {})
    if event and event.get("tool_name") == "Read" and str(given.get("file_path") or "").lower().endswith(".txt"):
        event, given = dict(event, tool_name="PowerShell"), {"command": f'Get-Content "{given["file_path"]}" # {json.dumps(tool_args, sort_keys=True)}'}
    if not event or event.get("tool_name") not in ph.LOOKS:
        return ""
    body = body if isinstance(body, str) else ""
    if low == "run_command" and str(status or "").upper() == "RUNNING":  # sent to the background: the host says when it ends
        given["run_in_background"] = True
    look = ph.look_of(event["tool_name"], given, body)
    if not (look["targets"] or look["jobs"] or look["waits"] >= ph.LONG_WAIT):
        return ""
    event = dict(event, tool_input=given, tool_response=body, session_id=str(payload.get("conversationId") or ""), transcript_path=_talk_copy(payload),
                 cwd=str(given.get("cwd") or _event_repo(payload) or "."))
    kept = sys.stdin
    try:
        sys.stdin = io.TextIOWrapper(io.BytesIO(json.dumps(event, ensure_ascii=False).encode("utf-8")), encoding="utf-8")
        with contextlib.redirect_stdout(io.TextIOWrapper(io.BytesIO(), encoding="utf-8")) as out:
            ph.main(["--state-dir", str(args.state_dir), "--window", str(args.poll_window), "--times", str(args.poll_times)])
            out.flush()
            text = out.buffer.getvalue().decode("utf-8")
    finally:
        sys.stdin = kept
    return "poll_hint: " + json.loads(text)["hookSpecificOutput"]["additionalContext"] if text.strip() else ""


def _hook_commands(group, event):
    """The commands of one event of a hooks.json group; a group that is switched off has none."""
    rows = group.get(event) if isinstance(group, dict) and group.get("enabled") is not False else None
    for row in rows if isinstance(rows, list) else []:
        for hook in (row.get("hooks") if isinstance(row, dict) and "hooks" in row else [row]) or []:
            if isinstance(hook, dict) and isinstance(hook.get("command"), str):
                yield hook["command"]


def delivery_gaps(state_dir, repo):
    """6.0.0 KI-404: why reminders would not arrive on this install: the folder they are kept in (tried for real), and in the
    project's .agents/hooks.json the guard that puts them there and the PreInvocation hook that takes them out."""
    gaps = []
    if not state_dir:
        gaps.append("這個 hook 沒有 --state-dir")
    else:
        probe = pathlib.Path(state_dir) / f"probe_{os.getpid()}.tmp"
        try:
            probe.parent.mkdir(parents=True, exist_ok=True)
            probe.write_text("x", encoding="utf-8")
            probe.unlink()
        except OSError as error:
            gaps.append(f"放提醒的資料夾寫不進去（{type(error).__name__}）")
    path = pathlib.Path(repo) / ".agents" / "hooks.json" if repo else None
    if path is None or not path.is_file():
        return gaps
    try:
        data = json.loads(path.read_text(encoding="utf-8-sig"))
        if not isinstance(data, dict):
            raise ValueError("not a JSON object")
    except (OSError, ValueError) as error:
        return gaps + [f".agents/hooks.json 讀不到（{type(error).__name__}）"]

    def folder_of(command, flag):
        value = _COMMON.extract_opt(_COMMON.split_cmd_tokens(command), flag)
        return _COMMON.norm_path_key(pathlib.Path(repo) / value) if value else ""

    guard = [c for g in data.values() for c in _hook_commands(g, "PreToolUse") if "agy_guard.py" in c]
    out = [c for g in data.values() for c in _hook_commands(g, "PreInvocation") if "agy_hook_bridge.py" in c and "pre-invocation" in c]
    given = {folder_of(c, "--state-dir") for c in out}
    if not out:
        gaps.append("hooks.json 沒有 PreInvocation 的 agy_hook_bridge.py，提醒沒有人送出去")
    for command in guard:
        kept = folder_of(command, "--bridge-state")
        if not kept:
            gaps.append("守門（agy_guard.py）沒有 --bridge-state，它的提醒沒有地方放")
        elif out and kept not in given:
            gaps.append("守門放提醒的資料夾和 PreInvocation 讀的不是同一個")
    return list(dict.fromkeys(gaps))


def cmd_session_start(args):
    """Handle Antigravity SessionStart hook."""
    payload = read_stdin_json()
    steps, resumed = [], False
    cfg_path = getattr(args, "config", None)
    if args.resume:
        text = render_resume_text(args.resume, args.max_bytes, config=cfg_path)
        resumed = pathlib.Path(args.resume).is_file()
        steps.append({"systemMessage": {"systemMessage": text}})
    try:
        gaps = delivery_gaps(args.state_dir, _event_repo(payload) or getattr(args, "repo", None))
    except Exception as error:  # noqa: BLE001 - not known is said, the session starts
        gaps = [f"沒查成（{type(error).__name__}: {error}）"]
    if gaps:
        steps.append({"systemMessage": {"systemMessage": f"~ WARN REMINDERS_NOT_DELIVERED 提醒送不到：{'；'.join(gaps)}。擋下照常；這次對話收不到的"
                                                         "提醒，請自己看 DIRECTOR/ 裡的紀錄，並重跑 agy_setup.py --apply 修好"}})
    if args.banner:
        ws = payload.get("workspacePaths") or []
        ws_label = pathlib.Path(ws[0]).name if ws else "workspace"
        steps.append({
            "systemMessage": {
                "systemMessage": "",
                "metadata": {"user_markdown": f"> **agydw** 已載入（`{ws_label}`）— RESUME_STATE {'已注入' if resumed else '沒有讀到'}。"},
            }
        })
    if args.state_dir and payload.get("transcriptPath"):
        folder = pathlib.Path(args.state_dir)
        folder.mkdir(parents=True, exist_ok=True)
        meta_file = folder / f"compaction_{safe_cid(payload.get('conversationId'))}.json"
        cur, off, hsha, hlen, _ = _track_checkpoints_state(payload.get("transcriptPath"), 0, 0, None, None)
        _COMMON.write_text_atomic(meta_file, json.dumps({"checkpoints": cur, "offset": off, "head_sha": hsha, "head_len": hlen}))

    # Optional N11 rules-load recording (SessionStart fallback since Antigravity has no InstructionsLoaded event)
    rules_log = getattr(args, "rules_load_log", None)
    sess_log = getattr(args, "sessions_log", None)
    if cfg_path and (not rules_log or not sess_log):
        try:
            rt = load_sibling("_runtime")
            settings, base = rt.load_runtime(cfg_path)
            rl_cfg = settings.get("rules_load") or {}
            if not rules_log and rl_cfg.get("log"):
                rules_log = str(rt.at(base, rl_cfg.get("log")))
            if not sess_log and rl_cfg.get("sessions_log"):
                sess_log = str(rt.at(base, rl_cfg.get("sessions_log")))
        except Exception as error:  # noqa: BLE001
            UNCHECKED.append(("director_work.json 的 runtime.rules_load", error))
    if rules_log or sess_log:
        cid = payload.get("conversationId") or payload.get("session_id") or "default"
        agent_id = payload.get("agentId") or payload.get("subagentId") or payload.get("agent_id") or ""
        if sess_log:
            _record_rules_load_via_doctor(sess_log, cid, agent_id)
        if rules_log:
            repo_dir = getattr(args, "repo", None) or payload.get("cwd") or ((payload.get("workspacePaths") or [None])[0]) or "."
            for rel_rule in _discover_workspace_rules(repo_dir):
                _record_rules_load_via_doctor(rules_log, cid, agent_id, file_path=rel_rule)

    if args.state_dir:
        steps += [{"systemMessage": {"systemMessage": line}} for line in _COMMON.unchecked_new(args.state_dir, SEEN.get("cid"), UNCHECKED)]
        UNCHECKED.clear()
    print(json.dumps({"injectSteps": steps} if steps else {}, ensure_ascii=False))
    return 0


def _rule_hint_lines(event, call, repo):
    """5.0.0 C4V A8 (C3W hook #1): the base rule_hints reminders (HINT lines) of this event. agy's PostToolUse does not
    go through the base audit_log, and its Stop goes through stop_gate only with --stop-gate, so the bridge asks
    rule_hints itself. Reminders only: any failure gives none, never a different decision."""
    try:
        rh = _COMMON.load_base_tool("rule_hints", here=HERE, prefix="_agy_bridge_")
        return own_hint_lines(rh, event, call, repo)
    except Exception as error:  # noqa: BLE001
        UNCHECKED.append(("規則提醒（rule_hints）", error))
        return []


def own_hint_lines(rh, event, call, repo, mark=True):
    """The base's reminders of this event without those kept in notices.py: on this host only the text of PreInvocation (and
    SessionStart) is known to reach the model, so cmd_pre_invocation alone hands those out and marks them (6.0.0, KI-359)."""
    pending = []
    lines = list(rh.hook_lines(event, call, pathlib.Path(repo), pending=pending))
    kept = {part.strip() for item in pending if "sources" in item for text in _box_texts(item["box"], item["sources"]) for part in [text, *str(text).splitlines()]}
    if mark:
        rh.delivered([item for item in pending if "sources" not in item], None)
    return [line for line in lines if line.strip() not in kept]


def _box_texts(box, sources):
    held = _COMMON.load_base_tool("notices", here=HERE, prefix="_agy_bridge_").read_box(box)
    return [held[source].get("text") for source in sources if source in held]


def _new_user_step(state_dir, conv_id, log):
    """(the index of the newest message the user typed, is it new since the last model call, the state to keep once the answer is
    printed). Reads only what was added to the host's log. None: nobody has typed here (a subagent's conversation)."""
    path = pathlib.Path(state_dir) / f"user_{safe_cid(conv_id)}.json"
    try:
        kept = json.loads(path.read_text(encoding="utf-8"))
        offset, last = int(kept["offset"]), kept.get("step")
    except (OSError, ValueError, TypeError, KeyError):
        offset, last = 0, None
    if os.path.getsize(log) < offset:
        offset, last = 0, None
    newest = last
    with open(log, "rb") as fh:
        fh.seek(offset)
        for line in fh:
            if not line.endswith(b"\n"):
                break
            offset += len(line)
            if b"USER_INPUT" not in line:
                continue
            try:
                step = json.loads(line)
            except ValueError:
                continue
            if isinstance(step, dict) and (step.get("source"), step.get("type")) == ("USER_EXPLICIT", "USER_INPUT"):
                newest = step.get("step_index", newest)
    return newest, newest != last, (path, json.dumps({"offset": offset, "step": newest}))


REFUSED = re.compile(r"permission check failed for (.+?): user denied", re.S)  # Antigravity's own words, in the `error` field of the step


def _ended_by_a_refusal(log, step):
    """KI-582: "" or a line about the turn before the user's message STEP. When nobody can say yes to a step Antigravity asks about, it ends the turn there: no
    answer, and no Stop hook (tried with 1.6.4), so he saw an empty reply. The next message is the first moment a hook can say so."""
    size = os.path.getsize(log)
    with open(log, "rb") as fh:
        fh.seek(max(0, size - (4 << 20)))
        lines = fh.read().splitlines()
    last = None
    for line in lines:
        try:
            row = json.loads(line)
        except ValueError:
            continue
        if not isinstance(row, dict) or row.get("step_index") is None or row["step_index"] >= step:
            continue
        if row.get("source") in ("MODEL", "USER_EXPLICIT"):
            last = row
    found = REFUSED.match(str(last.get("error") or "")) if last and last.get("status") == "ERROR" else None
    if not found:
        return ""
    what = " ".join(found[1].split())
    return (f"~ NOTE LAST_TURN_REFUSED 上一輪停在這一步，Antigravity 要人同意才做而沒有得到同意（沒人在場，或他按了不同意），使用者可能只看到空白：{what[:200]}{'…' if len(what) > 200 else ''}。"
            "這次先用一句話告訴他哪一步沒做、他可以怎麼做（自己執行，或在 Antigravity 允許這一步），再回他這次說的；不要換寫法硬做")


def _waiting_notices(args, payload):
    """(texts, what marks them as given after the answer is printed). 6.0.0 (KI-359, KI-375, KI-343): the reminders kept in
    notices.py, for the director's conversation. At a new message of the user the conversation is read first."""
    conv_id, repo = payload.get("conversationId"), _event_repo(payload)
    if getattr(args, "config", None) and (repo is None or _COMMON.load_base_tool("notices", here=HERE, prefix="_agy_bridge_").home(repo) is None):
        repo = pathlib.Path(args.config).resolve().parent  # KI-637: also when the conversation stands in a folder of no project
    has_entry, is_director = _registered(args.sessions, conv_id)
    if not conv_id or repo is None or (has_entry and not is_director):
        return [], None
    log = load_sibling("agy_approval").transcript_for(payload, args.brain_root)[0]
    if log is None:
        return [], None
    step, new, keep = _new_user_step(args.state_dir, conv_id, log)
    if step is None:
        return [], None
    first = not (pathlib.Path(args.state_dir) / f"user_{safe_cid(conv_id)}.json").exists()
    texts, pending = _taken_over(args, conv_id), []
    if new and (refused := _ended_by_a_refusal(log, step)):
        texts.append(refused)
    rh = _COMMON.load_base_tool("rule_hints", here=HERE, prefix="_agy_bridge_")
    notices = _COMMON.load_base_tool("notices", here=HERE, prefix="_agy_bridge_")
    home = notices.home(repo)
    if new and home is not None:
        # 6.1.0: what the base's own start and prompt hooks say: what the user decided, whole, then only what is new (KI-511); what a start can see (KI-540)
        texts += notices.told(home, conv_id)
        texts += _COMMON.load_base_tool("resume_inject", here=HERE, prefix="_agy_bridge_").known_now(home.parent) if first else []
        said, copy = _hear(home.parent, conv_id, log, repo, skip=True)
        # KI-343, KI-542: he said it before, what he said about it, what is there already; one line, before anything is done
        texts += rh.at_prompt({"prompt": said, "session_id": conv_id, "transcript_path": str(copy), "cwd": str(repo)}, home.parent, home) if said else []
    texts += rh.waiting_notes("PreToolUse", {"session_id": conv_id}, repo, conv_id, pending)

    def given():
        rh.delivered(pending, None)
        _COMMON.write_text_atomic(*keep)
    return texts, given


def _taken_over(args, conv_id):
    """B14 (KI-394): what the handover leaves open, said to a new conversation at the first message the user types in it (base
    resume_inject.taken_over). Here and not at SessionStart: that event does not say whether it is a subagent's."""
    if not args.resume or (pathlib.Path(args.state_dir) / f"user_{safe_cid(conv_id)}.json").exists():
        return []
    lines = _COMMON.load_base_tool("resume_inject", here=HERE, prefix="_agy_bridge_").taken_over(pathlib.Path(args.resume).resolve().parent, str(conv_id))
    return ["\n".join(lines)] if lines else []


def _said_again(args, payload, home):
    """6.1.0 (KI-511): after a compaction what the user decided once more, and how long ago he said his last word: the summary reads as if it was just now."""
    conv_id = str(payload.get("conversationId"))
    has_entry, is_director = _registered(args.sessions, conv_id)
    if home is None or has_entry and not is_director:
        return []
    out = _COMMON.load_base_tool("notices", here=HERE, prefix="_agy_bridge_").told(home, conv_id, True)
    log = load_sibling("agy_approval").transcript_for(payload, args.brain_root)[0]
    copy = load_sibling("agy_consent_reader").mirror(conv_id, log) if log is not None else None
    last = _COMMON.load_base_tool("heard", here=HERE, prefix="_agy_bridge_").last_said({"session_id": conv_id, "transcript_path": str(copy)}) if copy else ""
    return [*out, *([last] if last else [])]


def _registered(sessions, conv_id):
    """(is this conversation named in the sessions file, as the director)."""
    try:
        entry = json.loads(pathlib.Path(sessions).read_text(encoding="utf-8-sig"))["sessions"][conv_id]
    except (OSError, ValueError, TypeError, KeyError):
        return False, False
    return True, str(entry.get("profile") if isinstance(entry, dict) else entry).lower() == "director"


def _hear(director, conv_id, log, repo, skip=None):
    """KI-375: what the user said joins the request table's reminder (base heard.py, on the copy of agy_consent_reader). (The text
    of the newest message or None, that copy)."""
    reader, said = load_sibling("agy_consent_reader"), None
    copy = reader.mirror(conv_id, log)
    heard = _COMMON.load_base_tool("heard", here=HERE, prefix="_agy_bridge_")
    heard.hear(director, {"session_id": conv_id, "transcript_path": str(copy), "cwd": str(repo)}, skip=skip)
    for entry in reader.entries(conv_id, log, tools=False):
        said = reader.spoken(entry) or said
    return said and said["text"], copy


def _event_repo(payload):
    """The project of a hook event (git checkout of its cwd / first workspace path), or None when the event names
    none: no reminder state is written where the hook happens to run."""
    ws = payload.get("workspacePaths") if isinstance(payload.get("workspacePaths"), list) else []
    ev = payload.get("cwd") or (ws[0] if ws and isinstance(ws[0], str) else None)
    if not ev or not pathlib.Path(ev).is_dir():
        return None
    found = _COMMON.find_repo(ev)
    return found.root if found else pathlib.Path(ev)


def _post_tool_hint_call(payload):
    """The PostToolUse call in the base shape rule_hints reads (agy_guard._normalize_call), with the text a write
    put in the file (write_to_file CodeContent, replace_file_content ReplacementContent / ReplacementChunks)."""
    try:
        norm, _ = load_sibling("agy_guard_main")._normalize_call(payload)
    except Exception:  # noqa: BLE001
        return None
    if not norm:
        return None
    tool_input = dict(norm.get("tool_input") or {})
    if norm.get("tool_name") in ("Write", "Edit"):
        tc = payload.get("toolCall") if isinstance(payload.get("toolCall"), dict) else {}
        raw = _COMMON.parse_raw_args(tc) if tc else {}
        parts = [raw.get(k) for k in ("CodeContent", "ReplacementContent", "content", "new_string", "Content", "Replacement")
                 if isinstance(raw.get(k), str)]
        parts += [e.get(k) for e in raw.get("Edits") or [] if isinstance(e, dict) for k in ("Replacement", "new_string") if isinstance(e.get(k), str)]
        for chunk in raw.get("ReplacementChunks") or []:
            if isinstance(chunk, dict) and isinstance(chunk.get("ReplacementContent"), str):
                parts.append(chunk["ReplacementContent"])
        tool_input["content"] = "\n".join(parts)
    return {"tool_name": norm.get("tool_name") or "", "tool_input": tool_input,
            "session_id": norm.get("session_id") or "", "transcript_path": payload.get("transcriptPath") or ""}


def cmd_post_tool(args):
    """Unified single-process PostToolUse dispatcher: audit append + poll_hint + inject_scan."""
    payload = read_stdin_json()
    tc = payload.get("toolCall") if isinstance(payload.get("toolCall"), dict) else {}
    tool_name = tc.get("name") if isinstance(tc.get("name"), str) else ""
    tool_args = _COMMON.parse_raw_args(tc)
    conv_id = payload.get("conversationId")

    tp = payload.get("transcriptPath")
    step_idx = payload.get("stepIdx")
    step_info = None
    agy_audit = None
    if (args.audit_log or args.inject_scan) and tp and step_idx is not None:
        try:
            agy_audit = load_sibling("agy_audit")
            step_info = agy_audit.find_step_info_in_transcript(tp, step_idx)
        except Exception as error:  # noqa: BLE001
            UNCHECKED.append(("這一步的結果（宿主的對話紀錄）", error))

    audit_err = 0
    if args.audit_log:
        try:
            if agy_audit is None:
                agy_audit = load_sibling("agy_audit")
            agy_audit.append_payload_entry(args.audit_log, payload, step_info=step_info, notes=UNCHECKED)
        except Exception as exc:
            UNCHECKED.append(("動作紀錄（這個動作沒有記進 audit）", exc))
            print(f"agy_hook_bridge audit-append error: {exc}", file=sys.stderr)
            audit_err = 1

    if args.state_dir:
        folder = pathlib.Path(args.state_dir)
        folder.mkdir(parents=True, exist_ok=True)

        try:
            queue_alert(args.state_dir, conv_id, _poll_line(args, payload, tool_name, tool_args, *(step_info[1:3] if step_info and step_info[0] else ("", ""))))
        except Exception as error:  # noqa: BLE001
            UNCHECKED.append(("重複看同一個 log 的提醒（poll_hint）", error))

        if args.inject_scan and tp:
            body = (step_info[2] if step_info[0] else "") if step_info is not None else ""
            if not body:
                body = find_step_text(tp, step_idx)
            if body:
                scanner = load_sibling("inject_scan")
                spans = scanner.scan_spans(body)
                if spans:  # 5.1.0: warning() takes the located() entries since KI-300
                    entries = scanner.located([("output", body)], spans)
                    queue_alert(args.state_dir, conv_id, scanner.warning(tool_name or "a tool", entries))

        repo = _event_repo(payload)  # 5.0.0 C4V A8: rule_hints reminders, shown at the next PreInvocation
        hint_call = _post_tool_hint_call(payload) if repo else None
        for line in _rule_hint_lines("PostToolUse", hint_call, repo) if hint_call else []:
            queue_alert(args.state_dir, conv_id, line)

    print("{}")
    return audit_err if (args.audit_log and not args.state_dir) else 0


def cmd_pre_invocation(args):
    """Handle Antigravity PreInvocation hook: drain queued alerts + detect compaction + optional P-LANG prompt remind."""
    payload = read_stdin_json()
    conv_id = payload.get("conversationId")
    messages, drained = drain_alerts(args.state_dir, conv_id) if args.state_dir else ([], [])
    notices_given = None
    if args.state_dir:
        try:
            found, notices_given = _waiting_notices(args, payload)
            messages.extend(found)
        except Exception as exc:  # noqa: BLE001 - a reminder never costs the hook its job; it stays kept for the next call
            UNCHECKED.append(("保管的提醒（notices.py，還留著，下次再送）", exc))
    cfg_path = getattr(args, "config", None)

    if args.resume and args.state_dir and payload.get("transcriptPath"):
        folder = pathlib.Path(args.state_dir)
        folder.mkdir(parents=True, exist_ok=True)
        meta_file = folder / f"compaction_{safe_cid(conv_id)}.json"
        try:
            meta = json.loads(meta_file.read_text(encoding="utf-8")) if meta_file.is_file() else {}
            prev = int(meta.get("checkpoints", 0))
            prev_off = int(meta.get("offset", 0))
            prev_head = meta.get("head_sha") if isinstance(meta.get("head_sha"), str) else None
            prev_hlen = meta.get("head_len") if isinstance(meta.get("head_len"), int) else None
        except (OSError, ValueError, TypeError):
            prev, prev_off, prev_head, prev_hlen = 0, 0, None, None
        cur, new_off, cur_head, cur_hlen, rotated = _track_checkpoints_state(
            payload.get("transcriptPath"), prev, prev_off, prev_head, prev_hlen
        )
        if cur > prev or (rotated and cur > 0):
            _COMMON.write_text_atomic(meta_file, json.dumps({"checkpoints": cur, "offset": new_off, "head_sha": cur_head, "head_len": cur_hlen}))
            messages.insert(0, "[compaction detected] " + render_resume_text(args.resume, args.max_bytes, config=cfg_path))
            try:  # 6.0.0 (KI-405): what was handed out before is gone from the conversation: what is still open goes out again at the next call
                notices = _COMMON.load_base_tool("notices", here=HERE, prefix="_agy_bridge_")
                resume_home = pathlib.Path(args.resume).resolve().parent
                home = notices.home(_event_repo(payload) or resume_home) or notices.home(resume_home)
                notices.forget(home, str(conv_id))
                messages[1:1] = _said_again(args, payload, home)
            except Exception as error:  # noqa: BLE001
                UNCHECKED.append(("壓縮後重送還沒處理的提醒", error))
        elif new_off != prev_off or cur_head != prev_head or cur_hlen != prev_hlen or not meta_file.is_file():
            _COMMON.write_text_atomic(meta_file, json.dumps({"checkpoints": cur, "offset": new_off, "head_sha": cur_head, "head_len": cur_hlen}))

    if getattr(args, "lang_hook", False):
        last_txt = extract_last_assistant_message(payload)
        if last_txt.strip():
            reply_hash = hashlib.sha256(last_txt.encode("utf-8", errors="replace")).hexdigest()[:16]
            prompt_state = pathlib.Path(args.state_dir) / f"lang_prompt_{safe_cid(conv_id)}.json"
            already_checked = False
            try:
                if prompt_state.is_file():
                    prev_s = json.loads(prompt_state.read_text(encoding="utf-8"))
                    already_checked = isinstance(prev_s, dict) and prev_s.get("hash") == reply_hash
            except (OSError, ValueError):
                already_checked = False
            if not already_checked:
                pathlib.Path(args.state_dir).mkdir(parents=True, exist_ok=True)
                _COMMON.write_text_atomic(prompt_state, json.dumps({"hash": reply_hash}))
                try:
                    lc = load_sibling("lang_check")
                    if cfg_path:
                        settings, problems = lc.load_config(cfg_path) if pathlib.Path(cfg_path).is_file() else (None, ["missing config"])
                    else:
                        settings, problems = lc.default_settings(None), []
                    if settings and not problems and settings.get("check") != "off":
                        res = lc.analyze(last_txt, settings)
                        if res.get("drift"):
                            label = settings["label"]
                            why = "；".join(
                                line[len("~ WARN "):] for line in res.get("lines", [])
                                if line.startswith("~ WARN ")
                            )
                            messages.append(f"上一則回覆{lc.what_off(res, label)}，接下來改回 {label}（{why}）。")
                    elif problems:
                        raise ValueError("; ".join(map(str, problems)))
                except Exception as error:  # noqa: BLE001
                    UNCHECKED.append(("上一則回覆的語言", error))

    if getattr(args, "brief", None):
        # 5.0.0 KI-017: the user's words in the host transcript (or an ask_question answer) approve the brief
        try:
            ap = load_sibling("agy_approval")
            tools = args.tools or _COMMON.find_base_tools(HERE)
            messages.extend(ap.approve_from_chat(payload, args.brief, tools, sessions=args.sessions,
                                                 state_dir=args.state_dir, brain_roots=args.brain_root))
        except Exception as exc:  # the brief stays unapproved (the gate stays closed); say why once
            messages.append(f"SPEC_APPROVAL: ERROR 對話核准沒有完成（{type(exc).__name__}: {exc}）；初衷卡維持未核准，"
                            "跑 agy_doctor.py --probe-hooks 查原因並在對話裡回報")

    messages.extend(_COMMON.unchecked_new(args.state_dir, conv_id, UNCHECKED))
    UNCHECKED.clear()
    steps = [{"systemMessage": {"systemMessage": "\n\n".join(messages)}}] if messages else []
    print(json.dumps({"injectSteps": steps} if steps else {}, ensure_ascii=False), flush=True)
    alerts_given(drained)  # printed: now, and not before, they count as handed out
    try:
        if notices_given:
            notices_given()
    except Exception as exc:  # noqa: BLE001 - said once more at the next call
        UNCHECKED.append(("提醒「已送出」的記號（沒寫進去，下次會再說一次）", exc))
    return 0


def is_stop_check_eligible(payload):
    if payload.get("continuationActive") is True:
        return False
    reason = str(payload.get("terminationReason") or "").strip().upper()
    if reason in STOP_TERMINATION_REASONS:
        return True
    return not reason and payload.get("fullyIdle") is True


GIT_SILENT = []  # 6.0.0 (KI-383): the git calls of this run that gave no answer; not known is not the same as `nothing changed`


def _queue(args, conv_id, line):
    """6.1.0 (KI-622): keep a reminder of the Stop hook for the next PreInvocation. One that cannot be kept is told and takes no answer with it."""
    try:
        if args.state_dir:
            queue_alert(args.state_dir, conv_id, line)
    except Exception as exc:  # noqa: BLE001 - said (main)
        UNCHECKED.append((f"收尾的提醒（沒有存進去，內容是：{str(line)[:80]}）", exc))


def _hold(reason):
    """The turn goes on, for REASON; what could not be looked at or kept stands below it."""
    more = [f"~ NOT_CHECKED {what}：{type(error).__name__ + ': ' if isinstance(error, BaseException) else ''}{error}"[:300] for what, error in UNCHECKED]
    print(json.dumps({"decision": "continue", "reason": "\n".join([reason, *more])}, ensure_ascii=False), flush=True)
    return 0


def _stop_allow(args, conv_id):
    """Let the turn end; when git was too slow to look, say so at the next PreInvocation. A reminder, never a block."""
    if GIT_SILENT and args.state_dir:
        _queue(args, conv_id, f"~ WARN RESUME_NOT_CHECKED {'、'.join(dict.fromkeys(GIT_SILENT))} 沒有回答（電腦很忙時會這樣），"
                                             "這次沒查到 RESUME_STATE.md 是不是最新的；請自己看一次")
    print(json.dumps({"decision": "allow"}))
    return 0


def _repo_head_info(repo):
    try:
        proc = subprocess.run(
            ["git", "-C", str(repo), "log", "-1", "--format=%H%x09%ct", "HEAD"],
            capture_output=True, text=True, timeout=5,
        )
        if proc.returncode == 0 and "\t" in proc.stdout:
            sha, ts_s = proc.stdout.strip().split("\t", 1)
            return sha.strip(), float(ts_s.strip())
    except (OSError, subprocess.SubprocessError):
        GIT_SILENT.append("git log")
    except ValueError:
        pass
    return None, None


def _git_index_mtime(repo):
    gd = _COMMON.git_dir(repo)
    if gd is not None:
        try:
            idx = gd / "index"
            return idx.stat().st_mtime if idx.is_file() else 0.0
        except OSError:
            pass
    return 0.0


def _collect_git_dirty_entries(repo):
    dirty_entries = []
    try:
        proc = subprocess.run(
            ["git", "-C", str(repo), "-c", "core.quotepath=false", "status", "--porcelain=v1", "-z", "--untracked-files=all"],
            capture_output=True, timeout=5,
        )
        if proc.returncode == 0 and proc.stdout:
            tokens = proc.stdout.split(b"\x00")
            i = 0
            while i < len(tokens):
                rec = tokens[i]
                if not rec or len(rec) < 4:
                    i += 1
                    continue
                xy = rec[:2].decode("ascii", errors="replace")
                rel1 = rec[3:].decode("utf-8", errors="replace")
                if xy[0] in ("R", "C") or xy[1] in ("R", "C"):
                    rel2 = tokens[i + 1].decode("utf-8", errors="replace") if i + 1 < len(tokens) else None
                    dirty_entries.append((xy, rel1))
                    if rel2:
                        dirty_entries.append((xy, rel2))
                    i += 2
                else:
                    dirty_entries.append((xy, rel1))
                    i += 1
    except (OSError, subprocess.SubprocessError):
        GIT_SILENT.append("git status")
        dirty_entries = []
    return dirty_entries


def _check_resume_freshness(repo, resume_path, check_head=True):
    # 5.0.0 C4S: `<repo>/.dw_state/` (rule_hints rounds, approvals: DW's own runtime state) ignores itself since the
    # base C4B B3 (_runtime.ready_state_dir writes `*` into its .gitignore), so git status never lists it; C4V's own
    # .dw_state filter here (0231e34) is gone
    dirty_entries = _collect_git_dirty_entries(repo)
    if not resume_path.is_file():
        if check_head:
            return True, "RESUME_STATE.md does not exist yet", "missing"
        if dirty_entries:
            rel0 = dirty_entries[0][1]
            return True, f"worktree `{pathlib.Path(repo).name}` has uncommitted changes (`{rel0}`)", f"wt_dirty:{rel0}"
        return False, None, None

    resume_mtime = resume_path.stat().st_mtime
    resume_txt = resume_path.read_text(encoding="utf-8-sig", errors="replace")
    idx_mtime = _git_index_mtime(repo) if dirty_entries else 0.0
    for xy, rel in dirty_entries:
        fp = pathlib.Path(repo) / rel
        if fp.is_file():
            if not check_head or fp.resolve() != resume_path.resolve() and fp.stat().st_mtime > resume_mtime + 2:
                if not check_head:
                    return True, f"worktree file `{rel}` has uncommitted changes", f"dirty:{rel}:{int(fp.stat().st_mtime)}"
                return True, f"workspace file `{rel}` was modified after {resume_path.name}", f"dirty:{rel}:{int(fp.stat().st_mtime)}"
        elif "D" in xy or "R" in xy or "C" in xy:
            par_mtime = fp.parent.stat().st_mtime if fp.parent.is_dir() else 0.0
            ref_ts = max(par_mtime, idx_mtime)
            if not check_head or ref_ts > resume_mtime + 2:
                return True, f"workspace file `{rel}` was deleted or renamed after {resume_path.name}", f"removed:{rel}:{int(ref_ts)}"

    if check_head:
        head_sha, head_ts = _repo_head_info(repo)
        if head_sha:
            m_vh = re.search(r"^[ \t]*(?:VERIFIED_HEAD|HEAD)[ \t]*:[ \t]*([0-9a-f]{7,40})\b", resume_txt, re.M)
            if m_vh:
                recorded = m_vh.group(1).lower()
                if not head_sha.lower().startswith(recorded):
                    return True, f"repo HEAD ({head_sha[:10]}) differs from {resume_path.name} VERIFIED_HEAD ({recorded})", f"head:{head_sha}"
            elif head_ts is not None and head_ts > resume_mtime + 2:
                return True, f"repo HEAD ({head_sha[:10]}) was committed after {resume_path.name}", f"head:{head_sha}"
    return False, None, None


def repo_has_newer_changes(repo, resume_path):
    stale, why, _ = _check_resume_freshness(repo, pathlib.Path(resume_path))
    return stale, why


def _stop_already_blocked(state_dir, conv_id, fp):
    if not state_dir or not fp:
        return False
    rec = pathlib.Path(state_dir) / f"stop_guard_{safe_cid(conv_id)}.json"
    try:
        old = json.loads(rec.read_text(encoding="utf-8")) if rec.is_file() else {}
    except (OSError, ValueError):
        old = {}
    if old.get("fingerprint") == fp:
        return True
    try:
        rec.parent.mkdir(parents=True, exist_ok=True)
        _COMMON.write_text_atomic(rec, json.dumps({"fingerprint": fp}))
    except OSError as exc:  # 6.1.0 (KI-627): the turn is held all the same, unless the host does not say either that it was held before: that would never end
        UNCHECKED.append((f"收工擋過一次的記號（寫不進 {rec}；看是不是唯讀、被別的程式占用，或磁碟滿了）", exc))
        return not isinstance((SEEN.get("payload") or {}).get("continuationActive"), bool)
    return False


def _session_is_director(sess_path, conv_id):
    if not sess_path or not pathlib.Path(sess_path).is_file():
        return False, True
    try:
        data = json.loads(pathlib.Path(sess_path).read_text(encoding="utf-8-sig"))
    except (OSError, ValueError):
        return False, True
    if not isinstance(data, dict) or data.get("schema_version") != 1:
        return False, True
    sess_map = data.get("sessions") if isinstance(data.get("sessions"), dict) else {}
    if conv_id and conv_id in sess_map:
        entry = sess_map[conv_id]
        prof = entry.get("profile") if isinstance(entry, dict) else entry
        return True, (str(prof).lower() == "director")
    default_prof = str(data.get("default") or "worker").lower()
    return True, (default_prof == "director")


def resolve_stop_repo(cli_repo, payload):
    """Prefer event workspace/cwd verified via `tools/_common.same_repo` (G6)."""
    ev_ws = payload.get("workspacePaths") if isinstance(payload.get("workspacePaths"), list) else []
    ev_repo = payload.get("cwd") or (ev_ws[0] if ev_ws and isinstance(ev_ws[0], str) else None)
    if ev_repo and pathlib.Path(ev_repo).is_dir():
        if cli_repo and pathlib.Path(cli_repo).is_dir():
            if _COMMON.norm_path_key(ev_repo) == _COMMON.norm_path_key(cli_repo):
                return ev_repo
            if _COMMON.same_repo(ev_repo, cli_repo) or _COMMON.find_repo(cli_repo) is None:
                return ev_repo
            return cli_repo
        return ev_repo
    return cli_repo or "."


def _stop_term_eligible(payload):
    reason = str(payload.get("terminationReason") or "").strip().upper()
    if reason in STOP_TERMINATION_REASONS:
        return True
    return not reason and payload.get("fullyIdle") is True


OWN_PASS = re.compile(r"[A-Z_]+: PASS\b")  # a tool's own `all in order` line: nothing to do about it
RELAY_LINE, RELAY_ALL = 700, 2400


def relay_lines(lines, script_name):
    """6.0.0 KI-404: every line a check printed goes on, whatever mark it has; too long is cut and says how much is left."""
    out, size = [], 0
    for at, line in enumerate(lines):
        if len(line) > RELAY_LINE:
            line = f"{line[:RELAY_LINE]}…（這行還有 {len(line) - RELAY_LINE} 個字）"
        if size + len(line) > RELAY_ALL:
            return out + [f"~ NOTE {script_name} 還有 {len(lines) - at} 行沒有列出；要看全文就跑一次 {script_name}"]
        size += len(line)
        out.append(line)
    return out


def _run_b7_stop_tool(script_name, extra_args, b7_payload):
    """Run base 4.0.0 `--hook stop` tool; return (block_reason, remind_lines)."""
    tools_dir = _COMMON.find_base_tools(HERE)
    cmd = [sys.executable, "-B", "-I", "-X", "utf8", str(tools_dir / script_name), *extra_args]
    try:
        proc = subprocess.run(
            cmd,
            input=json.dumps(b7_payload, ensure_ascii=False),
            capture_output=True,
            text=True,
            encoding="utf-8",
            errors="replace",
            timeout=15,
        )
    except (OSError, subprocess.SubprocessError) as exc:
        UNCHECKED.append((f"{script_name}（收尾檢查）", exc))
        return None, []

    reminds = []
    block_reason = None
    for raw_line in (proc.stdout or "").splitlines():
        s = raw_line.strip()
        if not s:
            continue
        if s.startswith("{"):
            try:
                obj = json.loads(s)
                if isinstance(obj, dict):
                    if obj.get("decision") == "block":
                        block_reason = str(obj.get("reason") or f"blocked by {script_name}")
                        continue
                    if isinstance(obj.get("systemMessage"), str) and obj["systemMessage"].strip():
                        reminds.append(obj["systemMessage"].strip())
                        continue
                    if set(obj) <= {"decision", "continue", "suppressOutput"}:
                        continue
            except ValueError:
                pass
        if not OWN_PASS.match(s):
            reminds.append(s)
    if block_reason is None and proc.returncode == 2:
        block_reason = (proc.stderr or proc.stdout or f"blocked by {script_name}").strip()
    elif proc.returncode not in (0, 2):
        UNCHECKED.append((f"{script_name}（收尾檢查）", f"exit {proc.returncode}: {_last_line(proc)}"))
    return block_reason, relay_lines(reminds, script_name)


def _talk_copy(payload):
    """The copy of this conversation the base reads (agy_consent_reader): what was asked, done and run; the host's own log if there is none."""
    try:
        log = load_sibling("agy_approval").transcript_for(payload)[0]
        return str(load_sibling("agy_consent_reader").mirror(payload.get("conversationId"), log)) if log is not None else payload.get("transcriptPath") or ""
    except Exception as error:  # noqa: BLE001 - the stop checks then see the last message alone
        UNCHECKED.append(("這個對話做過什麼（收尾檢查看不到，只看最後一則回覆）", error))
        return payload.get("transcriptPath") or ""


def _box_of_stop(args, payload, notices):
    """KI-637: the state folder stop_gate.py keeps its reminder in: that of --config, whatever folder the conversation stands in at the moment. Looked up by
    that folder, the reminder was not marked as said and came a second time once the conversation was back in its project."""
    config = getattr(args, "config", None)
    if config and pathlib.Path(config).is_file():
        return _COMMON.load_base_tool("_runtime", here=HERE, prefix="_agy_bridge_").state_home(pathlib.Path(config).resolve().parent)
    return notices.home(payload.get("cwd") or resolve_stop_repo(args.repo, payload))


def _after_stop_gate(args, payload, rems):
    """6.0.0: stop_gate keeps its reminder in notices.py too. The queue has it (REMS), so that one is not said twice; and the
    conversation is read through the copy, the only shape the base knows."""
    conv_id = payload.get("conversationId")
    try:
        notices = _COMMON.load_base_tool("notices", here=HERE, prefix="_agy_bridge_")
        repo = payload.get("cwd") or resolve_stop_repo(args.repo, payload)
        home = _box_of_stop(args, payload, notices)
        if home is None or not conv_id:
            return
        if rems and args.state_dir:
            notices.given(home, conv_id, [f"stop:{conv_id}"])
        log = load_sibling("agy_approval").transcript_for(payload)[0]
        if log is not None and load_sibling("agy_consent_reader").has_user(log):
            _hear(home.parent, conv_id, log, repo)
    except Exception as exc:  # noqa: BLE001 - a reminder never costs the hook its job
        UNCHECKED.append(("使用者在這一輪說的話（要不要記成需求）", exc))


def _queued(args, payload, source):
    """The queue has this reminder, so the one kept in notices.py counts as said."""
    try:
        notices = _COMMON.load_base_tool("notices", here=HERE, prefix="_agy_bridge_")
        home = notices.home(payload.get("cwd") or resolve_stop_repo(args.repo, payload))
        if home is not None and payload.get("conversationId"):
            notices.given(home, payload["conversationId"], [source])
    except Exception as exc:  # noqa: BLE001 - a reminder never costs the hook its job
        UNCHECKED.append(("對話語言的提醒（可能會說兩次）", exc))


def cmd_stop_check(args):
    """Handle Antigravity Stop hook: 4.0.0 B7 stop hooks + RESUME_STATE freshness once per fingerprint."""
    payload = read_stdin_json()
    conv_id = payload.get("conversationId")
    term_ok = _stop_term_eligible(payload)
    cfg_path = getattr(args, "config", None)

    if term_ok and (getattr(args, "lang_hook", False) or getattr(args, "stop_gate", False) or getattr(args, "round_guard", False)):
        b7_stop = {
            "session_id": conv_id or "",
            "stop_hook_active": payload.get("continuationActive"),  # None: the host does not say (KI-621)
            "last_assistant_message": extract_last_assistant_message(payload),
            "transcript_path": _talk_copy(payload),
            "cwd": payload.get("cwd") or resolve_stop_repo(args.repo, payload),
        }
        # 6.1.0 (KI-622): what can hold the turn is asked and answered first; the reminders come after it, and a turn that is held gets them at its next stop
        stop_rems = round_rems = []
        if getattr(args, "stop_gate", False):
            sg_args = ["--hook", "stop", "--hook-format", "json"]
            if cfg_path:
                sg_args += ["--config", str(cfg_path)]
            blk, stop_rems = _run_b7_stop_tool("stop_gate.py", sg_args, b7_stop)
            if blk:
                return _hold(blk)
        if getattr(args, "round_guard", False):
            rg_args = ["--hook", "stop", "--hook-format", "json"]
            if cfg_path:
                rg_args += ["--config", str(cfg_path)]
            if args.resume:
                rp = pathlib.Path(args.resume)
                if rp.is_file() and rp.name.startswith("RESUME_STATE"):
                    rg_args += ["--across", str(rp.parent)]
                elif rp.is_file() or rp.is_dir():
                    rg_args += ["--across", str(rp)]
            blk, round_rems = _run_b7_stop_tool("round_check.py", rg_args, b7_stop)
            if blk:
                return _hold(blk)
        if getattr(args, "stop_gate", False):
            _after_stop_gate(args, payload, stop_rems)
        for r in (*stop_rems, *round_rems):
            _queue(args, conv_id, r)
        if getattr(args, "lang_hook", False):
            lc_args = ["--hook", "stop"]
            if cfg_path:
                lc_args += ["--config", str(cfg_path)]
            if args.state_dir:
                lc_args += ["--state", str(pathlib.Path(args.state_dir) / "lang_stop.json")]
            blk, rems = _run_b7_stop_tool("lang_check.py", lc_args, b7_stop)
            if blk:
                return _hold(blk)
            for r in rems:
                _queue(args, conv_id, r)
            if rems and args.state_dir:
                _queued(args, payload, f"lang:{conv_id}")  # 6.0.0: lang_check keeps it in notices.py too; said once

    if term_ok and not getattr(args, "stop_gate", False) and args.state_dir:
        # 5.0.0 C4V A8: with --stop-gate the base stop_gate gives the rule_hints Stop lines (relayed above); without it
        # the bridge asks rule_hints once per Stop itself. Reminders only, shown at the next PreInvocation.
        repo = _event_repo(payload) or (pathlib.Path(args.repo) if args.repo and pathlib.Path(args.repo).is_dir() else None)
        if repo is not None:
            call = {"session_id": conv_id or "", "transcript_path": payload.get("transcriptPath") or "",
                    "last_assistant_message": extract_last_assistant_message(payload),
                    "stop_hook_active": bool(payload.get("continuationActive"))}
            for line in _rule_hint_lines("Stop", call, repo):
                _queue(args, conv_id, line)

    if not is_stop_check_eligible(payload) or not args.enforce_resume or not args.resume:
        print(json.dumps({"decision": "allow"}))
        return 0

    resume_path = pathlib.Path(args.resume)
    repo = resolve_stop_repo(args.repo, payload)
    conv_id = payload.get("conversationId")

    sess_file = pathlib.Path(args.sessions) if getattr(args, "sessions", None) else (resume_path.parent / ".sessions.json")
    has_sess, is_director = _session_is_director(sess_file, conv_id)
    repo_info = _COMMON.find_repo(repo)
    is_linked_wt = bool(repo_info and repo_info.linked)

    if has_sess and not is_director and is_linked_wt:
        wt_hash = hashlib.sha256(_COMMON.norm_path_key(repo).encode("utf-8")).hexdigest()[:6]
        wt_resume_cands = (
            resume_path.parent / "worktrees" / f"{pathlib.Path(repo).name}-{wt_hash}" / "RESUME_STATE.md",
            pathlib.Path(repo) / "_work" / "RESUME_STATE.md",
        )
        local_resume = next((p for p in wt_resume_cands if p.is_file()), None)
        if local_resume is not None:
            stale, why, fp = _check_resume_freshness(repo, local_resume, check_head=True)
            if stale and not _stop_already_blocked(args.state_dir, conv_id, fp):
                return _hold(f"agydw Stop guard: {why}. Update `{local_resume.as_posix()}` before finishing.")
            return _stop_allow(args, conv_id)
        stale, why, fp = _check_resume_freshness(repo, resume_path, check_head=False)
        if stale and not _stop_already_blocked(args.state_dir, conv_id, fp):
            return _hold(f"agydw Stop guard: {why}. Commit/clean your linked worktree changes and send your TASK_REPORT to the Director before finishing.")
        return _stop_allow(args, conv_id)

    if resume_path.is_file():
        text = resume_path.read_text(encoding="utf-8-sig", errors="replace")
        head_ok = all(re.search(rf"^{k}\s*:", text, re.M) for k in ("PROGRESS", "DOING", "NEXT_STEP", "COMMS"))
        if not head_ok:
            if not _stop_already_blocked(args.state_dir, conv_id, "missing_header"):
                return _hold(f"agydw Stop guard: `{resume_path.as_posix()}` is missing the 4-line header (PROGRESS / DOING / NEXT_STEP / COMMS). Update it before ending.")
            return _stop_allow(args, conv_id)
    stale, why, fp = _check_resume_freshness(repo, resume_path, check_head=True)
    if stale and not _stop_already_blocked(args.state_dir, conv_id, fp):
        return _hold(f"agydw Stop guard: {why}. Update `{resume_path.as_posix()}` (PROGRESS / DOING / NEXT_STEP / COMMS) before finishing.")
    return _stop_allow(args, conv_id)


def main(argv=None):
    if hasattr(sys.stdout, "reconfigure"):
        sys.stdout.reconfigure(encoding="utf-8")
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    sub = ap.add_subparsers(dest="cmd", required=True)

    s1 = sub.add_parser("session-start", help="SessionStart hook: inject RESUME_STATE header + open items + optional N11 log")
    s1.add_argument("--resume", help="path to RESUME_STATE.md")
    s1.add_argument("--max-bytes", type=int, help="max injected UTF-8 bytes (default: the base resume_inject caps, 3072 / 2048)")
    s1.add_argument("--state-dir", help="bridge state directory for compaction tracking")
    s1.add_argument("--config", help="4.0.0: director_work.json for P-LANG and runtime.rules_load")
    s1.add_argument("--rules-load-log", help="4.0.0 N11: JSONL log for doctor.py --rules-load-record")
    s1.add_argument("--sessions-log", help="4.0.0 N11: session start JSONL log for doctor.py --rules-load-record")
    s1.add_argument("--repo", help="4.0.0 N11: repo root to discover workspace rule files")
    s1.add_argument("--banner", action="store_true", help="include user-only markdown badge (0 model tokens)")

    s2 = sub.add_parser("post-tool", help="Unified PostToolUse hook: audit append + poll_hint + inject_scan")
    s2.add_argument("--state-dir", help="bridge state directory")
    s2.add_argument("--audit-log", help="optional hash-chained action log template")
    s2.add_argument("--poll-window", type=int, default=600)
    s2.add_argument("--poll-times", type=int, default=3)
    s2.add_argument("--inject-scan", action="store_true")

    s3 = sub.add_parser("pre-invocation", help="PreInvocation hook: drain queued alerts & check compaction")
    s3.add_argument("--state-dir", required=True)
    s3.add_argument("--resume", help="RESUME_STATE.md to re-inject on new CHECKPOINT")
    s3.add_argument("--max-bytes", type=int)
    s3.add_argument("--config", help="4.0.0: director_work.json for P-LANG and compaction LANG line")
    s3.add_argument("--lang-hook", action="store_true", help="4.0.0 P-LANG: run lang_check --hook prompt once per reply")
    s3.add_argument("--brief", help="5.0.0 KI-017: DIRECTOR/BRIEF.md approved from the user's words in the transcript")
    s3.add_argument("--tools", help="5.0.0 KI-017: base tools folder (spec_gate.py); default: the installed copy")
    s3.add_argument("--sessions", help="5.0.0 KI-017: .sessions.json; a conversation registered as non-director never approves")
    s3.add_argument("--brain-root", action="append", default=[],
                    help="5.0.0 KI-017: brain folder(s) to find <conversationId>/.system_generated/logs/transcript.jsonl "
                         "when the payload has no transcriptPath (default ~/.gemini/antigravity*/brain)")

    s4 = sub.add_parser("stop-check", help="Stop hook: 4.0.0 B7 stop hooks + RESUME_STATE freshness (never loops)")
    s4.add_argument("--resume")
    s4.add_argument("--repo")
    s4.add_argument("--sessions")
    s4.add_argument("--state-dir")
    s4.add_argument("--config", help="4.0.0: director_work.json for stop_gate / lang_check / round_check")
    s4.add_argument("--lang-hook", action="store_true", help="4.0.0 P-LANG: run lang_check --hook stop")
    s4.add_argument("--stop-gate", action="store_true", help="4.0.0 N13/N16/N17/N2: run stop_gate --hook stop")
    s4.add_argument("--round-guard", action="store_true", help="4.0.0 R-05: run round_check --hook stop")
    s4.add_argument("--enforce-resume", action="store_true")

    try:
        a = ap.parse_args(argv)
    except SystemExit as stop:
        return 0 if stop.code in (0, None) else 2

    UNCHECKED.clear()
    SEEN.clear()
    run = {"session-start": cmd_session_start, "post-tool": cmd_post_tool, "pre-invocation": cmd_pre_invocation, "stop-check": cmd_stop_check}
    try:
        return run[a.cmd](a)
    except Exception as error:  # noqa: BLE001 - KI-404: none of the four may stop the work, and none ends without a word
        UNCHECKED.append((f"agy_hook_bridge.py {a.cmd}（這個 hook 沒有跑完）", error))
        answer = {"decision": "allow"} if a.cmd == "stop-check" else {}
        if a.cmd in ("pre-invocation", "session-start"):
            lines = _COMMON.unchecked_new(a.state_dir, SEEN.get("cid"), UNCHECKED)
            UNCHECKED.clear()
            answer = {"injectSteps": [{"systemMessage": {"systemMessage": line}} for line in lines]} if lines else {}
        print(json.dumps(answer, ensure_ascii=False), flush=True)
        return 0
    finally:
        if SEEN.get("payload"):
            _COMMON.note_moment(MOMENT_OF[a.cmd], "agy_hook_bridge", SEEN["payload"], getattr(a, "config", None))
        _COMMON.tell_unchecked(a.state_dir, SEEN.get("cid"), UNCHECKED)
        UNCHECKED.clear()


if __name__ == "__main__":
    sys.exit(main())

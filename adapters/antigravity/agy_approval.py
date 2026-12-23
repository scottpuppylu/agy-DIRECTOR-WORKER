#!/usr/bin/env python3
"""Antigravity adapter (5.0.0, KI-017): the user approves the brief in the chat; nobody pastes a command.

Antigravity has no UserPromptSubmit hook. Its PreInvocation hook runs before every model call with the host's
`transcriptPath`, and the host writes what the user typed as `source: USER_EXPLICIT, type: USER_INPUT` steps
(the text inside <USER_REQUEST>; <ADDITIONAL_METADATA> and <USER_SETTINGS_CHANGE> are the host's own lines).
`agy_hook_bridge.py pre-invocation --brief ... --tools ...` calls `approve_from_chat` here:

  1. nothing happens unless DIRECTOR/BRIEF.md passes spec_gate's content check (LOCKED, confirm time and the
     user's words written, open items closed, ...) and is not approved yet (spec_gate check is not PASS);
  2. a conversation that `.sessions.json` names with another profile than director (a registered worker) never
     approves; an unregistered one may, because only the user's typing is USER_EXPLICIT (2026-12-12 survey of the
     local Antigravity brain: 35 of 35 subagent conversations start with SYSTEM_SDK steps and have no user step,
     36 of 36 `send_message` texts land as SYSTEM / SYSTEM_MESSAGE);
  3. the card's `使用者確認原話` must be in a user step (spaces, line breaks and 「」 ignored), or - the fallback - be the user's answer to an `ask_question` call: the `A<n>:` line
     of the result step of that very call, in the host's answer shape (an option the user picked must be the whole
     words; a typed answer may hold them). Words only in the model's text, a tool's output or a system step:
     SELF_APPROVAL; nowhere: NO_USER_WORDS. 6.0.0 KI-372: what a sentence means is read by the agent, never guessed here, and
     there is no list of yes or no words. When the user's message says more than the card's words, or he said something
     after it, nothing is approved: READ_FIRST shows those messages whole, and the agent, when they do confirm the card, adds
     the line `- 使用者原話讀到：<step>` to it (the newest step shown, or that message's words; the wording is free). A no, a doubt or a change: the card is changed or the user
     is asked, and the line is not added. No step for the user. The newest matching step counts and it must be newer than the step an
     earlier approval of the same conversation used (STALE_CONFIRM: a changed brief needs a new confirmation);
  4. then it writes the snapshot `<版次>-<sha256>.md` and `<版次>-<sha256>.approval.json` (base schema dw-approval/1,
     source transcript or ask_question, verified true, transcript path and sha256, message time, plus
     host / kind / conversation_id / step_index) with the base spec_gate functions, and returns the lines the bridge
     injects for the model (`SPEC_APPROVAL: APPROVED ...` with the BRIEF_LOCKED line for DIRECTOR_LOG.md);
  5. no transcript at all (no transcriptPath and no brain folder of this conversation; 5.0.0 C1A ruling 11): the
     card's words are recorded as `source=brief verified=false status=UNVERIFIED` like base `approve --from-chat`
     without --transcript (`SPEC_APPROVAL: APPROVED_UNVERIFIED`; the gate warns, never fails); once a transcript of
     the conversation can be read the words are checked once: found -> the record becomes verified
     (`SPEC_APPROVAL: VERIFIED`), not found -> one `STILL_UNVERIFIED` line (nothing deleted). A transcript of another
     conversation still never approves (OTHER_CONVERSATION).
A waiting reason is injected once per brief and reason (state file in --state-dir), never on every model call.
The agent cannot do this itself: spec_gate_hook.py always blocks running `agy_hook_bridge.py pre-invocation` and
`spec_gate.py approve` and writing DIRECTOR/brief-history/** or the host's `brain/*/.system_generated/**` logs
(this module has no command line). Standard library only.
"""
import importlib.util
import json
import pathlib
import re

HERE = pathlib.Path(__file__).resolve().parent
KIND = "dw-agy-spec-approval"
USER_STEP = ("USER_EXPLICIT", "USER_INPUT")
HOST_BLOCKS = re.compile(r"<(ADDITIONAL_METADATA|USER_SETTINGS_CHANGE)>.*?</\1>", re.S)
USER_REQUEST = re.compile(r"<USER_REQUEST>(.*?)</USER_REQUEST>", re.S)
ANSWER_LINE = re.compile(r"^A(\d+)\s*[:：]\s*(.*)$")
HOST_TIME_LINE = re.compile(r"^(?:Created At|Completed At|Duration):")
TRANSCRIPT_DIR = re.compile(r"/([^/]+)/\.system_generated/logs/transcript[^/]*\.jsonl$", re.I)


def _load(path, name):
    spec = importlib.util.spec_from_file_location(name, path)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def user_text(content):
    """What the user typed in a USER_INPUT step: the <USER_REQUEST> parts, else the content without host blocks."""
    if not isinstance(content, str):
        return ""
    parts = USER_REQUEST.findall(content)
    return "\n".join(parts) if parts else HOST_BLOCKS.sub(" ", content)


def _questions(call):
    args = call.get("args")
    if isinstance(args, str):
        try:
            args = json.loads(args)
        except ValueError:
            args = {}
    qs = (args or {}).get("questions") if isinstance(args, dict) else None
    if isinstance(qs, str):
        try:
            qs = json.loads(qs)
        except ValueError:
            qs = []
    return [q for q in qs or [] if isinstance(q, dict)]


def ask_answers(call, result_content):
    """[(answer, picked_option)] of one ask_question call: the `A<n>:` lines of its own result step. The step must
    have the answer shape: host time lines first, then only `A<n>:` lines. Every other tool result the host writes
    has a host line of its own before any output ("Command exited with code N.", "Tool is running as a background
    task", "Step was canceled" ...; 12,603 of 12,603 non-ask results in the 2026-12-12 survey fail this shape, 11 of
    the 12 ask_question results pass it, the 12th was canceled), so a command printing "A1: ..." never counts."""
    lines = result_content.strip().splitlines() if isinstance(result_content, str) else []
    if not lines or not HOST_TIME_LINE.match(lines[0]) or not all(
            HOST_TIME_LINE.match(line) or ANSWER_LINE.match(line) for line in lines):
        return []
    qs = _questions(call)
    out = []
    for line in lines:
        m = ANSWER_LINE.match(line)
        if not m:
            continue
        n, answer = int(m.group(1)), m.group(2).strip()
        options = [o for o in (qs[n - 1].get("options") or []) if isinstance(o, str)] if 0 < n <= len(qs) else []
        out.append((answer, any(answer == o.strip() for o in options)))
    return out


def _results_of(steps, i, calls):
    """The result steps of planner step i: the next MODEL GENERIC steps, one per tool call, in call order."""
    found = []
    for nxt in steps[i + 1:i + 1 + len(calls)]:
        if not isinstance(nxt, dict) or nxt.get("type") != "GENERIC" or nxt.get("source") != "MODEL":
            break
        found.append(nxt)
    return found


def find_evidence(words, steps, squash):
    """((kind, step, exact), None) of the newest user step / ask_question answer that holds the words, else (None, problem
    code). exact: the message (or the picked option) is the words and nothing else."""
    want = squash(words)
    if not want:
        return None, "NO_USER_WORDS"
    best, elsewhere, answer_steps = None, False, set()
    for i, st in enumerate(steps):
        if not isinstance(st, dict):
            continue
        content = st.get("content") if isinstance(st.get("content"), str) else ""
        if (st.get("source"), st.get("type")) == USER_STEP:
            if want in squash(user_text(content)):
                best = ("transcript", st, plain(user_text(content)) == plain(words))
            continue
        if st.get("type") == "PLANNER_RESPONSE":
            calls = [c for c in st.get("tool_calls") or [] if isinstance(c, dict)]
            results = _results_of(steps, i, calls)
            for k, call in enumerate(calls):
                if call.get("name") != "ask_question" or k >= len(results):
                    continue
                answer_steps.add(i + 1 + k)
                for answer, picked in ask_answers(call, results[k].get("content")):
                    if (squash(answer) == want) if picked else (want in squash(answer)):
                        best = ("ask_question", results[k], plain(answer) == plain(words))
            if want in squash(content) or want in squash(json.dumps(calls, ensure_ascii=False)):
                elsewhere = True
            continue
        if i not in answer_steps and want in squash(content):
            elsewhere = True  # tool output, system / subagent text
    if best:
        return best, None
    return None, ("SELF_APPROVAL" if elsewhere else "NO_USER_WORDS")


def plain(text):
    """Without spaces, quotes and full stops: to compare a whole message with the card's words. A question mark stays."""
    return re.sub(r"[\s「」『』\"'“”‘’。．.，,、！!~～]+", "", text or "")


def shown(text, most=1500):
    text = " ".join(text.split())
    return text if len(text) <= most else f"{text[:most]}…（還有 {len(text) - most} 字沒列出；全文是這個對話裡使用者的這一則訊息，要讀完）"


def said_from(steps, step):
    """[(step_index, text)] of everything the user said or chose from STEP on, STEP first."""
    reader = _load(HERE / "agy_consent_reader.py", "_agy_approval_reader")
    said = {int(e["uuid"].rsplit("-", 1)[1]): (reader.spoken(e) or {}).get("text") for e in reader.lines_of("approval", steps, tools=False)}
    return [(at, text) for at, text in said.items() if text and at >= step.get("step_index", 0)]


READ_LINE = "使用者原話讀到"


def read_first(found, steps, text, sg):
    """KI-372: (what the agent must read before this approval or None, evidence fields). The card says what the agent has read,
    in any wording; a program only looks whether it names the user's newest message, by its number or by its words."""
    said = said_from(steps, found[1])
    newest = max([at for at, _ in said], default=found[1].get("step_index"))
    facts = {"said": " ".join((said[0][1] if said else "").split())[:2000], "read_upto": newest}
    line, last = sg.field(sg.strip_comments(text), READ_LINE) or "", plain(dict(said).get(newest))
    if found[2] and len(said) <= 1 or str(newest) in re.findall(r"\d+", line) or len(last) > 1 and last in plain(line):
        return None, facts
    rows = "\n".join(f"    [{at}] {shown(t)}" for at, t in [*said[:1], *said[1:][-10:]])
    return (f"READ_FIRST: 使用者說的不只是卡上那句確認原話，或之後又說了話；先讀完整原文：\n{rows}\n    讀完確定是核准這張卡，就在卡上加一行"
            f"「- {READ_LINE}：{newest}」（寫法不拘，有這個編號或照抄那句話就行），下一輪自動核准；是反對、要改或看不懂，就改卡或用 ask_question 問使用者，不要加這一行"), facts


PROBLEM_TEXT = {
    "SELF_APPROVAL": "使用者確認原話只出現在代理自己的文字、工具輸出或系統訊息裡，不是使用者打的字；代理不能自己核准，"
                     "要使用者在對話裡親口確認（或回答 ask_question），再把那句原話照抄進初衷卡",
    "NO_USER_WORDS": "對話紀錄裡找不到使用者說過這句確認原話；把使用者在對話裡確認時打的字照抄進初衷卡的「使用者確認原話」",
    "STALE_CONFIRM": "初衷卡的確認原話對到的是上一次核准已經用過的舊訊息；需求改過要給使用者看、請使用者在對話裡再確認一次，"
                     "記下這次的原話",
    "NO_TRANSCRIPT": "這次呼叫沒有對話紀錄可讀（hook 沒收到 transcriptPath，brain 資料夾裡也找不到這個對話），"
                     "原話沒辦法核對；一直這樣的話，代理跑 agy_doctor.py --probe-hooks 查 PreInvocation hook，並在對話裡回報",
    "OTHER_CONVERSATION": "hook 收到的對話紀錄屬於另一個對話（transcriptPath 的資料夾不是這個 conversationId），核准不寫",
}


def _state_seen(state_dir, cid, key):
    """True when this waiting reason was already injected for this conversation (and remember it). 6.0.0 KI-404: not when the
    spec gate stopped another try since (spec_gate_hook writes gate_denied_<conversation>.json): then it is said again."""
    if not state_dir:
        return False
    path = pathlib.Path(state_dir) / f"approval_{re.sub(r'[^A-Za-z0-9_.-]', '_', str(cid or 'none'))[:96]}.json"
    denied = None
    try:
        denied = json.loads((path.parent / f"gate_denied_{re.sub(r'[^A-Za-z0-9._-]', '_', str(cid or 'default'))}.json").read_text(encoding="utf-8")).get("at")
    except (OSError, ValueError, AttributeError):
        pass
    try:
        kept = json.loads(path.read_text(encoding="utf-8"))
        if kept.get("last") == key and kept.get("denied") == denied:
            return True
    except (OSError, ValueError, AttributeError):
        pass
    try:
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(json.dumps({"last": key, "denied": denied}), encoding="utf-8")
    except OSError:
        pass
    return False


def _state_peek(state_dir, cid, key):
    """_state_seen without remembering: True when `key` is the last thing remembered for this conversation."""
    if not state_dir:
        return False
    path = pathlib.Path(state_dir) / f"approval_{re.sub(r'[^A-Za-z0-9_.-]', '_', str(cid or 'none'))[:96]}.json"
    try:
        return json.loads(path.read_text(encoding="utf-8")).get("last") == key
    except (OSError, ValueError, AttributeError):
        return False


def transcript_for(payload, brain_roots=None):
    """(path, problem) of the host transcript: transcriptPath, else <brain root>/<conversationId>/.../transcript.jsonl."""
    cid = str(payload.get("conversationId") or "")
    tp = payload.get("transcriptPath") or payload.get("transcript_path")
    if isinstance(tp, str) and tp.strip():
        path = pathlib.Path(tp)
        m = TRANSCRIPT_DIR.search(path.as_posix())
        if m and cid and m.group(1).lower() != cid.lower():
            return None, "OTHER_CONVERSATION"
        if path.is_file():
            return path, None
    roots = [pathlib.Path(r) for r in brain_roots or []]
    if not roots:
        gemini = pathlib.Path.home() / ".gemini"
        roots = [gemini / name / "brain" for name in ("antigravity", "antigravity-cli", "antigravity-ide")]
    if cid and re.fullmatch(r"[A-Za-z0-9_.-]+", cid):
        for root in roots:
            cand = root / cid / ".system_generated" / "logs" / "transcript.jsonl"
            if cand.is_file():
                return cand, None
    return None, "NO_TRANSCRIPT"


def _used_step(folder, cid):
    """The newest step_index an earlier agy approval record of this conversation used, or -1."""
    newest = -1
    for rec in pathlib.Path(folder).glob("*.approval.json") if pathlib.Path(folder).is_dir() else []:
        try:
            data = json.loads(rec.read_text(encoding="utf-8"))
        except (OSError, ValueError):
            continue
        if isinstance(data, dict) and data.get("kind") == KIND and str(data.get("conversation_id")) == str(cid):
            if isinstance(data.get("step_index"), int):
                newest = max(newest, data["step_index"])
    return newest


def is_registered_non_director(sessions_path, cid):
    """True only when .sessions.json names this conversation with a profile other than director."""
    if not sessions_path or not cid:
        return False
    try:
        data = json.loads(pathlib.Path(sessions_path).read_text(encoding="utf-8-sig"))
    except (OSError, ValueError):
        return False
    entry = (data.get("sessions") or {}).get(cid) if isinstance(data, dict) and isinstance(data.get("sessions"), dict) else None
    if entry is None:
        return False
    prof = entry.get("profile") if isinstance(entry, dict) else entry
    return str(prof).strip().lower() != "director"


def _record(folder, sha, rev):
    path = pathlib.Path(folder) / f"{rev}-{sha}.approval.json"
    try:
        data = json.loads(path.read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return path, None
    return path, data if isinstance(data, dict) else None


def _find(payload, brain_roots, text, sg, folder, cid):
    """(found, why, transcript path, sources, steps): the user's words in this conversation's host transcript."""
    tpath, why = transcript_for(payload, brain_roots)
    found, sources, steps = None, [], ()
    if tpath is not None:
        audit = _load(HERE / "agy_audit.py", "_agy_approval_audit")
        steps, _, sources = audit.load_transcript_steps_with_sources(tpath)
        found, why = find_evidence(sg.field(sg.strip_comments(text), "使用者確認原話"), steps, sg.squash)
        if found and isinstance(found[1].get("step_index"), int) and found[1]["step_index"] <= _used_step(folder, cid):
            found, why = None, "STALE_CONFIRM"
    return found, why, tpath, sources, steps


def _write_record(sg, text, sha, rev, folder, evidence):
    record = pathlib.Path(folder) / f"{rev}-{sha}.approval.json"
    body = json.dumps(sg.approval_record(text, sha, rev, evidence), ensure_ascii=False, indent=2) + "\n"
    sg.load_common().write_bytes_atomic(record, body.encode("utf-8"))
    return record


def _sealed(sg, folder, rev, sha, tag, cid, state_dir, write):
    """5.0.0 C4V A5 (KI-219 / KI-232 / KI-235, the same steps base `spec_gate.py approve` takes): the look at
    brief-history and the writes into it are one step under the history lock; a folder something else changed is not
    written into (the base APPROVAL_BROKEN text, said once as WAITING); every file written is put into HASHES/ with
    one audit line (spec_gate.record_hashes). Before, this hook wrote the snapshot and record with no hash: a folder
    that already had a hash list then failed spec_gate check (APPROVAL_BROKEN, unlisted file). write() -> (lines,
    names of the files written)."""
    try:
        with sg.history_lock(folder):
            blocked = sg.approve_blocked(folder, rev, sha)
            if blocked:
                return [] if _state_seen(state_dir, cid, f"{sha}:BLOCKED") else [f"SPEC_APPROVAL: WAITING {tag} {blocked}"]
            lines, names = write()
            notes = []
            if not sg.record_hashes(folder, names, notes):
                notes.append(f"{sg.HASH_DIR}/ 讀不出來，這次寫的檔案沒有記進去；check 會判 APPROVAL_BROKEN")
            return lines + [note.strip().lstrip("~ ").strip() for note in notes]
    except TimeoutError as error:
        return [f"SPEC_APPROVAL: WAITING {tag} HISTORY_BUSY: 另一個核准正在寫 {pathlib.Path(folder).name}（{error}）；下一輪再試"]


def _keep(sg, folder, brief, text, rev, sha, evidence):
    """5.0.0 C4V A6 (KI-185, R-4): a verified approval is also kept in <repo>/.dw_state/approvals.json through the base
    spec_gate.keep_approval, which calls rule_hints.record_approval(..., items=[<brief>@rev<N>]): the approval names
    what it settles. Extra: a failure there leaves the approval as it is."""
    try:
        sg.keep_approval(folder, brief, text, rev, sha, evidence, [])
    except Exception:  # noqa: BLE001 - the approval record is what counts
        pass


def _verified_evidence(found, tpath, sources, cid, facts):
    kind, step = found[:2]
    return {"source": kind, "verified": True, "transcript": pathlib.Path(tpath).as_posix(),
            "transcript_sha256": sources[0]["sha256"], "message_time": step.get("created_at"),
            "host": "antigravity", "kind": KIND, "conversation_id": cid, "step_index": step.get("step_index"), **facts}


def _reverify(payload, brain_roots, sg, text, sha, rev, folder, tag, cid, state_dir, brief=None):
    """An approval this hook recorded UNVERIFIED (no transcript then): once a transcript of the same conversation can
    be read, check the words once. Found as the user's -> the record becomes verified (`SPEC_APPROVAL: VERIFIED`);
    not found -> one warning line, the approval and its snapshot stay (the gate keeps warning; nothing is deleted)."""
    path, rec = _record(folder, sha, rev)
    if (not rec or rec.get("verified") is True or rec.get("kind") != KIND
            or str(rec.get("conversation_id")) != str(cid)):
        return []
    if transcript_for(payload, brain_roots)[0] is None or _state_peek(state_dir, cid, f"{sha}:REVERIFY_DONE"):
        return []  # still no transcript (the gate already warns), or this check was done: say nothing
    found, why, tpath, sources, steps = _find(payload, brain_roots, text, sg, folder, cid)
    _state_seen(state_dir, cid, f"{sha}:REVERIFY_DONE")
    if found and not found[2]:  # KI-372: the card is approved already, so only the message itself is looked at
        whole = shown((said_from(steps, found[1]) or [(0, "")])[0][1])
        return [f"SPEC_APPROVAL: STILL_UNVERIFIED {tag} 使用者那則訊息不只有卡上的原話：「{whole}」。讀一次；不是核准就改卡、請使用者再確認"]
    if not found:
        return [f"SPEC_APPROVAL: STILL_UNVERIFIED {tag} {why}: {PROBLEM_TEXT.get(why, why)}（這份初衷卡先前沒有對話紀錄可對、"
                f"記成未驗證；現在讀得到對話紀錄，可是原話對不上，核准紀錄 {path.name} 維持未驗證，gate 會繼續提醒）"]
    evidence = _verified_evidence(found, tpath, sources, cid, read_first(found, steps, text, sg)[1])
    evidence["upgraded_from"] = "UNVERIFIED"

    def write():
        record = _write_record(sg, text, sha, rev, folder, evidence)
        _keep(sg, folder, brief or pathlib.Path(folder).parent / "BRIEF.md", text, rev, sha, evidence)
        return [f"SPEC_APPROVAL: VERIFIED {tag} source={found[0]} step={found[1].get('step_index')}（先前記成未驗證的核准，"
                f"現在對過對話紀錄裡使用者的原話，核准紀錄 {record.name} 已改成已驗證）"], [record.name]
    return _sealed(sg, folder, rev, sha, tag, cid, state_dir, write)


def _approve_unverified(sg, text, data, sha, rev, folder, tag, cid, state_dir):
    """5.0.0 batch-2 sync (C1A ruling 11, `--from-chat`): no transcript to read (the hook got no transcriptPath and the
    brain folder has no such conversation) -> the card's own words count, recorded as `source=brief verified=false
    status=UNVERIFIED` (the same record base `spec_gate.py approve --from-chat` writes without --transcript) and said
    in the chat as APPROVED_UNVERIFIED; the gate warns about it, never fails. Before, the card waited (NO_TRANSCRIPT)
    and the user who had said yes could not go on until the hook was repaired. A transcript that is there is still
    always checked (another conversation's, words only the agent wrote, words the user never typed, an old step: no
    approval), and once one can be read the words are checked after all (_reverify)."""
    evidence = {"source": "brief", "verified": False, "status": "UNVERIFIED", "why": "NO_TRANSCRIPT",
                "host": "antigravity", "kind": KIND, "conversation_id": cid}
    return _sealed(sg, folder, rev, sha, tag, cid, state_dir,
                   lambda: _write_unverified(sg, text, data, sha, rev, folder, tag, cid, state_dir, evidence))


def _write_unverified(sg, text, data, sha, rev, folder, tag, cid, state_dir, evidence):
    target, _ = sg.write_snapshot(data, folder, f"{rev}-{sha}.md")
    record = _write_record(sg, text, sha, rev, folder, evidence)
    _state_seen(state_dir, cid, f"{sha}:APPROVED")
    return [f"SPEC_APPROVAL: APPROVED_UNVERIFIED {tag} source=brief verified=false（{PROBLEM_TEXT['NO_TRANSCRIPT']}。"
            f"卡上的使用者確認原話照記，核准紀錄 {record.name} 標成未驗證（UNVERIFIED），gate 檢查時會提醒；hook 之後讀得到"
            f"這個對話的紀錄時會自動補對原話。快照 {folder.name}/{target.name} 已寫好，可以照規格開工）",
            f"BRIEF_LOCKED rev={rev} sha={sha} snapshot={folder.name}/{target.name}"], [target.name, record.name]


def approve_from_chat(payload, brief, tools, sessions=None, state_dir=None, brain_roots=None):
    """Lines to inject (possibly none). Writes the snapshot and the approval record on the user's words found in the
    transcript, or - with no transcript to read at all - as UNVERIFIED (C1A ruling 11)."""
    cid = str(payload.get("conversationId") or "")
    brief = pathlib.Path(brief)
    if not brief.is_file() or is_registered_non_director(sessions, cid):
        return []
    sg = _load(pathlib.Path(tools) / "spec_gate.py", "_agy_approval_sg")
    data = brief.read_bytes()
    try:
        text = data.decode("utf-8-sig")
    except UnicodeDecodeError:
        return []
    problems = sg.content_problems(text)
    if any(code == "NOT_LOCKED" for code, _ in problems):
        return []  # still a draft: nothing to approve, nothing to say
    sha, rev = sg.brief_hash(data), sg.revision(sg.strip_comments(text))
    folder = sg.default_folder(brief)
    tag = f"rev={rev} sha={sha[:12]}"
    if problems:
        key = f"{sha}:CONTENT:{','.join(code for code, _ in problems)}"
        if _state_seen(state_dir, cid, key):
            return []
        return [f"SPEC_APPROVAL: WAITING {tag} 初衷卡標了 LOCKED，可是還不能核准："
                + "；".join(f"{code} {why}" for code, why in problems)]
    status, _ = sg.check(brief, folder)
    if status == "PASS":
        return _reverify(payload, brain_roots, sg, text, sha, rev, folder, tag, cid, state_dir, brief)
    stale = sg.reapprove_problem(data, folder)
    if stale:
        stale = re.sub(r"再跑 approve(?: --from-chat)?", "請使用者在對話裡再確認一次並照抄那次的原話；hook 會自動核准", stale)
        return [] if _state_seen(state_dir, cid, f"{sha}:REAPPROVE") else [f"SPEC_APPROVAL: WAITING {tag} {stale}"]
    found, why, tpath, sources, steps = _find(payload, brain_roots, text, sg, folder, cid)
    if tpath is None and why == "NO_TRANSCRIPT":
        return _approve_unverified(sg, text, data, sha, rev, folder, tag, cid, state_dir)
    if not found:
        if _state_seen(state_dir, cid, f"{sha}:{why}"):
            return []
        return [f"SPEC_APPROVAL: WAITING {tag} {why}: {PROBLEM_TEXT.get(why, why)}"]
    unread, facts = read_first(found, steps, text, sg)
    if unread:
        return [] if _state_seen(state_dir, cid, f"{sha}:READ_FIRST:{facts['read_upto']}") else [f"SPEC_APPROVAL: WAITING {tag} {unread}"]

    def write():
        evidence = _verified_evidence(found, tpath, sources, cid, facts)
        target, _ = sg.write_snapshot(data, folder, f"{rev}-{sha}.md")
        record = _write_record(sg, text, sha, rev, folder, evidence)
        _keep(sg, folder, brief, text, rev, sha, evidence)
        _state_seen(state_dir, cid, f"{sha}:APPROVED")
        kind, step = found[:2]
        return [f"SPEC_APPROVAL: APPROVED {tag} source={kind} step={step.get('step_index')}（使用者在對話裡的原話已核對；"
                f"快照 {folder.name}/{target.name} 和核准紀錄 {record.name} 已寫好，可以照規格開工）",
                f"BRIEF_LOCKED rev={rev} sha={sha} snapshot={folder.name}/{target.name}"], [target.name, record.name]
    return _sealed(sg, folder, rev, sha, tag, cid, state_dir, write)

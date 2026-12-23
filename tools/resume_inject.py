"""Put the RESUME_STATE header and its open items back in front of the agent after a resume or a compaction
(DIRECTOR-WORK 2.4.0, a SessionStart hook; opt-in: setup_project_settings.py --resume-inject FILE).

  python -I -X utf8 resume_inject.py --file RESUME_STATE.md [--max-bytes 2048] [--section NAME ...]
                                     [--sources resume,compact] [--config director_work.json]

As a hook it reads the SessionStart input on stdin and acts only when its "source" is one of --sources (default
resume and compact; startup, clear and fork print nothing). With no input (a person running it), it prints as if
resumed. It prints, as plain text (SessionStart adds a hook's stdout to the context):
  - 4.0.0 (P-LANG), always first and never cut: `LANG: <language.user>（<label>）：接下來所有給人看的文字都用這個語言`,
    from --config (director_work.json `language`), else the `LANG:` line of FILE; neither gives `LANG: NOT_SET ...`.
    It counts toward --max-bytes: the rest is cut first,
  - 4.0.0 B7 (N6, L-400-15), second and never cut: `NOW: <ISO 8601 with offset> ...` from this computer's clock, so the
    agent copies the time instead of writing one (--now ISO replaces the clock in tests),
  - one line saying where the text comes from,
  - the first four lines of FILE (the header docs/06 asks for: PROGRESS / DOING / NEXT_STEP / COMMS),
  - each open-items section: a markdown heading or a `KEY:` line whose name is one of --section (default OPEN ITEMS,
    OPEN_ITEMS, OPEN_DECISIONS, IN_FLIGHT, 未完成, 待辦), with the lines under it up to the next heading or KEY: line,
all cut at --max-bytes (default 2048, UTF-8 bytes; whole lines; a note says where it was cut and that the full file is
FILE). Only those first bytes are ever put in front of the agent, in the order above (5.1.0, KI-324): keep the four
header lines short, put the open item that matters most at the top of the first open-items section, and raise
--max-bytes (up to 10000) when the cut note shows up. Nothing else of the file goes in: the agent reads the rest itself when it needs it. A missing or unreadable
FILE prints the LANG line and one line saying so. The exit code is always 0 for a hook run (SessionStart cannot block anyway) and 2 for
bad arguments.

It runs once per session start, never per turn, so it costs at most --max-bytes of context per resume.
What the official Claude Code hooks reference says, checked on 2026-11-15 at https://code.claude.com/docs/en/hooks :
SessionStart matcher / "source" values startup, resume, clear, compact (and fork); its stdout and
hookSpecificOutput.additionalContext are added to the context, capped at 10,000 characters. PreCompact (trigger
manual / auto) and PostCompact (compact_summary) also exist; PostCompact cannot add context. Behaviour in a given
Claude Code build is NOT_VERIFIED by a live run. Standard library only.
"""
import argparse
import datetime
import importlib.util
import json
import pathlib
import re
import subprocess
import sys

DEFAULT_SECTIONS = ("OPEN ITEMS", "OPEN_ITEMS", "OPEN_DECISIONS", "IN_FLIGHT", "未完成", "待辦")
DEFAULT_SOURCES = ("resume", "compact")
HEADER_LINES = 4
KEY = re.compile(r"^([A-Z][A-Z0-9_ /-]*?)\s*:")
HEADING = re.compile(r"^#{1,6}\s+(.*?)\s*#*\s*$")
LANG = re.compile(r"^\s*LANG\s*[:=]\s*([A-Za-z][A-Za-z0-9_-]*)")
LANG_TEXT = "：接下來所有給人看的文字都用這個語言"
LANG_NOT_SET = "LANG: NOT_SET：沒有語言設定，用 PO 指定的語言回報，並在 RESUME_STATE 補上 LANG: 行"


def norm(name):
    return re.sub(r"[\s_]+", " ", name.strip()).upper()


def block_name(line):
    """The name of a block that starts on this line (a heading or a KEY: line), else None."""
    found = HEADING.match(line)
    if found:
        return found.group(1)
    found = KEY.match(line)
    return found.group(1) if found else None


def open_blocks(lines, names):
    """The blocks (lists of lines) whose name is in names, in file order; the header lines are not searched."""
    wanted = {norm(n) for n in names}
    out, current = [], None
    for line in lines[HEADER_LINES:]:
        name = block_name(line)
        if name is not None:
            current = [line] if norm(name) in wanted else None
            if current is not None:
                out.append(current)
        elif current is not None:
            current.append(line)
    return [[l for l in block if l.strip()] or block for block in out]


def capped(lines, limit):
    """Whole lines up to limit UTF-8 bytes (counting newlines) and whether some were cut."""
    out, size = [], 0
    for line in lines:
        cost = len(line.encode("utf-8")) + 1
        if size + cost > limit:
            return out, True
        out.append(line)
        size += cost
    return out, False


def lang_check():
    spec = importlib.util.spec_from_file_location("ri_lang_check", pathlib.Path(__file__).with_name("lang_check.py"))
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def lang_line(text="", settings=None):
    """4.0.0: the LANG line: from director_work.json settings, else the file's `LANG:` line, else NOT_SET."""
    if settings:
        return f"LANG: {settings['user']}（{settings['label']}）{LANG_TEXT}"
    for line in text.splitlines():
        found = LANG.match(line)
        if found and found.group(1).upper() != "NOT_SET":
            tag = found.group(1)
            return f"LANG: {tag}（{lang_check().label_of(tag)}）{LANG_TEXT}"
    return LANG_NOT_SET


def render(text, name, limit, sections=DEFAULT_SECTIONS, lang=None, now=None):
    """The text to inject (pure: the file's text in, the context text out). The LANG line comes first and is never
    cut: its bytes come off the cap before anything else. now: the NOW line (4.0.0 B7), second and never cut."""
    first, cap = lang or lang_line(text), limit
    if len(first.encode("utf-8")) + 1 > limit // 2:  # a giant label must not eat the cap
        first = first.encode("utf-8")[:limit // 2 - 1].decode("utf-8", errors="ignore")
    limit -= len(first.encode("utf-8")) + 1
    if now:
        first += "\n" + now
        limit -= len(now.encode("utf-8")) + 1
    lines = text.splitlines()
    head = f"[resume_inject] header and open items of {name} (the rest is in that file; read it when needed):"
    body = lines[:HEADER_LINES]
    blocks = open_blocks(lines, sections)
    if blocks:
        body.append("")
        for block in blocks:
            body += block
    else:
        body.append(f"(no open-items section: none of {', '.join(sections)})")
    note = f"[resume_inject] cut at {cap} bytes (--max-bytes): put what matters first; rest: the file"
    kept, cut = capped([head] + body, limit - (len(note.encode("utf-8")) + 1))
    return "\n".join([first] + kept + ([note] if cut else [])) + "\n"


def now_text(override=None):
    """The NOW line from tools/_common.py (one format for every tool, L-400-15); an unreadable --now gives none."""
    spec = importlib.util.spec_from_file_location("ri_common", pathlib.Path(__file__).with_name("_common.py"))
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    import datetime  # noqa: PLC0415
    stamp = None
    if override:
        try:
            stamp = datetime.datetime.fromisoformat(override.replace("Z", "+00:00"))
        except ValueError:
            return None
        stamp = stamp if stamp.tzinfo else stamp.replace(tzinfo=datetime.timezone.utc)
    return module.now_line(stamp)


def wanted_source(stdin_text, sources):
    """True when this run should print: no hook input (a person), or a SessionStart source in sources."""
    if not stdin_text.strip():
        return True
    try:
        call = json.loads(stdin_text)
    except ValueError:
        return True
    if not isinstance(call, dict):
        return True
    source = call.get("source")
    return source is None or source in sources


def main(argv=None):
    sys.stdout.reconfigure(encoding="utf-8")  # before parse_args: --help prints during parsing
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--file", required=True, help="the RESUME_STATE.md to read")
    ap.add_argument("--max-bytes", type=int, default=2048, help="cap of the printed text in UTF-8 bytes, 256-10000 (default 2048); only this "
                    "much from the top is injected, so put what matters first")
    ap.add_argument("--section", action="append", help="name of an open-items section (repeatable; default "
                    + ", ".join(DEFAULT_SECTIONS) + ")")
    ap.add_argument("--sources", default=",".join(DEFAULT_SOURCES), help="SessionStart sources to act on (default resume,compact)")
    ap.add_argument("--config", help="4.0.0: director_work.json whose `language` block gives the LANG line")
    ap.add_argument("--now", help="4.0.0 B7: an ISO time for the NOW line instead of the clock (tests)")
    try:
        a = ap.parse_args(argv)
    except SystemExit as stop:
        return 0 if stop.code in (0, None) else 2
    if not 256 <= a.max_bytes <= 10000:
        print(f"resume_inject: --max-bytes {a.max_bytes} outside 256-10000", file=sys.stderr)
        return 2
    sources = tuple(s.strip() for s in a.sources.split(",") if s.strip())
    stdin_text = "" if sys.stdin is None or sys.stdin.isatty() else sys.stdin.read()
    if stdin_text.strip():  # 5.1.0 (KI-319): tool_use.py's record; a person running it by hand is no hook run
        try:
            spec = importlib.util.spec_from_file_location("dw_resume_note", pathlib.Path(__file__).with_name("_runtime.py"))
            module = importlib.util.module_from_spec(spec)
            spec.loader.exec_module(module)
            module.note_tool_use(json.loads(stdin_text), "resume_inject", a.config)
        except Exception:  # noqa: BLE001 - a hook never fails
            pass
    if not wanted_source(stdin_text, sources):
        return 0
    settings = None
    if a.config:
        try:
            settings = lang_check().load_config(a.config)[0]
        except Exception:  # noqa: BLE001 - a hook never fails; the file's LANG: line is used instead
            settings = None
    path = pathlib.Path(a.file)
    try:
        text = path.read_text(encoding="utf-8-sig", errors="replace")
    except OSError as error:
        print(lang_line("", settings))
        print(f"[resume_inject] no RESUME_STATE read from {path} ({type(error).__name__}); find the work state by hand")
        return 0
    sys.stdout.flush()  # bytes, not text: no CR added on Windows, so the cap is exact
    sys.stdout.buffer.write(render(text, path.as_posix(), a.max_bytes, tuple(a.section or DEFAULT_SECTIONS),
                                   lang_line(text, settings), now_text(a.now)).encode("utf-8"))
    for line in project_lines_of(path, text, a.config, a.now, stdin_text):  # 6.0.0 (KI-342, KI-357, KI-359)
        sys.stdout.buffer.write(("\n" + line + "\n").encode("utf-8"))
    hint = interrupted_line(path, stdin_text)
    if hint:  # 5.0.0 C3W hook #4 (KI-177): after the capped text, one line; it never cuts the state itself
        sys.stdout.buffer.write(("\n" + hint + "\n").encode("utf-8"))
    missed = missed_wake_line(a.config, a.now)
    if missed:  # 5.0.0 C3W (L3, KI-238): a wake the OS scheduler never ran is said at the start of the session
        sys.stdout.buffer.write((missed + "\n").encode("utf-8"))
    return 0


def project_lines_of(path, text, config=None, now=None, stdin_text=""):
    """6.0.0: after the capped text, each at most a few lines: the header is older than the notes below it (KI-357); what
    the user asked for that waits for a decision (KI-342); the reminders kept for this session (KI-359, notices.py); after a compaction, that they come too often (KI-360). A
    person running the tool by hand gets the first two; any failure gives nothing."""
    out = []
    try:
        def load(name):
            spec = importlib.util.spec_from_file_location(f"dw_resume_{name}", pathlib.Path(__file__).with_name(name + ".py"))
            module = importlib.util.module_from_spec(spec)
            spec.loader.exec_module(module)
            return module
        moment = datetime.datetime.fromisoformat(now) if now else datetime.datetime.now().astimezone()
        moment = moment if moment.tzinfo else moment.astimezone()
        old = load("check_future_time").stale_header(text, moment)
        if old:
            out.append(f"~ WARN RESUME_HEADER_OLD 開頭四行停在 {old[0]}，下面已經記到 {old[1]}：先看下面最新一段，再把開頭改成現況")
        line = load("request_ledger").start_line(path.resolve().parent, config)
        out += [line] if line else []
        call = json.loads(stdin_text) if stdin_text.strip() else None
        notices = load("notices")
        state = notices.home(path.resolve().parent)
        if isinstance(call, dict) and state is not None and not call.get("agent_id"):
            if call.get("source") == "compact":  # KI-405
                notices.forget(state, str(call.get("session_id") or "-"))
            out += notices.take(state, str(call.get("session_id") or "-"))
        if isinstance(call, dict) and state is not None and call.get("source") != "compact" and not call.get("agent_id"):  # KI-394: another one takes over
            out += taken_over(path.resolve().parent, str(call.get("session_id") or ""))
        if isinstance(call, dict) and call.get("source") == "compact" and call.get("transcript_path"):  # KI-360
            reader = load("transcript_reader")
            line = reader.compact_advice(reader.compactions(call["transcript_path"]))
            out += [line] if line else []
    except Exception:  # noqa: BLE001 - a hook never fails, and the state itself is printed already
        pass
    return out


def taken_over(director, session, seconds=8):
    """KI-394: what handoff.py takeover finds wrong, at most four lines; nothing when the same hands go on."""
    try:
        done = subprocess.run([sys.executable, "-I", "-X", "utf8", str(pathlib.Path(__file__).with_name("handoff.py")), "takeover", "--director", str(director),
                               "--session", session], capture_output=True, encoding="utf-8", errors="replace", timeout=seconds, stdin=subprocess.DEVNULL)
    except subprocess.TimeoutExpired:
        return [f"~ WARN HANDOFF 換手檢查 {seconds} 秒沒跑完，還沒查：跑 handoff.py verify"]
    if done.returncode == 0:
        return []
    lines = [line for line in done.stdout.splitlines() if line.startswith("  - ")]
    return ["~ WARN HANDOFF 換了人接手，紀錄對不起來，先補齊再往下做（handoff.py verify）：", *lines[:3],
            *([f"  - 還有 {len(lines) - 3} 項"] if len(lines) > 3 else [])]


def missed_wake_line(config=None, now=None, grace_min=10.0):
    """5.0.0 C3W (L3): one line when wake_os.json holds a wake that did not fire (missed, or armed and more than
    grace_min minutes past); reads only (`wake_os.py wakes` marks and audits). Any failure gives None."""
    try:
        def load(name):
            spec = importlib.util.spec_from_file_location(f"dw_resume_{name}", pathlib.Path(__file__).with_name(name + ".py"))
            module = importlib.util.module_from_spec(spec)
            spec.loader.exec_module(module)
            return module
        wake = load("wake_os")
        settings, base = load("_runtime").load_runtime(config)
        tasks = wake.read_record(wake.record_path(settings, base))["tasks"]
        moment = wake.parse_time(now) if now else wake.now_local()
        names = []
        for task in tasks:
            status = task.get("status")
            if status == "armed":
                try:
                    late = moment - wake.parse_time(task.get("at")) > datetime.timedelta(minutes=grace_min)
                except Exception:  # noqa: BLE001
                    late = False
                status = "missed" if late else status
            if status == "missed":
                names.append(str(task.get("name")))
        if not names:
            return None
        return (f"HINT WAKE_MISSED: {len(names)} wake(s) never fired ({', '.join(names[:3])}); run `wake_os.py wakes`, "
                "then arm a new WAKE_AT from the real RESET_AT")
    except Exception:  # noqa: BLE001 - a reminder never costs the resume text
        return None


def interrupted_line(path, stdin_text):
    """5.0.0 C3W hook #4: rule_hints.resume_hint for FILE (HINT H-177 when IN_FLIGHT work was cut off), keyed on the
    SessionStart session; any failure gives None (the resume text still goes out)."""
    try:
        call = json.loads(stdin_text) if stdin_text.strip() else {}
        session = call.get("session_id") if isinstance(call, dict) else None
        spec = importlib.util.spec_from_file_location("dw_resume_rule_hints",
                                                      pathlib.Path(__file__).with_name("rule_hints.py"))
        module = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(module)
        return module.resume_hint(path, session if isinstance(session, str) else None)
    except Exception:  # noqa: BLE001 - a reminder never costs the resume text
        return None


if __name__ == "__main__":
    sys.exit(main())

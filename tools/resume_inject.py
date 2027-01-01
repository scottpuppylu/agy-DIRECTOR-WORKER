"""Put the RESUME_STATE header and its open items back in front of the agent after a resume or a compaction
(DIRECTOR-WORK 2.4.0, a SessionStart hook; opt-in: setup_project_settings.py --resume-inject FILE).

  python -I -X utf8 resume_inject.py --file RESUME_STATE.md [--max-bytes 3072] [--section NAME ...]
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
  - what did not fit, before anything else of FILE (6.0.0, KI-476): which header line or section was cut, how many lines are
    left and the line of the file they start at,
  - the header docs/06 asks for (PROGRESS / DOING / NEXT_STEP / COMMS), found by name (KI-476): a title or an UPDATED line above
    it used to push NEXT_STEP out. NEXT_STEP gets the most room. A key that stands only below a later heading is marked as
    maybe old; with a key missing, that is said and the first four lines of FILE go in too,
  - each open-items section: a markdown heading or a `KEY:` line whose name is one of --section (default OPEN ITEMS,
    OPEN_ITEMS, OPEN_DECISIONS, IN_FLIGHT, 未完成, 待辦, DO_NOT_REPEAT, TODO), with the lines under it. The sections share the
    room, so one long section does not push the next one out. Left out: HTML comments, ticked items, a section that says NONE,
all cut at --max-bytes (default 3072, UTF-8 bytes). A FILE with none of the four keys is printed as before 6.0.0: its first four
lines and its open-items sections, whole lines up to 2048 bytes, the cut note at the end. Only those bytes are ever put in front
of the agent (5.1.0, KI-324): keep the header lines short, put the open item that matters most at the top of its section, and
raise --max-bytes (up to 10000) when the cut note shows up. Nothing else of the file goes in: the agent reads the rest itself when it needs it. A missing or unreadable
FILE prints the LANG line and one line saying so. The exit code is always 0 for a hook run (SessionStart cannot block anyway) and 2 for
bad arguments.

It runs once per session start, never per turn, so it costs at most --max-bytes of context per resume.

As a PreCompact hook (6.0.0, KI-476; the input says hook_event_name PreCompact, the same command) it prints what the summary must
keep, first of all what only a tool result said; Claude Code takes that as the instructions for the summary. It never stops a
compaction: exit 2 would, so nothing here ends in it, and setup_project_settings.py starts it so that even a missing file ends in 0.
The older versions print the state on the same command, so a project that goes back is not stopped either.
The wording of the left-out note is adapted from Beads cmd/bd/prime.go (MIT, Copyright (c) 2025 Beads Contributors); pre_compact_text from
openai/codex (Apache-2.0, Copyright 2025 OpenAI), google-gemini/gemini-cli (Apache-2.0), OpenHands software-agent-sdk (MIT) and Compound
Engineering ce-handoff (MIT, Copyright (c) 2025 Every); see NOTICE.
What the official Claude Code hooks reference says, checked on 2026-11-15 at https://code.claude.com/docs/en/hooks :
SessionStart matcher / "source" values startup, resume, clear, compact (and fork); its stdout and
hookSpecificOutput.additionalContext are added to the context, capped at 10,000 characters. PreCompact (trigger
manual / auto; checked again 2026-12-26: stdout of exit 0 = instructions for the summary, under 10,000 characters; exit 2 or
"decision": "block" stops the compaction) and PostCompact (compact_summary) also exist; PostCompact cannot add context. Behaviour in a given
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

OLD_SECTIONS = ("OPEN ITEMS", "OPEN_ITEMS", "OPEN_DECISIONS", "IN_FLIGHT", "未完成", "待辦")  # a file without the four header keys
DEFAULT_SECTIONS = OLD_SECTIONS + ("DO_NOT_REPEAT", "TODO")
LAST_SECTIONS = ("DO NOT REPEAT", "TODO")  # after the others: work in flight and open decisions first
DEFAULT_SOURCES = ("resume", "compact")
HEADER = ("PROGRESS", "DOING", "NEXT_STEP", "COMMS")
MAX_BYTES, OLD_MAX_BYTES = 3072, 2048  # 6.0.0 (KI-476); the second for a file without the four keys: its output stays as it was
HEADER_LINES = 4
KEY = re.compile(r"^([A-Z][A-Z0-9_ /-]*?)\s*:")
HEADING = re.compile(r"^#{1,6}\s+(.*?)\s*#*\s*$")
ANY_KEY = re.compile(r"^([A-Z][A-Z0-9_ /-]*?)\s*[:：]\s*(.*)$")
COMMENT = re.compile(r"<!--.*?-->", re.S)
ITEM = re.compile(r"^(\s*)(?:[-*+]|\d+[.)])\s+(\[[xX]\])?")
EMPTY = re.compile(r"^(?:NONE|無|沒有)?[.。]?$", re.I)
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


def size(line):
    return len(line.encode("utf-8")) + 1


def clip(line, most):
    """LINE in at most MOST UTF-8 bytes; a cut one ends in an ellipsis."""
    raw = line.encode("utf-8")
    return line if len(raw) <= most else raw[:max(0, most - 3)].decode("utf-8", errors="ignore") + "…" if most > 3 else ""


def fair(sizes, room):
    """How much of ROOM each one gets: a small one what it needs, the big ones the same share of what is left."""
    out, left, room = [0] * len(sizes), len(sizes), max(0, room)
    for at in sorted(range(len(sizes)), key=lambda n: sizes[n]):
        out[at] = min(sizes[at], room // left)
        room, left = room - out[at], left - 1
    return out


def uncommented(text):
    """The lines of TEXT without HTML comments (the template's own explanations); the row numbers stay."""
    return COMMENT.sub(lambda hit: "\n" * hit[0].count("\n"), text).splitlines()


def header_rows(lines):
    """{key: (row, whether it stands below a later heading)} of the four header keys, found by name (KI-476)."""
    rows = {}
    for key in HEADER:
        wanted = re.compile(rf"^\s*(?:[-*>#]+\s+)*\**{key}\**\s*[:：]")
        row = next((n for n, line in enumerate(lines) if wanted.match(line)), None)
        if row is not None:
            rows[key] = row
    taken = set(rows.values())
    end = next((n for n in range(min(taken) + 1, len(lines)) if HEADING.match(lines[n]) and n not in taken), len(lines)) if rows else 0
    return {key: (row, row > end) for key, row in rows.items()}


def header_text(lines, row, late):
    """A header line; one with nothing behind the colon takes the lines right under it; an old-looking one says where it stands."""
    line = lines[row].strip()
    if re.search(r"[:：]\**$", line):
        for more in lines[row + 1:row + 6]:
            if not more.strip() or HEADING.match(more) or ANY_KEY.match(more):
                break
            line += " " + more.strip()
    return f"~ 第 {row + 1} 行，不在開頭，可能是舊的：{line}" if late else line


def sections_of(lines, names, skip):
    """[(name, [(row, line)])] of the wanted sections, in file order, the LAST_SECTIONS after the others. A heading section ends at a heading
    of its level (or a wanted one), a KEY: section at the next key, heading, or a blank line with no list after it."""
    wanted, out, current, level, done = {norm(n) for n in names}, [], None, 0, None
    for row, line in enumerate(lines):
        if row in skip:
            current = None
            continue
        heading, key = HEADING.match(line), ANY_KEY.match(line)
        name = heading[1] if heading else key[1] if key else None
        if name is not None and norm(name) in wanted:
            current, level, done = [(row, line.rstrip())], len(line) - len(line.lstrip("#")), None
            out.append((name, current))
        elif current is None:
            continue
        elif heading and (not level or len(line) - len(line.lstrip("#")) <= level) or key and not level:
            current = None
        elif not line.strip():
            after = next((x for x in lines[row + 1:] if x.strip()), "")
            current = current if level or ITEM.match(after) else None
        else:
            item, deep = ITEM.match(line), len(line) - len(line.lstrip())
            done = None if done is not None and deep <= done else done
            if item and item[2] and done is None:
                done = deep  # a ticked item, with what stands under it
            if done is None:
                current.append((row, line.rstrip()))
    held = []
    for name, rows in out:
        key = ANY_KEY.match(rows[0][1])
        said = [key[2] if key else "", *(line.strip(" -*") for _, line in rows[1:])]
        if any(not EMPTY.match(words.strip()) for words in said):
            held.append((name, rows))
    return sorted(held, key=lambda one: norm(one[0]) in LAST_SECTIONS)


def cut_note(cap, missing, brief=False):
    """The one line in front that says what is not here and where it stands. MISSING: [(name, lines left out, row they start at)]."""
    if brief:
        return f"[resume_inject] cut at {cap} bytes (--max-bytes): put what matters first"
    said = "、".join(f"{name} 還有 {count} 行（第 {row + 1} 行起）" if count else f"{name} 那一行切短了（第 {row + 1} 行）" for name, count, row in missing[:5])
    return (f"[resume_inject] cut at {cap} bytes (--max-bytes): put what matters first. 沒放完：{said}"
            + (f"，共 {len(missing)} 處" if len(missing) > 5 else "") + "。要用到時讀檔案那一段")


def render_keyed(lines, rows, name, limit, sections, first, cap):
    """6.0.0 (KI-476): render() for a file that has the header keys. LIMIT: what is left of CAP after FIRST."""
    head = f"[resume_inject] {name} 的開頭和未完項目（其他內容在檔案裡，用到再讀）："
    top = [(key, rows[key][0], header_text(lines, *rows[key])) for key in HEADER if key in rows]
    skip = {row for row, _ in rows.values()}
    if len(rows) < len(HEADER):
        opening = [(row, line.strip()) for row, line in enumerate(lines[:HEADER_LINES]) if line.strip() and row not in skip]
        top = [("開頭", row, line) for row, line in opening] + top
        top.append(("", 0, f"~ 檔案裡沒有 {'、'.join(key for key in HEADER if key not in rows)}：先補上"))
    blocks = sections_of(lines, sections, skip)
    whole = [first, head, *(line for _, _, line in top), *([""] if blocks else []), *(line for _, held in blocks for _, line in held)]
    if sum(map(size, whole)) <= cap:
        return "\n".join(whole) + "\n"
    full = [(key, 0, row) for key, row, _ in top if key] + [(section, len(held), held[-1][0]) for section, held in blocks]
    brief, room = False, limit - size(head) - size(cut_note(cap, full))
    if room < 160:  # a tiny cap: the header lines come before the words about them
        head, brief, room = None, True, limit - size(cut_note(cap, full, True))
        blocks = blocks if room >= 160 else []
    body = sum(size(line) for _, held in blocks for _, line in held)
    for_top = max(room // 2, room - body - 1) if blocks else room
    sizes = [size(line) for _, _, line in top]
    at = next((n for n, (key, _, _) in enumerate(top) if key == "NEXT_STEP"), None)
    mine = min(sizes[at], for_top * 2 // 5) if at is not None else 0  # the next step first
    shares = fair([0 if n == at else s for n, s in enumerate(sizes)], for_top - mine)
    kept, missing = [], []
    for n, (key, row, line) in enumerate(top):
        short = clip(line, (mine if n == at else shares[n]) - 1)
        kept += [short] if short else []
        missing += [(key, 0, row)] if short != line else []
    out, room = [], room - sum(map(size, kept)) - 1
    for n, (section, held) in enumerate(blocks):
        share, shown = fair([sum(size(line) for _, line in rows_) for _, rows_ in blocks[n:]], room)[0], 0
        for row, line in held:
            short = line if size(line) <= share else clip(line, share - 1) if share > 60 or not shown else ""
            if not short:
                break
            out.append(short)
            share, room = share - size(short), room - size(short)
            if short != line:
                break
            shown += 1
        if shown < len(held):
            missing.append((section, len(held) - shown, held[shown][0]))
    body = [first, *([head] if head else []), *([cut_note(cap, missing, brief)] if missing and (head or room >= 0) else []), *kept, *(["", *out] if out else [])]
    text = "\n".join(body) + "\n"
    return text if len(text.encode("utf-8")) <= cap else clip(text.rstrip("\n"), cap - 1) + "\n"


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
    lines = uncommented(text)
    rows = header_rows(lines)
    if rows:
        return render_keyed(lines, rows, name, limit, sections, first, cap)
    lines, sections = text.splitlines(), OLD_SECTIONS if tuple(sections) == DEFAULT_SECTIONS else sections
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


def pre_compact_text(path=None, changed=None, lang=None, subagent=False):
    """6.0.0 (KI-476): what the PreCompact hook prints, the instructions for the summary. CHANGED: when the state file was last written."""
    out = [clip(lang, 600)] if lang else []  # a broken LANG line may be of any length, and Claude Code takes 10,000 characters
    out += ["摘要是給接手的自己看的，只寫下面這些，每項一行，沒有就不寫：",
            "1. 只出現在工具結果裡的結論：寫結論和「檔案:行」或輸出檔路徑，不寫「查過了」。這類最容易不見，不見就要整個重查。"]
    if path and not subagent:
        out.append(f"2. {path} 壓縮後會自動放回開頭四行和未完項目，不用重抄。它最後寫在 {changed}，之後才做完、查到、決定的全部寫出來，這些只剩對話裡有。")
    else:
        out.append("2. 這次要交什麼、交到哪個路徑、已經寫好哪些檔、還差哪些。")
    out += ["3. 試過不行的：試了什麼、為什麼不行。",
            "4. 還在跑的：背景工作的輸出檔；子代理的 agent ID 和它在做哪一件。壓縮後用 ID 接回，不重開一份。",
            "5. 驗過的：指令、結果、當時的提交。沒跑的寫沒跑。",
            "6. 每個決定標明是誰的：使用者說的（引原話）、總監定的、還是自己推的，不確定就寫不確定。摘要裡的話不能當成使用者同意。",
            "7. 下一步的第一個動作，寫到可以直接做。",
            "使用者的原話、編號、路徑、數字照抄。做到一半的不要寫成做完，這次的選擇不要寫成以後的規則。"]
    return "\n".join(out) + "\n"


def before_compaction(stdin_text, file, settings=None):
    """The text for a PreCompact call, or None when the input is something else."""
    try:
        call = json.loads(stdin_text) if stdin_text.strip() else None
    except ValueError:
        return None
    if not isinstance(call, dict) or call.get("hook_event_name") != "PreCompact":
        return None
    path, changed, text = pathlib.Path(file), None, ""
    try:
        text = path.read_text(encoding="utf-8-sig", errors="replace")
        changed = datetime.datetime.fromtimestamp(path.stat().st_mtime).strftime("%m-%d %H:%M")
    except OSError:
        pass
    return pre_compact_text(path.as_posix() if changed else None, changed, lang_line(text, settings), bool(call.get("agent_id")))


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
    ap.add_argument("--max-bytes", type=int, help=f"cap of the printed text in UTF-8 bytes, 256-10000 (default {MAX_BYTES}; a file with none of the four "
                    f"header keys: {OLD_MAX_BYTES}); only this much from the top is injected, so put what matters first")
    ap.add_argument("--section", action="append", help="name of an open-items section (repeatable; default "
                    + ", ".join(DEFAULT_SECTIONS) + ")")
    ap.add_argument("--sources", default=",".join(DEFAULT_SOURCES), help="SessionStart sources to act on (default resume,compact)")
    ap.add_argument("--config", help="4.0.0: director_work.json whose `language` block gives the LANG line")
    ap.add_argument("--now", help="4.0.0 B7: an ISO time for the NOW line instead of the clock (tests)")
    try:
        a = ap.parse_args(argv)
    except SystemExit as stop:
        return 0 if stop.code in (0, None) else 2
    if a.max_bytes is not None and not 256 <= a.max_bytes <= 10000:
        print(f"resume_inject: --max-bytes {a.max_bytes} outside 256-10000", file=sys.stderr)
        return 2
    sources = tuple(s.strip() for s in a.sources.split(",") if s.strip())
    spec = importlib.util.spec_from_file_location("dw_resume_note", pathlib.Path(__file__).with_name("_runtime.py"))
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    stdin_text = "" if sys.stdin is None or sys.stdin.isatty() else module.hook_text()
    if stdin_text.strip():  # 5.1.0 (KI-319): tool_use.py's record; a person running it by hand is no hook run
        try:
            module.note_tool_use(json.loads(stdin_text), "resume_inject", a.config)
        except Exception:  # noqa: BLE001 - a hook never fails
            pass
    settings = None
    if a.config:
        try:
            settings = lang_check().load_config(a.config)[0]
        except Exception:  # noqa: BLE001 - a hook never fails; the file's LANG: line is used instead
            settings = None
    summary = before_compaction(stdin_text, a.file, settings)
    if summary is not None:
        sys.stdout.write(summary)
        return 0
    if not wanted_source(stdin_text, sources):
        return 0
    path = pathlib.Path(a.file)
    try:
        text = path.read_text(encoding="utf-8-sig", errors="replace")
    except OSError as error:
        print(lang_line("", settings))
        print(f"[resume_inject] no RESUME_STATE read from {path} ({type(error).__name__}); find the work state by hand")
        return 0
    sys.stdout.flush()  # bytes, not text: no CR added on Windows, so the cap is exact
    cap = a.max_bytes or (MAX_BYTES if header_rows(uncommented(text)) else OLD_MAX_BYTES)
    sys.stdout.buffer.write(render(text, path.as_posix(), cap, tuple(a.section or DEFAULT_SECTIONS),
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
        if any((p / ".dw_trash").is_dir() for p in list(path.resolve().parents)[:3]):  # 6.2.0 (KI-655): what was put aside takes room until he lets it go
            out += [f"~ NOTE TRASH {line}" for line in load("delete_guard").trash_places(path.resolve().parent)]
        first, waiting = len(out), False
        call = json.loads(stdin_text) if stdin_text.strip() else None
        notices = load("notices")
        state = notices.home(path.resolve().parent)
        if isinstance(call, dict) and state is not None and not call.get("agent_id"):
            if call.get("source") == "compact":  # KI-405
                notices.forget(state, str(call.get("session_id") or "-"))
            out += notices.told(state, str(call.get("session_id") or "-"), call.get("source") == "compact")  # KI-511
            out += notices.take(state, str(call.get("session_id") or "-"))
            waiting = any(re.match(r"~ (?:WARN|NOTE) ", line) for text in out[first:] for line in text.splitlines())
            if call.get("source") != "compact":  # 6.1.0 (KI-540): known now, and not only when the round is over
                out += known_now(path.resolve().parent)
        line = None if waiting else load("request_ledger").start_line(path.resolve().parent, config)  # the same findings once, not in two forms
        out[first:first] = [line] if line else []
        if isinstance(call, dict) and call.get("source") == "compact":  # KI-559: said when the conversation began; it is about the rules, not about the work that goes on
            out[first:] = [left for text in out[first:] if (left := "\n".join(x for x in text.splitlines() if not x.startswith("~ WARN CORRECTION_NO_CHECK")))]
        if isinstance(call, dict) and state is not None and call.get("source") != "compact" and not call.get("agent_id"):  # KI-394: another one takes over
            out += taken_over(path.resolve().parent, str(call.get("session_id") or ""))
        if isinstance(call, dict) and call.get("source") == "compact" and call.get("transcript_path"):  # KI-360
            reader = load("transcript_reader")
            line = reader.compact_advice(reader.compactions(call["transcript_path"]))
            out += [line] if line else []
            line = load("heard").last_said(call)  # KI-511
            out += [line] if line else []
    except Exception:  # noqa: BLE001 - a hook never fails, and the state itself is printed already
        pass
    return out


def known_now(director):
    """6.1.0 (KI-540): what a start can see and the check before a stop used to be the first to say: timers nobody closed, items whose time has come, a
    setting whose review is due (stop_gate.start_lines)."""
    try:
        spec = importlib.util.spec_from_file_location("dw_resume_stop", pathlib.Path(__file__).with_name("stop_gate.py"))
        module = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(module)
        return [f"~ WARN {line if len(line) < 260 else line[:259] + '…'}" for line in module.start_lines(director)[:5]]
    except Exception:  # noqa: BLE001 - the check before a stop says it all the same
        return []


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

"""Check the Director's dispatch records before and after dispatching (2.5.0). Only reads; warns by default.

Effort per dispatch (N1, lesson: work was dispatched without setting effort by difficulty). Every DISPATCH line in
DIRECTOR_LOG.md names the difficulty class and the effort it set, in its `| basis` column:

  DISPATCH WO-012 rev=1 sha=<64 hex> | class=dev effort=high model=opus

The default table (docs/05; levels as in the official Claude Code effort docs: low medium high xhigh max; 3.0.0 B18
adds off, no thinking, for mechanical work on a platform that has it, such as DeepSeek; Claude Code has no off, use low):

  mechanical                               off low      (3.0.0 B18: only follows a list, no judgment)
  routine                                  medium high
  dev, ui                                  high
  root_cause, fix_after_fail, realism, core_engine   xhigh
  repeated_failure                         xhigh max    (max only after repeated failure, then back down)

A record without class= or effort=, an unknown class or level, or an effort outside the table prints
`~ WARN EFFORT <WO-ID> line <n>: ...`. `--table FILE` replaces the table (JSON {"class": ["level", ...]}).
3.0.0 B11: without --table, a variant's own table is the default: the one adapters/*/EFFORT_TABLE*.json of the rules
checkout this tool sits in (for example dshdw adapters/deepseek/EFFORT_TABLE_DSH.json), with a line
`~ TABLE <file>`; more than one is an input error (give --table). No adapter table (the base, an installed
DIRECTOR/tools/): the table above.

  dispatch_check.py --log DIRECTOR_LOG.md [--table FILE] [--strict] [--config director_work.json]
  dispatch_check.py --order WO-012.md ...                (4.0.0: the LANG line of order files)
                                                         (6.0.0, KI-384: everything that is looked at before an order goes
                                                         out, the fields and the acceptance (gate_check.py --order) too; an
                                                         order for DW 6 with a blank part fails, exit 1)
  dispatch_check.py --review-request MSG.md ...          (5.0.0: what a dispatch / review request tells the reviewer)

Review request (5.0.0, KI-172): a dispatch or review-request message that tells the reviewer the score, the verdict or
"this version is fixed / better" steers the review. --review-request looks for the two fixed forms of pack_check.py
(8/10, PASS / FAIL in capitals: `~ WARN REVIEW_REQUEST FILE line n holds <kind>`) and quotes the text for the Director
to read (6.1.0, KI-515), then `REVIEW_REQUEST: OK|WARN files=n warnings=n`. Hint only; with --strict (exit 1) the text
counts until the Director read it.

Last line `DISPATCH_CHECK: OK|WARN records=n warnings=n`.

Duplicate dispatch (N4, lesson: the same work was dispatched twice). Before dispatching, compare the new task's
title / scope words with the open NEXT_STEP lines of the work lines' RESUME_STATE files and the recent commit subjects
of their repositories (token Jaccard: shared words / all words; CJK text counts in character pairs):

  dispatch_check.py --dup "<title and scope>" [--resume GLOB ...] [--repo DIR ...] [--since "14 days ago"]
                    [--threshold 0.5]

Prints `~ WARN DUP <score> <source>: <text>` for each line at or above the threshold, best first, `~ NOTE DUP_NEAR` for the
three nearest below it, and a last line `DUP_CHECK: OK|WARN compared=n matches=n threshold=x`. The score only sorts (the
same work in other words scores 0): read them before dispatching.

Spec gate (3.0.0, R6 hard line): when --log has a DISPATCH line, tools/spec_gate.py must pass for the brief (--brief,
default BRIEF.md beside the log): requirements LOCKED with the user's words and time, open items cleared or put off by
the user, the prior-art survey filled in, the brief unchanged since it was approved. Otherwise `FAIL SPEC_GATE` and
`DISPATCH_CHECK: FAIL`, exit 1 with or without --strict. 5.1.0 (KI-313): when the user switched the gate off, one line
`SPEC_GATE: OFF 使用者已關閉規格閘門（原話：…，<date>）` and no FAIL.

Language line (4.0.0, P-LANG): when the project has a language (the `language` block of --config, else of the
director_work.json beside --log, one folder up or in their DIRECTOR/), a DISPATCH line without `lang=<language.user>`
in its basis column, or with another language, prints `~ WARN LANG_MISSING <WO-ID> line <n>: ...`, and so does the
order file `<log folder>/orders/<WO-ID>.md` when it has no `LANG = <tag>` line. Subagents and new sessions do not
inherit the conversation's language, so the order and the dispatch message carry it (docs/05). `--order FILE ...`
checks order files for the LANG line by themselves (with or without --log). These count as warnings.

ACK deadline (4.0.0 N2, lesson: a dispatch nobody acknowledged went unnoticed). A DISPATCH line may carry
`ACK_BY=<ISO time>` in its basis column; the worker's acknowledgement is a later line `ACK <WO-ID>` (or `DONE <WO-ID>`):

  dispatch_check.py --log DIRECTOR_LOG.md --overdue [--now ISO]

prints `OVERDUE <WO-ID> ack_by=<time>` per record past its ACK_BY with no ACK / DONE line, and a last line
`ACK_CHECK: OK|OVERDUE n records_with_ack_by=n` (6.0.0: hours of a project pause or a usage stop do not count); exit 1 when any is overdue. The effort and spec gate checks do not
run in this mode. stop_gate.py lists the same records when the turn ends (runtime.stop_gate.dispatch_log).

PO source (4.0.0 B8c, lesson: a PO instruction relayed in an order or a report was taken as an authorisation). An
order (`--order`, and with --log each DISPATCH record's orders/<WO-ID>.md) or a closing report (`--report FILE ...`)
that cites a PO instruction (PO 說 / PO 12-05：「...」 / 依 PO 指示 / per the PO / the PO said ...) with no source on
that line or the next `出處:` line (出處 / 來源 / source: <PO 原話檔 or record line>, a decision-record id DD- / PO- /
OD- / CH- / ACT-n, or a file that exists) prints `~ WARN PO_UNSOURCED <file> line <n>: ...`; with --log these
count in DISPATCH_CHECK's warnings, for --order / --report a line `PO_SOURCE: OK|WARN files=n warnings=n` follows.
Asking the PO (由 / 請 / 待 PO 決定, ask the PO) is not a citation. 6.1.0 (KI-515): a TRACES_TO line that names no decision or requirement
number, no file, no words in quotes and not NONE is one too.

Borrow table (5.0.0 C3W, KI-155, WO-410-06: "worker 交件附抄誰表"). A closing report (`--report`) whose `RESEARCH:`
line points at a C0 survey (anything but N/A / ROUTINE / NONE) needs a `BORROWED:` line: a table under it (one row per
part: whose work or method it takes, its licence, or for a part written here which candidates were looked at and why
they were not used) or `BORROWED: NONE <reason>` on the line. Without one it prints `~ WARN BORROW_TABLE_MISSING
<file>` and a last line `BORROW_TABLE: OK|WARN reports=n warnings=n`. A warning, never a block (--strict makes it
exit 1 like every other warning); a report with no RESEARCH line or RESEARCH: N/A is not asked.

Exit 0 (warnings included) unless --strict, then 1 on a warning; the reminders new in 6.0.0 (HAVE_IT_MISSING,
STOPPED_WORK, ORDER_BLANK) never count for it; 1 on a spec gate failure; 2 on an input error
(missing, empty or non-UTF-8 --log, bad table, no --log, --dup or --order, a --repo that git cannot read).
"""
import argparse
import glob
import json
import os
import pathlib
import re
import shutil
import subprocess
import sys

LEVELS = ("off", "low", "medium", "high", "xhigh", "max")  # 3.0.0 B18: off (no thinking) for mechanical work
TABLE = {
    "mechanical": ["off", "low"],
    "routine": ["medium", "high"],
    "dev": ["high"],
    "ui": ["high"],
    "root_cause": ["xhigh"],
    "fix_after_fail": ["xhigh"],
    "realism": ["xhigh"],
    "core_engine": ["xhigh"],
    "repeated_failure": ["xhigh", "max"],
}
# a DISPATCH event line as gate_check reads it: optional `<date> |` column, the event, optional `| basis` columns
DISPATCH = re.compile(r"^(?:[^|`]*\|[ \t]*)?DISPATCH[ \t]+([^\s|`]+?)(?:\.md)?[ \t]+rev=\d+[ \t]+sha=[0-9a-fA-F]{64}"
                      r"[ \t]*(\|[^`]*)?$")
FIELD = re.compile(r"\b(class|effort|model|lang)\s*=\s*([^\s|]+)")
ORDER_LANG = re.compile(r"^\s*LANG\s*[:=]\s*([A-Za-z][A-Za-z0-9_-]*)", re.M)  # 4.0.0 (P-LANG)


def adapter_table(rules=None):
    """3.0.0 B11: the variant's own effort table, the one adapters/*/EFFORT_TABLE*.json of the rules checkout (default
    the folder above tools/), or None. More than one: ValueError."""
    rules = pathlib.Path(rules) if rules else pathlib.Path(__file__).resolve().parent.parent
    found = [p for p in sorted(rules.glob("adapters/*/EFFORT_TABLE*.json")) if ".bak" not in p.parent.name]  # variant_info.py may not be beside this file
    if len(found) > 1:
        raise ValueError(f"{len(found)} adapters/*/EFFORT_TABLE*.json in {rules}: give --table")
    return found[0] if found else None


def load_table(path):
    if not path:
        return TABLE
    raw = json.loads(pathlib.Path(path).read_text(encoding="utf-8-sig"))
    if not isinstance(raw, dict) or not raw or not all(
            isinstance(k, str) and isinstance(v, list) and v and all(x in LEVELS for x in v) for k, v in raw.items()):
        raise ValueError('want {"class": ["level", ...]} with levels from ' + " ".join(LEVELS))
    return raw


def dispatch_records(text):
    """(line number, order id, {class, effort, model}) for every DISPATCH event line."""
    out = []
    for n, line in enumerate(text.splitlines(), 1):
        m = DISPATCH.match(line.rstrip())
        if m:
            out.append((n, m.group(1), {k.lower(): v.lower() for k, v in FIELD.findall(m.group(2) or "")}))
    return out


def effort_warnings(records, table):
    warns = []
    for n, wo, fields in records:
        cls, effort = fields.get("class"), fields.get("effort")
        where = f"{wo} line {n}"
        if not cls or not effort:
            missing = " and ".join(k + "=" for k in ("class", "effort") if not fields.get(k))
            warns.append(f"~ WARN EFFORT {where}: no {missing} (write `| class=<class> effort=<level>` on the DISPATCH line)")
        elif cls not in table:
            warns.append(f"~ WARN EFFORT {where}: unknown class={cls} (known: {' '.join(table)})")
        elif effort not in LEVELS:
            warns.append(f"~ WARN EFFORT {where}: unknown effort={effort} (levels: {' '.join(LEVELS)})")
        elif effort not in table[cls]:
            warns.append(f"~ WARN EFFORT {where}: class={cls} wants effort {'/'.join(table[cls])}, got {effort}")
    return warns


def lang_module():
    import importlib.util
    spec = importlib.util.spec_from_file_location("dw_lang_check", pathlib.Path(__file__).with_name("lang_check.py"))
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def project_language(config, log):
    """4.0.0: language.user of --config, else of the director_work.json found from the log; None when not set."""
    module = lang_module()
    found = pathlib.Path(config) if config else module.find_config(log) if log else None
    settings = module.load_config(found)[0] if found else None
    return settings["user"] if settings else None


def order_lang_warning(path, where=None):
    """`~ WARN LANG_MISSING` for an order file without a `LANG = <tag>` line, else None."""
    try:
        text = pathlib.Path(path).read_text(encoding="utf-8-sig", errors="replace")
    except OSError as error:
        return f"~ WARN LANG_MISSING {where or path}: cannot read the order ({type(error).__name__})"
    if not ORDER_LANG.search(text):
        return (f"~ WARN LANG_MISSING {where or path}: the order has no `LANG = <language.user>` line (the worker "
                "reports in that language; templates/WORK_ORDER.md)")
    return None


# 4.0.0 B8c: a relayed PO instruction is not an authorisation unless it names its source
PO_REF = r"(?:(?<![A-Za-z0-9_])PO(?![A-Za-z0-9_]|-\d)|(?i:product owner)|產品負責人)"
PO_CITE = re.compile("|".join((
    PO_REF + r"\s*(?:\d{1,2}[-/]\d{1,2}\s*)?(?:已經?|有|曾|親口|本人)?\s*的?\s*"
             r"(?:說|講|表示|指示|要求|決定|裁示|同意|核准|批准|准了|交代|吩咐|指定|規定|原話(?!檔)|意思)",
    PO_REF + r"\s*\d{1,2}[-/]\d{1,2}\s*[：:]",
    PO_REF + r"\s*[：:]\s*[「『\"“]",
    r"(?:依|照|按|根據|遵照|遵循)\s*" + PO_REF,
    PO_REF + r"\s+(?i:(?:has\s+|had\s+|just\s+)?(?:said|says|asked|wants|instructed|approved|decided|ordered|told|"
             r"requested|agreed))\b",
    r"\b(?i:per\s+(?:the\s+)?)" + PO_REF,
    PO_REF + r"(?i:'s\s+(?:instruction|order|decision|request|words|approval))",
    r"\b(?i:(?:instruction|order|decision|request|approval)s?\s+(?:from|of|by)\s+(?:the\s+)?)" + PO_REF)))
PO_ASK = re.compile(r"(?:由|要|等|請|問|待|讓|給|需|交給|留給|向|跟|找|引用|轉述的?)\s*$|"
                    r"\b(?i:(?:ask|asks|asking|until|unless|if|when|wait\s+for|for)\s+(?:the\s+)?)$")
PO_SOURCE = re.compile(r"(?:出處|來源|原話檔|\b(?i:source))\s*[:：=]\s*(\S+)")
PO_RECORD = re.compile(r"(?<![A-Za-z0-9])(?:DD|PO|OD|CH|ACT)-\d{1,4}\b")
PO_FILE = re.compile(r"[\w./\\:~-]+\.(?:md|txt|json|jsonl|log)\b")
NO_SOURCE = ("none", "無", "待補", "tbd", "todo", "-", "?", "unknown")


def po_sourced(text, bases):
    """True when the text names a source for a PO instruction: 出處 / 來源 / source: <value>, a decision-record id
    (DD- / PO- / OD- / CH- / ACT-n) or a file that exists (relative to one of bases, or absolute)."""
    hit = PO_SOURCE.search(text)
    if hit and hit.group(1).strip("`'\"「」()（）,，。").lower() not in NO_SOURCE \
            and not hit.group(1).startswith("<"):
        return True
    if PO_RECORD.search(text):
        return True
    for word in PO_FILE.findall(text):
        path = pathlib.Path(re.sub(r"(#L?\d+.*|:\d+)$", "", word))
        if any((path if path.is_absolute() else pathlib.Path(b) / path).is_file() for b in bases):
            return True
    return False


def po_unsourced(text, bases=()):
    """4.0.0 B8c: [(line number, snippet)] for lines that cite a PO instruction (PO 說 / PO 12-05： / per the PO ...)
    and give no source on that line or on a next line that starts with 出處 / 來源 / source. Asking the PO (由 / 請 /
    待 PO 決定, ask the PO) is not a citation. Text inside ``` fences is skipped."""
    bases = [pathlib.Path(b) for b in bases] or [pathlib.Path.cwd()]
    lines, out, fence = (text or "").splitlines(), [], False
    for n, line in enumerate(lines, 1):
        if line.lstrip().startswith("```"):
            fence = not fence
            continue
        if fence:
            continue
        cited = [m for m in PO_CITE.finditer(line) if not PO_ASK.search(line[max(0, m.start() - 12):m.start()])]
        if not cited:
            continue
        follow = lines[n] if n < len(lines) else ""
        if po_sourced(line, bases) or (re.match(r"\s*(?:[-*>]\s*)?(?:出處|來源|(?i:source))", follow)
                                       and po_sourced(follow, bases)):
            continue
        out.append((n, line.strip()[:80]))
    return out


def said_anything(path):
    """Is there any text in the file?"""
    try:
        return bool(pathlib.Path(path).read_text(encoding="utf-8-sig", errors="replace").strip())
    except OSError:
        return False


def po_warnings(path, where=None, bases=()):
    """`~ WARN PO_UNSOURCED` lines for one order or report file."""
    path = pathlib.Path(path)
    try:
        text = path.read_text(encoding="utf-8-sig", errors="replace")
    except OSError as error:
        return [f"~ WARN PO_UNSOURCED {where or path}: cannot read ({type(error).__name__})"]
    found = po_unsourced(text, list(bases) + [path.parent])
    return [f"~ WARN PO_UNSOURCED {where or path} line {n}: cites a PO instruction with no source (add 出處: <PO 原話檔 "
            f"or record line>; a relayed PO instruction is not an authorisation): {snippet}" for n, snippet in found]


def source_warnings(path, where=None):
    """`~ WARN PO_UNSOURCED` lines for the TRACES_TO field of an order: what it serves is a record with a number, a file, his own words in quotes,
    or NONE (6.1.0, KI-515)."""
    try:
        text = pathlib.Path(path).read_text(encoding="utf-8-sig", errors="replace")
    except OSError:
        return []  # po_warnings already names an unreadable file
    line = re.search(r"(?m)^[ \t]*TRACES_TO[ \t]*[:：=][ \t]*(.*)$", text)
    said = line[1].strip() if line else ""
    if not said or re.search(r"[A-Z]-\w*\d|「[^」]+」|『[^』]+』|“[^”]+”|\"[^\"]+\"", said) or re.match(r"(?i)NONE\b|N/A\b|無|—|<", said) or PO_FILE.search(said):
        return []
    return [f"~ WARN PO_UNSOURCED {where or path}: TRACES_TO names no decision number, file or words of his ({said[:80]}); write the DD- / PO- / B- "
            "number, or record it first (a relayed instruction is not an authorisation)"]


RESEARCH_LINE = re.compile(r"^[ \t]*(?:[-*][ \t]*)?RESEARCH[ \t]*[:：][ \t]*(.*)$", re.M)
BORROW_LINE = re.compile(r"^[ \t]*(?:[-*][ \t]*)?BORROWED(?:_FROM)?[ \t]*[:：][ \t]*(.*)$", re.M)
NOT_ASKED = re.compile(r"(?i)^(?:N/?A|ROUTINE|NONE|無|不適用)(?![A-Za-z])|^[<（(]")


def borrow_warning(path):
    """5.0.0 C3W (KI-155): `~ WARN BORROW_TABLE_MISSING` for a closing report that names a C0 survey in RESEARCH but
    has no 抄誰表 (`BORROWED:` with a table row under it, an answer on the line, or `BORROWED: NONE <reason>`); None
    when it has one or is not asked (no RESEARCH line, or RESEARCH: N/A / ROUTINE / NONE). ``` fences are skipped."""
    path = pathlib.Path(path)
    try:
        text = path.read_text(encoding="utf-8-sig", errors="replace")
    except OSError:
        return None  # po_warnings already names an unreadable file
    text = re.sub(r"(?ms)^[ \t]*```.*?^[ \t]*```[^\n]*$", "", text)
    research = RESEARCH_LINE.search(text)
    value = research.group(1).strip() if research else ""
    if not value or NOT_ASKED.match(value):
        return None
    borrowed = BORROW_LINE.search(text)
    if borrowed:
        rest = borrowed.group(1).strip()
        if rest and not re.match(r"(?i)NONE\s*$", rest) and not rest.startswith(("<", "（", "(", "抄誰表")):
            return None  # an answer on the line, or NONE with its reason
        if not rest:
            rows = [l for l in text[borrowed.end():].lstrip("\n").splitlines()[:12] if l.strip().startswith("|")]
            body = [r for r in rows[1:] if not re.fullmatch(r"\s*\|[\s:|-]*\|?\s*", r)]
            if any(re.sub(r"[|\s]", "", r) for r in body):
                return None
    return (f"~ WARN BORROW_TABLE_MISSING {path.as_posix()}: RESEARCH names a C0 survey ({value[:40]}) but the report "
            "has no 抄誰表: add `BORROWED:` with one row per part (whose work it takes and its licence; for a part "
            "written here, which candidates were looked at and why not), or `BORROWED: NONE <reason>`")


def log_po_warnings(records, log):
    """4.0.0 B8c: PO_UNSOURCED lines for the order files of the DISPATCH records (orders/<WO-ID>.md beside the log)."""
    warns, orders, seen = [], pathlib.Path(log).parent / "orders", set()
    for _, wo, _ in records:
        order = orders / f"{pathlib.Path(wo).name}.md"
        if order.is_file() and order.name not in seen:
            seen.add(order.name)
            warns += po_warnings(order, f"{wo} {order.name}", [pathlib.Path(log).parent]) + source_warnings(order, f"{wo} {order.name}")
    return warns


def lang_warnings(records, language, log):
    """4.0.0 (P-LANG): DISPATCH lines without lang=<language> and their order files without a LANG line."""
    warns, orders = [], pathlib.Path(log).parent / "orders"
    for n, wo, fields in records:
        where = f"{wo} line {n}"
        got = fields.get("lang")
        if not got:
            warns.append(f"~ WARN LANG_MISSING {where}: no lang= (write `lang={language}` on the DISPATCH line and "
                         f"`LANG: {language}` as the first line of the dispatch message)")
        elif got != language.lower():
            warns.append(f"~ WARN LANG_MISSING {where}: lang={got}, but the project language is {language}")
        order = orders / f"{pathlib.Path(wo).name}.md"
        if order.is_file():
            said = order_lang_warning(order, f"{wo} {order.name}")
            if said:
                warns.append(said)
    return warns


WORD = re.compile(r"[0-9a-z_]+|[\u3040-\u30ff\u3400-\u9fff\uf900-\ufaff]+")
CJK = re.compile(r"[\u3040-\u30ff\u3400-\u9fff\uf900-\ufaff]")
STOP = {"the", "a", "an", "and", "or", "of", "to", "in", "on", "for", "with", "is", "be", "by", "at", "it", "this"}


def tokens(text):
    """Lower-case words (2+ characters, a few stop words left out); a run of CJK characters gives its character pairs
    (a single character stays itself), since CJK has no spaces between words."""
    out = set()
    for w in WORD.findall(text.lower()):
        if CJK.match(w):
            out.update(w[i:i + 2] for i in range(len(w) - 1)) if len(w) > 1 else out.add(w)
        elif len(w) >= 2 and w not in STOP:
            out.add(w)
    return out


def jaccard(a, b):
    return len(a & b) / len(a | b) if a and b else 0.0


def next_steps(patterns):
    """(source, text) of every NEXT_STEP line in the files the globs match."""
    out = []
    for f in sorted({f for g in patterns for f in glob.glob(g, recursive=True) if os.path.isfile(f)}):
        for n, line in enumerate(pathlib.Path(f).read_text(encoding="utf-8-sig", errors="replace").splitlines(), 1):
            m = re.match(r"^\s*\**NEXT_STEP\**\s*[:：]\s*(.+)$", line)
            if m and m.group(1).strip().upper() not in ("NONE", "-"):
                out.append((f"{f}:{n}", m.group(1).strip()))
    return out


def commit_subjects(repos, since):
    git = shutil.which("git")
    if repos and not git:
        raise ValueError("--repo needs git on PATH")
    out = []
    for repo in repos:
        done = subprocess.run([git, "-C", repo, "log", "--all", f"--since={since}", "--format=%h %s"],
                              capture_output=True, encoding="utf-8", errors="replace")
        if done.returncode != 0:
            raise ValueError(f"--repo {repo}: {done.stderr.strip()[:200]}")
        for line in done.stdout.splitlines():
            sha, _, subject = line.partition(" ")
            out.append((f"{repo}@{sha}", subject))
    return out


def dup_warnings(task, candidates, threshold, near=3):
    """(lines at or above the threshold, the NEAR nearest below it). The number only sorts: how many letters two lines share does not say whether
    they are the same work, so both kinds are there to be read (6.1.0, KI-515)."""
    mine = tokens(task)
    scored = sorted(((jaccard(mine, tokens(text)), source, text) for source, text in candidates), reverse=True)
    rest = [row for row in scored if row[0] < threshold]
    return ([f"~ WARN DUP {score:.2f} {source}: {text[:120]}" for score, source, text in scored if score >= threshold],
            [f"~ NOTE DUP_NEAR {score:.2f} {source}: {text[:120]}" for score, source, text in rest[:near]])


def neighbour(name):
    """A tool module beside this one, loaded by path (the tools run under python -I)."""
    import importlib.util
    spec = importlib.util.spec_from_file_location("dw_" + name.strip("_"), pathlib.Path(__file__).with_name(name + ".py"))
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def project_says(log, config=None):
    """5.1.0: (rows of the project's own checks for a dispatch (KI-303), the open-issues note or None (KI-319))."""
    director = pathlib.Path(log).resolve().parent
    try:
        text = pathlib.Path(log).read_text(encoding="utf-8-sig")
    except (OSError, UnicodeError):
        text = ""
    try:  # a copy of this tool without _runtime.py beside it has no local checks to run
        rows = neighbour("_runtime").local_checks(
            "dispatch_check", {"repo": str(director.parent), "config": config, "path": str(log), "text": text}
        ) if pathlib.Path(__file__).with_name("_runtime.py").is_file() else []
    except Exception as error:  # noqa: BLE001 - said, never a stop: the check itself is not the dispatch
        rows = [("WARN", f"LOCAL_CHECK_BROKEN local checks not run ({type(error).__name__})")]
    try:
        said = [neighbour("tool_use").ledger_note(director, "dispatch", config),
                neighbour("request_ledger").note(director, "dispatch", config)]  # 6.0.0 (KI-342, KI-347)
        note = "\n".join(x for x in said if x) or None
    except Exception:  # noqa: BLE001 - a reminder that cannot be made never stops a dispatch
        note = None
    return rows, note


def blank_order(path):
    """[WARN ORDER_BLANK] when fewer than two lines are filled in besides the title and the LANG line, in any language (6.0.0 KI-384, 6.1.0
    KI-515). A <placeholder>, a name with nothing after it and a heading with nothing under it are no content. This is not a form check."""
    text = re.sub(r"<!--.*?-->|<[^<>\n]*>", "", pathlib.Path(path).read_text(encoding="utf-8-sig", errors="replace"), flags=re.S)
    filled, heading = 0, False
    for row in map(str.strip, text.splitlines()):
        if row.startswith("#"):
            heading = row.startswith("##")
        elif re.search(r"\w", row) and not re.match(r"```|LANG\s*[:：=]", row) and not re.search(r"[:：=][\W_]*$", row):
            filled, heading = filled + 1 + heading, False
    return [] if filled > 1 else [f"WARN ORDER_BLANK {pathlib.Path(path).name}: 除了標題幾乎沒有內容（填了 {filled} 行）；派出前先補，或確認這份就是工單"]


def about_order(path):
    """6.0.0: lines about one order file before it goes out: what the project has already (looked up and attached for new
    work), the user's stopped work, an order number another file has. Never raises; a lookup that cannot be made is named."""
    def attached():
        line = neighbour("have_it").attach(path)
        return [line] if line else []

    def pinned():
        line = neighbour("have_it").pin_base(path)
        return [line] if line else []
    out = []
    for what, look in (("內容是不是空的", lambda: blank_order(path)), ("基準", pinned), ("有沒有做過", attached),
                       ("停做的項目", lambda: neighbour("have_it").order_notes(path)), ("同號的工單", lambda: same_number(path)),
                       ("最像的同類", lambda: neighbour("have_it").siblings(path)), ("以前的結論", lambda: neighbour("have_it").order_lessons(path)),
                       ("引用的決定", lambda: neighbour("have_it").order_decisions(path)), ("這次做哪一步", lambda: order_steps(path))):
        try:
            out += look()
        except Exception as error:  # noqa: BLE001 - a reminder that cannot be made never stops a dispatch
            no_git = isinstance(error, FileNotFoundError) and shutil.which("git") is None
            out.append(f"~ NOTE NOT_CHECKED {what}：" + ("這台電腦沒有 git，這項沒查" if no_git else f"查的時候出錯（{type(error).__name__}）"))
    return out


def upgraded(director, major):
    """KI-457: ([(seconds, how it is known)] of when this project got DW MAJOR, the earliest first; empty: nobody wrote it down), and the
    first time one of its orders said DW MAJOR (it had it by then at the latest) or None."""
    known, here = [], pathlib.Path(__file__).resolve().parent
    for folder in dict.fromkeys((director / "tools", *([here] if director.parent in here.parents else []))):
        try:
            since = json.loads((folder / "INSTALL_MANIFEST.json").read_text(encoding="utf-8-sig")).get("since") or {}
            known += [(when.timestamp(), "安裝紀錄") for key, said in since.items() if key.isdigit() and int(key) >= major and (when := _moment(said))]
        except (OSError, ValueError, AttributeError):
            continue
    try:
        rows = (director / "UPGRADES.md").read_text(encoding="utf-8-sig", errors="replace")
    except OSError:
        rows = ""
    known += [(when.timestamp(), "升級紀錄 UPGRADES.md") for at, got in re.findall(r"(?m)^\|\s*(\d{4}-\d\d-\d\d \d\d:\d\d)\s*\|[^|\n]*\|\s*換版本\s*\|[^|\n]*\|\s*升到 (\d+)\.", rows)
              if int(got) >= major and (when := _moment(at))]
    first, orders = [], director / "orders"
    for other in orders.rglob("*.md") if orders.is_dir() else []:
        said = re.search(r"(?m)^[ \t>*|`-]*DW_RULES[ \t`*]*[:=：＝|][ \t`*v]*(\d+)\.", other.read_text(encoding="utf-8-sig", errors="replace"))
        first += [other.stat().st_mtime] if said and int(said[1]) >= major else []
    if first:  # the day the words came in, not the day the file was made: an old order can have got them later
        more = "|".join([f"[{major}-9]", "[1-9][0-9]"])
        first += [int(at) for at in _git(orders, "log", "--format=%ct", "-G", rf"^[^0-9]*DW_RULES[^0-9]*({more})\.", "--", ".").split()]
    return sorted(known), min(first, default=None)


def _git(folder, *args):
    """What git says, "" when it cannot."""
    try:
        done = subprocess.run(["git", "-C", str(folder), "-c", "core.quotePath=false", *args], capture_output=True, encoding="utf-8", errors="replace", timeout=30, stdin=subprocess.DEVNULL)
    except (OSError, subprocess.SubprocessError):
        return ""
    return done.stdout if done.returncode == 0 else ""


def born(path):
    """The seconds a file was made on this disk; None when the system does not say."""
    info = path.stat()
    if getattr(info, "st_birthtime", None) or os.name == "nt":
        return getattr(info, "st_birthtime", None) or info.st_ctime
    try:
        said = subprocess.run(["stat", "-c", "%W", str(path)], capture_output=True, text=True, timeout=10).stdout.strip()
    except (OSError, subprocess.SubprocessError):
        return None
    return int(said) if said.isdigit() and int(said) else None


def made_here(path):
    """born(), or None when that is only the day the folder was copied or unpacked: the file, or one made within ten minutes of it beside it, is
    newer on this disk than its last change."""
    made = born(path)
    if made is None:
        return None
    for other in [path, *(p for p in path.parent.glob("*.md") if p != path)]:
        at = born(other)
        if at is not None and abs(at - made) < 600 and at > other.stat().st_mtime + 2:
            return None
    return made


# The last five orders before the upgrade, not all of them: DW_RULES came with 4.0.0, so in a project older than that most orders cannot have it.
# Counted over all, a project that writes it today (5 of 44, but 4 of its last 5) would pass for one with a form of its own, and an order that
# really left it out would go. A project that never took the line up has none in its last five either.
HABIT = 5


def own_form(folder, path, when):
    """KI-457: "" or how many of the last HABIT orders from before WHEN had no DW_RULES line, when that is most of them: the project writes
    them in a form of its own. The last ones, because the line is younger than many projects. No older order: "", nothing says so.
    Nor is it its own form any more when most of the last HABIT orders before this one have the line: the project has taken the new pages up since.
    That looks at one direction only: orders that left it out after the upgrade never make it the project's form."""
    gate, dates = neighbour("gate_check"), {}
    for row in _git(folder, "log", "--format=@%at %ct", "--name-only", "--", ".").splitlines():
        if row.startswith("@"):
            at = min(map(int, row[1:].split()))
        elif row:
            name = row.rsplit("/", 1)[-1]
            dates[name] = min(at, dates.get(name, at))
    head = lambda name: re.match(r"[A-Za-z]*", name)[0].upper()  # noqa: E731 - an order, not a page that lies beside it
    age = lambda file: min(filter(None, (dates.get(file.name), file.stat().st_mtime, born(file))))  # noqa: E731
    rows, mine = [], age(path)
    for other in folder.rglob("*.md"):
        if other.name != path.name and head(other.name) == head(path.name):
            rows.append((age(other), other.name, gate.rules_version(other.read_text(encoding="utf-8-sig", errors="replace")) is None))
    if sum(not row[2] for row in sorted(row for row in rows if row[0] < mine)[-HABIT:]) * 2 > HABIT:
        return ""
    last = sorted(row for row in rows if row[0] < when)[-HABIT:]
    without = sum(row[2] for row in last)
    return f"升級前最近 {len(last)} 張工單有 {without} 張沒寫 DW_RULES，專案用的是自己的格式" if without * 2 > len(last) else ""


def told_once(path):
    """KI-457: has the Director been told about the project's own form with another order? With this one it is said again. Kept in .dw_state."""
    try:
        notices, name = neighbour("notices"), pathlib.Path(path).name
        state = notices.home(pathlib.Path(path).resolve().parent)
        if state is None:
            return False
        told = notices.read_json(state / "order_form_told.json").get("order")
        if not told:
            notices.write_json(state, "order_form_told.json", {"order": name})
        return bool(told) and told != name
    except Exception:  # noqa: BLE001 - what cannot be kept is said again
        return False


ERAS = {}


def order_era(path, text, major):
    """KI-457: ("old" | "new" | "own" | "", why) of an order that does not say which rules it is written for: was it there before the project got
    DW MAJOR? "own": it came later, in the form the project's orders had before. "" when the records do not settle it: that is said, never
    guessed. One sign that it is old outweighs the dates that are later: a date only says when this copy was written."""
    path = pathlib.Path(path).resolve()
    if path in ERAS:
        return ERAS[path]
    import datetime  # noqa: PLC0415
    day = lambda at: datetime.datetime.fromtimestamp(at).strftime("%Y-%m-%d %H:%M")  # noqa: E731

    def look():
        director = neighbour("_runtime").tool_home(path.parent) or (path.parent.parent if path.parent.name == "orders" else path.parent)
        known, first = upgraded(pathlib.Path(director).resolve(), major)
        if not known and first is None:
            return "", f"專案裡查不到什麼時候升到 {major}.0.0（沒有安裝紀錄、升級紀錄，也沒有 {major}.0.0 的工單）"
        when, how = min([*known[:1], *([(first, f"第一張 {major}.0.0 工單，最晚這時已經升級")] if first is not None else [])])
        seen = f"{how}：{day(when)}"

        def new(why):
            orders = pathlib.Path(director).resolve() / "orders"
            own = own_form(orders if orders in path.parents else path.parent, path, when)
            return ("own", f"{why}；{own}") if own else ("new", why)
        # the name anywhere in the repository: an order that was moved to another folder keeps it
        commits = [row.split() for row in _git(path.parent, "log", "--format=%at %ct %H", "--", f":(top,glob)**/{path.name}").splitlines()]
        dates, before = [min(int(a), int(c)) for a, c, _ in commits], next((row for row in commits if min(int(row[0]), int(row[1])) < when), None)
        if before:
            held = next((n for n in _git(path.parent, "ls-tree", "-r", "--name-only", "--full-tree", before[2]).splitlines() if n.rsplit("/", 1)[-1] == path.name), None)
            title = lambda said: next((row.strip() for row in said.splitlines() if row.startswith("# ")), "")  # noqa: E731
            was, now = title(_git(path.parent, "show", f"{before[2]}:{held}") if held else ""), title(text)
            if was and now and was != now and not shares_words(was, now):
                return new(f"升級前的同名工單是另一件事（{was[2:42]}），這份是升級後寫的（{seen}）")
        log = pathlib.Path(director) / "DIRECTOR_LOG.md"
        try:
            sent = {name.upper() for name in neighbour("gate_check").order_ids(text, path)}
            dates += [at.timestamp() for row in log.read_text(encoding="utf-8-sig", errors="replace").splitlines()
                      if (m := DISPATCH.match(row.rstrip())) and m[1].upper() in sent and (at := _moment(row.split("|", 1)[0]))]
        except OSError:
            pass
        made = made_here(path)
        dates += [path.stat().st_mtime, *([made] if made else [])]
        if min(dates) < when:
            return ("old", f"升級前就有（{seen}）") if known else ("", f"升級時間沒有紀錄，只知道{seen}；這份比它早，分不出是升級前還是升級後寫的")
        said = re.search(r"(?m)^[ \t>*|`-]*ISSUED_BY[^\n]*?(\d{4}-\d\d-\d\d)", text)
        if said and said[1] < day(when)[:10]:
            return "", f"檔案日期在升級之後（{seen}），工單自己寫的發單日 {said[1]} 在升級之前，兩邊對不上"
        if commits and _git(path.parent, "rev-parse", "--is-shallow-repository").strip() == "true":
            return "", "這份 git 紀錄不完整（shallow clone），看不到檔案第一次出現的時間"
        if commits or made or said and said[1] > day(when)[:10]:
            return new(f"這份是升級後才新增的（{seen}）")
        return "", f"git 裡沒有這份，檔案建立時間也看不出來（資料夾複製過，或這台電腦沒有記；{seen}）"
    try:
        ERAS[path] = look()
    except Exception as error:  # noqa: BLE001 - a lookup that breaks is said, the order is read as before
        ERAS[path] = "", f"查的時候出錯（{type(error).__name__}）"
    return ERAS[path]


def order_fields(path):
    """6.0.0 (KI-384): (lines, does it stop the dispatch) of gate_check.py --order on this file. An order in a project's own form, or for older
    rules, is told what is missing and goes: the Director reads it. KI-457: no DW_RULES line is no sign of an old order: one that came after
    the upgrade is held like any new one, except where the orders before it had no such line either (the project's own form wins), or when that
    line is all it lacks. How many parts are missing is one line of its own; dw.py shows it."""
    gate, whole = neighbour("gate_check"), pathlib.Path(path).read_text(encoding="utf-8-sig", errors="replace")
    done = subprocess.run([sys.executable, "-I", "-X", "utf8", str(pathlib.Path(__file__).with_name("gate_check.py")), "--order", str(path)],
                          capture_output=True, text=True, encoding="utf-8", errors="replace", stdin=subprocess.DEVNULL)
    code, lines = done.returncode, [line for line in (done.stdout + done.stderr).splitlines() if line.strip()]
    said, name, why, era = gate.rules_version(whole), pathlib.Path(path).name, "這份是舊版或專案自己的格式", ""
    new = (said or (0,)) >= gate.NEW_FORM
    if said is None:
        own = neighbour("_runtime").project_rule("order_form", pathlib.Path(path).resolve().parent)
        era, seen = ("old", f"專案登記了自己的工單格式（{own['source']}）") if own else order_era(path, whole, gate.NEW_FORM[0])
        why, new = seen if era == "old" else f"沒寫 DW_RULES，{seen}", era == "new"
        if era in ("new", "own"):
            version = ".".join(map(str, gate.NEW_FORM))
            extra = [f"DW_RULES: missing（寫 DW_RULES = {version}）"] + gate.thought_problems(f"DW_RULES = {version}\n{whole}")
            at = next((n for n, line in enumerate(lines) if line.startswith(("FAIL order", "OK   order"))), None)
            if at is None:
                lines += [f"FAIL order {path}"]
                at = len(lines) - 1
            lines[at:at + 1] = [lines[at].replace("OK  ", "FAIL", 1), *(f"  - {line}" for line in extra)]
            rest, code = code or len(extra) > 1, 1
            if not rest:
                why, new = f"只少 DW_RULES 這一行，補上 DW_RULES = {version} 就齊了", False
            elif era == "own" and not told_once(path):
                why += "。請總監做一次：在 director_work.json 的 project_rules 登記 order_form，或改用新範本（這句只說這一次）"
    lacks = f"少 {sum(line.startswith('  - ') for line in lines)} 項"
    if code and new:
        lines += [f"FAIL ORDER_FIELDS {name}: {lacks}（上面「- 」開頭的，一行一項），先補再派" + ("" if said else f"。{why}，照新工單查；真的是舊單，就補一行 DW_RULES = <當時的版本>；專案有自己的格式，就登記 order_form")]
    elif code:
        left = [line.strip().removeprefix("~").strip() for line in lines if not line.startswith(("GATE_CHECK:", "FAIL"))]
        most = len(left) if era == "own" else 8  # an order written today: every part is listed
        lines = [f"  ~ {line}" for line in left[:most]] + ([f"  ~ 還有 {len(left) - most} 行：gate_check.py --order"] if len(left) > most else [])
        lines += [f"~ NOTE {'ORDER_FIELDS' if said or era else 'NOT_CHECKED ORDER_FIELDS'} {name}: {lacks}。{why}：上面只列出來，不擋，總監自己看"]
    return [f"ORDER_FIELDS {name}:", *lines], bool(code) and new


def ready_now(home, orders):
    """6.1.0 (KI-559): what the project's plan says can start at the same time (completion.py start_now); [] without a plan or its depends_on column."""
    plan, log = neighbour("_runtime").registered("plan_file", home), pathlib.Path(home) / "DIRECTOR_LOG.md"
    if plan is None or not plan.is_file():
        return []
    sent = [name for _, name, _ in dispatch_records(log.read_text(encoding="utf-8-sig", errors="replace"))] if log.is_file() else []
    return neighbour("completion").start_now(plan, [re.split(r"[\\/]", str(name))[-1] for name in [*sent, *orders]])


def order_steps(path):
    """[WARN ...] once per order (KI-425): which step this one is for and where the handover goes are not written."""
    text = pathlib.Path(path).read_text(encoding="utf-8-sig", errors="replace")
    gate = neighbour("gate_check")
    said = gate.rules_version(text)
    if (said or (0,)) < gate.NEW_FORM and (said or neighbour("_runtime").project_rule("order_form", pathlib.Path(path).resolve().parent)
                                           or order_era(path, text, gate.NEW_FORM[0])[0] != "new"):
        return []
    left = [name for name, words in (("這次只做哪一步", "這次只做"), ("交接寫在哪", "交接寫在"))
            if not (m := re.search(rf"{words}[^:：\n]*[:：][ \t]*(.*)", text)) or gate.no_words(m.group(1))]
    return [f"WARN ORDER_STEP {pathlib.Path(path).name}: 沒寫{'、'.join(left)}；一個子代理只做一步，做完寫交接就結束，下一步開新的（只提醒）"] if left else []


DISPATCH_WORD = re.compile(r"^(?:[^|`]*\|[ \t]*)*DISPATCH[ \t]+[^\s<]")
ORDER_NO = re.compile(r"^(.*?)([A-Za-z]+-?[A-Za-z]*?)(\d+)([a-z]?)(?=[^0-9A-Za-z]|$)")


def same_number(path):
    """6.0.0 (KI-363): WARN when another order has this one's number, or git holds an order with another title under this
    file name (a finished order that would be lost), with the next free number."""
    path = pathlib.Path(path).resolve()
    first = lambda text: next((l.strip() for l in text.splitlines() if l.startswith("# ")), "")  # noqa: E731
    found = ORDER_NO.match(path.stem)
    if not found:
        return []
    out, prefix, number = [], found.group(2).lower(), (found.group(3), found.group(4))
    taken, others = [int(found.group(3))], []
    for other in path.parent.glob("*.md"):
        same = ORDER_NO.match(other.stem)
        if same and same.group(2).lower() == prefix:
            taken.append(int(same.group(3)))
            if other.name != path.name and (same.group(3), same.group(4)) == number and not FILE_TAIL.search(other.stem[same.end():]):
                others.append(other.name)
    free = f"{found.group(2)}{max(taken) + 1:0{len(found.group(3))}d}"
    if others and not FILE_TAIL.search(path.stem[found.end():]):  # a report of the order has its number too
        out.append(f"WARN ORDER_NUMBER_TAKEN {path.name}: 同號的工單已經有 {'、'.join(others[:3])}；新工作請改用 {free}")
    git = lambda *a: subprocess.run(["git", "-C", str(path.parent), *a], capture_output=True, timeout=20)  # noqa: E731
    old = git("show", f"HEAD:./{path.name}")
    if old.returncode == 0:
        before, now = first(old.stdout.decode("utf-8", "replace")), first(path.read_text(encoding="utf-8-sig", errors="replace"))
        done = git("log", "-1", "--format=%h", "--", path.name).stdout.decode().strip()
        if before and now and before != now:  # 6.1.0 (KI-515): both titles are shown; only a reader can say whether it is the same job
            tag = "NOTE ORDER_RETITLED" if shares_words(before, now) else "WARN ORDER_OVERWRITTEN"
            out.append(f"{tag} {path.name}: 已提交的同名工單標題是「{before[2:60]}」，現在是「{now[2:60]}」。是另一件事就先用 "
                       f"`git show {done}:./{path.name}` 救回，新工作改用 {free}；同一件事換說法就不用理")
    return out


FILE_TAIL = re.compile(r"(?i)[-_. ](?:(?:rev|r|v|revision)[-_ ]?\d+|report|review|amend(?:ment)?|patch)(?=$|[-_. ])")  # how DW names the files that belong to an order


def shares_words(one, two):
    """True when two titles have a two-character piece in common besides their number. It says nothing about what they mean."""
    def pieces(text):
        text = re.sub(r"[A-Za-z]+-?\d+[a-z]?|[\W\d_]", "", text.lower())
        return {text[n:n + 2] for n in range(len(text) - 1)}
    return bool(pieces(one) & pieces(two))


def spec_gate_failed(brief, folders=()):
    """3.0.0 (R6, C1): run tools/spec_gate.py on the brief; print its lines and return True when it does not pass.
    5.1.0 (KI-313): when the user switched the gate off (spec_gate.switched_off; folders: DIRECTOR folders to look in
    beside the brief's), print that one line instead."""
    import importlib.util
    spec = importlib.util.spec_from_file_location("dw_spec_gate", pathlib.Path(__file__).with_name("spec_gate.py"))
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    lines = []
    code = module.run(brief, out=lines.append)
    off = module.switched_off(brief, lines, folders) if code else None
    if off:
        print(off)
        return False
    if code:
        print("FAIL SPEC_GATE: the log has DISPATCH lines but the spec gate does not pass")
        for line in lines:
            print(line)
    return bool(code)


ACK_BY = re.compile(r"\bACK_BY\s*=\s*([^\s|]+)")
RESUMED = re.compile(r"^(?:[^|`]*\|[ \t]*)?RESUMED[ \t]+([^\s|`]+?)(?:\.md)?(?=[\s|]|$)")
ACKED = re.compile(r"^(?:[^|`]*\|[ \t]*)?(?:ACK|DONE)[ \t]+([^\s|`]+?)(?:\.md)?(?=[\s|]|$)")


PAUSED = re.compile(r"^PAUSE (on|off) by=.*?\bat=(\S+)(?: since=(\S+))?")
STOPS = "usage_stops.json"  # beside the other states: [[from, until], ...], written by usage_line.note_stop


def _moment(value):
    """An aware datetime of an ISO text, None when it is none; one without a zone is this computer's time."""
    import datetime  # noqa: PLC0415
    value = str(value or "").strip()
    try:
        return datetime.datetime.fromisoformat(value[:-1] + "+00:00" if value.endswith("Z") else value).astimezone()
    except ValueError:
        return None


def nothing_ran(text, now, state=None):
    """6.0.0 (KI-386): [(from, until)] in which nobody was to work: the project's pauses in its log, and the stops of the usage line
    kept in the state folder."""
    out, since = [], None
    for word, at, began in (m.groups() for m in map(PAUSED.match, text.splitlines()) if m):
        if word == "on":
            since = since or _moment(at)
        elif (since := since or _moment(began)) and _moment(at):
            out.append((since, _moment(at)))
        since = since if word == "on" else None
    out += [(since, now)] if since else []
    try:
        kept = json.loads((pathlib.Path(state) / STOPS).read_text(encoding="utf-8")) if state else []
        out += [(a, b) for a, b in ((_moment(x[0]), _moment(x[1])) for x in kept) if a and b]
    except (OSError, ValueError, TypeError, IndexError, KeyError):
        pass
    return sorted(out)


def later_by(stamp, sent, away, now):
    """The time STAMP moves to when the hours nothing ran after SENT do not count."""
    reached = sent
    for begun, ended in away:
        begun, ended = max(begun, reached), min(ended, now)
        if begun < stamp and ended > begun:
            stamp, reached = stamp + (ended - begun), ended
    return stamp


def overdue(text, now, state=None):
    """4.0.0 N2: [(order id, ACK_BY time)] of DISPATCH records whose `ACK_BY=<ISO>` is past `now` (aware datetime)
    with no later `ACK <WO>` or `DONE <WO>` line. A record without ACK_BY, or with a time that is not ISO, is skipped
    here (dispatch records written before 4.0.0 have none). 6.0.0 (KI-386): hours the project was paused or stopped at its usage line
    (state: its state folder) do not count; without a time in front of the record, those of the day before ACK_BY."""
    import datetime  # noqa: PLC0415
    away = nothing_ran(text, now, state)
    due, lines = [], text.splitlines()
    for n, line in enumerate(lines, 1):
        m = DISPATCH.match(line.rstrip())
        found = ACK_BY.search(m.group(2) or "") if m else None
        if not found:
            continue
        value = found.group(1).strip()
        value = value[:-1] + "+00:00" if value.endswith("Z") else value
        try:
            stamp = datetime.datetime.fromisoformat(value)
        except ValueError:
            continue
        stamp = stamp if stamp.tzinfo else stamp.replace(tzinfo=datetime.timezone.utc)
        stamp = later_by(stamp, _moment(line.split("|", 1)[0]) or stamp - datetime.timedelta(days=1), away, now) if away else stamp
        acked = any((hit := ACKED.match(later.strip())) and hit.group(1) == m.group(1) for later in lines[n:])
        if not acked and stamp < now:
            due.append((m.group(1), stamp))
    return due


def note_checked(order):
    """KI-405: keep that this order was looked at before it went out (.dw_state/orders_checked.json); rule_hints.py compares it with what was
    handed out. No project, or a record that cannot be written: nothing."""
    try:
        import datetime, importlib.util, json  # noqa: PLC0415,E401
        def load(name):
            spec = importlib.util.spec_from_file_location(f"dw_{name}_nc", pathlib.Path(__file__).with_name(name + ".py"))
            module = importlib.util.module_from_spec(spec)
            spec.loader.exec_module(module)
            return module
        state = load("notices").home(pathlib.Path(order).resolve().parent)
        text = pathlib.Path(order).read_text(encoding="utf-8", errors="replace")
        ids = re.findall(r"(?m)^[\s>*#-]*(?:WORK_ORDER_ID|WO)\W{0,4}\s*(WO-[\w.-]*\w)", text)[:1] or re.findall(r"^(WO-[A-Za-z0-9]+(?:-\d+)?)", pathlib.Path(order).stem)
        if state is None or not ids:
            return
        book = state / "orders_checked.json"
        try:
            known = json.loads(book.read_text(encoding="utf-8"))
        except (OSError, ValueError):
            known = {}
        known = known if isinstance(known, dict) else {}
        known.pop(ids[0], None)
        known[ids[0]] = datetime.datetime.now().astimezone().isoformat(timespec="seconds")
        load("_runtime").ready_state_dir(state)
        load("_common").write_json_atomic(book, dict(list(known.items())[-500:]))
    except Exception:  # noqa: BLE001 - a record that cannot be kept never stops the check
        pass


def sibling_state(log):
    """The state folder of the project whose dispatch log this is; None when it cannot be told."""
    import importlib.util  # noqa: PLC0415
    try:
        spec = importlib.util.spec_from_file_location("dw_tool_use_dc", pathlib.Path(__file__).with_name("tool_use.py"))
        module = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(module)
        return module.state_folder(pathlib.Path(log).resolve().parent).parent
    except Exception:  # noqa: BLE001 - then the hours of a usage stop count, as before
        return None


def silent(text, most=3):
    """6.0.0 (KI-477): [(order, times, first record)] that went out MOST times in a row without an answer (`ACK`, `DONE` or `RESUMED <WO>`): find
    out why before it goes out again. A new version of the order counts on only when its record asks for an answer (ACK_BY): in a log where nobody
    writes one, the missing answer says nothing. After Gas City cmd/gc/claim_stall_guard.go @ 6f13e552 (MIT, Copyright (c) 2026 Gas City
    Contributors): the same thing taken up again and again without a step forward; the program is our own."""
    going = {}
    for line in text.splitlines():
        sent, heard = DISPATCH.match(line.rstrip()), ACKED.match(line.strip()) or RESUMED.match(line.strip())
        if heard:
            going.pop(heard[1].upper(), None)
        elif sent:
            sha = re.search(r"sha=([0-9a-fA-F]{64})", line)[1].lower()
            name, times, first, last = going.get(sent[1].upper(), (sent[1], 0, line, sha))
            if sha != last and not ACK_BY.search(sent[2] or ""):
                times, first = 0, line
            going[sent[1].upper()] = name, times + 1, first, sha
    return [(name, times, first) for name, times, first, _ in going.values() if times >= most]


def silent_lines(text, log, orders=()):
    """The reminders of silent(), of ORDERS only when there are any, without those the Director has explained."""
    rows = silent(text)
    if not rows:
        return []
    try:
        names = {n.upper() for path in orders for n in neighbour("gate_check").order_ids(pathlib.Path(path).read_text(encoding="utf-8-sig", errors="replace"), path)}
        ledger, said = neighbour("request_ledger"), text
        for paper in ("REQUESTS.md", "DECISION_REGISTER.md"):
            file = pathlib.Path(log).resolve().parent / paper
            said += "\n" + file.read_text(encoding="utf-8-sig", errors="replace") if file.is_file() else ""
        told, out = ledger.looked_keys(said), []
        for name, times, first in rows:
            key = ledger.mark_of("silent", name, first)
            if key not in told and (not orders or name.upper() in names):
                out.append(f"WARN DISPATCH_SILENT k{key} {name} 連派 {times} 次都沒有回應：先查原因（對方還在不在、路徑、權限、額度），查到再派。"
                           f"其實有回應就補一行「ACK {name}」；不用查的寫「看過 k{key} 一句原因」（只提醒，不擋）")
        return out
    except Exception as error:  # noqa: BLE001 - said without looking whether it was explained
        return [f"WARN DISPATCH_SILENT {name} 連派 {times} 次都沒有回應：先查原因，查到再派（有沒有解釋過沒查成：{type(error).__name__}）" for name, times, _ in rows]


def overdue_main(a):
    """--overdue: list overdue records; last line ACK_CHECK: OK|OVERDUE n. Exit 0, 1 when any is overdue."""
    import datetime  # noqa: PLC0415
    try:
        text = pathlib.Path(a.log).read_text(encoding="utf-8-sig")
        if a.now:
            value = a.now[:-1] + "+00:00" if a.now.endswith("Z") else a.now
            now = datetime.datetime.fromisoformat(value)
            now = now if now.tzinfo else now.replace(tzinfo=datetime.timezone.utc)
        else:
            now = datetime.datetime.now(datetime.timezone.utc)
    except (OSError, ValueError, TypeError) as error:
        print(f"FAIL input: {type(error).__name__}: {error}")
        return 2
    due = overdue(text, now, sibling_state(a.log))
    for wo, stamp in due:
        print(f"OVERDUE {wo} ack_by={stamp.isoformat(timespec='minutes')} (no ACK / DONE line)")
    print("".join(f"{line}\n" for line in silent_lines(text, a.log)), end="")
    asked = sum(1 for line in text.splitlines() if DISPATCH.match(line.rstrip()) and ACK_BY.search(line))
    print(f"ACK_CHECK: {'OVERDUE ' + str(len(due)) if due else 'OK' if asked else 'NOT_CHECKED'} records_with_ack_by={asked}"
          + ("" if asked else ": 沒有一筆派工寫 ACK_BY，不知道有沒有人回應（gate_check.py --hash 印的派工行會帶）"))  # 6.0.0 (KI-411)
    return 1 if due else 0


# 5.0.0 (KI-156): an order that changes a file holding blocking rules carries a no-false-block section: the purpose,
# at least 3 calls or texts that must still pass, and why a reminder is not enough; or `誤擋: N/A <reason>`.
# 6.1.0 (KI-515): dw.py done also runs the must-pass examples of every rule and those of the section (rules_purpose_check.py).
BLOCK_RULE_FILE = re.compile(r"(?:^|[/\\])(?:hook_guard\.py|guard_rules\.json|stop_gate\.py|safety_gate\.py|"
                             r"delete_guard\.py|dispatch_check\.py|_runtime\.py)$", re.I)
FB_HEADING = re.compile(r"^#{1,6}[ \t].*(?:不誤擋|no false block)", re.I | re.M)
FB_NA = re.compile(r"^[ \t]*(?:[-*][ \t]+)?(?:誤擋|false[ _-]?block)[ \t]*[:：=][ \t]*N/?A\b[ \t—–:：-]*\S", re.I | re.M)
FB_PURPOSE = re.compile(r"^[ \t]*(?:[-*][ \t]+)?(?:目的|purpose)[ \t]*[:：][ \t]*\S", re.I | re.M)
FB_WHY = re.compile(r"^[ \t]*(?:[-*][ \t]+)?(?:為什麼|why)", re.I | re.M)
FB_ITEM = re.compile(r"^[ \t]*(?:\d+[.)、]|[-*])[ \t]+\S", re.M)
BLOCK_RULES = [
    {"id": "FB_MISSING", "purpose": "an order that changes a blocking rule says what the rule is for and what it must "
     "still let through", "why_not_remind": "a block that nobody wrote counter-examples for is how normal work got "
     "stopped; the order is cheap to fix before dispatch", "negatives": [
         "SCOPE:\n- docs/README.md\n", "SCOPE:\n- tools/**\n",
         "SCOPE:\n- tools/hook_guard.py\n誤擋: N/A 只改說明文字，不動判斷\n",
         "SCOPE:\n- tools/guard_rules.json\n## 不誤擋\n- 目的：不讀金鑰\n1. grep -rn credentials.json docs\n"
         "2. env | cut -d= -f1\n3. cat .env.example\n- 為什麼提醒不夠：讀了就進紀錄\n"]},
]


def scope_paths(text):
    """The items of the order's SCOPE: and REQUIRED_CHANGES: lists."""
    out, lines = [], text.splitlines()
    for key in ("SCOPE", "REQUIRED_CHANGES"):
        for n, line in enumerate(lines):
            if re.fullmatch(rf"\s*{key}\s*[:：]\s*", line):
                for item in lines[n + 1:]:
                    m = re.match(r"\s*-\s+(.*)", item)
                    if not m:
                        break
                    out.append(re.split(r"\s+#", m.group(1))[0].strip().strip("`'\""))
    return out


def block_rule_files(text):
    """The files holding blocking rules that an order names in SCOPE / REQUIRED_CHANGES (a glob such as tools/** does not count)."""
    return [p for p in scope_paths(text) if BLOCK_RULE_FILE.search(p)]


def fb_missing(text):
    """5.0.0 (KI-156): why the order lacks its no-false-block section, or None. Only a blocking-rule file named in
    SCOPE / REQUIRED_CHANGES counts (a glob such as tools/** does not)."""
    named = block_rule_files(text)
    if not named or FB_NA.search(text):
        return None
    head = FB_HEADING.search(text)
    if not head:
        return (f"it changes {', '.join(named)} and has no 不誤擋 / No false block section (purpose, 3 or more calls "
                "that must still pass, why a reminder is not enough) and no `誤擋: N/A <reason>` line")
    nxt = re.search(r"^#{1,6}[ \t]", text[head.end():], re.M)
    body = text[head.end():head.end() + nxt.start()] if nxt else text[head.end():]
    items = len(FB_ITEM.findall(body)) - len(FB_PURPOSE.findall(body)) - len(FB_WHY.findall(body))
    lacks = ([] if FB_PURPOSE.search(body) else ["a purpose line (目的：...)"]) + (
        [] if items >= 3 else ["3 or more items that must pass"])
    return f"its 不誤擋 section lacks {' and '.join(lacks)}" if lacks else None


def false_block_probe(rule_id, negative):
    """True when the check RULE_ID would stop NEGATIVE (an order text)."""
    if rule_id == "FB_MISSING":
        return fb_missing(negative) is not None
    raise KeyError(rule_id)


def review_request_warnings(paths, strict=False):
    """5.0.0 (KI-172): (`~ WARN REVIEW_REQUEST` lines for a score or a verdict value, by pack_check.py's table; notes). 6.1.0 (KI-515): what the
    other words tell the reviewer is read, not guessed: the text is quoted, and with --strict it counts until the Director read it."""
    import importlib.util
    spec = importlib.util.spec_from_file_location("dw_pack_check", pathlib.Path(__file__).with_name("pack_check.py"))
    pack_check = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(pack_check)
    out, notes = [], []
    for path in paths:
        try:
            text = pathlib.Path(path).read_text(encoding="utf-8-sig")
        except (OSError, UnicodeError) as error:
            out.append(f"~ WARN REVIEW_REQUEST {path} cannot be read ({type(error).__name__})")
            continue
        out += [f"~ WARN REVIEW_REQUEST {path} line {n} holds {kind}; a reviewer must not be told the answer"
                for n, kind in pack_check.conclusion_kinds(text)]
        asks = ("有哪一句先說了答案，或叫他不要標、最多算小問題？", "有就拿掉再送", "只是說明看什麼就照送")
        if strict and text.strip():
            line = f"~ WARN REVIEW_REQUEST {path}: 審查的人會讀到「{' '.join(text.split())}」。{asks[0]}{asks[1]}"
            left, said = read_by_director("review_pack", pathlib.Path(path).resolve().parent, [line], text)
            out, notes = out + left, notes + said
        elif text.strip():
            notes.append(f"~ NOTE REVIEW_REQUEST {path} " + neighbour("_runtime").sibling_ask("審查的人會讀到：", text, *asks))
    return out, notes


def counts(line):
    """6.0.0: whether --strict fails on this warning: not for the three that are new in 6.0.0 and only ask the Director to look."""
    return re.search(r"\bWARN (?:HAVE_IT_MISSING|STOPPED_WORK|ORDER_BLANK)\b", line) is None


def read_by_director(name, folder, lines, bind=""):
    """6.0.0 (KI-404): (lines that still count, notes): the Director read them and kept one line why (_runtime.py director_read)."""
    left, said = neighbour("_runtime").director_read(name, folder, lines, None, bind)
    return left, [f"~ {line}" for line in said]


SAME_WORK = re.compile(r"\bWARN (?:DUP|ORDER_NUMBER_TAKEN|ORDER_OVERWRITTEN|BORROW_TABLE_MISSING)\b")


def main(argv=None):
    if hasattr(sys.stdout, "reconfigure"):
        sys.stdout.reconfigure(encoding="utf-8", errors="replace")
    ap = argparse.ArgumentParser(description="Check dispatch records: effort per difficulty class (warn only).",
                                 formatter_class=argparse.RawDescriptionHelpFormatter, epilog=__doc__)
    ap.add_argument("--log", metavar="FILE", help="DIRECTOR_LOG.md with the DISPATCH lines")
    ap.add_argument("--table", metavar="FILE", help='JSON {"class": ["level", ...]} replacing the default table')
    ap.add_argument("--dup", metavar="TEXT", help="the new task's title and scope: warn on similar open work")
    ap.add_argument("--resume", action="append", default=[], metavar="GLOB", help="RESUME_STATE files (repeatable)")
    ap.add_argument("--repo", action="append", default=[], metavar="DIR", help="repository whose recent commits count")
    ap.add_argument("--since", default="14 days ago", help="commit window for --repo (git log --since; default 14 days ago)")
    ap.add_argument("--threshold", type=float, default=0.5, help="Jaccard score that warns (default 0.5)")
    ap.add_argument("--strict", action="store_true", help="exit 1 when there is a warning")
    ap.add_argument("--config", metavar="director_work.json", help="4.0.0: the project's `language` block for the "
                    "LANG_MISSING check (default: the director_work.json found from --log)")
    ap.add_argument("--order", nargs="+", default=[], metavar="FILE", help="4.0.0: order files that must have a "
                    "`LANG = <tag>` line")
    ap.add_argument("--brief", metavar="BRIEF.md", help="3.0.0: the brief the spec gate checks (default: BRIEF.md "
                    "beside --log)")
    ap.add_argument("--overdue", action="store_true", help="4.0.0: list DISPATCH records past ACK_BY with no ACK / "
                    "DONE line (needs --log)")
    ap.add_argument("--now", help="--overdue: ISO time instead of the clock (tests)")
    ap.add_argument("--report", nargs="+", default=[], metavar="FILE", help="4.0.0 B8c: closing reports checked for "
                    "PO instructions cited with no source")
    ap.add_argument("--review-request", nargs="+", default=[], metavar="FILE", help="5.0.0: dispatch / review-request "
                    "messages scanned for conclusion words (hint only)")
    a = ap.parse_args(argv)
    if a.overdue:  # 4.0.0 N2: its own mode; the effort and spec gate checks do not run
        if not a.log:
            print("FAIL input: --overdue needs --log")
            return 2
        return overdue_main(a)
    if not a.log and a.dup is None and not a.order and not a.report and not a.review_request:
        print("FAIL input: give --log (effort check), --dup (duplicate check), --order (LANG line) and/or --report "
              "(PO source)")
        return 2
    warned = failed = False
    if a.log:
        try:
            own = None if a.table else adapter_table()  # 3.0.0 B11
            table = load_table(a.table or own)
            text = pathlib.Path(a.log).read_text(encoding="utf-8-sig")
        except (OSError, ValueError) as error:
            print(f"FAIL input: {type(error).__name__}: {error}")
            return 2
        if not text.strip():  # 3.0.0 (G2): an empty log gives no result, never OK records=0
            print(f"FAIL input: {a.log} is empty; there is no record to check")
            return 2
        if own:
            print(f"~ TABLE {own.as_posix()} (the variant's own effort table; --table replaces it)")
        records = dispatch_records(text)
        warns = effort_warnings(records, table)
        written = [n for n, line in enumerate(text.splitlines(), 1) if DISPATCH_WORD.match(line)]
        if written and not records:  # 6.0.0 (KI-348): nothing read out of a log that has them is no clean result
            warns.append(f"WARN DISPATCH_NONE_READ {len(written)} line(s) start with DISPATCH (first: line {written[0]}) and "
                         "none could be read, so nothing was checked: write `DISPATCH <order> rev=<n> sha=<64 hex> ...`")
        try:
            language = project_language(a.config, a.log)
        except Exception as error:  # noqa: BLE001 - the language check never blocks the effort check
            language = None
            print(f"~ NOTE language not read ({type(error).__name__}); LANG_MISSING not checked")
        if language:  # 4.0.0 (P-LANG)
            warns += lang_warnings(records, language, a.log)
        warns += log_po_warnings(records, a.log)  # 4.0.0 B8c
        warns += silent_lines(text, a.log, [path for path in a.order if pathlib.Path(path).is_file()])  # 6.0.0 (KI-477)
        own, note = project_says(a.log, a.config)  # 5.1.0 (KI-303, KI-319)
        warns += [f"WARN LOCAL_CHECK {text}" for level, text in own if level != "BLOCK"]
        stops = [text for level, text in own if level == "BLOCK"]
        for w in warns:
            print(w)
        for text in stops:
            print(f"FAIL LOCAL_CHECK {text}")
        if note:  # about the project, not about these records: no warning of theirs, --strict stays as it was
            print(note)
        spec_failed = bool(records) and spec_gate_failed(
            a.brief or pathlib.Path(a.log).parent / "BRIEF.md", [pathlib.Path(a.log).parent])
        state = "FAIL" if spec_failed or stops else "WARN" if warns else "OK"
        print(f"DISPATCH_CHECK: {state} records={len(records)} warnings={len(warns)}")
        if spec_failed or stops:  # 3.0.0 (R6): a hard line, exit 1 with or without --strict
            return 1
        warned = any(counts(w) for w in warns)
    if a.order:  # 6.0.0 (KI-363): an order nobody can read is not dispatched; exit 1 with or without --strict
        absent = [path for path in a.order if not pathlib.Path(path).is_file()]
        try:  # a project whose records were made after the install gets its empty tables now
            homes = {neighbour("_runtime").tool_home(pathlib.Path(path).resolve().parent, a.config) for path in a.order if path not in absent}
            print("".join(f"{line}\n" for home in homes if home for line in neighbour("install").first_papers(home)), end="")
        except Exception as error:  # noqa: BLE001 - never stops a dispatch
            print(f"~ NOTE NOT_CHECKED 專案紀錄的空表（{type(error).__name__}）")
            homes = set()
        for home in filter(None, homes):
            try:
                print("".join(f"{line}\n" for line in ready_now(home, a.order)), end="")
            except Exception as error:  # noqa: BLE001 - never stops a dispatch
                print(f"~ NOTE NOT_CHECKED 計畫裡能同時開工的（{type(error).__name__}）")
        for path in absent:
            print(f"FAIL ORDER_MISSING {path}: 沒有這個工單檔，先不要派出；把檔案寫好、確認打得開，再跑一次")
            failed = True
        for path in a.order:  # 6.0.0 (KI-340, KI-341, KI-363)
            about = [] if path in absent else about_order(path)
            same = [line for line in about if SAME_WORK.search(line)]
            left, said = read_by_director("same_work", pathlib.Path(path).resolve().parent, same) if same else ([], [])
            for line in [line for line in about if line not in same or line in left] + said:
                print(line)
                warned = warned or ("WARN " in line and counts(line) and line not in said)
            if path not in absent:  # KI-384: one command looks at all of it
                said, stops = order_fields(path)
                print("\n".join(said))
                failed = failed or stops
                note_checked(path)
    if a.order:  # 4.0.0 (P-LANG): order files given by hand
        said = [w for w in (order_lang_warning(path) for path in a.order) if w]
        for w in said:
            print(w)
        print(f"ORDER_LANG: {'WARN' if said else 'OK'} orders={len(a.order)} warnings={len(said)}")
        warned = warned or bool(said)
        for path in a.order:  # 5.0.0 (KI-156): a hard line, exit 1 with or without --strict
            try:
                whole = pathlib.Path(path).read_text(encoding="utf-8-sig")
                why = fb_missing(whole)
            except (OSError, UnicodeError):
                why = None  # order_lang_warning already names an unreadable order
            if why:
                left, said = read_by_director("order_examples", pathlib.Path(path).resolve().parent, [f"FB_MISSING {pathlib.Path(path).name}: {why}"], whole)
                print("\n".join(([f"FAIL FB_MISSING {pathlib.Path(path).as_posix()}: {why}"] if left else []) + said))
                failed = failed or bool(left)
    files = list(a.order) + list(a.report)
    if files:  # 4.0.0 B8c: a PO instruction an order or a report relays needs its source
        po_said = [w for path in files for w in po_warnings(path, None, [pathlib.Path.cwd()])] + [w for path in a.order for w in source_warnings(path)]
        for w in po_said:
            print(w)
        empty = [path for path in files if not said_anything(path)]
        if len(empty) == len(files):
            print(f"PO_SOURCE: NOT_CHECKED files={len(files)}: nothing is written in them")
        else:
            print(f"PO_SOURCE: {'WARN' if po_said else 'OK'} files={len(files)} warnings={len(po_said)}")
        warned = warned or bool(po_said)
    if a.report:  # 5.0.0 C3W (KI-155): the delivery names whose work it borrows; a warning, never a block
        borrow = []
        for path in a.report:
            line = borrow_warning(path)
            left, said = read_by_director("same_work", pathlib.Path(path).resolve().parent, [line], pathlib.Path(path).read_text(encoding="utf-8-sig", errors="replace")) if line else ([], [])
            borrow += left
            print("\n".join(left + said)) if line else None
        print(f"BORROW_TABLE: {'WARN' if borrow else 'OK'} reports={len(a.report)} warnings={len(borrow)}")
        warned = warned or bool(borrow)
    if a.review_request:  # 5.0.0 (KI-172): hint only
        hints, said = review_request_warnings(a.review_request, a.strict)
        for w in hints + said:
            print(w)
        print(f"REVIEW_REQUEST: {'WARN' if hints else 'OK'} files={len(a.review_request)} warnings={len(hints)}")
        warned = warned or bool(hints)
    if a.dup is not None:
        try:
            pool = next_steps(a.resume) + commit_subjects(a.repo, a.since)
        except (OSError, ValueError) as error:
            print(f"FAIL input: {error}")
            return 2
        if not a.resume and not a.repo:
            print("~ WARN nothing compared: give --resume and/or --repo")
        dups, near = dup_warnings(a.dup, pool, a.threshold)
        print("\n".join([*near, "    分數只看字像不像，只用來排序；是不是同一件事，讀過再說"])) if near else None
        if dups:
            home = pathlib.Path(a.repo[0]) if a.repo else pathlib.Path(pool[0][0].rsplit(":", 1)[0]).resolve().parent
            dups, said = read_by_director("same_work", home, dups, a.dup)
            print("\n".join(dups + said))
        print(f"DUP_CHECK: {'WARN' if dups else 'OK' if pool else 'NOT_CHECKED'} compared={len(pool)} matches={len(dups)} threshold={a.threshold:g}")
        warned = warned or bool(dups)
    if a.order:  # 6.0.0 (KI-384): the name of this check made people think the order itself had been read
        print("ORDER_LOOKED_AT: 檔案在不在、同號或蓋掉別的工單、有沒有查過現成的、停做的項目、最像的同類、以前的結論、引用的決定、欄位和驗收內容、LANG 行、轉述的話和 TRACES_TO 有沒有出處、改防護時的誤擋說明")
        print("ORDER_NOT_LOOKED_AT: 寫的內容好不好、對不對：總監自己讀")
    return 1 if failed or (warned and a.strict) else 0


if __name__ == "__main__":
    sys.exit(main())

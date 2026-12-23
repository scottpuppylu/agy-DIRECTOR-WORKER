"""先找現成 (reuse first): check the C0 survey of a work order before round 1, for DW and for any project that uses it.

5.0.0 S8: split out of gate_check.py (`--order` still runs it, through this module). Only reads, except `add-header`.

  python tools/prior_art_check.py check ORDER.md [...] [--strict]
      OK / FAIL per order, one line per problem, `~` lines are notes; exit 1 when one fails.
      RESEARCH_CLASS = NEEDS_RESEARCH (also when the line is missing) needs its C0 survey: a `## C0` section, or
      `PRIOR_ART = <file>` (templates/PRIOR_ART.md), with at least 3 candidates (NO_PRIOR_ART, PRIOR_ART_TOO_THIN) and
      at least one outside the project: a candidate whose 連結 is an http(s) address (C0_NO_EXTERNAL, KI-155). A
      candidate counts whatever it is: research, a product, a project, a package, an official sample, an asset; one
      looked at and not used counts too (its reason in 理由). 授權 is needed only for a candidate that is taken
      (直接採用 / 推薦). The two legal outs: `C0: NONE_FOUND` with the search log (搜尋工具: two or more, 關鍵字:,
      最接近:), and `C0: N/A <reason>` for an order that only verifies. A ROUTINE order needs no C0; a C0 it does have
      gets the outside-source check as a warning only (B3 ruling 10). The 4.0.0 grace: an order without
      `DW_RULES = 4.0.0` (or later) only gets warnings, until the Director writes a `DW4_GRACE_END` line in
      DIRECTOR_LOG.md (the order's folder or one of the two above it). Then the order fails with DW_RULES_MISSING and
      the rest of C0 is held too (KI-129); the agent runs `add-header`, the user does nothing.
  python tools/prior_art_check.py add-header ORDER.md [...]
      Writes `DW_RULES = <this DW's VERSION>` into the order (replacing an older value) and `RESEARCH_CLASS =
      NEEDS_RESEARCH` when the line is missing (the value a missing line is read as), then says what to run next.
  python tools/prior_art_check.py lookup FILE [--json]
      KI-145, opt-in, the only command that uses the network: for each C0 candidate whose 連結 is a github.com
      project, reads stars, license and the OpenSSF Scorecard score from the public deps.dev API (no key, read only)
      and prints them, to fill 星數或使用量 and 授權. Nothing is checked or written; a lookup that fails says so.

Module use (gate_check.py): survey(), rules_header_problems(), grace_over() and the helpers below.
"""
import argparse
import json
import pathlib
import re
import sys
import urllib.parse
import urllib.request

HERE = pathlib.Path(__file__).resolve().parent
VOCAB = json.loads((HERE / "vocabulary.json").read_text(encoding="utf-8"))
RESEARCH_CLASSES = tuple(VOCAB["research_classes"])
PRIOR_ART_FIELDS = tuple(VOCAB["prior_art_fields"])
PRIOR_ART_VERDICTS = tuple(VOCAB["prior_art_verdicts"])
PRIOR_ART_ADOPTED = PRIOR_ART_VERDICTS[:2]  # 直接採用 / 推薦: a candidate is taken, nothing is built from zero
PRIOR_ART_MIN = 3  # candidates a C0 lists at least (gate_check.py keeps its own copy, which --order uses)
RULES_FROM = (4, 0, 0)  # an order with DW_RULES at or above this is held to the C0 rule; an older one only warned
RESEARCH_TRIGGERS = [(word, re.compile(rf"(?<![\w-]){re.escape(word)}(?![\w-])", re.I) if word.isascii()
                      else re.compile(re.escape(word))) for word in VOCAB["research_triggers"]]
C0_HEAD = re.compile(r"^(#{2,3})[ \t]*C0(?![\w-]).*$", re.M)
C0_MARK = re.compile(r"^[ \t]*(?:[-*][ \t]*)?C0[ \t]*[:：=][ \t]*(NONE_FOUND|N/A)\b[ \t]*(.*)$", re.M)
GRACE_END = re.compile(r"^[ \t]*(?:[-*][ \t]*)?(?:\d{4}-\d{2}-\d{2}[^|\n]*\|[ \t]*)?DW4_GRACE_END\b", re.M)
EXTERNAL = re.compile(r"https?://(?!(?:localhost|127\.0\.0\.1|\[::1\])(?:[:/]|$))[^\s|)>`]+", re.I)
GITHUB = re.compile(r"https?://(?:www\.)?github\.com/([\w.-]+)/([\w.-]+?)(?:\.git)?(?=[/#?\s|)>`]|$)", re.I)
PLACEHOLDER = re.compile(r"<[^<>@\n]+>")  # <name@host> is an address, not a placeholder
CODE = re.compile(r"`[^`\n]*`")  # <...> inside a code span is format text, not a placeholder
FENCE = re.compile(r"^[ \t]*```.*?^[ \t]*```[^\n]*$", re.M | re.S)  # a fenced block: examples, not the order
LEGACY = " (order without DW_RULES = 4.0.0: a warning only; --strict blocks)"
ADD_HEADER = "python tools/prior_art_check.py add-header {order}"
# the search log a `C0: NONE_FOUND` needs (WO-410-06): two search tools or more, the keywords, the closest items seen
SEARCH_LOG = (("搜尋工具", re.compile(r"^[ \t]*(?:[-*][ \t]*)?(?:搜尋工具|SEARCH_TOOLS)[ \t]*[:：=][ \t]*(.*)$", re.M | re.I)),
              ("關鍵字", re.compile(r"^[ \t]*(?:[-*][ \t]*)?(?:關鍵字|KEYWORDS)[ \t]*[:：=][ \t]*(.*)$", re.M | re.I)),
              ("最接近", re.compile(r"^[ \t]*(?:[-*][ \t]*)?(?:最接近|CLOSEST)[ \t]*[:：=][ \t]*(.*)$", re.M | re.I)))


def blank(value):
    return value.strip() in ("", "...", "…")


def unfilled(value):
    return blank(value) or PLACEHOLDER.search(CODE.sub("", value)) is not None


def split_cells(line):
    r"""The cells of a table row: `|` splits, except inside a backtick code span or escaped as `\|` (which becomes `|`).
    The same rule as gate_check.split_cells; kept here so this tool runs on its own in a user's project."""
    cells, cell, fence, i = [], [], 0, 0
    line = line.strip()
    if line.startswith("|"):
        line = line[1:]
    if line.endswith("|") and not line.endswith("\\|"):
        line = line[:-1]
    while i < len(line):
        ch = line[i]
        if ch == "`":
            run = len(line[i:]) - len(line[i:].lstrip("`"))
            fence = 0 if fence == run else (run if fence == 0 else fence)
            cell.append("`" * run)
            i += run
            continue
        if ch == "\\" and i + 1 < len(line) and line[i + 1] == "|":
            cell.append("|")
            i += 2
            continue
        if ch == "|" and not fence:
            cells.append("".join(cell).strip())
            cell = []
        else:
            cell.append(ch)
        i += 1
    cells.append("".join(cell).strip())
    return cells


def header_value(text, key):
    """The value of a `KEY = value` header line without its ` #` comment, or None when the line is missing."""
    m = re.search(rf"^[ \t]*{re.escape(key)}[ \t]*=[ \t]*(.*)$", text, re.M)
    return re.split(r"\s+#", m.group(1))[0].strip() if m else None


def rules_version(text):
    """DW_RULES = <major.minor[.patch]> as a tuple, or None when the order has no such line (written before 4.0.0)."""
    line = re.search(r"^[ \t>*|`-]*DW_RULES[ \t`*]*[:=：＝|]([^\r\n]*)", text, re.M)  # 6.0.0 (KI-411): also `- DW_RULES: 5.1.0`
    m = re.match(r"v?(\d+)\.(\d+)(?:\.(\d+))?", line.group(1).strip(" \t`*") if line else "")
    return tuple(int(n or 0) for n in m.groups()) if m else None


def rules_held(text, order_path=None):
    """(held to the checks of 4.0.0 and later, why nobody can tell). An order without a version that can be read is held to all of
    them when the project already had DW 6 when it was written (_runtime.order_age, KI-411); else the checks only warn, and why
    says that this is no pass."""
    have = rules_version(text)
    if have is not None:
        return have >= RULES_FROM, ""
    if order_path is not None and runtime().order_age(order_path) == "new":
        return True, ""
    return False, "NOT_CHECKED DW_RULES: 工單沒有寫 DW 版本，或寫法認不得，4.0.0 以後的檢查只提醒、不算通過。補一行 DW_RULES = <版本>"


def runtime():
    import importlib.util
    spec = importlib.util.spec_from_file_location("dw_runtime", pathlib.Path(__file__).with_name("_runtime.py"))
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def c0_section(text):
    """The text of the order's `## C0` section (up to the next heading of its level or above), or None."""
    m = C0_HEAD.search(text)
    if not m:
        return None
    rest = text[m.end():]
    end = re.search(rf"^#{{1,{len(m.group(1))}}}[ \t]", rest, re.M)
    return rest[:end.start()] if end else rest


def prior_art_table(text):
    """(header cells, data rows) of the first Markdown table whose header names 連結 (or link); ([], []) if none."""
    lines = text.splitlines()
    for n, line in enumerate(lines):
        if line.strip().startswith("|") and re.search(r"連結|\blinks?\b", line, re.I):
            rows = []
            for row in lines[n + 1:]:
                if not row.strip().startswith("|"):
                    break
                cells = split_cells(row)
                if not all(re.fullmatch(r"[\s:\-]*", c) for c in cells):
                    rows.append(cells)
            return split_cells(line), rows
    return [], []


def _columns(head):
    squash = lambda s: re.sub(r"\s+", "", s).lower()
    return {f: next((i for i, h in enumerate(head) if squash(f) in squash(h)), None) for f in PRIOR_ART_FIELDS}


def candidates(source):
    """(column map, candidate rows) of the C0 table in source: rows with a filled first cell."""
    head, rows = prior_art_table(source)
    return _columns(head), [r for r in rows if r and not unfilled(r[0])]


def cell(row, i):
    return row[i].strip() if i is not None and i < len(row) else ""


def external_count(source):
    """KI-155: candidates whose 連結 is an http(s) address outside this machine; a project file is not a source."""
    where, rows = candidates(source)
    return sum(1 for r in rows if EXTERNAL.search(cell(r, where["連結"])))


class StrictNotes:
    """A notes list that files each `WARN X` as the problem `✗ X` (--strict on the C0 field checks)."""

    def __init__(self, problems):
        self.problems = problems

    def append(self, message):
        self.problems.append("✗ " + (message[5:] if message.startswith("WARN ") else message))


def prior_art_notes(source, label, notes, problems=None):
    """Count the C0 candidates in source and note missing columns, empty cells, an unknown 判定, and a C0 that adopts
    nothing without saying whose method it borrows. Returns the number of candidates. With problems (a list, given
    under --strict) these become `✗` problems instead of WARN notes. 5.0.0 (KI-155): 授權 is needed only for a
    candidate that is taken (直接採用 / 推薦); research read and a product looked at and not used need none."""
    if problems is not None:
        notes = StrictNotes(problems)
    head, rows = prior_art_table(source)
    where = _columns(head)
    found = [r for r in rows if r and not unfilled(r[0])]
    if found and None in where.values():
        notes.append(f"WARN PRIOR_ART_FIELDS {label}: the candidate table has no column for "
                     + ", ".join(f for f, i in where.items() if i is None) + " (templates/PRIOR_ART.md)")
    verdicts = []
    for row in found:
        verdict = cell(row, where["判定"])
        empty = [f for f, i in where.items() if i is not None and (i >= len(row) or unfilled(row[i]))
                 and not (f == "授權" and verdict not in PRIOR_ART_ADOPTED)]
        if empty:
            notes.append(f"WARN PRIOR_ART_FIELDS {label} {row[0]}: {', '.join(empty)} empty; write 未找到 when the "
                         "search found nothing, never a guess")
        verdicts.append(verdict)
        if where["判定"] is not None and "判定" not in empty and verdict not in PRIOR_ART_VERDICTS:
            notes.append(f"WARN PRIOR_ART_VERDICT {label} {row[0]}: 判定 is {verdict}, not one of "
                         + " / ".join(PRIOR_ART_VERDICTS))
    if found and not any(v in PRIOR_ART_ADOPTED for v in verdicts):
        borrowed = re.search(r"^[ \t]*(?:[-*][ \t]*)?BORROWED_FROM[ \t]*[:：][ \t]*(.*)$", source, re.M)
        if not borrowed or unfilled(borrowed.group(1)):
            notes.append(f"WARN PRIOR_ART_NO_BORROW {label}: no candidate is {' / '.join(PRIOR_ART_ADOPTED)}, so the "
                         "work is built here: give each candidate's reason in 理由 and fill `BORROWED_FROM:` (whose "
                         "method is borrowed)")
    return len(found)


def c0_mark(text, source):
    """('NONE_FOUND' | 'N/A', rest of the line) from a `C0: NONE_FOUND` / `C0: N/A <reason>` line, or None."""
    for where in (source, text):
        m = C0_MARK.search(FENCE.sub("", where or ""))  # an example inside a ``` block is not the order's answer
        if m:
            return m.group(1), m.group(2).strip()
    return None


def search_log_missing(source):
    """What a `C0: NONE_FOUND` search log lacks: two search tools or more, the keywords, the closest items seen."""
    missing = []
    for name, pattern in SEARCH_LOG:
        m = pattern.search(source)
        value = m.group(1).strip() if m else ""
        if name == "搜尋工具":
            tools = [t for t in re.split(r"[、,，;；/＋+]|\band\b|和", value) if t.strip() and not unfilled(t)]
            if len(tools) < 2:
                missing.append("搜尋工具: two or more")
        elif not value or unfilled(value):
            missing.append(f"{name}:")
    return missing


def grace_over(order_path):
    """KI-129: True when DIRECTOR_LOG.md in the order's folder or one of the two above it has a `DW4_GRACE_END` line
    (the Director writes it when the 4.0.0 grace ends; docs/06b)."""
    folder = pathlib.Path(order_path).resolve().parent
    for base in (folder, folder.parent, folder.parent.parent):
        log = base / "DIRECTOR_LOG.md"
        try:
            if log.is_file() and GRACE_END.search(log.read_text(encoding="utf-8-sig", errors="replace")):
                return True
        except OSError:
            continue
    return False


def rules_header_problems(text, order_path, over):
    """KI-129 + KI-137: after DW4_GRACE_END an order without DW_RULES (or with one older than 4.0.0) fails, and the
    message names the one command that fixes it (the agent runs it; the user does nothing)."""
    have = rules_version(text)
    if not over or (have or (0,)) >= RULES_FROM:
        return []
    said = "no DW_RULES line" if have is None else f"DW_RULES = {header_value(text, 'DW_RULES')} is older than 4.0.0"
    return [f"✗ DW_RULES_MISSING: {said} and the 4.0.0 grace has ended (DIRECTOR_LOG.md: DW4_GRACE_END); the agent "
            f"adds it: {ADD_HEADER.format(order=pathlib.Path(order_path).name)}, then fills what --order still lists "
            "(docs/06b 舊工單升級)"]


def survey(text, order_path, enforced, minimum, problems, notes, field_problems=None):
    """4.0.0 (P-RESEARCH, R-04) and 5.0.0 (KI-155): the C0 survey of one order. Appends `✗` problems (enforced) or
    `WARN` notes (an order in the grace) and returns problems. field_problems: a list, under --strict, that takes
    the C0 field notes (empty field, unknown 判定, no BORROWED_FROM) as problems."""
    legacy = "" if enforced else LEGACY

    def flag(message, mark="✗ "):
        (problems if enforced else notes).append((mark if enforced else "WARN ") + message + legacy)

    value = header_value(text, "RESEARCH_CLASS")
    kind = value if value in RESEARCH_CLASSES else "NEEDS_RESEARCH"
    if value is None:
        flag("RESEARCH_CLASS: missing; write " + " | ".join(RESEARCH_CLASSES) + " (read as NEEDS_RESEARCH)", "")
    elif value not in RESEARCH_CLASSES:
        flag(f"RESEARCH_CLASS: must be one of {', '.join(RESEARCH_CLASSES)}, got: {value or 'empty'} "
             "(read as NEEDS_RESEARCH)", "")
    path_value = header_value(text, "PRIOR_ART")
    source, label = c0_section(text), "C0"
    if path_value and not unfilled(path_value):
        path = pathlib.Path(path_value.strip("`"))
        path = path if path.is_absolute() else pathlib.Path(order_path).resolve().parent / path
        if not path.is_file():
            if kind == "ROUTINE":
                return problems
            flag(f"NO_PRIOR_ART: PRIOR_ART = {path_value}: file not found (relative to the order's folder)")
            return problems
        source, label = path.read_text(encoding="utf-8-sig", errors="replace"), path.name
    if kind == "ROUTINE":
        body = text.replace(c0_section(text), "") if c0_section(text) else text
        hits = [word for word, pattern in RESEARCH_TRIGGERS if pattern.search(body)]
        if hits:
            notes.append(f"WARN RESEARCH_CLASS_SUSPECT: ROUTINE, but the order says {', '.join(hits[:6])}; ROUTINE is "
                         "only a typo, a setting value, rerunning an existing flow or a small fix to an approved design "
                         "(words: vocabulary.json research_triggers)")
        elif new_files(text, order_path):  # KI-404: a fact, for the orders that use none of those words
            notes.append(f"WARN RESEARCH_CLASS_SUSPECT: ROUTINE, but SCOPE names files that are not there yet ({', '.join(new_files(text, order_path)[:3])}): "
                         "something new is made; is it really a rerun or a small fix? The Director decides")
        if source is not None and c0_mark(text, source) is None and candidates(source)[1] \
                and not external_count(source):  # KI-155, B3 ruling 10: a C0 a ROUTINE order has is only warned
            notes.append(f"WARN C0_NO_EXTERNAL {label}: no candidate links outside the project (an http(s) address); "
                         "a project file is not a source (ROUTINE: a warning only)")
        return problems
    mark = c0_mark(text, source)
    if mark and mark[0] == "N/A":  # KI-155: an order that only verifies
        if unfilled(mark[1]) or not re.search(r"\w", mark[1]):
            flag("C0_NA_NO_REASON: `C0: N/A` needs its reason on the same line (an order that only verifies, "
                 "reruns or reads); docs/06b")
        return problems
    if mark:  # NONE_FOUND: nothing outside to borrow, shown by the search log
        lacks = search_log_missing(source or text)
        if lacks:
            flag("C0_NONE_FOUND_NO_LOG: `C0: NONE_FOUND` counts with its search log: " + ", ".join(lacks)
                 + " (templates/PRIOR_ART.md)")
        return problems
    if source is None:
        flag("NO_PRIOR_ART: a NEEDS_RESEARCH order has no `## C0` section and no `PRIOR_ART = <file>` "
             "(templates/PRIOR_ART.md); round 1 starts only after the C0 survey (docs/06b)")
        return problems
    count = prior_art_notes(source, label, notes, field_problems)
    if count < minimum:
        flag(f"PRIOR_ART_TOO_THIN: {count} candidate(s) in {label}, at least {minimum} (a row each in the "
             "candidate table; write 未找到 in a field, never leave a candidate out)")
    elif not external_count(source):
        flag(f"C0_NO_EXTERNAL: no candidate in {label} links outside the project (an http(s) address); a project "
             "file is not a source. Add one you looked at (not used is fine, with the reason), or write "
             "`C0: NONE_FOUND` with the search log (docs/06b)")
    return problems


def new_files(text, order_path):
    """The files of the order's SCOPE that do not exist in its repo; [] when the order lies in no checkout, or nothing of its SCOPE is there
    (then the repo is another one)."""
    folder = pathlib.Path(order_path).resolve().parent
    top = next((p for p in (folder, *folder.parents) if (p / ".git").exists()), None)
    part = re.search(r"(?m)^SCOPE[ \t]*[:：][ \t]*\r?\n((?:[ \t]*[-*][^\n]*\n?)+)", text)
    names = [n.strip("`") for n in re.findall(r"(?m)^[ \t]*[-*][ \t]+(\S+)", part.group(1))] if part and top else []
    names = [n for n in names if re.fullmatch(r"[\w./-]+\.\w{1,8}", n)]
    gone = [n for n in names if not (top / n).exists()]
    return gone if len(gone) < len(names) else []


def read_by_director(problems, order_path, text):
    """6.0.0 (KI-404): (what still stops, notes): too few candidates, or one search tool, and that is all there is: the Director reads it and says why."""
    if not problems or not pathlib.Path(__file__).with_name("_runtime.py").is_file():  # copied out alone (KI-159): it checks as before, and nothing goes
        return problems, []
    return runtime().director_read("survey", pathlib.Path(order_path).resolve().parent, problems, r"PRIOR_ART_TOO_THIN|C0_NONE_FOUND_NO_LOG", text)


def check(text, order_path, strict=False, notes=None):
    """The standalone check of one order: (problems, notes). The policy gate_check.py --order applies too."""
    notes = [] if notes is None else notes
    over = grace_over(order_path)
    held, unclear = rules_held(text, order_path)
    enforced = strict or held or over
    notes += [unclear] if unclear and not enforced else []  # as gate_check.py --order says it
    problems = rules_header_problems(text, order_path, over)
    survey(text, order_path, enforced, PRIOR_ART_MIN, problems, notes, problems if strict else None)
    problems, said = read_by_director(problems, order_path, text)
    notes += said
    return problems, notes


def dw_version():
    """This DW's VERSION (the file beside tools/), or 4.0.0 when the tools were copied without it."""
    try:
        value = (HERE.parent / "VERSION").read_text(encoding="utf-8").strip()
    except OSError:
        value = ""
    return value if re.fullmatch(r"\d+\.\d+\.\d+", value) else "4.0.0"


def add_header(path, version=None):
    """KI-129 + KI-137: write DW_RULES (and RESEARCH_CLASS = NEEDS_RESEARCH when missing) into one order. Returns what
    changed, [] when nothing had to."""
    version = version or dw_version()
    text = path.read_bytes().decode("utf-8-sig")  # bytes: the order keeps its own line ends (CRLF stays CRLF)
    newline = "\r\n" if "\r\n" in text else "\n"
    added, lines = [], []
    have = rules_version(text)
    if have is None or have < RULES_FROM:
        line = f"DW_RULES       = {version}   # added by prior_art_check.py add-header (docs/06b 舊工單升級)"
        if have is None:
            lines.append(line)
        else:
            text = re.sub(r"^[ \t]*DW_RULES[ \t]*=[^\r\n]*", line, text, count=1, flags=re.M)
        added.append(f"DW_RULES = {version}")
    if header_value(text, "RESEARCH_CLASS") is None:
        lines.append("RESEARCH_CLASS = NEEDS_RESEARCH   # added by add-header (a missing line reads so); "
                     "ROUTINE only for a typo, a setting, a rerun or a small fix")
        added.append("RESEARCH_CLASS = NEEDS_RESEARCH")
    if lines:
        anchor = (re.search(r"^[ \t]*GOVERNANCE[ \t]*=[^\r\n]*", text, re.M)
                  or re.search(r"^[ \t]*[A-Z][A-Z0-9_]*[ \t]*=[^\r\n]*", text, re.M) or re.search(r"^[^\r\n]*", text, re.M))
        text = text[:anchor.end()] + newline + newline.join(lines) + text[anchor.end():]
    if added:
        path.write_bytes(text.encode("utf-8"))  # bytes: keeps CRLF; write_text(newline=) needs 3.10
    return added


def deps_dev(owner, repo, fetch=None, timeout=10):
    """KI-145: the deps.dev v3 project record of github.com/owner/repo (public, no key): stars, license, scorecard."""
    key = urllib.parse.quote(f"github.com/{owner}/{repo}", safe="")
    url = f"https://api.deps.dev/v3/projects/{key}"
    if fetch is None:
        request = urllib.request.Request(url, headers={"User-Agent": "dw-prior-art-check"})
        with urllib.request.urlopen(request, timeout=timeout) as response:  # read only, opt-in
            return json.loads(response.read().decode("utf-8"))
    return fetch(url)


def lookup(source, fetch=None):
    """One record per C0 candidate whose 連結 is a github.com project: name, project, stars, license, scorecard."""
    where, rows = candidates(source)
    records = []
    for row in rows:
        m = GITHUB.search(cell(row, where["連結"]))
        if not m:
            continue
        owner, repo = m.group(1), m.group(2)
        record = {"candidate": row[0], "project": f"github.com/{owner}/{repo}"}
        try:
            data = deps_dev(owner, repo, fetch)
            card = data.get("scorecard") or {}
            record.update(stars=data.get("starsCount"), license=data.get("license") or "未找到",
                          scorecard=card.get("overallScore"), scorecard_date=(card.get("date") or "")[:10] or None)
        except Exception as error:  # a lookup that fails is said, never a guess
            record["error"] = f"{type(error).__name__}: {str(error)[:120]}"
        records.append(record)
    return records


def nothing_checked(name, why, folder=None):
    """6.0.0 (KI-411): the last line and exit code 3 when nothing was looked at (_runtime.py): never a pass."""
    return runtime().nothing_checked(name, why, folder)


def main(argv=None):
    if hasattr(sys.stdout, "reconfigure"):
        sys.stdout.reconfigure(encoding="utf-8")
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    sub = ap.add_subparsers(dest="command", required=True)
    c = sub.add_parser("check", help="check the C0 survey of each order")
    c.add_argument("orders", nargs="+", metavar="ORDER")
    c.add_argument("--strict", action="store_true", help="the grace and the C0 field notes block too")
    h = sub.add_parser("add-header", help="write DW_RULES (and RESEARCH_CLASS when missing) into each order")
    h.add_argument("orders", nargs="+", metavar="ORDER")
    k = sub.add_parser("lookup", help="opt-in: read stars, license and Scorecard of the github.com candidates (deps.dev)")
    k.add_argument("file", metavar="FILE", help="an order (its C0 section or PRIOR_ART file) or a PRIOR_ART file")
    k.add_argument("--json", action="store_true")
    a = ap.parse_args(argv)
    if a.command == "check":
        failed, blank = False, 0
        for name in a.orders:
            path = pathlib.Path(name)
            if not path.is_file():
                print(f"FAIL {name}\n  ✗ file not found")
                failed = True
                continue
            text = path.read_text(encoding="utf-8-sig", errors="replace")
            problems, notes = check(text, path, a.strict)
            if not text.strip() and not problems:
                blank += 1
                print(f"NOT_CHECKED {name}: the file is empty")
                continue
            failed = failed or bool(problems)
            print(f"{'FAIL' if problems else 'OK'} {name}")
            for line in problems:
                print(f"  {line}")
            for line in notes:
                print(f"  {'?' if line.startswith('NOT_CHECKED') else '~'} {line}")
        if blank == len(a.orders):
            return nothing_checked("PRIOR_ART", "no order holds any text")
        return 1 if failed else 0
    if a.command == "add-header":
        for name in a.orders:
            path = pathlib.Path(name)
            if not path.is_file():
                print(f"{name}: file not found")
                return 1
            added = add_header(path)
            print(f"{name}: " + ("added " + ", ".join(added) if added else "already has DW_RULES and RESEARCH_CLASS")
                  + f"; next: python tools/gate_check.py --order \"{name}\" lists what else the order lacks")
        return 0
    path = pathlib.Path(a.file)
    if not path.is_file():
        print(f"{a.file}: file not found")
        return 1
    text = path.read_text(encoding="utf-8-sig", errors="replace")
    pointer = header_value(text, "PRIOR_ART")
    if pointer and not unfilled(pointer) and (path.parent / pointer.strip("`")).is_file():
        text = (path.parent / pointer.strip("`")).read_text(encoding="utf-8-sig", errors="replace")
    records = lookup(c0_section(text) or text)
    if a.json:
        print(json.dumps(records, ensure_ascii=False, indent=1))
    elif not records:
        print("no github.com candidate to look up (deps.dev knows GitHub, GitLab and Bitbucket projects)")
    for r in records if not a.json else []:
        print(f"{r['candidate']} | {r['project']} | " + (f"lookup failed: {r['error']}" if "error" in r else
              f"stars {r['stars']} | license {r['license']} | scorecard {r['scorecard'] or '未找到'}"
              + (f" ({r['scorecard_date']})" if r.get("scorecard_date") else "")))
    if records and not a.json:
        print("source: deps.dev API v3 (public); copy what fits into the C0 row, write 未找到 for what is missing")
    return 0


if __name__ == "__main__":
    sys.exit(main())

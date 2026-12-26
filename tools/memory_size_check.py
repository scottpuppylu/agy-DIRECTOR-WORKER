"""Check that a file read on every call stays small: a memory index (for example MEMORY.md), or since 2.2.2 the
RESUME_STATE.md files every resume reads in full.

  memory_size_check.py [--file F]                         one memory index (default limit 6144 bytes)
  memory_size_check.py --kind resume --file F [--file G]  one line per file, then `SIZE: PASS|OVER files=n over=n`
  memory_size_check.py --kind resume --glob "<WS>/**/RESUME_STATE*.md"
  memory_size_check.py --kind resume --workstreams <DIRECTOR>/ACTIVE_WORKSTREAMS.md
  memory_size_check.py --chain CLAUDE.md DIRECTOR/RESUME_STATE.md ...   one must-read chain (3.0.0, 24 KB default)
  memory_size_check.py --chain README.md BOOTSTRAP.md ... --rules-file AGENTS.md   + the DW section of a rule file

Prints size in bytes, a rough token estimate (bytes / 2, mixed Chinese / English text) and the longest line.
--kind memory (default): limit 6144 bytes (about 3k tokens), no line limit unless --max-line-bytes is given.
--kind resume (2.2.2): limit 20480 bytes, any line over 4096 bytes is OVER too (docs/06); --config director_work.json
  reads `resume.max_bytes` / `resume.max_line_bytes`. --max-bytes / --max-line-bytes win over both.
One --file without --kind, --glob or --workstreams prints the 2.2.1 report for that file. Otherwise each file gets one
line `OK  ` / `OVER` and the last line is `SIZE: PASS|OVER|INVALID|MISSING files=n over=n [invalid=n] [missing=n]`; a
glob that matches nothing or a registered path that is not there counts as missing. --workstreams reads the
RESUME_STATE column of the ACTIVE_WORKSTREAMS.md table (templates/DIRECTOR_FILES.md), or any `...RESUME_STATE*.md`
path in it; a relative path is read from that file's folder. 3.0.0 (G2): an empty file (`INVALID EMPTY`) or one that
is not UTF-8 text (`INVALID NOT_UTF8`) is never PASS, in both modes. Exit 1 when a file is over, invalid or missing,
0 otherwise.
--chain FILE... (3.0.0, D4, from dshdw 2.3.0-ds.6) measures the files one chain loads together (the must-read set a
session reads before it starts): one `CHAIN` line per file (bytes as on disk, LF bytes when the file has CRLF line
ends, ~tokens), then every passage of 3 or more lines that two files share (`DUP a:L1-L2 = b:M1-M2 (n lines)`; blank
lines are skipped, a line of punctuation only does not start a passage; nothing is cut), then
`CHAIN: PASS|FAIL|INVALID|MISSING files=n bytes=N (limit M) lf_bytes=N crlf_bytes=N margin=N ~tokens=N dups=n
[invalid=n] [missing=n]`. 5.0.0 KI-066 (AR-010, AR-056): crlf_bytes is the size as a CRLF checkout (LF bytes plus
one per line end) and margin is the limit minus it; under 2048 a `  ~ margin ...` warning line follows, and
--min-margin BYTES makes a margin under BYTES FAIL.
The limit is 24576 bytes (24 KB, the must-read cap of the 3.0.0 plan) unless --max-bytes is given. FAIL when the sum
is over it; an empty, non-UTF-8 or unreadable file is INVALID (G2); a duplicate is listed, never a FAIL. Exit 1 unless
PASS. --chain takes no other option but --max-bytes, --rules-file and --min-margin.
--rules-file FILE (3.0.0 B19, with --chain, may be given more than once) adds the DW section of a platform rule file
the platform loads on every turn (AGENTS.md, CLAUDE.md, .agent/rules/*.md) to the chain: from the first heading that
names 總監制, Director mode or DIRECTOR-WORK to the line before the next heading of the same or a higher level (or the
end of the file); a heading inside a ``` / ~~~ fence does not count. Its line is `CHAIN <path> [DW section lines
a-b]: ...`; a file with no such heading counts whole (`[whole file: no DW heading]`). The summary line then ends with
rules=n.
4.0.0 B7 (N10): a rule file's `@path` imports (the Claude Code memory import, e.g. `@AGENTS.md`) in its DW section (the
whole file when it has none) are loaded with it, so they count too, read the same way (DW section or whole file),
followed up to IMPORT_DEPTH hops, each file once: `CHAIN <path> [imported by <file>] [DW section lines a-b]: ...`.
An import inside a ``` / ~~~ fence or a `code span` does not count; a path must end in a file extension. An import that
is not there is NOT_FOUND (MISSING). The summary line then ends with imports=n.
--must-read ROOT (5.0.0 C2W, KI-066 pulled into the base) is --chain with the files start prompt point 1 names, read
from ROOT: START.md (6.1.0; README.md in a pack without one), BOOTSTRAP.md and the docs its map marks **每輪必讀**, plus docs/12a_before_brief.md with
--beginner; --chain FILE... adds more files and --rules-file the variant's own rule file (relative to the current
folder, like every path), so a variant measures its own chain with one line, e.g. `--must-read . --beginner
--rules-file .agent/rules/director-work.md --min-margin 2048`. A START.md / README.md without the map is NOT_FOUND (MISSING).
Without --file, --glob or --workstreams it looks at ~/.claude/projects/<current-folder-as-project-dir>/memory/MEMORY.md.
Only reads; tidy by hand: the memory index per docs/09_memory.md, a RESUME_STATE per docs/06_resume_lossless.md (move
closed sections to RESUME_HISTORY_<YYYYMMDD>.md beside it, never delete them).
"""
import argparse
import glob
import json
import os
import pathlib
import re
import sys

LIMITS = {"memory": (6144, None), "resume": (20480, 4096)}
CHAIN_LIMIT = 24576  # 3.0.0 plan 6.9 item 2: the must-read chain is 24 KB at most
CHAIN_MARGIN = 2048  # 5.0.0 KI-066 (AR-010): a chain keeps 2 KB free, measured as a CRLF checkout (AR-056)
MUST_READ_ROW = re.compile(r"^\| `(docs/[^`]+)` \|.*\*\*每輪必讀\*\*", re.M)  # the resident docs of the map
BEGINNER_DOC = "docs/12a_before_brief.md"
RESUME_PATH = re.compile(r"[^\s`|()<>\"']*RESUME_STATE[^\s`|()<>\"'/\\]*\.md", re.I)


def measure(raw):
    """Size facts of a file's bytes: size, ~tokens, lines, and the longest line (number, bytes)."""
    lines = raw.split(b"\n")
    longest = max(range(len(lines)), key=lambda n: len(lines[n].rstrip(b"\r")))
    return {"bytes": len(raw), "tokens": len(raw) // 2, "lines": len(raw.decode("utf-8", "replace").splitlines()),
            "longest_line": longest + 1, "longest_bytes": len(lines[longest].rstrip(b"\r"))}


def unreadable(raw):
    """3.0.0 (G2): `INVALID EMPTY` for a file with nothing in it, `INVALID NOT_UTF8` for one that is not UTF-8 text;
    None when it can be read. A file read on every call that holds nothing (or garbage) is broken, never small."""
    if not raw.strip():
        return "INVALID EMPTY"
    try:
        raw.decode("utf-8-sig")
    except UnicodeDecodeError:
        return "INVALID NOT_UTF8"
    return None


def over_limits(facts, max_bytes, max_line_bytes):
    """What is over: a list of short words (`size`, `line`), empty when the file fits."""
    over = ["size"] if facts["bytes"] > max_bytes else []
    if max_line_bytes is not None and facts["longest_bytes"] > max_line_bytes:
        over.append("line")
    return over


def positive(value):
    return isinstance(value, int) and not isinstance(value, bool) and value > 0


def resume_limits(data, notes):
    """2.2.2: (max_bytes, max_line_bytes) from a director_work.json object's `resume` key, defaults for what is
    missing; a value of the wrong type is a note and the default is used."""
    max_bytes, max_line_bytes = LIMITS["resume"]
    section = data.get("resume") if isinstance(data, dict) else None
    if section is None:
        return max_bytes, max_line_bytes
    if not isinstance(section, dict):
        notes.append(f"director_work.json resume: an object is needed, got {type(section).__name__}; defaults used")
        return max_bytes, max_line_bytes
    found = []
    for key, default in (("max_bytes", max_bytes), ("max_line_bytes", max_line_bytes)):
        value = section.get(key, default)
        if not positive(value):
            notes.append(f"director_work.json resume.{key}: a whole number above 0, got {value!r}; {default} used")
            value = default
        found.append(value)
    return tuple(found)


KEEP_DEFAULTS = {"keep_recent": 10,
                 "protect_headings": ["現況", "未結", "OPEN", "BLOCKED", "TODO", "待辦", "IN_FLIGHT", "DO_NOT_REPEAT"]}


def resume_settings(data, notes):
    """2.2.2: every `resume` setting of a director_work.json object: max_bytes, max_line_bytes, keep_recent (the
    newest sections and Before: entries resume_archive.py never moves; by count, never by age) and
    protect_headings (words that keep a section). A wrong type is a note and the default is used."""
    max_bytes, max_line_bytes = resume_limits(data, notes)
    found = {"max_bytes": max_bytes, "max_line_bytes": max_line_bytes, **KEEP_DEFAULTS}
    section = data.get("resume") if isinstance(data, dict) else None
    if not isinstance(section, dict):
        return found
    for key, ok, want in (("keep_recent", positive, "a whole number above 0"),
                          ("protect_headings", lambda v: isinstance(v, list) and all(isinstance(x, str) and x.strip() for x in v),
                           "a list of non-empty strings")):
        if key in section:
            if ok(section[key]):
                found[key] = section[key]
            else:
                notes.append(f"director_work.json resume.{key}: {want}, got {section[key]!r}; {KEEP_DEFAULTS[key]!r} used")
    return found


def read_config(path, notes):
    """A director_work.json object; an unreadable file is a note and gives {} (the defaults)."""
    try:
        data = json.loads(pathlib.Path(path).read_text(encoding="utf-8-sig"))
    except (OSError, ValueError) as error:
        notes.append(f"director_work.json {path}: cannot read ({error.__class__.__name__}); defaults used")
        data = {}
    return data


def config_limits(path, notes):
    """resume_limits from a director_work.json file; an unreadable file is a note and gives the defaults."""
    return resume_limits(read_config(path, notes), notes)


def archive_tool():
    """resume_archive.py from this folder (2.2.2: the movable bytes of a RESUME_STATE)."""
    import importlib.util
    spec = importlib.util.spec_from_file_location("memory_size_resume_archive",
                                                  pathlib.Path(__file__).resolve().parent / "resume_archive.py")
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def workstream_paths(path):
    """The RESUME_STATE paths an ACTIVE_WORKSTREAMS.md registers: the table column whose header names RESUME_STATE,
    else any `...RESUME_STATE*.md` path in the text. Relative paths are read from the file's folder."""
    text = pathlib.Path(path).read_text(encoding="utf-8-sig")
    found, column, in_table = [], None, False
    for line in text.splitlines():
        if not line.strip().startswith("|"):
            column, in_table = None, False
            continue
        cells = [c.strip().strip("`").strip() for c in line.strip().strip("|").split("|")]
        if not in_table:  # the first row of a table is its header
            in_table = True
            hits = [n for n, c in enumerate(cells) if "RESUME" in c.upper()]
            column = hits[0] if hits else None
            continue
        if column is not None and column < len(cells) and not re.fullmatch(r":?-+:?", cells[column]) and cells[column]:
            value = cells[column]
            if value.upper() not in ("NONE", "N/A", "-") and not re.fullmatch(r"<[^<>]*>", value):
                found.append(value)
    if not found:
        found = RESUME_PATH.findall(text)
    base = pathlib.Path(path).resolve().parent
    return [str(p if pathlib.Path(p).is_absolute() else base / p) for p in dict.fromkeys(found)]


def legacy(path, max_bytes, top):
    """The 2.2.1 report for one memory index."""
    if not path.is_file():
        print(f"NOT_FOUND {path}")
        return 1
    raw = path.read_bytes()
    problem = unreadable(raw)
    if problem:
        print(f"{problem} {path.name}")
        return 1
    lines = raw.decode("utf-8", "replace").splitlines()
    size = len(raw)
    links = [m for line in lines for m in re.findall(r"\]\(([^)]+)\)", line)]
    dup = sorted({x for x in links if links.count(x) > 1})
    ok = size <= max_bytes
    print(f"{'OK  ' if ok else 'OVER'} {path.name}: {size} bytes (limit {max_bytes}), ~{size // 2} tokens, "
          f"{len(lines)} lines, {len(links)} links")
    if dup:
        print(f"duplicate links: {', '.join(dup)}")
    if not ok:
        print("longest lines (line: bytes):")
        for n, line in sorted(enumerate(lines, 1), key=lambda t: -len(t[1].encode("utf-8")))[:top]:
            print(f"  {n}: {len(line.encode('utf-8'))}")
        print("tidy per docs/09_memory.md: back up first, move closed / history entries to ARCHIVE_INDEX.md, "
              "keep rule entries and open work.")
    return 0 if ok else 1


DW_HEADING = re.compile(r"總監制|Director mode|DIRECTOR-WORK", re.I)  # 3.0.0 B19: the DW section of a rule file
HEADING = re.compile(rb"^(#{1,6})[ \t]+\S")
FENCE = re.compile(rb"^[ \t]*(```|~~~)")
TRIVIAL = re.compile(r"[\s\W_]*")  # punctuation only (``` --- |---|): never the start of a duplicate passage
# 4.0.0 B7 (N10): `@path` memory imports (Claude Code docs, checked 2026-12-04: relative to the importing file, `~`
# allowed, not inside code; recursion depth 4 hops). ASCII path characters only, ending in an extension.
IMPORT = re.compile(r"(?:^|\s)@((?:~[/\\])?[A-Za-z0-9_./\\-]*[A-Za-z0-9_-]\.[A-Za-z0-9]+)(?![A-Za-z0-9_/\\-])")
CODE_SPAN = re.compile(r"`[^`]*`")
IMPORT_DEPTH = 4


def imports_of(raw):
    """4.0.0 B7 (N10): the `@path` imports of a rule file's text, in order: outside ``` / ~~~ fences and code spans."""
    found, fenced = [], False
    for line in raw.splitlines():
        if FENCE.match(line) is not None:  # a fence opens or closes
            fenced = not fenced
            continue
        if not fenced:
            found += IMPORT.findall(CODE_SPAN.sub(" ", line.decode("utf-8", "replace")))
    return found


def kept_lines(raw):
    """[(line number, stripped text)] of a file's non-blank lines."""
    text = raw.decode("utf-8", "replace")
    return [(n, line.strip()) for n, line in enumerate(text.splitlines(), 1) if line.strip()]


def shared_passages(files, least=3):
    """Passages of `least` or more non-blank lines two different files share: [(a, b, (a_from, a_to), (b_from,
    b_to), lines)], each maximal (not part of a longer shared run that starts earlier)."""
    shingles = {}
    for index, (_, lines) in enumerate(files):
        for i in range(len(lines) - least + 1):
            if TRIVIAL.fullmatch(lines[i][1]):
                continue
            shingles.setdefault(tuple(text for _, text in lines[i:i + least]), []).append((index, i))
    found = []
    for spots in shingles.values():
        for x, (a, i) in enumerate(spots):
            for b, j in spots[x + 1:]:
                if a == b:
                    continue
                la, lb = files[a][1], files[b][1]
                if i > 0 and j > 0 and la[i - 1][1] == lb[j - 1][1]:
                    continue  # inside a longer run that starts before
                k = least
                while i + k < len(la) and j + k < len(lb) and la[i + k][1] == lb[j + k][1]:
                    k += 1
                found.append((a, b, (la[i][0], la[i + k - 1][0]), (lb[j][0], lb[j + k - 1][0]), k))
    return sorted(found)


def dw_section(raw):
    """3.0.0 B19: (first line, last line, bytes) of the DW section of a platform rule file: from the first heading
    that names 總監制 / Director mode / DIRECTOR-WORK to the line before the next heading of the same or a higher level,
    or to the end; headings inside a ``` / ~~~ fence do not count. None when the file has no such heading."""
    lines = raw.splitlines(keepends=True)
    start = level = None
    fenced = False
    for n, line in enumerate(lines):
        if FENCE.match(line):
            fenced = not fenced
            continue
        found = None if fenced else HEADING.match(line)
        if not found:
            continue
        depth = len(found.group(1))
        if start is None:
            if DW_HEADING.search(line.decode("utf-8", "replace")):
                start, level = n, depth
        elif depth <= level:
            return start + 1, n, b"".join(lines[start:n])
    return None if start is None else (start + 1, len(lines), b"".join(lines[start:]))


def map_file(root):
    """6.1.0 (KI-527): the file an AI reads first, with the file map: START.md; README.md in a pack from before 6.1.0."""
    root = pathlib.Path(root)
    return root / ("START.md" if (root / "START.md").is_file() else "README.md")


def must_read_files(root, beginner=False):
    """5.0.0 C2W (KI-066): the must-read chain the start prompt names, as paths under root: START.md (map_file), BOOTSTRAP.md,
    the docs its map marks 每輪必讀, and docs/12a in beginner mode. No map (or no such file): that file alone;
    no_map() then says so, and the chain is MISSING, never a pass by default."""
    root = pathlib.Path(root)
    first = map_file(root)
    try:
        resident = MUST_READ_ROW.findall(first.read_text(encoding="utf-8"))
    except (OSError, UnicodeDecodeError):
        resident = []
    names = [first.name, "BOOTSTRAP.md", *resident] if resident else [first.name]
    return [root / name for name in names + ([BEGINNER_DOC] if beginner else [])]


def no_map(root):
    """5.1.0 (KI-307): what is wrong when the map file of ROOT marks no doc 每輪必讀; "" otherwise. It used to show
    as a file that was not found, under a name nobody wrote."""
    first = map_file(root)
    try:
        text = first.read_text(encoding="utf-8")
    except (OSError, UnicodeDecodeError):
        return ""  # the chain itself says NOT_FOUND / INVALID
    return "" if MUST_READ_ROW.search(text) else \
        f"{first} has no must-read map (no table row marks a doc 每輪必讀): only {first.name} is measured"


def chain(paths, max_bytes, rules=(), min_margin=None, mapless=""):
    """The --chain report (3.0.0, D4): CHAIN lines, DUP lines, the summary; returns the exit code. rules (3.0.0 B19):
    platform rule files whose DW section is part of the chain. 5.0.0 KI-066: margin = limit - CRLF bytes; under
    CHAIN_MARGIN a warning line, under min_margin (when given) FAIL. mapless (5.1.0): what no_map() said; counts as
    missing."""
    files, missing, invalid, total, lf_total, crlf_total = [], [], [], 0, 0, 0
    if mapless:
        missing.append(mapless)
        print(f"NO_MAP {mapless}")
    queue = [(p, False, None, 0) for p in paths] + [(p, True, None, 0) for p in rules]
    seen, imported = set(), 0
    while queue:
        name, rule, parent, depth = queue.pop(0)
        path = pathlib.Path(name)
        if parent is not None:  # 4.0.0 B7 (N10): an @import of a rule file, read once
            key = os.path.normcase(os.path.realpath(path))
            if key in seen:
                continue
            seen.add(key)
            imported += 1
        elif rule:
            seen.add(os.path.normcase(os.path.realpath(path)))
        if not path.is_file():
            missing.append(path)
            print(f"NOT_FOUND {path}")
            continue
        try:
            raw = path.read_bytes()
        except OSError as error:
            invalid.append(path)
            print(f"INVALID UNREADABLE {path} ({type(error).__name__})")
            continue
        problem = unreadable(raw)
        if problem:
            invalid.append(path)
            print(f"{problem} {path}")
        label, kept = "" if parent is None else f" [imported by {parent.name}]", kept_lines(raw)
        if rule:  # 3.0.0 B19: only the DW section of a platform rule file
            section = None if problem else dw_section(raw)
            if section is None:
                label += " [whole file: no DW heading]"
            else:
                first, last, raw = section
                label += f" [DW section lines {first}-{last}]"
                kept = [(n, text) for n, text in kept if first <= n <= last]
            if not problem and depth < IMPORT_DEPTH:  # 4.0.0 B7 (N10): the files it imports are loaded with it
                for target in imports_of(raw):
                    target = pathlib.Path(os.path.expanduser(target))
                    queue.append((target if target.is_absolute() else path.parent / target, True, path, depth + 1))
        lf_raw = raw.replace(b"\r\n", b"\n")
        lf = len(lf_raw)
        total, lf_total, crlf_total = total + len(raw), lf_total + lf, crlf_total + lf + lf_raw.count(b"\n")
        files.append((path, kept))
        print(f"CHAIN {path}{label}: {len(raw)} bytes" + (f" (LF {lf})" if lf != len(raw) else "")
              + f", ~{len(raw) // 2} tokens")
    dups = shared_passages(files)
    for a, b, (a1, a2), (b1, b2), lines in dups:
        print(f"DUP {files[a][0]}:{a1}-{a2} = {files[b][0]}:{b1}-{b2} ({lines} lines)")
    over, margin = total > max_bytes, max_bytes - crlf_total
    short = min_margin is not None and margin < min_margin
    status = "FAIL" if over or short else "INVALID" if invalid else "MISSING" if missing else "PASS"
    print(f"CHAIN: {status} files={len(files)} bytes={total} (limit {max_bytes}) lf_bytes={lf_total} "
          f"crlf_bytes={crlf_total} margin={margin} ~tokens={total // 2} dups={len(dups)}" + (f" invalid={len(invalid)}" if invalid else "")
          + (f" missing={len(missing)}" if missing else "") + (f" rules={len(rules)}" if rules else "")
          + (f" imports={imported}" if imported else ""))
    if over:
        print("  ~ the chain is over the limit: merge or move rules out (one rule in, one rule out), tidy the memory "
              "index per docs/09_memory.md and RESUME_STATE per docs/06_resume_lossless.md")
    if margin < (CHAIN_MARGIN if min_margin is None else max(CHAIN_MARGIN, min_margin)):
        print(f"  ~ margin {margin} bytes as a CRLF checkout, under "
              f"{CHAIN_MARGIN if min_margin is None or not short else min_margin}: trim the chain before adding a "
              "rule (AR-010 keeps 2 KB free; AR-056 measures CRLF)" + (" - FAIL (--min-margin)" if short else ""))
    return 0 if status == "PASS" else 1


RULE_FILE_LINES = 200  # 5.0.0 C3L4 (KI-170): a rule file the platform loads on every turn, read whole
RULE_FILE_NAMES = ("CLAUDE.md", "AGENTS.md", ".agent/rules/*.md")  # the platform rule files a checkout may hold


def size_limits(root, rules_files=None, memory_index=None, beginner=False):
    """5.0.0 C3L4 (KI-170): the three size limits in one place, for release.py (a step) and doctor.py (an item):
      chain        START.md (or README.md), BOOTSTRAP.md, its map's 每輪必讀 docs under ROOT and the DW section of each rule
                   file: at most CHAIN_LIMIT bytes (24 KB), as `--must-read ROOT --rules-file ...`
      rule_lines   each rule file (the platform reads it whole every turn): at most RULE_FILE_LINES lines
      memory       the memory index, when given: at most LIMITS["memory"] bytes (6144, about 3k tokens)
    rules_files None: the RULE_FILE_NAMES ROOT holds (none in the base checkout); a path given that is not there is
    MISSING. memory_index None: not measured; given but not there: SKIP (a project without memory yet).
    Returns [(status, name, detail)], status OK, OVER, MISSING, INVALID or SKIP. Prints nothing."""
    import contextlib  # noqa: PLC0415
    import io  # noqa: PLC0415
    root = pathlib.Path(root)
    if rules_files is None:
        rules_files = sorted({p for name in RULE_FILE_NAMES for p in root.glob(name) if p.is_file()})
    rules_files = [pathlib.Path(p) for p in rules_files]
    rows, out = [], io.StringIO()
    with contextlib.redirect_stdout(out):
        chain([str(p) for p in must_read_files(root, beginner)], CHAIN_LIMIT, [str(p) for p in rules_files],
              mapless=no_map(root))
    summary = next((l for l in reversed(out.getvalue().splitlines()) if l.startswith("CHAIN: ")), "CHAIN: INVALID")
    verdict = summary.split()[1]
    rows.append(({"PASS": "OK", "FAIL": "OVER"}.get(verdict, verdict), "chain",
                 summary[len("CHAIN: ") + len(verdict) + 1:] + "".join(
                     f"; {l.strip()}" for l in out.getvalue().splitlines() if l.startswith(("NO_MAP", "NOT_FOUND", "INVALID")))))
    for path in rules_files:
        if not path.is_file():
            rows.append(("MISSING", "rule_lines", f"{path}: not there"))
            continue
        raw = path.read_bytes()
        problem = unreadable(raw)
        if problem:
            rows.append(("INVALID", "rule_lines", f"{path}: {problem}"))
            continue
        lines = measure(raw)["lines"]
        rows.append(("OVER" if lines > RULE_FILE_LINES else "OK", "rule_lines",
                     f"{path}: {lines} lines (limit {RULE_FILE_LINES})"))
    if memory_index is not None:
        path, limit = pathlib.Path(memory_index), LIMITS["memory"][0]
        raw = path.read_bytes() if path.is_file() else None
        problem = None if raw is None else unreadable(raw)
        if raw is None:
            rows.append(("SKIP", "memory", f"{path}: not there (nothing to measure yet)"))
        elif problem:
            rows.append(("INVALID", "memory", f"{path}: {problem}"))
        else:
            rows.append(("OVER" if len(raw) > limit else "OK", "memory",
                         f"{path}: {len(raw)} bytes, ~{len(raw) // 2} tokens (limit {limit})"))
    return rows


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--file", action="append", default=[], help="a file to check (may be given more than once)")
    ap.add_argument("--glob", action="append", default=[], help="a glob pattern, ** reaches into subfolders (quote it)")
    ap.add_argument("--workstreams", action="append", default=[], metavar="ACTIVE_WORKSTREAMS.md",
                    help="check the RESUME_STATE paths this file registers")
    ap.add_argument("--kind", choices=sorted(LIMITS), help="memory (default limits 6144 bytes, no line limit) or "
                    "resume (20480 bytes, lines 4096 bytes)")
    ap.add_argument("--config", help="director_work.json: with --kind resume, read resume.max_bytes / max_line_bytes")
    ap.add_argument("--max-bytes", type=int, help="limit in bytes (default by --kind)")
    ap.add_argument("--max-line-bytes", type=int, help="limit for one line in bytes (default by --kind)")
    ap.add_argument("--top", type=int, default=5, help="single memory index: how many longest lines to show (default 5)")
    ap.add_argument("--chain", nargs="+", metavar="FILE", help="3.0.0: the files of one must-read chain: their sum "
                    f"against --max-bytes (default {CHAIN_LIMIT}) and the passages of 3+ lines two of them share")
    ap.add_argument("--must-read", metavar="ROOT", help="5.0.0: --chain with README.md, BOOTSTRAP.md and the README "
                    "map's 每輪必讀 docs under ROOT (more files: --chain; the variant's rule file: --rules-file)")
    ap.add_argument("--beginner", action="store_true", help="5.0.0, with --must-read: add docs/12a_before_brief.md")
    ap.add_argument("--rules-file", action="append", default=[], metavar="FILE", help="3.0.0 B19, with --chain: a "
                    "platform rule file (AGENTS.md, CLAUDE.md, .agent/rules/*.md); its DW section counts in the chain")
    ap.add_argument("--min-margin", type=int, metavar="BYTES", help="5.0.0 KI-066, with --chain: FAIL when the limit "
                    "minus the CRLF size is under BYTES (a warning line is printed under 2048 either way)")
    sys.stdout.reconfigure(encoding="utf-8")  # before parse_args: --help has non-ASCII text (test_help_any_console_230)
    a = ap.parse_args(argv)
    kind, notes = a.kind or "memory", []
    if a.beginner and not a.must_read:
        ap.error("--beginner works with --must-read")
    if a.must_read:  # 5.0.0 C2W (KI-066): the chain start prompt point 1 names, plus any --chain files
        a.chain = [str(p) for p in must_read_files(a.must_read, a.beginner)] + (a.chain or [])
    if a.config and kind != "resume":
        ap.error("--config works with --kind resume")
    for name in ("max_bytes", "max_line_bytes"):
        if getattr(a, name) is not None and getattr(a, name) <= 0:
            ap.error(f"--{name.replace('_', '-')} takes a whole number above 0")
    if a.rules_file and not a.chain:
        ap.error("--rules-file works with --chain")
    if a.min_margin is not None and (not a.chain or a.min_margin < 0):
        ap.error("--min-margin works with --chain and takes a whole number, 0 or more")
    if a.chain:
        if a.file or a.glob or a.workstreams or a.kind or a.config or a.max_line_bytes is not None:
            ap.error("--chain takes only --max-bytes, --rules-file and --min-margin")
        return chain(a.chain, a.max_bytes if a.max_bytes is not None else CHAIN_LIMIT, a.rules_file, a.min_margin,
                     no_map(a.must_read) if a.must_read else "")
    settings = resume_settings(read_config(a.config, notes) if a.config else {}, notes)
    max_bytes, max_line_bytes = (settings["max_bytes"], settings["max_line_bytes"]) if kind == "resume" else LIMITS[kind]
    max_bytes = a.max_bytes if a.max_bytes is not None else max_bytes
    max_line_bytes = a.max_line_bytes if a.max_line_bytes is not None else max_line_bytes
    archive = archive_tool() if kind == "resume" else None

    if not (a.glob or a.workstreams or a.kind or len(a.file) > 1):
        if a.file:
            path = pathlib.Path(a.file[0])
        else:
            name = re.sub(r"[^A-Za-z0-9]", "-", str(pathlib.Path.cwd().resolve()))
            path = pathlib.Path.home() / ".claude" / "projects" / name / "memory" / "MEMORY.md"
        return legacy(path, max_bytes, a.top)

    targets, missing = list(a.file), []
    for pattern in a.glob:
        hits = sorted(p for p in glob.glob(pattern, recursive=True) if pathlib.Path(p).is_file())
        if not hits:
            missing.append(f"NO_MATCH {pattern}")
        targets += hits
    for registry in a.workstreams:
        if not pathlib.Path(registry).is_file():
            missing.append(f"NOT_FOUND {registry} (the workstreams file)")
            continue
        paths = workstream_paths(registry)
        if not paths:
            notes.append(f"{registry}: no RESUME_STATE path registered")
        targets += paths
    if not targets and not missing:
        ap.error("give --file, --glob or --workstreams")
    seen, over, checked, invalid = set(), 0, 0, []
    for target in targets:
        path = pathlib.Path(target)
        key = str(path.resolve()).lower() if path.exists() else str(path)
        if key in seen:
            continue
        seen.add(key)
        if not path.is_file():
            missing.append(f"NOT_FOUND {path}")
            continue
        raw = path.read_bytes()
        problem = unreadable(raw)
        if problem:
            invalid.append(f"{problem} {path}")
            continue
        facts, checked = measure(raw), checked + 1
        bad = over_limits(facts, max_bytes, max_line_bytes)
        over += bool(bad)
        line_limit = f" (limit {max_line_bytes})" if max_line_bytes is not None else ""
        movable = ""
        if archive is not None:
            try:
                movable = f", movable {archive.plan(raw, dict(settings, archive_done=archive.project_marks(path.resolve().parent)))['moved_bytes']} bytes"
            except UnicodeDecodeError:
                movable = ", movable ? (not UTF-8)"
        print(f"{'OVER' if bad else 'OK  '} {path}: {facts['bytes']} bytes (limit {max_bytes}), ~{facts['tokens']} tokens, "
              f"longest line {facts['longest_line']}: {facts['longest_bytes']} bytes{line_limit}{movable}"
              + (f"; over: {', '.join(bad)}" if bad else ""))
    for line in invalid + missing:
        print(line)
    for note in notes:
        print(f"  ~ {note}")
    if over:
        how = ("the work line moves old sections word for word to RESUME_HISTORY_<YYYYMMDD>.md beside the file with "
               "resume_archive.py (dry-run first, then --execute); the header, the current state, open items and recent "
               "sections stay (docs/06)") if kind == "resume" else "tidy per docs/09_memory.md"
        print(f"  ~ {how}")
    status = "OVER" if over else "INVALID" if invalid else "MISSING" if missing else "PASS"
    print(f"SIZE: {status} files={checked} over={over}" + (f" invalid={len(invalid)}" if invalid else "")
          + (f" missing={len(missing)}" if missing else ""))
    return 1 if over or invalid or missing else 0


if __name__ == "__main__":
    sys.exit(main())

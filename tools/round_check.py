"""Check the fix-round limit (lesson L-032): fix rounds go in sets of 3; before the 4th round of a defect (and after
every later set of 3) a root-cause study must be written, and the next set starts only after it.

RESUME_STATE holds one line per defect that has been fixed more than once:

  FIX_ROUNDS:
  - hair: round=4 set=2 study=ROOT_CAUSE_STUDY.md
  - material: round=2 set=1 study=NONE

  round   the fix round now being worked, counted from 1 over all sets (the study itself is not a round)
  set     (round - 1) // 3 + 1: rounds 1-3 are set 1, rounds 4-6 set 2, ...
  study   the study file (relative to the RESUME_STATE's folder), or NONE while still in set 1

From round 4 on, the study file must exist and hold a `## SET n` section (or `## <defect> SET n`) for every finished
set n, each with filled `WHERE:` (where the problem really is), `ALTERNATIVES:` (ready assets, other methods, a design
change) and `DECISION:` lines. A defect without a FIX_ROUNDS line is not checked; `FIX_ROUNDS: NONE` is fine.
2.3.0: each study section starts with a "test conditions vs reference conditions" table (a Markdown table, e.g.
`| item | test conditions | reference conditions |`, with at least one row filled in): a study that never compares how the
test ran with how the reference ran keeps fixing the wrong thing. A section without a filled table prints
`~ WARN NO_CONDITIONS_TABLE` (a warning, not a FAIL); whether the table compares those two is for the reviewer.
2.5.0: from the 2nd failed set on, the same worker trying again is not enough. The study section for SET 2 (and every
later set) names an independent diagnosis and its result: `DIAGNOSIS_BY:` (a different reviewer or model, read-only:
the diagnoser does not implement) and `DIAGNOSIS_RESULT:`. When the section also names `IMPLEMENTER:`, the two must
differ. Missing or the same prints `~ WARN NO_INDEPENDENT_DIAGNOSIS` (a warning, not a FAIL).
4.0.0 (P-RESEARCH): set 2 starts only after a C0 survey of how others solve it and what is already built (docs/06b).
From round 4 on, a defect prints `~ WARN NO_PRIOR_ART_BEFORE_SET2` (a warning, not a FAIL) unless a C0 is found: a
`## C0` section in the RESUME_STATE or the study file, a `PRIOR_ART:` / `RESEARCH:` line in the RESUME_STATE naming an
existing file, or a PRIOR_ART*.md beside the RESUME_STATE.

  round_check.py [--dir DIR]          every RESUME_STATE*.md in DIR (default: the current folder)
  round_check.py --resume FILE ...    these files

Prints OK / FAIL per defect and a last line `ROUNDS: PASS|FAIL files=n defects=n failed=n`; exit 1 on any FAIL or
when no RESUME_STATE is found. 3.0.0 (G2): an empty RESUME_STATE or one that is not UTF-8 text is FAIL (INVALID), not
"no FIX_ROUNDS field". Only reads. A project's guard_check runs it for each worktree (docs/06b).
4.0.0 (R-05, L-400-09): a candidate tried is a round. A FIX_ROUNDS line may list them: `candidates=a,b,c`; the round
counted is the larger of round= and the number of candidates (`~ WARN CANDIDATES_EXCEED_ROUNDS` when the list is
longer), so switching candidates never resets the count.
4.0.0 (R-05, DW6): rounds carry over from one work order to the next. A follow-up order or its RESUME_STATE says
`CONTINUES_ROUNDS_OF = <defect ID, ...>` (or NONE); `--across` reads several RESUME_STATE files, oldest first, and adds
up each defect's rounds:

  round_check.py --across OLD/RESUME_STATE.md NEW/        files, or folders holding RESUME_STATE*.md, oldest first

  a defect seen again in a later file that says CONTINUES_ROUNDS_OF for it: when its round= is higher than the total
  so far, the numbering went on and the total is that round (or the earlier total plus this file's candidates, when
  larger); otherwise the rounds are added (`~ WARN ROUNDS_NOT_CONTINUED`)
  a defect seen again in a later file that does not say it: the rounds are added and `~ WARN ROUNDS_RESET_SUSPECT`
  (a new order is not a new count)
CONTINUES_ROUNDS_OF is read from the RESUME_STATE or a WORK_ORDER*.md / WO-*.md in its folder (`:` or `=`). From a total
of 4 on, the study rule above applies to the total (the latest named study file): no study is FAIL, exit 1.
4.0.0 (cld ruling 3): the same --across check as a stop hook (the hook contract of tools/_runtime.py):

  round_check.py --hook stop [--config director_work.json] [--across PATH ...] [--hook-format exit2|json]

  stdin is the platform's stop event (one JSON object). The project root is the folder of --config (without it: the
  current folder); the --across paths are relative to it, oldest first (default: the root itself). A FAIL above (a
  4th round with no root-cause study) blocks the stop: `ROUND_GUARD: BLOCK ...` (exit 2 with the reason on stderr, or
  with --hook-format json the decision object), the same way stop_gate.py blocks; with stop_hook_active true in the
  input it was blocked once already, so it only reminds. No FAIL: `ROUND_GUARD: PASS ...`, exit 0. When it cannot
  judge (stdin not a JSON object, a bad config, no RESUME_STATE, a file missing or unreadable) it prints
  `ROUND_GUARD: INVALID <why>; not blocked` and exits 0: not a PASS.
"""
import argparse
import contextlib
import importlib.util
import io
import json
import pathlib
import re
import sys

SET_SIZE = 3
LINE = re.compile(r"^\s*-\s*(?P<defect>[^:]+?)\s*:\s*(?P<rest>.*)$")
FIELD = re.compile(r"\b(round|set|study|candidates)\s*=\s*(\S+)")
PLACEHOLDER = re.compile(r"<[^<>\n]+>")
C0_HEAD = re.compile(r"^#{2,3}[ \t]*C0(?![\w-])", re.M)  # 4.0.0: the C0 prior-art survey section
C0_LINE = re.compile(r"^[ \t]*(?:[-*][ \t]*)?(?:PRIOR_ART|RESEARCH)[ \t]*[:=][ \t]*`?([^`\s#|]+)", re.M)
CONTINUES = re.compile(r"^[ \t]*(?:[-*][ \t]*)?CONTINUES_ROUNDS_OF[ \t]*[:=][ \t]*(.*)$", re.M)  # 4.0.0 (R-05)


def fix_rounds(text):
    """(defect, fields, raw line) for each line of the FIX_ROUNDS list; None when the field is absent."""
    lines = text.splitlines()
    for i, line in enumerate(lines):
        m = re.match(r"^\s*FIX_ROUNDS\s*:\s*(.*)$", line)
        if not m:
            continue
        rows = []
        for item in lines[i + 1:]:
            if not item.strip():
                continue
            row = LINE.match(item)
            if not row:
                break
            rows.append((row.group("defect"), dict(FIELD.findall(row.group("rest"))), item.strip()))
        return rows if rows or m.group(1).strip().upper() != "NONE" else []
    return None


def study_sections(text, defect):
    """{set number: section text} of the study, for sections naming this defect or no defect."""
    out, current = {}, None
    for line in text.splitlines():
        m = re.match(r"^##\s+(?:(.+?)\s+)?SET\s+(\d+)\b", line, re.I)
        if m:
            name = (m.group(1) or "").strip()
            current = int(m.group(2)) if not name or name.lower() == defect.lower() else None
            if current is not None:
                out[current] = ""
            continue
        if line.startswith("## "):
            current = None
        elif current is not None:
            out[current] += line + "\n"
    return out


def filled_line(section, key):
    m = re.search(rf"^[ \t]*{key}[ \t]*:[ \t]*(.*)$", section, re.M)  # \s would run on into the next line
    value = m.group(1).strip() if m else ""
    return bool(value) and value not in ("...", "…", "NONE") and not PLACEHOLDER.search(value)


def tables_in(section):
    """KI-404: the heading lines of the tables a section has, for the Director to see whether one is the table that is asked for."""
    return "; ".join(m.group(1).strip()[:80] for m in list(re.finditer(r"(?m)^[ \t]*(\|[^\n]*)\n[ \t]*\|[-:| \t]+$", section))[:3])


def has_conditions_table(section):
    """True when the section holds a table of two columns or more with at least one row whose cells are all filled. What its headings say is
    for the reader (6.1.0, KI-515)."""
    for found in re.finditer(r"(?m)^[ \t]*\|[-:| \t]+\|[ \t]*$", section):
        for line in section[found.end():].splitlines()[1:]:
            if not line.strip().startswith("|"):
                break
            cells = line.strip().strip("|").split("|")
            if len(cells) > 1 and all(re.search(r"\w", c) and not PLACEHOLDER.search(c) for c in cells):
                return True
    return False


def line_value(section, key):
    m = re.search(rf"^[ \t]*{key}[ \t]*:[ \t]*(.*)$", section, re.M)
    return m.group(1).strip() if m else ""


def diagnosis_warnings(section, where):
    """2.5.0 (N2): after the 2nd failed set, an independent diagnosis (who, and what it found) must be on record."""
    empty = [k for k in ("DIAGNOSIS_BY", "DIAGNOSIS_RESULT") if not filled_line(section, k)]
    if empty:
        return [f"~ WARN NO_INDEPENDENT_DIAGNOSIS {where}: {', '.join(empty)} empty or missing (after the 2nd failed "
                "set, a different reviewer or model diagnoses read-only and writes what it found; it does not implement)"]
    by, implementer = line_value(section, "DIAGNOSIS_BY"), line_value(section, "IMPLEMENTER")
    if implementer and by.lower() == implementer.lower():
        return [f"~ WARN NO_INDEPENDENT_DIAGNOSIS {where}: DIAGNOSIS_BY is the IMPLEMENTER ({by}); the diagnosis must "
                "come from a different reviewer or model"]
    return []


def prior_art_found(text, folder):
    """4.0.0 (P-RESEARCH): whether this RESUME_STATE has a C0 survey: a `## C0` section, a `PRIOR_ART:` /
    `RESEARCH:` line naming an existing file (relative to the folder), or a PRIOR_ART*.md in the folder."""
    if C0_HEAD.search(text) or any(folder.glob("PRIOR_ART*.md")):
        return True
    for m in C0_LINE.finditer(text):
        path = pathlib.Path(m.group(1))
        if (path if path.is_absolute() else folder / path).is_file():
            return True
    return False


def check_defect(defect, fields, folder, c0=True):
    """c0 (4.0.0): whether a C0 survey was found for the RESUME_STATE; the study file's own `## C0` counts too."""
    problems = []
    try:
        rnd, st = int(fields.get("round", "")), int(fields.get("set", ""))
    except ValueError:
        return ["round= and set= must be numbers"]
    if rnd < 1 or st < 1:
        return ["round and set start at 1"]
    tried = candidate_count(fields)
    if tried > rnd:  # 4.0.0 (R-05, L-400-09): each candidate tried is a round, also when the line counts fewer
        problems.append(f"~ WARN CANDIDATES_EXCEED_ROUNDS {defect}: candidates={tried} but round={rnd}; switching "
                        f"candidates is a round each, so this is round {tried}")
        rnd = tried
    want = (rnd - 1) // SET_SIZE + 1
    if st != want:
        problems.append(f"round {rnd} belongs to set {want}, the line says set {st}")
    done = want - 1  # finished sets, each needing a study section
    study = fields.get("study", "")
    if done == 0:
        return problems
    path = (folder / study) if study and not pathlib.Path(study).is_absolute() else pathlib.Path(study or ".")
    if not c0 and not (path.is_file() and C0_HEAD.search(path.read_text(encoding="utf-8-sig", errors="replace"))):
        problems.append(f"~ WARN NO_PRIOR_ART_BEFORE_SET2 {defect}: round {rnd} is in set {want}, but no C0 survey was "
                        "found; before set 2, look at how others solve it and what is already built (`## C0`, or "
                        "`PRIOR_ART: <file>` in RESUME_STATE; templates/PRIOR_ART.md, docs/06b)")
    if not study or study.upper() == "NONE":
        return problems + [f"round {rnd} needs a root-cause study after set {done} (ROOT_CAUSE_STUDY.md); none is named"]
    if not path.is_file():
        return problems + [f"study file not found: {study}"]
    sections = study_sections(path.read_text(encoding="utf-8-sig", errors="replace"), defect)
    for n in range(1, done + 1):
        if n not in sections:
            problems.append(f"{study}: no `## SET {n}` section for the study after set {n}")
            continue
        empty = [k for k in ("WHERE", "ALTERNATIVES", "DECISION") if not filled_line(sections[n], k)]
        if empty:
            problems.append(f"{study} SET {n}: {', '.join(empty)} empty or missing")
        if n >= 2:
            problems += diagnosis_warnings(sections[n], f"{study} SET {n}")
        if not has_conditions_table(sections[n]):
            problems.append(f"~ WARN NO_CONDITIONS_TABLE {study} SET {n}: start the study with a `| item | test conditions "
                            "| reference conditions |` table (how the test ran vs how the reference ran)"
                            + (f"; tables found there: {tables_in(sections[n])}, with no row that is filled in"
                               if tables_in(sections[n]) else ""))
    return problems


def candidate_count(fields):
    """4.0.0 (R-05, L-400-09): how many candidates the `candidates=a,b,c` field lists (0 when absent or NONE)."""
    value = fields.get("candidates", "").strip("`")
    return 0 if not value or value.upper() == "NONE" else len([c for c in re.split(r"[,，]", value) if c.strip()])


def continues_of(text, folder):
    """4.0.0 (R-05): the defect IDs (lower case) whose rounds this RESUME_STATE carries on: CONTINUES_ROUNDS_OF in the
    file itself or in a WORK_ORDER*.md / WO-*.md in its folder. NONE or no line: an empty set."""
    sources = [text]
    for pattern in ("WORK_ORDER*.md", "WO-*.md"):
        sources += [p.read_text(encoding="utf-8-sig", errors="replace") for p in sorted(folder.glob(pattern))]
    ids = set()
    for source in sources:
        for m in CONTINUES.finditer(source):
            value = re.split(r"\s+#", m.group(1))[0]
            if PLACEHOLDER.search(value):  # the template's <...> is not an ID
                continue
            ids |= {v.strip("`").lower() for v in re.split(r"[,，\s]+", value) if v.strip("`")} - {"none"}
    return ids


def across_totals(files, notes):
    """4.0.0 (R-05, DW6): {defect key: entry} with each defect's rounds added up over the files, oldest first. An entry
    holds the defect name, the total, the parts (file, rounds) and the latest file's fields, folder and text."""
    totals = {}
    for f in files:
        text = f.read_text(encoding="utf-8-sig")
        carried = continues_of(text, f.parent)
        for defect, fields, raw in fix_rounds(text) or []:
            try:
                rnd = int(fields.get("round", ""))
            except ValueError:
                rnd = 0
            tried = candidate_count(fields)
            done = max(rnd, tried)
            key = defect.strip().lower()
            entry = totals.get(key)
            if entry is None:
                if key in carried:
                    notes.append(f"~ WARN ROUNDS_CARRY_UNKNOWN {f}: CONTINUES_ROUNDS_OF names {defect}, but no earlier "
                                 "file given to --across has it; give the earlier RESUME_STATE first")
                entry = totals[key] = {"name": defect, "total": done, "parts": []}
            elif key in carried and rnd > entry["total"]:  # the numbering went on from the earlier order
                entry["total"] = max(rnd, entry["total"] + tried)
            elif key in carried:
                entry["total"] += done
                notes.append(f"~ WARN ROUNDS_NOT_CONTINUED {f}: {defect} round={done} carries on "
                             f"{entry['total'] - done} earlier round(s) but starts its count again; counted as "
                             f"{entry['total']} (keep numbering from the earlier order)")
            else:
                entry["total"] += done
                notes.append(f"~ WARN ROUNDS_RESET_SUSPECT {f}: {defect} is also in "
                             f"{', '.join(str(p) for p, _ in entry['parts'])} and this file does not say "
                             f"CONTINUES_ROUNDS_OF = {defect}; a new order is not a new count, counted as {entry['total']}")
            entry["parts"].append((f, done))
            if fields.get("study", "").upper() not in ("", "NONE") or "fields" not in entry:
                entry.update(fields=dict(fields), folder=f.parent, text=text)
    return totals


def check_across(files):
    """4.0.0 (R-05, DW6): print one line per defect with its rounds added up over the files; returns (defects, failed)."""
    notes, failed = [], 0
    totals = across_totals(files, notes)
    for line in notes:
        print(line)
    for entry in totals.values():
        total = entry["total"]
        fields = dict(entry["fields"], round=str(max(total, 1)), set=str((max(total, 1) - 1) // SET_SIZE + 1))
        fields.pop("candidates", None)  # already counted in the total
        problems = check_defect(entry["name"], fields, entry["folder"], prior_art_found(entry["text"], entry["folder"]))
        hard = [p for p in problems if not p.startswith("~")]
        failed += bool(hard)
        parts = " + ".join(f"{p}:{n}" for p, n in entry["parts"])
        print(f"{'FAIL' if hard else 'OK  '} across {entry['name']}: rounds={total} set={fields['set']} ({parts})")
        for p in problems:
            print(p if p.startswith("~") else f"  - {p}")
    return len(totals), failed


def unreadable(path):
    """3.0.0 (G2): why a RESUME_STATE gives no result (empty, or not UTF-8 text), or None when it can be read."""
    raw = path.read_bytes()
    if not raw.strip():
        return "INVALID empty file: nothing to check"
    try:
        raw.decode("utf-8-sig")
    except UnicodeDecodeError as error:
        return f"INVALID not UTF-8 text ({error.reason} at byte {error.start}); save it as UTF-8 and run again"
    return None


def across_files(paths):
    """(files, problems) for --across: RESUME_STATE files, or folders holding RESUME_STATE*.md, in the given order."""
    files = []
    for p in paths:
        files += sorted(p.glob("RESUME_STATE*.md")) if p.is_dir() else [p]
    bad = [f"{f}: {'file not found' if not f.is_file() else unreadable(f)}" for f in files
           if not f.is_file() or unreadable(f)]
    return files, bad


def runtime():
    spec = importlib.util.spec_from_file_location("dw_runtime", pathlib.Path(__file__).with_name("_runtime.py"))
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def hook_stop(raw, config, paths, fmt):
    """4.0.0 (cld ruling 3): --hook stop. Blocks on a FAIL of the --across check, reminds when already blocked once,
    and prints INVALID (exit 0, never PASS) when it cannot judge."""
    rt = runtime()

    def invalid(why):
        return rt.hook_remind(f"ROUND_GUARD: INVALID {why}; not blocked")

    try:
        call = json.loads(raw) if raw.strip() else {}
    except ValueError:
        return invalid("stdin is not JSON")
    if not isinstance(call, dict):
        return invalid("stdin is not a JSON object")
    try:
        _, root = rt.load_runtime(config)
    except ValueError as error:
        return invalid(str(error))
    files, bad = across_files([root / p for p in paths] or [root])
    if not files or bad:
        return invalid("; ".join(bad) or f"no RESUME_STATE*.md in {root}")
    buf = io.StringIO()
    with contextlib.redirect_stdout(buf):
        defects, failed = check_across(files)
    if not failed:
        return rt.hook_remind(f"ROUND_GUARD: PASS files={len(files)} defects={defects}")
    why = " | ".join(line.strip() for line in buf.getvalue().splitlines() if line.startswith(("FAIL", "  - ")))
    if call.get("stop_hook_active") is True:
        return rt.hook_remind(f"ROUND_GUARD: REMIND (already blocked once) {why}")
    return rt.hook_block(f"ROUND_GUARD: BLOCK {why}; write the root-cause study (ROOT_CAUSE_STUDY.md) before the next "
                         "round", fmt)


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--dir", default=".", help="folder whose RESUME_STATE*.md files are checked (default: current)")
    ap.add_argument("--resume", nargs="+", default=[], metavar="FILE")
    ap.add_argument("--across", nargs="+", default=[], metavar="PATH", help="4.0.0 (R-05): RESUME_STATE files or folders "
                    "of consecutive work orders, oldest first; each defect's rounds are added up")
    ap.add_argument("--hook", choices=("stop",), help="4.0.0: run the --across check as a stop hook (stdin: the event)")
    ap.add_argument("--hook-format", choices=("exit2", "json"), default="exit2")
    ap.add_argument("--config", help="--hook: director_work.json; its folder is the project root")
    sys.stdout.reconfigure(encoding="utf-8")
    a = ap.parse_args(argv)
    if a.across and a.resume:
        ap.error("--across and --resume do not go together")
    if a.hook:
        return hook_stop(runtime().hook_text(), a.config, list(map(pathlib.Path, a.across)), a.hook_format)
    if a.across:
        files, bad = across_files(map(pathlib.Path, a.across))
        if not files or bad:
            print("\n".join(f"FAIL {b}" for b in bad) or "FAIL no RESUME_STATE*.md in the --across paths")
            print(f"ROUNDS: FAIL files={len(files)} defects=0 failed={len(bad) or 1} across=yes")
            return 1
        defects, failed = check_across(files)
        print(f"ROUNDS: {'FAIL' if failed else 'PASS'} files={len(files)} defects={defects} failed={failed} across=yes")
        return 1 if failed else 0
    files = [pathlib.Path(p) for p in a.resume] or sorted(pathlib.Path(a.dir).glob("RESUME_STATE*.md"))
    defects = failed = told = 0
    if not files:
        print(f"ROUNDS: FAIL no RESUME_STATE*.md in {a.dir}")
        return 1
    for f in files:
        if not f.is_file():
            failed += 1
            print(f"FAIL {f}: file not found")
            continue
        problem = unreadable(f)
        if problem:  # 3.0.0 (G2): a file that cannot be read gives no result, so it is never OK
            failed += 1
            print(f"FAIL {f}: {problem}")
            continue
        text = f.read_text(encoding="utf-8-sig")
        rows = fix_rounds(text)
        if rows is None:
            print(f"OK   {f}: no FIX_ROUNDS field")
            continue
        told += 1
        for defect, fields, raw in rows:
            defects += 1
            problems = check_defect(defect, fields, f.parent, prior_art_found(text, f.parent))
            hard = [p for p in problems if not p.startswith("~")]
            failed += bool(hard)
            print(f"{'FAIL' if hard else 'OK  '} {f}: {raw.lstrip('- ')}")
            for p in problems:
                print(p if p.startswith("~") else f"  - {p}")
    if not told and not failed:  # 6.0.0 (KI-411): no file says how many rounds, so nothing was looked at
        print(f"ROUNDS: NOT_CHECKED files={len(files)} defects=0: no file has a FIX_ROUNDS field")
        return 0
    print(f"ROUNDS: {'FAIL' if failed else 'PASS'} files={len(files)} defects={defects} failed={failed}")
    return 1 if failed else 0


if __name__ == "__main__":
    sys.exit(main())

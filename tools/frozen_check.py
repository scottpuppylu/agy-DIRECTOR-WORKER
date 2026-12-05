"""Check a frozen list (templates/FROZEN_LIST.md, 4.0.0 R-03 / DW5): what is frozen, and whether it was ever shown
to be correct.

Frozen means "must not change by accident"; it does not mean "verified correct". Each row of the list says which:

  | ID | <object: file, function, hash base> | <frozen on> | <decision> | CORRECTNESS | <evidence> |

  CORRECTNESS = VERIFIED              a DOMAIN_REVIEW or an independent oracle showed it right; the evidence column
                                      names the file(s), relative to the list's folder (or --root), and each exists.
                                      A DOMAIN_REVIEW*.md named as evidence must say VERDICT = PASS.
                                      Changing it still needs the freeze lifted first.
  CORRECTNESS = INHERITED_UNVERIFIED  taken over as it was, never verified (like a characterization test: it records
                                      what the program does now, not what is right). A fix that a domain review asks
                                      for may change it without lifting the freeze first, under a new version ID,
                                      written in the log and the decision register (DW5). Prints
                                      `~ WARN FROZEN_UNVERIFIED`.
  empty / no CORRECTNESS column       an older list: read as INHERITED_UNVERIFIED, with a WARN.

Columns are found by their header names (ID, the object, the date, the decision, CORRECTNESS, the evidence; Chinese
or English). Problems (exit 1): a missing column, an empty ID / object / decision, a repeated ID, a date that is not
YYYY-MM-DD, an unknown CORRECTNESS value, VERIFIED without evidence, evidence that does not exist, a DOMAIN_REVIEW
evidence that did not pass. The last line is
`FROZEN: PASS|FAIL rows=n verified=n unverified=n`. Exit 2: the list cannot be read or has no table. Only reads.

  frozen_check.py FROZEN_LIST.md [--root DIR]
"""
import argparse
import pathlib
import re
import sys

CORRECTNESS = ("VERIFIED", "INHERITED_UNVERIFIED")
COLUMNS = {"id": ("id",), "object": ("對象", "object", "item"), "date": ("凍結日期", "frozen on", "date"),
           "decision": ("凍結依據", "decision", "basis"), "correctness": ("correctness",),
           "evidence": ("驗證證據", "evidence")}
NONE_WORDS = ("", "NONE", "—", "-", "N/A")
DATE = re.compile(r"\d{4}-\d{2}-\d{2}")
PLACEHOLDER = re.compile(r"<[^<>\n]+>")


def cells(line):
    """The cells of a Markdown table row (`\\|` is a literal bar)."""
    line = line.strip()
    line = line[1:] if line.startswith("|") else line
    line = line[:-1] if line.endswith("|") and not line.endswith("\\|") else line
    return [c.strip().replace("\\|", "|") for c in re.split(r"(?<!\\)\|", line)]


def table(text):
    """(header cells, data rows) of the first table whose header names CORRECTNESS or the frozen object; ([], [])."""
    lines = text.splitlines()
    for n, line in enumerate(lines):
        if line.lstrip().startswith("|") and re.search(r"correctness|對象|凍結", line, re.I):
            rows = []
            for row in lines[n + 1:]:
                if not row.lstrip().startswith("|"):
                    break
                got = cells(row)
                if not all(re.fullmatch(r"[\s:\-]*", c) for c in got):
                    rows.append(got)
            return cells(line), rows
    return [], []


def column_map(head):
    """{field: index} of the header cells; a field's names are matched as words at the start of a cell."""
    found = {}
    for field, names in COLUMNS.items():
        for i, cell in enumerate(head):
            low = cell.casefold()
            if any(low == name or low.startswith(name + " ") or low.startswith(name + "（") or low.startswith(name + "(")
                   for name in names) and i not in found.values():
                found[field] = i
                break
    return found


def evidence_paths(cell):
    """The file names in an evidence cell: backtick spans if any, else the words split on spaces, commas, semicolons."""
    spans = re.findall(r"`([^`]+)`", cell)
    return spans or [w for w in re.split(r"[\s,;，；、]+", cell) if w]


def check_list(path, root=None):
    """(problems, warnings, counts) for one frozen list; counts = {"rows", "verified", "unverified"}.
    Raises ValueError when the file has no frozen table."""
    text = pathlib.Path(path).read_text(encoding="utf-8-sig")
    head, rows = table(text)
    if not head:
        raise ValueError("no frozen table (a header naming CORRECTNESS or 對象)")
    where = column_map(head)
    root = pathlib.Path(root) if root else pathlib.Path(path).resolve().parent
    problems, warnings = [], []
    counts = {"rows": 0, "verified": 0, "unverified": 0}
    missing = [f for f in COLUMNS if f not in where and f != "correctness"]
    if missing:
        problems.append(f"FROZEN_FORMAT: the table has no column for {', '.join(missing)} "
                        "(templates/FROZEN_LIST.md)")
    if "correctness" not in where:
        warnings.append("WARN FROZEN_NO_CORRECTNESS: the table has no CORRECTNESS column; every row is read as "
                        "INHERITED_UNVERIFIED (4.0.0: add the column)")
    seen = set()

    def cell(row, field):
        i = where.get(field)
        return row[i].strip() if i is not None and i < len(row) else ""

    for row in rows:
        ident = cell(row, "id") or "(no ID)"
        counts["rows"] += 1
        if ident == "(no ID)" or PLACEHOLDER.search(ident):
            problems.append(f"FROZEN_FORMAT {ident}: ID empty")
        elif ident in seen:
            problems.append(f"FROZEN_FORMAT {ident}: listed twice")
        seen.add(ident)
        for field, name in (("object", "object"), ("decision", "decision")):
            if field in where and (not cell(row, field) or PLACEHOLDER.search(cell(row, field))):
                problems.append(f"FROZEN_FORMAT {ident}: {name} empty")
        if "date" in where and not DATE.fullmatch(cell(row, "date")):
            problems.append(f"FROZEN_FORMAT {ident}: frozen date must be YYYY-MM-DD, got {cell(row, 'date') or 'empty'}")
        value = cell(row, "correctness").upper() if "correctness" in where else ""
        if value and value not in CORRECTNESS:
            problems.append(f"FROZEN_CORRECTNESS {ident}: CORRECTNESS must be {' or '.join(CORRECTNESS)}, got {value}")
            continue
        if not value and "correctness" in where:
            warnings.append(f"WARN FROZEN_CORRECTNESS_EMPTY {ident}: CORRECTNESS empty, read as INHERITED_UNVERIFIED")
        if value == "VERIFIED":
            counts["verified"] += 1
            evidence = cell(row, "evidence")
            if evidence.upper() in NONE_WORDS or PLACEHOLDER.search(evidence):
                problems.append(f"FROZEN_EVIDENCE {ident}: VERIFIED needs the DOMAIN_REVIEW or oracle file in the "
                                "evidence column")
                continue
            for name in evidence_paths(evidence):
                file = root / name
                if not file.is_file():
                    problems.append(f"FROZEN_EVIDENCE {ident}: evidence {name} not found under {root.name or root}")
                elif file.name.upper().startswith("DOMAIN_REVIEW"):
                    review = file.read_text(encoding="utf-8-sig", errors="replace")
                    verdict = re.search(r"^[ \t]*VERDICT[ \t]*=[ \t]*(\S+)", review, re.M)
                    if not verdict or verdict.group(1).upper() != "PASS":
                        problems.append(f"FROZEN_EVIDENCE {ident}: {name} does not say VERDICT = PASS")
        else:
            counts["unverified"] += 1
            warnings.append(f"WARN FROZEN_UNVERIFIED {ident}: frozen but never verified; it only must not change by "
                            "accident, and a domain review may fix it under a new version ID (docs/07 5a)")
    return problems, warnings, counts


def main(argv=None):
    sys.stdout.reconfigure(encoding="utf-8")  # before parse_args: --help prints during parsing
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("list", help="the frozen list (FROZEN_LIST.md)")
    ap.add_argument("--root", help="folder the evidence paths are relative to (default: the list's folder)")
    a = ap.parse_args(argv)
    path = pathlib.Path(a.list)
    try:
        problems, warnings, counts = check_list(path, a.root)
    except (OSError, UnicodeDecodeError, ValueError) as error:
        reason = error if type(error) is ValueError else "cannot be read as UTF-8 text"
        print(f"FAIL {path.name}: {reason}")
        print("FROZEN: FAIL rows=0 verified=0 unverified=0")
        return 2
    for p in problems:
        print(f"  - ✗ {p}")
    for w in warnings:
        print(f"  ~ {w}")
    print(f"FROZEN: {'FAIL' if problems else 'PASS'} rows={counts['rows']} verified={counts['verified']} "
          f"unverified={counts['unverified']}")
    return 1 if problems else 0


if __name__ == "__main__":
    try:
        sys.exit(main())
    except KeyboardInterrupt:
        sys.exit(130)
    except Exception as error:  # the top level hides tracebacks; the problem is still reported
        print(f"FAIL frozen_check: internal error ({type(error).__name__})")
        sys.exit(2)

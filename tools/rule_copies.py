#!/usr/bin/env python3
"""rule_copies.py - when the PO relaxes or overturns a rule, list every copy of it and check the old row is closed.

5.0.0 (KI-175). docs/02 and templates/DECISION_REGISTER.md section E say: when the PO relaxes or overturns a rule,
search every copy of it in code, docs, orders and memory, change them all at once, and mark the old register row
`SUPERSEDED_BY <new ID>`. Done by hand, one copy is always missed and the old rule keeps blocking.

  python -I -X utf8 rule_copies.py RULE-07 [--term "TEXT" ...] [--root DIR ...] [--register DECISION_REGISTER.md]
                                   [--new RULE-12]

Searches every text file under each --root (default: the current folder; .git, node_modules, __pycache__ and
_archive are skipped) for the rule ID and each --term (case-insensitive), and prints one line per hit:
`COPY <file>:<line>` (the line itself is not printed). Add the memory folder or other repositories with more --root.

With --register: the register row whose first cell is the rule ID must carry `SUPERSEDED_BY <ID>` (with --new: that
ID) -> otherwise `MISSING SUPERSEDED_BY <rule> in <register>`. Copies outside the register are listed, not judged:
whether each one still says the old rule is for the person making the change to read.

5.0.0 C2A (C1A ruling 29): the copies are also compared by content. Each hit line is normalised (lower case; the
rule ID, the --term phrases, list / table / markdown marks and punctuation taken out; blanks squeezed) and hashed;
lines with fewer than 8 letters left only mention the rule and are not compared. When the compared copies give more
than one hash: `WARN COPIES_DIFFER versions=n` and one `  VERSION <hash> <file>:<line>` per copy, so the person
sees which copies say something else. A warning only: the exit code does not change.

Last line `RULE_COPIES: OK|FAIL rule=<ID> copies=n files=n`; exit 0 OK, 1 the register row is not closed, 2 input.
"""
import hashlib
import argparse
import os
import pathlib
import re
import sys

TEXT = {".md", ".txt", ".json", ".jsonl", ".yaml", ".yml", ".toml", ".py", ".ps1", ".sh", ".cfg", ".ini", ".html"}
SKIP_DIRS = {".git", "node_modules", "__pycache__", "_archive", ".venv", "venv"}

BLOCK_RULES = [
    {"id": "SUPERSEDED_BY", "purpose": "a relaxed rule's old register row says what replaced it, so nobody applies "
     "the old rule again", "why_not_remind": "the old row still reads as ACTIVE; the next worker obeys it and the "
     "PO's relaxation is silently undone", "negatives": [
         "| RULE-07 | 2026-12-01 | x | TASTE_OR_PHASE | r | s | PO | end | SUPERSEDED_BY RULE-12 |",
         "| **RULE-07** | | | | | | | | 已放寬 SUPERSEDED_BY RULE-12 |",
         "| RULE-07 | | SUPERSEDED_BY DD-031 (PO-104) | | | | | | ACTIVE |"]},
]


def false_block_probe(rule_id, negative):
    """True when the check RULE_ID would stop the register row NEGATIVE (for RULE-07)."""
    if rule_id != "SUPERSEDED_BY":
        raise KeyError(rule_id)
    return row_reason([negative], "RULE-07", None, "register") is not None


def text_files(root):
    for base, dirs, files in os.walk(root):
        dirs[:] = sorted(d for d in dirs if d not in SKIP_DIRS)
        for name in sorted(files):
            path = pathlib.Path(base) / name
            if path.suffix.lower() in TEXT:
                yield path


def find_copies(roots, words):
    pattern = re.compile("|".join(re.escape(w) for w in words), re.I)
    hits = []
    for root in roots:
        for path in text_files(root):
            try:
                lines = path.read_text(encoding="utf-8-sig").splitlines()
            except (OSError, UnicodeError):
                continue
            hits += [(path, n, line) for n, line in enumerate(lines, 1) if pattern.search(line)]
    return hits


def normalised(line, words):
    """The text of a copy with the rule's own names, markup and punctuation taken out (5.0.0 C1A ruling 29)."""
    text = line.lower()
    for word in sorted(words, key=len, reverse=True):
        text = text.replace(word.lower(), " ")
    text = re.sub(r"^\s*(?:[-*+>]|\d+[.)])\s+", " ", text)
    text = re.sub(r"[^\w\s]|_", " ", text)
    return " ".join(text.split())


def versions(hits, words):
    """{hash: [(path, line number)]} of the copies that say something (8+ letters once normalised)."""
    found = {}
    for path, n, line in hits:
        text = normalised(line, words)
        if len(text.replace(" ", "")) >= 8:
            found.setdefault(hashlib.sha256(text.encode("utf-8")).hexdigest()[:10], []).append((path, n))
    return found


def register_closed(register, rule, new):
    """None when the row is closed, else the reason."""
    return row_reason(register.read_text(encoding="utf-8-sig").splitlines(), rule, new, register.name)


def row_reason(lines, rule, new, name):
    rows = [line for line in lines if re.match(rf"^\|\s*\**{re.escape(rule)}\**\s*\|", line)]
    if not rows:
        return f"no row for {rule} in {name}"
    m = re.search(r"SUPERSEDED_BY\s+([A-Za-z]+-\d+)", rows[-1])
    if not m:
        return f"SUPERSEDED_BY {rule} in {name}: the row has no SUPERSEDED_BY <new ID>"
    if new and m.group(1) != new:
        return f"SUPERSEDED_BY {rule} in {name}: names {m.group(1)}, not {new}"
    return None


def nothing_checked(name, why, folder=None):
    """6.0.0 (KI-411): the last line and exit code 3 when nothing was looked at (_runtime.py): never a pass."""
    import importlib.util  # noqa: PLC0415
    spec = importlib.util.spec_from_file_location("dw_runtime", pathlib.Path(__file__).with_name("_runtime.py"))
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module.nothing_checked(name, why, folder)


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("rule", help="the rule ID being relaxed (RULE-07, DD-016, G51 ...)")
    ap.add_argument("--term", action="append", default=[], help="another phrase of the rule to search (repeatable)")
    ap.add_argument("--root", action="append", default=[], help="folder to search (repeatable; default: .)")
    ap.add_argument("--register", help="DECISION_REGISTER.md whose row for the rule must say SUPERSEDED_BY")
    ap.add_argument("--new", help="with --register: the ID the row must name")
    a = ap.parse_args(argv)
    sys.stdout.reconfigure(encoding="utf-8")
    roots = [pathlib.Path(r) for r in (a.root or ["."])]
    missing = [str(r) for r in roots if not r.is_dir()]
    if missing or (a.register and not pathlib.Path(a.register).is_file()):
        print(f"RULE_COPIES: NOT_RUN not found: {', '.join(missing) or a.register}")
        return 2
    hits = find_copies(roots, [a.rule] + a.term)
    for path, n, _ in hits:
        print(f"COPY {path.as_posix()}:{n}")
    kinds = versions(hits, [a.rule] + a.term)
    if len(kinds) > 1:
        print(f"WARN COPIES_DIFFER versions={len(kinds)} (C1A ruling 29): the copies below do not say the same thing; "
              "read each and change the ones that still state the old rule")
        for digest, places in sorted(kinds.items(), key=lambda kv: (-len(kv[1]), kv[0])):
            for path, n in places:
                print(f"  VERSION {digest} {path.as_posix()}:{n}")
    if not hits and not a.register:
        return nothing_checked("RULE_COPIES", f"rule={a.rule} copies=0: nothing here names it; is the ID right?", roots[0])
    reason = register_closed(pathlib.Path(a.register), a.rule, a.new) if a.register else None
    if reason:
        print(f"MISSING {reason}")
    print(f"RULE_COPIES: {'FAIL' if reason else 'OK'} rule={a.rule} copies={len(hits)} "
          f"files={len(set(p for p, _, _ in hits))}")
    return 1 if reason else 0


if __name__ == "__main__":
    sys.exit(main())

"""Check the G lesson numbers of docs/10_lessons_learned.md (5.0.0, KI-050 / KI-051 / KI-052): docs/10 is the one
place G numbers are given out, each number belongs to one lesson, every unused number below the highest is declared
as a gap, and an intake record names the same G number for a lesson as docs/10 does.

  python -I -X utf8 tools/lesson_ids_check.py [--docs docs/10_lessons_learned.md]
  python -I -X utf8 tools/lesson_ids_check.py --next                 # the next free number (highest + 1)
  python -I -X utf8 tools/lesson_ids_check.py --inbox FILE [FILE ...]  # an intake record against docs/10

What docs/10 holds (section `G 編號（單一來源）`):

  156. **<lesson> (G-22).** ...                          a numbered lesson owns the G number in its `（G-NN）`
  空號：G-01、G-02、G-03                                  declared gaps (`G-01～G-05` ranges too)
  收件對照：教訓 18 → G-19、教訓 21 → G-22               an intake lesson number and the G number it got

Problems (exit 1): LESSON_ID_DUP (one G number owned by two lessons), LESSON_ID_GAP_UNDECLARED (a number below the
highest that no lesson owns and the gap line does not list), LESSON_ID_GAP_USED (a declared gap a lesson owns),
LESSON_ID_MAP_UNOWNED (the intake table points at a number no lesson owns), LESSON_ID_NO_GAP_LINE (no `空號：` line).
With --inbox, per line of the record that names one intake lesson and one G number: INBOX_ID_MISMATCH (docs/10 gives
that lesson another number), INBOX_GAP_ID (a declared gap), INBOX_UNKNOWN_ID (a number docs/10 does not have).
Last line `LESSON_IDS: PASS|FAIL owned= gaps= max= next=`; exit 0 / 1, 2 when a file cannot be read. Read only.

Why a script of its own: the existing ADR / lesson-numbering linters (adrs-core lint, mdbook-lint's ADR rules, rumdl
MD080, log4brains) number one file per record in English Markdown; docs/10 is one Chinese numbered list with gap and
intake-mapping lines, and DW tools stay standard-library only.
"""
import argparse
import pathlib
import re
import sys

DOCS = pathlib.Path(__file__).resolve().parent.parent / "docs" / "10_lessons_learned.md"
ENTRY = re.compile(r"^(\d+)\. \*\*")
OWN = re.compile(r"（G-(\d{2,})）")
GID = re.compile(r"G-(\d{2,})")
RANGE = re.compile(r"G-(\d{2,})\s*[～~]\s*G?-?(\d{2,})")
LESSON = re.compile(r"教訓\s*(\d+)")
MAP = re.compile(r"教訓\s*(\d+)\s*→\s*G-(\d{2,})")


def gid(number):
    return f"G-{number:02d}"


def parse(text):
    """{"owned": {G number: [entry numbers]}, "gaps": set or None, "map": {lesson: G number}}"""
    owned, gaps, mapping = {}, None, {}
    for line in re.split(r"\r\n|\r|\n", text):
        entry = ENTRY.match(line)
        if entry:
            for number in OWN.findall(line):
                owned.setdefault(int(number), []).append(int(entry.group(1)))
            continue
        if line.startswith("空號："):
            gaps = set() if gaps is None else gaps
            rest = line
            for start, end in RANGE.findall(line):
                gaps.update(range(int(start), int(end) + 1))
            rest = RANGE.sub("", rest)
            gaps.update(int(n) for n in GID.findall(rest))
        elif line.startswith("收件對照："):
            mapping.update({int(lesson): int(number) for lesson, number in MAP.findall(line)})
    return {"owned": owned, "gaps": gaps, "map": mapping}


def check_docs(ids):
    problems = []
    owned, gaps, mapping = ids["owned"], ids["gaps"], ids["map"]
    for number, entries in sorted(owned.items()):
        if len(entries) > 1:
            problems.append(f"LESSON_ID_DUP {gid(number)} is owned by lessons {', '.join(map(str, entries))}")
    if gaps is None:
        problems.append("LESSON_ID_NO_GAP_LINE no `空號：` line; list the unused numbers below the highest")
        gaps = set()
    top = max(owned, default=0)
    for number in range(1, top + 1):
        if number not in owned and number not in gaps:
            problems.append(f"LESSON_ID_GAP_UNDECLARED {gid(number)} is not owned by any lesson and not on the "
                            "`空號：` line")
    for number in sorted(gaps & set(owned)):
        problems.append(f"LESSON_ID_GAP_USED {gid(number)} is on the `空號：` line but lesson "
                        f"{owned[number][0]} owns it")
    for lesson, number in sorted(mapping.items()):
        if number not in owned:
            problems.append(f"LESSON_ID_MAP_UNOWNED 教訓 {lesson} → {gid(number)}: no lesson owns {gid(number)}")
    return problems


def check_inbox(name, text, ids):
    problems = []
    gaps = ids["gaps"] or set()
    for lineno, line in enumerate(re.split(r"\r\n|\r|\n", text), 1):
        numbers = sorted({int(n) for n in GID.findall(line)})
        for number in numbers:
            if number in gaps:
                problems.append(f"INBOX_GAP_ID {name}:{lineno} names {gid(number)}, a declared gap in docs/10")
            elif number not in ids["owned"]:
                problems.append(f"INBOX_UNKNOWN_ID {name}:{lineno} names {gid(number)}, which docs/10 does not have")
        lessons = sorted({int(n) for n in LESSON.findall(line)})
        if len(lessons) == 1 and len(numbers) == 1:
            want = ids["map"].get(lessons[0])
            if want is not None and want != numbers[0]:
                problems.append(f"INBOX_ID_MISMATCH {name}:{lineno} 教訓 {lessons[0]} is {gid(want)} in docs/10, "
                                f"the record says {gid(numbers[0])}")
    return problems


def read(path):
    try:
        return pathlib.Path(path).read_text(encoding="utf-8")
    except (OSError, UnicodeDecodeError) as error:
        print(f"LESSON_IDS: cannot read {path}: {type(error).__name__}: {error}")
        return None


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--docs", default=str(DOCS), help="docs/10_lessons_learned.md")
    parser.add_argument("--next", action="store_true", help="print the next free G number")
    parser.add_argument("--inbox", nargs="+", default=[], metavar="FILE", help="intake records to check")
    args = parser.parse_args(argv)
    text = read(args.docs)
    if text is None:
        return 2
    ids = parse(text)
    problems = check_docs(ids)
    for path in args.inbox:
        record = read(path)
        if record is None:
            return 2
        problems += check_inbox(pathlib.Path(path).name, record, ids)
    for problem in problems:
        print(f"FAIL {problem}")
    top = max(ids["owned"], default=0)
    if args.next:
        print(f"NEXT: {gid(top + 1)}")
    print(f"LESSON_IDS: {'FAIL' if problems else 'PASS'} owned={len(ids['owned'])} gaps={len(ids['gaps'] or ())} "
          f"max={gid(top)} next={gid(top + 1)}")
    return 1 if problems else 0


if __name__ == "__main__":
    try:
        sys.exit(main())
    except KeyboardInterrupt:
        sys.exit(130)

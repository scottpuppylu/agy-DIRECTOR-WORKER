#!/usr/bin/env python3
"""Guard claims (5.0.0, KI-186): does each guard the docs promise have a test that really triggers it?

  python -I -X utf8 tools/guard_claims.py [--repo REPO] [--claims FILE]

tools/GUARD_CLAIMS.json (schema dw-guard-claims/1) names the documented guard sections ("sections": file + heading)
and maps every claim in them to the selftest checks that trigger it:

  {"id": "GC-01", "file": "docs/14_user_guide.md", "row": "情況|AI 要讀密碼檔…",       a table row: 表頭第一格|該列第一格
   "tests": [{"test": "test_hook_rules", "check": "secret deny message names the next step"}]}
  {"id": "GC-30", "file": "docs/14_user_guide.md", "text": "同一呼叫第 5 次**擋**",    a sentence: text inside the section
   "tests": [...], "doc_says": ["…"]}                                                   doc_says: words the claim must keep
  {"id": "GC-40", "file": "…", "row": "落差|WSL2 sandbox 範本", "unmapped": "reason"}  no program behaviour to trigger

Problems (exit 1):
  CLAIM_ROW_UNMAPPED  a table body row of a section, or a section line with a **bold** claim, has no entry
  CLAIM_STALE         an entry's row or text is no longer in its file (the docs changed: update the entry)
  CLAIM_TEST          a named test is not in tools/selftest.py, is not called in main(), or has no check( / expect(
                      whose name holds the `check` text (the claim must be asserted, not only mentioned)
  CLAIM_ENTRY         an entry with no id, a duplicate id, neither tests nor unmapped, or both; a `rewritten` entry
                      (5.0.0 C3L5B: the docs were changed to say there is no guard) with no doc_says words
  CLAIM_SAYS          a doc_says phrase is missing from the claim's row or line (L-079: the docs say what the code does)
Entries with `unmapped` are listed as UNMAPPED lines (reported, not failing): a statement or a decision not to build
something has no behaviour a test can trigger. Last line `GUARD_CLAIMS: PASS|FAIL claims=N tested=T unmapped=U
problems=P`; a project's installed tools/ (INSTALL_MANIFEST.json, no PURPOSE.md) has no docs, so there a NOTE line names the
documents whose words were not compared, and the entries and their tests are checked; exit 0 PASS, 1 a problem, 2 cannot run (no claims file, no selftest, a section heading not found).
Standard library only.
"""
import argparse
import json
import pathlib
import re
import sys

HERE = pathlib.Path(__file__).resolve().parent
SCHEMA = "dw-guard-claims/1"
BOLD = re.compile(r"\*\*[^*]+\*\*")
CALL = re.compile(r"\b(?:check|expect)\(\s*f?[\"']")


class CannotRun(Exception):
    pass


def _cells(line):
    return [c.strip() for c in line.strip().strip("|").split("|")]


def _is_sep(line):
    s = line.strip()
    return s.startswith("|") and set(s) <= set("|-: ")


def section(text, heading):
    """The lines of `## heading` up to the next `## ` heading (code fences skipped): [(line number, text)]."""
    lines = text.split("\n")
    start = next((i for i, l in enumerate(lines) if l.strip() == heading.strip()), None)
    if start is None:
        return None
    out, fence = [], False
    for i in range(start + 1, len(lines)):
        line = lines[i]
        if line.startswith("## "):
            break
        if line.strip().startswith("```"):
            fence = not fence
            continue
        if not fence:
            out.append((i + 1, line))
    return out


def claim_units(lines):
    """[(kind, key, line number, text)]: table body rows keyed 表頭第一格|列第一格, and prose lines with **bold**."""
    units, header = [], None
    for n, (number, line) in enumerate(lines):
        s = line.strip()
        if s.startswith("|"):
            if _is_sep(s):
                continue
            nxt = lines[n + 1][1] if n + 1 < len(lines) else ""
            if _is_sep(nxt):
                header = _cells(s)[0]
                continue
            units.append(("row", f"{header}|{_cells(s)[0]}", number, s))
        else:
            header = None if s else header
            if BOLD.search(s) and not s.startswith("#") and not s.startswith("<"):
                units.append(("text", None, number, s))
    return units


def selftest_index(path):
    """({test name: body}, main() source)."""
    try:
        src = pathlib.Path(path).read_text(encoding="utf-8")
    except OSError as error:
        raise CannotRun(f"cannot read {path}: {error}")
    bodies = {m.group(1): m.group(0) for m in re.finditer(r"^def (test_\w+)\(.*?(?=^def |\Z)", src, re.M | re.S)}
    cut = src.rfind("\ndef main(")
    main = src[cut:] if cut >= 0 else ""
    for extra in sorted(pathlib.Path(path).parent.glob("selftests/test_*.py")):  # 6.0.0: main() runs every group of these files
        more = {m.group(1): m.group(0) for m in re.finditer(r"^def (test_\w+)\(.*?(?=^def |\Z)", extra.read_text(encoding="utf-8"), re.M | re.S)}
        bodies.update(more)
        main += "".join(f"\n{name}" for name in more)
    return bodies, main


def asserted(body, text):
    """Is `text` part of the name of a check( / expect( call (not commented out) in this test body?"""
    for m in CALL.finditer(body):
        if "#" in body[body.rfind("\n", 0, m.start()) + 1:m.start()]:
            continue  # a commented-out check asserts nothing
        name = body[m.end():m.end() + 400]
        quote = body[m.end() - 1]
        name = name.split(quote, 1)[0]
        if text in name:
            return True
    return False


def load(repo, claims_path=None):
    path = pathlib.Path(claims_path) if claims_path else pathlib.Path(repo) / "tools" / "GUARD_CLAIMS.json"
    try:
        data = json.loads(path.read_text(encoding="utf-8-sig"))
    except (OSError, ValueError) as error:
        raise CannotRun(f"cannot read {path.as_posix()}: {error}")
    if not isinstance(data, dict) or data.get("schema") != SCHEMA or not isinstance(data.get("claims"), list):
        raise CannotRun(f"{path.as_posix()}: not {SCHEMA} (schema, sections, claims)")
    return data


def not_installed(repo, claims_path=None):
    """The documents of the claims that an installation does not have: REPO is the copy a project installed (its record is there, the rule pack's own files are not)."""
    repo = pathlib.Path(repo)
    if not (repo / "tools" / "INSTALL_MANIFEST.json").is_file() or (repo / "PURPOSE.md").is_file():
        return []
    data = load(repo, claims_path)
    return sorted({f for c in [*data["claims"], *(data.get("sections") or [])] if isinstance(c, dict) for f in [str(c.get("file") or "")] if f and not f.startswith("tools/")})


def note(without):
    return f"claims: {'、'.join(without)} 不會裝到專案裡，所以沒有比對文件的字；每一條對到的測試照樣查"


def check(repo, claims_path=None, selftest=None):
    """(problems, unmapped lines, counts). Raises CannotRun."""
    repo = pathlib.Path(repo)
    data, without = load(repo, claims_path), not_installed(repo, claims_path)
    bodies, main = selftest_index(selftest or repo / "tools" / "selftest.py")
    problems, unmapped, texts = [], [], {}
    claims = [c for c in data["claims"] if isinstance(c, dict)]
    seen = set()
    for c in claims:
        cid = c.get("id")
        if not cid or cid in seen:
            problems.append(f"CLAIM_ENTRY {cid or '(no id)'}: {'duplicate id' if cid else 'no id'}")
        seen.add(cid)
        if c.get("rewritten") and not c.get("doc_says"):
            problems.append(f"CLAIM_ENTRY {cid}: rewritten needs doc_says (the words that say there is no guard)")
        if bool(c.get("tests")) == bool(c.get("unmapped")):
            problems.append(f"CLAIM_ENTRY {cid}: give either tests or unmapped (a reason), not {'both' if c.get('tests') else 'neither'}")
        file = c.get("file") or ""
        if file in without:
            texts[file] = None
            continue
        if file not in texts:
            try:
                texts[file] = (repo / file).read_text(encoding="utf-8-sig")
            except OSError:
                texts[file] = None
        if texts[file] is None:
            problems.append(f"CLAIM_STALE {cid}: {file or '(no file)'} cannot be read")
    units_by_file = {}
    for s in data.get("sections") or []:
        file, heading = s.get("file", ""), s.get("heading", "")
        if file in without:
            continue
        text = texts.get(file)
        if text is None:
            try:
                text = texts[file] = (repo / file).read_text(encoding="utf-8-sig")
            except OSError as error:
                raise CannotRun(f"section file {file}: {error}")
        lines = section(text, heading)
        if lines is None:
            raise CannotRun(f"{file}: heading {heading!r} not found (update sections in GUARD_CLAIMS.json)")
        units_by_file.setdefault(file, []).extend(claim_units(lines))
    for c in claims:
        cid, file = c.get("id"), c.get("file") or ""
        text = texts.get(file)
        if text is None and file not in without:
            continue
        units, where = units_by_file.get(file, []), None
        if text is None:
            pass
        elif c.get("row"):
            hits = [u for u in units if u[0] == "row" and u[1] == c["row"]]
            if len(hits) != 1:
                problems.append(f"CLAIM_STALE {cid}: row {c['row']!r} {'not found' if not hits else 'found twice'} in {file}")
                continue
            where = hits[0][3]
        elif c.get("text"):
            if c["text"] not in text:
                problems.append(f"CLAIM_STALE {cid}: text {c['text'][:60]!r} not found in {file}")
                continue
            where = next(l for l in text.split("\n") if c["text"] in l)
        else:
            problems.append(f"CLAIM_ENTRY {cid}: give row or text")
            continue
        for phrase in c.get("doc_says") or []:
            if where is not None and phrase not in where:
                problems.append(f"CLAIM_SAYS {cid}: {phrase!r} is not in the claim any more ({file})")
        for t in c.get("tests") or []:
            name, words = (t or {}).get("test", ""), (t or {}).get("check", "")
            if name not in bodies:
                problems.append(f"CLAIM_TEST {cid}: {name or '(no test)'} is not in tools/selftest.py")
            elif not re.search(r"\b" + re.escape(name) + r"\b", main):
                problems.append(f"CLAIM_TEST {cid}: {name} is not called in main()")
            elif not words or not asserted(bodies[name], words):
                problems.append(f"CLAIM_TEST {cid}: {name} has no check named {words[:60]!r}")
        if c.get("unmapped"):
            unmapped.append(f"UNMAPPED {cid} {(c.get('row') or c.get('text') or '')[:60]}: {c['unmapped']}"
                            + (" [rewritten: the docs say so]" if c.get("rewritten") else ""))
    for file, units in units_by_file.items():
        mine = [c for c in claims if (c.get("file") or "") == file]
        rows = {c.get("row") for c in mine if c.get("row")}
        phrases = [c["text"] for c in mine if c.get("text")]
        for kind, key, number, line in units:
            if kind == "row" and key not in rows:
                problems.append(f"CLAIM_ROW_UNMAPPED {file}:{number} row {key!r}: add an entry to GUARD_CLAIMS.json")
            elif kind == "text" and not any(p in line for p in phrases):
                problems.append(f"CLAIM_ROW_UNMAPPED {file}:{number} {line[:50]!r}: add an entry (text) to GUARD_CLAIMS.json")
    tested = sum(1 for c in claims if c.get("tests"))
    return problems, unmapped, {"claims": len(claims), "tested": tested, "unmapped": len(unmapped)}


def main(argv=None):
    sys.stdout.reconfigure(encoding="utf-8", errors="backslashreplace")
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--repo", default=str(HERE.parent), help="the rules checkout (default: the folder above tools/)")
    ap.add_argument("--claims", help="the claims file (default: REPO/tools/GUARD_CLAIMS.json)")
    a = ap.parse_args(argv)
    try:
        problems, unmapped, n = check(a.repo, a.claims)
    except CannotRun as error:
        print(f"guard_claims: {error}")
        print("GUARD_CLAIMS: FAIL (cannot run)")
        return 2
    without = not_installed(a.repo, a.claims)
    if without:
        print(f"NOTE {note(without)}")
    for line in problems:
        print(line)
    for line in unmapped:
        print(line)
    print(f"GUARD_CLAIMS: {'FAIL' if problems else 'PASS'} claims={n['claims']} tested={n['tested']} "
          f"unmapped={n['unmapped']} problems={len(problems)}")
    return 1 if problems else 0


if __name__ == "__main__":
    raise SystemExit(main())

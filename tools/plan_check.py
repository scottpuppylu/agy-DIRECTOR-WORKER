"""Check a release plan (templates/PLAN.md, 5.0.0): every item states where it stands on the anti-repeat index, no
open known issue is silently dropped, and the research the plan rests on is listed.

A plan item is a table row whose first cell is a work-order ID (default `WO-<n>[-<n>...]`, --item-pattern), in a
table whose first header is the item column (WO, 工單, work order, ID, 項目, item). Columns are found by header names:
AR (the anti-repeat stance), KI (the known issues it carries), files (可能動到的檔 / files).

  ① AR      each item cites at least one anti-repeat entry (AR-<n>). No AR column, an empty cell or no AR-<n>: FAIL
            PLAN_NO_AR. Only entry IDs, with or without the field `違反：否|是`, and nothing on where it stands (一致 / 取代): FAIL
            PLAN_AR_NO_STANCE. A clause (split on ； ; 。) `取代 AR-<n>` / `supersedes AR-<n>` with nothing written beside it, in
            any words, FAIL PLAN_SUPERSEDE_NO_REASON, unless it points at an item that wrote it: `同 WO-10 取代 AR-031` / `same as WO-10`
            (WO-10 matches WO-410-10 when only one item ends in -10). A cell in words of its own,
            with neither 一致 nor 取代: FAIL PLAN_AR_READ until the Director has read it and said so (consent.py READ_AND_GO, plan_words). What
            a cell adds to its form is printed as `~ READ PLAN_AR`. With --index, an AR entry that is not in the index: FAIL
            PLAN_AR_UNKNOWN; superseding (or 違反：是) an entry whose 範圍 says 地基 needs the user's own words (使用者：「…」), else FAIL
            PLAN_FOUNDATION_NO_WORDS (6.0.0 KI-420). Without --index or --ledger what was not looked at is a NOT_CHECKED
            line. The violation field `違反：否|是` / `violates: no|yes`: missing `~ WARN
            PLAN_NO_VIOLATION_FIELD`; `是` needs the new ruling after it (→ text, a DD-<n> or a file; `同上` / `same as
            above` takes the last ruling given above it), else FAIL PLAN_VIOLATION_NO_RULING; a ruling without a decision ID is
            `~ WARN PLAN_VIOLATION_RULING_PENDING`.
  ② KI      with --ledger (KNOWN_ISSUES.md, known_issues_check.py's format), every open or reset-to-open row must be
            carried by an item (its KI column; `KI-032～KI-040` is a range) or listed in the plan's disposition
            section (a heading with 處置 / disposition) on a line with a reason and a decision ID (DD-<n>,
            --decision-pattern). Neither: FAIL PLAN_DROPS_OPEN_KI. Listed there without a decision ID: FAIL
            PLAN_DISPOSITION_NO_DECISION. Notes: `~ WARN PLAN_KI_OWNER_MISMATCH` (the ledger's owner is not the item
            that carries it), `~ WARN PLAN_KI_UNKNOWN` (an item names a KI the ledger does not have),
            `~ WARN PLAN_ITEM_TOO_MANY_KI` (more than --max-ki, default 12, on one item: split it).
  ③ research the plan has a research coverage section (a heading with 研究覆蓋 / research coverage) with a table of
            research files (column 研究檔 / file / research) and how far each was read (column 讀完狀態 / 狀態 /
            status: READ, PARTIAL or MISSING). No section or no rows: FAIL PLAN_NO_RESEARCH_COVERAGE. A row without
            one of the three words: FAIL PLAN_RESEARCH_BAD_STATUS. A file (in backticks) that does not exist: FAIL
            PLAN_RESEARCH_FILE_MISSING; it is looked up relative to the plan's folder, each folder above it and each
            --root; `docs/10` matches docs/10_*.md; a bare name after a path in the same cell is in that path's folder
            (`tools/a.py`、`b.py` is tools/b.py). MISSING rows are not looked up. PARTIAL and MISSING rows say how
            they are handled (anything beside the word or the file's name, or 處理 / handling / → in the row), else FAIL
            PLAN_RESEARCH_NO_HANDLING. A row naming no file: `~ WARN PLAN_RESEARCH_ROW_NO_FILE`. With --index: the
            files under an index heading with 研究檔 / research files must each be in the plan's table (same file
            name), else FAIL PLAN_RESEARCH_NOT_COVERED.
  ④ old     with --old-plan, each item of the old plan is an item of this plan, or is on a line of this plan's old
            commitments section (a heading with 舊承諾 / old commitments) with an item of this plan or a decision ID.
            Neither: FAIL PLAN_DROPS_OLD_ITEM.

Also FAIL: a repeated item ID (PLAN_DUPLICATE_ITEM). The last line is
`PLAN: PASS|FAIL items=n ar=n open_ki=n carried=n disposed=n research=n`. Exit 2: the plan cannot be read or has no
item table. Only reads.

  plan_check.py PLAN.md [--ledger KNOWN_ISSUES.md] [--index ANTI_REPEAT_INDEX.md] [--old-plan OLD_PLAN.md]
                [--root DIR ...] [--item-pattern RE] [--decision-pattern RE] [--max-ki N]
"""
import argparse
import importlib.util
import pathlib
import re
import sys

ITEM = r"WO-\d+(?:-\d+)*"
DECISION = r"DD-\d+"
ITEM_HEADS = ("wo", "工單", "work order", "id", "項目", "item")
COLUMNS = {"ar": ("ar", "防重犯", "anti-repeat"), "ki": ("ki", "known issues", "已知問題"),
           "files": ("可能動到的檔", "files", "檔案")}
RESEARCH_COLUMNS = {"file": ("研究檔", "file", "files", "research", "研究"), "status": ("讀完狀態", "狀態", "status")}
SUPERSEDE = ("取代", "supersede", "supersedes", "replaces")
FORM = re.compile(r"一致|取代|consistent(?: with)?|supersedes?|replaces", re.I)  # the two forms templates/PLAN.md gives
STATUS_WORDS = ("READ", "PARTIAL", "MISSING")
HANDLING = ("處理", "handling", "handled", "→", "->")
NONE_WORDS = ("", "—", "-", "–", "n/a", "none", "無", "沒有")
KI_RANGE = re.compile(r"KI-(\d+)\s*[～~–—]\s*(?:KI-)?(\d+)")
KI_ID = re.compile(r"KI-(\d+)")
AR_ID = re.compile(r"AR-\d+")


def ki_tool():
    """known_issues_check.py next to this file: one Markdown table reader and one ledger format."""
    spec = importlib.util.spec_from_file_location("dw_known_issues_check",
                                                  pathlib.Path(__file__).with_name("known_issues_check.py"))
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


KI = ki_tool()


def plain(cell):
    return re.sub(r"[*`]", "", cell).strip()


def ki_ids(text):
    """KI IDs in a text, ranges expanded: `KI-032～KI-040` and `KI-143～148` are nine and six IDs."""
    found, spans = [], []
    for m in KI_RANGE.finditer(text):
        width, lo, hi = len(m.group(1)), int(m.group(1)), int(m.group(2))
        if lo <= hi <= lo + 500:
            found += [f"KI-{n:0{width}d}" for n in range(lo, hi + 1)]
            spans.append(m.span())
    for m in KI_ID.finditer(text):
        if not any(a <= m.start() < b for a, b in spans):
            found.append(f"KI-{m.group(1)}")
    out = []
    for k in found:
        if k not in out:
            out.append(k)
    return out


def sections(text, words):
    """The text under each heading that contains one of the words, up to the next heading of the same or a higher
    level: [(heading line number, [(line number, line), ...])]."""
    lines, out = text.splitlines(), []
    for n, line in enumerate(lines):
        m = re.match(r"^(#{1,6})\s+(.*)$", line)
        if m and any(w in m.group(2).lower() for w in words):
            level, body = len(m.group(1)), []
            for k in range(n + 1, len(lines)):
                h = re.match(r"^(#{1,6})\s", lines[k])
                if h and len(h.group(1)) <= level:
                    break
                body.append((k + 1, lines[k]))
            out.append((n + 1, body))
    return out


def items(text, pattern):
    """[{id, line, ar, ki, files, has_ar, has_ki, row}] of every plan item, in plan order."""
    out = []
    for head, rows in KI.tables(text):
        if not head or KI.header_name(head[0]) not in ITEM_HEADS:
            continue
        cols = KI.column_map(head, COLUMNS)
        for line, got in rows:
            ident = plain(got[0]) if got else ""
            if not re.fullmatch(pattern, ident):
                continue
            item = {"id": ident, "line": line, "row": " | ".join(got), "has_ar": "ar" in cols, "has_ki": "ki" in cols}
            for key in COLUMNS:
                item[key] = got[cols[key]].strip() if key in cols and cols[key] < len(got) else ""
            out.append(item)
    return out


def resolve(ref, ids):
    """The item a short reference points at: the same ID, or the one item whose ID ends in the reference's
    number part (WO-10 -> WO-410-10)."""
    if ref in ids:
        return ref
    tail = ref.split("-", 1)[1] if "-" in ref else ref
    hits = [i for i in ids if i.endswith("-" + tail) and i.split("-", 1)[0] == ref.split("-", 1)[0]]
    return hits[0] if len(hits) == 1 else None


def clauses(cell):
    return [c.strip() for c in re.split(r"[；;。\n]", cell) if c.strip()]


def has(text, words):
    low = text.lower()
    return any(w in low for w in words)


def own_words(clause):
    """What a clause of an AR cell says besides the entries, the form, a pointer to another item, brackets and the violation field."""
    text = re.sub(r"(?:違反|violat\w*)\s*[:：].*", "", clause, flags=re.I)
    text = re.sub(r"[（(][^（）()]*[）)]|AR-\d+(?:.{1,5}?AR-\d+)*|(?:同|same as|as in)\s*[A-Za-z]+-\d+(?:-\d+)*", " ", text, flags=re.I)
    text = FORM.sub(" ", text).strip(" 、，,：:；;。.-—")
    return text if len(re.findall(r"\w", text)) > 1 else ""


def reasoned_supersedes(cell):
    """The AR entries an AR cell supersedes with a reason in the same clause."""
    found = set()
    for clause in clauses(cell):
        if has(clause, SUPERSEDE) and own_words(clause):
            found |= set(AR_ID.findall(clause))
    return found


def index_ars(text):
    """AR entries defined in the index: the first cell of a table row."""
    found = set()
    for _, rows in KI.tables(text):
        for _, got in rows:
            if got and re.fullmatch(r"AR-\d+", plain(got[0])):
                found.add(plain(got[0]))
    return found


def index_count(text):
    """6.0.0 (KI-420): (entries, table rows that are no entry, in tables no other section of the index has)."""
    count = other = 0
    for head, rows in KI.tables(text):
        if head and re.search(r"違反|使用者原話|violat", " ".join(plain(c) for c in head), re.I):
            continue
        for _, got in rows:
            if got and any(plain(c) for c in got):
                hit = bool(re.fullmatch(r"AR-\d+", plain(got[0])))
                count, other = count + hit, other + (not hit)
    return count, other


def foundation_ars(text):
    """6.0.0 (KI-420): the entries whose 範圍 cell says 地基 (or foundation): only the user's own words take their place."""
    found = set()
    for head, rows in KI.tables(text):
        at = next((n for n, c in enumerate(head) if plain(c).lower() in ("範圍", "層級", "scope")), None)
        found |= {plain(got[0]) for _, got in rows if at is not None and len(got) > at and re.search("地基|foundation", got[at], re.I)}
    return found


def violation(cell):
    """(None | 'no' | 'yes', the text after the yes)."""
    m = re.search(r"(違反|violat\w*)\s*[:：]\s*(否|是|no|yes)", cell, re.I)
    if not m:
        return None, ""
    return ("yes" if m.group(2).lower() in ("是", "yes") else "no"), cell[m.end():]


def check_ar(plan_items, index, decision, problems, warnings, foundation=()):
    ids = [i["id"] for i in plan_items]
    by_id = {i["id"]: i for i in plan_items}
    cited = set()
    previous_ruling = None
    for item in plan_items:
        where = f"{item['id']} (line {item['line']})"
        cell = item["ar"]
        refs = AR_ID.findall(cell)
        cited |= set(refs)
        if not item["has_ar"]:
            problems.append(f"PLAN_NO_AR {where}: the table has no AR column; write 一致 AR-<n> or 取代 AR-<n>，因為…")
            continue
        if plain(cell).lower() in NONE_WORDS or not refs:
            problems.append(f"PLAN_NO_AR {where}: the AR cell cites no AR-<n> entry ({plain(cell)[:60] or 'empty'})")
        elif not FORM.search(cell) and not own_words(cell):
            problems.append(f"PLAN_AR_NO_STANCE {where}: only entry IDs; write 一致 AR-<n> (consistent) or 取代 AR-<n>，<why> (supersedes)")
        elif own_words(cell) and not FORM.search(cell):  # 6.1.0 (KI-515): only the Director can tell; it stops until he has read it
            problems.append(f"PLAN_AR_READ {where}: {plain(cell)[:200]}（寫 `一致 AR-<n>` 或 `取代 AR-<n>，<為什麼>`，或總監讀過、記下來）")
        elif any(own_words(c) for c in clauses(cell)):
            warnings.append(f"READ PLAN_AR {where}: {plain(cell)[:200]}（照舊還是推翻、理由夠不夠，程式沒有判斷）")
        for clause in clauses(cell):
            if not has(clause, SUPERSEDE) or own_words(clause):
                continue
            pointer = re.search(r"(?:同|same as|as in)\s*(" + r"[A-Za-z]+-\d+(?:-\d+)*" + r")", clause, re.I)
            target = resolve(pointer.group(1), ids) if pointer else None
            wanted = set(AR_ID.findall(clause))
            if target and target != item["id"] and wanted and wanted <= reasoned_supersedes(by_id[target]["ar"]):
                continue
            why = (f"it points at {pointer.group(1)}, which gives no reason for {', '.join(sorted(wanted)) or 'it'}"
                   if pointer else "no reason in the same clause (取代 AR-<n>，<why>)")
            problems.append(f"PLAN_SUPERSEDE_NO_REASON {where}: `{clause[:70]}`: {why}")
        for clause in clauses(cell) if foundation else []:
            hit = foundation & set(AR_ID.findall(clause)) if has(clause, SUPERSEDE) or violation(cell)[0] == "yes" else set()
            if hit and not re.search(r"使用者[^「『\"“]*[「『\"“][^」』\"”]+[」』\"”]|\buser\b[^\"“]*[\"“][^\"”]+[\"”]", cell, re.I):
                problems.append(f"PLAN_FOUNDATION_NO_WORDS {where}: {', '.join(sorted(hit))} 是地基，不能只寫理由；寫上使用者怎麼說的（使用者：「原話」），"
                                "沒說過就先問他")
        if index is not None:
            for ref in sorted(set(refs) - index, key=lambda r: int(r[3:])):
                problems.append(f"PLAN_AR_UNKNOWN {where}: {ref} is not in the anti-repeat index")
        kind, after = violation(cell)
        if kind is None:
            if refs:
                warnings.append(f"WARN PLAN_NO_VIOLATION_FIELD {where}: write 違反：否 or 違反：是 → <new ruling>")
            continue
        if kind == "yes":
            text = after.strip(" ：:；;")
            if re.match(r"^(→|->)?\s*(同上|same as above)", text, re.I):
                ruling = previous_ruling
            elif re.search(r"(→|->)\s*\S", text) or re.search(decision, text) or KI.path_tokens(text):
                ruling = text
            else:
                ruling = None
            if not ruling:
                problems.append(f"PLAN_VIOLATION_NO_RULING {where}: 違反：是 needs the new ruling after it "
                                "(→ <ruling>, a decision ID or a file)")
                continue
            if not re.search(decision, ruling):
                warnings.append(f"WARN PLAN_VIOLATION_RULING_PENDING {where}: the ruling has no decision ID yet")
            previous_ruling = ruling
    return cited


def check_ki(plan_items, ledger_rows, plan_text, decision, max_ki, problems, warnings):
    carried = {}
    for item in plan_items:
        names = ki_ids(item["ki"] if item["has_ki"] else item["row"])
        for k in names:
            carried.setdefault(k, item["id"])
        if len(names) > max_ki:
            warnings.append(f"WARN PLAN_ITEM_TOO_MANY_KI {item['id']}: {len(names)} known issues on one item "
                            f"(more than {max_ki}); split it")
    disposed, undecided = set(), {}
    for _, body in sections(plan_text, ("處置", "disposition")):
        for line, text in body:
            names = ki_ids(text)
            if not names:
                continue
            reason = re.sub(r"KI-\d+|" + decision + r"|[|\s、,，;；:：*`~～\-–—()（）]", "", text)
            for k in names:
                if re.search(decision, text) and reason:
                    disposed.add(k)
                else:
                    undecided.setdefault(k, line)
    known = {r["id"] for r in ledger_rows}
    open_rows = [r for r in ledger_rows if r["kind"] in ("open", "reset")]
    n_carried = n_disposed = 0
    for row in open_rows:
        k = row["id"]
        if k in carried:
            n_carried += 1
            owners = re.findall(r"[A-Za-z]+-\d+(?:-\d+)*", row["owner"])
            if owners and carried[k] not in owners:
                warnings.append(f"WARN PLAN_KI_OWNER_MISMATCH {k}: the ledger owner is {', '.join(owners)}, "
                                f"the plan carries it in {carried[k]}")
        elif k in disposed:
            n_disposed += 1
        elif k in undecided:
            problems.append(f"PLAN_DISPOSITION_NO_DECISION {k}: listed in the disposition section (line "
                            f"{undecided[k]}) without a reason and a decision ID")
        else:
            problems.append(f"PLAN_DROPS_OPEN_KI {k} ({row['status'] or 'open'}, owner {row['owner'] or 'none'}): "
                            "no plan item carries it and the disposition section does not list it with a decision ID")
    for k in sorted(set(carried) - known):
        warnings.append(f"WARN PLAN_KI_UNKNOWN {k} ({carried[k]}): the ledger has no such row")
    return len(open_rows), n_carried, n_disposed


def find_file(token, bases):
    token = token.rstrip("/")
    for base in bases:
        path = base / token
        if path.exists():
            return path
        parent, name = path.parent, path.name
        if not re.search(r"\.[A-Za-z0-9]{1,5}$", name) and parent.is_dir():
            try:
                if any(p.name.startswith(name) for p in parent.iterdir()):
                    return parent
            except OSError:
                continue
    return None


def research_files(cell):
    """Backticked paths of a cell; a bare name takes the folder of the path before it in the same cell."""
    out, folder = [], ""
    for token in re.findall(r"`([^`]+)`", cell):
        token = re.sub(r":[\d,\-]+$", "", token.strip().replace("\\", "/"))
        if not token or " " in token or not ("/" in token or re.search(r"\.[A-Za-z0-9]{1,5}$", token)):
            continue
        if "/" in token:
            folder = token.rsplit("/", 1)[0] + "/"
            out.append(token)
        else:
            out.append(folder + token)
    return out


def check_research(plan_path, plan_text, index_text, roots, problems, warnings):
    found = sections(plan_text, ("研究覆蓋", "research coverage"))
    rows = []
    for _, body in found:
        text = "\n".join(line for _, line in body)
        offset = body[0][0] - 1 if body else 0
        for head, table in KI.tables(text):
            cols = KI.column_map(head, RESEARCH_COLUMNS)
            if {"file", "status"} <= set(cols):
                rows += [(line + offset, got, cols) for line, got in table]
    if not rows:
        problems.append("PLAN_NO_RESEARCH_COVERAGE: no research coverage section (a heading with 研究覆蓋 / research "
                        "coverage) with a table of research files and READ / PARTIAL / MISSING")
        return 0, []
    bases = [plan_path.parent.resolve()] + list(plan_path.parent.resolve().parents) + \
        [pathlib.Path(r).resolve() for r in roots]
    listed = []
    for line, got, cols in rows:
        file_cell = got[cols["file"]] if cols["file"] < len(got) else ""
        status = got[cols["status"]] if cols["status"] < len(got) else ""
        word = next((w for w in STATUS_WORDS if re.search(r"\b" + w + r"\b", status.upper())), None)
        files = research_files(file_cell)
        listed += files
        where = f"line {line}"
        if not word:
            problems.append(f"PLAN_RESEARCH_BAD_STATUS {where}: write READ, PARTIAL or MISSING ({plain(status)[:40]})")
        if not files:
            warnings.append(f"WARN PLAN_RESEARCH_ROW_NO_FILE {where}: the row names no file in backticks")
        if word != "MISSING":
            for token in files:
                if find_file(token, bases) is None:
                    problems.append(f"PLAN_RESEARCH_FILE_MISSING {where}: {token} is not in the plan's folder, a "
                                    "folder above it or a --root")
        if word in ("PARTIAL", "MISSING"):
            note = re.search(r"\w", status.upper().replace(word, "", 1) + re.sub(r"`[^`]*`", "", file_cell)) is not None
            if not note and not has(" | ".join(got), HANDLING):
                problems.append(f"PLAN_RESEARCH_NO_HANDLING {where}: a {word} row says how it is handled "
                                "(a note after the word, or 處理 / handling)")
    if index_text is not None:
        names = {pathlib.PurePosixPath(t).name for t in listed}
        for _, body in sections(index_text, ("研究檔", "research files")):
            for line, text in body:
                for token in research_files(text):
                    if pathlib.PurePosixPath(token).name not in names:
                        problems.append(f"PLAN_RESEARCH_NOT_COVERED {token}: the index lists it as research (line "
                                        f"{line}); the plan's research coverage does not")
    return len(rows), listed


def check_old(old_text, plan_items, plan_text, pattern, decision, problems):
    ids = {i["id"] for i in plan_items}
    lines = [text for _, body in sections(plan_text, ("舊承諾", "old commitment")) for _, text in body]
    for old in items(old_text, pattern):
        if old["id"] in ids:
            continue
        hit = [t for t in lines if re.search(r"(?<![\w-])" + re.escape(old["id"]) + r"(?![\w-])", t)]
        mapped = any(re.search(decision, t) or any(re.search(r"(?<![\w-])" + re.escape(i) + r"(?![\w-])", t)
                                                   for i in ids) for t in hit)
        if not mapped:
            problems.append(f"PLAN_DROPS_OLD_ITEM {old['id']}: not an item of this plan and not mapped in its old "
                            "commitments section to an item or a decision ID")


def check_plan(path, ledger=None, index=None, old_plan=None, roots=(), pattern=ITEM, decision=DECISION, max_ki=12):
    """(problems, warnings, counts). ValueError when the plan has no item table."""
    path = pathlib.Path(path)
    text = path.read_text(encoding="utf-8")
    plan_items = items(text, pattern)
    if not plan_items:
        raise ValueError(f"no plan item table (a table whose first column is the item, rows `{pattern}`)")
    problems, warnings = [], []
    seen = set()
    for item in plan_items:
        if item["id"] in seen:
            problems.append(f"PLAN_DUPLICATE_ITEM {item['id']} (line {item['line']})")
        seen.add(item["id"])
    index_text = pathlib.Path(index).read_text(encoding="utf-8") if index else None
    cited = check_ar(plan_items, index_ars(index_text) if index_text is not None else None, decision,
                     problems, warnings, foundation_ars(index_text) if index_text is not None else set())
    if index is None and cited:  # 6.0.0 (KI-420): said, not silent
        warnings.append(f"NOT_CHECKED AR: 沒有給防重犯索引，引用的 {len(cited)} 條 AR 有沒有這一條，沒有查。加 --index ANTI_REPEAT_INDEX.md")
    counts = {"items": len(plan_items), "ar": len(cited), "open_ki": 0, "carried": 0, "disposed": 0, "research": 0}
    if ledger:
        rows = KI.read_rows(pathlib.Path(ledger).read_text(encoding="utf-8"))
        if not rows:
            raise ValueError(f"{pathlib.Path(ledger).name} has no ledger table")
        counts["open_ki"], counts["carried"], counts["disposed"] = check_ki(plan_items, rows, text, decision, max_ki,
                                                                            problems, warnings)
    else:
        warnings.append("NOT_CHECKED KI: 沒有給已知問題總表，有沒有漏掉還沒結的問題，沒有查。加 --ledger KNOWN_ISSUES.md")  # KI-420
        for item in plan_items:
            n = len(ki_ids(item["ki"] if item["has_ki"] else item["row"]))
            if n > max_ki:
                warnings.append(f"WARN PLAN_ITEM_TOO_MANY_KI {item['id']}: {n} known issues on one item "
                                f"(more than {max_ki}); split it")
    counts["research"], _ = check_research(path, text, index_text, roots, problems, warnings)
    if old_plan:
        check_old(pathlib.Path(old_plan).read_text(encoding="utf-8"), plan_items, text, pattern, decision, problems)
    left, said = read_by_director(path, text, problems)
    return left, warnings + said, counts


def read_by_director(path, text, problems):
    """6.1.0 (KI-515): (what still stops, notes): an AR cell in words of its own goes once the Director read it and kept one line why (consent.py
    READ_AND_GO, plan_words), bound to the lines themselves: a changed cell is read again."""
    lines, picked = text.splitlines(), [p for p in problems if p.startswith("PLAN_AR_READ ")]
    at = [int(n) for p in picked for n in re.findall(r"\(line (\d+)\)", p.split("：")[0])[:1]]
    plain_of = {re.sub(r"\s*\(line \d+\)", "", p, count=1): p for p in picked}
    spec = importlib.util.spec_from_file_location("dw_runtime", pathlib.Path(__file__).with_name("_runtime.py"))
    runtime = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(runtime)
    left, said = runtime.director_read("plan_words", path.resolve().parent, list(plain_of), None, "\n".join(lines[n - 1] for n in at))
    return [p for p in problems if p not in picked or left], said


def main(argv=None):
    sys.stdout.reconfigure(encoding="utf-8")  # before parse_args: --help prints during parsing
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("plan", help="the plan (PLAN.md)")
    ap.add_argument("--ledger", help="the known-issues ledger: every open row must be carried or disposed")
    ap.add_argument("--index", help="the anti-repeat index: cited AR entries must be in it; its research files listed")
    ap.add_argument("--old-plan", help="the plan this one replaces: each of its items must be carried or mapped")
    ap.add_argument("--root", action="append", default=[], metavar="DIR",
                    help="another folder research files are relative to")
    ap.add_argument("--item-pattern", default=ITEM, help=f"regular expression of an item ID (default {ITEM})")
    ap.add_argument("--decision-pattern", default=DECISION,
                    help=f"regular expression of a decision ID (default {DECISION})")
    ap.add_argument("--max-ki", type=int, default=12, help="known issues on one item before a WARN (default 12)")
    a = ap.parse_args(argv)
    path = pathlib.Path(a.plan)
    try:
        problems, warnings, counts = check_plan(path, a.ledger, a.index, a.old_plan, a.root, a.item_pattern,
                                                a.decision_pattern, a.max_ki)
    except (OSError, UnicodeDecodeError, ValueError) as error:
        reason = error if type(error) is ValueError else f"cannot be read as UTF-8 text ({type(error).__name__})"
        print(f"FAIL {path.name}: {reason}")
        print("PLAN: FAIL items=0 ar=0 open_ki=0 carried=0 disposed=0 research=0")
        return 2
    print(f"{'FAIL' if problems else 'OK  '} {path.name}")
    for p in problems:
        print(f"  - {p}")
    for w in warnings:
        print(f"  ~ {w}")
    loose = ([f"{counts['ar']} 條引用的結論沒有對過（給 --index）"] if counts["ar"] and not a.index else []) + (
        ["已知問題沒有對過（給 --ledger）"] if not a.ledger else [])
    if loose:  # 6.0.0 (KI-411): a number in the last line is not a check
        print("NOT_CHECKED PLAN: " + "；".join(loose))
    print(f"PLAN: {'FAIL' if problems else 'PASS'} items={counts['items']} ar={counts['ar']} "
          f"open_ki={counts['open_ki']} carried={counts['carried']} disposed={counts['disposed']} "
          f"research={counts['research']}")
    return 1 if problems else 0


if __name__ == "__main__":
    try:
        sys.exit(main())
    except KeyboardInterrupt:
        sys.exit(130)
    except Exception as error:  # the top level hides tracebacks; the problem is still reported
        print(f"FAIL plan_check: internal error ({type(error).__name__})")
        sys.exit(2)

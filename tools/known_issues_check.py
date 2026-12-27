"""Check a known-issues ledger (templates/KNOWN_ISSUES.md, 5.0.0): every open problem has an owner work order, and
nothing is marked done, dropped or waiting without something that can be checked.

One ledger holds every known problem of a release. A table row of the ledger is one problem:

  | ID | <problem> | <layer> | <source> | <severity> | <owner> | <status> | <evidence> | <anti-repeat entries> |

Columns are found by their header names (Chinese or English: ID; 問題 / issue; 變體層 / layer; 來源 / source;
嚴重度 / severity; 負責工單 / owner; 狀態 / status; 證據 / evidence; 相關防重犯條目 / anti-repeat). Only tables with an
ID, an owner and a status column are read; other tables of the file are left alone. Text in brackets after a status
is a note: `open（waiting for a decision）` is open.

  owner     each item (split on 、 , ; ，；) is a work-order ID (default `WO-<n>[-<n>...]`, --owner-pattern). A person,
            "later", "to check" or an empty cell: FAIL KI_UNOWNED / KI_OWNER_NOT_WO.
  status    open; done / done-with-evidence; reset-to-open (it was marked done without evidence: still open, the order
            still has to finish it). Won't do, waiting and deferred (不做, 等資料, 延後, wontfix, waiting, deferred) are
            not closures by themselves: they need a decision ID in the evidence cell (default `DD-<n>`,
            --decision-pattern), else FAIL KI_CLOSED_NO_DECISION. Anything else: FAIL KI_BAD_STATUS.
  evidence  of a done row, at least one item that can be found:
              a commit (7-40 hex digits with a digit in it): it must exist in
                the repo of the row's layer (--repo DIR for the base layer, --repo LAYER=DIR for others; layer base,
                基板, 全部 or all is the base repo). No repo for the layer: counted, `~ WARN KI_COMMIT_UNVERIFIED`.
              a test name `test_...`: it must be in --registry (REGRESSIONS.json) or defined in a repo's
                tools/selftest.py or adapters/*/selftest*.py (5.0.0 C4B T3: also an indented unittest method
                `def test_...(self)` or `async def`); with neither given it is counted with
                `~ WARN KI_TEST_UNVERIFIED`.
                All digits (5354888) is tried as a commit too (5.0.0, KI-224): found in a repo of the layer it counts
                and is compared like any commit; a number that is no commit there (a date, a count) is skipped, and
                with no repo it is skipped unless the word "commit" is in front of it.
              a file (a name ending in .md .txt .log .json .jsonl .py .sh .yml .yaml .csv .toml .ps1): it must exist,
                relative to the ledger's folder, a --root, a --repo or the current folder, or in tools/selftests of one of
                them (6.0.0: new tests live there). A brace list is expanded first, the way a shell does
                (5.0.0, KI-224): `run_{red,green}.log` names run_red.log and run_green.log, and each must exist.
              a run ID (8 or more digits in a cell that says "run"): counted, `~ WARN KI_RUN_ID_UNVERIFIED`.
            A named item that cannot be found: FAIL KI_EVIDENCE_NOT_FOUND. Nothing found at all: FAIL
            KI_DONE_NO_EVIDENCE, the row must be reset to reset-to-open. A done row without a test name:
            `~ WARN KI_DONE_NO_TEST` (FAIL with --strict): a fixed problem keeps a regression test.
  target    a commit found in a repo must change a file related to the row: a path named in the row (outside the
            evidence cell) or, with --plan, in the owner order's files column (可能動到的檔 / files). A path matches the
            same file, the same file name, or a prefix (`docs/02` matches docs/02_x.md); a code name in the row
            (`chat_evidence`, `test_ki_104`) also matches when a line the commit adds or removes holds it (5.0.0,
            KI-224: the row names a function, not its file), and so does a regression test the evidence cell names
            (5.0.0 C4: the row names the document it came from, the commit adds the row's own test). No overlap: FAIL
            KI_EVIDENCE_OFF_TARGET. No related path known: `~ WARN KI_EVIDENCE_TARGET_UNKNOWN`. A merge commit is
            compared with its first parent.

Also FAIL: a repeated ID, an empty ID, a row with fewer cells than its header (a cell was deleted).

Old records (5.1.0, KI-333): a project that started to use this table with a list it already had. The ledger says when,
in a line of its own outside the table: `導入日期: 2026-11-01` (or `ADOPTED: 2026-11-01`; --adopted DATE overrides it).
A row dated before that day (the first YYYY-MM-DD of its 日期 / date column, else of its 來源 cell) is not judged line
by line: all of them are one line `~ NOTE KI_LEGACY n row(s) ...`, and the last line ends with ` legacy=n`. They stay in
rows= and, when their status can be read, in open= / done=. A row with no date, and one dated that day or later, is
checked as always. A date in the future is not used (`~ WARN KI_ADOPTED_INVALID`). --require-clear and release.py judge
every row: an adoption date never clears a release. No such line: nothing changes.

--require-clear (5.0.0: a release carries no known problem forward): every row must be done with evidence. Each
row that is not (open, reset-to-open, and also won't do / waiting / deferred, even with a decision ID) is FAIL
`KI_NOT_CLEAR <ID>: <status>, owner <order>`. release.py's ledger step always checks this way.
5.0.0 C4B T1, the legal exit: with --decisions FILE (repeatable; release.py --decisions or "decisions" in its config)
a row whose status is won't do or deferred (不做, 延後, won't do, wontfix, deferred; not 等資料 / waiting) and whose
evidence cell names a decision ID that is 有效 (valid, active) in a decision table of FILE is decided: it is not
KI_NOT_CLEAR, and `~ NOTE KI_DECIDED <ID>: <status>, <decision> 有效` says so. A decision table is any table of FILE
with an ID (編號) and a status (狀態) column, and no owner column, whose ID cells are decision IDs (RULING_410_PLAN.md's
決定表). A decision that is not in it, or whose status is anything else (`已由 DD-4107 撤銷`, revoked), or a closed row
without a decision ID stays KI_NOT_CLEAR, the reason in brackets. A FILE with no decision table: exit 2.
With --require-clear each done row must also prove that its regression test went from red to green (5.0.0, KI-158):
the evidence cell names `red:<commit>` (the test fails on that commit, before the fix) and `green:<commit>` (it passes
there, after the fix). A side missing: FAIL KI_NO_RED_GREEN. A side that cannot apply (a done row that fixed no code,
for example a CI report) is written `red:N/A（<reason>）`; N/A without a reason: FAIL KI_RED_GREEN_NA_NO_REASON. Red
and green must be two commits (KI_RED_GREEN_SAME) and, when the row's layer has a --repo, both must be in it
(KI_RED_GREEN_NOT_FOUND; no repo: `~ WARN KI_RED_GREEN_UNVERIFIED`). Rows that are not done are only reported as
KI_NOT_CLEAR. A red commit is the code before the fix: it never counts as evidence and is never compared with the
row's related files.
The last line is `KNOWN_ISSUES: PASS|FAIL rows=n open=n done=n reset=n closed=n`. Exit 2: the ledger cannot be read
or has no ledger table. Only reads.

CHANGELOG 延後 (deferred) part, generated from the ledger so it cannot quietly say "nothing" (5.0.0):
  --changelog-deferred           prints the `### 延後` part: one line per open or reset row, in ledger order.
                                 5.0.0 C3L4 (KI-245): each line is masked with privacy_scan.py's rules, private words
                                 and allow file (of the --repo base checkout, default this tool's own): a drive path,
                                 user folder, email, token, code name, owner handle, lesson code or private word
                                 becomes `<rule>`, so the part can be pasted into CHANGELOG as it is; stderr says what
                                 was masked (`~ MASKED n: rule xN, ...`). No privacy_scan.py or a bad allow file:
                                 exit 2, nothing printed.
  --check-changelog CHANGELOG.md compares the 延後 part of the --version section (default the top `## X.Y.Z`) with
                                 the ledger: missing part CHANGELOG_DEFERRED_MISSING; "none" while rows are open
                                 CHANGELOG_DEFERRED_NONE_WITH_OPEN_KI; an open row not listed
                                 CHANGELOG_DEFERRED_MISSING_KI; a done or closed row listed CHANGELOG_DEFERRED_STALE.
                                 Last line `CHANGELOG_DEFERRED: PASS|FAIL version=X open=n listed=n`.

  known_issues_check.py LEDGER.md [--repo DIR] [--repo LAYER=DIR ...] [--plan PLAN.md] [--registry REGRESSIONS.json]
                        [--root DIR ...] [--owner-pattern RE] [--decision-pattern RE] [--strict] [--require-clear [--decisions FILE ...]]
                        [--changelog-deferred] [--check-changelog CHANGELOG.md [--version X.Y.Z]] [--adopted YYYY-MM-DD]
"""
import argparse
import datetime
import json
import pathlib
import re
import subprocess
import sys

COLUMNS = {"id": ("id",), "issue": ("問題", "issue", "problem"), "layer": ("變體層", "layer", "variant"),
           "source": ("來源", "source"), "severity": ("嚴重度", "severity"), "owner": ("負責工單", "owner"),
           "status": ("狀態", "status"), "evidence": ("證據", "evidence"),
           "ar": ("相關防重犯條目", "anti-repeat", "anti-repeat entries"),
           "date": ("日期", "建立日期", "發現日期", "date", "added", "found")}  # 5.1.0 (KI-333), optional
DATE = re.compile(r"(?<!\d)(\d{4}-\d{2}-\d{2})(?!\d)")
ADOPTED = re.compile(r"^(?!\s*\|)[\s>*-]*(?:導入日期|ADOPTED)[*`_]*\s*[:：][\s*`_]*(\S+)", re.I | re.M)
OWNER = r"WO-\d+(?:-\d+)*"
DECISION = r"DD-\d+"
OPEN_WORDS = ("open",)
DONE_WORDS = ("done", "done-with-evidence")
RESET_WORDS = ("reset-to-open",)
CLOSE_WORDS = ("不做", "等資料", "延後", "won't do", "wont do", "wontfix", "won't fix", "waiting", "deferred")
# 5.0.0 C4B T1: the closures --require-clear --decisions accepts as decided (not 等資料 / waiting: that waits for data)
DECIDED_WORDS = ("不做", "延後", "won't do", "wont do", "wontfix", "won't fix", "deferred")
VALID_WORDS = ("有效", "valid", "active", "in force")  # the status of a decision that still holds
DECISION_COLUMNS = {"id": ("編號", "id", "decision", "決定"), "status": ("狀態", "status")}
BASE_LAYERS = ("base", "基板", "全部", "all")
NONE_WORDS = ("", "—", "-", "–", "n/a", "none", "無", "沒有")
EVIDENCE_EXT = r"(?:md|txt|log|json|jsonl|py|sh|yml|yaml|csv|toml|ps1)"
FILE_TOKEN = re.compile(r"(?<![\w./\\-])((?:[A-Za-z]:)?[\w.\-/\\]*[\w\-]\." + EVIDENCE_EXT + r")(?![\w-])")
COMMIT_TOKEN = re.compile(r"(?<![\w./-])(commit\s+)?([0-9a-fA-F]{7,40})(?![\w-])", re.I)
TEST_TOKEN = re.compile(r"(?<![A-Za-z0-9_])(test_[A-Za-z0-9_]+)")
RED_GREEN = re.compile(r"(?<![A-Za-z])(red|green)\s*[:：]\s*`?\s*(?:([0-9a-fA-F]{7,40})(?![\w-])|N/?A(?![A-Za-z])"
                       r"\s*(?:[（(]([^）)]*)[）)])?)", re.I)
RED_COMMIT = re.compile(r"(?<![A-Za-z])red\s*[:：]\s*`?\s*[0-9a-fA-F]{7,40}(?![\w-])", re.I)
SPLIT = re.compile(r"[、,;，；]")
# 5.0.0 (KI-224): a path word with a brace list (`KI-1_{red,green}.log`, `run_{a,b}_{1,2}.log`), expanded before files
# are looked for; path characters only, so the CJK note after it stays outside
BRACE_PATH = re.compile(r"(?<![\w.\-/\\:{},])[A-Za-z0-9_.\-/\\:{},]*\{[A-Za-z0-9_.\-/\\:{},]*\}"
                        r"[A-Za-z0-9_.\-/\\:{},]*")


def brace_expand(word, limit=64):
    """A shell's brace expansion of comma lists, left to right (5.0.0, KI-224): 'x_{red,green}.log' -> ['x_red.log',
    'x_green.log']. A group without a comma stays as written; at most <limit> words."""
    depth, start = 0, None
    for i, ch in enumerate(word):
        if ch == "{":
            start = i if depth == 0 else start
            depth += 1
        elif ch == "}" and depth:
            depth -= 1
            if depth:
                continue
            parts, level, part = [], 0, ""
            for c in word[start + 1:i]:
                if c == "," and level == 0:
                    parts.append(part)
                    part = ""
                    continue
                level += (c == "{") - (c == "}")
                part += c
            parts.append(part)
            if len(parts) > 1:
                out = []
                for p in parts:
                    out += brace_expand(word[:start] + p + word[i + 1:], limit)
                return out[:limit]
    return [word]


def expand_brace_paths(text):
    """<text> with each brace-list path word replaced by its expansions, space separated (5.0.0, KI-224)."""
    return BRACE_PATH.sub(lambda m: " ".join(brace_expand(m.group(0))), text)


def cells(line):
    """The cells of a Markdown table row (`\\|` is a literal bar)."""
    line = line.strip()
    line = line[1:] if line.startswith("|") else line
    line = line[:-1] if line.endswith("|") and not line.endswith("\\|") else line
    return [c.strip().replace("\\|", "|") for c in re.split(r"(?<!\\)\|", line)]


def is_rule(row):
    return all(re.fullmatch(r"[\s:\-]*", c) for c in row)


def tables(text):
    """[(header cells, [(line number, cells), ...]), ...] for every Markdown table (a row, then a --- row)."""
    lines, found, n = text.splitlines(), [], 0
    while n < len(lines) - 1:
        if lines[n].lstrip().startswith("|") and lines[n + 1].lstrip().startswith("|") and is_rule(cells(lines[n + 1])):
            head, rows, m = cells(lines[n]), [], n + 2
            while m < len(lines) and lines[m].lstrip().startswith("|"):
                got = cells(lines[m])
                if not is_rule(got):
                    rows.append((m + 1, got))
                m += 1
            found.append((head, rows))
            n = m
        else:
            n += 1
    return found


def header_name(cell):
    """A header cell without its bracketed note and emphasis, lower case: `來源(檔:行)` -> `來源`."""
    return re.sub(r"\s*[（(].*$", "", cell.replace("*", "")).strip().lower()


def column_map(head, columns=COLUMNS):
    names = [header_name(c) for c in head]
    found = {}
    for key, words in columns.items():
        for i, name in enumerate(names):
            if name in words and key not in found:
                found[key] = i
    return found


def ledger_tables(text):
    """[(column map, header, rows)] of the tables that have ID, owner and status columns."""
    out = []
    for head, rows in tables(text):
        cols = column_map(head)
        if {"id", "owner", "status"} <= set(cols):
            out.append((cols, head, rows))
    return out


def status_kind(cell):
    """open / done / reset / closed / None (unknown) for a status cell: exactly one of the words, a note only in brackets after it. A word
    somewhere in a sentence is no status: 不做會出事，要先修 is not closed (6.1.0, KI-515)."""
    word = re.sub(r"[（(][^）)]*[）)]", "", cell).strip().lower().strip("`*")
    if word in OPEN_WORDS:
        return "open"
    if word in DONE_WORDS:
        return "done"
    if word in RESET_WORDS:
        return "reset"
    if word in CLOSE_WORDS:
        return "closed"
    return None


def read_rows(text):
    """[{id, issue, layer, severity, owner, status, kind, evidence, line, cells, short}] in ledger order."""
    rows = []
    for cols, head, body in ledger_tables(text):
        for line, got in body:
            row = {"line": line, "cells": got, "short": len(got) < len(head)}
            for key in COLUMNS:
                row[key] = got[cols[key]].strip() if key in cols and cols[key] < len(got) else ""
            row["kind"] = status_kind(row["status"])
            rows.append(row)
    return rows


def path_tokens(text):
    """Paths named in a cell: tokens with a / or a file extension (`tools/x.py`, `docs/02`, `run_worker.sh`)."""
    found = []
    bare = r"(?<![\w`./-])([\w.\-]+/[\w.\-/]+|[\w\-]+\.[A-Za-z]{1,5})(?![\w`./-])"
    for token in re.findall(r"`([^`]+)`", text) + re.findall(bare, text):
        token = token.strip().split()[0] if token.strip() else ""
        token = re.sub(r"^(?:\./)+", "", re.sub(r":[\d,\-]+$", "", token).replace("\\", "/"))
        if token and not token.startswith("-") and ("/" in token or re.search(r"\.[A-Za-z]{1,5}$", token)) \
                and not re.match(r"https?:", token):
            found.append(token)
    return found


CODE_NAME = re.compile(r"[A-Za-z][A-Za-z0-9]*_[A-Za-z0-9_]+")


def names_in(text):
    """Code names with an underscore in a cell (`guard_check`): they match a file of that name (guard_check.py), or
    (5.0.0, KI-224) a commit whose changed lines hold the name."""
    return re.findall(r"(?<![\w-])([A-Za-z][A-Za-z0-9]*_[A-Za-z0-9_]+)(?![\w-])", text)


def touches(changed, related):
    """True when a changed file (repo path) is one of the related paths (same path, same name, or a prefix)."""
    for r in related:
        r = r.rstrip("/")
        if not r:
            continue
        if changed == r or changed.endswith("/" + r):
            return True
        if "/" not in r and changed.rsplit("/", 1)[-1] == r:
            return True
        if not re.search(r"\.[A-Za-z0-9]{1,5}$", r) and (changed.startswith(r) or ("/" + r) in ("/" + changed)):
            return True
    return False


def git(repo, *args):
    try:
        done = subprocess.run(["git", "-C", str(repo), *args], capture_output=True, text=True, encoding="utf-8",
                              errors="replace", timeout=60)
    except (OSError, subprocess.TimeoutExpired):
        return None
    return done.stdout if done.returncode == 0 else None


def commit_files(repo, sha):
    """The files a commit changed (a merge: against its first parent), or None when the commit is not in repo."""
    if git(repo, "cat-file", "-e", f"{sha}^{{commit}}") is None:
        return None
    parents = (git(repo, "rev-list", "--parents", "-n", "1", sha) or "").split()[1:]
    out = git(repo, "diff", "--name-only", parents[0], sha) if parents else \
        git(repo, "diff-tree", "-r", "--root", "--no-commit-id", "--name-only", sha)
    return [l.strip() for l in (out or "").splitlines() if l.strip()]


def commit_names(repo, sha, names):
    """5.0.0 (KI-224): the code names of <names> that a line the commit adds or removes holds (a merge: against its
    first parent). A row often names the function or the test it is about (chat_evidence, test_ki_104), not its file;
    a commit that changes that code is on target. A longer name that starts with it counts (test_ki_104_x)."""
    if not names:
        return []
    parents = (git(repo, "rev-list", "--parents", "-n", "1", sha) or "").split()[1:]
    out = git(repo, "diff", "-U0", parents[0], sha) if parents else \
        git(repo, "diff-tree", "-p", "-U0", "--root", "--no-commit-id", sha)
    text = "\n".join(l[1:] for l in (out or "").splitlines() if l[:1] in "+-" and not l.startswith(("+++", "---")))
    return [n for n in names if re.search(r"(?<![A-Za-z0-9_])" + re.escape(n) + r"(?![A-Za-z0-9])", text)]


def plan_files(text):
    """{work order: [paths]} from a plan's tables with a WO column and a files column (可能動到的檔 / files)."""
    found = {}
    for head, rows in tables(text):
        cols = column_map(head, {"wo": ("wo", "工單", "work order"), "files": ("可能動到的檔", "files", "檔案")})
        if {"wo", "files"} <= set(cols):
            for _, got in rows:
                if max(cols.values()) < len(got):
                    wo = re.sub(r"[*`]", "", got[cols["wo"]]).strip()
                    found.setdefault(wo, []).extend(path_tokens(got[cols["files"]]))
    return found


# 5.0.0 C4B T3: a test function or a unittest method (indented, `async def` too) at the start of a line
TEST_DEF = re.compile(r"^[ \t]*(?:async[ \t]+)?def (test_\w+)\(", re.M)


def test_names(registry, repos):
    """(set of known test names, whether any source was given). Sources: the registry and the repos' self-tests."""
    names, given = set(), False
    if registry:
        given = True
        data = json.loads(pathlib.Path(registry).read_text(encoding="utf-8-sig"))  # 5.0.0 KI-105: BOM ok
        names |= {t.get("name", "") for t in data.get("tests", []) if isinstance(t, dict)}
    for repo in repos:
        files = [pathlib.Path(repo) / "tools" / "selftest.py"] + sorted(pathlib.Path(repo).glob("tools/selftests/test_*.py")) + [p for p in sorted(pathlib.Path(repo).glob("adapters/*/selftest*.py")) if ".bak" not in p.parent.name]
        for path in files:
            if path.is_file():
                given = True
                names |= set(TEST_DEF.findall(path.read_text(encoding="utf-8", errors="replace")))
    return names, given


def parse_repos(values):
    """{layer: folder} from --repo values: `DIR` is the base layer, `LAYER=DIR` another one; the name may be in any script
    (6.0.0, KI-367). Two folders for one layer is an error: the first would be lost without a word."""
    repos = {}
    for value in values or []:
        got = None if pathlib.Path(value).is_dir() else re.match(r"^([^\W\d][\w\-]*)=(.+)$", value)
        layer, folder = (got.group(1).lower(), got.group(2)) if got else ("base", value)
        layer = "base" if layer in BASE_LAYERS else layer
        if repos.get(layer, folder) != folder:
            sys.exit(f"known_issues_check: --repo gives {layer} twice: {repos[layer]} and {folder}; write the other one as NAME=DIR")
        repos[layer] = folder
    return repos


def row_layers(cell):
    layers = {w.strip().lower() for w in re.split(r"[、,;，；/\s（）()＋+]+", cell) if w.strip()}
    return {"base" if w in BASE_LAYERS else w for w in layers}


def adoption(text, given=None):
    """5.1.0 (KI-333): (date or None, warnings): GIVEN (--adopted), else the ledger's own 導入日期 / ADOPTED line."""
    found = ADOPTED.search(re.sub(r"<!--.*?-->", " ", text, flags=re.S))
    written = given or (found.group(1).strip("`*") if found else "")
    if not written or written.startswith("<"):
        return None, []
    try:
        day = datetime.date(*(int(n) for n in DATE.fullmatch(written).group(1).split("-")))
    except (AttributeError, ValueError):
        return None, [f"WARN KI_ADOPTED_INVALID {written!r} is not a date YYYY-MM-DD; every row is checked"]
    if day > datetime.date.today():
        return None, [f"WARN KI_ADOPTED_INVALID {written} is in the future; every row is checked"]
    return written, []


def row_date(row):
    """5.1.0 (KI-333): the row's own date: its date column, else the first date of its source cell."""
    found = DATE.search(row.get("date") or "") or DATE.search(row.get("source") or "")
    return found.group(1) if found else None


def check_ledger(path, repos=None, roots=(), plan=None, registry=None, owner_pattern=OWNER,
                 decision_pattern=DECISION, strict=False, adopted=None):
    """(problems, warnings, counts, rows) for one ledger. Raises ValueError when it has no ledger table.
    ADOPTED (5.1.0, KI-333): the adoption date; None reads the ledger's own line, "" judges every row."""
    path = pathlib.Path(path)
    text = path.read_text(encoding="utf-8")
    if not ledger_tables(text):
        raise ValueError("no ledger table (a table with ID, owner (負責工單) and status (狀態) columns)")
    rows = read_rows(text)
    repos = repos or {}
    owner_re, decision_re = re.compile(owner_pattern), re.compile(decision_pattern)
    files_of = plan_files(pathlib.Path(plan).read_text(encoding="utf-8")) if plan else {}
    known_tests, tests_given = test_names(registry, list(repos.values()))
    bases = [path.parent, *map(pathlib.Path, roots), *map(pathlib.Path, repos.values()), pathlib.Path.cwd()]
    bases += [b / "tools" / "selftests" for b in bases]
    counts = {"rows": len(rows), "open": 0, "done": 0, "reset": 0, "closed": 0}
    since, notes = (None, []) if adopted == "" else adoption(text, adopted)
    legacy, failing = [], 0  # 5.1.0 (KI-333)
    if since:
        legacy = [r for r in rows if (row_date(r) or since) < since]
        for at, row in enumerate(legacy):
            legacy[at] = row["id"] or f"(line {row['line']})"
            got = row_problems([row], path, repos, bases, files_of, known_tests, tests_given, owner_re, decision_re,
                               strict, counts, {})
            failing += bool(got[0])
            row["legacy"] = True
        if legacy:
            notes.append(f"NOTE KI_LEGACY {len(legacy)} row(s) dated before {since} (the adoption date) are not judged "
                         f"line by line; {failing} of them would not pass: {', '.join(legacy[:8])}"
                         + (f" ... {legacy[-1]}" if len(legacy) > 8 else ""))
            counts["legacy"] = len(legacy)
    problems, warnings = row_problems([r for r in rows if not r.get("legacy")], path, repos, bases, files_of, known_tests,
                                      tests_given, owner_re, decision_re, strict, counts,
                                      {r["id"]: r["line"] for r in rows if r.get("legacy") and r["id"]})
    return problems, warnings + notes, counts, rows


def row_problems(rows, path, repos, bases, files_of, known_tests, tests_given, owner_re, decision_re, strict, counts, seen):
    """(problems, warnings) of ROWS; adds to COUNTS, and to SEEN {ID: line} (the rows judged before)."""
    problems, warnings = [], []
    for row in rows:
        ident, where = row["id"] or f"(line {row['line']})", f"line {row['line']}"
        if row["short"]:
            problems.append(f"KI_SHORT_ROW {ident} ({where}): fewer cells than the header (a cell was deleted)")
        if not row["id"]:
            problems.append(f"KI_NO_ID ({where}): the ID cell is empty")
        elif row["id"] in seen:
            problems.append(f"KI_DUP_ID {ident}: also on line {seen[row['id']]}")
        else:
            seen[row["id"]] = row["line"]
        owners = [o.strip().strip("`*") for o in SPLIT.split(row["owner"]) if o.strip().strip("`*")]
        if not owners or row["owner"].strip().lower() in NONE_WORDS:
            problems.append(f"KI_UNOWNED {ident}: no owner work order (the 負責工單 cell is empty)")
        else:
            for owner in owners:
                if not owner_re.fullmatch(owner):
                    problems.append(f"KI_OWNER_NOT_WO {ident}: owner {owner!r} is not a work-order ID "
                                    f"({owner_re.pattern})")
        kind = row["kind"]
        if kind is None:
            problems.append(f"KI_BAD_STATUS {ident}: status {row['status']!r} is not open, done-with-evidence, "
                            "reset-to-open, or a closure with a decision ID")
            continue
        if kind == "closed":
            if decision_re.search(row["evidence"]):
                counts["closed"] += 1
            else:
                problems.append(f"KI_CLOSED_NO_DECISION {ident}: {row['status']!r} is not a closure without a decision "
                                f"ID ({decision_re.pattern}) in the evidence cell; keep it open under its order instead")
            continue
        counts[kind] += 1
        if kind != "done":
            continue
        problems_before = len(problems)
        ev = row["evidence"]
        found = 0
        layers = row_layers(row["layer"]) or {"base"}
        layer_repos = [repos[l] for l in sorted(layers) if l in repos]
        related = []
        for key in ("issue", "source", "layer"):
            related += path_tokens(row.get(key, "")) + names_in(row.get(key, ""))
        for owner in owners:
            related += files_of.get(owner, [])
        for prefix, sha in COMMIT_TOKEN.findall(RED_COMMIT.sub(" ", ev)):  # 5.0.0 (KI-158): red is before the fix
            sha = sha.lower()
            number = (sha.isdigit() or sha.isalpha()) and not prefix  # 5.0.0 (KI-224), KI-520: all digits or all letters is tried as a commit, else skipped
            if number and not layer_repos:
                continue
            if not layer_repos:
                found += 1
                warnings.append(f"WARN KI_COMMIT_UNVERIFIED {ident}: commit {sha} not checked (no --repo for layer "
                                f"{row['layer'] or 'base'})")
                continue
            changed = None
            for repo in layer_repos:
                changed = commit_files(repo, sha)
                if changed is not None:
                    break
            if changed is None:
                if number:  # a date, a count: no commit, not evidence either way
                    continue
                problems.append(f"KI_EVIDENCE_NOT_FOUND {ident}: commit {sha} is in no repo of layer {row['layer']}")
                continue
            found += 1
            if not related:
                warnings.append(f"WARN KI_EVIDENCE_TARGET_UNKNOWN {ident}: no related file named in the row "
                                "(or the owner order's files with --plan); commit "
                                f"{sha} not compared")
            elif not any(touches(c, related) for c in changed) and \
                    not commit_names(repo, sha, [r for r in set(related) if CODE_NAME.fullmatch(r)]) and \
                    not commit_names(repo, sha, sorted(set(TEST_TOKEN.findall(ev)))):
                problems.append(f"KI_EVIDENCE_OFF_TARGET {ident}: commit {sha} changes none of the row's related "
                                f"files ({', '.join(sorted(set(related))[:6])}); it changed {', '.join(changed[:6])}")
        tests = TEST_TOKEN.findall(ev)
        for name in tests:
            if name not in known_tests and re.search(rf"\b{name}\.py\b", ev):
                continue  # 6.0.0: the name of a test file; it is looked for as a file below
            if not tests_given:
                found += 1
                warnings.append(f"WARN KI_TEST_UNVERIFIED {ident}: test {name} not checked (no --registry, no self-test in a --repo)")
            elif name in known_tests:
                found += 1
            else:
                problems.append(f"KI_EVIDENCE_NOT_FOUND {ident}: test {name} is in no registry or self-test")
        for name in FILE_TOKEN.findall(expand_brace_paths(ev)):  # 5.0.0 (KI-224): {red,green} names two files
            name = name.replace("\\", "/")
            if any((b / name).exists() for b in bases) or pathlib.Path(name).is_absolute() and pathlib.Path(name).exists():
                found += 1
            else:
                problems.append(f"KI_EVIDENCE_NOT_FOUND {ident}: file {name} does not exist (relative to the ledger's "
                                f"folder {path.parent.as_posix()}, a --root, a --repo, this folder, or tools/selftests of one of them)")
        if re.search(r"(?<![A-Za-z])run(?![A-Za-z])", ev, re.I):
            runs = re.findall(r"(?<!\d)(\d{8,})(?!\d)", ev)
            if runs:
                found += len(runs)
                warnings.append(f"WARN KI_RUN_ID_UNVERIFIED {ident}: run id {', '.join(runs)} not checked")
        if not found and len(problems) == problems_before:
            problems.append(f"KI_DONE_NO_EVIDENCE {ident}: marked done with no commit, test name, run-log file or run "
                            "id that can be found; reset it to reset-to-open until the order adds the evidence")
        elif not found:
            problems.append(f"KI_DONE_NO_EVIDENCE {ident}: none of its evidence can be found; reset it to "
                            "reset-to-open")
        if not tests:
            (problems if strict else warnings).append(
                f"{'' if strict else 'WARN '}KI_DONE_NO_TEST {ident}: done without a regression test name "
                "(test_ki_<id>_<name>) in the evidence cell")
    return problems, warnings


def read_decisions(paths, decision_pattern=DECISION):
    """5.0.0 C4B T1: {decision ID: [status cells]} from the decision tables of PATHS: tables with an ID (編號) and a
    status (狀態) column and no owner column, rows whose ID cell is one decision ID. ValueError: a file has no such
    row; OSError / UnicodeDecodeError: it cannot be read."""
    decision_re, found = re.compile(decision_pattern), {}
    for path in paths:
        got = 0
        for head, rows in tables(pathlib.Path(path).read_text(encoding="utf-8")):
            cols = column_map(head, DECISION_COLUMNS)
            if {"id", "status"} - set(cols) or "owner" in column_map(head):
                continue
            for _, cell in rows:
                ident = cell[cols["id"]].strip().strip("`*") if len(cell) > max(cols.values()) else ""
                if decision_re.fullmatch(ident):
                    found.setdefault(ident, []).append(cell[cols["status"]].strip())
                    got += 1
        if not got:
            raise ValueError(f"{pathlib.Path(path).name} has no decision table (a table with an ID (編號) and a status "
                             "(狀態) column whose rows are decision IDs)")
    return found


def plain_word(cell):
    return re.sub(r"[（(][^）)]*[）)]", "", cell).strip().strip("`*").strip().lower()


def decided(row, decisions, decision_pattern=DECISION):
    """5.0.0 C4B T1: (True, decision ID) when ROW is won't do / deferred (不做, 延後) and its evidence names a decision
    that is 有效 in DECISIONS (read_decisions); else (False, why)."""
    if row["kind"] != "closed" or not any(w in plain_word(row["status"]) for w in DECIDED_WORDS):
        return False, "only 不做 / 延後 with a valid decision is decided"
    ids = list(dict.fromkeys(m.group(0) for m in re.finditer(decision_pattern, row["evidence"])))
    if not ids:
        return False, "no decision ID in the evidence cell"
    for ident in ids:
        states = decisions.get(ident) or []
        if states and all(plain_word(s) in VALID_WORDS for s in states):
            return True, ident
    return False, "; ".join(f"{i} is not in the decision table" if i not in decisions else
                            f"{i} is {' / '.join(decisions[i])}, not 有效" for i in ids)


def decided_rows(rows, decisions, decision_pattern=DECISION):
    """5.0.0 C4B T1: [(ID, status, decision ID)] of the rows --decisions accepts as decided."""
    out = []
    for r in rows:
        ok, ident = decided(r, decisions, decision_pattern) if decisions is not None else (False, "")
        if ok:
            out.append((r["id"] or f"(line {r['line']})", r["status"], ident))
    return out


def not_clear(rows, decisions=None, decision_pattern=DECISION):
    """--require-clear: one KI_NOT_CLEAR line per row that is not done (open, reset, closed by a decision, no status).
    5.0.0 C4B T1: with DECISIONS (read_decisions) a row decided() is left out, and a closed row that is not decided
    gets the reason in brackets."""
    why = {}
    if decisions is not None:
        kept = []
        for r in rows:
            if r["kind"] == "closed":
                ok, reason = decided(r, decisions, decision_pattern)
                if ok:
                    continue
                why[id(r)] = f" ({reason})"
            kept.append(r)
        rows = kept
    return [f"KI_NOT_CLEAR {r['id'] or '(no ID)'}: {r['status'] or 'no status'}, owner {r['owner'] or 'none'}"
            f"{why.get(id(r), '')}"
            for r in rows if r["kind"] != "done"]


def red_green(rows, repos=None):
    """--require-clear (5.0.0, KI-158): (problems, warnings) for the red/green proof of every done row."""
    repos = repos or {}
    problems, warnings = [], []
    for row in rows:
        if row["kind"] != "done":  # rows that are not done are reported by not_clear only
            continue
        ident = row["id"] or f"(line {row['line']})"
        sides = {}
        for side, sha, reason in RED_GREEN.findall(row["evidence"]):
            sides.setdefault(side.lower(), []).append((sha.lower() or None, reason))
        missing = [s for s in ("red", "green") if s not in sides]
        if missing:
            problems.append(f"KI_NO_RED_GREEN {ident}: done without {' and '.join(s + ':<commit>' for s in missing)} in "
                            "the evidence cell (red: the regression test fails on the commit before the fix; green: it "
                            "passes after it)")
        layer_repos = [repos[l] for l in sorted(row_layers(row["layer"]) or {"base"}) if l in repos]
        shas = {}
        for side in ("red", "green"):
            for sha, reason in sides.get(side, []):
                if sha is None:
                    if not reason.strip():
                        problems.append(f"KI_RED_GREEN_NA_NO_REASON {ident}: {side}:N/A needs a reason in brackets, "
                                        f"for example {side}:N/A（no code change: a CI report）")
                    continue
                shas.setdefault(side, sha)
                if not layer_repos:
                    warnings.append(f"WARN KI_RED_GREEN_UNVERIFIED {ident}: {side}:{sha} not checked (no --repo for "
                                    f"layer {row['layer'] or 'base'})")
                elif not any(commit_files(repo, sha) is not None for repo in layer_repos):
                    problems.append(f"KI_RED_GREEN_NOT_FOUND {ident}: {side}:{sha} is in no repo of layer "
                                    f"{row['layer'] or 'base'}")
        if len(shas) == 2 and (shas["red"].startswith(shas["green"]) or shas["green"].startswith(shas["red"])):
            problems.append(f"KI_RED_GREEN_SAME {ident}: red and green are the same commit {shas['green']}; red is the "
                            "commit before the fix")
    return problems, warnings


def require_clear(rows, repos=None, decisions=None, decision_pattern=DECISION):
    """--require-clear: (problems, warnings): KI_NOT_CLEAR for each row that is not done, and the red/green proof
    of each done row (KI-158). release.py's ledger step calls this. 5.0.0 C4B T1: DECISIONS (read_decisions of
    --decisions) lets a row closed by a valid decision pass, with a NOTE KI_DECIDED line among the warnings."""
    problems, warnings = red_green(rows, repos)
    notes = [f"NOTE KI_DECIDED {ident}: {status}, {decision} 有效 in the decision table"
             for ident, status, decision in decided_rows(rows, decisions, decision_pattern)]
    return not_clear(rows, decisions, decision_pattern) + problems, warnings + notes


def open_rows(rows):
    return [r for r in rows if r["kind"] in ("open", "reset")]


def privacy_masker(repo=None):
    """5.0.0 C3L4 (KI-245): (mask, found): mask(text) returns TEXT with every privacy_scan.py hit replaced by
    `<rule>` and adds the rules to the list FOUND. It uses privacy_scan's rules, private words and allow file of REPO
    (default: this tool's own checkout): the same judgement as the scan release.py runs, so text the allow file allows
    stays. Raises OSError / ValueError when privacy_scan.py is not there or its allow / words file is bad."""
    import importlib.util  # noqa: PLC0415 - only --changelog-deferred needs it
    here = pathlib.Path(__file__).resolve().parent
    if not (here / "privacy_scan.py").is_file():
        raise OSError("privacy_scan.py is not next to known_issues_check.py")
    spec = importlib.util.spec_from_file_location("privacy_scan_ki245", here / "privacy_scan.py")
    scanner = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(scanner)
    repo = pathlib.Path(repo) if repo else here.parent
    try:
        rules, allows = scanner.rules_and_allows(repo, scanner.allow_text_of(repo))
    except scanner.Invalid as error:
        raise ValueError(f"privacy_scan: {error}")
    found = []

    def mask(text):
        spans = []
        for rule, hit in scanner.line_hits(text, rules, allows):
            found.append(rule)
            start = text.find(hit)
            while start >= 0:
                spans.append((start, start + len(hit), rule))
                start = text.find(hit, start + 1)
        merged = []  # overlapping hits (a drive path holding a user folder) become one `<drive_path+user_folder>`
        for start, end, rule in sorted(spans):
            if merged and start < merged[-1][1]:
                merged[-1][1] = max(merged[-1][1], end)
                merged[-1][2] += [rule] if rule not in merged[-1][2] else []
            else:
                merged.append([start, end, [rule]])
        for start, end, names in reversed(merged):
            text = text[:start] + "<" + "+".join(names) + ">" + text[end:]
        return text
    return mask, found


def deferred_section(rows, mask=None):
    """The CHANGELOG `### 延後` part generated from the ledger rows; MASK (privacy_masker) cleans each row (KI-245)."""
    left = open_rows(rows)
    out = ["### 延後", ""]
    if not left:
        return "\n".join(out + ["- 沒有（已知問題總表沒有未結的列）。", ""])
    out.append(f"由 `known_issues_check.py --changelog-deferred` 從已知問題總表產生：未結 {len(left)} 列。")
    out.append("")
    for r in left:
        note = "，".join(x for x in (r["severity"], r["owner"], "退回未完成" if r["kind"] == "reset" else "") if x)
        line = f"- {r['id']}（{note}）：{r['issue']}"
        out.append(mask(line) if mask else line)
    return "\n".join(out + [""])


def changelog_part(text, version=None):
    """(version, the 延後 part of that section or None, whether the section exists)."""
    heads = list(re.finditer(r"^## +v?([^\s（(]+)", text, re.M))  # `## 5.0.0 — date`, `## 5.0.0（date）`
    if not heads:
        return version, None, False
    if version is None:
        version = heads[0].group(1)
    for n, head in enumerate(heads):
        if head.group(1) == version:
            end = heads[n + 1].start() if n + 1 < len(heads) else len(text)
            body = text[head.end():end]
            part = re.search(r"^### +延後[^\n]*\n(.*?)(?=^### |\Z)", body, re.M | re.S)
            return version, (part.group(1) if part else None), True
    return version, None, False


def check_changelog(rows, text, version=None):
    """(problems, version, open count, listed count) for the 延後 part of a CHANGELOG section against the ledger."""
    version, part, exists = changelog_part(text, version)
    left = {r["id"] for r in open_rows(rows) if r["id"]}
    if not exists:
        return [f"CHANGELOG_DEFERRED_MISSING: no `## {version}` section"], version, len(left), 0
    if part is None:
        return [f"CHANGELOG_DEFERRED_MISSING: the {version} section has no `### 延後` part"], version, len(left), 0
    all_ids = {r["id"] for r in rows if r["id"]}
    # 5.0.0 C3W: a row is listed by the head of a bullet line (before its first `（`, `(`, `：` or `:`); an ID named
    # inside another row's text (KI-244's text names KI-113) is not a listing, so the generated part passes its check
    heads = " ".join(re.split(r"[（(：:]", line, 1)[0] for line in part.splitlines() if re.match(r"\s*[-*+]\s", line))
    listed = {i for i in all_ids if re.search(r"(?<![\w-])" + re.escape(i) + r"(?![\w-])", heads)}
    problems = []
    if left and not listed:
        problems.append(f"CHANGELOG_DEFERRED_NONE_WITH_OPEN_KI: the {version} 延後 part lists no ledger row, but "
                        f"{len(left)} are open (paste `known_issues_check.py --changelog-deferred`)")
    else:
        for ident in sorted(left - listed):
            problems.append(f"CHANGELOG_DEFERRED_MISSING_KI: {ident} is open in the ledger but not in the {version} 延後 part")
    for ident in sorted(listed - left):
        problems.append(f"CHANGELOG_DEFERRED_STALE: {ident} is listed in the {version} 延後 part but is done or closed "
                        "in the ledger")
    return problems, version, len(left), len(listed)


def main(argv=None):
    sys.stdout.reconfigure(encoding="utf-8")  # before parse_args: --help prints during parsing
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("ledger", help="the known-issues ledger (KNOWN_ISSUES.md)")
    ap.add_argument("--repo", action="append", default=[], metavar="[LAYER=]DIR",
                    help="a checkout the evidence commits are looked up in (DIR: the base layer)")
    ap.add_argument("--plan", help="the plan: the owner order's files count as the row's related files")
    ap.add_argument("--registry", help="REGRESSIONS.json: the test names it lists count as found")
    ap.add_argument("--root", action="append", default=[], metavar="DIR",
                    help="another folder evidence files are relative to (default: the ledger's folder)")
    ap.add_argument("--owner-pattern", default=OWNER, help=f"regular expression of an owner (default {OWNER})")
    ap.add_argument("--decision-pattern", default=DECISION, help=f"regular expression of a decision ID (default {DECISION})")
    ap.add_argument("--strict", action="store_true", help="a done row without a test name FAILs")
    ap.add_argument("--require-clear", action="store_true",
                    help="every row must be done: an open, reset or closed row FAILs (KI_NOT_CLEAR)")
    ap.add_argument("--decisions", action="append", default=[], metavar="FILE",
                    help="5.0.0 C4B T1: with --require-clear, a 不做 / 延後 row whose decision is 有效 in a decision "
                         "table of FILE (RULING_410_PLAN.md) is decided, not KI_NOT_CLEAR")
    ap.add_argument("--adopted", metavar="YYYY-MM-DD", help="5.1.0 (KI-333): rows dated before this day are one NOTE "
                    "line, not judged one by one (default: the ledger's own 導入日期 / ADOPTED line)")
    ap.add_argument("--changelog-deferred", action="store_true", help="print the CHANGELOG 延後 part from the ledger")
    ap.add_argument("--check-changelog", metavar="CHANGELOG", help="compare its 延後 part with the ledger")
    ap.add_argument("--version", help="with --check-changelog: the section to check (default: the top one)")
    a = ap.parse_args(argv)
    path = pathlib.Path(a.ledger)
    try:
        problems, warnings, counts, rows = check_ledger(path, parse_repos(a.repo), a.root, a.plan, a.registry,
                                                        a.owner_pattern, a.decision_pattern, a.strict,
                                                        "" if a.require_clear else a.adopted)
    except (OSError, UnicodeDecodeError, ValueError) as error:
        reason = error if type(error) is ValueError else f"cannot be read as UTF-8 text ({type(error).__name__})"
        print(f"FAIL {path.name}: {reason}")
        print("KNOWN_ISSUES: FAIL rows=0 open=0 done=0 reset=0 closed=0")
        return 2
    if a.changelog_deferred:
        try:  # 5.0.0 C3L4 (KI-245): the part goes into CHANGELOG as it is, so it is masked; unmasked is never printed
            mask, found = privacy_masker(parse_repos(a.repo).get("base"))
        except (OSError, ValueError) as error:
            print(f"FAIL {path.name}: --changelog-deferred cannot mask private text: {error}")
            return 2
        print(deferred_section(rows, mask))
        if found:
            print(f"~ MASKED {len(found)}: " + ", ".join(f"{rule} x{found.count(rule)}" for rule in dict.fromkeys(found)),
                  file=sys.stderr)
        return 0
    if a.require_clear:
        try:
            decisions = read_decisions(a.decisions, a.decision_pattern) if a.decisions else None
        except (OSError, UnicodeDecodeError, ValueError) as error:
            print(f"FAIL --decisions: {error if type(error) is ValueError else type(error).__name__ + ': ' + str(error)}")
            print("KNOWN_ISSUES: FAIL rows=0 open=0 done=0 reset=0 closed=0")
            return 2
        clear, more = require_clear(rows, parse_repos(a.repo), decisions, a.decision_pattern)
        problems, warnings = problems + clear, warnings + more
    print(f"{'FAIL' if problems else 'OK  '} {path.name}")
    for p in problems:
        print(f"  - {p}")
    for w in warnings:
        print(f"  ~ {w}")
    failed = bool(problems)
    print(f"KNOWN_ISSUES: {'FAIL' if problems else 'PASS'} rows={counts['rows']} open={counts['open']} "
          f"done={counts['done']} reset={counts['reset']} closed={counts['closed']}"
          + (f" legacy={counts['legacy']}" if counts.get("legacy") else ""))
    if a.check_changelog:
        try:
            text = pathlib.Path(a.check_changelog).read_text(encoding="utf-8")
        except (OSError, UnicodeDecodeError):
            print(f"FAIL {a.check_changelog}: cannot be read as UTF-8 text")
            print(f"CHANGELOG_DEFERRED: FAIL version={a.version or '?'} open=0 listed=0")
            return 2
        bad, version, left, listed = check_changelog(rows, text, a.version)
        for p in bad:
            print(f"  - {p}")
        print(f"CHANGELOG_DEFERRED: {'FAIL' if bad else 'PASS'} version={version} open={left} listed={listed}")
        failed = failed or bool(bad)
    return 1 if failed else 0


if __name__ == "__main__":
    try:
        sys.exit(main())
    except KeyboardInterrupt:
        sys.exit(130)
    except Exception as error:  # the top level hides tracebacks; the problem is still reported
        print(f"FAIL known_issues_check: internal error ({type(error).__name__})")
        sys.exit(2)

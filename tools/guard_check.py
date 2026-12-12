#!/usr/bin/env python3
"""Guard check (5.0.0, KI-162): are the rules and the mechanisms really in place, or only written down?

  python -I -X utf8 tools/guard_check.py [fixed|all] [--rules DIR] [--ledger KNOWN_ISSUES.md]
                                         [--changed-since REV] [--director D] [--repo REPO]

It replaces the hand-written DIRECTOR/tools/guard_check.py of BOOTSTRAP step 11 (docs/13 section 11): one tool for
every project, the variants add their own items on top (a variant's guard_check calls this one first).

Rule items (always):
  registry    rules_registry.check over the rules checkout (--rules, default the folder above this tools folder):
              every registry row has its fields, its tool or test exists, ids are unique; with --changed-since REV
              each normative sentence added or changed since REV is registered (rule, check, standard or judgment).
  text_only   a row of form `text` is a rule nobody checks and nobody decided not to check. R-6 order for a rule:
              delete it if nothing needs it -> a check (tool or test) -> a standard (a template or schema file the
              work is written into) -> judgment (written down on purpose, with judgment_reason and verify). Legal
              exit: register it as one of those; a `text` row is MISSING until then.
  claims      (KI-186) with tools/GUARD_CLAIMS.json and tools/selftest.py in the rules checkout: guard_claims.check,
              every guard the docs promise maps to selftest checks that assert it (a NOTE when the files are not there)
  ar_repeat   with a known-issues ledger (--ledger, else <D>/KNOWN_ISSUES.md): an anti-repeat entry (AR-nnn in the
              「相關防重犯條目」 column) that two or more ledger rows cite is a lesson that came back. At least one
              of those rows must have a regression test: a test_ name in its evidence, a REGRESSIONS.json entry
              (tools/ or adapters/*/) for its KI, or a registry row whose `ar` lists the entry (form test / check,
              or judgment with its reason: the legal exit for a lesson no program can see). MISSING only when one
              of the citing rows is done (a fix without a test); while all are open it is a NOTE (the fix is coming).
              5.0.0 (AR-074): a checkout with no adapters/*/REGRESSIONS.json cannot see the variants' tests, so an
              entry whose done rows are all variant rows (變體層 not base / 全部) is a NOTE there, not MISSING;
              run it with --rules on a checkout that holds the variants to judge it.
Project items (only with --director D; REPO defaults to the folder above D):
  settings    setup_project_settings.py --repo REPO report mode exit 0
  ignored     git -C REPO check-ignore -q .claude/settings.local.json
  setup       setup_check.py D exit 0
  rounds      round_check.py --dir for D and every worktree of REPO that has a RESUME_STATE*.md
  guard NAME  (all only) every row of D/GUARDS.md whose 怎麼檢查 cell holds `run: COMMAND` (shell, cwd D, 300 s);
              a row without one prints a NOTE (checked by hand)

Each item prints `OK      name (detail)` or `MISSING name (detail)` with a `  重建:` line; NOTE lines are not items.
Last line `GUARD_CHECK: PASS|FAIL items=N missing=M`; exit 0 PASS, 1 a missing item, 2 cannot run. Standard library.
"""
import argparse
import importlib.util
import json
import pathlib
import re
import subprocess
import sys

HERE = pathlib.Path(__file__).resolve().parent
PY = [sys.executable, "-I", "-X", "utf8"]
AR_ID = re.compile(r"(?<![\w-])AR-\d{3}(?![\w-])")
R6 = "先考慮：刪除 → 檢查（工具或測試）→ 標準（範本／格式檔）→ 判斷（judgment，寫 judgment_reason 和 verify）"


def _load(name, folder=HERE):
    spec = importlib.util.spec_from_file_location(f"dw_gc_{name}_{abs(hash(str(folder)))}", pathlib.Path(folder) / f"{name}.py")
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def run(argv, cwd=None, timeout=600, shell=False):
    """(exit code, stdout + stderr)."""
    try:
        done = subprocess.run(argv, cwd=cwd, capture_output=True, text=True, encoding="utf-8", errors="replace",
                              timeout=timeout, shell=shell)
    except (OSError, subprocess.TimeoutExpired) as error:
        return type(error).__name__, ""
    return done.returncode, (done.stdout or "") + (done.stderr or "")


def tail(text, n=3):
    lines = [line for line in str(text).splitlines() if line.strip()]
    return " | ".join(lines[-n:])[:400]


def text_rows(rows):
    """Ids of the registry rows still of form `text` (R-6: not yet a check, a standard or a judgment)."""
    return [str(r.get("id")) for r in rows if r.get("form") == "text"]


def _kis(value):
    return set(value if isinstance(value, list) else [value]) if value else set()


def ar_repeats(ledger_text, regressions, rows, test_token):
    """[(ar, citing ids, kinds, tested, layers of the done rows)] for every AR entry two or more ledger rows cite."""
    kis = set()
    for test in regressions:
        if isinstance(test, dict):
            kis |= {str(k) for k in _kis(test.get("ki"))}
    upgraded = set()
    for row in rows:
        if row.get("form") != "text":
            upgraded |= {str(a) for a in _kis(row.get("ar"))}
    known = _load("known_issues_check")
    cited = {}
    for row in known.read_rows(ledger_text):
        for ar in sorted(set(AR_ID.findall(row.get("ar") or ""))):
            cited.setdefault(ar, []).append(row)
    out = []
    for ar, citing in cited.items():
        if len(citing) < 2:
            continue
        tested = ar in upgraded or any(r["id"] in kis or test_token.search(r.get("evidence") or "") for r in citing)
        out.append((ar, [r["id"] for r in citing], [r.get("kind") for r in citing], tested,
                    [r.get("layer") for r in citing if r.get("kind") == "done"]))
    return out


def guard_rows(path):
    """[(機制, check cell)] of the GUARDS.md table."""
    rows = []
    try:
        text = pathlib.Path(path).read_text(encoding="utf-8-sig")
    except OSError:
        return rows
    for line in text.splitlines():
        cells = [c.strip() for c in line.strip().strip("|").split("|")]
        if len(cells) < 4 or not line.lstrip().startswith("|") or set(cells[0]) <= set("-: ") or cells[0] == "機制":
            continue
        rows.append((cells[0], cells[3]))
    return rows


def main(argv=None):
    sys.stdout.reconfigure(encoding="utf-8", errors="backslashreplace")
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("scope", nargs="?", default="fixed", choices=("fixed", "all"))
    ap.add_argument("--rules", help="the rules checkout or DIRECTOR (default: the folder above this tools folder)")
    ap.add_argument("--ledger", help="the known-issues ledger (default: <director>/KNOWN_ISSUES.md when it exists)")
    ap.add_argument("--changed-since", metavar="REV", help="also require a registry row for each rule sentence since REV")
    ap.add_argument("--director", help="the DIRECTOR folder: adds the project items")
    ap.add_argument("--repo", help="the project's git checkout (default: the folder above --director)")
    a = ap.parse_args(argv)
    rules = pathlib.Path(a.rules).resolve() if a.rules else HERE.parent
    tools = rules / "tools" if (rules / "tools" / "rules_registry.py").is_file() else HERE
    director = pathlib.Path(a.director).resolve() if a.director else None
    if director is not None and not director.is_dir():
        print(f"guard_check: --director {director.as_posix()} is not a folder")
        print("GUARD_CHECK: FAIL (cannot run)")
        return 2
    registry = _load("rules_registry", tools)
    try:
        rows, _ = registry.load(rules)
        problems = registry.check(rules, a.changed_since)
    except registry.CannotRun as error:
        print(f"guard_check: {error}")
        print("GUARD_CHECK: FAIL (cannot run)")
        return 2
    print(f"GUARD_CHECK {a.scope} rules={rules.as_posix()}" + (f" director={director.as_posix()}" if director else ""))
    results = []

    def item(name, ok, detail, rebuild):
        results.append(ok)
        print(f"{'OK     ' if ok else 'MISSING'} {name} ({detail})")
        if not ok:
            print(f"  重建: {rebuild}")

    item("registry", not problems, f"rows={len(rows)}" + (f"; {'; '.join(problems[:3])}"[:400] if problems else ""),
         f"fix what `python -I -X utf8 {tools.as_posix()}/rules_registry.py check --repo {rules.as_posix()}"
         f"{' --changed-since ' + a.changed_since if a.changed_since else ''}` lists")
    texts = text_rows(rows)
    item("text_only", not texts, f"{len(texts)} row(s) only written down: {', '.join(texts[:12])}" if texts
         else "no rule is only written down", f"{R6}；改登記表那一列的 form")
    if not (rules / "tools" / "GUARD_CLAIMS.json").is_file() or not (rules / "tools" / "selftest.py").is_file():
        print("NOTE    claims: no tools/GUARD_CLAIMS.json with tools/selftest.py in the rules checkout, not checked")
    else:
        claims = _load("guard_claims", tools)
        rebuild = f"fix what `python -I -X utf8 {tools.as_posix()}/guard_claims.py --repo {rules.as_posix()}` lists"
        try:
            found, _, n = claims.check(rules)
            item("claims", not found, f"claims={n['claims']} tested={n['tested']} unmapped={n['unmapped']}"
                 + (f"; {'; '.join(found[:3])}"[:400] if found else ""), rebuild)
        except claims.CannotRun as error:
            item("claims", False, str(error)[:400], rebuild)

    ledger = pathlib.Path(a.ledger) if a.ledger else (director / "KNOWN_ISSUES.md" if director else None)
    if ledger is None or not ledger.is_file():
        print(f"NOTE    ar_repeat: no known-issues ledger{' at ' + ledger.as_posix() if ledger else ''} (--ledger), not checked")
    else:
        regressions = []
        variant_files = sorted((rules / "adapters").glob("*/REGRESSIONS.json"))
        for path in [rules / "tools" / "REGRESSIONS.json"] + variant_files:
            try:
                regressions += json.loads(path.read_text(encoding="utf-8-sig")).get("tests", [])
            except (OSError, ValueError, AttributeError, TypeError):
                pass
        repeats = ar_repeats(ledger.read_text(encoding="utf-8-sig"), regressions, rows,
                             _load("known_issues_check", tools).TEST_TOKEN)
        unseen = set()
        if not variant_files:
            unseen = {r[0] for r in repeats if not r[3] and r[4]
                      and all(str(x or "").strip().lower() not in ("", "base", "全部", "all") for x in r[4])}
        bad = [r for r in repeats if not r[3] and "done" in r[2] and r[0] not in unseen]
        for ar, ids, kinds, tested, layers in repeats:
            if not tested and "done" not in kinds:
                print(f"NOTE    ar_repeat {ar}: cited by {', '.join(ids)}, all still open; the fix needs a regression test")
            elif ar in unseen:
                print(f"NOTE    ar_repeat {ar}: cited by {', '.join(ids)}; the done rows are variant rows "
                      f"({', '.join(sorted(set(map(str, layers))))}) and this checkout has no adapters/*/REGRESSIONS.json, "
                      "not judged here (--rules a checkout that holds the variants)")
        item("ar_repeat", not bad, "; ".join(f"{ar} cited by {', '.join(ids)}, no regression test" for ar, ids, *_ in bad)[:400]
             or f"{len(repeats) - len(unseen)} repeated entr{'y' if len(repeats) - len(unseen) == 1 else 'ies'}, "
             "each with a regression test"
             + (f"; {len(unseen)} more cited only by variant rows, not judged in this checkout" if unseen else ""),
             "add a regression test for one citing row (REGRESSIONS.json `ki`, or its test_ name in the 證據 cell); "
             "a lesson no program can see: a registry row of form judgment whose `ar` lists the entry")

    if director is not None:
        repo = pathlib.Path(a.repo).resolve() if a.repo else director.parent
        code, out = run([*PY, str(tools / "setup_project_settings.py"), "--repo", str(repo)])
        item("settings", code == 0, tail(out, 2), f"python -I -X utf8 {tools.as_posix()}/setup_project_settings.py "
             f"--repo {repo.as_posix()} --apply (with the options the project uses)")
        code, out = run(["git", "-C", str(repo), "check-ignore", "-q", ".claude/settings.local.json"])
        item("ignored", code == 0, f"git check-ignore exit {code}",
             f"python -I -X utf8 {tools.as_posix()}/bootstrap_repo.py --repo {repo.as_posix()}")
        code, out = run([*PY, str(tools / "setup_check.py"), str(director)])
        item("setup", code == 0, tail(out, 2), f"fix what setup_check.py {director.as_posix()} lists (BOOTSTRAP step 6)")
        dirs = [director]
        code, out = run(["git", "-C", str(repo), "worktree", "list", "--porcelain"])
        if code == 0:
            dirs += [pathlib.Path(line[9:].strip()) for line in out.splitlines() if line.startswith("worktree ")]
        seen = set()
        for folder in dirs:
            if str(folder).lower() in seen or not folder.is_dir() or not list(folder.glob("RESUME_STATE*.md")):
                continue
            seen.add(str(folder).lower())
            code, out = run([*PY, str(tools / "round_check.py"), "--dir", str(folder)])
            item(f"rounds {folder.as_posix()}", code == 0, tail(out, 2),
                 "write the ROOT_CAUSE_STUDY / FIX_ROUNDS lines round_check.py asks for (docs/07)")
        if a.scope == "all":
            for name, cell in guard_rows(director / "GUARDS.md"):
                found = re.search(r"`run:\s*([^`]+)`", cell)
                if not found:
                    print(f"NOTE    guard {name}: no `run:` command in 怎麼檢查, checked by hand")
                    continue
                code, out = run(found.group(1).strip(), cwd=str(director), timeout=300, shell=True)
                item(f"guard {name}", code == 0, f"exit {code}: {tail(out, 2)}", "the 重建指令 of this row in GUARDS.md")

    missing = results.count(False)
    print(f"GUARD_CHECK: {'FAIL' if missing else 'PASS'} items={len(results)} missing={missing}")
    return 1 if missing else 0


if __name__ == "__main__":
    raise SystemExit(main())

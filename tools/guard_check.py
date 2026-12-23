#!/usr/bin/env python3
"""Guard check (5.0.0, KI-162): are the rules and the mechanisms really in place, or only written down?

  python -I -X utf8 tools/guard_check.py [fixed|all] [--rules DIR] [--ledger KNOWN_ISSUES.md]
                                         [--changed-since REV] [--director D] [--repo REPO] [--config FILE]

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
              every guard the docs promise maps to selftest checks that assert it (a NOTE when the files are not there; in a project's
              installed copy, which has no docs, a NOTE names the documents that were not compared)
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
  settings    setup_project_settings.py --repo REPO report mode exit 0, with the config and options its last --apply
              remembered (5.1.0, KI-304; --config FILE names another). 5.0.0 C4B B5: a MISSING item a variant
              replaced is not missing when it is declared in adapters/<x>/VARIANT.json `settings_replaced`
              ([{"item": "hooks.PostToolUse", "by": "post_tool_hook.py"}, ...]: `item` also covers "ITEM <script>"
              items, `by` is the file doing its job, relative to that VARIANT.json's folder) and that file is there;
              undeclared, or the file not there: MISSING as before. A bad entry is a NOTE and replaces nothing.
  ignored     git -C REPO check-ignore -q .claude/settings.local.json
  setup       setup_check.py D exit 0
  rounds      round_check.py --dir for D and every worktree of REPO that has a RESUME_STATE*.md
  guard NAME  (all only) every row of D/GUARDS.md whose 怎麼檢查 cell holds `run: COMMAND` (shell, cwd D, 300 s);
              a row without one prints a NOTE (checked by hand)

`WAIVED  name (...)` (5.1.0, KI-306): an item (or one item of the setup report) director_work.json `waivers` names, with
its reason, decision and last day; it is not missing. `WARN    WAIVER_EXPIRED|INVALID|REFUSED ...`: not applied.
`WARN    LOCAL_MODIFIED <file>` (5.1.0, KI-303): an installed tool changed since the last install; not an item.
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


def settings_replaced(tools):
    """5.0.0 C4B B5: ([(item, by file, file there)], [problem]) from adapters/*/VARIANT.json settings_replaced."""
    try:
        values, problems = _load("variant_info", tools).variant_values("settings_replaced", tools)
    except (OSError, ImportError, AttributeError, SyntaxError) as error:
        return [], [f"variant_info cannot be read ({type(error).__name__})"]
    out = []
    for name, entries in values.items():
        for entry in entries if isinstance(entries, list) else [entries]:
            item, by = (entry.get("item"), entry.get("by")) if isinstance(entry, dict) else (None, None)
            if not (isinstance(item, str) and item.strip() and isinstance(by, str) and by.strip()):
                problems.append(f"{name} settings_replaced entry {json.dumps(entry, ensure_ascii=False)} is not "
                                '{"item": SETTINGS ITEM, "by": FILE}, it replaces nothing')
                continue
            path = pathlib.Path(by).expanduser()
            path = path if path.is_absolute() else tools.parent / pathlib.Path(name).parent / path
            out.append((item.strip(), path, path.is_file()))
    return out, problems


def split_items(inside):
    """'a, b (x, y), c' -> ['a', 'b (x, y)', 'c']."""
    out, depth, cur = [], 0, ""
    for ch in inside:
        depth += ch == "("
        depth -= ch == ")"
        if ch == "," and depth == 0:
            out.append(cur.strip())
            cur = ""
        else:
            cur += ch
    return [x for x in out + [cur.strip()] if x]


def settings_left(report, replaced):
    """5.0.0 C4B B5: (the setup report's problem lines once the replaced items are taken out, [(item, file)] taken
    out). An item is taken out when a declared item is it or its head ("hooks.PostToolUse" covers
    "hooks.PostToolUse inject_scan.py", not "hooks.PostToolUseFailure") and the declared file is there."""
    bad, used = [], []
    for line in report.splitlines():
        word = line.split(" ", 1)[0]
        # KI-270: the report's `repo=... mode=REPORT` header and a SKIP worktree are not problem lines
        if word in ("OK", "SET", "GONE", "SKIP", "RESULT", "CONFIG", "~", "STATUSLINE", "USER_LEVEL", "") or line.startswith(" ") \
                or line.startswith("repo=") or line.startswith("CI_TIMEOUT NONE"):
            continue
        found = re.match(r"MISSING\s+(.*?)\s+\((.*)\)\s*$", line) if word == "MISSING" else None
        if not found:
            bad.append(line.strip())
            continue
        left = []
        for name in split_items(found.group(2)):
            hit = next(((item, path, there) for item, path, there in replaced
                        if name == item or name.startswith(item + " ")), None)
            if hit and hit[2]:
                used.append((name, hit[1]))
            else:
                left.append(name + (f" (replaced by {hit[1].as_posix()}, not there)" if hit else ""))
        if left:
            bad.append(f"MISSING {found.group(1)} ({', '.join(left)})")
    return bad, used


def drop_waived(report, waiver_of):
    """5.1.0 (KI-306): (the setup report without the MISSING items a waiver names, [(item, waiver)]). An item is named
    by its whole text or by the script in it ("inject_scan.py" of "hooks.PostToolUse inject_scan.py")."""
    out, waived = [], []
    for line in report.splitlines():
        found = re.match(r"MISSING\s+(.*?)\s+\((.*)\)\s*$", line)
        left = []
        for name in split_items(found.group(2)) if found else []:
            waiver = waiver_of(name, *re.findall(r"[\w-]+\.py", name))
            if waiver:
                waived.append((name, waiver))
            else:
                left.append(name)
        if not found:
            out.append(line)
        elif left:
            out.append(f"MISSING     {found.group(1)} ({', '.join(left)})")
    return "\n".join(out), waived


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
    ap.add_argument("--config", help="5.1.0: director_work.json (default: the one the last setup --apply used)")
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
    runtime = _load("_runtime")  # 5.1.0 (KI-306): what the project decided to leave out
    config = a.config
    if director is not None and not config:
        own = director / "director_work.json"
        config = own if own.is_file() else runtime.project_config(pathlib.Path(a.repo) if a.repo else director.parent)[0]
    waivers, waiver_notes = runtime.read_waivers(config)
    for note in waiver_notes:
        print(f"WARN    {note}")

    def item(name, ok, detail, rebuild):
        waiver = None if ok else runtime.waiver_for(waivers, name)
        results.append(ok or bool(waiver))
        if waiver:
            print(f"WAIVED  {name} ({runtime.waived_text(waiver)}; {detail})")
            return
        print(f"{'OK     ' if ok else 'MISSING'} {name} ({detail})")
        if not ok:
            print(f"  重建: {rebuild}")

    item("registry", not problems, f"rows={len(rows)}" + (f"; {'; '.join(problems[:3])}"[:400] if problems else ""),
         f"fix what `python -I -X utf8 \"{tools.as_posix()}/rules_registry.py\" check --repo \"{rules.as_posix()}\""
         f"{' --changed-since ' + a.changed_since if a.changed_since else ''}` lists")
    texts = text_rows(rows)
    item("text_only", not texts, f"{len(texts)} row(s) only written down: {', '.join(texts[:12])}" if texts
         else "no rule is only written down", f"{R6}；改登記表那一列的 form")
    if not (rules / "tools" / "GUARD_CLAIMS.json").is_file() or not (rules / "tools" / "selftest.py").is_file():
        print("NOTE    claims: no tools/GUARD_CLAIMS.json with tools/selftest.py in the rules checkout, not checked")
    else:
        claims = _load("guard_claims", tools)
        rebuild = f"fix what `python -I -X utf8 \"{tools.as_posix()}/guard_claims.py\" --repo \"{rules.as_posix()}\"` lists"
        try:
            found, _, n = claims.check(rules)
            without = claims.not_installed(rules)
            if without:
                print(f"NOTE    {claims.note(without)}")
            item("claims", not found, f"claims={n['claims']} tested={n['tested']} unmapped={n['unmapped']}"
                 + (f"; {'; '.join(found[:3])}"[:400] if found else ""), rebuild)
        except claims.CannotRun as error:
            item("claims", False, str(error)[:400], rebuild)

    ledger = pathlib.Path(a.ledger) if a.ledger else (director / "KNOWN_ISSUES.md" if director else None)
    if ledger is None or not ledger.is_file():
        print(f"NOTE    ar_repeat: no known-issues ledger{' at ' + ledger.as_posix() if ledger else ''} (--ledger), not checked")
    else:
        regressions = []
        variant_files = _load("variant_info").adapter_files(rules, "REGRESSIONS.json")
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

    seen = set()
    for folder in [tools] + ([director / "tools"] if director else []):  # 5.1.0 (KI-303): a warning, not an item
        if folder.resolve() not in seen and (folder / "INSTALL_MANIFEST.json").is_file():
            seen.add(folder.resolve())
            for name in _load("install").local_edits(folder):
                print(f"WARN    LOCAL_MODIFIED {name} (in {folder.as_posix()}, not the file the last install put there)")

    if director is not None:
        repo = pathlib.Path(a.repo).resolve() if a.repo else director.parent
        # 5.1.0 (KI-304): the config and the options of the last --apply, else the report asks for the defaults and calls
        # what the project chose itself MISSING
        options = _load("_runtime").read_memory(repo).get("options")
        options = [o for o in options if isinstance(o, str)] if isinstance(options, list) else []
        options += ["--config", a.config] if a.config else []
        code, out = run([*PY, str(tools / "setup_project_settings.py"), "--repo", str(repo), *options])
        replaced, notes = settings_replaced(tools)  # 5.0.0 C4B B5
        for note in notes:
            print(f"NOTE    settings: {note}")
        out, waived = drop_waived(out, lambda *names: runtime.waiver_for(waivers, *names)) if code == 1 and waivers else (out, [])
        for name, waiver in waived:
            print(f"WAIVED  settings {name} ({runtime.waived_text(waiver)})")
        bad, used = settings_left(out, replaced) if code == 1 and (replaced or waived) else ([], [])
        done = code == 0 or (code == 1 and bool(used or waived) and not bad)
        if code == 1 and done and not used:
            detail = f"{len(waived)} item(s) waived, nothing else missing"
        elif code == 1 and (replaced or waived) and not done:
            detail = "; ".join(bad)[:400]
        elif code == 1 and done:
            detail = ("replaced by a variant (VARIANT.json settings_replaced): "
                      + ", ".join(sorted({f"{n} -> {p.name}" for n, p in used})))[:400]
        else:
            detail = tail(out, 2)
        item("settings", done, detail, f"python -I -X utf8 \"{tools.as_posix()}/setup_project_settings.py\" "
             f"--repo \"{repo.as_posix()}\" {' '.join([o if o.startswith('--') else chr(34) + o + chr(34) for o in options] + ['--apply'])}" + ("" if options else " (with the options the project uses)"))
        code, out = run(["git", "-C", str(repo), "check-ignore", "-q", ".claude/settings.local.json"])
        item("ignored", code == 0, f"git check-ignore exit {code}",
             f"python -I -X utf8 \"{tools.as_posix()}/bootstrap_repo.py\" --repo \"{repo.as_posix()}\"")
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

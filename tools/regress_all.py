"""Run every registered regression test in one go (5.0.0, KI-003 / KI-004): a fixed problem stays fixed only while its
test still exists, still runs and still passes.

The registry is tools/REGRESSIONS.json (schema `dw-regressions/1`):

  {"schema": "dw-regressions/1",
   "tests": [{"name": "test_ki_003_skip_counts_as_fail", "ki": "KI-003", "added": "5.0.0",
              "expect": "where the expected values come from", "layer": "base", "suite": "tools/selftest.py"}]}

  name    a test group of the suite (a function `test_...`). Required.
  ki      the known issue it guards (KI-<n>; several: a list). Required.
  added   the version the test was added in (MAJOR.MINOR.PATCH). Required.
  expect  where its expected values come from (a rule, a spec, a measured run, an earlier bug report): a test whose
          answers come from the code it tests proves nothing. Required.
  layer   base (default) or a variant layer (cld, agy, ...).
  suite   the self-test file that defines and runs it (default tools/selftest.py; a variant: adapters/<x>/selftest_*.py).

Without --registry the registry is tools/REGRESSIONS.json plus every adapters/<x>/REGRESSIONS.json of the checkout
(5.0.0 C2W: a variant lists its own tests in its adapter folder, so the base file stays the base's); a name listed in
two of them is REG_DUPLICATE.

Every test of a layer this checkout holds (--layer, default base) is checked, then run in this process through the
suite's own runner (`guarded` when the suite has it), each in a temp folder of its own (5.0.0 C2W: two tests that
make the same file name no longer meet):
  FAIL REG_MISSING        the name is not defined in the suite any more (removed or renamed)
  FAIL REG_NOT_IN_SUITE   defined, but the suite's main() does not run it (the full self-test would never run it)
  FAIL REG_SKIPPED        it was skipped (a SKIP counts as a failure here: a skipped test guards nothing)
  FAIL REG_FAILED         one of its checks failed (the first FAIL lines follow)
  FAIL REG_CRASH          it raised an exception
  FAIL REG_NO_CHECKS      it ran but made no check
  FAIL REG_NO_COUNTER     the suite has no check counter (total / checks / TOTAL / CHECKS) or no failure list
                          (failures / FAILURES): a run that cannot be counted is not a pass (5.0.0 KI-208)
  FAIL REG_SUITE_MISSING  the suite file of a held layer is not there
Registry problems: REG_SCHEMA (not dw-regressions/1, no tests list), REG_FIELD (a required field missing or malformed),
REG_DUPLICATE (a name listed twice), REG_UNKNOWN_ONLY (--only names a test the registry does not have). A test of a
layer this checkout does not hold whose suite is absent is `~ WARN REG_OTHER_LAYER` and is not run. A `test_ki_<n>_`
name whose number is not one of its ki entries is `~ WARN REG_KI_NAME`.
5.0.2 (KI-336), "not in this layer" and "does not exist" are told apart:
  --layer-repo LAYER=DIR  (repeatable) the checkout of another layer: its tests are looked up there by name (read, not
                          run). Found: OK; not defined in its suite: FAIL REG_MISSING; no such suite: REG_SUITE_MISSING.
                          Without it REG_OTHER_LAYER only says that nobody looked.
  REG_MISSING             also says where the name is when another self-test of this checkout has it (the row names the
                          wrong layer or suite); otherwise it is in none of them.
  ~ WARN REG_UNKNOWN_LAYER    the layer is neither base, cld, agy, cdx nor dsh, not given by --layer / --layer-repo (a typo)
  ~ WARN REG_LAYER_MISMATCH   the suite belongs to another layer than the row says

  regress_all.py [--repo DIR] [--registry FILE] [--layer LAYER ...] [--only NAME ...] [--check] [--ledger FILE]
                 [--layer-repo LAYER=DIR ...]
  regress_all.py --new [--count 3] [--since VERSION] [--timeout S] ...

--check: only the static checks (exists, registered, fields); nothing runs.
--new: the tests added after the released version (their `added` is newer than the repo's VERSION file) are run
       --count times (default 3) through repeat_groups.py, each run a fresh process; the last line is then
       `REGRESS: PASS|FLAKY|FAIL new=n runs=N` (FLAKY: the runs differ). None new: PASS new=0. CI runs this, so a new
       test counts only after it passed 3 runs in a row. --since VERSION (5.0.0 C2W, KI-004): new means added after
       that version instead; release.py passes the previous release, because at release time VERSION already names
       the version whose tests are new.
       --since previous (5.0.0 C3L4, KI-242; what CI passes): the release before the version under work, read from
       the checkout itself: CHANGELOG.md (a variant without one: CHANGELOG-upstream.md) has the version under work as
       its top `## ` heading. While VERSION is still below that heading (not released yet) VERSION is the previous
       release; once VERSION reached it (the release commit), the highest heading below it is. No heading: VERSION.
       So CI keeps running the new tests 3 times on the release commit too, where plain VERSION would find none.
--ledger: a known-issues ledger (known_issues_check.py's format). Every done row of a held layer needs a registered
       test (FAIL REG_DONE_KI_NO_TEST); a registered ki the ledger does not have is `~ WARN REG_KI_UNKNOWN`.
       A done row whose evidence says `red:N/A（reason）` and `green:N/A（reason）` (5.0.0 C4, no code change: a
       document inventory, a CI report) has no test to register and is not reported; N/A without a reason is.

The last line is `REGRESS: PASS|FAIL tests=n run=n failed=n skipped=n other_layer=n` (`mode=check` with --check).
Exit 0 pass, 1 fail, 2 cannot run (no registry, unreadable JSON, no suite to load). Standard library only.
"""
import argparse
import importlib.util
import inspect
import json
import pathlib
import re
import shutil
import subprocess
import sys
import tempfile

HERE = pathlib.Path(__file__).resolve().parent
SCHEMA = "dw-regressions/1"
DEFAULT_SUITE = "tools/selftest.py"
REQUIRED = ("name", "ki", "added", "expect")
VERSION_RE = re.compile(r"^\d+\.\d+\.\d+$")
KI_RE = re.compile(r"^KI-\d+$")
BASE_LAYERS = ("base", "基板")
LAYER_FOLDERS = {"cld": "adapters/claude", "agy": "adapters/antigravity", "cdx": "adapters/codex",
                 "dsh": "adapters/deepseek"}  # 5.0.2 (KI-336): where each variant keeps its suite


def layer_of(entry):
    layer = str(entry.get("layer") or "base").strip().lower()
    return "base" if layer in BASE_LAYERS else layer


def kis(entry):
    value = entry.get("ki")
    return [str(v).strip() for v in value] if isinstance(value, list) else [str(value or "").strip()]


def version_key(text):
    """(major, minor, patch) of `5.0.0`, `4.0.1+cld.2` or `v5.0.0`; None when it is not one."""
    got = re.match(r"^v?(\d+)\.(\d+)\.(\d+)", str(text or "").strip())
    return tuple(int(n) for n in got.groups()) if got else None


def load_registry(path):
    """(entries, problems). Raises ValueError when the file is not a registry at all."""
    data = json.loads(pathlib.Path(path).read_text(encoding="utf-8-sig"))  # 5.0.0 KI-105: BOM ok
    if not isinstance(data, dict) or data.get("schema") != SCHEMA or not isinstance(data.get("tests"), list):
        raise ValueError(f"REG_SCHEMA {pathlib.Path(path).name}: not a {SCHEMA} registry with a tests list")
    problems, seen, entries = [], set(), []
    for at, entry in enumerate(data["tests"], 1):
        if not isinstance(entry, dict):
            problems.append(f"REG_FIELD entry {at}: not an object")
            continue
        name = str(entry.get("name") or "")
        label = name or f"entry {at}"
        missing = [k for k in REQUIRED if not entry.get(k)]
        if missing:
            problems.append(f"REG_FIELD {label}: missing {', '.join(missing)}")
        if name and not re.match(r"^test_\w+$", name):
            problems.append(f"REG_FIELD {label}: name is not a test group (test_...)")
        if entry.get("ki") and not all(KI_RE.match(k) for k in kis(entry)):
            problems.append(f"REG_FIELD {label}: ki {entry.get('ki')!r} is not KI-<n>")
        if entry.get("added") and not VERSION_RE.match(str(entry["added"])):
            problems.append(f"REG_FIELD {label}: added {entry['added']!r} is not MAJOR.MINOR.PATCH")
        if name in seen:
            problems.append(f"REG_DUPLICATE {name}: listed more than once")
        seen.add(name)
        entries.append(entry)
    return entries, problems


def suite_layer(suite):
    """5.0.2 (KI-336): the layer a suite path belongs to, None when it is no known place."""
    folder = suite.replace("\\", "/").rpartition("/")[0]
    return "base" if folder == "tools" else next((k for k, v in LAYER_FOLDERS.items() if v == folder), None)


def defines(path, name):
    """5.0.2 (KI-336): the file has a function of that name (read, never loaded: another checkout's code)."""
    try:
        text = path.read_text(encoding="utf-8-sig", errors="replace")
    except OSError:
        return False
    return bool(re.search(rf"^[ \t]*(?:async[ \t]+)?def[ \t]+{re.escape(name)}[ \t]*\(", text, re.M))


def layer_notes(entry, held):
    """5.0.2 (KI-336): warnings about a row whose layer is unknown or is not the layer of its suite."""
    name, layer, suite = entry["name"], layer_of(entry), str(entry.get("suite") or DEFAULT_SUITE)
    owner = suite_layer(suite)
    if layer != "base" and layer not in LAYER_FOLDERS and layer not in held:
        return [f"WARN REG_UNKNOWN_LAYER {name}: layer {layer!r} is none of base, {', '.join(LAYER_FOLDERS)}; fix the "
                "row's layer"]
    if owner and layer != owner and layer in ("base", *LAYER_FOLDERS):
        return [f"WARN REG_LAYER_MISMATCH {name}: layer {layer}, but {suite} is the suite of layer {owner}; "
                + (f"layer {layer} has {LAYER_FOLDERS[layer]}/selftest_*.py" if layer != "base" else "fix one of them")]
    return []


def elsewhere(repo, suite, name):
    """5.0.2 (KI-336): where a name that its suite lacks is: another self-test of this checkout, or nowhere."""
    files = [repo / "tools" / "selftest.py", *sorted((repo / "adapters").glob("*/selftest*.py"))]
    found = [f.relative_to(repo).as_posix() for f in files if f != suite and defines(f, name)]
    return f"it is in {', '.join(found)}: fix the row's layer / suite" if found else "in no self-test of this checkout"


def layer_dirs(values):
    """5.0.2 (KI-336): {layer: checkout} of --layer-repo LAYER=DIR."""
    out = {}
    for value in values:
        layer, sep, folder = value.partition("=")
        if not sep or not layer.strip() or not pathlib.Path(folder).is_dir():
            raise ValueError(f"--layer-repo {value}: LAYER=DIR, DIR a checkout that is there")
        out["base" if layer.strip().lower() in BASE_LAYERS else layer.strip().lower()] = pathlib.Path(folder).resolve()
    return out


def load_suite(path):
    """The suite file loaded as a module (its folder first on sys.path, as when it runs as a script)."""
    spec = importlib.util.spec_from_file_location(path.stem, path)
    module = importlib.util.module_from_spec(spec)
    sys.path.insert(0, str(path.parent))
    spec.loader.exec_module(module)
    return module


# 5.0.0 KI-208: the names a suite counts in (selftest: total / failures / skipped; adapter suites: checks; the agy
# suite: CHECKS / FAILURES). The first one the suite has is used.
COUNTER_NAMES = ("total", "checks", "TOTAL", "CHECKS")
FAILURE_NAMES = ("failures", "FAILURES")
SKIP_NAMES = ("skipped", "SKIPPED")


def suite_value(module, names, kind):
    for name in names:
        value = getattr(module, name, None)
        if isinstance(value, kind) and not isinstance(value, bool):
            return value
    return None


def counter(module):
    """How many checks the suite has made so far, or None when it has no counter of a known name."""
    return suite_value(module, COUNTER_NAMES, int)


def run_one(module, fn, tmp):
    """(problems, checks made) for one test group run through the suite's runner."""
    missing = [what for what, names, kind in (("check counter", COUNTER_NAMES, int), ("failure list", FAILURE_NAMES, list))
               if suite_value(module, names, kind) is None]
    if missing:  # KI-208: without them a failed or empty run looks like a pass (PASS checks=0)
        return [f"REG_NO_COUNTER {fn.__name__}: the suite has no {' and no '.join(missing)} ("
                + "; ".join(" / ".join(n) for w, n in (("check counter", COUNTER_NAMES), ("failure list", FAILURE_NAMES))
                            if w in missing)
                + "), so a failed or empty run cannot be told from a pass; give the suite one"], None
    failures = suite_value(module, FAILURE_NAMES, list)
    skipped = suite_value(module, SKIP_NAMES, list)
    before = (counter(module), len(failures), len(skipped) if isinstance(skipped, list) else 0)
    args = (tmp,) if inspect.signature(fn).parameters else ()
    try:
        runner = getattr(module, "guarded", None)
        runner(fn, *args) if callable(runner) else fn(*args)
    except Exception as error:  # noqa: BLE001 - a crash is this test's failure; the others still run
        return [f"REG_CRASH {fn.__name__}: {type(error).__name__}: {str(error)[:300]}"], 0
    problems = []
    made = (counter(module) or 0) - (before[0] or 0)
    if isinstance(skipped, list) and len(skipped) > before[2]:
        problems.append(f"REG_SKIPPED {fn.__name__}: {'; '.join(map(str, skipped[before[2]:]))[:300]}")
    if len(failures) > before[1]:
        new = failures[before[1]:]  # strings, or (name, detail) pairs in the agy suite
        problems.append(f"REG_FAILED {fn.__name__}: {len(new)} check(s) failed: "
                        + " | ".join((": ".join(map(str, f)) if isinstance(f, tuple) else str(f))[:200] for f in new[:3]))
    if not problems and made <= 0:
        problems.append(f"REG_NO_CHECKS {fn.__name__}: ran but made no check")
    return problems, made


def runs_in_main(module, name):
    """main() names the test, or a function of the same suite that main() calls names it (5.0.0 C4: a suite may keep
    its list in a helper such as `all_groups()`); one level deep, so a test no list names is still REG_NOT_IN_SUITE."""
    main = getattr(module, "main", None)
    if not callable(main):
        return False
    named = re.compile(r"(?<![\w])" + re.escape(name) + r"(?![\w])")
    try:
        source = inspect.getsource(main)
    except (OSError, TypeError):
        return False
    if named.search(source):
        return True
    for called in sorted(set(re.findall(r"(?<![\w.])([A-Za-z_]\w*)\s*\(", source))):
        helper = getattr(module, called, None)
        if helper is main or not inspect.isfunction(helper) or helper.__module__ != module.__name__:
            continue
        try:
            if named.search(inspect.getsource(helper)):
                return True
        except (OSError, TypeError):
            continue
    return False


def no_code_change(ki, evidence):
    """5.0.0 C4: red and green are both `N/A（reason）` - the row changed no code, so no test can go red then green."""
    sides = {}
    for side, sha, reason in ki.RED_GREEN.findall(evidence):
        sides.setdefault(side.lower(), []).append(not sha and bool(reason.strip()))
    return {"red", "green"} <= set(sides) and all(all(v) for v in sides.values())


def ledger_problems(path, entries, layers):
    """(problems, warnings) comparing the registry with a known-issues ledger."""
    spec = importlib.util.spec_from_file_location("known_issues_check", HERE / "known_issues_check.py")
    ki = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(ki)
    rows = ki.read_rows(pathlib.Path(path).read_text(encoding="utf-8"))
    if not rows:
        raise ValueError(f"{pathlib.Path(path).name}: no ledger table")
    tested = {k for e in entries for k in kis(e)}
    problems, warnings, known = [], [], {r["id"] for r in rows}
    for row in rows:
        if row["kind"] == "done" and ki.row_layers(row["layer"]) & set(layers) and row["id"] not in tested \
                and not no_code_change(ki, row["evidence"]):
            problems.append(f"REG_DONE_KI_NO_TEST {row['id']}: done in the ledger, no registered regression test")
    for k in sorted(tested - known):
        warnings.append(f"WARN REG_KI_UNKNOWN {k}: registered, not in the ledger")
    return problems, warnings


CHANGELOG_HEADING = re.compile(r"^##\s+v?(\S+?)(?:[（(\s]|$)", re.M)  # as release.changelog_versions


def previous_release(repo):
    """5.0.0 C3L4 (KI-242): (version, how it was found) of the release before the version under work (--since previous).
    The top `## ` heading of CHANGELOG.md (else CHANGELOG-upstream.md) is the version under work; VERSION below it
    means not released yet, so VERSION is the previous release; VERSION at it (bumped on the release commit) means the
    highest heading below it is. No CHANGELOG heading: VERSION, as without --since."""
    version = (repo / "VERSION").read_text(encoding="utf-8").strip() if (repo / "VERSION").is_file() else ""
    for name in ("CHANGELOG.md", "CHANGELOG-upstream.md"):
        path = repo / name
        if path.is_file():
            heads = [v for v in CHANGELOG_HEADING.findall(path.read_text(encoding="utf-8-sig")) if version_key(v)]
            if heads:
                break
    else:
        return version, "VERSION (no CHANGELOG heading)"
    top = heads[0]
    if version_key(version) and version_key(version) < version_key(top):
        return version, f"VERSION {version}: {name} top {top} is not released yet"
    older = [v for v in heads[1:] if version_key(v) < version_key(top)]
    if not older:
        return "0.0.0", f"{name} has no heading below {top}"
    return max(older, key=version_key), f"the {name} heading below {top} (VERSION {version or 'missing'})"


def run_new(a, repo, registry, entries):
    # 5.0.0 C2W (KI-004): --since names the previous release (release.py: VERSION already says the new one)
    if a.since == "previous":  # 5.0.0 C3L4 (KI-242): CI, where VERSION alone finds nothing new on a release commit
        a.since, how = previous_release(repo)
        print(f"--since previous: {a.since} ({how})")
    released = a.since or ((repo / "VERSION").read_text(encoding="utf-8").strip() if (repo / "VERSION").is_file() else "")
    base = version_key(released)
    if base is None:
        print(f"FAIL {'--since' if a.since else 'VERSION'}: {released!r} is not a version (needed to tell new tests)")
        print("REGRESS: FAIL new=0 runs=0")
        return 2
    new = [e["name"] for e in entries if version_key(e.get("added")) and version_key(e["added"]) > base
           and (not a.only or e["name"] in a.only)]
    print(f"new tests (added after {released}): {len(new)}")
    for name in new:
        print(f"  {name}")
    if not new:
        print(f"REGRESS: PASS new=0 runs=0 (nothing added after {released})")
        return 0
    command = [sys.executable, "-I", "-X", "utf8", str(pathlib.Path(__file__).resolve()), "--repo", str(repo),
               *(["--registry", str(registry)] if a.registry else []), *[f"--layer={x}" for x in a.layer], "--only", *new]
    done = subprocess.run([sys.executable, "-I", "-X", "utf8", str(HERE / "repeat_groups.py"), "--count", str(a.count),
                           "--timeout", str(a.timeout), "--", *command], capture_output=True, encoding="utf-8",
                          errors="replace", stdin=subprocess.DEVNULL)
    out = done.stdout or ""
    print(out.rstrip())
    last = next((l for l in reversed(out.splitlines()) if l.startswith("REPEAT:")), "")
    result = last.split()[1] if len(last.split()) > 1 else "FAIL"
    if result not in ("PASS", "FLAKY", "FAIL"):
        result = "FAIL"
    if not last:
        print(f"  - repeat_groups gave no REPEAT line (exit {done.returncode}): {(done.stderr or '')[-300:]}")
    print(f"REGRESS: {result} new={len(new)} runs={a.count}")
    return 0 if result == "PASS" and done.returncode == 0 else 1


def main(argv=None):
    if hasattr(sys.stdout, "reconfigure"):  # before parse_args: --help prints during parsing (tests swap stdout)
        sys.stdout.reconfigure(encoding="utf-8")
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--repo", default=str(HERE.parent), help="the checkout whose suites run (default: this one)")
    ap.add_argument("--registry", help="the registry (default <repo>/tools/REGRESSIONS.json and every "
                    "<repo>/adapters/<x>/REGRESSIONS.json)")
    ap.add_argument("--layer", action="append", default=[], help="a layer this checkout holds (default base)")
    ap.add_argument("--only", nargs="+", default=[], metavar="NAME", help="only these registered tests")
    ap.add_argument("--check", action="store_true", help="static checks only; nothing runs")
    ap.add_argument("--new", action="store_true", help="run the tests added after VERSION --count times")
    ap.add_argument("--count", type=int, default=3, help="runs for --new (default 3)")
    ap.add_argument("--since", help="with --new: new means added after this version, not after VERSION (release.py "
                    "passes the previous release; `previous`: read it from CHANGELOG.md and VERSION, what CI passes)")
    ap.add_argument("--timeout", type=int, default=1800, help="seconds per run for --new (default 1800)")
    ap.add_argument("--ledger", help="a known-issues ledger: each done row needs a registered test")
    ap.add_argument("--layer-repo", action="append", default=[], metavar="LAYER=DIR", help="5.0.2 (KI-336): the checkout "
                    "of another layer; the tests registered for it must exist there (looked up, not run)")
    a = ap.parse_args(argv)
    a.layer = sorted({"base" if x.lower() in BASE_LAYERS else x.lower() for x in a.layer} or {"base"})
    try:
        others = layer_dirs(a.layer_repo)
    except ValueError as error:
        print(f"FAIL {error}")
        print("REGRESS: FAIL tests=0 run=0 failed=0 skipped=0 other_layer=0")
        return 2
    repo = pathlib.Path(a.repo).resolve()
    registry = pathlib.Path(a.registry) if a.registry else repo / "tools" / "REGRESSIONS.json"
    # 5.0.0 C2W: a variant's own tests live in adapters/<x>/REGRESSIONS.json (read with the base file)
    paths = [registry] + ([] if a.registry else sorted((repo / "adapters").glob("*/REGRESSIONS.json")))
    entries, problems, where = [], [], {}
    for path in paths:
        try:
            more, found = load_registry(path)
        except (OSError, UnicodeDecodeError, ValueError) as error:
            reason = error if isinstance(error, ValueError) else f"cannot be read ({type(error).__name__})"
            print(f"FAIL {path.name if path == registry else path.relative_to(repo).as_posix()}: {reason}")
            print("REGRESS: FAIL tests=0 run=0 failed=0 skipped=0 other_layer=0")
            return 2
        label = path.name if path == registry else path.relative_to(repo).as_posix()
        for entry in more:
            name = entry.get("name")
            if name in where and where[name] != label:
                found.append(f"REG_DUPLICATE {name}: listed in {where[name]} and in {label}")
            where.setdefault(name, label)
        entries, problems = entries + more, problems + found
    if a.new:
        if a.count < 2:
            print("REGRESS: NOT_RUN --count must be at least 2 (one run cannot show a flaky test)")
            return 2
        if problems:
            for p in problems:
                print(f"  - {p}")
            print("REGRESS: FAIL new=0 runs=0 (fix the registry first)")
            return 1
        return run_new(a, repo, registry, entries)
    warnings = []
    names = {e.get("name") for e in entries}
    for name in a.only:
        if name not in names:
            problems.append(f"REG_UNKNOWN_ONLY {name}: not in {' / '.join(sorted(set(where.values())) or [registry.name])}")
    chosen = [e for e in entries if e.get("name") and (not a.only or e["name"] in a.only)]
    if a.ledger:
        try:
            more, notes = ledger_problems(a.ledger, entries, a.layer)
        except (OSError, UnicodeDecodeError, ValueError) as error:
            print(f"FAIL ledger: {error}")
            print("REGRESS: FAIL tests=0 run=0 failed=0 skipped=0 other_layer=0")
            return 2
        problems += more
        warnings += notes
    suites, other, ran, failed, skipped_n = {}, 0, 0, 0, 0
    tmp = None if a.check else pathlib.Path(tempfile.mkdtemp(prefix="dw_regress_")).resolve()
    lines, path_before = [], list(sys.path)
    try:
        for index, entry in enumerate(chosen):
            name, layer = entry["name"], layer_of(entry)
            number = re.match(r"^test_ki_(\d+)_", name)
            if number and not any(k.endswith("-" + number.group(1)) or k == f"KI-{int(number.group(1)):03d}"
                                  for k in kis(entry)):
                warnings.append(f"WARN REG_KI_NAME {name}: name says KI-{number.group(1)}, ki is {entry.get('ki')}")
            warnings += layer_notes(entry, set(a.layer) | set(others))
            suite_path = repo / str(entry.get("suite") or DEFAULT_SUITE)
            if layer in others and layer not in a.layer:  # 5.0.2 (KI-336)
                other += 1
                there = others[layer] / str(entry.get("suite") or DEFAULT_SUITE)
                got = [] if defines(there, name) else [
                    f"REG_MISSING {name}: not defined in {there.name} of the {layer} checkout (removed or renamed); "
                    + elsewhere(others[layer], there, name) if there.is_file() else
                    f"REG_SUITE_MISSING {name}: {entry.get('suite') or DEFAULT_SUITE} is not in the {layer} checkout"]
                failed += bool(got)
                lines.append(("FAIL" if got else "OK  ", f"{name} [layer {layer}: exists there, not run]" if not got
                              else name, got, None, entry))
                continue
            if not suite_path.is_file():
                if layer in a.layer:
                    lines.append(("FAIL", name, [f"REG_SUITE_MISSING {name}: {entry.get('suite') or DEFAULT_SUITE} "
                                                 f"is not in this checkout (layer {layer})"]))
                    failed += 1
                else:
                    other += 1
                    warnings.append(f"WARN REG_OTHER_LAYER {name}: layer {layer}, suite "
                                    f"{entry.get('suite') or DEFAULT_SUITE} is not in this checkout; run it there "
                                    f"(--layer-repo {layer}=DIR looks whether it exists)")
                continue
            if suite_path not in suites:
                try:
                    suites[suite_path] = load_suite(suite_path)
                except Exception as error:  # noqa: BLE001 - the suite itself is broken
                    print(f"FAIL {suite_path.name}: cannot be loaded ({type(error).__name__}: {error})")
                    print("REGRESS: FAIL tests=0 run=0 failed=0 skipped=0 other_layer=0")
                    return 2
            module = suites[suite_path]
            fn = getattr(module, name, None)
            if not callable(fn):
                lines.append(("FAIL", name, [f"REG_MISSING {name}: not defined in {suite_path.name} (removed or "
                                             f"renamed); ki {', '.join(kis(entry))}; "
                                             + elsewhere(repo, suite_path, name)]))
                failed += 1
                continue
            got = [] if runs_in_main(module, name) else [f"REG_NOT_IN_SUITE {name}: {suite_path.name} main() does not "
                                                          "run it"]
            made = None
            if not a.check:
                own = tmp / f"{index:04d}_{name}"[:60]  # 5.0.0 C2W: each test in a temp folder of its own
                own.mkdir()
                more, made = run_one(module, fn, own)
                got += more
                ran += 1
                skipped_n += any(p.startswith("REG_SKIPPED") for p in more)
            failed += bool(got)
            lines.append(("FAIL" if got else "OK  ", name, got, made, entry))
    finally:
        sys.path[:] = path_before  # a suite's folder goes first only while it runs (tests call main() in-process)
        if tmp is not None:
            shutil.rmtree(tmp, ignore_errors=True)
    for line in lines:
        status, name, got = line[0], line[1], line[2]
        # checks= only on OK lines: repeat_groups compares FAIL lines across runs, which must not differ by a count
        extra = (f" ({', '.join(kis(line[4]))}" + (f", checks={line[3]})" if line[3] is not None and status != "FAIL"
                                                    else ")")) if len(line) > 3 else ""
        print(f"{status} {name}{extra}")
        for p in got:
            print(f"  - {p}")
    for p in problems:
        print(f"  - {p}")
    for w in warnings:
        print(f"  ~ {w}")
    bad = bool(problems) or failed > 0
    tail = "mode=check" if a.check else f"run={ran} failed={failed} skipped={skipped_n}"
    print(f"REGRESS: {'FAIL' if bad else 'PASS'} tests={len(chosen)} {tail} other_layer={other}")
    return 1 if bad else 0


if __name__ == "__main__":
    try:
        sys.exit(main())
    except KeyboardInterrupt:
        sys.exit(130)
    except Exception as error:  # the top level hides tracebacks; the problem is still reported
        print(f"FAIL regress_all: internal error ({type(error).__name__})")
        sys.exit(2)

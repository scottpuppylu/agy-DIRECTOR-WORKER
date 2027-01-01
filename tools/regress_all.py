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
5.1.0 (KI-336), "not in this layer" and "does not exist" are told apart:
  --layer-repo LAYER=DIR  (repeatable) the checkout of another layer: its tests are looked up there by name (read, not
                          run). Found: OK; not defined in its suite: FAIL REG_MISSING; no such suite: REG_SUITE_MISSING.
                          Without it REG_OTHER_LAYER only says that nobody looked.
  REG_MISSING             also says where the name is when another self-test of this checkout has it (the row names the
                          wrong layer or suite); otherwise it is in none of them.
  ~ WARN REG_UNKNOWN_LAYER    the layer is neither base, cld, agy, cdx nor dsh, not given by --layer / --layer-repo (a typo)
  ~ WARN REG_LAYER_MISMATCH   the suite belongs to another layer than the row says

  regress_all.py [--repo DIR] [--registry FILE] [--layer LAYER ...] [--only NAME ...] [--check] [--ledger FILE]
                 [--layer-repo LAYER=DIR ...]
  regress_all.py --new [--count 3] [--since VERSION] [--part K/N] [--timeout S] ...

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

6.0.0 (KI-407), nothing may get lost when things are merged:
  regress_all.py --kept OLD [--repo DIR] [--write-list FILE] [--old-logs LOG... --new-logs LOG...]
       lists all that the version OLD offers (a folder, or a tag / commit of the repo) and looks for each of it here: tools,
       sub-commands, options and what they accept, exit codes, what a tool can report, guard rules and what they do, hook
       events, settings, templates and their fields, sections of the documents, tests and every single check of them. Works
       for any project: give the two places. What is not the same needs a row in tools/KEPT.json:
         {"schema": "dw-kept/1", "from": "<the earlier version>", "rows": [
           {"kind": "option", "name": "tools/a.py --x", "to": "tools/b.py --x"},     moved; the new place must exist
           {"kind": "check", "name": "...", "now": "...", "because": "whose decision, or which mistake"}, still there, but it
                                                       does something else ("now": what replaced it; or "changed": in words)],
          "calls": [{"args": ["tools/a.py", "--x"], "files": {"in.txt": "..."}}]}    run in both; same exit code and reports
       A row of what used to stop something and only reminds now: "as": "reminder" and "seen": where the agent sees it. While
       nobody has shown that it gets there: "not_proven": "..." - it passes here, and release.py stops on it.
       The file is public: give the reason and the KI number; put what the user said into a clear sentence first, same
       meaning and same strength; his own sentence stays in the local record (KI-553).
       First line `KEPT: PASS|FAIL ... lost_or_not_explained=n not_proven=n`; exit 0 / 1, and 2 when it could not look.
  regress_all.py --kept OLD --old-tests [--part K/N] [--jobs N] [--only GROUP ... [--dealt]] [--looks-at [--old-side FILE]]
       OLD's own self-test on the tools of this version: what it caught before it still catches. A group that differs needs a
       row of kind "old test" ("by": our own test that shows the same for certain, run when the old one fails by chance). Last lines
       `KEPT_BEHAVIOUR: PASS|FAIL`, then the groups.
       KI-552: OLD's tools can write into a real project above the temporary folder, so there nothing starts: `KEPT_BEHAVIOUR: NOT_CHECKED`, exit 2.
       KI-419: that self-test also runs on OLD's own tools, and every call it makes of a tool is written down for both: the bad
       examples are the calls OLD stopped (a failing exit code, a hook answer deny / block / ask). `FOUNDATION: PASS|FAIL
       stopped_by_old=n stopped_by_new=n let_through=n allowed=n not_compared=n; passed_by_old=n stopped_now=n not_seen=n`: one call
       this version lets through (stopped before, asked or passed now) fails it, and so does a group of which not every call was seen (KI-516).
       KI-525: when not one call was compared the line is `FOUNDATION: NOT_COMPARED 沒有比到`, exit 2: no pass. Each group without a compared call is
       named with the reason in `NOTHING_TO_COMPARE`; with --dealt (one machine's share of a round) that is no failure. Only a row of kind "looser" allows one, for two reasons:
         {"kind": "looser", "name": GROUP, "tool": "x.py", "call": "a piece of its arguments",
          "user_words": "where his words are on record", "covers": "what it covers"}
         {... "false_stop": "KI-n", "happened": "the real case", "still_caught": "a check: the bad one of that kind is stopped"}
       A row that lacks these fails. The work orders of tools/samples/orders (real ones, names taken out) and every broken form of
       them (each field, row, cell and section taken out, blank or filled with words that say nothing) are checked by both too:
       the line `ORDERS:`, group `orders`. `--record LOG SUITE ...` is how it runs a suite.

6.0.0 (KI-472), making the tests of any project fast without losing one; none of these needs a registry:
  regress_all.py --tests-from OLD [--to REV] [--repo DIR] [--tests GLOB ...] [--old-logs FILE ...] [--new-logs FILE ...]
                 [--moved MAP.json] [--write-list TABLE.md]
       where every single check of the test files of OLD (a commit) is now: same file, moved, rewritten (the nearest one is shown), gone, or
       fewer copies (the same line stood there 3 times and now once: what a shared preparation loses first). --old-logs / --new-logs, JUnit
       XML or TAP of both: also what ran before and does not run now. MAP.json {"old line": "where it is now and why it is the same"}: what
       somebody has looked at. Last line `CHECK_MAP: OK|WARN|NOT_CHECKED`, exit 0 / 1 / 3. It cannot see a loop with fewer rounds.
  regress_all.py --each TESTS.json [--tests GLOB ...] [--part K/N] [--jobs N] [--changed REV] [--learn] [-- COMMAND ... {file}]
       runs every test file by itself, the longest first, and says how long each took. TESTS.json is written by --learn:
         {"schema": "dw-tests/1", "command": ["python", "-m", "pytest", "-q", "{file}"], "all_when": ["package.json"],
          "tests": {"tests/test_a.py": {"seconds": 12, "print": "...", "only": ["src/a.py", "tests/helpers/"], "holds": "..."}}}
       --part K/N   the K-th of N shares of about the same seconds, for N machines at the same time
       --changed R  after a change since R only the files it can reach, all when that cannot be told. `only` is what a person writes: what the
                    file looks at (`src/` a folder). --learn runs the file with nothing else there, and only when exit code and output are the
                    same is the list used (`holds`). A file without a proven list always runs. What did not run is named, never called passed.
       TIMES_OLD    a quarter or more of the files are new or other than when they were timed
       Last line `EACH: PASS|FAIL|NOT_RUN`, exit 0 / 1 / 2. Before a release: without --changed.

The last line is `REGRESS: PASS|FAIL tests=n run=n failed=n skipped=n other_layer=n` (`mode=check` with --check).
Exit 0 pass, 1 fail, 2 cannot run (no registry, unreadable JSON, no suite to load). Standard library only.
"""
import argparse
import ast
import base64
import collections
import concurrent.futures
import contextlib
import datetime
import difflib
import fnmatch
import functools
import gc
import hashlib
import importlib.util
import inspect
import io
import itertools
import json
import marshal
import os
import pathlib
import queue
import re
import shlex
import shutil
import subprocess
import sys
import tarfile
import tempfile
import threading
import time
import uuid
import xml.etree.ElementTree
import zlib

HERE = pathlib.Path(__file__).resolve().parent
SCHEMA = "dw-regressions/1"
DEFAULT_SUITE = "tools/selftest.py"
EXTRA_SUITES = "tools/selftests/"  # 6.0.0: test files DEFAULT_SUITE runs too
REQUIRED = ("name", "ki", "added", "expect")
VERSION_RE = re.compile(r"^\d+\.\d+\.\d+$")
KI_RE = re.compile(r"^KI-\d+$")
BASE_LAYERS = ("base", "基板")
LAYER_FOLDERS = {"cld": "adapters/claude", "agy": "adapters/antigravity", "cdx": "adapters/codex",
                 "dsh": "adapters/deepseek"}  # 5.1.0 (KI-336): where each variant keeps its suite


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
    """5.1.0 (KI-336): the layer a suite path belongs to, None when it is no known place."""
    folder = suite.replace("\\", "/").rpartition("/")[0]
    return "base" if folder == "tools" else next((k for k, v in LAYER_FOLDERS.items() if v == folder), None)


def defines(path, name):
    """5.1.0 (KI-336): the file has a function of that name (read, never loaded: another checkout's code). 6.0.0: selftest.py
    runs the groups of selftests/ beside it, so they are its own."""
    more = sorted(path.parent.glob("selftests/test_*.py")) if path.name == "selftest.py" else []
    try:
        text = "\n".join(p.read_text(encoding="utf-8-sig", errors="replace") for p in [path, *more])
    except OSError:
        return False
    return bool(re.search(rf"^[ \t]*(?:async[ \t]+)?def[ \t]+{re.escape(name)}[ \t]*\(", text, re.M))


def layer_notes(entry, held):
    """5.1.0 (KI-336): warnings about a row whose layer is unknown or is not the layer of its suite."""
    name, layer, suite = entry["name"], layer_of(entry), str(entry.get("suite") or DEFAULT_SUITE)
    owner = suite_layer(suite)
    if layer != "base" and layer not in LAYER_FOLDERS and layer not in held:
        return [f"WARN REG_UNKNOWN_LAYER {name}: layer {layer!r} is none of base, {', '.join(LAYER_FOLDERS)}; fix the "
                "row's layer"]
    if owner and layer != owner and layer in ("base", *LAYER_FOLDERS):
        return [f"WARN REG_LAYER_MISMATCH {name}: layer {layer}, but {suite} is the suite of layer {owner}; "
                + (f"layer {layer} has {LAYER_FOLDERS[layer]}/selftest_*.py" if layer != "base" else "fix one of them")]
    return []


def adapter_files(top, pattern):
    """The files adapters/*/PATTERN below TOP, without the backup folders of an upgrade (variant_info.py)."""
    spec = importlib.util.spec_from_file_location("dw_variant_info", pathlib.Path(__file__).with_name("variant_info.py"))
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module.adapter_files(top, pattern)


def elsewhere(repo, suite, name):
    """5.1.0 (KI-336): where a name that its suite lacks is: another self-test of this checkout, or nowhere."""
    files = [repo / "tools" / "selftest.py", *sorted((repo / "tools" / "selftests").glob("test_*.py")), *adapter_files(repo, "selftest*.py")]
    found = [f.relative_to(repo).as_posix() for f in files if f != suite and defines(f, name)]
    return f"it is in {', '.join(found)}: fix the row's layer / suite" if found else "in no self-test of this checkout"


def layer_dirs(values):
    """5.1.0 (KI-336): {layer: checkout} of --layer-repo LAYER=DIR."""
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
    started, answers = subprocess.run, getattr(module, "smart_run", None)
    try:
        subprocess.run = answers if callable(answers) else started  # 6.0.0 (KI-391): the suite's own way to call the tools
        runner = getattr(module, "guarded", None)
        runner(fn, *args) if callable(runner) else fn(*args)
    except Exception as error:  # noqa: BLE001 - a crash is this test's failure; the others still run
        return [f"REG_CRASH {fn.__name__}: {type(error).__name__}: {str(error)[:300]}"], 0
    finally:
        subprocess.run = started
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
    if name in getattr(module, "EXTRA_GROUPS", ()):  # 6.0.0: a group of selftests/, which main() runs all of
        return True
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


def newer(entries, released):
    """The names of the rows added after that version; the version must be one."""
    base = version_key(released)
    return [e["name"] for e in entries if version_key(e.get("added")) and version_key(e["added"]) > base]


def new_here(repo, paths=None, since=None):
    """6.0.0 (KI-499): (the previous release, or `since`; the tests of this checkout added after it): what --new --since runs."""
    paths = paths or [repo / "tools" / "REGRESSIONS.json", *adapter_files(repo, "REGRESSIONS.json")]
    was = since or previous_release(repo)[0]
    return was, list(dict.fromkeys(name for path in paths for name in newer(load_registry(path)[0], was)))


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
    new = [name for name in newer(entries, released) if not a.only or name in a.only]
    print(f"new tests (added after {released}): {len(new)}")
    for name in new:
        print(f"  {name}")
    if not new:
        print(f"REGRESS: PASS new=0 runs=0 (nothing added after {released})")
        return 0
    share = ""
    if a.part:  # 6.0.0 (KI-391): the shares run on machines of their own; all of them together are the whole
        k, _, n = a.part.partition("/")
        if not (k.isdigit() and n.isdigit() and 1 <= int(k) <= int(n)):
            print(f"FAIL --part {a.part!r}: write K/N, K from 1 to N")
            print("REGRESS: FAIL new=0 runs=0")
            return 2
        new, share = new[int(k) - 1::int(n)], f" part={a.part} NOT_THE_WHOLE"
        print(f"part {a.part}: {len(new)} of them: {', '.join(new)}")
        if not new:
            print(f"REGRESS: PASS new=0 runs=0{share}")
            return 0

    def repeated(names):
        command = [sys.executable, "-I", "-X", "utf8", str(pathlib.Path(__file__).resolve()), "--repo", str(repo),
                   *(["--registry", str(registry)] if a.registry else []), *[f"--layer={x}" for x in a.layer], "--only", *names]
        return subprocess.run([sys.executable, "-I", "-X", "utf8", str(HERE / "repeat_groups.py"), "--count", str(a.count), "--jobs", str(a.jobs),
                               "--timeout", str(a.timeout), "--", *command], capture_output=True, encoding="utf-8",
                              errors="replace", stdin=subprocess.DEVNULL)
    # 6.0.0 (KI-499): a run goes through its tests one by one, so with more --jobs than runs the tests are dealt out as well
    hands = min(max(1, a.jobs // a.count), len(new))
    results = []
    with concurrent.futures.ThreadPoolExecutor(hands) as pool:
        for names, done in zip([new[i::hands] for i in range(hands)], pool.map(repeated, [new[i::hands] for i in range(hands)])):
            out = done.stdout or ""
            print(out.rstrip())
            last = next((l for l in reversed(out.splitlines()) if l.startswith("REPEAT:")), "")
            result = last.split()[1] if len(last.split()) > 1 else "FAIL"
            if not last:
                print(f"  - repeat_groups gave no REPEAT line (exit {done.returncode}): {(done.stderr or '')[-300:]}")
            results.append("PASS" if result == "PASS" and done.returncode == 0 else "FLAKY" if result == "FLAKY" else "FAIL")
            if results[-1] == "PASS":
                print("REPEATED " + json.dumps({"runs": a.count, "names": names}))  # what the last job of the cloud counts
    result = max(results, key=("PASS", "FLAKY", "FAIL").index)
    print(f"REGRESS: {result} new={len(new)} runs={a.count}{share}")
    return 0 if result == "PASS" and done.returncode == 0 else 1


# ---- 6.0.0 KI-407: --kept -------------------------------------------------------------------------------------------
KEPT_FILE = "tools/KEPT.json"
KEPT_SCHEMA = "dw-kept/1"
SUITE_FILES = ("tools/REGRESSIONS.json", "tools/RULES_REGISTRY.json", "tools/GUARD_CLAIMS.json", "tools/SELFTEST_GROUPS.json")  # name tests
SAYS_CODE = re.compile(r"\b[A-Z][A-Z0-9]*(?:_[A-Z0-9]+)+\b")
HOOK_EVENTS = {"PreToolUse", "PostToolUse", "UserPromptSubmit", "SessionStart", "SessionEnd", "Stop", "SubagentStop",
               "PreCompact", "Notification"}
CHECKERS = {"check", "check_true", "expect", "expect_true", "expect_in", "ok"}


def tree_of(place, repo):
    """{path: bytes} of a version: a folder, or a commit / tag of the repo."""
    folder = pathlib.Path(place)
    if folder.is_dir():
        listed = subprocess.run(["git", "ls-files", "-z", "-co", "--exclude-standard"], cwd=folder, capture_output=True,
                                stdin=subprocess.DEVNULL) if (folder / ".git").exists() else None
        names = [n for n in listed.stdout.decode("utf-8").split("\0") if n] if listed and listed.returncode == 0 else [
            p.relative_to(folder).as_posix() for p in folder.rglob("*") if p.is_file() and "__pycache__" not in p.parts]
        return {n: (folder / n).read_bytes() for n in sorted(names) if (folder / n).is_file()}
    done = subprocess.run(["git", "archive", "--format=tar", str(place)], cwd=repo, capture_output=True, stdin=subprocess.DEVNULL)
    if done.returncode:
        raise ValueError(f"{place}: no such folder, and no such version in {repo}: {done.stderr.decode('utf-8', 'replace').strip()[-200:]}")
    with tarfile.open(fileobj=io.BytesIO(done.stdout)) as tar:
        return {m.name: tar.extractfile(m).read() for m in tar.getmembers() if m.isfile()}


def words_of(node):
    """The text of a constant, or of an f-string with {} for what is filled in; None for anything else."""
    if isinstance(node, ast.Constant) and isinstance(node.value, str):
        return node.value
    if isinstance(node, ast.JoinedStr):
        return "".join(str(v.value) if isinstance(v, ast.Constant) else "{}" for v in node.values)
    if isinstance(node, ast.BinOp) and isinstance(node.op, ast.Add):
        both = words_of(node.left), words_of(node.right)
        return "".join(x if x is not None else "{}" for x in both) if any(x is not None for x in both) else None
    return None


def python_parts(path, text, out):
    """What a Python file offers: sub-commands, options, exit codes, what it can report, hook events; its tests and checks."""
    try:
        tree = ast.parse(text)
    except (SyntaxError, ValueError):
        return out.update({("unreadable", path): "not Python that can be read"})
    is_test = re.search(r"(?:^|/)(?:test_[^/]*|[^/]*_test|selftest[^/]*|conftest)\.py$", path)
    docs = {id(n.body[0].value) for n in ast.walk(tree) if isinstance(n, (ast.Module, ast.FunctionDef, ast.ClassDef, ast.AsyncFunctionDef))
            and n.body and isinstance(n.body[0], ast.Expr)}
    for node in ast.walk(tree):
        if isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef)):
            if node.name.startswith("test_"):
                out[("test", node.name)] = ""
            if node.name == "main" and not is_test:
                for r in ast.walk(node):
                    if isinstance(r, ast.Return) and r.value is not None:
                        for c in ast.walk(r.value):
                            if isinstance(c, ast.Constant) and type(c.value) is int and 0 <= c.value < 256:
                                out[("exit code", f"{path} {c.value}")] = ""
        elif isinstance(node, ast.Call):
            name = node.func.attr if isinstance(node.func, ast.Attribute) else getattr(node.func, "id", "")
            first = words_of(node.args[0]) if node.args else None
            if is_test:
                if name in CHECKERS and first:
                    out[("check", first)] = out.get(("check", first), 0) + 1
            elif name == "add_parser" and first:
                out[("command", f"{path} {first}")] = ""
            elif name == "add_argument" and first:
                flags = [words_of(x) for x in node.args]
                more = {k.arg: ast.unparse(k.value) if hasattr(ast, "unparse") else ast.dump(k.value) for k in node.keywords
                        if k.arg in ("choices", "action", "required", "nargs", "type", "default")}
                for flag in flags:
                    if flag:
                        key = ("option", f"{path} {flag}")
                        out[key] = sorted({*out.get(key, []), json.dumps(more, sort_keys=True, ensure_ascii=False)})
        elif isinstance(node, ast.Constant) and isinstance(node.value, str) and not is_test and id(node) not in docs:
            for code in SAYS_CODE.findall(node.value):
                out[("report", f"{path} {code}")] = ""
            if node.value in HOOK_EVENTS:
                out[("hook event", f"{path} {node.value}")] = ""
    return None


def wider(old, new):
    """The same option, only with more words to choose from."""
    def split(rows):
        rows = [json.loads(r) for r in rows]
        return {json.dumps({k: v for k, v in r.items() if k != "choices"}, sort_keys=True): r.get("choices", "") for r in rows}
    before, after = split(old), split(new)
    try:
        return before.keys() == after.keys() and all(
            after[k] == v or v and after[k] and set(ast.literal_eval(v)) <= set(ast.literal_eval(after[k])) for k, v in before.items())
    except (ValueError, SyntaxError, TypeError):
        return False


def schema_keys(node, at=""):
    for name, sub in (node.get("properties") or {}).items() if isinstance(node, dict) else ():
        yield at + name
        yield from schema_keys(sub, f"{at}{name}.")


def offered(tree):
    """{(kind, name): detail} of a version: everything a user or another tool can call, read, fill in or rely on."""
    out = {}
    for path, raw in tree.items():
        if "/samples/" in path or raw[:4096].count(0):
            continue
        text = raw.decode("utf-8-sig", "replace").replace("\r\n", "\n")
        kind = "tool" if path.endswith(".py") else "template" if path.startswith("templates/") else "file"
        out[(kind, path)] = ""
        if path.endswith(".py"):
            python_parts(path, text, out)
        elif path.endswith((".js", ".ts", ".tsx", ".jsx", ".mjs")):
            for name in re.findall(r"""\b(?:it|test|describe)\(\s*(["'`])(.+?)\1""", text):
                out[("test", name[1])] = ""
        elif path.endswith(".md") and "CHANGELOG" not in path.upper():
            fenced = False
            for line in text.split("\n"):
                fenced ^= line.lstrip().startswith("```")
                if not fenced and re.match(r"#{1,4} \S", line):
                    out[("section", f"{path}#{line.lstrip('# ').strip()}")] = ""
                if path.startswith("templates/"):
                    for name in re.findall(r"^(?:[-*] )?([A-Z][A-Z0-9_]{2,}) ?[:：=]", line):
                        out[("field", f"{path} {name}")] = ""
        elif path.endswith("CHANGELOG.md"):
            out.update({("issue", ki): "" for ki in re.findall(r"KI-\d+", text)})
        if path.endswith(".json"):
            try:
                data = json.loads(text)
            except ValueError:
                continue
            if path.endswith(".schema.json"):
                out.update({("setting", f"{path} {k}"): "" for k in schema_keys(data)})
            rows = data.get("rules") or data.get("tests") if isinstance(data, dict) else None
            for row in rows if isinstance(rows, list) else ():
                if isinstance(row, dict) and (row.get("id") or row.get("name")):
                    # what a guard rule does, not how it says it; of the other tables only that the row is there
                    does = {k: v for k, v in row.items() if k not in ("reason", "allowed", "about", "purpose")} if "guard_rules" in path else ""
                    out[("rule" if row.get("id") else "registered test", f"{path} {row.get('id') or row['name']}")] = does
    return out


def group_counts(names):
    """{test group: [passed, checks, seconds]} of the logs of full runs, or of all the parts of one."""
    out = {}
    for name in names:
        for group, ok, whole, sec in re.findall(r"\[\d+/\d+\] \w+ (test_\w+) (\d+)/(\d+) (\d+)s\b",
                                                pathlib.Path(name).read_text(encoding="utf-8", errors="replace")):
            row = out.setdefault(group, [0, 0, 0])
            row[:] = [max(row[0], int(ok)), max(row[1], int(whole)), max(row[2], int(sec))]
    return out


def called(tree, args, files, tmp):
    """(exit code, the codes it reports) of one call of a version's tool, in a folder of its own."""
    home, work = tmp / "home", tmp / "work"
    work.mkdir(parents=True)
    for base, content in ((home, tree), (work, files)):
        for name, raw in content.items():
            (base / name).parent.mkdir(parents=True, exist_ok=True)
            (base / name).write_bytes(raw if isinstance(raw, bytes) else raw.encode("utf-8"))
    done = subprocess.run([sys.executable, "-I", "-X", "utf8", str(home / args[0]), *args[1:]], cwd=work, timeout=300,
                          stdin=subprocess.DEVNULL, capture_output=True, encoding="utf-8", errors="replace")
    return done.returncode, sorted(set(SAYS_CODE.findall(done.stdout + done.stderr)))


def explained_rows(old_tree, new_tree):
    """(rows, calls, notes) of tools/KEPT.json and of each adapters/<x>/KEPT.json. Rows written for another earlier version
    explain nothing here."""
    was = version_key(old_tree.get("VERSION", b"").decode("utf-8", "replace"))
    rows, calls, notes = [], [], []
    for path in sorted(p for p in new_tree if p == KEPT_FILE or re.fullmatch(r"adapters/[^/]+/KEPT\.json", p)):
        data = json.loads(new_tree[path].decode("utf-8-sig"))
        if not isinstance(data, dict) or data.get("schema") != KEPT_SCHEMA or not isinstance(data.get("rows"), list):
            raise ValueError(f"{path}: not a {KEPT_SCHEMA} file with a list of rows")
        if was and version_key(data.get("from")) != was:
            notes.append(f"{path} explains the changes since {data.get('from')}, not since this version: not used")
            continue
        rows += [r for r in data["rows"] if isinstance(r, dict)]
        calls += data.get("calls") or []
    return rows, calls, notes


def kept(a, repo):
    """6.0.0 KI-407: every single thing the earlier version offered is still there, or KEPT.json says where it went."""
    try:
        old_tree, new_tree = tree_of(a.kept, repo), tree_of(repo, repo)
        rows, calls, notes = explained_rows(old_tree, new_tree)
        counts = [group_counts(names) for names in (a.old_logs, a.new_logs)]
    except (OSError, ValueError, tarfile.TarError) as error:
        print(f"KEPT: NOT_CHECKED {error}")
        return 2
    old, new = offered(old_tree), offered(new_tree)
    said = {(r.get("kind"), r.get("name")): r for r in rows}
    bad, moved, changed, unproven, same, used = [], [], [], [], 0, set()
    for key, detail in sorted(old.items(), key=lambda kv: kv[0]):
        now, row = new.get(key), said.get(key, {})
        less = key[0] == "check" and now is not None and now < detail
        if key[0] == "option" and now and now != detail and wider(detail, now):
            now = detail
        if now is not None and (now == detail or key[0] == "check" and not less):
            same += 1
            continue
        label = f"{key[0]} {key[1]}"
        used.add(key)
        place = row.get("to") or row.get("now")
        there = tuple(place) if isinstance(place, list) else (key[0], place)
        if place and there not in new:
            bad.append(f"{label} -> {there[0]} {there[1]}: and that is not there")
        elif row.get("to"):
            moved.append(f"{label} -> {there[0]} {there[1]}")
        elif row.get("as") == "reminder" and not row.get("seen"):
            bad.append(f"{label}: it only reminds now, and KEPT.json does not say where the reminder is seen (seen)")
        elif (row.get("changed") or place) and row.get("because"):
            unproven += [f"{label}: {row['not_proven']}"] if row.get("not_proven") else []
            changed.append(f"{label}: " + (row.get("changed") or f"now {there[1]}") + f" ({row['because']})" + (f"; seen: {row['seen']}" if row.get("seen") else ""))
        elif now is None:
            bad.append(f"{label}: gone" + (", and KEPT.json gives no reason (because)" if row else ""))
        else:
            bad.append(f"{label}: " + (f"{detail} checks, now {now}" if less else f"was {json.dumps(detail, ensure_ascii=False)[:300]}, now {json.dumps(now, ensure_ascii=False)[:300]}"))
    fewer = [f"{g}: {row[1]} checks, now {counts[1].get(g, [0, 0])[1]}" for g, row in sorted(counts[0].items()) if counts[1]
             and counts[1].get(g, [0, 0])[1] < row[1] and ("group", g) not in said]
    bad += fewer
    if old_tree.get(DEFAULT_SUITE):
        listed = old_groups(old_tree)
        wrong, asked = groups_asked(old_tree, listed)
        bad += wrong
        notes.append(f"OLD_GROUPS {len(listed)} in {a.kept}: " + (f"its self-test was asked about {asked} names" if asked else "NOT_CHECKED, its self-test has no --only that answers"))
    ran = 0
    for call in calls:
        with tempfile.TemporaryDirectory(prefix="dw_kept_") as tmp:
            got = [called(tree, call["args"], call.get("files") or {}, pathlib.Path(tmp).resolve() / side)
                   for tree, side in ((old_tree, "old"), (new_tree, "new"))]
        ran += 1
        lost = [c for c in got[0][1] if c not in got[1][1]]
        if (got[0][0] != got[1][0] or lost) and not call.get("because"):
            bad.append(f"call {' '.join(call['args'])}: exit {got[0][0]}, now {got[1][0]}" + (f"; no longer says {', '.join(lost)}" if lost else ""))
    kinds = {}
    for kind, _ in old:
        kinds[kind] = kinds.get(kind, 0) + 1
    totals = [sum(r[1] for r in c.values()) for c in counts]
    print(f"KEPT: {'FAIL' if bad else 'PASS'} from={a.kept} items={len(old)} still_there={same} moved={len(moved)} changed={len(changed)} "
          f"lost_or_not_explained={len(bad)} not_proven={len(unproven)} calls={ran}")
    for line in bad:
        print(f"  FAIL {line}")
    for name, lines in (("~ WARN NOT_PROVEN", unproven), ("MOVED", moved), ("CHANGED", changed)):
        for line in lines:
            print(f"  {name} {line}")
    for note in notes:
        print(f"  ~ NOTE {note}")
    print("LOOKED_AT " + ", ".join(f"{k} {n}" for k, n in sorted(kinds.items())))
    if counts[0] and counts[1]:
        print(f"CHECKS_RUN old {len(counts[0])} groups / {totals[0]} checks / {sum(r[2] for r in counts[0].values())} s of work; "
              f"new {len(counts[1])} / {totals[1]} / {sum(r[2] for r in counts[1].values())} s")
    for key in sorted(k for k in said if k not in used and k[0] not in ("group", "old test", "looser")):  # looser: --old-tests says it
        print(f"  ~ NOTE {KEPT_FILE} explains {key[0]} {key[1]}, which is the same as before: the row can go")
    print("NOT_LOOKED_AT what a tool does with its options (the earlier self-test run on the new tools shows that: --old-tests); "
          "wording of sentences; Python functions other code imports")
    if a.write_list:
        pathlib.Path(a.write_list).write_bytes("".join(f"{k}\t{n}\n" for k, n in sorted(old)).encode("utf-8"))
        print(f"WROTE {a.write_list}")
    return 1 if bad else 0


STOPPED = {0: "放行", 1: "問", 2: "擋／不過"}


def shares_together(pairs):
    """6.1.1 (KI-642): PAIRS, with the K of N shares of one `--each` as one answer: stopped when any share is. Which file is in which share comes from the seconds
    measured just before, so the broken one changes its share from run to run, on the same version too. All N must be there on both sides, one after another in one
    round; everything else is compared one by one, as it was."""
    def share(call):
        try:
            args, given = json.loads(call[2])
            at = args.index("--part") if "--each" in args else -1
            k, n = map(int, re.fullmatch(r"([0-9]+)/([0-9]+)", args[at + 1]).groups())
        except (ValueError, TypeError, AttributeError, IndexError):
            return None
        return (json.dumps([args[:at] + args[at + 2:], given]), k, n) if at >= 0 and call[1].split("/")[-1] == "regress_all.py" else None
    pairs, rounds = list(pairs), {}
    for at, (old, new) in enumerate(pairs):
        mine = share(old)
        if not mine or mine != share(new):
            continue
        what, k, n = mine
        held = rounds.setdefault((what, n), {})
        if k in held:
            held.clear()  # begun again: the round before was not whole
        held[k] = at
        if set(held) == set(range(1, n + 1)):
            levels = [max(pairs[i][side][3] for i in held.values()) for side in (0, 1)]
            for i in held.values():
                pairs[i] = tuple([*call[:3], level] for call, level in zip(pairs[i], levels))
            held.clear()
    return pairs


def strength(code, out):
    """What an answer of a tool does to the caller: 0 let through, 1 asked, 2 stopped or not passed. An answer is JSON that begins a line; an
    example of one in a help text is none (KI-518). What begins like JSON and is none is searched as text: nothing is missed."""
    if code:
        return 2
    said, out, at = [], out or "", 0
    while start := re.compile(r"^[ \t]*(?=\{)", re.M).search(out, at):
        try:
            answer, at = json.JSONDecoder().raw_decode(out, start.end())
            part = json.dumps(answer)
        except ValueError:
            part, at = out[start.end():], len(out)
        said += re.findall(r'"(?:permissionDecision|decision)"\s*:\s*"(\w+)"', part)
    return max([{"deny": 2, "block": 2, "ask": 1}.get(s, 0) for s in said] or [0])


def keep_ready():
    """6.1.0 (KI-561), as selftest.keep_ready(), for a suite that has none (that of an earlier version): all the patterns stay ready, 512 are too few for one
    answer of the guard, and what is loaded by now is not looked through at each collection of garbage."""
    for name in ("_MAXCACHE", "_MAXCACHE2"):
        if hasattr(re, name):
            setattr(re, name, 1 << 20)
    gc.collect()
    gc.freeze()


def suite_program(raw, path, pieces):
    """6.1.0 (KI-513): the compiled program of a self-test suite, for the 1,960 processes that each run one group of it: every one compiled the
    whole file again. The digest is that of the file it was made from."""
    codes = [compile(tree, str(path), "exec") for _, tree in pieces(raw.decode("utf-8-sig"))]
    return marshal.dumps([hashlib.sha256(raw).hexdigest(), codes])


def run_suite(suite, program=None):
    """Run the suite as its own command does. A program that was made from another file is not used. A run of one group has no use for the list of
    the groups that never look for git: 6.0.0 read all of itself and every tool for it, 5 of the 8 seconds of most of these processes."""
    import runpy
    digest, codes = marshal.loads(pathlib.Path(program).read_bytes()) if program else ("", [])
    if digest != hashlib.sha256(suite.read_bytes()).hexdigest():
        return runpy.run_path(str(suite), run_name="__main__")
    module = sys.modules["__main__"] = type(sys)("__main__")
    module.__file__ = str(suite)
    names = module.__dict__
    for code in codes:
        if code is codes[-1]:
            keep_ready()
        if code is codes[-1] and callable(names.get("never_git")):  # the last piece starts it
            real = names["never_git"]
            names["never_git"] = functools.wraps(real)(lambda facts: set() if sys._getframe(1).f_code.co_name == "run_groups" else real(facts))
        exec(code, names)  # noqa: S102 - the suite under test


RUNS = {}  # {transcript: [(what the file held when a yes was recorded, the lines that run leaves)]}


def leaves_a_run(module, form=None):
    """KI-586: a consent counts only when the conversation shows the run of consent.py that recorded it. A self-test calls grant() of MODULE itself, and then
    nothing ran: the lines such a run leaves are written behind what the transcript of the test held then, and again when the test writes the file anew
    with more behind the same beginning, or behind the message of that yes. A test about the check itself runs the command, or takes these lines out.
    FORM(id, command, output, time): the lines of a platform whose conversations have another form. The way back: MODULE; its left_run(path, folder, command,
    output) does the same for a command a test started as a program."""
    inner = getattr(module, "grant", None)
    if not callable(inner) or not hasattr(module, "seal_of") or hasattr(inner, "__wrapped__"):
        return module
    put, puts = pathlib.Path.write_text, pathlib.Path.write_bytes

    def behind(path):
        rows = RUNS.get(os.path.normcase(os.path.realpath(path))) if RUNS else None
        if rows:
            raw = pathlib.Path(path).read_bytes()
            for held, lines, ident in rows:
                at = len(held) if raw.startswith(held) else raw.find(b"\n", raw.find(ident)) + 1 if ident and ident in raw else 0
                if at and lines not in raw:
                    raw = raw[:at] + lines + raw[at:]
            puts(pathlib.Path(path), raw)
    if not hasattr(put, "leaves_a_run"):
        def write_text(self, *a, **k):
            done = put(self, *a, **k)
            behind(self)
            return done

        def write_bytes(self, *a, **k):
            done = puts(self, *a, **k)
            behind(self)
            return done
        write_text.leaves_a_run = True
        pathlib.Path.write_text, pathlib.Path.write_bytes = write_text, write_bytes

    def leave(path, cwd, line, said, message=""):
        path, ident = pathlib.Path(path), f"toolu_{uuid.uuid4().hex}"
        now = datetime.datetime.now(datetime.timezone.utc).strftime("%Y-%m-%dT%H:%M:%S.000Z")
        rows = [{"type": "assistant", "message": {"role": "assistant", "content": [{"type": "tool_use", "id": ident, "name": "Bash", "input": {"command": line}}]}},
                {"type": "user", "message": {"role": "user", "content": [{"type": "tool_result", "tool_use_id": ident, "content": said, "is_error": False}]}}]
        rows = form(ident, line, said, now) if form else [{"uuid": str(uuid.uuid4()), "timestamp": now, "cwd": str(cwd), **row} for row in rows]
        lines = "".join(json.dumps(row, ensure_ascii=False) + "\n" for row in rows).encode("utf-8")
        RUNS.setdefault(os.path.normcase(os.path.realpath(path)), []).append((path.read_bytes(), lines, str(message).encode("utf-8")))
        behind(path)

    @functools.wraps(inner)
    def grant(message, words, cwd, *a, **k):
        book, made = inner(message, words, cwd, *a, **k)
        leave(book["transcript"], cwd, " ".join(["python tools/consent.py grant --message", str(message), "--", *map(shlex.quote, words)]),
              f"CONSENT: GRANTED {made['id']} {made['action'].get('text')}\n  {module.MARKED} {module.seal_of(book['session'], made)}", message)
        return book, made
    checked = module.ready

    @functools.wraps(checked)
    def ready(book, ident, text, transcript, cwd, *a, **k):
        made = checked(book, ident, text, transcript, cwd, *a, **k)
        leave(transcript, cwd, f"python tools/consent.py ready {ident} --ran {shlex.quote(text)}",
              f"CONSENT: READY {ident}\n  {module.MARKED} {module.seal(book['session'], 'ready', module.seal_of(book['session'], made), made['ready'])}")
        return made
    module.grant, module.ready, module.left_run = grant, ready, leave
    return module


def record(log, suite, args, program=None):
    """Run a self-test suite as its own command would, and write one JSON line for each call it makes of a tool of its version:
    [group, tool, arguments and hook input, strength]. Calls of a changed copy (a mutation) and calls a tool makes itself are not
    taken. The bad and the good examples of that version are these calls: nobody has to list them by hand. Since 6.0.0 a suite answers most calls
    in its own process and starts none for them: each of those leaves a line here too, with null when it is not taken, so that old_tests() can
    tell from the number the suite itself prints that none was missed (KI-516)."""
    import importlib.machinery
    suite = pathlib.Path(suite).resolve()
    tools, here, lock, own = suite.parent, threading.local(), threading.Lock(), {}
    group = args[args.index("--only") + 1] if "--only" in args else ""
    tmp = pathlib.Path(tempfile.gettempdir()).resolve()

    def ours(path):
        path = pathlib.Path(path)
        mine = tools / path.name
        try:
            raw = own.setdefault(path.name, mine.read_bytes() if mine.is_file() else b"")
            return bool(raw) and path != suite and path.read_bytes() == raw
        except OSError:
            return False

    def by_another(path, said):
        """6.1.1 (KI-642): the starter beside a guard a test made up. What that one answers is no answer of a tool; what the starter says itself, in its place, is."""
        path = pathlib.Path(path)
        return path.name == "safe_hook_guard.py" and not ours(path.with_name("hook_guard.py")) and not re.search(r"\[HOOK_(?:BUSY|ERROR)\]", said)

    def note(*row):
        with lock, open(log, "a", encoding="utf-8", newline="\n") as out:
            out.write(json.dumps([group, *row], ensure_ascii=False) + "\n")

    def write(tool, asked, level, *here_):
        """One taken call. 6.2.0: of a copy of the tools the place is kept too: a test that asks three copies the same at once is three calls, whoever is first."""
        tool = pathlib.Path(tool)
        note(tool.name if tool.parent == tools else plain(tool.as_posix()), plain(json.dumps(asked, ensure_ascii=False, default=str))[:4000], level, *here_)

    def plain(text):
        for place, name in ((tmp, "{tmp}"), (tools.parent, "{dw}")):
            for form in {str(place), place.as_posix(), json.dumps(str(place))[1:-1], json.dumps(json.dumps(str(place))[1:-1])[1:-1]}:
                text = text.replace(form, name)
        text = re.sub(r"\{tmp\}(?:[\\/]+[\w.-]+)?(?:[\\/]+(?:g|next_day)_[a-z0-9_]{8}(?![\w.-]))*", "{tmp}", text)  # the first folder and that of a group (KI-525) have names made up at each run
        text = re.sub(re.escape(re.sub(r"[^A-Za-z0-9]", "-", str(tmp))) + r"-director-work-selftest-[\w-]{8}(?:-(?:g|next-day)-[a-z0-9-]{8}(?![a-z0-9]))*", "{tmp}", text)  # the same folder as a project name
        return text

    def answers(inner):
        @functools.wraps(inner)
        def answer_(script, argv, given, cwd, env):
            """The suite's own answer(): the tool runs in this process, as `python tool.py ...` would."""
            taken = not getattr(here, "deep", 0) and ours(script)
            here.deep = getattr(here, "deep", 0) + 1
            try:
                code, out, err = inner(script, argv, given, cwd, env)
            finally:
                here.deep -= 1
            if taken:
                write(script, [argv[1:], given.decode("utf-8", "replace").replace("\r\n", "\n")], strength(code, out.decode("utf-8", "replace")), "inside")
            else:
                note(script.name, "", None, "inside")
            return code, out, err
        return answer_
    run = subprocess.run

    def run_(*a, **k):
        done = run(*a, **k)
        try:
            cmd = [str(x) for x in (a[0] if a else k.get("args") or [])] if not isinstance(a[0] if a else k.get("args"), str) else []
            at = next((i for i, x in enumerate(cmd[1:], 1) if x.endswith(".py")), None)
            if at and not getattr(here, "deep", 0) and ours(pathlib.Path(k.get("cwd") or ".") / cmd[at]):
                text = lambda x: x.decode("utf-8", "replace") if isinstance(x, bytes) else x or ""
                if not by_another(pathlib.Path(k.get("cwd") or ".") / cmd[at], text(done.stdout) + text(done.stderr)):
                    write(pathlib.Path(k.get("cwd") or ".").resolve() / cmd[at], [cmd[at + 1:], text(k.get("input"))], strength(done.returncode, text(done.stdout)))
        except (TypeError, ValueError):
            pass
        return done

    class Tee:
        def __init__(self, to):
            self.to, self.parts = to, []

        def write(self, text):
            self.parts.append(text)
            return self.to.write(text)

        def __getattr__(self, name):
            return getattr(self.to, name)
    load = importlib.machinery.SourceFileLoader.exec_module

    def changed(inner):
        """The suite's own mutant(): a changed copy of consent.py leaves the run of its grant() too (KI-586), or its mutation would look caught, or die, for want of it."""
        @functools.wraps(inner)
        def mutant_(path, *a, **k):
            module = inner(path, *a, **k)
            return leaves_a_run(module) if module and pathlib.Path(path).name == "consent.py" else module
        return mutant_

    def load_(self, module):
        load(self, module)
        path, inner = getattr(module, "__file__", None), getattr(module, "main", None)
        if path and pathlib.Path(path).name == "consent.py" and pathlib.Path(path).parent == tools:
            leaves_a_run(module)
        if path and pathlib.Path(path).name == "regress_all.py" and pathlib.Path(path).parent == tools and hasattr(module, "RUNS"):
            module.RUNS = RUNS  # 6.1.1 (KI-642): since 6.1.0 a suite has leaves_a_run() of its own; what is written anew asks one list only, the one here
        if not path or not callable(inner) or pathlib.Path(path).parent != tools or not ours(path):
            return

        @functools.wraps(inner)
        def main_(*a, **k):
            if getattr(here, "deep", 0):
                return inner(*a, **k)
            here.deep, before = 1, sys.stdout
            sys.stdout = tee = Tee(before)
            code = 1
            try:
                code = inner(*a, **k)
                return code
            except SystemExit as error:
                code = error.code
                raise
            finally:
                here.deep = 0
                if sys.stdout is tee:
                    sys.stdout = before
                write(path, [a[0] if a else k.get("argv"), ""], strength(code, "".join(tee.parts)))
        module.main = main_
    make = tempfile.mkdtemp

    def make_(suffix=None, prefix=None, dir=None):
        suite_names = sys._getframe(1).f_globals
        if prefix == "director_work_selftest_" and "LOOKING" in suite_names:  # KI-505: its main() begins; it says itself when a group starts, as with --looks-at
            suite_names["LOOKING"] = lambda name: os.access(f"/dw-selftest-group/{name}", os.F_OK)
            suite_names.get("STARTED", set()).add("safe_hook_guard.py")  # KI-556: it ends its process itself when its time is over, and counts from when that began
            if callable(suite_names.get("mutant")):
                suite_names["mutant"] = changed(suite_names["mutant"])
            if callable(suite_names.get("answer")):
                suite_names["answer"] = answers(suite_names["answer"])
        return make(suffix, prefix, dir)
    subprocess.run, importlib.machinery.SourceFileLoader.exec_module, tempfile.mkdtemp = run_, load_, make_
    sys.argv = [str(suite), *args]
    run_suite(suite, program)


def same_calls(old, new, place=True):
    """(pairs, calls of OLD nobody can compare). The suite is the same, so its calls come in the same order; a number, a time or an
    id in one is not what tells them apart. A call at the same place with every word of the old one and some more is the same call."""
    key = lambda c: (re.sub(r"\d+", "#", c[1] if place else c[1].split("/")[-1]), re.sub(r"[0-9a-f]{8}(?:-[0-9a-f]{4}){3}-[0-9a-f]{12}|[0-9a-f]{7,}|\d+", "#", c[2]))
    pairs, alone = [], []

    def more_of(one, other):
        try:
            (args, given), (more, given_too) = json.loads(key(one)[1]), json.loads(key(other)[1])
            left = iter(more)
            return one[1] == other[1] and given == given_too and all(word in left for word in args)
        except (ValueError, TypeError):
            return False
    match = difflib.SequenceMatcher(None, [key(c) for c in old], [key(c) for c in new], autojunk=False)
    for what, a, b, c, d in match.get_opcodes():
        if what == "equal":
            pairs += zip(old[a:b], new[c:d])
        elif what != "insert":
            for call in old[a:b]:
                at = next((i for i in range(c, d) if more_of(call, new[i])), None)
                if at is None:
                    alone.append(call)
                else:
                    pairs.append((call, new[at]))
                    c = at + 1
    used = {id(new_one) for _, new_one in pairs}
    left = [(key(c), c) for c in new if id(c) not in used]
    seen = collections.Counter([key(c) for c in alone]), collections.Counter(k for k, _ in left)
    for call in list(alone):  # threads make their calls in any order; one of a kind on both sides is the same call
        if seen[0][key(call)] == seen[1][key(call)] == 1:
            pairs.append((call, dict(left)[key(call)]))
            alone.remove(call)
    if place and alone:  # a copy whose folder has another name this time: compared without the place, as every call was before 6.2.0
        used = {id(new_one) for _, new_one in pairs}
        more, alone = same_calls(alone, [c for c in new if id(c) not in used], False)
        pairs += more
    return pairs, alone


def replayed(call, sides, home, env, timeout):
    """(call, the same call of the other version) for a hook call only the old version makes, or None. A hook gets all it needs in its
    input, so the same input is given to both versions here; the old one must answer as it did in its own self-test."""
    try:
        args, given = json.loads(call[2])
    except (ValueError, TypeError):
        return None
    if not given or not isinstance(args, list) or "{tmp}" in call[2] or "/" in call[1]:
        return None
    levels = []
    for side in sides:
        done = subprocess.run([sys.executable, "-I", "-X", "utf8", str(side / "tools" / call[1]), *(str(x).replace("{dw}", side.as_posix()) for x in args)],
                              cwd=home, env=env, timeout=timeout, input=given.replace("{dw}", side.as_posix()), capture_output=True, encoding="utf-8", errors="replace")
        levels.append(strength(done.returncode, done.stdout))
    return (call, [*call[:3], levels[1]]) if levels[0] == call[3] else None


FALSE_STOP = ("false_stop", "happened", "still_caught")


def looser_problems(rows, new_tree):
    """What is wrong with the rows that let something through the earlier version stopped (kind "looser"). Only two reasons count: the
    user said so (`user_words`, where his words are on record, and `covers`, what it covers), or it was stopped by mistake (`false_stop`, the issue;
    `happened`, the real case; `still_caught`, the check that shows the bad one of the same kind is stopped)."""
    checks = None
    for r in (r for r in rows if r.get("kind") == "looser"):
        name = f"looser {r.get('name')} {r.get('call')}"
        if not all(isinstance(r.get(k), str) and r[k].strip() for k in ("name", "tool", "call")):
            yield f"{name}: name (the group), tool and call (a piece of its arguments) are needed"
        elif all(str(r.get(k) or "").strip() for k in ("user_words", "covers")):
            continue
        elif not all(str(r.get(k) or "").strip() for k in FALSE_STOP):
            yield f"{name}: neither the user's own words on record (user_words + covers) nor a false stop ({' + '.join(FALSE_STOP)})"
        else:
            checks = checks if checks is not None else {n for k, n in offered(new_tree) if k == "check"}
            if r["still_caught"] not in checks:
                yield f"{name}: still_caught is no check of this version's self-test: {r['still_caught']}"


ORDERS = "tools/samples/orders/"
VAGUE_PATHS = ("相關檔案", "其他必要的檔案", "src/** etc.", "視情況")
VAGUE_WORDS = ("適當處理輸入", "品質要好", "handle errors properly", "正確")


def broken_orders(text):
    """(what was broken, the text) for every way to break a work order: each field, list, table cell and section taken out, left
    blank, or filled with words that say nothing."""
    yield "as it is", text
    for m in re.finditer(r"(?m)^([A-Z][A-Z_ /]*[A-Z])[ \t]*=[ \t]*(\S.*)$", text):
        for what, put in (("without", ""), ("blank", m[1] + " ="), ("not known yet", m[1] + " = 待確認"), ("left to fill in", m[1] + " = <填這裡>")):
            yield f"{m[1]} {what}", text[:m.start()] + put + text[m.end():]
    for m in re.finditer(r"(?m)^([A-Z_]+):[ \t]*\n((?:- .*\n)+)", text):
        rows = m[2].splitlines(True)
        yield f"{m[1]} without", text[:m.start()] + text[m.end():]
        yield f"{m[1]} blank", text[:m.start(2)] + text[m.end(2):]
        yield f"{m[1]} an empty row", text[:m.start(2)] + "- \n" + text[m.end(2):]
        for words in VAGUE_PATHS:
            yield f"{m[1]} only {words}", text[:m.start(2)] + f"- {words}\n" + text[m.end(2):]
            yield f"{m[1]} one row {words}", text[:m.start(2)] + f"- {words}\n" + "".join(rows[1:]) + text[m.end(2):]
    for m in re.finditer(r"(?m)^- (DELIVERABLES|STOP_RULES)([:：])[ \t]*(\S.*)\n", text):
        yield f"{m[1]} without", text[:m.start()] + text[m.end():]
        for words in ("", "無", "適當時停止", "同一根因最多 5 輪", "about 9 rounds on one root cause"):
            yield f"{m[1]} {words or 'blank'}", text[:m.start(3)] + words + text[m.end(3):]
    for m in re.finditer(r"(?m)^\|[ \t]*AC-\d+[ \t]*\|.*\n", text):
        cells = m[0].strip().strip("|").split("|")
        yield f"{cells[0].strip()} without", text[:m.start()] + text[m.end():]
        yield f"{cells[0].strip()} twice", text[:m.end()] + m[0] + text[m.end():]
        for at in range(len(cells)):
            for words in ("", "待確認", *VAGUE_WORDS):
                row = "|" + "|".join([*cells[:at], f" {words} ", *cells[at + 1:]]) + "|\n"
                yield f"{cells[0].strip()} cell {at + 1} {words or 'blank'}", text[:m.start()] + row + text[m.end():]
    parts = re.split(r"(?m)^(?=## )", text)
    for at in range(1, len(parts)):
        title = parts[at].splitlines()[0]
        yield f"{title} without", "".join(parts[:at] + parts[at + 1:])
        yield f"{title} blank", "".join([*parts[:at], title + "\n\n", *parts[at + 1:]])


# run in a process of its own for each version: {name: strength of the answer} of `gate_check.py --order` for each file of a folder
ORDER_RUN = """import contextlib, importlib.util, io, json, pathlib, subprocess, sys
run, answers = subprocess.run, {}
def once(*a, **k):  # no example is in a repository: what git says about one it says about all
    key = repr((a, sorted(k.items()))).replace(json.dumps(str(path.parent))[1:-1], "").replace(json.dumps(str(path.parent.parent))[1:-1], "").replace(path.parent.parent.as_posix(), "")
    if key not in answers:
        answers[key] = run(*a, **k)
    return answers[key]
subprocess.run = once
spec = importlib.util.spec_from_file_location("gate_check", sys.argv[1])
gate = importlib.util.module_from_spec(spec)
sys.modules["gate_check"] = gate
spec.loader.exec_module(gate)
class Out(io.StringIO):
    def reconfigure(self, **_):
        pass
got = {}
part, parts = int(sys.argv[3]), int(sys.argv[4])
for path in sorted(pathlib.Path(sys.argv[2]).rglob("WO-*.md"))[part::parts]:
    out, code = Out(), 1
    args, sys.argv = sys.argv, ["gate_check.py", "--order", str(path)]
    with contextlib.redirect_stdout(out), contextlib.redirect_stderr(Out()):
        try:
            code = gate.main()
        except SystemExit as error:
            code = error.code
        except Exception as error:
            code = 99
    sys.argv = args
    got[path.relative_to(sys.argv[2]).as_posix()] = [code or 0, [l.strip() for l in out.getvalue().splitlines() if l.strip().startswith(("-", "FAIL", "~"))][:3]]
sys.stderr.write(json.dumps(got))
"""


def order_examples(tmp, new_tree, was, note, jobs=1, sides=("old", "dw")):
    """(stopped by the old, by the new, passed by the old, stopped now, [let through]): the work orders of tools/samples/orders (real ones,
    names and places taken out) and every broken form of them, checked by both versions' gate_check.py --order, plain and in a project
    with the strict settings."""
    names, home = {}, tmp / "orders"
    texts = {p[len(ORDERS):-3]: new_tree[p].decode("utf-8-sig").replace("\r\n", "\n") for p in sorted(new_tree) if p.startswith(ORDERS) and p.endswith(".md")}
    if not texts:
        raise ValueError(f"{ORDERS}: no work order to break")
    for kind, config in (("plain", {}), ("strict", {"strength": "strict"})):
        for name, text in texts.items():
            for at, (what, broken) in enumerate(broken_orders(text)):
                if config and re.match(r"AC-\d+ cell", what) and not what.startswith("AC-1 "):
                    continue  # the settings change nothing about which row it is
                path = home / kind / name / f"{at:03d}" / "orders" / "WO-001-x.md"
                path.parent.mkdir(parents=True)
                path.write_text(broken, encoding="utf-8")
                if config:
                    (path.parent.parent / "director_work.json").write_text(json.dumps(config), encoding="utf-8")
                names[path.relative_to(home).as_posix()] = f"{kind} {name}: {what}"

    def answers(at):
        side, part = at
        done = subprocess.run([sys.executable, "-I", "-X", "utf8", "-c", ORDER_RUN, str(tmp / side / "tools" / "gate_check.py"), str(home), str(part), str(jobs)], cwd=home,
                              stdin=subprocess.DEVNULL, capture_output=True, encoding="utf-8", errors="replace")
        try:
            return json.loads(done.stderr.strip().splitlines()[-1])
        except (ValueError, IndexError):
            raise ValueError(f"{was if side == sides[0] else 'this version'}: gate_check.py --order could not be run on the examples: {done.stderr[-300:]}") from None
    with concurrent.futures.ThreadPoolExecutor(jobs) as pool:
        got = list(pool.map(answers, [(side, part) for side in sides for part in range(jobs)]))
    old, new = ({k: v for part in half for k, v in part.items()} for half in (got[:jobs], got[jobs:]))
    wrong = [f"{names[n]} ({' / '.join(old[n][1][1:])[:200]})" for n in names if names[n].startswith("plain") and names[n].endswith(": as it is") and old[n][0] or 99 in (old[n][0], new[n][0])]
    if wrong:
        raise ValueError(f"the whole work orders must pass in {was}, and the check may not crash: {'; '.join(wrong[:5])}")
    stops = [n for n in names if old[n][0]]
    goes = [n for n in names if not old[n][0]]
    for n in goes:
        if new[n][0]:
            note.append(f"orders {names[n]}: {' / '.join(new[n][1])[:300]}")
    return len(stops), sum(bool(new[n][0]) for n in stops), len(goes), sum(bool(new[n][0]) for n in goes), [
        (names[n], ' / '.join(old[n][1])[:300]) for n in stops if not new[n][0]]


def failed_checks(text):
    """What a self-test says failed, one line each. A check may print what a tool said, whole, and those lines can begin with "- " too: they are
    read only from a suite that has no FAIL lines."""
    for mark in ("FAIL ", "- "):
        found = [line.strip()[len(mark):] for line in text.splitlines() if line.strip().startswith(mark)]
        if found:
            return found
    return []


def suite_code(tree):
    """[the self-test of that version, and the files of selftests/ it runs too]."""
    return [tree.get(DEFAULT_SUITE, b"")] + [tree[file] for file in sorted(tree) if re.fullmatch(re.escape(EXTRA_SUITES) + r"test_\w+\.py", file)]


def old_groups(old_tree):
    """The groups the full run of that version has: what its main() hands to guarded(), and the tests of the files of selftests/. Read as
    code: a name in a text, such as a small suite made up for a test, is not one (KI-505)."""
    first, *rest = [ast.parse(code) for code in suite_code(old_tree)]
    calls = [n for main in first.body if getattr(main, "name", "") == "main" for n in ast.walk(main)
             if isinstance(n, ast.Call) and getattr(n.func, "id", "") == "guarded" and n.args]
    names = [n.args[0].id for n in sorted(calls, key=lambda n: n.lineno) if getattr(n.args[0], "id", "").startswith("test_")]
    names += [n.name for tree in rest for n in tree.body if isinstance(n, ast.FunctionDef) and n.name.startswith("test_")]
    return list(dict.fromkeys(names))


def groups_asked(old_tree, names):
    """KI-505: (what is wrong with that list, how many names were asked about; 0: could not ask). The self-test of that version says itself which names
    it does not run: `--only` with a name nobody has runs nothing and lists them. Asked before a push, so a wrong list does not first show in the cloud."""
    text = "\n".join(code.decode("utf-8", "replace").replace("\r\n", "\n") for code in suite_code(old_tree))
    every, nobody = sorted({*names, *re.findall(r"(?:^def |\bguarded\()(test_\w+)", text, re.M)}), "test_nobody_has_this_name"
    refused = set()
    with tempfile.TemporaryDirectory(prefix="dw_groups_") as tmp:
        for name, raw in old_tree.items():
            (pathlib.Path(tmp) / name).parent.mkdir(parents=True, exist_ok=True)
            (pathlib.Path(tmp) / name).write_bytes(raw)
        for at in range(0, len(every), 600):  # a command line of Windows ends at 32,767 characters
            done = subprocess.run([sys.executable, "-I", "-X", "utf8", DEFAULT_SUITE, "--only", ",".join([nobody, *every[at:at + 600]])], cwd=tmp,
                                  timeout=600, stdin=subprocess.DEVNULL, capture_output=True, encoding="utf-8", errors="replace")
            said = re.search(r"no such test group: (.*)", done.stderr or "")
            if done.returncode != 2 or not said or nobody not in said[1]:
                return [], 0
            refused |= set(re.findall(r"test_\w+", said[1]))
    runs = set(every) - refused
    return [f"old group {n}: that version does not run it" for n in names if n not in runs] + [
        f"old group {n}: that version runs it, and the list of its tests leaves it out" for n in sorted(runs - set(names))], len(every)


SUITE = functools.lru_cache(maxsize=None)(lambda: load_suite(HERE / "selftest.py"))  # reading it takes seconds


def trace_seen(trace, root, name):
    """(the files of that version its process, and all below it, looked at since the mark record() made; without a mark all since the
    start, where every suite looks for adapters/ (KI-505); all since the start, git's own too). None when nothing was written down."""
    with open(trace, encoding="utf-8", errors="replace") as lines:
        first = next(lines, "")
        mark = f'{first.split(" ", 1)[0]} access("/dw-selftest-group/loading", F_OK) = -1\n'
        found = SUITE().trace_looks(itertools.chain([mark, first], lines), pathlib.Path(root), str(root)) if first else {}
    os.unlink(trace)
    every, found = {path for paths in found.values() for path in paths}, found.get(name) or found.get("loading")
    return {path for path in found if not path.startswith(".git/") and path != ".git"} if found else None, every


def trace_readers(count):
    """6.1.0 (KI-513): a question (trace, root, name) in, the answer of trace_seen() out, from count processes: threads of one process read the traces
    one after the other. To be made before any thread; close() ends them."""
    import multiprocessing
    fork, free = multiprocessing.get_context("fork"), queue.Queue()
    SUITE()

    def work(pipe):
        for asked in iter(pipe.recv, None):
            try:
                pipe.send(trace_seen(*asked))
            except Exception as error:  # noqa: BLE001 - the one who asked gets it
                pipe.send(error)
    for _ in range(count):
        ours, theirs = fork.Pipe()
        fork.Process(target=work, args=(theirs,), daemon=True).start()
        theirs.close()  # so that recv() ends when the process does
        free.put(ours)

    def ask(*asked):
        pipe = free.get()
        try:
            pipe.send(asked)
            got = pipe.recv()
        finally:
            free.put(pipe)
        if isinstance(got, Exception):
            raise got
        return got

    def close():
        for _ in range(count):
            with contextlib.suppress(OSError):
                free.get().send(None)
    ask.close = close
    return ask


def side_key(old_tree):
    """What the answers of the previous release's tests on its own tools depend on: every file of it, how a call is written down, and the Python."""
    text = [f"{name} {hashlib.sha256(raw).hexdigest()}" for name, raw in sorted(old_tree.items())] + [inspect.getsource(what) for what in (record, strength, run_suite, SUITE().trace_looks)]
    return hashlib.sha256("\n".join([*text, "%d.%d" % sys.version_info[:2]]).encode("utf-8")).hexdigest()[:16]


def sides_known(file, key, today):
    """{test: (calls, files it looked at, the day it ran)} from the lines OLD_SIDE of an earlier round (6.1.0, KI-561). Not used with another key, nor
    after one to three weeks: each test has a day of its own, so that no round has to run them all again."""
    known = {}
    for line in pathlib.Path(file).read_text(encoding="utf-8").splitlines() if file else ():
        with contextlib.suppress(ValueError, KeyError, TypeError, zlib.error):  # a line cut short is no answer: that test runs
            row = json.loads(line)
            if row["key"] == key and 0 <= (today - datetime.date.fromisoformat(row["made"])).days <= 7 + int(hashlib.sha256(row["name"].encode()).hexdigest(), 16) % 14:
                calls, seen = json.loads(zlib.decompress(base64.b64decode(row["data"], validate=True)))
                known[row["name"]] = calls, set(seen), row["made"]
    return known


def side_line(name, key, side):
    calls, seen, made = side
    return "OLD_SIDE " + json.dumps({"name": name, "key": key, "made": made, "data": base64.b64encode(zlib.compress(json.dumps([calls, sorted(seen)], ensure_ascii=False).encode("utf-8"), 9)).decode()})


def own_folder():
    """A new folder. KI-505: an old test reads what a tool says, and a tool names folders: no words in this path, and no longer than the self-test's own.
    KI-513: two that began in the same tick of the clock of Windows took the same name, and the second one failed."""
    while True:
        tmp = pathlib.Path(tempfile.gettempdir(), f"dw_{time.time_ns()}").resolve()
        with contextlib.suppress(FileExistsError):
            tmp.mkdir(0o700)
            return tmp
        time.sleep(0.02)


def old_tests(a, repo):
    """6.0.0 KI-407: the earlier version's own self-test, run on the tools of this version: a name that is still there can
    still do something else. A check that no longer passes needs a row of kind "old test" in KEPT.json: `name` the group, `checks`
    how each failed check begins, `because`. One failed check that no row names fails the group. A mutation that looks for a line
    of the old code finds none in the new code: that says nothing about what the tool does, and is counted as old_code. A check that passes
    or fails by chance names our own test of the same thing in `by`: it counts as explained only when that test passes here and now (KI-498).
    With --looks-at a line `OLD_SEEN {name, state, from, looks}` says which files of both versions the group looked at. A group that looked at
    nothing that differs between the versions, and not into git, makes the same calls of the old tools: they are not run a second time (KI-513).
    KI-552: below a real project nothing is run. KI-561: what a group does on the old tools is printed as a line OLD_SIDE, and --old-side FILE takes it from
    there: only the tools of this version are asked again."""
    tools = SUITE
    try:
        old_tree, new_tree = tree_of(a.kept, repo), tree_of(repo, repo)
        rows = explained_rows(old_tree, new_tree)[0]
        wrong_rows = list(looser_problems(rows, new_tree))
    except (OSError, ValueError, tarfile.TarError) as error:
        print(f"KEPT_BEHAVIOUR: NOT_CHECKED {error}")
        return 2
    old = b"def wide(" not in old_tree.get("tools/_runtime.py", b"")  # before KI-521 its tools took any DIRECTOR above the folder they ran in
    runtime = load_suite(HERE / "_runtime.py")
    there = runtime.project_over(tempfile.gettempdir(), old)
    if there:
        print(f"KEPT_BEHAVIOUR: NOT_CHECKED {runtime.not_below(there, old)}")
        return 2
    said = {}
    for r in rows:
        if r.get("kind") == "old test" and r.get("because"):
            said.setdefault(r.get("name"), []).extend(r.get("checks") or [])
    instead = {r["name"]: r["by"] for r in rows if r.get("kind") == "old test" and r.get("because") and r.get("by")}
    program = shutil.which("strace") if a.looks_at else None
    if a.looks_at and (not program or os.name == "nt"):
        print("KEPT_BEHAVIOUR: NOT_CHECKED --looks-at needs Linux and strace")
        return 2

    def left_of(name, fails):
        """(the failed checks nothing explains, how many mutations look for old code)."""
        old = {line.split(": anchor found")[0] + ":" for line in fails if line.startswith("mutation ") and ": anchor found" in line}
        rest = [line for line in fails if not line.startswith(tuple(old))]
        return [line for line in rest if not line.startswith(tuple(said.get(name, ())))], len(old)
    names = [n for n in a.only if n != "orders"] if a.only else old_groups(old_tree)
    new_tree = {n: raw for n, raw in new_tree.items() if not n.startswith(EXTRA_SUITES)}  # 6.0.0: the old self-test has its own, or none
    k, n = (int(x) for x in (a.part or "1/1").split("/"))
    names = list(dict.fromkeys(names))
    if n > 1:  # parts that take about as long as each other
        names = tools().split_groups(names, n, tools().group_facts())[k - 1]
    tmp = own_folder()
    readers = None
    try:
        trees = {"a": old_tree, "b": {**new_tree, DEFAULT_SUITE: old_tree[DEFAULT_SUITE], **{n: r for n, r in old_tree.items() if "/samples/" in n or n in SUITE_FILES or n.startswith(EXTRA_SUITES)}}}
        differs = {name for name in {*trees["a"], *trees["b"]} if trees["a"].get(name) != trees["b"].get(name)} | tools().folder_changes(*trees.values()) if program else set()
        programs, met_same, met, blind, nothing = {}, [], collections.Counter(), [], {}
        today = datetime.datetime.now(datetime.timezone.utc).date()
        key = side_key(old_tree) if program else ""
        sides = sides_known(a.old_side, key, today) if program else {}
        taken = len(set(sides) & set(names))
        for side, tree in trees.items():
            for name, raw in tree.items():
                (tmp / side / name).parent.mkdir(parents=True, exist_ok=True)
                (tmp / side / name).write_bytes(raw)
            for argv in (["init", "-q"], ["add", "-A"], ["-c", "user.name=selftest", "-c", "user.email=selftest@example.invalid",
                                                         "-c", "commit.gpgsign=false", "commit", "-q", "-m", "the new tools, the old self-test"]):
                subprocess.run(["git", *argv], cwd=tmp / side, check=True, capture_output=True)
            if len(old_tree[DEFAULT_SUITE]) > 200_000:  # a small one is read faster than this one here
                programs[side] = ["--program", str(tmp / f"{side}.program")]
                pathlib.Path(programs[side][1]).write_bytes(suite_program(old_tree[DEFAULT_SUITE], tmp / side / DEFAULT_SUITE, tools().in_pieces))

        readers = trace_readers(a.jobs) if program else None

        def one(name, side="b"):
            home, begun = tmp / f"{side}{names.index(name)}", time.monotonic()
            home.mkdir()
            log = home.with_suffix(".calls")
            log.write_bytes(b"")
            env = dict(os.environ, TMP=str(home), TEMP=str(home), TMPDIR=str(home), HOME=str(home), USERPROFILE=str(home))
            for name_ in ("CLAUDE_CODE_SESSION_ID", "CLAUDE_CONFIG_DIR"):  # 6.0.0 (KI-427): an old test does not meet the conversation it is run from
                env.pop(name_, None)
            trace = home.with_suffix(".trace")
            done = subprocess.run([*([program, "-f", "-qq", "--seccomp-bpf", "-y", "-s", "4096", "-e", "trace=%file,clone,clone3,fork,vfork", "-o", str(trace)] if program else []),
                                   sys.executable, "-I", "-X", "utf8", str(HERE / "regress_all.py"), "--record", str(log), str(tmp / side / DEFAULT_SUITE), *programs.get(side, ()), "--only", name], cwd=tmp / side,
                                  env=env, timeout=a.timeout,
                                  stdin=subprocess.DEVNULL, capture_output=True, encoding="utf-8", errors="replace")
            last = ([None] + list(re.finditer(r"^selftest: (\d+)/(\d+) passed", done.stdout or "", re.M)))[-1]  # its own line; a failed check may quote that of another run
            fails = failed_checks(done.stdout or "")
            if not last:
                fails.append("no result: " + ((done.stderr or "").strip().splitlines() or [f"exit {done.returncode}"])[-1][:300])
            calls = [json.loads(line) for line in log.read_text(encoding="utf-8").splitlines()]
            answered, noted = re.search(r"^\[1/1\] .* inside=(\d+)", done.stdout or "", re.M), sum(len(c) > 4 for c in calls)
            if answered and noted < int(answered[1]):  # a comparison that did not see the calls has shown nothing (KI-516)
                blind.append(f"{name}, on the tools of {'this version' if side == 'b' else a.kept}: it answered {answered[1]} calls in its own process, {noted} written down")
            calls = [c[:4] for c in calls if c[3] is not None]
            seen, every = readers(str(trace), str(tmp / side), name) if program else (None, None)
            if side == "a":
                if seen and last and last[1] == last[2] and not fails and not any(line.startswith(f"{name}, ") for line in blind):  # one that went wrong is no answer to keep
                    sides[name] = calls, seen, today.isoformat()
                return calls, seen
            other = {path for path in every or () if path in differs or path.startswith(".git/")}
            met.update(other)
            if every and not other:
                met_same.append(name)
                was, seen_old = calls, seen
            else:
                was, seen_old = sides[name][:2] if name in sides else one(name, "a")
            seen = sorted(seen | seen_old) if seen and seen_old else None
            pairs, lost = same_calls(was, calls)
            again = {c[2]: replayed(c, (tmp / "a", tmp / "b"), home, env, a.timeout) for c in lost if c[3]}
            pairs, lost = shares_together(pairs) + [again[c[2]] for c in lost if again.get(c[2])], [c for c in lost if not again.get(c[2])]
            if not pairs:
                nothing[name] = f"{a.kept} calls tools, and none of the calls is one of this version" if lost else "only this version makes a call" if calls \
                    else "it calls only changed copies of a tool" if noted else "it calls no tool of that version"
            shutil.rmtree(home, ignore_errors=True)
            return name, last and (int(last[1]), int(last[2])), fails, (pairs, lost), seen, round(time.monotonic() - begun)

        def ours(name):
            """Our own test of what that old check only meets by luck, on these tools, now."""
            done = subprocess.run([sys.executable, "-I", "-X", "utf8", str(repo / DEFAULT_SUITE), "--only", instead[name]], timeout=a.timeout,
                                  stdin=subprocess.DEVNULL, capture_output=True, encoding="utf-8", errors="replace")
            print(f"    instead: {instead[name]} exit={done.returncode} {((done.stdout or '').strip().splitlines() or ['no result'])[-1][:200]}", flush=True)
            return done.returncode == 0

        def why(name, call):
            row = next((r for r in rows if r.get("kind") == "looser" and r.get("name") == name and r.get("tool") == call[1].split("/")[-1]
                        and str(r.get("call") or "") and r["call"] in call[2]), None)
            needed.append(row)
            return row

        bad, explained, whole, code_only = [], [], [0, 0], 0
        caught, passed, let, allowed, alone, newly, needed = [0, 0], [0, 0], [], [], [], [], []
        with concurrent.futures.ThreadPoolExecutor(a.jobs) as pool:
            for at, (name, got, fails, (pairs, lost), seen, took) in enumerate(pool.map(one, names), 1):
                stops = [(o, n) for o, n in pairs if o[3]]
                goes = [(o, n) for o, n in pairs if not o[3]]
                caught = [caught[0] + len(stops), caught[1] + sum(n[3] >= o[3] for o, n in stops)]
                passed = [passed[0] + len(goes), passed[1] + sum(bool(n[3]) for o, n in goes)]
                alone += [c for c in lost if c[3]]
                for o, n in stops:
                    if n[3] < o[3]:
                        (allowed if why(name, o) else let).append(f"{name} {o[1]} {o[2][:600]}: {STOPPED[o[3]]} -> {STOPPED[n[3]]}")
                newly += [f"{name} {o[1]} {o[2][:300]}: {STOPPED[n[3]]}" for o, n in goes if n[3]]
                fine = got and got[0] == got[1]
                whole = [whole[0] + (got or (0, 0))[0], whole[1] + (got or (0, 1))[1]]
                rest, old_code = left_of(name, fails)
                if not fine and not rest and fails and name in instead and not ours(name):
                    rest = fails
                state = "ok" if fine else "FAIL" if rest or not fails else "EXPLAINED" if len(fails) > old_code and name in said else "OLD_CODE"
                print(f"[{at}/{len(names)}] {state} {name} {got and '/'.join(map(str, got)) or 'no result'}", flush=True)
                print("OLD_SEEN " + json.dumps({"name": name, "state": state, "from": a.kept, "seconds": took, "looks": seen}, ensure_ascii=False), flush=True)
                if name in sides:
                    print(side_line(name, key, sides[name]), flush=True)
                if not fine:
                    code_only += state == "OLD_CODE"
                    (bad if state == "FAIL" else explained if state == "EXPLAINED" else []).append(name)
                    for line in rest if state == "FAIL" else fails[:12]:
                        print(f"    {line[:400]}", flush=True)
        if k == 1 and (not a.only or "orders" in a.only):
            o_stop, n_stop, o_pass, n_now, through = order_examples(tmp, new_tree, a.kept, newly, a.jobs, ("a", "b"))
            caught, passed = [caught[0] + o_stop, caught[1] + n_stop], [passed[0] + o_pass, passed[1] + n_now]
            for what, said_ in through:
                call = ["orders", "gate_check.py", what]
                (allowed if why("orders", ["orders", "gate_check.py", what]) else let).append(f"{' '.join(call)}: {said_}")
            print(f"ORDERS: stopped_by_old={o_stop} stopped_by_new={n_stop} let_through={len(through)}; passed_by_old={o_pass} stopped_now={n_now}", flush=True)
    except ValueError as error:
        print(f"FOUNDATION: NOT_CHECKED {error}")
        return 2
    finally:
        if readers:
            readers.close()
        shutil.rmtree(tmp, ignore_errors=True)
    if program:
        print(f"OLD_TOOLS_TOO {len(names) - len(met_same)} of {len(names)}: the others met nothing that differs from {a.kept}, so the old tools do the same. {taken} known from an earlier round. "
              f"Met most: {', '.join(f'{path} {n}' for path, n in met.most_common(12))}")
    print(f"KEPT_BEHAVIOUR: {'FAIL' if bad else 'PASS'} from={a.kept} groups={len(names)} checks={whole[0]}/{whole[1]} "
          f"explained={len(explained)} old_code={code_only} not_explained={len(bad)}" + (f" part={a.part} NOT_THE_WHOLE" if a.part or a.only else ""))
    for name in bad:
        print(f"  FAIL {name}")
    failed = bool(let or wrong_rows or blind or not caught[0] and not a.only)
    nothing_at_all = not failed and not caught[0] + passed[0]
    print(f"FOUNDATION: {'FAIL' if failed else 'NOT_COMPARED 沒有比到' if nothing_at_all else 'PASS'} from={a.kept} stopped_by_old={caught[0]} stopped_by_new={caught[1]} let_through={len(let)} "
          f"allowed={len(allowed)} not_compared={len(alone)}; passed_by_old={passed[0]} stopped_now={passed[1]} not_seen={len(blind)}")
    for word, lines in (("FAIL NOT_SEEN", blind), ("FAIL LOOSER", let), ("FAIL", wrong_rows), ("ALLOWED", allowed), ("STOPPED_NOW", newly), ("~ NOT_COMPARED (this version makes no such call)", [f"{c[0]} {c[1]} {c[2][:300]}" for c in alone])):
        for line in lines:
            print(f"  {word} {line}")
    for reason in sorted(set(nothing.values())):  # KI-525: a group of which no call was compared is not passed over in silence
        print(f"  NOTHING_TO_COMPARE {reason}: {' '.join(name for name in names if nothing.get(name) == reason)}")
    for r in (r for r in rows if r.get("kind") == "looser" and r not in needed and (r.get("name") in names or r.get("name") == "orders" and not a.only)):
        print(f"  ~ NOTE {KEPT_FILE} explains looser {r['name']} {r['tool']} {r['call'][:60]!r}, and this version stops all the earlier one did there: the row can go")
    return 1 if bad or failed else 2 if nothing_at_all and not (a.dealt and "orders" not in a.only) else 0


# ---- 6.0.0 (KI-472): merging and splitting the tests of any project ----
# The table old check -> new place: from the user's own project (assert_map.py there). "Skipped from now on": the idea of SpecGuard
# src/core/weakening.ts @809e9496 (MIT, Copyright (c) 2024 SpecGuard). When to run everything after all, and TIMES_OLD: GSD Core
# scripts/affected-tests-lib.cjs @a6e9f258 (MIT, Copyright (c) 2026 Open GSD). A list of files is proved in a folder with nothing else in it: how
# Bazel's sandbox does it (documentation). The code is our own.

CHECK_LINE = re.compile(r"(?<![\w])(?:assert(?:\.\w+)*\s*\(|assert\s+(?![(=:]|from\b)|self\.assert\w+\s*\(|(?:t|test|chai)\.(?:is|not|true|false|deepEqual|equal|ok|throws)\s*\(|expect\s*\(|(?:check|expect_\w+|ok|eq)\s*\(|pytest\.raises\s*\()")
SKIP_LINE = re.compile(r"(?<![\w])(?:(?:it|test|describe)\.(?:skip|todo|only)\b|x(?:it|describe)\s*\(|@(?:pytest\.mark\.(?:skip|xfail)\w*|unittest\.skip\w*|Disabled|Ignore)|pytest\.skip\s*\(|\bt\.Skip\w*\()")
TEST_FILES = ["tests/*", "test/*", "*/tests/*", "*/__tests__/*", "*.test.*", "*.spec.*", "test_*.py", "*/test_*.py", "*_test.go"]
CHECK_SAYS = {"gone": "gone", "fewer": "fewer copies", "changed": "rewritten: is it as strict", "skip": "skipped from now on", "unrun": "ran before, not now"}


def git_text(repo, *args):
    done = subprocess.run(["git", "--no-optional-locks", "-c", "core.quotePath=false", "-C", str(repo), *args], capture_output=True, stdin=subprocess.DEVNULL, timeout=120)
    if done.returncode:
        raise OSError(done.stderr.decode("utf-8", "replace").strip()[:200])
    return done.stdout.decode("utf-8", "replace")


def hits(path, patterns):
    """`src/` is a whole folder; `*` goes across folders."""
    return any(fnmatch.fnmatchcase(path, p + "*" if p.endswith("/") else p) for p in patterns)


def repo_files(repo, patterns, rev=None):
    names = git_text(repo, "ls-tree", "-r", "--name-only", "-z", rev) if rev else git_text(repo, "ls-files", "-z", "--cached", "--others", "--exclude-standard")
    return sorted(n for n in set(names.split("\0")) if n and hits(n, patterns) and (rev or (repo / n).is_file()))


def lines_with(text, shape):
    return [re.sub(r"\s+", " ", line).strip().rstrip(";,") for line in text.splitlines()
            if shape.search(line) and not line.lstrip().startswith(("//", "#", "*", "def ", "function "))]


def tests_that_ran(files):
    """{"ran": Counter(name), "skipped": Counter(name)} of JUnit XML or TAP; without the file: a merge changes that."""
    out = {"ran": collections.Counter(), "skipped": collections.Counter()}
    for file in files:
        text = pathlib.Path(file).read_text(encoding="utf-8-sig", errors="replace")
        if text.lstrip().startswith("<"):
            if "<!DOCTYPE" in text or "<!ENTITY" in text:
                raise ValueError(f"{file}: XML with a DOCTYPE is not read")
            for case in xml.etree.ElementTree.fromstring(text).iter("testcase"):
                out["skipped" if case.find("skipped") is not None else "ran"][case.get("name", "?")] += 1
        else:
            for name, mark in re.findall(r"(?m)^\s*(?:not )?ok \d+(?: -)? ?(.*?)(?:\s+#\s*(SKIP|TODO)\b.*)?$", text, re.I):
                out["skipped" if mark else "ran"][name.strip()] += 1
    return out


def where_now(old, new, moved=()):
    """old / new: {file: [line of a check]}. ({kind: [(file, line, where it is now)]}, counts)"""
    out, here, was = {"changed": [], "gone": [], "fewer": []}, collections.defaultdict(collections.Counter), collections.defaultdict(collections.Counter)
    for side, table in ((new, here), (old, was)):
        for name, lines in side.items():
            for line in lines:
                table[line][name] += 1
    fresh = [line for line in here if line not in was]
    count = {"old": sum(map(len, old.values())), "new": sum(map(len, new.values())), "same": 0, "moved": 0, "told": 0}
    for line, places in was.items():
        total, now = sum(places.values()), sum(here[line].values()) if line in here else 0
        same = sum(min(n, here[line][f]) for f, n in places.items()) if now else 0
        count["same"] += same
        count["moved"] += min(total, now) - same
        if line in moved:
            count["told"] += max(0, total - now)
        elif not now:
            near = difflib.get_close_matches(line, fresh, 1, 0.6)
            out["changed" if near else "gone"].append((next(iter(places)), line, f"{next(iter(here[near[0]]))}: {near[0]}" if near else ""))
        elif now < total:
            out["fewer"].append((next(iter(places)), line, f"{total} -> {now} ({', '.join(here[line])})"))
    return out, count


def tests_from(a, repo):
    """--tests-from"""
    globs = a.tests or TEST_FILES
    try:
        olds = {n: git_text(repo, "show", f"{a.tests_from}:{n}") for n in repo_files(repo, globs, a.tests_from)}
        news = {n: git_text(repo, "show", f"{a.to}:{n}") if a.to else (repo / n).read_text(encoding="utf-8-sig", errors="replace") for n in repo_files(repo, globs, a.to)}
        moved = json.loads(pathlib.Path(a.moved).read_text(encoding="utf-8-sig")) if a.moved else {}
        before, after = tests_that_ran(a.old_logs), tests_that_ran(a.new_logs)
    except (OSError, ValueError, xml.etree.ElementTree.ParseError) as error:
        print(f"CHECK_MAP: NOT_CHECKED {error}")
        return 3
    out, count = where_now({n: lines_with(t, CHECK_LINE) for n, t in olds.items()}, {n: lines_with(t, CHECK_LINE) for n, t in news.items()}, moved)
    if not count["old"]:
        print(f"CHECK_MAP: NOT_CHECKED no check found in the test files of {a.tests_from} (are the patterns of --tests right?)")
        return 3
    skips = where_now({n: lines_with(t, SKIP_LINE) for n, t in news.items()}, {n: lines_with(t, SKIP_LINE) for n, t in olds.items()})[0]
    out["skip"] = [row for kind in ("gone", "changed", "fewer") for row in skips[kind]]
    both = bool(a.old_logs and a.new_logs)
    if both:
        out["skip"] += [("the logs", n, "it ran before") for n in after["skipped"] if n in before["ran"]]
        out["unrun"] = [("the logs", n, "") for n, k in before["ran"].items() if after["ran"][n] + after["skipped"][n] < k and n not in moved]
    rows = [f"| {CHECK_SAYS[kind]} | {file} | {line.replace('|', '/')[:200]} | {now.replace('|', '/')[:200]} |" for kind in CHECK_SAYS for file, line, now in out.get(kind, [])]
    if a.write_list:
        pathlib.Path(a.write_list).write_bytes(("| what | where it was | the check | now |\n|---|---|---|---|\n" + "\n".join(rows) + "\n").encode("utf-8"))
    print("\n".join(rows[:30] + ([f"({len(rows) - 30} more; --write-list FILE for all)"] if len(rows) > 30 else [])))
    print(f"CHECKED {count['old']} checks before, {count['new']} now; same file {count['same']}, moved {count['moved']}, explained {count['told']}"
          + (f"; ran {sum(before['ran'].values())} -> {sum(after['ran'].values())}" if both else ""))
    print("NOT_CHECKED a loop with fewer rounds, the same line with other values" + ("" if both else "; whether a check that is written there runs (--old-logs and --new-logs)"))
    bad = sum(map(len, out.values()))
    print(f"CHECK_MAP: {'WARN' if bad else 'OK'} to_look_at={bad}" + "".join(f" {k}={len(v)}" for k, v in out.items() if v))
    return 1 if bad else 0


def print_of(repo, names):
    return hashlib.sha256(json.dumps([[n, hashlib.sha256((repo / n).read_bytes()).hexdigest()] for n in names]).encode()).hexdigest()[:16]


def without_times(data, folder):
    """The output without what differs from run to run: the folder, times and addresses."""
    text = data.decode("utf-8", "replace")
    for shape in {str(folder), str(folder).replace("\\", "/"), str(folder).replace("\\", "\\\\")}:
        text = re.sub(re.escape(shape), "<here>", text, flags=re.I)
    return re.sub(r"\b\d+(?:\.\d+)?\s*(?:ms|s|sec|seconds|秒)\b|\b0x[0-9a-fA-F]+\b|\d\d:\d\d:\d\d(?:\.\d+)?", "<t>", text).split()


def list_holds(command, repo, file, only, timeout):
    """(True / False, why): is `only` (and the file itself) all that this test file looks at? It runs in a folder with nothing else in it. The
    output counts too: "this word is nowhere" always passes where there are fewer files. A file read by its absolute path is not seen."""
    names = sorted({file, *repo_files(repo, only)})
    if not any(hits(n, only) for n in names):
        return False, "the list hits no file"
    folder = tempfile.mkdtemp(prefix="dw_only_")  # TemporaryDirectory(ignore_cleanup_errors=) needs Python 3.10
    try:
        for name in names:
            (pathlib.Path(folder) / name).parent.mkdir(parents=True, exist_ok=True)
            shutil.copy2(repo / name, pathlib.Path(folder) / name)
        try:
            there, here = (subprocess.run(command, cwd=where, capture_output=True, timeout=timeout, stdin=subprocess.DEVNULL) for where in (folder, repo))
        except (OSError, subprocess.TimeoutExpired) as error:
            return False, type(error).__name__
        if there.returncode or here.returncode:
            last = (there.stderr or there.stdout).decode("utf-8", "replace").strip().splitlines()[-1:]
            return False, f"does not pass with these files alone: {(last or ['no message'])[0][:160]}"
        if without_times(there.stdout + there.stderr, folder) != without_times(here.stdout + here.stderr, repo):
            return False, "says something else with these files alone"
    finally:
        shutil.rmtree(folder, ignore_errors=True)
    return True, f"{len(names)} files are enough"


def to_run(tests, changed, all_when=(), again=()):
    """tests: {file: proven list or None}; changed: files, None when nobody can tell. (the files to run, why)"""
    every = sorted(tests)
    if changed is None:
        return every, "all: what changed cannot be told"
    for name in changed:
        if hits(name, all_when):
            return every, f"all: {name} changed (all_when)"
    if all(tests.values()):
        for name in changed:
            if name not in tests and not any(hits(name, tests[n]) for n in every):
                return every, f"all: no test file says it looks at {name}"
    chosen = [n for n in every if not tests[n] or n in again or n in changed or any(hits(name, tests[n]) for name in changed)]
    return chosen, f"{len(chosen)} of {len(every)}: what looks at a changed file, what has no proven list, what did not pass last time"


def each_file(a, repo):
    """--each"""
    place = pathlib.Path(a.each)
    try:
        table = json.loads(place.read_text(encoding="utf-8-sig")) if place.is_file() else {"schema": "dw-tests/1", "tests": {}}
        if table.get("schema") != "dw-tests/1" or not isinstance(table.get("tests"), dict):
            raise ValueError(f"{place.name} is not dw-tests/1")
        command = a.command or table.get("command")
        if not command or not any("{file}" in part for part in command):
            raise ValueError("no command: write it after --, with {file} where the test file goes")
        names = repo_files(repo, a.tests or table.get("files") or TEST_FILES)
        if not names:
            raise ValueError("no test file found (--tests GLOB)")
        rows, notes = {n: dict(table["tests"].get(n) or {}) for n in names}, []
        prints = {n: print_of(repo, [n]) for n in names}
        proven = {n: [*rows[n]["only"], n] if rows[n].get("only") and rows[n].get("holds") == hashlib.sha256(json.dumps([command, sorted(rows[n]["only"])]).encode()).hexdigest()[:16] else None for n in names}
        run, why = names, "all"
        if a.changed:
            try:
                changed = [x for x in git_text(repo, "diff", "--name-only", "--no-renames", "-z", a.changed, "--").split("\0") + git_text(repo, "ls-files", "-z", "--others", "--exclude-standard").split("\0") if x]
            except OSError:
                changed = None
            run, why = to_run(proven, changed, table.get("all_when") or [], [n for n in names if rows[n].get("red")])
        measured = sorted(r["seconds"] for r in rows.values() if r.get("seconds") is not None)
        usual = measured[len(measured) // 2] if measured else 1
        cost = {n: rows[n].get("seconds", usual) + 0.2 for n in names}
        run = sorted(run, key=lambda n: (-cost[n], n))
        if a.part:
            k, n = map(int, a.part.split("/"))
            if not 1 <= k <= n:
                raise ValueError("--part K/N needs 1 <= K <= N")
            shares = [[0, i, []] for i in range(n)]
            for name in run:
                share = min(shares)
                share[0] += cost[name]
                share[2].append(name)
            run = shares[k - 1][2]
    except (OSError, ValueError) as error:
        print(f"EACH: NOT_RUN {error}")
        return 2
    old = [n for n in names if rows[n].get("print") != prints[n]]
    if measured and len(old) * 4 >= len(names) and not a.learn:
        notes.append(f"~ WARN TIMES_OLD {len(old)} of {len(names)} files are new or other than when they were timed: --learn times them again")
    print(f"WHICH {why}{f'; part {a.part}: {len(run)}' if a.part else ''}")

    def one(name):
        started = time.monotonic()
        call = [part.replace("{file}", name) for part in command]
        try:
            done = subprocess.run(call, cwd=repo, capture_output=True, stdin=subprocess.DEVNULL, timeout=a.timeout)
            code, said = done.returncode, (done.stdout + done.stderr).decode("utf-8", "replace")
        except (OSError, subprocess.TimeoutExpired) as error:
            code, said = 1, f"{type(error).__name__}: {error}"
        took, only = time.monotonic() - started, rows[name].get("only")
        return name, code, said, took, list_holds(call, repo, name, only, a.timeout) if a.learn and only and not code else None
    failed, took_all = [], {}
    with concurrent.futures.ThreadPoolExecutor(a.jobs) as pool:
        for job in concurrent.futures.as_completed([pool.submit(one, name) for name in run]):
            name, code, said, took, holds = job.result()
            took_all[name] = took
            print(f"{'FAIL' if code else 'OK  '} {took:6.1f}s {name}", flush=True)
            if code:
                failed.append(name)
                print("\n".join(f"  {line[:300]}" for line in said.strip().splitlines()[-25:]))
            rows[name].update(seconds=round(took, 1), print=prints[name])
            rows[name].pop("red", None)
            if code:
                rows[name]["red"] = True
            if holds:
                rows[name].pop("holds", None)
                if holds[0]:
                    rows[name]["holds"] = hashlib.sha256(json.dumps([command, sorted(rows[name]["only"])]).encode()).hexdigest()[:16]
                else:
                    notes.append(f"~ WARN ONLY_NOT_PROVEN {name}: {holds[1]}; it runs every time")
    if a.learn:
        table.update(command=command, tests={n: rows[n] for n in names})
        if a.tests:
            table["files"] = a.tests
        place.write_bytes((json.dumps(table, ensure_ascii=False, indent=1) + "\n").encode("utf-8"))
    left = [n for n in names if n not in run]
    if left:
        print(f"NOT_RUN_HERE {len(left)}: {', '.join(left[:40])}{' ...' if len(left) > 40 else ''}")
    slow = sorted(took_all, key=took_all.get, reverse=True)[:3]
    if slow and len(run) > 3:
        print("SLOWEST " + ", ".join(f"{n} {took_all[n]:.0f}s" for n in slow) + f"; all {sum(took_all.values()):.0f}s. No split makes a run shorter than its longest file")
    print("\n".join(notes)) if notes else None
    if not run:
        print("EACH: NOT_RUN no test file chosen: nothing was tested")
        return 2
    print(f"EACH: {'FAIL' if failed else 'PASS'} files={len(run)} of {len(names)} failed={len(failed)}")
    return 1 if failed else 0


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
    ap.add_argument("--layer-repo", action="append", default=[], metavar="LAYER=DIR", help="5.1.0 (KI-336): the checkout "
                    "of another layer; the tests registered for it must exist there (looked up, not run)")
    ap.add_argument("--kept", metavar="OLD", help="6.0.0 (KI-407): is everything the version OLD offered still there? OLD: a "
                    "folder, a tag / commit of the repo, or `previous`: the tag of the release before this one")
    ap.add_argument("--write-list", metavar="FILE", help="with --kept: write the list of everything OLD offers")
    ap.add_argument("--old-logs", nargs="+", default=[], metavar="LOG", help="with --kept: logs of a full self-test of OLD")
    ap.add_argument("--new-logs", nargs="+", default=[], metavar="LOG", help="with --kept: the same of this version; compares the checks that ran")
    ap.add_argument("--old-tests", action="store_true", help="with --kept: run OLD's own self-test on the tools of this version")
    ap.add_argument("--dealt", action="store_true", help="with --old-tests --only: these groups are the share of one machine of a round; groups that have nothing to compare do not fail it")
    ap.add_argument("--looks-at", action="store_true", help="6.0.0 (KI-499): with --old-tests, on Linux with strace: print which files each group looks at")
    ap.add_argument("--old-side", metavar="FILE", help="6.1.0 (KI-561): with --looks-at: lines OLD_SIDE of an earlier round, so that the tools of the earlier version are not asked again")
    ap.add_argument("--part", metavar="K/N", help="with --old-tests or --new: only the K-th of N shares")
    ap.add_argument("--jobs", type=int, help="with --old-tests: groups at a time (default 2); with --new: runs at a time (default 1)")
    if argv is None and sys.argv[1:2] == ["--record"]:
        program = sys.argv[4:6][1:] if sys.argv[4:5] == ["--program"] else []
        return record(sys.argv[2], sys.argv[3], sys.argv[6 if program else 4:], *program)
    ap.add_argument("--tests-from", metavar="OLD", help="6.0.0 (KI-472): where is every check of the test files of this commit now?")
    ap.add_argument("--to", metavar="REV", help="with --tests-from: compare with this commit, not with the files as they are")
    ap.add_argument("--moved", metavar="JSON", help="with --tests-from: {old line: where it is now and why it is the same}")
    ap.add_argument("--tests", action="append", metavar="GLOB", help="with --tests-from or --each: which files are tests")
    ap.add_argument("--each", metavar="TESTS.json", help="6.0.0 (KI-472): run every test file by itself, with its time; the command after --")
    ap.add_argument("--changed", metavar="REV", help="with --each: only what a change since REV can reach")
    ap.add_argument("--learn", action="store_true", help="with --each: write the times, and prove the `only` lists")
    argv = list(sys.argv[1:] if argv is None else argv)
    at = argv.index("--") if "--" in argv else len(argv)
    a = ap.parse_args(argv[:at])
    a.command = argv[at + 1:]
    a.jobs = a.jobs or (2 if a.old_tests else 1)
    if a.command and not a.each:
        ap.error("a command after -- goes with --each")
    if a.tests_from:
        return tests_from(a, pathlib.Path(a.repo).resolve())
    if a.each:
        return each_file(a, pathlib.Path(a.repo).resolve())
    if a.kept == "previous":
        a.kept = f"v{previous_release(pathlib.Path(a.repo).resolve())[0]}"
    if a.kept:
        return (old_tests if a.old_tests else kept)(a, pathlib.Path(a.repo).resolve())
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
    paths = [registry] + ([] if a.registry else adapter_files(repo, "REGRESSIONS.json"))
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
            if layer in others and layer not in a.layer:  # 5.1.0 (KI-336)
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
                    getattr(suites[suite_path], "away_from_home", lambda: None)()  # as its own main()
                    keep_ready()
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

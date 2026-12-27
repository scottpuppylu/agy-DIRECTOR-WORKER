"""Run new or changed tests several times and compare the runs (4.0.0 R-08, PO DW4: a new test counts only after it
passed 3 runs in a row; a test that passes and fails on the same code is FLAKY).

  python -I -X utf8 tools/repeat_groups.py [--count 3] [--repo DIR] <selftest group> [<group> ...]
  python -I -X utf8 tools/repeat_groups.py [--count 3] -- <command> [<arg> ...]

Groups: each run is a fresh Python process that loads <repo>/tools/selftest.py (default: the rules checkout this file
is in) and runs the named groups, as run_groups.py does. A run's result is its exit code and the names of its failed
checks (the FAIL lines up to the first ": "; details such as temp folders differ on every run). Command mode: a run's result is the command's exit code (projects with pytest use
`-- python -m pytest <tests> -p no:cacheprovider`, or pytest-repeat's `--count=3` when it is installed).

Every run prints `RUN n/N: PASS|FAIL exit=<code> failed=<k>`. Last line:
  REPEAT: PASS runs=N              every run passed
  REPEAT: FLAKY runs=N passed=p    the runs differ (same code, different results): record it in FLAKY_REGISTER.md
  REPEAT: FAIL runs=N              every run failed the same way (a real failure, not flaky)
6.0.0 (KI-471): the self-test of a variant shares its groups out with share(): its --part K/N is one of N parts of about the same seconds,
--jobs J runs J of them at the same time on one computer. Exit 0 only for PASS; 1 for FLAKY or FAIL; 2 cannot run. Per-run timeout --timeout seconds (default 1800); a run that
times out counts as a failed run.
6.0.0 (KI-379): a group that is FLAKY here, or that selftest.py --jobs only passed when it ran again alone, goes into the register of
unstable tests (in the repo's git folder, shared by its worktrees, never committed). The second time needs a cause (--why TEST CAUSE), the
third a work order (--order), else the self-test fails; --fixed TEST HOW starts it anew; --flaky lists them. Standard library only; installs nothing.
"""
import argparse
import concurrent.futures
import datetime
import importlib.util
import json
import os
import pathlib
import shutil
import subprocess
import sys
import tempfile

HERE = pathlib.Path(__file__).resolve().parent
CHILD = "--child-run"
WHY = 900  # characters of a failure that are shown


def share(names, part, jobs, seconds, suite):
    """The names --part K/N of a self-test runs, in their order; together the parts are every name exactly once. seconds: what a group took (2
    when it is not there). With jobs this process only starts that many of itself, each with its smaller part, prints what they said and
    ends: with 0 only when all of them ended with 0."""
    try:
        k, n = map(int, str(part or "1/1").split("/"))
    except ValueError:
        k, n = 0, 0
    if not 1 <= k <= n:
        raise SystemExit(f"--part {part}: K/N with 1 <= K <= N")
    if jobs > 1:
        flags = ["-I", "-X", "utf8"] + ["-B"] * sys.flags.dont_write_bytecode
        with tempfile.TemporaryDirectory(prefix="dw_share_") as folder:
            files = [open(pathlib.Path(folder, str(j)), "w+b") for j in range(jobs)]
            running = [subprocess.Popen([sys.executable, *flags, str(suite), "--part", f"{(k - 1) * jobs + j + 1}/{n * jobs}"], stdin=subprocess.DEVNULL, stdout=file, stderr=subprocess.STDOUT)
                       for j, file in enumerate(files)]
            codes = [process.wait() for process in running]
            for file in files:
                file.seek(0)
                print(file.read().decode("utf-8", "replace"))
                file.close()
        print(f"SHARES: {'FAIL' if any(codes) else 'PASS'} part={k}/{n} jobs={jobs} exit={codes}")
        raise SystemExit(1 if any(codes) else 0)
    parts = [[0, i, set()] for i in range(n)]
    for name in sorted(set(names), key=lambda name: (-seconds.get(name, 2), name)):
        least = min(parts, key=lambda one: one[:2])
        least[0] += seconds.get(name, 2)
        least[2].add(name)
    if sorted(name for one in parts for name in one[2]) != sorted(set(names)):
        raise SystemExit("--part: the parts are not every group exactly once")
    return [name for name in names if name in parts[k - 1][2]]


def child(repo, groups):
    """One run in this process: load the selftest of repo, run the groups, print FAIL lines and the summary."""
    import inspect
    tools = pathlib.Path(repo).resolve() / "tools"
    spec = importlib.util.spec_from_file_location("selftest", tools / "selftest.py")
    s = importlib.util.module_from_spec(spec)
    sys.path.insert(0, str(tools))
    spec.loader.exec_module(s)
    getattr(s, "away_from_home", lambda: None)()  # as the suite's own main(): two runs at a time wrote into the home folder of the user, and one took the other's row away
    tmp = pathlib.Path(tempfile.mkdtemp(prefix="dw_repeat_")).resolve()
    try:
        for name in groups:
            fn = getattr(s, name, None)
            if fn is None:
                print(f"FAIL no such group: {name}")
                return 1
            s.guarded(fn, tmp) if inspect.signature(fn).parameters else s.guarded(fn)
    finally:
        shutil.rmtree(tmp, ignore_errors=True)
    for failure in s.failures:
        print("FAIL", failure)
    print(f"groups: {s.total - len(s.failures)}/{s.total} passed")
    return 1 if s.failures else 0


def one_run(argv, timeout):
    """(exit code, sorted FAIL lines) of one run; a timeout is exit -1. Each run has a temp folder of its own (6.0.0): what a tool keeps there
    under a fixed name was read by the run beside it (cloud run 51283562100)."""
    own = tempfile.mkdtemp(prefix="dw_run_")
    try:
        done = subprocess.run(argv, capture_output=True, encoding="utf-8", errors="replace", timeout=timeout,
                              stdin=subprocess.DEVNULL, env=dict(os.environ, TEMP=own, TMP=own, TMPDIR=own))
    except subprocess.TimeoutExpired:
        return -1, [f"FAIL timeout after {timeout}s"]
    except OSError as error:
        return -2, [f"FAIL cannot start: {error}"]
    finally:
        shutil.rmtree(own, ignore_errors=True)
    fails = []
    for line in (done.stdout or "").splitlines():
        if line.startswith("MEASURED "):  # 6.1.0 (KI-556): what a group measured, not part of the result
            print(line, flush=True)
        if line.startswith("FAIL"):
            fails.append(line.strip())
        elif fails and line.startswith("  - ") and len(fails[-1]) < WHY:  # 6.0.0: what regress_all.py says below it, numbers and all; after ": ", so it is no part of the result
            fails[-1] += (": " if ": " not in fails[-1] else " | ") + line[4:].strip()
        else:
            fails += [""] if fails and fails[-1] else []
    return done.returncode, sorted(line for line in fails if line)


def register_path(repo):
    """6.0.0 (KI-379): the register of unstable tests, one for all worktrees of a repo and never part of a commit."""
    done = subprocess.run(["git", "rev-parse", "--path-format=absolute", "--git-common-dir"], cwd=str(repo), capture_output=True, encoding="utf-8",
                          errors="replace")
    folder = pathlib.Path(done.stdout.strip()) / "dw" if done.returncode == 0 and done.stdout.strip() else pathlib.Path(repo) / ".dw_state"
    return folder / "flaky_tests.json"


def register(repo, change=None):
    """{test: {"seen": [[time, what]], "why", "order"}}; change(rows) is applied and written under a lock."""
    path = register_path(repo)

    def read():
        return json.loads(path.read_text(encoding="utf-8")) if path.is_file() else {}
    if change is None:
        return read()
    spec = importlib.util.spec_from_file_location("dw_audit_log", HERE / "audit_log.py")
    audit = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(audit)
    path.parent.mkdir(parents=True, exist_ok=True)
    with audit.locked(path):
        rows = read()
        change(rows)
        new = path.with_name(path.name + ".new")
        new.write_text(json.dumps(rows, ensure_ascii=False, indent=1) + "\n", encoding="utf-8")
        new.replace(path)
    return rows


def unstable(repo, name, what):
    """6.0.0 (KI-379): put NAME in the register, seen once more. (line to print, may the run pass). The second time needs a cause
    written down, the third a work order: a test that only passes when it runs again is looked into, not run until it passes."""
    row = register(repo, lambda rows: rows.setdefault(name, {"seen": []})["seen"].append(
        [datetime.datetime.now().astimezone().isoformat(timespec="seconds"), " ".join(what.split())[:300]]))[name]
    times, why, order = len(row["seen"]), row.get("why"), row.get("order")
    lacks = "工單編號" if times > 2 and not order else "原因" if times > 1 and not why else ""
    return (f"FLAKY {name} 第 {times} 次（{what}）" + (f"；原因：{why}" if why else "") + (f"；工單：{order}" if order else "")
            + (f"。沒寫{lacks}，不算通過：先查為什麼會時好時壞，再寫 repeat_groups.py --why {name} \"原因\"" + (" --order 工單編號" if times > 2 else "") if lacks else ""),
            not lacks)


def signature(code, fails):
    """What two runs must share to count as the same result: the exit code and the names of the failed checks (the
    text before the first ": "), not their details (temp folders, times and the like differ on every run)."""
    return code, tuple(sorted(line.split(": ", 1)[0] for line in fails))


def rarest(fails):
    """6.0.0: each line once, the one printed least often first: a group that shows the same expected FAIL eight times hid the real one (cloud run 51270906479)."""
    return sorted(dict.fromkeys(fails), key=fails.count)


def verdict(results):
    """PASS / FLAKY / FAIL for a list of (exit code, FAIL lines): different results across runs are FLAKY."""
    if len(set(signature(code, fails) for code, fails in results)) > 1:
        return "FLAKY"
    return "PASS" if results and results[0][0] == 0 else "FAIL"


def main(argv=None):
    argv = list(sys.argv[1:] if argv is None else argv)
    sys.stdout.reconfigure(encoding="utf-8")  # before parse_args: --help may hold non-ASCII text
    if argv[:1] == [CHILD]:
        return child(argv[1], argv[2:])
    command = []
    if "--" in argv:
        at = argv.index("--")
        argv, command = argv[:at], argv[at + 1:]
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("groups", nargs="*", help="selftest group names (or use -- <command>)")
    ap.add_argument("--count", type=int, default=3, help="how many runs (default 3)")
    ap.add_argument("--repo", default=str(HERE.parent), help="the rules checkout whose tools/selftest.py runs")
    ap.add_argument("--timeout", type=int, default=1800, help="seconds per run (default 1800)")
    ap.add_argument("--flaky", action="store_true", help="6.0.0: list the register of unstable tests")
    ap.add_argument("--why", nargs=2, metavar=("TEST", "CAUSE"), help="6.0.0: write down why TEST is unstable (--order: who works on it)")
    ap.add_argument("--order", help="with --why: the work order or KI that repairs it")
    ap.add_argument("--fixed", nargs=2, metavar=("TEST", "HOW"), help="6.0.0: TEST is repaired (HOW: the commit or what was wrong); counted anew")
    ap.add_argument("--jobs", type=int, default=1, help="runs at a time (default 1)")
    a = ap.parse_args(argv)
    if a.flaky or a.why or a.fixed:  # 6.0.0 (KI-379)
        name, text = a.why or a.fixed or (None, "")
        if name and (name not in register(a.repo) or not text.strip(" -—?？")):
            print(f"FLAKY_REGISTER: NOT_WRITTEN {name}：" + ("登記簿裡沒有這個測試" if name not in register(a.repo) else "要寫出原因"))
            return 2

        def change(rows):
            if a.fixed:
                rows["(fixed) " + name] = dict(rows.pop(name), fixed=text)
            elif name:
                rows[name].update(why=text, **({"order": a.order} if a.order else {}))
        rows = register(a.repo, change if name else None)
        for test, row in sorted(rows.items()):
            print(f"  {test}：{len(row['seen'])} 次，最近 {row['seen'][-1][0]}（{row['seen'][-1][1]}）；原因：{row.get('why') or '還沒寫'}；工單：{row.get('order') or '沒有'}"
                  + (f"；已修：{row['fixed']}" if row.get("fixed") else ""))
        print(f"FLAKY_REGISTER: {sum(1 for row in rows.values() if not row.get('fixed'))} open [{register_path(a.repo)}]")
        return 0
    if bool(a.groups) == bool(command):
        print("REPEAT: NOT_RUN name selftest groups, or a command after --, not both")
        return 2
    if a.count < 2:
        print("REPEAT: NOT_RUN --count must be at least 2 (one run cannot show a flaky test)")
        return 2
    run_argv = command or [sys.executable, "-I", "-X", "utf8", str(pathlib.Path(__file__).resolve()), CHILD,
                           a.repo, *a.groups]
    results = []
    with concurrent.futures.ThreadPoolExecutor(max(1, a.jobs)) as pool:  # 6.0.0 (KI-391): --jobs runs at a time, printed in order
        for n, (code, fails) in enumerate(pool.map(lambda _: one_run(run_argv, a.timeout), range(a.count)), 1):
            results.append((code, fails))
            print(f"RUN {n}/{a.count}: {'PASS' if code == 0 else 'FAIL'} exit={code} failed={len(fails)}", flush=True)
            for line in rarest(fails)[:5]:
                print(f"  {line[:WHY]}")
    result = verdict(results)
    passed = sum(1 for code, _ in results if code == 0)
    print(f"REPEAT: {result} runs={a.count}" + (f" passed={passed}" if result == "FLAKY" else ""))
    if result == "FLAKY" and a.groups:  # 6.0.0 (KI-379): listed, so the next time is the second time
        first = next((rarest(fails)[0] for code, fails in results if code and fails), "")
        for name in a.groups if len(a.groups) == 1 else sorted({m for _, fails in results for f in fails for m in a.groups if m in f}) or a.groups:
            print(unstable(a.repo, name, f"{passed}/{a.count} 次過；{first}")[0])
    return 0 if result == "PASS" else 1


if __name__ == "__main__":
    sys.exit(main())

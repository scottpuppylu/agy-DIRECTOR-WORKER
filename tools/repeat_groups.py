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
Exit 0 only for PASS; 1 for FLAKY or FAIL; 2 cannot run. Per-run timeout --timeout seconds (default 1800); a run that
times out counts as a failed run. Standard library only; installs nothing.
"""
import argparse
import importlib.util
import pathlib
import shutil
import subprocess
import sys
import tempfile

HERE = pathlib.Path(__file__).resolve().parent
CHILD = "--child-run"


def child(repo, groups):
    """One run in this process: load the selftest of repo, run the groups, print FAIL lines and the summary."""
    import inspect
    tools = pathlib.Path(repo).resolve() / "tools"
    spec = importlib.util.spec_from_file_location("selftest", tools / "selftest.py")
    s = importlib.util.module_from_spec(spec)
    sys.path.insert(0, str(tools))
    spec.loader.exec_module(s)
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
    """(exit code, sorted FAIL lines) of one run; a timeout is exit -1."""
    try:
        done = subprocess.run(argv, capture_output=True, encoding="utf-8", errors="replace", timeout=timeout,
                              stdin=subprocess.DEVNULL)
    except subprocess.TimeoutExpired:
        return -1, [f"FAIL timeout after {timeout}s"]
    except OSError as error:
        return -2, [f"FAIL cannot start: {error}"]
    fails = sorted(line.strip() for line in (done.stdout or "").splitlines() if line.startswith("FAIL"))
    return done.returncode, fails


def signature(code, fails):
    """What two runs must share to count as the same result: the exit code and the names of the failed checks (the
    text before the first ": "), not their details (temp folders, times and the like differ on every run)."""
    return code, tuple(sorted(line.split(": ", 1)[0] for line in fails))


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
    a = ap.parse_args(argv)
    if bool(a.groups) == bool(command):
        print("REPEAT: NOT_RUN name selftest groups, or a command after --, not both")
        return 2
    if a.count < 2:
        print("REPEAT: NOT_RUN --count must be at least 2 (one run cannot show a flaky test)")
        return 2
    run_argv = command or [sys.executable, "-I", "-X", "utf8", str(pathlib.Path(__file__).resolve()), CHILD,
                           a.repo, *a.groups]
    results = []
    for n in range(1, a.count + 1):
        code, fails = one_run(run_argv, a.timeout)
        results.append((code, fails))
        print(f"RUN {n}/{a.count}: {'PASS' if code == 0 else 'FAIL'} exit={code} failed={len(fails)}")
        for line in fails[:5]:
            print(f"  {line[:300]}")
    result = verdict(results)
    passed = sum(1 for code, _ in results if code == 0)
    print(f"REPEAT: {result} runs={a.count}" + (f" passed={passed}" if result == "FLAKY" else ""))
    return 0 if result == "PASS" else 1


if __name__ == "__main__":
    sys.exit(main())

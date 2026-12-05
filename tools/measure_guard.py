"""Guard a measurement against a polluted work tree, and report the spread of repeated runs (4.0.0 N9).

A test or benchmark result only counts when the run did not change the code it measured. measure_guard.py hashes
every tracked file of the git work tree (the content on disk, plus HEAD and the tracked-file list) before and after
each run of COMMAND. Any difference makes the whole result INVALID and names the files and the run that changed
them. Untracked files (logs, caches, outputs) are not counted.

  measure_guard.py [--repo DIR] [--repeat N] [--metric REGEX --unit UNIT] [--timeout S] -- COMMAND [ARG...]

  --repeat N        run COMMAND N times (default 5) and report min / median / max: one run is not a measurement.
                    Use --repeat 1 for a plain before / after guard (e.g. around selftest).
  --metric REGEX    a regular expression with one group that captures a number in COMMAND's output; each run
                    must print it. --unit is required with it (a number without a unit is not a result).
  --diff D          with --metric: the smallest difference (in --unit) the measurement must tell apart. From the
                    runs' standard deviation it prints how many runs per version that takes (`~ RUNS_NEEDED`, two
                    versions, 5 % false alarm, 80 % power) and `~ WARN UNDERPOWERED` when --repeat is fewer: run a
                    short pilot first, then size the real series (L-400-19). Change one thing per round.
  --timeout S       stop a run after S seconds (counted as a failed run).

After the first run it prints `~ ESTIMATE` (the time all N runs will take at that pace), so a long series can be
stopped early. The last line is one of
  MEASURE: VALID runs=N wall_s min=.. median=.. max=.. [metric UNIT min=.. median=.. max=.. spread=..
                                                       [runs_needed=..]]
  MEASURE: INVALID changed=K (the work tree changed: the numbers are not reported)
  MEASURE: FAIL failed_runs=K (a run exited non-zero, timed out or did not print the metric)
Exit 0 only for VALID; 1 for INVALID or FAIL; 2 for usage errors or when DIR is not a git work tree.

Why a wrapper and not a change inside selftest: the guard must sit outside the process it judges (a tool cannot
vouch that it did not change itself), it serves every evaluation command (selftest, run_groups, a benchmark) without
editing them, and selftest is a file many batches change at once. Standard library and the git program only; it
only reads the work tree.
"""
import argparse
import hashlib
import math
import pathlib
import re
import statistics
import subprocess
import sys
import time


class GitFailed(Exception):
    """4.0.0 B9e: a git call of the guard failed; the work tree was not read, so nothing can be compared."""


def git_strict(repo, *args, allow=(0,)):
    """(returncode, stdout bytes); GitFailed with the exit code and git's own words for any other exit code."""
    try:
        done = subprocess.run(["git", "-C", str(repo), *args], capture_output=True)
    except OSError as error:
        raise GitFailed(f"git {args[0]} did not start: {error}")
    if done.returncode not in allow or (done.returncode != 0 and done.stderr.strip()):
        code = done.returncode
        code = f"{code} (0x{code & 0xFFFFFFFF:08X})" if code < 0 or code >= 0x80000000 else str(code)
        said = " ".join(done.stderr.decode("utf-8", "replace").split())[-300:] or "no output"
        raise GitFailed(f"git {' '.join(args[:2])} failed (exit {code}): {said}")
    return done.returncode, done.stdout


def snapshot(repo):
    """{"HEAD": commit, path: sha256 | MISSING | DIR} of the tracked files' content on disk. 4.0.0 B9e: GitFailed when
    git fails (it was "no HEAD, no tracked file", so two failed snapshots compared equal and the guard said VALID)."""
    code, head = git_strict(repo, "rev-parse", "--verify", "-q", "HEAD", allow=(0, 1))  # 1, silent: no commit yet
    state = {"HEAD": head.decode().strip() if code == 0 and head.strip() else "NONE"}
    listing = git_strict(repo, "ls-files", "-z")[1]
    for raw in filter(None, listing.split(b"\0")):
        name = raw.decode("utf-8", "surrogateescape")
        path = pathlib.Path(repo) / name
        if path.is_dir():  # a submodule (gitlink): its own commit is in HEAD's tree
            state[name] = "DIR"
        elif not path.exists():
            state[name] = "MISSING"
        else:
            state[name] = hashlib.sha256(path.read_bytes()).hexdigest()
    return state


def changed(before, after):
    """The names whose state differs (HEAD, changed, deleted, newly tracked or untracked files)."""
    return sorted(n for n in set(before) | set(after) if before.get(n) != after.get(n))


def spread(values):
    return min(values), statistics.median(values), max(values)


def fmt(number):
    return f"{number:g}"


def secs(number):
    return f"{number:.3f}"


def runs_needed(sd, diff, z_alpha=1.959964, z_power=0.841621):
    """Runs per version to tell two means diff apart: 2 * (z_a + z_b)^2 * sd^2 / diff^2 (two-sided 5 %, power 80 %),
    at least 2."""
    return max(2, math.ceil(2 * (z_alpha + z_power) ** 2 * sd ** 2 / diff ** 2))


def main(argv=None):
    sys.stdout.reconfigure(encoding="utf-8")  # before parse_args: --help prints during parsing
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--repo", default=".", help="the git work tree to guard (default: the current folder)")
    ap.add_argument("--repeat", type=int, default=5, help="how many runs (default 5)")
    ap.add_argument("--metric", help="regex with one group: the number to read from each run's output")
    ap.add_argument("--unit", help="the metric's unit (required with --metric)")
    ap.add_argument("--diff", type=float, help="with --metric: the smallest difference to tell apart, in --unit")
    ap.add_argument("--timeout", type=float, help="seconds before a run is stopped")
    ap.add_argument("command", nargs=argparse.REMAINDER, help="-- COMMAND [ARG...]")
    a = ap.parse_args(argv)
    command = a.command[1:] if a.command[:1] == ["--"] else a.command
    if not command:
        ap.error("give the command after --")
    if a.repeat < 1:
        ap.error("--repeat must be 1 or more")
    if a.metric and not (a.unit or "").strip():
        ap.error("--metric needs --unit: a number without a unit is not a result (L-400-22)")
    if a.unit and not a.metric:
        ap.error("--unit goes with --metric")
    if a.diff is not None and (not a.metric or a.diff <= 0):
        ap.error("--diff needs --metric and a difference above 0")
    try:
        metric = re.compile(a.metric) if a.metric else None
    except re.error as error:
        ap.error(f"--metric does not compile: {error}")
    if metric and metric.groups != 1:
        ap.error("--metric needs exactly one group")
    repo = pathlib.Path(a.repo)
    try:
        git_strict(repo, "rev-parse", "--is-inside-work-tree")
    except GitFailed as error:  # 4.0.0 B9e: with git's own words (a git that did not run is not "no work tree")
        print(f"FAIL {repo}: not a git work tree ({error})")
        return 2
    walls, values, failed, dirty = [], [], 0, {}
    try:
        return measure(a, repo, command, metric, walls, values, failed, dirty)
    except GitFailed as error:
        print(f"MEASURE: INVALID the guard could not read the work tree: {error}")
        return 1


def measure(a, repo, command, metric, walls, values, failed, dirty):
    state = snapshot(repo)
    print(f"  guard: {len(state) - 1} tracked files hashed")
    for n in range(1, a.repeat + 1):
        start = time.perf_counter()
        try:
            done = subprocess.run(command, capture_output=True, encoding="utf-8", errors="replace", timeout=a.timeout)
            code, out = done.returncode, (done.stdout or "") + (done.stderr or "")
        except subprocess.TimeoutExpired:
            code, out = "timeout", ""
        except OSError as error:
            print(f"FAIL cannot run {command[0]}: {error.strerror or error}")
            return 2
        wall = time.perf_counter() - start
        walls.append(wall)
        after = snapshot(repo)
        moved = changed(state, after)
        state = after
        note = ""
        if metric and code == 0:
            found = metric.findall(out)
            try:
                values.append(float(found[-1]))
                note = f", {a.unit} {found[-1]}"
            except (IndexError, ValueError):
                note = ", metric not found"
                failed += 1
        if code != 0:
            failed += 1
            note += "".join(f"\n      {line}" for line in out.strip().splitlines()[-3:])
        print(f"  run {n}/{a.repeat}: exit {code}, {secs(wall)} s{note}")
        if moved:
            dirty[n] = moved
            print(f"  - ✗ run {n} changed the work tree: {', '.join(moved[:10])}"
                  + (f" (+{len(moved) - 10} more)" if len(moved) > 10 else ""))
        if n == 1 and a.repeat > 1:
            print(f"  ~ ESTIMATE: {a.repeat} runs ≈ {secs(wall * a.repeat)} s at this pace")
    if dirty:
        files = sorted({f for moved in dirty.values() for f in moved})
        print(f"MEASURE: INVALID changed={len(files)} runs={','.join(map(str, dirty))}")
        return 1
    if failed:
        print(f"MEASURE: FAIL failed_runs={failed} runs={a.repeat}")
        return 1
    line = "MEASURE: VALID runs={} wall_s min={} median={} max={}".format(a.repeat, *map(secs, spread(walls)))
    if metric:
        low, mid, high = spread(values)
        line += f" metric {a.unit} min={fmt(low)} median={fmt(mid)} max={fmt(high)} spread={fmt(high - low)}"
    if a.diff and len(values) < 2:
        print("  ~ WARN RUNS_NEEDED unknown: one run has no spread; --repeat 3 or more for a pilot")
    elif a.diff:
        needed = runs_needed(statistics.stdev(values), a.diff)
        print(f"  ~ RUNS_NEEDED: {needed} runs per version to tell {fmt(a.diff)} {a.unit} apart "
              f"(sd={fmt(statistics.stdev(values))} {a.unit})")
        if needed > a.repeat:
            print(f"  ~ WARN UNDERPOWERED: {a.repeat} runs cannot tell {fmt(a.diff)} {a.unit} from noise; run {needed}")
        line += f" runs_needed={needed}"
    print(line)
    return 0


if __name__ == "__main__":
    try:
        sys.exit(main())
    except KeyboardInterrupt:
        sys.exit(130)
    except Exception as error:  # the top level hides tracebacks; the problem is still reported
        print(f"FAIL measure_guard: internal error ({type(error).__name__})")
        sys.exit(2)

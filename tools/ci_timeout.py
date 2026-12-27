"""Put each CI job's timeout into the project's GitHub workflows (5.0.0, KI-065 follow-up, C1C ruling 4).

The number is the project's own: director_work.json "ci": {"timeout_minutes": ...}. Either one whole number for
every job, or an object:
    {"default": 60, "windows": 45, "linux": 30, "macos": 30, "jobs": {"gitleaks": 15}}
A job named under "jobs" wins; then the runner's system, read from its runs-on line (windows / ubuntu or linux /
macos); then "default". A job that none of them names keeps the timeout it has.
Not set (no "ci" block, or no config at all): a job that has a timeout keeps it, a job that has none gets DW's
default of 90 minutes, and one NOTE line says the number can be tuned from real run times. Nothing is ever blocked:
GitHub's own default is 6 hours, so any number written here only shortens a hung run.

  ci_timeout.py [--repo DIR] [--config FILE] [--apply]

Without --apply it only reports. Per job one line:
  CI_TIMEOUT OK        <file> <job> <n>          already as wanted (or has one and nothing is set)
  CI_TIMEOUT MISSING   <file> <job> want <n>     no timeout-minutes yet                       -> exit 1
  CI_TIMEOUT DIFFERENT <file> <job> <n> want <m> the project's number is another one          -> exit 1
  CI_TIMEOUT SET       <file> <job> <n>          written (--apply)
  CI_TIMEOUT NOTE      ...                       hint, never a failure
Only the job keys directly under `jobs:` (two spaces in) are read; a job's own `timeout-minutes:` sits four spaces
in. A step's timeout-minutes (deeper) is left alone. Workflows are tracked files: --apply writes them in the
worktree given by --repo only; commit them like any other change. setup_project_settings.py shows these lines too and
never writes them (6.1.0, KI-504): the workflows are the project's own.
"""
import argparse
import json
import pathlib
import re
import subprocess
import sys

DEFAULT_MINUTES = 90
SYSTEMS = ("windows", "linux", "macos")
OBJECT_KEYS = ("default",) + SYSTEMS + ("jobs",)
JOB_RE = re.compile(r"^  ([A-Za-z0-9_-]+):[ \t]*(?:#.*)?$")
TIMEOUT_RE = re.compile(r"^    timeout-minutes:[ \t]*(\S+)[ \t]*(#.*)?$")
RUNS_ON_RE = re.compile(r"^    runs-on:[ \t]*(.+?)[ \t]*$")
NOTE_UNSET = (f"ci.timeout_minutes 沒設：沒有 timeout 的 CI job 用 DW 預設 {DEFAULT_MINUTES} 分鐘；可依實測調整"
              "（director_work.json \"ci\": {\"timeout_minutes\": ...}，再跑 tools/ci_timeout.py --apply）")


def whole(value):
    return isinstance(value, int) and not isinstance(value, bool) and 1 <= value <= 360


def settings_from(data):
    """(spec, problems) from a director_work.json object; spec None = not set."""
    block = data.get("ci") if isinstance(data, dict) else None
    if block is None:
        return None, []
    if not isinstance(block, dict):
        return None, [f"ci: an object with timeout_minutes, got {block!r}"]
    problems = [f"ci.{k}: no tool reads it (keys: timeout_minutes)" for k in block
                if k != "timeout_minutes" and not k.startswith("_")]
    spec = block.get("timeout_minutes")
    if spec is None:
        return None, problems
    if whole(spec):
        return spec, problems
    if not isinstance(spec, dict):
        return None, problems + [f"ci.timeout_minutes: a whole number 1-360 or an object, got {spec!r}"]
    for key, value in spec.items():
        if key.startswith("_"):
            continue
        if key not in OBJECT_KEYS:
            problems.append(f"ci.timeout_minutes.{key}: not read (keys: {', '.join(OBJECT_KEYS)})")
        elif key == "jobs":
            if not isinstance(value, dict) or not all(whole(v) for v in value.values()):
                problems.append("ci.timeout_minutes.jobs: job name -> a whole number 1-360")
        elif not whole(value):
            problems.append(f"ci.timeout_minutes.{key}: a whole number 1-360, got {value!r}")
    return (None if problems else spec), problems


def system_of(runs_on):
    text = (runs_on or "").lower()
    if "windows" in text:
        return "windows"
    if "ubuntu" in text or "linux" in text:
        return "linux"
    if "macos" in text:
        return "macos"
    return None


def wanted(spec, job, runs_on):
    """(minutes, source) the project wants for this job, or (None, None) = keep what is there."""
    if spec is None:
        return None, None
    if whole(spec):
        return spec, "ci.timeout_minutes"
    jobs = spec.get("jobs") or {}
    if job in jobs:
        return jobs[job], f"ci.timeout_minutes.jobs.{job}"
    system = system_of(runs_on)
    if system and system in spec:
        return spec[system], f"ci.timeout_minutes.{system}"
    if "default" in spec:
        return spec["default"], "ci.timeout_minutes.default"
    return None, None


def jobs_of(lines):
    """[(name, start, end)] of the job blocks under the top-level `jobs:` key (line indexes, end exclusive)."""
    try:
        top = next(i for i, line in enumerate(lines) if re.match(r"^jobs:[ \t]*(?:#.*)?$", line))
    except StopIteration:
        return []
    end_all = next((i for i in range(top + 1, len(lines)) if re.match(r"^[^\s#]", lines[i])), len(lines))
    starts = [(i, JOB_RE.match(lines[i]).group(1)) for i in range(top + 1, end_all) if JOB_RE.match(lines[i])]
    return [(name, i, starts[k + 1][0] if k + 1 < len(starts) else end_all) for k, (i, name) in enumerate(starts)]


def plan(text, spec):
    """(new_text, rows); rows = (status, job, have, want, source)."""
    newline = "\r\n" if "\r\n" in text else "\n"
    lines = text.replace("\r\n", "\n").split("\n")
    rows, edits = [], []
    for name, start, end in jobs_of(lines):
        block = range(start + 1, end)
        at = next((i for i in block if TIMEOUT_RE.match(lines[i])), None)
        runs = next((RUNS_ON_RE.match(lines[i]).group(1) for i in block if RUNS_ON_RE.match(lines[i])), "")
        have = TIMEOUT_RE.match(lines[at]).group(1) if at is not None else None
        want, source = wanted(spec, name, runs)
        if want is None:
            if have is not None:
                rows.append(("OK", name, have, have, "kept"))
                continue
            want, source = DEFAULT_MINUTES, "DW default"
        if have == str(want):
            rows.append(("OK", name, have, want, source))
            continue
        rows.append(("DIFFERENT" if have is not None else "MISSING", name, have, want, source))
        if at is not None:
            comment = TIMEOUT_RE.match(lines[at]).group(2)
            edits.append(("replace", at, f"    timeout-minutes: {want}" + (f"  {comment}" if comment else "")))
        else:
            runs_at = next((i for i in block if RUNS_ON_RE.match(lines[i])), start)
            edits.append(("insert", runs_at + 1, f"    timeout-minutes: {want}"))
    for kind, index, line in sorted(edits, key=lambda e: e[1], reverse=True):
        if kind == "replace":
            lines[index] = line
        else:
            lines.insert(index, line)
    return newline.join(lines), rows


def workflows(repo):
    folder = repo / ".github" / "workflows"
    return sorted(p for p in folder.glob("*") if p.suffix in (".yml", ".yaml") and p.is_file()) if folder.is_dir() else []


def find_config(repo, explicit=None):
    if explicit:
        return pathlib.Path(explicit)
    for cand in (repo / "director_work.json", repo / "DIRECTOR" / "director_work.json"):
        if cand.is_file():
            return cand
    return None


def run(repo, config=None, apply=False, out=print):
    """Report (or write) every workflow job of repo; returns the number of MISSING / DIFFERENT left (or bad config)."""
    repo = pathlib.Path(repo)
    flows = workflows(repo)
    if not flows:
        return 0
    spec, problems = None, []
    path = find_config(repo, config)
    if path is not None:
        try:
            spec, problems = settings_from(json.loads(path.read_text(encoding="utf-8-sig")))
        except (OSError, ValueError) as error:
            problems = [f"{path.name}: cannot read ({error.__class__.__name__})"]
    for problem in problems:
        out(f"CI_TIMEOUT BAD_CONFIG {problem}")
    if problems:
        return len(problems)
    left = 0
    for flow in flows:
        raw = flow.read_bytes().decode("utf-8")
        new, rows = plan(raw, spec)
        rel = flow.relative_to(repo).as_posix()
        for status, job, have, want, source in rows:
            if status == "OK":
                out(f"CI_TIMEOUT OK {rel} {job} {have} ({source})")
            elif apply:
                out(f"CI_TIMEOUT SET {rel} {job} {want} ({source}; was {have or 'none'})")
            else:
                left += 1
                tail = f"{have} want {want}" if status == "DIFFERENT" else f"want {want}"
                out(f"CI_TIMEOUT {status} {rel} {job} {tail} ({source})")
        if apply and new != raw:
            flow.write_bytes(new.encode("utf-8"))
            again, _ = plan(flow.read_bytes().decode("utf-8"), spec)
            if again != flow.read_bytes().decode("utf-8"):
                out(f"CI_TIMEOUT FAIL {rel}: re-read does not match")
                left += 1
    if spec is None:
        out(f"CI_TIMEOUT NOTE {NOTE_UNSET}")
    return left


def main(argv=None):
    sys.stdout.reconfigure(encoding="utf-8")
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--repo", help="the worktree whose .github/workflows are read (default: the current git worktree)")
    ap.add_argument("--config", help="director_work.json (default: <repo>/ or <repo>/DIRECTOR/)")
    ap.add_argument("--apply", action="store_true", help="write the timeouts; without it nothing is written")
    a = ap.parse_args(argv)
    if a.repo:
        repo = pathlib.Path(a.repo).resolve()
    else:
        done = subprocess.run(["git", "rev-parse", "--show-toplevel"], capture_output=True, text=True)
        repo = pathlib.Path(done.stdout.strip() if done.returncode == 0 else ".").resolve()
    if not workflows(repo):
        print(f"CI_TIMEOUT NONE no .github/workflows/*.yml in {repo}")
        return 0
    return 1 if run(repo, a.config, a.apply) else 0


if __name__ == "__main__":
    sys.exit(main())

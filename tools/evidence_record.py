"""Keep a small, re-checkable record of a verification: command, exit code, end of the output, git HEAD and the SHA-256 of
what it produced. The full output stays out of the record and out of the conversation.

  run     run a command and write <out-dir>/<time>-<label>.json; never overwrites a record. With --order ORDER the
          record's `order` field holds the order's ID, REVISION and hash (the hash gate_check.py --hash prints for
          its DISPATCH line), so gate_check --match can tell evidence for an older revision (required from the next
          MAJOR version; exit 2 NOT_RUN when the order cannot be read or its title and file name name two IDs)
          6.0.0 (KI-393) --reuse: the same check on the same content is not run twice. When --out-dir holds a passed record with the same
          fingerprint, nothing runs: `EVIDENCE: REUSED file=...`, exit 0. The fingerprint: the commit, every changed or new file, the command and
          its folder, the program, the packages of its Python, this system, and what the project names as used besides: --uses FILE (an ignored
          file, a build, settings), --uses-env NAME (only its hash is kept). It is taken before and after; when they differ the record can never be
          reused. Never reused: a check without --reuse, outside git, one that failed once on this content, a missing or changed artifact, a
          record of another order. Every tenth time it runs all the same, and --fresh makes it run. A check that measures speed or looks for a
          fault that comes and goes must not have --reuse; a release runs everything.
          6.0.0 (KI-477): a test program that passed without running one test (a wrong name or filter, all of them skipped) is no pass: exit 5, and
          the record is refused as evidence. `tests=n` in the last line is what its own summary says (pytest, unittest, selftest.py, jest, vitest,
          node, mocha, rspec, go, cargo, dotnet, bun); any other program has no such line and is judged by its exit code as before. A project
          without a single test file passes, and the record says so; --zero-ok WHY when no test is what you expect.
  verify  check the record's fields, hash the artifacts again and compare. The last line reports three things apart:
          integrity (artifacts unchanged), test (passed only when the approved check reruns with exit 0; not-rerun
          otherwise) and artifacts (a missing one is never OK)

verify --rerun --order ORDER --dispatch-log LOG --repo REPO --candidate SHA
          runs the check the Director approved, not the command written in the record:
          1. the order's hash and REVISION must equal its latest DISPATCH line in LOG (exit 2 otherwise);
          2. the record's label names the AC; the order's `CHECKS:` line for that AC is the command (exit 2 if none);
          3. REPO's HEAD must be the candidate (40 hex digits); REPO must have no changed or untracked file, no file
             marked assume-unchanged or skip-worktree and no `refs/replace/` ref (exit 2). Git runs with replace
             objects off, so a replace ref cannot pass another tree off as the candidate's;
          4. the program is an absolute path, a path inside the candidate (`./tools/check`) or python / python3 (this
             Python); a bare name the PATH would resolve is refused (exit 2). 2.2.3 (L-055): git is the exception,
             for read-only work only: the subcommand must come first and be one of diff, show, log, status,
             rev-parse, ls-files, cat-file; an option before it (-c, -C, --git-dir ...), any other subcommand (push,
             commit, reset, checkout ...) or an option that writes a file or runs a program (--output, --ext-diff,
             --textconv, --filters, --no-index) is refused (exit 2);
          5. the candidate's tree is written from git's objects into a new temporary folder, each blob's hash checked,
             and the check runs there without a shell: never in REPO's working files. A record made at another
             commit, or whose command is not the approved one, is a MISMATCH (exit 1); the record's command is only
             compared, never run. Artifacts are hashed again in that folder, at their path relative to the record's
             cwd; one that comes out different is a MISMATCH;
          6. after the check REPO is read again: a HEAD, tree, status or flag that changed is a MISMATCH (exit 1);
          7. the record's `order` binding is compared with the order by gate_check's rules (check_binding, G03b): bound
             to another order, or to another REVISION or hash with no `EVIDENCE_EQUIVALENT` whole line in LOG, is a
             MISMATCH for a Strict order and a `~` note for a Standard one; an unbound record is a WARN note at
             REVISION 1 and, from REVISION 2, a MISMATCH (Strict) or a note (Standard).
          A read-only git check runs in REPO itself (it needs the history), not in the folder: with replace objects,
          fsmonitor, pager, optional locks, external diff and textconv off; step 6 still reads REPO again after it.
          The last line adds `check=AC-n source=order candidate=<12 digits>`.
          The folder holds the committed files only: no .git, no untracked or ignored files. This proves the approved
          check ran on the candidate's tree; it still runs the candidate's own test code, so it is not a sandbox.
          6.0.0 (KI-477) --break (a Strict order, its most important AC; optional): after the check passed, one changed line is broken on purpose in
          a new copy of the candidate and the check runs again; it must fail. Up to three places, or the one you name (--break src/a.py:12).
          `BREAK: seen ...` when it failed, `~ WARN CHECK_PROVES_NOTHING ...` when it passed every time: a reminder, the result stays the same.
verify --rerun-recorded
          runs the command written in the record, in its cwd: the old --rerun. Anyone who can edit the record chooses
          what runs, so it reports test=recorded-command-passed source=record, never test=passed.

A record proves what ran and which files came out, not that the result is right.
Do not put secrets in the command: it is stored as written, and so is the end of its output.

Exit codes of run: the command's own; 124 timed out; 127 command not found; 3 the command passed but an artifact is missing;
4 the command passed but the --log could not be written in full (2.2: the record has `log_error`); 5 it passed without running a test; 2 NOT_RUN: a --log
that cannot be opened (2.2: nothing runs, no record is written) or an --order that cannot be read.
Exit codes of verify: 0 OK; 1 something differs, failed or is missing; 2 could not read the record, it is not one, or
the rerun was refused before anything ran (NOT_RUN).
"""
import argparse
import importlib.util
import collections
import datetime
import hashlib
import json
import locale
import os
import pathlib
import platform
import re
import shutil
import subprocess
import sys
import tempfile
import threading
import time

MAX_LINE = 400
SHA = re.compile(r"[0-9a-fA-F]{7,40}")
# field: type a record written by `run` has; a record missing one, or with another type, is not evidence
SCHEMAS = (1,)  # record versions this tool writes and reads
RECORD_FIELDS = {"schema": int, "label": str, "command": (list, str), "cwd": str, "started": str, "finished": str,
                 "exit_code": int, "timed_out": bool, "git": dict, "artifacts": list, "order": dict, "log_error": str,
                 "tests_ran": int, "zero_ok": str}
# order: `run --order` only; null or absent means the record is not bound to an order (G03b).
# log_error (2.2, F15): the --log could not be written in full while the command ran; the record is then incomplete.
# tests_ran (KI-477): what the test program's own summary says, null when it has none; zero_ok: why no test is all right.
OPTIONAL_FIELDS = ("order", "log_error", "tests_ran", "zero_ok")
CORE_FIELDS = ("command", "exit_code", "artifacts")  # a record without `schema` (legacy) must still have these


def record_problems(record):
    """Why a parsed JSON value is not a complete evidence record; empty when it is one.
    Without `schema` only CORE_FIELDS are required (the caller reports it as legacy)."""
    if not isinstance(record, dict):
        return ["not a JSON object"]
    out = []
    required = CORE_FIELDS if "schema" not in record else [key for key in RECORD_FIELDS if key not in OPTIONAL_FIELDS]
    for key, kind in RECORD_FIELDS.items():  # a field a legacy record does have must still have the right type
        names = " or ".join(k.__name__ for k in (kind if isinstance(kind, tuple) else (kind,)))
        if key not in record or (record[key] is None and key not in required):
            if key in required:
                out.append(f"missing field {key}")
        elif not isinstance(record[key], kind) or (kind is int and isinstance(record[key], bool)):
            out.append(f"field {key} is not {names}")
    if isinstance(record.get("command"), (list, str)) and not record["command"]:
        out.append("command is empty")
    elif isinstance(record.get("command"), list) and not all(isinstance(part, str) for part in record["command"]):
        out.append("command: every part must be a string")
    git = record.get("git")
    if isinstance(git, dict) and git.get("head") is not None and not (isinstance(git["head"], str) and SHA.fullmatch(git["head"])):
        out.append(f"git.head is not a commit hash: {git['head']}")
    if record.get("tests_ran") == 0 and record.get("exit_code") == 0 and not str(record.get("zero_ok") or "").strip():
        out.append("一個測試都沒跑，不算通過：看檔名、篩選條件、資料夾對不對，或是不是全部被跳過，改好再跑一次（本來就不該有測試：run --zero-ok 原因）")
    order = record.get("order")
    if isinstance(order, dict) and not (isinstance(order.get("id"), str) and order["id"].strip()
                                        and isinstance(order.get("rev"), int) and not isinstance(order["rev"], bool)
                                        and order["rev"] >= 1 and isinstance(order.get("sha"), str)
                                        and re.fullmatch(r"[0-9a-f]{64}", order["sha"])):
        out.append("order: needs id (text), rev (a whole number from 1) and sha (64 lower-case hex digits)")
    artifacts = record.get("artifacts")
    for n, item in enumerate(artifacts if isinstance(artifacts, list) else [], 1):  # another type is reported above
        if not isinstance(item, dict) or not isinstance(item.get("path"), str) or "sha256" not in item:
            out.append(f"artifact {n} has no path or sha256")
        elif item["sha256"] is not None and not (isinstance(item["sha256"], str) and re.fullmatch(r"[0-9a-f]{64}", item["sha256"])):
            out.append(f"artifact {n}: sha256 is not 64 hex digits")
    return out


def now():
    return datetime.datetime.now().astimezone().isoformat(timespec="seconds")


def hash_file(path):
    digest = hashlib.sha256()
    with open(path, "rb") as f:
        for chunk in iter(lambda: f.read(1024 * 1024), b""):
            digest.update(chunk)
    return digest.hexdigest()


def hash_artifact(path):
    """A file's SHA-256, or for a folder the SHA-256 of its sorted `relative path + file hash` lines."""
    p = pathlib.Path(path).resolve()
    if p.is_file():
        return {"path": str(p), "kind": "file", "size": p.stat().st_size, "sha256": hash_file(p)}
    if p.is_dir():
        files = sorted((f for f in p.rglob("*") if f.is_file()), key=lambda f: f.relative_to(p).as_posix())
        digest = hashlib.sha256()
        for f in files:
            digest.update(f"{f.relative_to(p).as_posix()}\0{hash_file(f)}\n".encode("utf-8"))
        return {"path": str(p), "kind": "folder", "size": sum(f.stat().st_size for f in files),
                "files": len(files), "sha256": digest.hexdigest()}
    return {"path": str(p), "kind": "missing", "sha256": None}


def decode(raw):
    try:
        return raw.decode("utf-8")
    except UnicodeDecodeError:
        return raw.decode(locale.getpreferredencoding(False), "replace")


def python_fallback(name):
    """4.0.0 B8g: a check written `python ...` on a system that has only `python3` (Ubuntu, Debian) runs with the
    Python running this tool, as the trusted rerun already does (program_in); any other missing program stays as
    written and fails to start (exit 127)."""
    return sys.executable if name.lower() in PYTHON_NAMES and sys.executable else name


# KI-477: how many tests ran, from the summary line of the test program, never from other words of its output. The idea of the three answers (n, none,
# not known) is of gstack, docs/designs/HONEST_WORK_GATE_INTEGRITY.md W3 @ 5e799b65190b66681baa41d6810e049fb21b4ea0 (MIT, Copyright (c) 2026 Garry Tan).
COLOUR = re.compile(r"\x1b\[[0-9;]*m")
RAN_WORDS = re.compile(r"(\d+) (?:passed|failed|errors?|xfailed|xpassed)\b")
SUMMARIES = (  # (the whole line, how many ran)
    (re.compile(r"(?:=+ )?(?:no tests ran|\d+ (?:passed|failed|errors?|skipped|deselected|xfailed|xpassed|warnings?|rerun)\b.*) in [\d.]+s?(?: \([\d:]+\))?(?: =+)?"), lambda m: sum(map(int, RAN_WORDS.findall(m[0])))),
    (re.compile(r"Ran (\d+) tests? in [\d.]+s"), lambda m: int(m[1])),
    (re.compile(r"selftest: (?!INSTALL_ONLY).*?(\d+)/(\d+) (?:checks )?passed.*"), lambda m: int(m[2])),
    (re.compile(r"Tests:?\s+(?:\d+ \w+(?:, | \| ))*\d+ \w+(?: \(\d+\))?(?:, \d+ total)?"), lambda m: sum(map(int, RAN_WORDS.findall(m[0])))),
    (re.compile(r"No tests? (?:files )?found, exiting with code 0"), lambda m: 0),
    (re.compile(r"(?:#|\u2139) tests (\d+)"), lambda m: int(m[1])),
    (re.compile(r"(\d+) (?:passing|failing)(?: \([\d.]+\w+\))?"), lambda m: int(m[1])),
    (re.compile(r"(\d+) examples?, \d+ failures?.*"), lambda m: int(m[1])),
    (re.compile(r"test result: \w+\. (\d+) passed; (\d+) failed;.*"), lambda m: int(m[1]) + int(m[2])),
    (re.compile(r"\?\s+\S+\s+\[no test files\]|ok\s+\S+\s+\S+\s+\[no tests to run\]"), lambda m: 0),
    (re.compile(r"(?:ok|FAIL)\s+\S+\s+(?:[\d.]+s|\(cached\))(?:\s+coverage:.*)?"), lambda m: 1),  # go says no number, only that some ran
    (re.compile(r"(?:Passed|Failed)!\s+-\s+Failed:\s+(\d+), Passed:\s+(\d+),.*"), lambda m: int(m[1]) + int(m[2])),
    (re.compile(r"No test (?:is available in|matches the given testcase filter) .*"), lambda m: 0),
    (re.compile(r"(\d+) (?:pass|fail)"), lambda m: int(m[1])),
)
SKIPPED = re.compile(r"(?:OK|FAILED) \((?:.*, )?skipped=(\d+).*\)")
NO_RUNNER = re.compile(r"(?i)^(?:cat|type|head|tail|less|more|grep|rg|findstr|echo|printf|git|ls|dir|diff)(?:\.exe)?$")  # these show what another program said


# KI-485: other lines only a program writes at the end of a check: an exit code, the verdict line of a DW tool, one test and its time
VERDICTS = (
    re.compile(r"[(（\[]?exit(?:[ _]?code|ed with(?: code)?| status)?\s*[=:]?\s*-?\d+[)）\]]?[.。]?", re.I),
    re.compile(r"(?:[A-Z][A-Z0-9_]{2,}: )?(?:PASS|OK|FAIL|WARN)(?: [\w./\\:-]+)?(?: [\w-]+=\S+)+"),
    re.compile(r"(?:[A-Za-z]+ )?[a-z_]+=\d+(?: [a-z_]+=\d+){2,}"),  # ran=12 discovered=12 failed=0
    re.compile(r"No issues found! \(ran in [\d.]+s\)|\d\d:\d\d \+\d+(?: ~\d+)?(?: -\d+)?: (?:All tests passed!|Some tests failed\.)"),  # flutter
    re.compile(r"(?:PASS|FAIL)\s+\S+\.\w+(?: \([\d.]+ ?m?s\))?"),
    re.compile(r"[✓✔✗✘×√] .+\([\d.]+ ?m?s\)"),
    re.compile(r"\S+\.py(?:::\S+)+ (?:PASSED|FAILED|SKIPPED|ERROR|XFAIL|XPASS)(?:\s+\[\s*\d+%\])?"),
    re.compile(r"\S+\.py [.FEsxX]+(?:\s+\[\s*\d+%\])?"),
    re.compile(r"(?:OK|FAILED)(?: \((?:\w+=\d+(?:, )?)+\))|FAILED \S+::\S+.*"),
    re.compile(r"(?:Found \d+ errors?|\d+ (?:Error|Warning)\(s\)|BUILD (?:SUCCESSFUL|FAILED)|Build succeeded\.?)(?: .*)?"),
)


def result_line(text):
    """The part of a line that has the form a test program or a check prints its result in, or None. Only the form is looked at, so it is the same
    whatever language the words around it are in: a label of a word or two before it and a note in brackets behind it are left off."""
    text = COLOUR.sub("", text).strip()
    if not 0 < len(text) <= 300:
        return None
    words = [m.start() for m in re.finditer(r"\S+", text)][:3]
    for part in dict.fromkeys(x for w in words for x in (text[w:], re.sub(r"\s*[（(][^（）()]*[)）]\s*$", "", text[w:]))):
        if part != text and len(part) < 8 and not VERDICTS[0].fullmatch(part):
            continue  # "3 fail" behind other words is a sentence
        if any(rx.fullmatch(part) for rx in (*(rx for rx, _ in SUMMARIES), *VERDICTS)):
            return part
    return None


class TestCount:
    """Reads the output line by line; .ran is the number of tests, 0 when every summary says none, None when there is no summary."""

    def __init__(self, command):
        self.ran, self.last = None, ""
        self.off = bool(NO_RUNNER.match(pathlib.PurePath(str(command[0]).replace("\\", "/")).name))

    def line(self, raw):
        text = COLOUR.sub("", raw).strip()
        if self.off or not text or len(text) > 300:
            return
        found = next(((m, count) for rx, count in SUMMARIES for m in [rx.fullmatch(text)] if m), None)
        if found:
            self.ran, self.last = (self.ran or 0) + found[1](found[0]), text
        elif self.ran and self.last.startswith("Ran ") and (skipped := SKIPPED.fullmatch(text)):
            self.ran, self.last = max(0, self.ran - int(skipped[1])), f"{self.last}, {text}"


def has_tests(folder):
    """False when the project holds no test file at all, by the names of its files (what git ignores is not looked at); True when that cannot be told."""
    spec = importlib.util.spec_from_file_location("dw_scope_check", pathlib.Path(__file__).with_name("scope_check.py"))
    scope = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(scope)
    def unreadable(error):  # a folder nobody can list: it cannot be told
        raise error

    try:
        try:
            top = subprocess.run(["git", "-C", str(folder), "rev-parse", "--show-toplevel"], capture_output=True)
            names = subprocess.run(["git", "-C", decode(top.stdout).strip(), "ls-files", "-z", "--cached", "--others", "--exclude-standard"], capture_output=True) if top.returncode == 0 else None
        except FileNotFoundError:  # no git on PATH: look at the files themselves, from the folder that holds .git when there is one
            names, here = None, pathlib.Path(folder).resolve()
            folder = next((p for p in (here, *here.parents) if (p / ".git").exists()), here)
        if names is not None and names.returncode == 0:
            files = decode(names.stdout).split("\0")
        else:
            files = []
            for where, inside, found in os.walk(folder, onerror=unreadable):
                inside[:] = [d for d in inside if d != ".git"]
                files += [pathlib.Path(where, name).relative_to(folder).as_posix() for name in found]
                if len(files) > 20_000:
                    return True
    except OSError:
        return True
    return any(scope.TEST_PLACE.search(f) and not scope.NO_CODE.search(f) for f in files)


def execute(command, cwd, tail_lines, timeout, log_path, program=None, log_errors=None, env=None, tests=None):
    """Run a command; returns (exit code, timed out, total lines, last lines). Keeps only the tail in memory.
    program: the file to start instead of looking command[0] up in PATH. log_path: an already opened binary file
    (2.2: cmd_run opens it before the command starts) or a path. log_errors: a list that gets the first write error;
    the output is still read to the end so the command's own exit code is kept. env: the environment (default: this one).
    tests: a TestCount that sees every line."""
    tail, count = collections.deque(maxlen=tail_lines), [0]
    program = program or shutil.which(command[0], path=None) or python_fallback(command[0])
    log = open(log_path, "wb") if isinstance(log_path, (str, os.PathLike)) else log_path
    try:
        proc = subprocess.Popen([program, *command[1:]], cwd=cwd, stdout=subprocess.PIPE, stderr=subprocess.STDOUT,
                                env=env)
    except OSError as error:
        if log:
            log.close()
        return 127, False, 0, [f"could not start: {error}"]

    def failed(error):
        if log_errors is not None and not log_errors:
            log_errors.append(str(error))

    def read():
        nonlocal log
        try:
            for raw in proc.stdout:
                count[0] += 1
                said = decode(raw).rstrip()
                tail.append(said[:MAX_LINE])
                if tests:
                    tests.line(said)
                if log:
                    try:
                        log.write(raw)
                    except OSError as error:  # keep reading: the exit code and the tail still count
                        failed(error)
                        try:
                            log.close()
                        except OSError:
                            pass
                        log = None
        finally:
            if log:
                try:
                    log.close()
                except OSError as error:
                    failed(error)

    reader = threading.Thread(target=read, daemon=True)
    reader.start()
    timed_out = False
    try:
        code = proc.wait(timeout=timeout)
    except subprocess.TimeoutExpired:
        timed_out = True
        proc.kill()
        proc.wait()
        code = 124
    reader.join(5)
    return code, timed_out, count[0], list(tail)


def git_state(cwd):
    """The git metadata of a run: optional. No git program or no worktree gives nulls; the record is still written."""
    def ask(*args):
        try:
            done = subprocess.run(["git", "-C", cwd, *args], capture_output=True)
        except OSError as error:  # no git program on PATH (rules pack unpacked from a ZIP, minimal machine)
            missing.append(str(error))
            return None
        return done.stdout.decode("utf-8", "replace") if done.returncode == 0 else None

    missing = []
    head = ask("rev-parse", "HEAD")
    status = ask("status", "--porcelain") if not missing else None
    if missing:
        print(f"EVIDENCE: git metadata not available (git not found: {missing[0][:120]}); recording the run anyway",
              file=sys.stderr)
    return {"head": head.strip() if head else None, "dirty": bool(status.strip()) if status is not None else None}


REUSE_CHECK = 10  # every tenth time a reusable check runs all the same (provisional: change it when records say so)


def fingerprint(command, cwd, uses=(), env=()):
    """KI-393: the hash of everything a check is known to depend on, or None: not in a git checkout, or something cannot be read."""
    def ask(*args):
        done = subprocess.run(["git", "-C", cwd, "--no-optional-locks", *args], capture_output=True, timeout=120)
        if done.returncode:
            raise OSError(done.stderr.decode("utf-8", "replace")[:200])
        return done.stdout.decode("utf-8", "surrogateescape")
    try:
        top = pathlib.Path(ask("rev-parse", "--show-toplevel").strip())
        changed = [p for args in (("diff", "--name-only", "-z", "HEAD"), ("ls-files", "-z", "--others", "--exclude-standard")) for p in ask("-C", str(top), *args).split("\0") if p]
        files = {f"changed {p}": hash_artifact(top / p)["sha256"] for p in sorted(set(changed))}
        for path in uses:
            files[f"uses {path}"] = hash_artifact(pathlib.Path(cwd, path))["sha256"]
            if files[f"uses {path}"] is None:
                return None
        program = shutil.which(command[0]) or python_fallback(command[0])
        packages = None
        if re.fullmatch(r"(?i)(?:python[\d.]*|py)(?:\.exe)?", pathlib.Path(program).name):
            done = subprocess.run([program, "-c", "import sys,importlib.metadata as m;print(sys.version,sorted({(str(d.metadata['Name']),str(d.version)) for d in m.distributions()}))"],
                                  capture_output=True, timeout=120, cwd=cwd)
            if done.returncode:
                return None
            packages = done.stdout.decode("utf-8", "replace")
        found = pathlib.Path(program).resolve()
        facts = {"head": ask("rev-parse", "HEAD").strip(), "files": files, "command": list(command), "cwd": os.path.relpath(cwd, top), "packages": packages,
                 "program": [found.as_posix(), found.stat().st_size, found.stat().st_mtime_ns], "system": [sys.platform, platform.version(), platform.machine()],
                 "env": {n: hashlib.sha256(os.environ[n].encode("utf-8", "surrogateescape")).hexdigest() if n in os.environ else None for n in sorted(env)}}
    except (OSError, ValueError, subprocess.TimeoutExpired):
        return None
    return hashlib.sha256(json.dumps(facts, sort_keys=True).encode("utf-8")).hexdigest()


def reusable(out_dir, print_, label, binding, artifacts, cwd):
    """(the record to point at or None, why it runs all the same)."""
    same = []
    for path in sorted(pathlib.Path(out_dir).glob("*.json")) if print_ else []:
        try:
            record = json.loads(path.read_text(encoding="utf-8"))
        except (OSError, ValueError):
            continue
        if isinstance(record, dict) and record.get("fingerprint") == print_ and record.get("label") == label:
            same.append((path, record))
    if not same:
        return None, "no record of this content" if print_ else "what it depends on could not all be read"
    if any(r.get("exit_code") != 0 or r.get("timed_out") or r.get("log_error") for _, r in same):
        return None, "it failed once on this content"
    path, record = same[-1]
    if record.get("order") != binding:
        return None, "the record belongs to another order"
    kept = {x.get("path"): x.get("sha256") for x in record.get("artifacts") or []}
    now_ = {x["path"]: x["sha256"] for x in (hash_artifact(pathlib.Path(cwd, p)) for p in artifacts)}
    if kept != now_ or None in now_.values():
        return None, "what it made is not there any more or is not the same"
    try:
        used = sum(json.loads(x).get("fingerprint") == print_ for x in (pathlib.Path(out_dir) / "reused.jsonl").read_text(encoding="utf-8").splitlines() if x.strip())
    except (OSError, ValueError, AttributeError):
        used = 0
    return (None, f"every {REUSE_CHECK}th time it runs") if (used + len(same)) % REUSE_CHECK == 0 else ((path, record), "")


def cmd_run(a):
    command = a.cmd[1:] if a.cmd[:1] == ["--"] else a.cmd
    if not command:
        print("EVIDENCE: NOT_RUN no command after --")
        return 2
    binding = None
    if a.order:  # the same hash a DISPATCH line logs: gate_check.order_hash of the file's bytes (G03b)
        try:
            data = pathlib.Path(a.order).read_bytes()
        except OSError as error:
            print(f"EVIDENCE: NOT_RUN cannot read --order: {error}")
            return 2
        binding, problem = gate_module().order_binding(data, a.order)
        if problem:
            print(f"EVIDENCE: NOT_RUN {problem}")
            return 2
    cwd = str(pathlib.Path(a.cwd).resolve())
    print_ = fingerprint(command, cwd, a.uses, a.uses_env) if a.reuse else None
    if a.reuse:
        found, why = (None, "--fresh") if a.fresh else reusable(a.out_dir, print_, a.label, binding, a.artifact, cwd)
        if found:
            path, record = found
            with open(pathlib.Path(a.out_dir) / "reused.jsonl", "a", encoding="utf-8", newline="\n") as fh:
                fh.write(json.dumps({"at": now(), "label": a.label, "fingerprint": print_, "file": path.name}) + "\n")
            if a.verbose:
                print("\n".join(record.get("output_tail") or []))
            print(f"EVIDENCE: REUSED label={a.label} ran={record.get('finished')} seconds_saved={record.get('seconds')} (same content, did not run again; --fresh runs it) file={path}")
            return 0
        print(f"~ NOTE EVIDENCE runs: {why}")
    log_file, log_errors = None, []
    if a.log:  # 2.2 (F15): a --log that cannot be opened is NOT_RUN before anything runs, never a record with exit 0
        try:  # a missing parent folder is created (v2.1.0 known issue); one that cannot be made is NOT_RUN
            pathlib.Path(a.log).parent.mkdir(parents=True, exist_ok=True)
            log_file = open(a.log, "wb")
        except OSError as error:
            print(f"EVIDENCE: NOT_RUN cannot open --log {a.log}: {error}; nothing ran and no record was written")
            return 2
    started, clock = now(), time.monotonic()
    tests = TestCount(command)
    code, timed_out, lines, tail = execute(command, cwd, a.tail, a.timeout, log_file, log_errors=log_errors, tests=tests)
    artifacts = [hash_artifact(pathlib.Path(cwd, path)) for path in a.artifact]
    missing = sum(1 for item in artifacts if item["sha256"] is None)
    record = {"schema": 1, "label": a.label, "command": command, "cwd": cwd, "started": started, "finished": now(),
              "seconds": round(time.monotonic() - clock, 1), "exit_code": code, "timed_out": timed_out,
              "git": git_state(cwd), "output_lines": lines, "output_tail": tail, "log": a.log, "artifacts": artifacts,
              "order": binding}
    if log_errors:
        record["log_error"] = log_errors[0]
    if tests.ran is not None:
        record["tests_ran"] = tests.ran
    zero = code == 0 and tests.ran == 0
    if zero:
        why = (a.zero_ok or "").strip() or ("" if has_tests(cwd) else "這個專案還沒有任何測試檔")
        if why:
            record["zero_ok"] = why
            print(f"~ NOTE ZERO_TESTS {a.label}: 沒有跑任何測試（{why}）：這一條不是靠測試證明的")
            zero = False
        else:
            print(f"~ WARN ZERO_TESTS {a.label}: 指令說成功，但一個測試都沒跑（{tests.last[:100]}），不算通過。看檔名、篩選條件、資料夾對不對，"
                  "或是不是全部被跳過，改好再跑一次；本來就不該有測試，加 --zero-ok 原因")
    if print_ and not zero and fingerprint(command, cwd, a.uses, a.uses_env) == print_:
        record["fingerprint"] = print_

    out_dir = pathlib.Path(a.out_dir)
    out_dir.mkdir(parents=True, exist_ok=True)
    stem = f"{datetime.datetime.now():%Y%m%dT%H%M%S}-{re.sub(r'[^A-Za-z0-9_.-]', '_', a.label)}"
    for n in range(1000):
        path = out_dir / f"{stem}{f'-{n}' if n else ''}.json"
        try:
            with open(path, "x", encoding="utf-8") as f:
                json.dump(record, f, ensure_ascii=False, indent=1)
            break
        except FileExistsError:
            continue
    if a.verbose:
        print("\n".join(tail))
    bound = f" order={binding['id']}@rev{binding['rev']}" if binding else ""
    bound += f" tests={tests.ran}{' ZERO_TESTS' if zero else ''}" if tests.ran is not None else ""
    broken = f" log=incomplete({log_errors[0][:80]})" if log_errors else ""
    print(f"EVIDENCE: exit={code} lines={lines} artifacts={len(artifacts)} missing={missing}{bound}{broken} file={path}")
    return 3 if code == 0 and missing else 4 if code == 0 and log_errors else 5 if zero else code


def gate_module():
    """gate_check.py next to this file, for the order's hash, DISPATCH lines and CHECKS."""
    spec = importlib.util.spec_from_file_location("gate_check", pathlib.Path(__file__).resolve().parent / "gate_check.py")
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


class Refused(Exception):
    """The trusted rerun cannot start; the message says why. Nothing has run."""


PYTHON_NAMES = {"python", "python3", "python.exe", "python3.exe"}
# git for the trusted rerun: replace objects off, no variables that point git at another repository or index
GIT_ENV = {key: value for key, value in os.environ.items()
           if key not in ("GIT_DIR", "GIT_WORK_TREE", "GIT_INDEX_FILE", "GIT_OBJECT_DIRECTORY",
                          "GIT_ALTERNATE_OBJECT_DIRECTORIES", "GIT_COMMON_DIR", "GIT_REPLACE_REF_BASE")}
GIT_ENV["GIT_NO_REPLACE_OBJECTS"] = "1"


def git_trusted(repo, *args, raw=False):
    try:
        done = subprocess.run(["git", "-c", "core.useReplaceRefs=false", "-C", str(repo), *args], capture_output=True,
                              env=GIT_ENV)
    except OSError as error:  # the trusted rerun needs git: no git program is a refusal (NOT_RUN), never a pass
        raise Refused(f"git not found, the trusted rerun needs it: {error}")
    if done.returncode:
        raise Refused(f"git {' '.join(args)} failed in {repo}: {decode(done.stderr).strip()[:200]}")
    return done.stdout if raw else decode(done.stdout).strip()


def repo_state(repo, commit):
    """What the trusted rerun requires of REPO, as a list of reasons it is not met (empty when it is)."""
    out = []
    head = git_trusted(repo, "rev-parse", "HEAD").lower()
    if head != commit:
        out.append(f"{repo} is at {head[:12]}, not the candidate {commit[:12]}; "
                   f"check it out: git worktree add --detach <dir> {commit}")
    if git_trusted(repo, "for-each-ref", "--format=%(refname)", "refs/replace/"):
        out.append(f"{repo} has refs/replace/ refs, which can show another tree under the candidate's name; "
                   "rerun in a fresh clone without them")
    if git_trusted(repo, "status", "--porcelain", "--untracked-files=all"):
        out.append(f"{repo} has changed or untracked files; rerun in a clean checkout of the candidate")
    flagged = [line[2:] for line in git_trusted(repo, "ls-files", "-v").splitlines() if line[:1] != "H"]
    if flagged:
        out.append(f"{repo} marks {len(flagged)} file(s) assume-unchanged or skip-worktree (first: {flagged[0]}), "
                   "so git status cannot see their changes; clear the flags or rerun in a fresh checkout")
    return out


# 2.2.3 (L-055): an approved check may run git for reading only; these subcommands, none of the options below
READ_ONLY_GIT = ("cat-file", "diff", "log", "ls-files", "rev-parse", "show", "status")
GIT_WRITE_OPTIONS = ("--output", "--ext-diff", "--textconv", "--filters", "--no-index", "--open-files-in-pager")
GIT_SAFE = ["-c", "core.useReplaceRefs=false", "-c", "core.fsmonitor=false", "--no-pager", "--no-optional-locks"]


def is_git(command):
    return pathlib.PurePath(command[0].replace("\\", "/")).name.lower() in ("git", "git.exe")


def read_only_git(command):
    """Refuse a git check that is not read-only (L-055): the subcommand comes first and is in READ_ONLY_GIT, and no
    argument is an option that writes a file or starts a program."""
    sub = command[1] if len(command) > 1 else ""
    if sub.startswith("-"):
        raise Refused(f"the approved check gives git the option {sub!r} before the subcommand; a read-only git check "
                      f"starts with its subcommand ({', '.join(READ_ONLY_GIT)})")
    if sub not in READ_ONLY_GIT:
        raise Refused(f"the approved check runs git {sub or '(no subcommand)'!r}, which is not a read-only git subcommand "
                      f"({', '.join(READ_ONLY_GIT)}); a check must not change the repository")
    bad = [arg for arg in command[2:] if writes(arg.split("=", 1)[0])]
    if bad:
        raise Refused(f"the approved check gives git {sub} the option {bad[0]!r}, which writes a file or runs a program")


def writes(name):
    """True for one of GIT_WRITE_OPTIONS, also cut short (git takes --ext-d for --ext-diff)."""
    return name.startswith("--") and len(name) > 2 and any(option.startswith(name) for option in GIT_WRITE_OPTIONS)


def git_argv(command):
    """The read-only git check as it runs: replace objects, fsmonitor, pager and optional locks off; external diff
    and textconv off for diff / show / log."""
    extra = ["--no-ext-diff", "--no-textconv"] if command[1] in ("diff", "show", "log") else []
    return [command[0], *GIT_SAFE, command[1], *extra, *command[2:]]


def check_program(command):
    """Refuse a program the PATH would choose (R04): it must be absolute, a path inside the candidate or python;
    2.2.3: or git for a read-only subcommand (read_only_git)."""
    first = command[0]
    if is_git(command):
        return read_only_git(command)
    if not (os.path.isabs(first) or "/" in first or "\\" in first or first.lower() in PYTHON_NAMES):
        raise Refused(f"the approved check starts {first!r}, a bare name the PATH would resolve to some program; write "
                      "an absolute path, a path inside the candidate such as ./tools/check, or python")


def program_in(command, root):
    """The file the trusted rerun starts for command[0], inside the materialized folder when it is a relative path."""
    first = command[0]
    if is_git(command):
        found = first if os.path.isabs(first) else shutil.which(first)
        if not found:
            raise Refused(f"git not found, the read-only git check needs it: {first}")
        return found
    if os.path.isabs(first):
        return first
    if first.lower() in PYTHON_NAMES:
        return sys.executable
    path = pathlib.Path(os.path.realpath(root / first))
    if root not in path.parents or not path.is_file():
        raise Refused(f"the approved check starts {first!r}, which is not a file inside the candidate")
    return str(path)


def safe_part(part):
    if part in ("", ".", "..") or part.lower() == ".git":
        return False
    return os.name != "nt" or not (set(part) & set('\\:*?"<>|') or part != part.rstrip(" ."))


def materialize(repo, commit, dest):
    """Write the commit's tree from git's objects into dest, checking each blob's hash; returns the file count.
    2.2 (F10): a symbolic link (mode 120000) or a submodule (160000) cannot be rebuilt as the candidate has it, so the
    rerun is refused (NOT_RUN) instead of writing a file holding the link's target or an empty folder."""
    algorithm = "sha1"
    try:
        algorithm = git_trusted(repo, "rev-parse", "--show-object-format") or "sha1"
    except Refused:
        pass
    entries = []
    for raw in git_trusted(repo, "ls-tree", "-r", "-z", "--full-tree", commit, raw=True).split(b"\0"):
        if not raw:
            continue
        meta, _, name = raw.partition(b"\t")
        mode, kind, sha = meta.decode("ascii").split()
        try:
            path = name.decode("utf-8")
        except UnicodeDecodeError:
            raise Refused(f"the candidate has a path that is not UTF-8: {name[:80]!r}")
        if not all(safe_part(part) for part in path.split("/")):
            raise Refused(f"the candidate has a path that cannot be written safely here: {path}")
        entries.append((mode, kind, sha, path))
    odd = [(mode, path) for mode, kind, _, path in entries if mode == "120000" or kind == "commit"]
    if odd:
        mode, path = odd[0]
        what = "a symbolic link" if mode == "120000" else "a submodule"
        raise Refused(f"unsupported tree mode {mode} ({what}) at {path}" + (f" (+{len(odd) - 1} more)" if len(odd) > 1 else "")
                      + ": the rerun cannot rebuild it as the candidate has it, so a check could test another tree; "
                      "verify this AC another way or take the link out of the candidate")
    blobs = [entry for entry in entries if entry[1] == "blob"]
    try:
        proc = subprocess.Popen(["git", "-c", "core.useReplaceRefs=false", "-C", str(repo), "cat-file", "--batch"],
                                stdin=subprocess.PIPE, stdout=subprocess.PIPE, stderr=subprocess.DEVNULL, env=GIT_ENV)
    except OSError as error:
        raise Refused(f"git not found, the trusted rerun needs it: {error}")

    def feed():
        try:
            proc.stdin.write("".join(f"{sha}\n" for _, _, sha, _ in blobs).encode("ascii"))
        finally:
            proc.stdin.close()

    writer = threading.Thread(target=feed, daemon=True)
    writer.start()
    try:
        for mode, _, sha, path in blobs:
            header = proc.stdout.readline().decode("ascii", "replace").split()
            if len(header) != 3 or header[0] != sha or header[1] != "blob":
                raise Refused(f"git cat-file could not read {path} ({sha[:12]}): {' '.join(header)}")
            size = int(header[2])
            data = proc.stdout.read(size)
            proc.stdout.read(1)
            if len(data) != size or hashlib.new(algorithm, b"blob %d\0" % size + data).hexdigest() != sha:
                raise Refused(f"the object for {path} does not hash to {sha[:12]}")
            target = dest / path
            target.parent.mkdir(parents=True, exist_ok=True)
            target.write_bytes(data)
            if mode == "100755" and os.name != "nt":
                target.chmod(0o755)
    finally:
        proc.stdout.close()
        proc.wait()
        writer.join(5)
    return len(blobs)


def approved_check(a, record):
    """(AC, command, folder to run in) for a trusted rerun, after checking the order against its DISPATCH line and the
    repo against the candidate. Raises Refused."""
    gate = gate_module()
    try:
        data = pathlib.Path(a.order).read_bytes()
        log = pathlib.Path(a.dispatch_log).read_text(encoding="utf-8-sig")
    except OSError as error:
        raise Refused(f"cannot read: {error}")
    text, now = data.decode("utf-8-sig", errors="replace"), gate.order_hash(data)
    (ids, identity), dispatch = gate.order_identity(text, a.order), gate.dispatch_records(log)
    if identity:
        raise Refused(identity)
    hit = gate.dispatch_for(dispatch, ids)
    if hit is None:
        raise Refused(f"no DISPATCH line for {' / '.join(ids)} in {a.dispatch_log}")
    rev, sha = hit[1]
    if rev != gate.order_revision(text):
        raise Refused(f"the latest DISPATCH line logs rev={rev}, the order is at REVISION {gate.order_revision(text)}")
    if sha != now:
        raise Refused(f"the order's hash now ({now[:12]}) is not the one logged at dispatch ({sha[:12]}); "
                      "its CHECKS may have changed after dispatch")
    problems = []
    checks = gate.order_checks(text, problems)
    if problems:
        raise Refused("; ".join(problems))
    if not checks:
        raise Refused(f"{a.order} has no `CHECKS:` list; the Director approves a check per AUTO AC there")
    names = [part for part in re.split(r"[\s,;/+]+", str(record.get("label", ""))) if part in checks]
    if not names:
        raise Refused(f"the record's label {record.get('label')!r} names no AC with an approved check in {a.order}")
    if len({json.dumps(checks[name]) for name in names}) > 1:
        raise Refused(f"the record's label names {', '.join(names)}, whose approved checks differ; record once per AC")

    approved = checks[names[0]]
    check_program(approved)
    wanted = git_trusted(a.repo, "rev-parse", "--verify", f"{a.candidate}^{{commit}}").lower()
    problems = repo_state(a.repo, wanted)
    if problems:
        raise Refused(problems[0])
    # the same identity gate_check --match hands check_binding, so both tools judge a record's `order` alike (G03b)
    binding = {"ids": ids, "rev": int(gate.order_revision(text)), "sha": now, "path": a.order,
               "equivalent": gate.equivalent_records(log),
               "strict": gate.RUNTIME.order_level(text, a.order)[0] == "Strict"}
    if a.brief or a.order_history:  # v2.1.0 known issue: the brief comparison gate_check --match makes, same functions
        brief_lines = []
        try:
            brief = gate.load_brief(a.brief, log, a.dispatch_log, brief_lines) if a.brief else None
        except OSError as error:
            raise Refused(f"cannot read --brief: {error}")
        binding.update(brief=brief, history=a.order_history, pinned=gate.order_brief(text)[1], text=text,
                       brief_lines=([brief["problem"]] if brief and brief["problem"] else []) + brief_lines)
    return names[0], approved, wanted, git_trusted(a.repo, "rev-parse", f"{wanted}^{{tree}}"), binding


def cmd_verify(a):
    try:
        record = json.loads(pathlib.Path(a.record).read_text(encoding="utf-8-sig"))
    except (OSError, ValueError) as error:
        print(f"EVIDENCE_VERIFY: NOT_RUN {error}")
        return 2
    trusted = (a.order, a.dispatch_log, a.repo, a.candidate)
    if a.rerun and not all(trusted):
        absent = [flag for flag, value in zip(("--order", "--dispatch-log", "--repo", "--candidate"), trusted) if not value]
        print(f"EVIDENCE_VERIFY: NOT_RUN --rerun runs the order's approved check and needs {' '.join(absent)}: "
              "verify RECORD --rerun --order ORDER --dispatch-log LOG --repo REPO --candidate SHA "
              "(--rerun-recorded runs the command written in the record instead, and never reports test=passed)")
        return 2
    bad = record_problems(record)
    if bad:
        for line in bad:
            print(f"  - {line}")
        print(f"EVIDENCE_VERIFY: NOT_RUN not an evidence record ({len(bad)} problem{'s' if len(bad) > 1 else ''})")
        return 2
    if "schema" not in record:
        print("  ~ legacy record without `schema`: only command, exit_code and artifacts checked")
    artifacts, command, cwd, expected = record["artifacts"], record["command"], record.get("cwd", "."), record["exit_code"]
    lines, extra = [], ""
    test = "not-rerun" if expected == 0 else f"failed(recorded exit {expected})"
    if a.rerun:
        root = None
        try:
            ac, approved, candidate, tree, binding = approved_check(a, record)
            root = pathlib.Path(tempfile.mkdtemp(prefix="dw-rerun-")).resolve()
            count = materialize(a.repo, candidate, root)
            program = program_in(approved, root)
        except Refused as why:
            if root:
                shutil.rmtree(root, ignore_errors=True)
            print(f"EVIDENCE_VERIFY: NOT_RUN {why}")
            return 2
        try:
            return finish_rerun(a, record, ac, approved, candidate, tree, root, count, program, binding)
        finally:
            shutil.rmtree(root, ignore_errors=True)
    elif a.rerun_recorded:
        print(f"rerun the recorded command in {cwd}: {command}")
        code = execute(command, cwd, 1, a.timeout, None)[0]
        if code != expected:
            lines.append(f"exit code {expected} -> {code}")
        test = "recorded-command-passed" if code == 0 else f"failed(rerun exit {code})"
        extra = " source=record"
    return report(a, artifacts, lines, test, extra)


def newer_at_remote(gate, repo, candidate):
    """Has the remote more on the candidate's branch than what is under review? One line for a branch that is there (gate_check.py asks the remote as it does
    for the BASE_REF of an order), and what could not be asked; nothing where there is no remote. Never a stop: the review of this commit is still true."""
    out, fetched = [], {}
    remotes = git_trusted(repo, "remote").split()
    if not remotes:
        return []
    for row in git_trusted(repo, "for-each-ref", "--points-at", candidate, "--format=%(refname:short) %(upstream:short)", "refs/heads").splitlines()[:3]:
        name, _, follows = row.partition(" ")
        name, notes = follows or f"{'origin' if 'origin' in remotes else remotes[0]}/{name}", []
        gate.base_ref_problems(f"BASE_REF = {name} @ {candidate}", repo, dict(gate.BASE_DEFAULTS), notes, fetched)
        said = " ".join(notes)
        behind = re.search(r"is (\d+) commit\(s\) behind (\S+)", said)
        out.append(f"WARN CANDIDATE_BEHIND {behind[2]} 比這個候選多 {behind[1]} 個提交：先看多了什麼，再決定審哪一版" if behind else
                   f"{name} 沒查到：{said.partition('not compared with the remote: ')[2][:200]}" if "not compared" in said else f"{name} 沒有更新的版本（剛問過遠端）")
    return out or [f"遠端有沒有更新的版本沒查：這裡沒有分支停在 {candidate[:12]}"]


def finish_rerun(a, record, ac, approved, candidate, tree, root, count, program, binding):
    """Run the approved check in the materialized folder root, then read REPO again and hash the artifacts in root.
    binding: the order's identity; the record's `order` field is judged by gate_check.check_binding."""
    lines, expected, command = [], record["exit_code"], record["command"]
    notes = []
    gate = gate_module()
    gate.check_binding(ac, pathlib.Path(a.record).name, record, binding, lines, notes, binding["strict"])
    state = brief_state(gate, ac, binding, notes)
    for note in notes:
        print(f"  ~ {note}")
    recorded = ((record.get("git") or {}).get("head") or "").lower()
    if recorded != candidate:
        lines.append(f"recorded at HEAD {recorded[:12] or 'none'}, the candidate is {candidate[:12]}")
    if command != approved:
        lines.append(f"record command differs from the approved check: {json.dumps(command, ensure_ascii=False)} "
                     f"!= {json.dumps(approved, ensure_ascii=False)}")
    if is_git(approved):
        try:
            top = git_trusted(a.repo, "rev-parse", "--show-toplevel")
        except Refused as why:
            print(f"EVIDENCE_VERIFY: NOT_RUN {why}")
            return 2
        print(f"rerun {ac} as a read-only git check in {top} at {candidate[:12]} (it needs the history; the repo is "
              f"read again afterwards): {approved}")
        tests = TestCount(approved)
        code = execute(git_argv(approved), top, 1, a.timeout, None, program,
                       env={**GIT_ENV, "GIT_NO_LAZY_FETCH": "1", "GIT_TERMINAL_PROMPT": "0"})[0]
    else:
        print(f"rerun {ac} in a new folder holding the {count} committed files of {candidate[:12]} (not {a.repo}): "
              f"{approved}")
        tests, clock = TestCount(approved), time.monotonic()
        code = execute(approved, str(root), 1, a.timeout, None, program, tests=tests)[0]
        took = time.monotonic() - clock
    empty = code == 0 and tests.ran == 0 and not str(record.get("zero_ok") or "").strip() and has_tests(root)
    if empty:
        lines.append(f"一個測試都沒跑（{tests.last[:100]}），不算通過：核准的檢查要改成真的跑得到測試")
    if a.break_at is not None and code == expected == 0 and not empty:
        break_one(a, ac, approved, candidate, binding, took)
    elif a.break_at is None and binding["strict"] and not is_git(approved) and code == expected == 0 and tests.ran:
        print(f"  ~ NOTE BREAK 選用：{ac} 要是這張單最重要的一條，加 --break 再跑一次，在複本故意弄壞一處，看它會不會紅")
    if code != expected:
        lines.append(f"exit code {expected} -> {code}")
    try:
        after = repo_state(a.repo, candidate)
        if not after and git_trusted(a.repo, "rev-parse", f"{candidate}^{{tree}}") != tree:
            after = [f"the candidate's tree is no longer {tree[:12]}"]
    except Refused as why:
        after = [str(why)]
    lines += [f"the repo changed while the check ran: {why}" for why in after]
    test = "failed(ran 0 tests)" if empty else "passed" if code == 0 else f"failed(rerun exit {code})"
    result = report(a, record["artifacts"], lines, test, f" check={ac} source=order candidate={candidate[:12]}",
                    root, pathlib.Path(record.get("cwd") or "."))
    for line in newer_at_remote(gate, a.repo, candidate):
        print(f"  ~ {line}")
    if result == 0:  # 2.2 (F08): the whole line the Director logs, so trace_report can show 總監重跑過
        key = gate.order_key(binding["ids"]) or "<WO-ID>"
        print(f"LOG_LINE: EVIDENCE_RERUN {key} {ac} candidate={candidate} result=ok record={pathlib.Path(a.record).name}"
              + (f" brief={state}" if state else ""))
    return result


# KI-477: one thing broken on purpose. The idea (on this machine only, for the case that matters most) is of Spec Kitty,
# docs/adr/3.x/2026-04-20-1-mutation-testing-as-local-only-quality-gate.md (MIT, Copyright GitHub, Inc.; Copyright (c) 2026 Open Kitty Community).
BREAKS = [(re.compile(a), b) for a, b in ((r" == ", " != "), (r" != ", " == "), (r" === ", " !== "), (r" !== ", " === "), (r" <= ", " > "), (r" >= ", " < "), (r" < ", " >= "), (r" > ", " <= "),
          (r"\bTrue\b", "False"), (r"\bFalse\b", "True"), (r"\btrue\b", "false"), (r"\bfalse\b", "true"), (r" and ", " or "), (r" or ", " and "), (r" && ", " || "), (r" \|\| ", " && "),
          (r" \+ ", " - "), (r" - ", " + "), (r" \* ", " + "), (r"(?<![\w.])(\d+)(?![\w.])", lambda m: str(int(m[1]) + 1)), (r"\breturn (?!None\b)[\w.\[\]]+$", "return None"))]
CODE_FILES = (".py", ".js", ".mjs", ".cjs", ".ts", ".tsx", ".jsx", ".cs", ".java", ".kt", ".go", ".rs", ".rb", ".php", ".swift", ".c", ".cc", ".cpp", ".h", ".lua", ".gd")


def broken_line(line, path):
    """The line with one thing in it turned round, or None: a comment, an import, a text only, or nothing to turn."""
    if re.match(r"\s*(?:#|//|/?\*|import\b|from\b|using\b|[\"']{3})|\s*$", line):
        return None
    texts = [m.span() for m in re.finditer(r"\"(?:\\.|[^\"\\])*\"|'(?:\\.|[^'\\])*'|(?:#|//).*$", line)]
    for rx, new in BREAKS:
        if rx.pattern.startswith(r"\breturn") and not path.endswith(".py"):
            continue
        for m in rx.finditer(line):
            if not any(a <= m.start() < b for a, b in texts):
                return line[:m.start()] + (new(m) if callable(new) else new) + line[m.end():]
    return None


def places_to_break(a, candidate, text, path, most=3):
    """[(file, line number, the line, the broken line)]: lines this order changed, from different files first; or the one line that was named."""
    spec = importlib.util.spec_from_file_location("dw_scope_check", pathlib.Path(__file__).with_name("scope_check.py"))
    scope = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(scope)
    root, since, commit, paths = scope.order_files(a.repo, text, path, candidate)
    read = lambda p: (scope.read_at(root, commit, p) or b"").decode("utf-8", "replace").replace("\r\n", "\n").split("\n")  # noqa: E731
    named = re.fullmatch(r"(.+):(\d+)", a.break_at or "")
    if a.break_at:
        lines = read(named[1].replace("\\", "/")) if named else []
        if not named or not 0 < int(named[2]) <= len(lines):
            raise RuntimeError(f"--break {a.break_at}：要寫成 檔案:行號，而且那一版裡要有")
        number = int(named[2])
        new = broken_line(lines[number - 1], named[1])
        return [(named[1].replace("\\", "/"), number, lines[number - 1], new)] if new else []
    rows = []
    for p in sorted(paths):
        if not p.lower().endswith(CODE_FILES) or scope.TEST_PLACE.search(p) or scope.NO_CODE.search(p):
            continue
        came, lines, here = {x for _, new in scope.hunks_of(root, since, commit).get(p, []) for x in new}, read(p), []
        for n, line in enumerate(lines, 1):
            new = broken_line(line, p) if line in came else None
            if new and p.endswith(".py"):
                try:
                    compile("\n".join([*lines[:n - 1], new, *lines[n:]]), p, "exec", dont_inherit=True)
                except (SyntaxError, ValueError):
                    new = None
            if new:
                here.append((p, n, line, new))
        rows.append(here[:1] + here[len(here) // 2:len(here) // 2 + 1] + here[-1:])
    return list(dict.fromkeys(row[n] for n in range(3) for row in rows if n < len(row)))[:most]


def break_one(a, ac, approved, candidate, binding, took):
    """Say whether the approved check notices a line broken on purpose. Each try in a new copy of the candidate; REPO is only read."""
    if not binding["strict"] or is_git(approved):
        return print(f"  ~ NOTE BREAK 沒做：{'這張單不是 Strict' if not binding['strict'] else '這個檢查只讀 git'}")
    passed = []
    try:
        for path, number, line, new in places_to_break(a, candidate, pathlib.Path(a.order).read_text(encoding="utf-8-sig"), a.order):
            copy = pathlib.Path(tempfile.mkdtemp(prefix="dw-break-")).resolve()
            try:
                materialize(a.repo, candidate, copy)
                rows = (copy / path).read_bytes().split(b"\n")
                rows[number - 1] = new.encode("utf-8") + (b"\r" if rows[number - 1].endswith(b"\r") else b"")
                (copy / path).write_bytes(b"\n".join(rows))
                code = execute(approved, str(copy), 1, max(60, took * 5), None, program_in(approved, copy))[0]
            finally:
                shutil.rmtree(copy, ignore_errors=True)
            what = f"{path}:{number} `{line.strip()[:50]}` → `{new.strip()[:50]}`"
            if code:
                return print(f"  BREAK: seen {ac} 弄壞 {what}，檢查紅了（結束碼 {code}）" + (f"；前面 {len(passed)} 處沒紅：{'；'.join(passed)}" if passed else ""))
            passed.append(what)
    except (OSError, RuntimeError, Refused) as error:
        return print(f"  ~ NOT_CHECKED BREAK {ac}: {str(error)[:200]}")
    if not passed:
        return print(f"  ~ NOT_CHECKED BREAK {ac}: 這張單改的程式裡沒找到可以弄壞的地方；要指定就寫 --break 檔案:行號")
    print(f"  ~ WARN CHECK_PROVES_NOTHING {ac}: 故意弄壞 {len(passed)} 處，檢查還是過：{'；'.join(passed)}。它可能沒有看這次改的功能：改檢查，"
          "或用 --break 檔案:行號 指定真正重要的那一行再試（只提醒）")


def brief_state(gate, ac, binding, notes):
    """None without --brief / --order-history; else ok, stale or unconfirmed for this AC (F08 綁鎖定依據): the order's
    pins against the brief (gate_check.brief_notes) and, for a record carried by EVIDENCE_EQUIVALENT, the old order's
    pins (gate_check.carried_notes, run by check_binding). Shadow: the exit code does not change. ok needs --brief:
    with --order-history alone there is no brief to compare against, so it is unconfirmed (總監 W4 review)."""
    if "pinned" not in binding:
        return None
    mine = []
    if binding.get("brief"):
        gate.brief_notes(binding["text"], binding["path"], binding["brief"], mine)
    notes += binding["brief_lines"] + mine
    hits = [n for n in notes if n.startswith(("BRIEF_STALE", "BRIEF_UNCONFIRMED"))
            and (re.search(rf"(?<![\w-]){ac}(?![\w-])", n.split(":")[0]) or "WHOLE_ORDER" in n.split(":")[0]
                 or "AC-" not in n.split(":")[0])]
    if any(n.startswith("BRIEF_STALE") for n in hits):
        return "stale"
    if hits or not binding.get("brief") or not binding["brief"].get("trusted"):
        return "unconfirmed"
    return "ok"


def report(a, artifacts, lines, test, extra, root=None, base=None):
    """Hash the artifacts again (in root, at their path relative to base, after a trusted rerun) and print the result."""
    changed = missing = 0
    for item in artifacts:
        if item["sha256"] is None:
            missing += 1
            lines.append(f"artifact missing when recorded: {item['path']}")
            continue
        path = pathlib.Path(item["path"])
        if root is not None:
            try:
                path = pathlib.Path(os.path.realpath(root / (path.relative_to(base) if path.is_absolute() else path)))
            except ValueError:
                path = None
            if path is None or (path != root and root not in path.parents):
                changed += 1
                lines.append(f"artifact outside the record's cwd, so the rerun cannot make it: {item['path']}")
                continue
        now_hash = hash_artifact(path)["sha256"]
        where = f" (in the rerun folder: {path.relative_to(root).as_posix()})" if root is not None else ""
        if now_hash is None:
            missing += 1
            lines.append(f"artifact gone: {item['path']}{where}")
        elif now_hash != item["sha256"]:
            changed += 1
            lines.append(f"artifact changed: {item['path']}{where}")
    for line in lines:
        print(f"  - {line}")
    ok = not lines and not test.startswith("failed")
    print(f"EVIDENCE_VERIFY: {'OK' if ok else 'MISMATCH'} integrity={'changed' if changed else 'same'} test={test} "
          f"artifacts={len(artifacts)} missing={missing} rerun={'yes' if a.rerun or a.rerun_recorded else 'no'}{extra}")
    return 0 if ok else 1


def main():
    gate_module().load_common().use_work_temp()
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    sub = ap.add_subparsers(dest="action", required=True)
    run = sub.add_parser("run", help="run a command and write a record")
    run.add_argument("--out-dir", required=True, help="folder for the records (outside the repo)")
    run.add_argument("--label", required=True, help="what this verifies, for example AC-1")
    run.add_argument("--order", help="the work order this answers; its ID, REVISION and hash go into the record "
                                     "(required from the next MAJOR version)")
    run.add_argument("--artifact", action="append", default=[], help="file or folder to hash; repeatable")
    run.add_argument("--cwd", default=".", help="folder to run in (default: current folder)")
    run.add_argument("--tail", type=int, default=40, help="last output lines to keep (default 40)")
    run.add_argument("--timeout", type=float, help="seconds before the command is killed")
    run.add_argument("--log", help="also write the full output to this file")
    run.add_argument("--reuse", action="store_true", help="6.0.0: point at the passed record of the same content instead of running again")
    run.add_argument("--uses", action="append", default=[], metavar="FILE", help="with --reuse: a file or folder it depends on that git does not see; repeatable")
    run.add_argument("--uses-env", action="append", default=[], metavar="NAME", help="with --reuse: an environment variable it depends on; repeatable")
    run.add_argument("--fresh", action="store_true", help="with --reuse: run it all the same")
    run.add_argument("--zero-ok", metavar="WHY", help="6.0.0: no test is what you expect here, and why")
    run.add_argument("--verbose", action="store_true", help="also print the kept lines")
    run.add_argument("cmd", nargs=argparse.REMAINDER, help="-- command and arguments")
    verify = sub.add_parser("verify", help="compare artifacts with a record")
    verify.add_argument("record")
    how = verify.add_mutually_exclusive_group()
    how.add_argument("--rerun", action="store_true", help="run the order's approved check first; needs the four flags below")
    how.add_argument("--rerun-recorded", action="store_true", help="run the command written in the record (never test=passed)")
    verify.add_argument("--order", help="with --rerun: the work order whose CHECKS hold the approved command")
    verify.add_argument("--dispatch-log", help="with --rerun: the log with the order's DISPATCH line")
    verify.add_argument("--repo", help="with --rerun: a clean checkout of the candidate; the check runs in a copy of its tree")
    verify.add_argument("--candidate", help="with --rerun: the commit under review, 40 hex digits (git rev-parse <branch>)")
    verify.add_argument("--brief", help="with --rerun: the brief; the order's pins (and a carried record's old order) "
                        "are compared as gate_check --match does, and LOG_LINE ends brief=ok|stale|unconfirmed")
    verify.add_argument("--order-history", help="with --rerun: old orders, found by hash, for a record carried over by "
                        "EVIDENCE_EQUIVALENT")
    verify.add_argument("--break", dest="break_at", nargs="?", const="", metavar="FILE:LINE", help="6.0.0, with --rerun and a Strict order: break one changed line "
                        "in a copy; the check must then fail")
    verify.add_argument("--timeout", type=float, help="seconds before the rerun is killed")
    a = ap.parse_args()
    if a.action == "verify" and not a.rerun and any((a.order, a.dispatch_log, a.repo, a.candidate)):
        ap.error("--order, --dispatch-log, --repo and --candidate work with --rerun")
    if a.action == "verify" and a.break_at is not None and not a.rerun:
        ap.error("--break works with --rerun")
    if a.action == "verify" and a.candidate and not re.fullmatch(r"[0-9a-fA-F]{40}", a.candidate):
        ap.error(f"--candidate takes the full commit, 40 hex digits (git rev-parse <branch>), got: {a.candidate}")
    sys.stdout.reconfigure(encoding="utf-8")
    return cmd_run(a) if a.action == "run" else cmd_verify(a)


if __name__ == "__main__":
    try:
        sys.exit(main())
    except UnicodeDecodeError as error:  # 2.2: one line and NOT_RUN (exit 2), never a traceback
        print(f"EVIDENCE: NOT_RUN {gate_module().not_utf8(error)}")
        sys.exit(2)

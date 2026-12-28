"""6.0.0 KI-471, KI-472, KI-480: fast tests without losing one - what a push runs in the cloud, where a merged check went, and heavy
commands that start when the computer has room."""

import contextlib

B20_SUITE = '''import pathlib
HERE = pathlib.Path(__file__).parent


def check(name, fine):
    print(name, fine)


def guarded(test):
    test()


def test_zz_alpha():
    check("alpha", (HERE / "alpha.txt").read_text() == "a")


def test_zz_beta():
    check("beta", (HERE / "beta.txt").read_text() == "b")


def test_zz_red():
    check("red", True)


def main():
        guarded(test_zz_alpha)
        guarded(test_zz_beta)
        guarded(test_zz_red)
'''
B20_LOOKS = {"test_zz_alpha": ["tools/alpha.txt"], "test_zz_beta": ["tools/", "tools/beta.txt"]}


def b20_git(folder, *args):
    subprocess.run(["git", "-C", str(folder), "-c", "user.name=t", "-c", "user.email=t@example.com", "-c", "core.autocrlf=false", *args], check=True, capture_output=True, stdin=subprocess.DEVNULL)
    return subprocess.run(["git", "-C", str(folder), "rev-parse", "HEAD"], capture_output=True, text=True).stdout.strip()


def b20_suite_repo(folder, more=()):
    f502_write(folder, {"tools/selftest.py": B20_SUITE, "tools/alpha.txt": "a", "tools/beta.txt": "b", "README.md": "x\n", **dict(more)})
    for args in (["init", "-q"], ["add", "-A"]):
        subprocess.run(["git", "-C", str(folder), *args], check=True, capture_output=True)
    return b20_git(folder, "commit", "-qm", "first")


def b20_cloud(runs, jobs=b'{"jobs": [{"name": "plan"}]}'):
    """An answer to every question of cloud_plan: runs = {repo: [(id, sha, conclusion or None, {group: state}, planned)]}."""
    import zipfile

    def api(path):
        repo = path.split("/")[2]
        rows = runs.get(repo, [])
        if path.split("?")[0].endswith("/runs"):
            return json.dumps({"workflow_runs": [{"id": n, "head_sha": sha, "status": "completed" if end else "in_progress", "conclusion": end,
                                                  "head_commit": {"tree_id": runs.get("whole") if "/selftest.yml/" in path else ""}} for n, sha, end, *_ in rows]}).encode()
        n = int(re.search(r"/runs/(\d+)/", path).group(1))
        if path.endswith("/jobs"):
            return jobs
        states, planned = next(row[3:] for row in rows if row[0] == n)
        out, stamp = io.BytesIO(), "2026-12-26T04:00:00.1234567Z "
        with zipfile.ZipFile(out, "w") as pack:
            pack.writestr("0_plan.txt", stamp + ("CLOUD_PLAN windows groups=3" if planned else "something else") + "\r\n")
            for name, where in (("1_windows.txt", "win32 python=3.12.10"), ("2_linux.txt", "linux python=3.9.25")):
                lines = [f"RUN_ON {where} jobs=4 groups=3"] + [f"[{k}/3] {state} {group} 1/1 0s" for k, (group, state) in enumerate(states.items(), 1)]
                lines += [f"LOOKS {group} {json.dumps(paths)}" for group, paths in B20_LOOKS.items()] if "linux" in where else []
                pack.writestr(name, "".join(stamp + line + "\r\n" for line in lines))
            pack.writestr("windows/1_step.txt", "[1/1] ok test_zz_red 1/1 0s\n")
        return out.getvalue()
    return api


def b20_plan(root, runs, repo="me/DIRECTOR-WORK", sleep=None):
    """({system: groups without test_zz_}, what it said)"""
    said = io.StringIO()
    with contextlib.redirect_stdout(said):
        need = cloud_plan(root, b20_cloud(runs), {"GITHUB_REPOSITORY": repo, "GITHUB_REF_NAME": "try/x", "GITHUB_RUN_ID": "99"}, sleep or (lambda s: None))
    return need and {leg: sorted(name[8:] for name in names) for leg, names in need.items()}, said.getvalue()


def test_b20_speed_what_a_push_runs(tmp):
    """KI-471: a push leaves out only what a run has shown to be green on the same files."""
    base = tmp / "base"
    sha = b20_suite_repo(base)
    every, states = ["alpha", "beta", "red"], {"test_zz_alpha": "ok", "test_zz_beta": "ok", "test_zz_red": "FAIL"}
    seen = {"DIRECTOR-WORK": [(1, sha, "failure", states, True)]}
    need, said = b20_plan(base, {})
    check("b20 471 no earlier run: every group", need == {"windows": every, "linux": every} and "every group runs" in said, (need, said))
    (base / "tools" / "selftest.py").write_bytes((B20_SUITE.replace('check("red", True)', 'check("red", 1 == 1)')).encode("utf-8"))
    b20_git(base, "commit", "-qam", "a test")
    need, said = b20_plan(base, seen)
    check("b20 471 only tests changed: only what did not pass", need == {"windows": ["red"], "linux": ["red"]} and "not run here: 2" in said and "NOT_RELEASE_EVIDENCE" in said, (need, said))
    tree, ends = git_lines(base, "rev-parse", "HEAD^{tree}")[0].strip(), {}
    for end in ("success", None, "failure"):
        ends[end] = b20_plan(base, {"DIRECTOR-WORK": [(1, sha, end, states, True)], "whole": tree})
    check("b20 471 a candidate branch tests these very files: not a second time", all(ends[end][0] == {"windows": [], "linux": []} and "tests all of these very files" in ends[end][1] for end in ("success", None)), ends)
    check("b20 471 that run was red: they run here", ends["failure"][0]["windows"] == ["red"], ends)
    need, said = b20_plan(base, {"DIRECTOR-WORK": [(1, sha, "failure", states, False)]})
    check("b20 471 a run of single commands shows nothing", need["linux"] == every, (need, said))
    (base / "tools" / "selftest.py").write_bytes((B20_SUITE.replace('== "a"', '!= "z"')).encode("utf-8"))
    b20_git(base, "commit", "-qam", "another test")
    check("b20 471 a changed test runs, and what did not pass", b20_plan(base, seen)[0]["windows"] == ["alpha", "red"], b20_plan(base, seen))
    (base / "tools" / "selftest.py").write_bytes((B20_SUITE.replace("    test()\n", "    test() if test else 0\n")).encode("utf-8"))
    b20_git(base, "commit", "-qam", "the runner")
    check("b20 471 another runner: every group", b20_plan(base, seen)[0]["linux"] == every, b20_plan(base, seen))
    (base / "tools" / "selftest.py").write_bytes((B20_SUITE).encode("utf-8"))
    (base / "README.md").write_text("y\n", encoding="utf-8")
    b20_git(base, "commit", "-qam", "no test")
    need, said = b20_plan(base, seen)
    check("b20 471 the base after any other change: every group", need["linux"] == every and "more than test files" in said, (need, said))


def test_b20_speed_a_variant_runs_what_differs(tmp):
    """KI-471: the base is green with the same files: a variant runs who looks at a file of the platform. The base is red: nothing. What the
    base never saw runs. One broken file brings back who looks at it."""
    copy = tmp / "copy"
    sha = b20_suite_repo(copy, {"adapters/x/BASE_SYNC.json": '{"overrides": {"README.md": "why"}}', "adapters/x/a.py": "1\n"})
    every, green = ["alpha", "beta", "red"], {f"test_zz_{name}": "ok" for name in ("alpha", "beta", "red")}
    looks = {**B20_LOOKS, "test_zz_red": ["adapters", "tools/gone.txt"]}
    seen = lambda end, at=sha: {"DIRECTOR-WORK": [(1, at, end, green, True)]}  # noqa: E731

    def plan(runs, **more):
        kept = dict(B20_LOOKS)
        B20_LOOKS.update(looks)
        try:
            return b20_plan(copy, runs, "me/x-DIRECTOR-WORKER", **more)
        finally:
            B20_LOOKS.clear()
            B20_LOOKS.update(kept)
    (copy / "adapters" / "x" / "a.py").write_text("2\n", encoding="utf-8")
    (copy / "README.md").write_text("mine\n", encoding="utf-8")
    here = b20_git(copy, "commit", "-qam", "files of the platform")
    need, said = plan(seen("success"))
    check("b20 471 the base is green with the same files: only who looks at a file of the platform", need == {"windows": ["red"], "linux": ["red"]} and "green in the base" in said, (need, said))
    looks["test_zz_beta"] = ["README.md"]
    check("b20 471 a file the variant has its own copy of is one of the platform", plan(seen("success"))[0]["windows"] == ["beta", "red"], plan(seen("success")))
    looks["test_zz_beta"] = B20_LOOKS["test_zz_beta"]
    gone = looks.pop("test_zz_alpha"), B20_LOOKS.pop("test_zz_alpha")
    nobody = plan(seen("success"))[0]
    looks["test_zz_alpha"] = B20_LOOKS["test_zz_alpha"] = gone[0]
    check("b20 471 nobody saw what it looks at: it runs", nobody["linux"] == ["alpha", "red"], nobody)
    need, said = plan(seen("failure"))
    check("b20 471 the base is red: no round here, and it says why", need is None and "mend the base first" in said, (need, said))
    runs = {**seen("success"), "x-DIRECTOR-WORKER": [(2, here, "failure", {"test_zz_red": "ok"}, True)]}
    check("b20 471 the variant itself showed the rest for the same files", plan(runs)[0] == {"windows": [], "linux": []}, plan(runs))
    # the base is testing the same files right now: wait for its end
    waits, runs = [], seen(None)
    need, said = plan(runs, sleep=lambda s: (waits.append(s), runs["DIRECTOR-WORK"].__setitem__(0, (1, sha, "success", green, True)) if len(waits) == 3 else None))
    check("b20 471 waits for the base that runs", waits == [20] * 3 and "waited 60 s" in said and need["windows"] == ["red"], (waits, said))
    del waits[:]
    need, said = plan(seen(None), sleep=waits.append)
    check("b20 471 does not wait for ever, and is no pass then", sum(waits) == CLOUD_WAIT and need is None and "not done" in said, (sum(waits), need))
    (copy / "tools" / "alpha.txt").write_text("broken", encoding="utf-8")
    b20_git(copy, "commit", "-qam", "break it")
    need, said = plan(seen("success"))
    check("b20 471 a shared file is not that of the base: every group", need["windows"] == every and "no run with these files" in said, (need, said))
    runs = {"x-DIRECTOR-WORKER": [(2, here, "success", green, True)]}
    need, said = plan(runs)
    check("b20 471 a broken file: who looks at it runs", "alpha" in need["linux"] and "beta" not in need["linux"], (need, said))
    (copy / "tools" / "selftest.py").write_bytes((B20_SUITE + "        groups, QUEUE = QUEUE, None\n").encode("utf-8"))
    (copy / "tools" / "selftests").mkdir()
    (copy / "tools" / "selftests" / "test_quoted.py").write_text('SAMPLE = """\ndef test_zz_quoted():\n    pass\n"""\n', encoding="utf-8")
    check("b20 471 a name inside a sample is no group", "quoted" not in str(plan({})[0]), plan({}))
    # the last job: what the plan chose is what ended
    names = ["test_gate", "test_scope", "test_hook"]

    def counted(windows, linux=("test_gate",), picked="+gate,scope"):
        logs = {1: ("win32", windows), 2: ("linux", linux)}

        def api(path):
            if path.endswith("per_page=100"):
                return json.dumps({"jobs": [{"id": 9, "name": "plan"}, {"id": 1, "name": "windows (1/1)"}, {"id": 2, "name": "linux (1/1)"}]}).encode()
            system, ended = logs[int(re.search(r"/jobs/(\d+)/", path).group(1))]
            return "".join(f"2026-12-26T04:00:00.1Z {line}\r\n" for line in ([f"RUN_ON {system} python={'3.12' if system == 'win32' else '3.9'} jobs=4 groups={len(ended)}"]
                           + [f"[{k}/{len(ended)}] ok {name} 1/1 0s" for k, name in enumerate(ended, 1)])).encode() if ended is not None else None
        out = io.StringIO()
        with contextlib.redirect_stdout(out):
            code = cloud_count(api, {"PICK_WINDOWS": picked, "PICK_LINUX": "+gate"}, lambda s: None)
        return code, out.getvalue()
    check("b20 471 count: all that was planned has ended", counted(names[:2])[0] == 0, counted(names[:2]))
    check("b20 471 count: one never ended", counted(names[:1])[0] == 1 and "never ended: test_scope" in counted(names[:1])[1], counted(names[:1]))
    check("b20 471 count: one more than planned, and a log nobody can read", counted(names)[0] == 1 and counted(None)[0] == 1, (counted(names), counted(None)))
    check("b20 471 count: the plan names a group that does not exist", counted(names[:2], picked="+gate,scope,zz_gone")[0] == 1, counted(names[:2], picked="+zz_gone"))
    check("b20 471 said the short way and back", all(pick_groups(pick_text(set(some), set(green)), set(green)) == set(some) for some in ([], ["test_zz_red"], green, ["test_zz_red", "test_zz_beta"])))
    stopped = False
    try:
        pick_groups("+zz_gone", set(green))
    except SystemExit:
        stopped = True
    check("b20 471 a group this copy does not have ends the run", stopped)


def b20_rounds(tmp):
    """(base, copy): a base whose 1.0.0 is released and whose 1.1.0 has the new test beta, and its variant, which asks its own git for the base."""
    base, copy = tmp / "b20_base", tmp / "b20_copy"
    story = "# Changes\n\n## 1.0.0\n\nfirst\n"
    b20_suite_repo(base, {"VERSION": "1.0.0\n", "CHANGELOG.md": story, "tools/REGRESSIONS.json": '{"schema": "dw-regressions/1", "tests": []}', ".github/workflows/selftest.yml": "x\n"})
    b20_git(base, "tag", "v1.0.0")
    row = {"name": "test_zz_beta", "ki": "KI-1", "added": "1.1.0", "expect": "b"}
    f502_write(base, {"VERSION": "1.1.0\n", "CHANGELOG.md": story.replace("## 1.0.0", "## 1.1.0\n\nmore\n\n## 1.0.0"), "tools/REGRESSIONS.json": json.dumps({"schema": "dw-regressions/1", "tests": [row]})})
    b20_git(base, "commit", "-qam", "1.1.0")
    subprocess.run(["git", "clone", "-q", "-c", "core.autocrlf=false", str(base), str(copy)], check=True, capture_output=True, stdin=subprocess.DEVNULL)
    b20_git(copy, "config", f"url.{base.as_posix()}.insteadOf", "https://github.com/me/DIRECTOR-WORK.git")
    own = {"adapters/x/BASE_SYNC.json": '{"overrides": {"README.md": "why"}}', "adapters/x/a.py": "1\n", "README.md": "mine\n"}
    b20_git(copy, "checkout", "-q", "v1.0.0")
    f502_write(copy, own)
    b20_git(copy, "add", "-A")
    b20_git(copy, "commit", "-qm", "the variant of 1.0.0")
    b20_git(copy, "tag", "-f", "v1.0.0")
    b20_git(copy, "checkout", "-q", "-B", "work", "origin/HEAD")
    f502_write(copy, own)
    b20_git(copy, "add", "-A")
    b20_git(copy, "commit", "-qm", "the variant of 1.1.0")
    return base, copy


B20_SAW = {**B20_LOOKS, "test_zz_red": ["adapters", "adapters/x/a.py"]}


def b20_round(number, folder, end="success", looks=B20_SAW, attempts=1, lost=(), sha=None, **more):
    """A run of selftest.yml of the last commit of that copy, as GitHub describes it; `looks`: what its groups looked at; `lost`: attempts without a log."""
    said = lambda what, name="HEAD": git_said(folder, "rev-parse", name + what)  # noqa: E731
    sha = sha or said("")
    return {"id": number, "head_sha": sha, "status": "completed" if end else "in_progress", "conclusion": end, "event": "push", "run_attempt": attempts,
            "created_at": datetime.datetime.now(datetime.timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ"), "html_url": f"https://github.com/x/actions/runs/{number}",
            "head_commit": {"tree_id": said("^{tree}", sha)}, "looks": looks, "lost": lost, **more}


def b20_answers(rounds):
    """The answers of GitHub about them: rounds = {"base": [...], "copy": [...]}, the newest first."""
    import zipfile

    def api(path):
        rows = rounds.get("copy" if path.split("/")[2].startswith("x-") else "base", []) if "/try.yml/" not in path else []
        if path.split("?")[0].endswith("/runs"):
            return json.dumps({"workflow_runs": rows}).encode()
        number, attempt = re.search(r"/runs/(\d+)/(?:attempts/(\d+)/)?logs$", path).groups()
        run, out, at = next(row for row in rows if row["id"] == int(number)), io.BytesIO(), int(attempt or 1)
        if at in run["lost"]:
            return None
        names = sorted(run["looks"])[at - 1::run["run_attempt"]]  # each attempt has the logs of what it ran
        with zipfile.ZipFile(out, "w") as pack:
            pack.writestr("0_plan.txt", "RELEASE_PLAN everything: x\n")
            pack.writestr("1_linux.txt", f"RUN_ON linux python=3.9.25 jobs=4 groups={len(names)}\n" + "".join(f"[{k}/{len(names)}] ok {name} 1/1 0s\n" for k, name in enumerate(names, 1))
                          + "".join(f"LOOKS {name} {json.dumps(run['looks'][name])}\n" for name in names)
                          + "".join("OLD_SEEN " + json.dumps({"name": name, "state": "ok", "from": "v1.0.0", "looks": run["looks"][name]}) + "\n" for name in names))
        return out.getvalue()
    return api


def b20_release(root, rounds, sleep=None, plan=None, **env):
    """(mode, {(system, phase): groups without test_zz_}, what it said) of the job `plan` of selftest.yml."""
    said, repo, keep = io.StringIO(), "me/x-DIRECTOR-WORKER" if (root / "adapters").is_dir() else "me/DIRECTOR-WORK", never_git
    release_plan.__globals__["never_git"] = lambda facts: set()  # it reads this whole self-test, and knows none of these groups
    try:
        with contextlib.redirect_stdout(said):
            got = (plan or release_plan)(root, b20_answers(rounds), {"GITHUB_REPOSITORY": repo, "GITHUB_RUN_ID": "99", **env}, sleep or (lambda s: None))
    finally:
        release_plan.__globals__["never_git"] = keep
    rows = {(leg, phase): sorted(name for name in names) for leg, phases in (got["need"] or {}).items() for phase, names in phases.items()}
    always = [rows.pop(("linux", "small"), None), "orders" in rows.get(("linux", "old"), ())]
    if got["need"] is not None and always != [["browser", "kept", "manual steps", "registry"], True]:
        return f"not all that always runs: {always}", rows, said.getvalue()
    rows = {key: [name[8:] for name in names if name != "orders"] for key, names in rows.items()}
    return got["mode"], {key: names for key, names in rows.items() if names}, said.getvalue()


def b20_planner(old, new):
    """release_plan with one line of it, or of what it asks, changed; None when that line is not there once."""
    import inspect
    text = "\n\n".join(inspect.getsource(part) for part in (cloud_run, base_green_unmet, green_round, untouched, release_choice, release_plan))
    if text.count(old) != 1:
        return None
    space = {**release_plan.__globals__, "never_git": lambda facts: set()}
    exec(text.replace(old, new), space)
    return space["release_plan"]


def test_b20_speed_a_release_of_a_variant(tmp):
    """KI-471, KI-499: a release round leaves out what a green round showed on the same files, and nothing else; whatever cannot be told runs."""
    base, copy = b20_rounds(tmp)
    whole, twin = ("", {}), b20_round(1, base)
    ask = lambda *rounds, **more: b20_release(copy, {"base": list(rounds)}, **more)  # noqa: E731
    mode, need, said = ask(twin)
    first = {(leg, phase): ["red"] for leg, phase in (("windows", "first"), ("linux", "first"), ("windows", "without"), ("linux", "without"), ("linux", "old"))}
    check("b20 499 the base is green with the same files: who looks at a file of the platform, new tests and old ones too", mode == "chosen" and need == first, (mode, need, said))
    check("b20 499 it says how many were left out, and which round shows them", "1 of 3 groups run, the other 2" in said and "2 group(s) and 2 test(s)" in said and twin["html_url"] in said, said)
    last = [ask(b20_round(1, base, looks={**B20_SAW, "test_zz_red": ["tools/beta.txt"]}))]
    check("b20 499 nobody looks at the platform: the small checks of Linux are left", last[0][0] == "chosen" and not last[0][1], last)
    got = ask(b20_round(1, base, looks=B20_LOOKS))
    check("b20 499 nobody saw a group: it runs", got[1] == first, got)
    check("b20 499 a new test that looks at the platform runs two times more", ask(b20_round(1, base, looks={**B20_SAW, "test_zz_beta": ["README.md"]}))[1][("windows", "again 3.9")] == ["beta"])
    # what is no proof
    sleeps, old = [], (datetime.datetime.now(datetime.timezone.utc) - datetime.timedelta(days=20)).strftime("%Y-%m-%dT%H:%M:%SZ")
    first_sha = git_said(base, "rev-parse", "v1.0.0")
    no = {"no round of the base": (), "red": (b20_round(1, base, "failure"),), "cancelled": (b20_round(1, base, "cancelled"),), "green, then red on the same files": (b20_round(2, base, "failure"), twin),
          "other files": (b20_round(1, base, sha=first_sha),), "no log": (b20_round(1, base, lost=[1]),), "a pull request": (b20_round(1, base, event="pull_request"),), "20 days old": (b20_round(1, base, created_at=old),),
          "started again, the first log is gone": (b20_round(1, base, attempts=2, lost=[1]),), "it runs for ever": (b20_round(1, base, None),)}
    for what, rounds in no.items():
        del sleeps[:]
        got = ask(*rounds, sleep=sleeps.append)
        check(f"b20 499 {what}: everything", got[:2] == whole and "every group on every system and Python" in got[2], got)
    check("b20 499 it waited for the round that runs, not for ever", RELEASE_WAIT <= sum(sleeps) <= RELEASE_WAIT + 60, sum(sleeps))
    check("ki597 started by hand: as after a push, and everything when that is asked for", ask(twin, GITHUB_EVENT_NAME="workflow_dispatch", EVERYTHING="false")[1] == first and ask(twin, GITHUB_EVENT_NAME="workflow_dispatch", EVERYTHING="true")[:2] == whole)
    check("b20 499 GitHub gives no answer: everything", b20_release(copy, {}, plan=lambda root, api, *more: release_plan(root, lambda path: None, *more))[:2] == whole)
    check("b20 499 the logs of both attempts count", ask(b20_round(1, base, attempts=2))[1] == first)
    rounds = {"base": [b20_round(1, base, None)]}
    got = b20_release(copy, rounds, sleep=lambda s: rounds.update(base=[twin]))
    check("b20 499 pushed together: it waits for the end of the base", got[1] == first and "waited 30 s" in got[2], got)
    # an earlier green round of the variant
    mine = b20_round(7, copy)
    same = lambda plan=None, **more: b20_release(copy, {"base": [twin], "copy": [{**mine, **more}]}, plan=plan)  # noqa: E731
    got = same()
    check("b20 499 these very files were green: nothing runs, with the link", got[:2] == ("shown", {}) and mine["html_url"] in got[2], got)
    check("b20 499 the same files, but red, cancelled or by a pull request: no proof", all(same(**more)[:2] == ("chosen", first) for more in ({"conclusion": "failure"}, {"conclusion": "cancelled"}, {"event": "pull_request"})))
    f502_write(copy, {"adapters/x/notes.md": "x\n"})
    b20_git(copy, "add", "-A")
    b20_git(copy, "commit", "-qm", "a file of the platform nobody looks at")
    got = same()
    check("b20 499 a file nobody looks at: nothing to run again", got[:2] == ("chosen", {}) and mine["html_url"] in got[2], got)
    b20_git(copy, "checkout", "-q", "-b", "tool")
    f502_write(copy, {"adapters/x/a.py": "2\n"})
    b20_git(copy, "commit", "-qam", "a tool of the platform")
    check("b20 499 a changed file of the platform: who looks at it runs", same()[1] == first)
    f502_write(copy, {"adapters/x/a.py": "1\n", ".github/workflows/selftest.yml": "y\n", "adapters/x/BASE_SYNC.json": '{"overrides": {"README.md": "why", ".github/workflows/selftest.yml": "why"}}'})
    b20_git(copy, "add", "-A")
    b20_git(copy, "commit", "-qm", "other machines")
    check("b20 499 the workflow itself changed: what the earlier round showed is not used", same()[1] == first)
    f502_write(copy, {"tools/alpha.txt": "mine", "adapters/x/BASE_SYNC.json": '{"overrides": {"README.md": "why", "tools/alpha.txt": "why", ".github/workflows/selftest.yml": "why"}}'})
    b20_git(copy, "commit", "-qam", "a tool of its own")
    got = ask(twin)[1]
    check("b20 499 a tool the platform has its own copy of: who names it runs on every Python", all(got.get((leg, python)) == ["alpha"] for leg in OTHER_PYTHONS for python in OTHER_PYTHONS[leg]) and got[("linux", "first")] == ["alpha", "red"], got)
    f502_write(copy, {"tools/beta.txt": "changed"})
    b20_git(copy, "commit", "-qam", "a shared file")
    check("b20 499 a shared file is not that of the base: everything", ask(twin, sleep=lambda s: None)[:2] == whole)
    # the plan with one of its questions taken out; what it says as it is stands above
    b20_git(copy, "reset", "-q", "--hard", "HEAD~3")
    for what, old, new, asked, right in (
            ("a changed file of the platform, its group is left out", "and not changed & set(looks[name])", "", same, first),
            ("the base may look at the platform's files", "clear = lambda paths: not any(path in changed or mine(path) for path in paths)", "clear = lambda paths: True", lambda plan: ask(twin, plan=plan), first),
            ("a red round of the base will do", 'run.get("conclusion") == "success" and ', "", lambda plan: ask(*no["red"], plan=plan), {}),
            ("a cancelled one will do", 'run.get("conclusion") == "success" and ', "", lambda plan: b20_release(copy, {"base": [twin], "copy": [b20_round(8, copy, "cancelled")]}, plan=plan), first),
            ("a round of other files will do", 'if changed is not None and all(mine(name) for name in changed if not name.endswith("/")):', "if True:", lambda plan: ask(*no["other files"], plan=plan), {}),
            ("a missing log is an empty one", "            return None\n        for text in texts:", "            texts = []\n        for text in texts:", lambda plan: ask(b20_round(1, base, attempts=2, lost=[2]), plan=plan), {})):
        plan = b20_planner(old, new)
        killed(f"b20 499 plan: {what}", plan and asked(plan)[1] != right)


def test_b20_speed_a_change_of_text_files(tmp):
    """KI-495, KI-499: after a change of text files alone only the groups that look at one of them run, in the base too."""
    base = b20_rounds(tmp)[0]
    looks = {**B20_LOOKS, "test_zz_red": ["CHANGELOG.md"], "test_zz_beta": ["tools/beta.txt", "docs/"]}
    before = b20_round(1, base, looks=looks)
    ask = lambda **more: b20_release(base, {"base": [{**before, **more}]})  # noqa: E731
    check("b20 499 the push to main of what a candidate branch showed", ask()[0] == "shown", ask())
    f502_write(base, {"CHANGELOG.md": (base / "CHANGELOG.md").read_text(encoding="utf-8").replace("more", "more words")})
    b20_git(base, "commit", "-qam", "words")
    mode, need, said = ask()
    check("b20 495 only who reads the changed text", mode == "chosen" and need[("linux", "first")] == need[("windows", "first")] == ["red"] and need[("linux", "old")] == ["red"] and before["html_url"] in said, (mode, need, said))
    check("b20 495 no green round, or nobody saw what they looked at: everything", ask(conclusion="failure")[0] == "" and ask(looks={})[0] == "")
    f502_write(base, {"tools/alpha.txt": "a "})
    b20_git(base, "commit", "-qam", "a tool")
    check("b20 495 any other file of the base: everything", ask()[:2] == ("", {}) and "more than text files" in ask()[2], ask())


def test_b20_speed_dealt_to_the_machines(tmp):
    """KI-513: what a plan chose is dealt out by its seconds: each name on exactly one machine, all machines done at about the same time, and as many of
    them as end soonest beside what else needs machines."""
    names = [f"test_n{n}" for n in range(300)]
    units = {"first": {name: 1 + n * n % 37 for n, name in enumerate(names)}, "without": {name: 1.5 for name in names[::2]}, "again": {names[0]: 12, names[1]: 230}}
    whole = {phase: set(some) for phase, some in units.items()}

    def lost(machines, asked=whole):
        """What is on no machine, or on two."""
        return [(phase, name) for phase, some in asked.items() for name in some if sum(name in one.get(phase, ()) for one in machines) != 1]
    for leg in CLOUD:
        ends = [dealt(units, count, leg) for count in (1, 2, 5, 9, 20)]
        check(f"b20 513 {leg}: each name on one machine", not any(lost(machines) or sum(map(len, (names for one in machines for names in one.values()))) != sum(map(len, whole.values())) for _, machines in ends), [lost(m)[:3] for _, m in ends])
        check(f"b20 513 {leg}: more machines end sooner, never sooner than the longest group", [a >= b for (a, _), (b, _) in zip(ends, ends[1:])] == [True] * 4 and 230 <= ends[-1][0] < 260 and ends[0][0] > 5 * ends[2][0] * 0.8, [x for x, _ in ends])
        seconds, machines = dealt({"first": units["first"]}, 5, leg)
        loads = [sum(units["first"][name] for name in one["first"]) for one in machines]
        short = [sum(units["first"][name] < 5 for name in one["first"]) for one in machines]
        check(f"b20 513 {leg}: they end at about the same time, and share the short groups alike", len(loads) == 5 and max(loads) - min(loads) < 0.15 * max(loads) and max(short) <= 3 * min(short), (seconds, loads, short))
        check(f"b20 513 {leg}: nothing to do, no machine", dealt({"first": {}}, 3, leg) == (0, []))
        none = {"old": dict.fromkeys(names, 0), "first": {"test_a": 0}}  # a log rounds to whole seconds
        check(f"b20 513 {leg}: groups of 0 seconds are dealt out too", not any(lost(dealt(none, k, leg)[1], none) for k in (1, 3, 20)))
    # how long a group takes
    facts, times = {"test_a": [40, None]}, {("win32", "3.12", False): {"test_a": 9}, "old": {"test_a": 7}}
    check("b20 513 the seconds of the newest log, then the table, then a guess", group_seconds("windows", "first", "test_a", times, facts) == 9 + EACH and group_seconds("windows", "3.9", "test_a", times, facts) > 40
          and group_seconds("linux", "old", "test_a", times, facts) == 7 and group_seconds("linux", "first", "test_b", times, facts) == UNKNOWN["linux"])
    # how many machines
    count = lambda work, rounds, busy: min(range(1, 2 * ROOM + 1), key=lambda n: (when_done(n, work, rounds, busy), n))  # noqa: E731
    check("b20 513 alone and much to do: all the machines there are", count(6000, 1, 0) == 2 * ROOM, count(6000, 1, 0))  # twice over: what a slow one has to do is half as long (KI-586: 18 machines took 12 minutes, 36 took 9)
    check("b20 513 four at a time share them", when_done(count(2700, 4, 0), 2700, 4, 0) < min(when_done(1, 2700, 4, 0), when_done(ROOM, 2700, 4, 0)) and count(2700, 4, 0) < ROOM, count(2700, 4, 0))
    check("b20 513 others are at work: only the free ones", count(1200, 1, 12) % (ROOM - 12) == 0, count(1200, 1, 12))
    check("b20 513 others are at work and there is very much to do: some wait for the others to end", count(6000, 1, 10) > ROOM - 10, count(6000, 1, 10))
    check("b20 513 four versions together, no place is free: no machine is much longer than the others wait", count(3000, 4, 35) > 10 and count(1300, 4, 35) > 6, (count(3000, 4, 35), count(1300, 4, 35)))
    runs = {"me/DIRECTOR-WORK": [{"id": 1, "status": "in_progress", "path": ".github/workflows/selftest.yml"}, {"id": 2, "status": "queued", "path": ".github/workflows/x-adapter.yml"}, {"id": 3, "status": "completed", "path": "x"}],
            "me/a-DIRECTOR-WORKER": [{"id": 4, "status": "in_progress", "path": ".github/workflows/selftest.yml"}, {"id": 5, "status": "in_progress", "path": ".github/workflows/selftest.yml"}]}
    jobs = {1: [("in_progress", "plan"), ("in_progress", "fast"), ("completed", "gitleaks")], 2: [("queued", "x"), ("completed", "y")], 4: [("completed", "plan"), ("in_progress", "chosen-linux (1/2)"), ("queued", "chosen-linux (2/2)")], 5: [("in_progress", "plan")]}

    def github(path):
        if path.startswith("users/me/repos"):
            return json.dumps([{"full_name": name} for name in runs]).encode()
        number = re.search(r"/runs/(\d+)/jobs", path)
        return json.dumps({"jobs": [{"status": state, "name": name} for state, name in jobs[int(number[1])]]} if number else {"workflow_runs": runs[re.match(r"repos/(\S+?)/actions", path)[1]]}).encode()
    check("b20 513 who else needs machines now: a round that only plans yet, and the jobs of the others and of its own", rounds_now(Answers(github), "me/DIRECTOR-WORK", "1") == (2, 4), rounds_now(Answers(github), "me/DIRECTOR-WORK", "1"))
    # the whole way: the plan of a round, as the machines read it
    keep = {name: release_plan.__globals__[name] for name in ("release_lists", "never_git", "release_machines", "dealt", "fast_groups", "cloud_run")}
    lists = {"groups": names, "new": names[:4], "old": [f"test_old{n}" for n in range(50)]}
    space = release_plan.__globals__

    def plan(**swaps):
        space.update(release_lists=lambda root: (lists, "1.0.0"), never_git=lambda facts: set(names[:100]), fast_groups=lambda: set(names[:30]), **swaps)
        file = tmp / f"out_{len(list(tmp.glob('out_*')))}"
        try:
            with contextlib.redirect_stdout(io.StringIO()) as said:
                got = release_plan(tmp, Answers(lambda path: None), {"EVERYTHING": "true", "GITHUB_REPOSITORY": "me/DIRECTOR-WORK", "GITHUB_OUTPUT": str(file)}, lambda s: None, deal=True)
        finally:
            space.update(keep)
        return got, dict(line.split("=", 1) for line in file.read_text(encoding="utf-8").splitlines()), said.getvalue()
    got, out, said = plan()
    rows = {leg: json.loads(out[leg]) for leg in CLOUD}
    for leg in CLOUD:
        asked = unpacked(out[f"plan_{leg}"])
        machines = [unpacked(row["plan"]) for row in rows[leg]]
        check(f"b20 513 a whole round, {leg}: every phase, each name on one machine", asked == every_phase(leg, lists, set(names[:100])) and not lost(machines, {phase: chosen - set(names[:30]) if (leg, phase) == ("linux", "3.12") else chosen for phase, chosen in asked.items()}), sorted(asked))
        check(f"b20 513 a whole round, {leg}: every Python with every group", all(asked[phase] == set(names) for phase in ("first", *OTHER_PYTHONS[leg])) and len(asked["without"]) == 200 and {phase: chosen for phase, chosen in asked.items() if phase.startswith("again")} == {AGAIN[leg]: set(names[:4])}, sorted(asked))
        check(f"b20 513 a whole round, {leg}: a machine gets the Pythons it needs, 3.12 last", all(row["pythons"].split("\n")[-1] == "3.12" and set(row["pythons"].split("\n")) == {"3.12", *(python_in(leg, phase) for phase in one)} for row, one in zip(rows[leg], machines)), [row["pythons"] for row in rows[leg]])
    check("b20 513 a whole round reads as chosen, on as many machines as there are", got["mode"] == "" and out["mode"] == "chosen" and sum(map(len, rows.values())) == 2 * ROOM and "RELEASE_PLAN everything" in said, (out["mode"], said))
    # KI-561: who does not look for git is read from the log of the newest round, on both systems; one seen on one system alone runs without git as well
    seen = {names[150]: {"win32": {"no"}, "linux": {"no"}}, names[151]: {"win32": {"no"}}, names[152]: {"win32": {"no"}, "linux": {"no", "yes"}}, names[153]: {"win32": {"?"}, "linux": {"no"}}}
    check("ki561 without git: only what no log saw looking for it, on both systems, is left out", without_use(seen, {}) - never_git({}) == {names[150]}, without_use(seen, {}))

    real = dealt

    def fewer(*asked):
        seconds, machines = real(*asked)
        machines[0][next(iter(machines[0]))].pop()
        return seconds, machines
    got, out, said = plan(dealt=fewer)
    check("b20 513 a name on no machine: the jobs with a fixed matrix run everything", out["mode"] == "" and "windows" not in out and "not every name is on exactly one machine" in said, (out, said[-300:]))


def test_b20_speed_the_parts_of_a_release(tmp):
    """KI-499, KI-513: what the plan chose reaches the machines, and the last job counts that all of it has ended, once."""
    some = {"first": {"test_gate", "test_scope"}, "again": {"test_new_0", "test_new_1"}, "without": {"test_gate"}, "3.11": {"test_gate"}, "old": {"test_old_3", "test_old_4", "orders"}, "small": {"kept", "registry", "manual steps", "browser"}}
    said = lambda *phases: packed({phase: some[phase] for phase in phases})  # noqa: E731
    check("b20 499 a plan as text and back, short, and nothing a shell would read", unpacked(packed(some)) == some and unpacked(packed({})) == {} and re.fullmatch(r"[\w+/=]+", packed(some)) is not None)
    check("b20 499 a plan of a whole round fits a variable on Windows", len(packed({phase: {f"test_ki_{n}_{digest_of(phase + str(n))}" for n in range(1000)} for phase in ("first", "3.9")})) < 32_767)
    for what, text in (("a letter is missing", said("first")[:40]), ("empty", ""), ("none", None), ("some other text", "x y")):
        try:
            read = unpacked(text)
        except SystemExit:
            read = "stopped"
        check(f"b20 499 a plan: {what}: the run stops", read == "stopped", read)
    env, started = {"GITHUB_RUN_ID": "5", "PATH": "here"}, []
    keep = {name: release_part.__globals__[name] for name in ("python_of", "path_without_git")}
    release_part.__globals__.update(python_of=lambda version: f"/py/{version}/bin/python", path_without_git=lambda folder: "nogit")

    def part(leg, which, bad=None, **more):
        del started[:]

        def start(command, env, stdin, stdout=None, stderr=None):
            started.append((" ".join(map(str, command)).replace("\\", "/"), env))
            return types.SimpleNamespace(returncode=int(bool(bad) and bad in " ".join(map(str, command))), stdout=b"said by a small one\n" if stdout else None)
        out = io.StringIO()
        with contextlib.redirect_stdout(out):
            code = release_part(leg, which, {**env, **more}, start)
        return code, out.getvalue()
    try:
        code, out = part("windows", "2/3", PLAN=said("first", "again", "without"))
        text = [command for command, _ in started]
        check("b20 499 a machine of Windows: first, again, without git, each on its Python", code == 0 and [re.search(r"PHASE (\S+)", line).group(1) for line in out.splitlines() if "exit=" in line] == ["first", "again", "without"]
              and "--shuffle 5" in text[0] and text[0].endswith("--pick=+gate,scope") and "/py/3.12/" in text[0] and "--new --count 2 --since previous" in text[1] and sorted(some["again"]) == text[1].split("--only ")[1].split()
              and "--without-git" in text[2] and "/py/3.9/" in text[2] and started[2][1]["PATH"].split(os.pathsep)[-1] == "nogit" and "py" in started[2][1]["PATH"].split(os.pathsep)[0], (code, out, text))
        code, out = part("linux", "1/2", PLAN=said("first", "3.11", "old", "small"))
        text = [command for command, _ in started]
        check("b20 499 a machine of Linux: it writes down what they look at", code == 0 and "--looks-at" in text[0] and "/py/3.9/" in text[0] and "/py/3.11/" in text[1] and "--old-tests" in text[2] and text[2].endswith(" orders test_old_3 test_old_4"), text)
        check("b20 499 the small checks, each once, and what they say", [sum(tool in command for command in text) for tool in ("--check", "manual_step_scan.py", "browser_check.py")] == [1, 1, 1] and out.count("said by a small one") == 4
              and [env.get("DW_REQUIRE_BROWSER") for command, env in started if "browser_check" in command] == ["1"], (text, out))
        check("b20 513 it says how busy the processors were", len(re.findall(r"^PHASE .*: exit=0 \d+s processors=\d+%$", out, re.M)) == 4 or processor_time() is None, out)
        part("linux", "2/2", PLAN=said("old"))
        check("b20 499 another machine does not repeat them", len(started) == 1 and "--old-side" not in started[0][0], started)
        run_of = lambda number, end="success", event="workflow_dispatch": {"id": number, "status": "completed", "conclusion": end, "event": event}  # noqa: E731
        rounds, logs_ = [run_of(9, event="pull_request"), run_of(8, "cancelled"), run_of(7, "failure"), run_of(6), run_of(5)], {}
        for number, job in ((9, "chosen-linux (1_2)"), (8, "chosen-linux (1_2)"), (7, "chosen-linux (1_2)"), (6, "chosen-linux (1_2)"), (5, "chosen-linux (1_2)")):
            pack = io.BytesIO()
            with zipfile.ZipFile(pack, "w") as z:
                z.writestr(f"3_{job}.txt", "".join(f'2026-01-01T00:00:00.0000000Z OLD_SIDE {{"name": "{name}", "from": {number}}}\n' for name in ("test_old_3", f"test_only_{number}")))
            logs_[f"repos/me/repo/actions/runs/{number}/logs"] = pack.getvalue()
        api = lambda path: logs_.get(path, json.dumps({"workflow_runs": rounds}).encode() if "selftest.yml/runs" in path else None)  # noqa: E731
        kept = tmp / "old_side.jsonl"
        got = old_side_of(api, {"GITHUB_REPOSITORY": "me/repo"}, kept)
        check("ki561 what the old tools did comes from the two newest rounds that ended, the newest first, none of them somebody else's", got == str(kept)
              and [json.loads(line) for line in kept.read_text(encoding="utf-8").splitlines()] == [{"name": "test_old_3", "from": 7}, {"name": "test_only_7", "from": 7}, {"name": "test_only_6", "from": 6}], got)
        with contextlib.redirect_stdout(io.StringIO()):
            check("ki561 GitHub does not answer: the old tools run", old_side_of(lambda path: None, {"GITHUB_REPOSITORY": "me/repo"}, tmp / "none.jsonl") is None and old_side_of(lambda path: b"?", {}, tmp / "none.jsonl") is None)
            del started[:]
            release_part("linux", "2/2", {**env, "GITHUB_REPOSITORY": "me/repo", "GH_TOKEN": "t", "PLAN": said("3.11", "old")},
                         lambda command, env, stdin, **_: (started.append((" ".join(map(str, command)), env)), types.SimpleNamespace(returncode=0))[1], api)
        check("ki561 the machine hands it to the old tests, and the token to nobody", ["--old-side" in command for command, _ in started] == [False, True] and started[1][0].index("--old-side") < started[1][0].index("--only")
              and started[1][0].endswith(" test_old_3 test_old_4") and not any("GH_TOKEN" in env for _, env in started), started)
        code, out = part("windows", "1/1", bad="--new", PLAN=said("first", "again", "without"))
        check("b20 499 one red phase: the machine is red, the rest still runs", code == 1 and len(started) == 3 and "FAIL again" in out, out)
        code, out = part("linux", "1/1", bad="--check", PLAN=said("small", "3.11"))
        check("b20 499 one small check is red", code == 1 and len(started) == 5 and "FAIL small" in out, out)
        for what, plan in (("no plan", ""), ("a plan of nothing", said()), ("a phase nobody knows", packed({"fourth": {"test_gate"}}))):
            try:
                read = part("linux", "1/1", PLAN=plan)[0]
            except SystemExit:
                read = "stopped"
            check(f"b20 499 {what}: the machine is red", read == "stopped" and not started, read)
        many = {f"test_{'x' * 40}{n}" for n in range(900)}
        folder = tmp / "names"
        folder.mkdir()
        command = release_phases("windows", {"first": many}, env, str(folder))[0][2]
        check("b20 513 names that no command of Windows holds go by a file", command[-1].startswith("--pick=@") and pick_groups(command[-1][len("--pick="):], many) == many, command[-1][:80])
        where = {phase: more.get("TEMP") for phase, _, _, more in release_phases("windows", {"first": {"test_gate"}, "3.9": {"test_gate"}, "without": {"test_gate"}}, {**env, "RUNNER_TEMP": str(folder)}, str(folder))}
        check("b20 513 Windows: the second disk, but for Python 3.9, which stays where a user has it", where == {"first": str(folder / "Temp"), "3.9": None, "without": str(folder / "Temp")} and (folder / "Temp").is_dir(), where)
        # the last job
        logs = {"windows": [("first", some["first"]), ("again", some["again"]), ("without", some["without"]), ("again 3.9", some["again"])], "linux": [("first", some["first"]), ("3.11", some["3.11"]), ("old", some["old"]), ("small", some["small"]), ("without", some["without"])]}
        plans = {f"PLAN_{leg.upper()}": packed(dict(phases)) for leg, phases in logs.items()}

        def counted(change=None, minutes=7, beside=0, behind=None, git=("test_gate",), slow={}, fast=("test_gate", "test_not_planned"), rounds=(), **more):
            def log(leg):
                if leg == "fast":
                    yield from [f"RUN_ON linux python=3.12.1 jobs=4 groups={len(fast)}", *(f"[{k}/{len(fast)}] ok {name} 1/1 0s" for k, name in enumerate(fast, 1))]
                    return
                for phase, chosen in logs[leg]:
                    chosen = sorted(change(leg, phase, chosen) if change else chosen)
                    yield f"PHASE {phase} on {leg} 1/1"
                    if phase.startswith("again"):
                        yield "REPEATED " + json.dumps({"runs": 2, "names": chosen})
                    elif phase == "old":
                        yield from ("OLD_SEEN " + json.dumps({"name": name, "state": "ok", "from": "v1", "looks": None}) for name in chosen if name != "orders")
                        yield from ["ORDERS: stopped_by_old=1"] * chosen.count("orders")
                    elif phase == "small":
                        yield from (f"SMALL {name}: exit=0 3s" for name in chosen)
                    else:
                        yield from [*(["WITHOUT_GIT groups=1"] if phase == "without" else []), f"RUN_ON {CLOUD[leg][0]} python={python_in(leg, phase)}.1 jobs=4 groups={len(chosen)}",
                                    *(f"[{k}/{len(chosen)}] ok {name} 1/1 {slow.get(name, 0)}s started=0 inside=0 git={'yes' if name in git else 'no'}" for k, name in enumerate(chosen, 1))]
                    yield f"PHASE {phase} on {leg} 1/1: exit=0 9s"

            def api(path):
                if path.endswith("per_page=100"):
                    at = lambda minute, late=(behind or 0) // 60: f"2026-12-26T{4 + (minute + late) // 60:02}:{(minute + late) % 60:02}:00Z"  # noqa: E731
                    return json.dumps({"jobs": [{"id": 9, "name": "plan", **({"created_at": at(0, 0), "started_at": at(0, 0), "completed_at": at(0)} if behind else {})}, {"id": 3, "name": "fast"}, *({"id": n, "name": f"chosen-{leg} (1/1)", "created_at": at(0), "started_at": at(1), "completed_at": at(1 + minutes)}
                                                for n, leg in ((1, "windows"), (2, "linux")) if minutes is not None),
                                                *({"id": n, "name": f"browser ({n})", "started_at": at(1), "completed_at": at(7)} for n in range(50, 50 + beside))] if minutes is not None else [{"id": 1, "name": "chosen-windows (1/1)"}, {"id": 2, "name": "chosen-linux (1/1)"}]}).encode()
                if path.endswith("/runs/77"):
                    return b'{"created_at": "2026-12-26T03:59:00Z"}'
                if path.endswith("per_page=30"):
                    return json.dumps({"workflow_runs": [{"id": n, "status": "completed", "conclusion": end, "event": "workflow_dispatch", "created_at": now} for n, (end, *_) in enumerate(rounds, 100)]}).encode()
                if path.endswith("/logs") and "/runs/" in path:
                    _, word, names, seconds = rounds[int(path.split("/")[-2]) - 100]
                    pack = io.BytesIO()
                    with zipfile.ZipFile(pack, "w") as z:
                        z.writestr("1_a.txt", "\n".join(["RELEASE_PLAN chosen", f"RUN_ON win32 python=3.12.1 jobs=4 groups={len(names)}", *(f"[{k}/{len(names)}] ok {name} 1/1 {seconds}s started=0 inside=0 git=no" for k, name in enumerate(sorted(names), 1)),
                                                         *([f"ROUND_TIME: {word}"] if word else [])]) + "\n")
                    return pack.getvalue()
                if "/jobs/9/" in path:
                    return f"2026-12-26T04:00:00.1Z   waited {behind} s for the round of the base\r\n".encode() if behind else b"2026-12-26T04:00:00.1Z nothing\r\n"
                return "".join(f"2026-12-26T04:00:00.1Z {line}\r\n" for line in log({"1": "windows", "2": "linux", "3": "fast"}[re.search(r"/jobs/(\d)/", path)[1]])).encode()
            out, now = io.StringIO(), datetime.datetime.now(datetime.timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")
            with contextlib.redirect_stdout(out):
                return cloud_count(api, {"GITHUB_RUN_ID": "77", **plans, **more}, lambda s: None), out.getvalue()
        check("b20 499 count: all that was chosen has ended", counted()[0] == 0 and "windows again: OK planned=2 ended=2" in counted()[1], counted())
        for leg, phases in logs.items():
            for phase, _ in phases:
                got = counted(lambda at, what, chosen: sorted(chosen)[1:] if (at, what) == (leg, phase) else chosen)
                check(f"b20 499 count: one of {leg} {phase} never ended", got[0] == 1 and f"{leg} {phase}: FAIL" in got[1] and "never ended: " in got[1], got)
                got = counted(lambda at, what, chosen: [*chosen, sorted(chosen)[0]] if (at, what) == (leg, phase) else chosen)
                check(f"b20 513 count: one of {leg} {phase} ran twice", got[0] == 1 and f"{leg} {phase}: FAIL" in got[1], got)
        check("ki561 the process that runs the groups keeps every pattern it made", re._MAXCACHE == 1 << 20, re._MAXCACHE)
        # KI-561: how long it took, what looks for git now, and the groups the job `fast` ran on Python 3.12
        got = counted()
        check("ki561 a round says how long it took, from its start to the last machine", got[0] == 0 and "ROUND_TIME: OK 8.0 minutes by itself (wanted: 10, at most 15); 9.0 minutes from the start to the last machine, 1.0 of them in line behind other rounds; 2 machines, 14 minutes together" in got[1], got)
        got = counted(minutes=8, beside=30)
        check("ki561 ten minutes are not too long, and what the machines work together decides nothing", got[0] == 0 and "ROUND_TIME: OK 10.0 minutes" in got[1] and "32 machines, 196 minutes together" in got[1], got)
        got = counted(behind=540)
        check("ki602 the plan waited nine minutes for the round of the base: said, and not counted", got[0] == 0 and "ROUND_TIME: OK 8.0 minutes by itself" in got[1] and "18.0 minutes from the start to the last machine, 10.0 of them in line" in got[1], got)
        got = counted(minutes=10, slow={"test_scope": 400, "test_gate": 3})
        check("ki561 more than ten minutes: said, not red, and the groups that made it long, the longest first", got[0] == 0 and "ROUND_TIME: WARN 11.0 minutes" in got[1] and re.search(r"test_scope \+800 s, test_gate \+15 s", got[1]), got)
        whole = {name for phases in logs.values() for _, chosen in phases for name in chosen if name.startswith("test_")}
        fine, long_ = "OK 9.9 minutes by itself (wanted: 10, at most 15); 30.0 minutes from the start to the last machine, 20.1 of them in line behind other rounds; 3 machines, 200 minutes together", "WARN 10.1 minutes by itself (wanted: 10, at most 15); 10.1 minutes from the start to the last machine, 0.0 of them in line behind other rounds; 3 machines, 20 minutes together"
        for what, rounds, number in (("the newest green one that was within ten minutes", [("success", long_, whole, 1), ("success", fine, whole, 1)], 101), ("a red one says nothing", [("failure", fine, whole, 1), ("success", fine, whole, 1)], 101),
                                     ("a round of one group says nothing", [("success", fine, {"test_gate"}, 1), ("success", fine, whole, 1)], 101), ("one that was stopped says nothing", [("cancelled", fine, whole, 1), ("success", fine, whole, 1)], 101),
                                     ("none was within ten minutes: the newest green one", [("success", long_, whole, 1), ("success", long_, whole, 1)], 100)):
            got = counted(minutes=10, slow={"test_scope": 400}, rounds=rounds)
            check(f"ki561 what it compares with: {what}", got[0] == 0 and "ROUND_TIME: WARN 11.0 minutes" in got[1] and f"longer than in round {number}:" in got[1] and "test_scope +" in got[1], got)
        got = counted(minutes=15, rounds=[("success", fine, whole, 1)])
        check("ki602 more than fifteen minutes: red, whatever the round before took", got[0] == 1 and "ROUND_TIME: FAIL 16.0 minutes" in got[1], got)
        check("ki561 nobody can tell how long: red", counted(minutes=None)[0] == 1 and "nobody could tell" in counted(minutes=None)[1], counted(minutes=None))
        got = counted(git=("test_gate", "test_scope"))
        check("ki561 a group left out without git looks for git: red", got[0] == 1 and "windows without git: FAIL 1 group(s)" in got[1] and "test_scope" in got[1], got)
        logs["linux"].append(("3.12", set()))
        planned = packed({**dict(logs["linux"]), "3.12": {"test_gate"}})
        check("ki561 what `fast` ran on Python 3.12 counts, and what nobody planned of it does not", counted(PLAN_LINUX=planned)[0] == 0 and "linux 3.12: OK planned=1 ended=1" in counted(PLAN_LINUX=planned)[1], counted(PLAN_LINUX=planned))
        got = counted(PLAN_LINUX=planned, fast=("test_not_planned",))
        check("ki561 `fast` left out one that no machine has: red", got[0] == 1 and "linux 3.12: FAIL planned=1 ended=0" in got[1], got)
        check("b20 499 count: no plan", counted(PLAN_LINUX="")[0] == 1 and counted(PLAN_LINUX="", PLAN_WINDOWS="")[0] == 1)
    finally:
        release_part.__globals__.update(keep)
    if os.name != "nt":  # the way to a PATH without git, for real
        folder, more = tmp / "nogit", tmp / "bin"
        for path in (folder, more):
            path.mkdir()
        for name in ("git", "git-lfs", "other"):
            (more / name).write_text("#!/bin/sh\necho ok\n", encoding="utf-8")
            (more / name).chmod(0o755)
        with env_patch({"PATH": os.pathsep.join([str(more), os.environ.get("PATH", "")])}):
            path = path_without_git(folder)
        check("b20 499 no git on PATH, the rest is still there", not shutil.which("git", path=path) and shutil.which("other", path=path) and shutil.which("sh", path=path), path)


ROUNDS_602 = {  # KI-602: four versions pushed together on 2026-12-28: when each machine of a round started and how long it worked, in seconds; the job `plan` first, `fast` next
    "cld": "12+31 60+114 11+15 71+120 124+180 168+150 177+124 235+179 247+203 307+141 307+163 315+208 452+163 473+168 550+126 558+267 618+107 619+102 666+118 702+240 727+186 733+182 758+237 813+198 821+258 840+191 840+218 850+240 918+246 1014+178 1134+160 1244+164 1318+237 1379+209 1382+252 1418+267 1444+157 1483+254 1523+251 1579+246 1603+168 1622+203 1642+200",
    "dsh": "43+17 27+149 123+11 126+187 164+138 183+121 233+231 298+169 304+269 321+142 356+261 389+211 390+222 417+199 445+233 467+156 575+200 580+257 603+244 615+216 615+222 617+202 626+184 759+146 804+225 828+245 834+187 928+193 1016+136 1024+217 1032+220 1034+105 1155+211 1167+212 1240+140 1245+197 1297+132 1383+193 1433+214 1604+212 1637+153 1670+246 1688+151",
    "cdx": "62+15 52+128 28+9 158+303 304+221 451+127 465+148 469+287 526+229 620+275 644+157 678+284 697+228 898+287 908+134 1040+102 1060+298 1092+230 1142+235 1180+236 1187+243 1253+225 1325+337 1361+279 1367+253 1393+274 1403+201 1423+523 1444+304 1456+237 1590+194 1701+121 1763+286 1773+260 1776+304 1778+347 1786+101 1793+380 1818+89 1825+205 1827+107",
    "agy": "39+19 32+123 27+13 79+216 157+285 179+208 285+270 364+125 464+235 491+172 527+167 680+237 724+289 778+623 786+252 916+261 920+212 945+248 965+200 998+245 1044+320 1075+156 1081+156 1124+127 1145+376 1168+274 1194+121 1195+97 1235+185 1255+135 1295+234 1371+82 1410+245 1432+267 1532+68 1557+218 1606+391 1650+305 1658+102 1664+169 1696+209 1740+240 1751+216",
}

AGAIN_633 = "4+113 4+164 4+9 736+645 845+353 884+484 905+260 1038+399 1113+409 1189+378 1200+188 1245+482 1287+312 1353+363 1390+285 1402+142 1535+210 1570+234 1596+352 1618+302 1678+116 1808+215 1833+393 1852+283 1862+307 1891+196 1908+301 1923+156 1928+159"  # KI-633: a round of agy of the same day, as above (`gitleaks` is third)


def test_610_602_a_round_is_as_long_as_by_itself(tmp):
    """Four versions ran at the same time on one account, and each was told that it took half an hour: the machines the others had were counted as its own time. Now a
    round is as long as its machines need when it has all of them, and what it waited for the others is told beside it. Its own work still counts, all of it: up to 10 minutes OK, up to 15 told
    with what got slower, more is red."""
    begun = datetime.datetime(2026, 12, 28, 1)

    def told(rows, times=1, late=0, others=0, made=True, before=()):
        """What the last job says of a round. TIMES: every machine works so much longer; LATE: it starts so many seconds later; OTHERS: how long the plan waited for the base."""
        at = lambda second: (begun + datetime.timedelta(seconds=second)).strftime("%Y-%m-%dT%H:%M:%SZ")  # noqa: E731
        rows = [tuple(map(int, row.split("+"))) for row in rows.split()] if isinstance(rows, str) else rows
        ready = rows[0][0] + rows[0][1]
        planned, jobs = ready * times + others, []
        for n, (start, seconds) in enumerate(rows):
            after = n > 0 and start >= ready  # made when the plan was there
            start += (late + planned - ready) * after
            jobs.append({"name": {0: "plan", 1: "fast"}.get(n, f"chosen-linux ({n - 1})"), "started_at": at(start), "completed_at": at(planned if n == 0 else start + seconds * times), "conclusion": "success",
                         **({"created_at": at(planned if after else 0)} if made else {})})
        out = io.StringIO()
        with contextlib.redirect_stdout(out):
            good = round_in_time(jobs, collections.Counter(test_gate=9), lambda path: json.dumps({"created_at": at(0)} if path.endswith("/77") else {"workflow_runs": []}).encode(),
                                 {"GITHUB_REPOSITORY": "me/repo", "GITHUB_RUN_ID": "77"}, others)
        said = re.match(r"ROUND_TIME: (OK|WARN|FAIL) ([\d.]+) minutes by itself \(wanted: 10, at most 15\); ([\d.]+) minutes from the start to the last machine, ([\d.]+) of them in line", out.getvalue())
        return (good, said[1], *map(float, said.groups()[1:])) if said else (good, out.getvalue())
    wants = {"cld": (True, "OK", 8.9, 30.7, 21.8), "dsh": (True, "OK", 8.9, 31.9, 23.0), "cdx": (True, "WARN", 11.6, 36.2, 24.6), "agy": (True, "WARN", 11.0, 33.3, 22.3)}
    for name, rows in ROUNDS_602.items():
        check(f"602 {name}: as long as it takes by itself, and how long it stood in line", told(rows) == wants[name], told(rows))
        check(f"602 {name}: every machine twice as slow: red", told(rows, times=2)[:2] == (False, "FAIL") and told(rows, times=2)[2] > 16, told(rows, times=2))
        check(f"602 {name}: later still, for the others had the machines: the same", told(rows, late=1200)[:3] == wants[name][:3], told(rows, late=1200))
        check(f"602 {name}: the plan waited for the round of the base: the same", told(rows, others=540)[:3] == wants[name][:3], told(rows, others=540))
    small = [(0, 60), (0, 120)]
    for what, rows, want in (("ten minutes to the second", [*small, (60, 540)], (True, "OK", 10.0, 10.0, 0.0)), ("one machine that works longer than ten minutes", [*small, (60, 630)], (True, "WARN", 11.5, 11.5, 0.0)),
                             ("fifteen minutes to the second", [*small, (60, 840)], (True, "WARN", 15.0, 15.0, 0.0)), ("a little more than fifteen", [*small, (60, 846)], (False, "FAIL", 15.1, 15.1, 0.0)),
                             ("more machines than there are: its own wait for its own", [*small, *[(60, 300)] * 19, *[(360, 300)] * 5], (True, "WARN", 11.0, 11.0, 0.0)),
                             ("a plan that takes long", [(0, 420), (0, 120), (420, 240)], (True, "WARN", 11.0, 11.0, 0.0)), ("nobody else was there: as long as it was", [*small, *[(60, 300)] * 10], (True, "OK", 6.0, 6.0, 0.0))):
        check(f"602 by itself: {what}", told(rows) == want, told(rows))
    check("602 a job that does not say when it was made: when it started counts", told([*small, (60, 630)], made=False)[:3] == (True, "WARN", 11.5), told([*small, (60, 630)], made=False))

    def twice(rows, new=None, made=0, others=0, asked=True):
        """What is said of a round, and when some of its machines were started again (NEW: their hours), MADE seconds after the start: every job is made anew then, the others
        keep their hours. ASKED: GitHub says how it was the first time."""
        at = lambda second: (begun + datetime.timedelta(seconds=second)).strftime("%Y-%m-%dT%H:%M:%SZ")  # noqa: E731
        rows = [tuple(map(int, row.split("+"))) for row in rows.split()]
        ready = sum(rows[0])
        jobs = lambda rows, tries: [{"name": {0: "plan", 1: "fast"}.get(n, f"chosen ({n})"), "created_at": at(made if tries > 1 else ready * (s >= ready)), "started_at": at(s), "completed_at": at(s + took), "conclusion": "success", "run_attempt": tries}  # noqa: E731
                                    for n, (s, took) in enumerate(rows)]
        asks = {"actions/runs/77": {"created_at": at(0)}, "actions/runs/77/attempts/1/jobs?per_page=100": {"jobs": jobs(rows, 1) if asked else []}}
        now = [(new or {}).get(n, row) for n, row in enumerate(rows)]
        out = io.StringIO()
        with contextlib.redirect_stdout(out):
            good = round_in_time(jobs(now, 2 if new else 1), collections.Counter(test_gate=9), lambda path: json.dumps(asks.get(path.split("/", 3)[-1], {})).encode(), {"GITHUB_REPOSITORY": "me/repo", "GITHUB_RUN_ID": "77"}, others)
        said = re.match(r"ROUND_TIME: (OK|WARN|FAIL) ([\d.]+) minutes by itself .*; ([\d.]+) minutes from the start to the last machine, [\d.]+ of them in line behind other rounds( or until it was started again)?; ", out.getvalue())
        return (good, said[1], float(said[2]), float(said[3]), bool(said[4])) if said else (good, out.getvalue())
    again = {8: (2312, 491)}, 2269, 60  # what that round was the second time; its plan waited 60 s for the base
    first, second, next_day, not_told = twice(AGAIN_633, others=60), twice(AGAIN_633, *again), twice(AGAIN_633, {8: (90043, 491)}, 90000, 60), twice(AGAIN_633, *again, asked=False)
    check("633 the first time", first == (True, "WARN", 11.6, 37.1, False), first)
    check("633 the one that was red started again: as long as its machines worked, not what lies between", second == (True, "WARN", 11.6, 46.7, True), second)
    check("633 started again the next day: the same", next_day[:3] == second[:3], next_day)
    check("633 nobody says how it was the first time: the one that ran again comes last", not_told[:3] == (True, "WARN", 13.0), not_told)
    whole = {n: (90000 + start, seconds) for n, (start, seconds) in enumerate(tuple(map(int, row.split("+"))) for row in AGAIN_633.split())}
    check("633 all of it started again: the same", twice(AGAIN_633, whole, 90000, 60)[:3] == first[:3], twice(AGAIN_633, whole, 90000, 60))
    long = "4+116 4+164 4+9 120+844 140+200"
    for what, got in (("the first time", twice(long)), ("another one is started again", twice(long, {4: (2010, 200)}, 2000)), ("that one is started again", twice("4+116 4+164 4+9 120+60 140+200", {3: (2010, 844)}, 2000))):
        check(f"633 a machine that works 14 minutes after a plan of two, {what}: red", got[:3] == (False, "FAIL", 16.0), got)
    before = mutant(pathlib.Path(__file__).parents[1] / "selftest.py", [('    if again:  # 6.1.0 (KI-633)', '    if False:  # 6.1.0 (KI-633)')], "ki633")
    now = round_in_time
    try:
        twice.__globals__["round_in_time"] = before.round_in_time if before else now
        killed("633 the time between the two counts as work", before and twice(AGAIN_633, *again)[:3] == (False, "FAIL", 46.7))
    finally:
        twice.__globals__["round_in_time"] = now
    wrong = lambda: [name for name, rows in ROUNDS_602.items() if told(rows) != wants[name]]  # noqa: E731
    keep = by_itself
    try:
        for what, other in (("the wait counts as before", lambda done, begun, others: (max(end for *_, end in done) - begun).total_seconds()),
                            ("its own jobs wait for nobody", lambda done, begun, others: max((end - start).total_seconds() for *_, start, end in done))):
            round_in_time.__globals__["by_itself"] = other
            killed(f"602 {what}", wrong())
    finally:
        round_in_time.__globals__["by_itself"] = keep


def test_b20_speed_what_a_group_looked_at(tmp):
    """KI-471: the files a group looked at, from what the system wrote down (strace)."""
    lines = '''10 access("/dw-selftest-group/test_a", F_OK) = -1 ENOENT (No such file or directory)
10 openat(AT_FDCWD</w>, "/r/tools/x.py", O_RDONLY|O_CLOEXEC) = 3</r/tools/x.py>
10 clone(child_stack=NULL, flags=SIGCHLD <unfinished ...>
11 chdir("/r/docs") = 0
10 <... clone resumed>) = 11
11 openat(AT_FDCWD</r/docs>, "07.md", O_RDONLY) = 3</r/docs/07.md>
11 newfstatat(AT_FDCWD</r/docs>, "../gone \\345\\261\\261.txt", 0x7ffc, 0) = -1 ENOENT (No such file or directory)
11 openat(AT_FDCWD</r/docs>, "/r/tools", O_RDONLY|O_NONBLOCK|O_CLOEXEC|O_DIRECTORY) = 3</r/tools>
11 openat(AT_FDCWD</r/docs>, "/r/.git/HEAD", O_RDONLY) = 3</r/.git/HEAD>
11 openat(AT_FDCWD</r/docs>, "/other/file", O_RDONLY) = 3</other/file>
11 openat(AT_FDCWD</r/docs>, "/r/tools/__pycache__/x.pyc", O_RDONLY) = 3</r/tools/__pycache__/x.pyc>
12 access("/dw-selftest-group/test_b", F_OK) = -1 ENOENT (No such file or directory)
12 stat("/r/.git", 0x7ffc) = 0
'''.splitlines()
    found = trace_looks(lines, pathlib.PurePosixPath("/r"), "/w") if os.name != "nt" else None
    if found is None:  # the paths of a trace are those of Linux
        import ntpath
        import posixpath
        os.path = posixpath
        try:
            found = trace_looks(lines, pathlib.PurePosixPath("/r"), "/w")
        finally:
            os.path = ntpath
    check("b20 471 files, a file that was not there, a listed folder, git", found.get("test_a") == {"tools/x.py", "docs", "docs/07.md", "gone 山.txt", "tools/", ".git/"}, found)
    check("b20 471 only whether git is there", found.get("test_b") == {".git"}, found)
    names, facts = [f"test_{n}" for n in range(20)], {f"test_{n}": [10, None] for n in range(20)}
    check("b20 472 the table of times fits: quiet", times_old(names, facts, [(9, name) for name in names]) is None)
    check("b20 472 groups that were never measured", "TIMES_OLD 2 of 20" in str(times_old(names, dict(list(facts.items())[2:]), [(9, name) for name in names])))
    check("b20 472 the time is elsewhere now", "of the time is in other groups" in str(times_old(names, facts, [(200 if n < 2 else 2, name) for n, name in enumerate(names)])))


def test_b20_speed_the_two_workflows(tmp):
    """KI-471, KI-499: every push runs exactly one of them; a release round runs everything or what its plan chose, and what it chose is counted."""
    folder = TOOLS.parent / ".github" / "workflows"
    flow, whole = ((folder / name).read_text(encoding="utf-8") for name in ("try.yml", "selftest.yml"))

    def wrong(flow, whole):
        jobs = {text: dict(re.findall(r"^  ([\w-]+):[ \t]*\n((?:(?:    .*|[ \t]*|  #.*)\n)+)", text.split("\njobs:\n", 1)[1] + "\n", re.M)) for text in (flow, whole)}
        out = [f"{name}: no time limit" for text in jobs for name, job in jobs[text].items() if not re.search(r"^    timeout-minutes: \d+", job, re.M)]
        out += ["an action without a commit" for text in jobs for use in re.findall(r"uses: (\S+)", text) if not re.search(r"@[0-9a-f]{40}$", use)]
        out += ["a newer push does not end the older run" for text in jobs if "\nconcurrency:" not in text or "cancel-in-progress: " not in text]
        ignored, wanted = (re.search(rf"^    {key}: \[(.*)\]", text, re.M) for key, text in (("branches-ignore", flow), ("branches", whole)))
        out += [] if ignored and wanted and {x.strip(' "') for x in wanted.group(1).split(",")} | {"gh-pages"} == {x.strip(' "') for x in ignored.group(1).split(",")} == {"main", "candidate/**", "gh-pages"} else ["a branch runs both or none"]
        out += ["a release leaves groups out"] * ("--pick" in whole or "--only" in whole or "--cloud-plan" in whole or "--release-plan" not in whole) + ["main ends its own runs"] * ("github.ref != 'refs/heads/main'" not in whole)
        for name, job in jobs[whole].items():  # each job of a release round: what always runs, what runs when nothing was left out, what the plan chose
            mode = (re.search(r"^    if: \$\{\{ !cancelled\(\) && needs\.plan\.outputs\.mode == '(\w*)'", job, re.M) or [None, None])[1]
            right = None if name in ("plan", "fast", "gitleaks") else "chosen" if name in ("chosen-windows", "chosen-linux", "counted") else ""
            out += [f"{name}: runs in the wrong round"] * (mode != right)
        for system in ("windows", "linux"):
            job = jobs[whole].get(f"chosen-{system}", "")
            out += [] if "PLAN: ${{ matrix.plan }}" in job and "python-version: ${{ matrix.pythons }}" in job and f"name: chosen-{system} (${{{{ matrix.part }}}})\n" in job and f"include: ${{{{ fromJSON(needs.plan.outputs.{system} " in job and f"--release-part {system} ${{{{ matrix.part }}}}" in job \
                and "new tests" in job and f"PLAN_{system.upper()}: ${{{{ needs.plan.outputs.plan_{system} }}}}" in jobs[whole].get("counted", "") else [f"a release does not run or count what its plan chose for {system}"]
        out += [] if re.search(r"^    needs: \[fast, plan, chosen-windows, chosen-linux\]", jobs[whole].get("counted", ""), re.M) else ["the count does not wait"]
        for text in (flow, whole):  # KI-513: told early, and nobody waits for it but the last job (KI-561)
            out += [] if "selftest.py --fast --jobs 4 --shuffle ${{ github.run_id }}\n" in jobs[text].get("fast", "") and not any(re.search(r"^    needs: .*\bfast\b", job, re.M) for name, job in jobs[text].items() if name != "counted") and "--fast" not in jobs[text].get("plan", "") else ["the machines wait for the fast groups, or nobody runs them"]
        parts, of = re.search(r"^        part: \[([\d, ]+)\]", jobs[whole].get("kept", ""), re.M), re.search(r"--old-tests .*--part \$\{\{ matrix\.part \}\}/(\d+)", jobs[whole].get("kept", ""))
        out += [] if parts and of and [int(x) for x in parts[1].split(",")] == list(range(1, int(of[1]) + 1)) else ["old tests that no machine runs"]
        out += [] if re.search(r"- name: new tests, [^\n]*\n +if: [^\n]*outputs\.shown != ''", jobs[whole].get("plan", "")) else ["release.py finds no proof on main"]
        out += [] if "EVERYTHING: ${{ inputs.everything }}\n" in jobs[whole].get("plan", "") and re.search(r"^  workflow_dispatch:.*\n    inputs:\n      everything:\n", whole, re.M) else ["nobody can ask for everything"]
        out += [] if re.findall(r"--looks-at", whole) and "'2') || '--looks-at'" in whole and "--old-tests --jobs 4 --looks-at" in whole else ["nobody writes down what the groups look at"]
        for system in ("windows", "linux"):
            job = jobs[flow].get(system, "")
            out += [] if f"needs.plan.outputs.pick_{system}" in job and f"fromJSON(needs.plan.outputs.{system})" in job and '--part ${{ matrix.part }} "--pick=$PICK"' in job else [f"{system} does not run what the plan says"]
        return out
    check("b20 471 the workflows", not wrong(flow, whole), wrong(flow, whole))
    for what, at, old, new in (("no time limit", 0, "    timeout-minutes: 20\n", ""), ("an action by its tag", 0, "@3d3c42e5aac5ba805825da76410c181273ba90b1", "@v7"), ("old runs go on", 1, "\nconcurrency:", "\nno:"),
                               ("a branch nobody tests", 0, '"candidate/**", ', '"candidate/**", "try/**", '), ("both on main", 0, "[main, ", "["), ("a part of the plan is lost", 0, "$PICK\"", "all\""),
                               ("a release leaves out what nobody planned", 1, "--jobs 4 --without-git", "--jobs 4 --without-git --pick=+gate"),
                               ("the whole suite beside the chosen part", 1, "&& needs.plan.outputs.mode == '' }}", "}}"), ("nothing runs when the plan gave no answer", 1, "needs.plan.outputs.mode == '' }}", "needs.plan.outputs.mode == 'whole' }}"),
                               ("the count reads another plan", 1, "PLAN_LINUX: ${{ needs.plan.outputs.plan_linux }}", "PLAN_LINUX: ${{ needs.plan.outputs.plan_windows }}"), ("a part of the old tests is on no machine", 1, "part: [1, 2, 3]", "part: [1, 2]"), ("the machines wait for the fast groups", 0, "    needs: plan\n", "    needs: [plan, fast]\n"), ("nobody runs the fast groups", 1, "--fast", "--quick"), ("a machine waits for the fast groups", 1, "    needs: plan\n", "    needs: [plan, fast]\n"), ("the count does not wait for the fast groups", 1, "needs: [fast, plan, ", "needs: [plan, "),
                               ("a machine does another one's part", 1, "PLAN: ${{ matrix.plan }}", "PLAN: ${{ needs.plan.outputs.plan_windows }}"), ("a machine without its Python", 1, "${{ matrix.pythons }}", "3.12"), ("nobody can ask for everything", 1, "inputs.everything }}", "inputs.all }}"), ("a green check without its proof", 1, "- name: new tests, shown", "- name: shown")):
        texts = [flow, whole]
        changed = texts[at].replace(old, new, 1)
        was = texts[at] != changed
        texts[at] = changed
        killed(f"b20 471 workflows: {what}", was and wrong(*texts))


def test_b20_498_an_old_test_that_fails_by_chance(tmp):
    """KI-498: a check of the previous release that fails by chance is explained only while our own test of the same thing passes; and what an old
    test looked at is written down with its result (KI-499)."""
    repo = f502_tier_repo(pathlib.Path(tmp) / "b20_498")
    suite = repo / "tools" / "selftest.py"
    text = suite.read_text(encoding="utf-8")
    row = {"kind": "old test", "name": "test_zz_alpha", "checks": ["zz alpha by chance"], "because": "the threads meet or not", "by": "test_zz_beta"}
    f502_write(repo, {"VERSION": "1.0.0\n", "tools/gate_check.py": P419_GATE, "tools/samples/orders/a.md": P419_ORDER,
                      "tools/selftest.py": text.replace('    check("zz alpha"', '    check("zz alpha by chance", not (TOOLS / "unlucky.txt").is_file())\n    check("zz alpha"')})
    subprocess.run(["git", "-C", str(repo), "add", "-A"], check=True, capture_output=True)
    b20_git(repo, "commit", "-qm", "old")
    b20_git(repo, "tag", "v1.0.0")
    f502_write(repo, {"tools/selftest.py": text, "tools/unlucky.txt": "x", "tools/KEPT.json": json.dumps({"schema": "dw-kept/1", "from": "1.0.0", "rows": [row]})})
    ask = lambda *more: b20_regress("--kept", "v1.0.0", "--repo", repo, "--old-tests", "--dealt", "--only", "test_zz_alpha", *more)  # noqa: E731
    code, said = ask()
    check("b20 498 our own test passes: explained, and it says so", code == 0 and "instead: test_zz_beta exit=0" in said and "explained=1" in said, said[-900:])
    suite.write_text(text.replace('    check("zz beta"', '    check("zz beta is broken", False)\n    check("zz beta"'), encoding="utf-8")
    code, said = ask()
    check("b20 498 our own test is red too: a real step back stays red", code == 1 and "instead: test_zz_beta exit=1" in said and "FAIL test_zz_alpha" in said, said[-900:])
    suite.write_text(text, encoding="utf-8")
    regress, today = load_tool_240("regress_all"), datetime.date(2026, 5, 20)
    line = lambda key="k", days=0, name="test_a": regress.side_line(name, key, ([["g", "door.py", "[]", 2]], {"b", "a"}, (today - datetime.timedelta(days)).isoformat()))[len("OLD_SIDE "):]  # noqa: E731
    sides = tmp / "sides.jsonl"

    def known(module, *lines):
        sides.write_text("\n".join(lines) + "\n", encoding="utf-8")
        return module.sides_known(str(sides), "k", today)
    check("ki561 what the old tools did is read back as it was", known(regress, line()) == {"test_a": ([["g", "door.py", "[]", 2]], {"a", "b"}, "2026-05-20")} and regress.sides_known(None, "k", today) == {}, known(regress, line()))
    bad = {"of other tools": line("other"), "of three weeks ago": line(days=21), "of tomorrow": line(days=-1), "cut short": line()[:-30], "without its data": '{"name": "test_a", "key": "k", "made": "2026-05-20"}'}
    check("ki561 an answer that cannot be trusted is none", not any(known(regress, text_) for text_ in bad.values()), {what: known(regress, text_) for what, text_ in bad.items()})
    ends = {next(days for days in range(30) if not known(regress, line(days=days, name=f"test_{n}"))) for n in range(40)}
    check("ki561 they do not all end on one day", min(ends) >= 8 and max(ends) <= 21 and len(ends) > 6, ends)
    trees = {"tools/a.py": b"1", "VERSION": b"1"}
    check("ki561 any other file of the earlier version is another key", len({regress.side_key(tree) for tree in (trees, {**trees, "VERSION": b"2"}, {"VERSION": b"1"})}) == 3 and regress.side_key(trees) == regress.side_key(dict(reversed(trees.items()))))
    module = mutant(TOOLS / "regress_all.py", [('if row["key"] == key and 0 <=', "if 0 <=")], "ki561_any")
    if module is not None:
        killed("ki561 the answers of other tools are used", known(module, bad["of other tools"]))
    if os.name == "nt":
        code, said = ask("--looks-at")
        check("b20 499 what an old test looks at needs Linux", code == 2 and "NOT_CHECKED" in said, said)
        return
    place = tmp / "bin"
    place.mkdir()
    (place / "strace").write_text('''#!/bin/sh
while [ "$1" != "-o" ]; do shift; done
echo "7 execve(\\"/usr/bin/python3\\", [], 0x7ffc) = 0" > "$2"
echo "7 openat(AT_FDCWD<$PWD>, \\"adapters\\", O_RDONLY) = -1 ENOENT" >> "$2"
echo "7 access(\\"/dw-selftest-group/test_zz_alpha\\", F_OK) = -1 ENOENT" >> "$2"
echo "7 openat(AT_FDCWD<$PWD>, \\"tools/alpha.py\\", O_RDONLY) = 3<$PWD/tools/alpha.py>" >> "$2"
shift 2
exec "$@"
''', encoding="utf-8")
    (place / "strace").chmod(0o755)
    with env_patch({"PATH": f"{place}{os.pathsep}{os.environ.get('PATH', '')}"}):
        code, said = ask("--looks-at")
    rows = log_lines(said, "OLD_SEEN")
    check("b20 499 what an old test looked at stands beside its result", code == 0 and [(r["name"], r["state"], r["from"], r["looks"]) for r in rows] == [("test_zz_alpha", "EXPLAINED", "v1.0.0", ["tools/alpha.py"])], (rows, said[-900:]))
    check("b20 513 it met nothing that differs: the old tools are not run", "OLD_TOOLS_TOO 0 of 1" in said, said[-900:])
    (place / "strace").write_text((place / "strace").read_text(encoding="utf-8").replace("adapters", "tools/unlucky.txt"), encoding="utf-8")  # before the mark of the group

    def both(module):
        out = io.StringIO()
        with env_patch({"PATH": f"{place}{os.pathsep}{os.environ.get('PATH', '')}"}), contextlib.redirect_stdout(out):
            module.main(["--kept", "v1.0.0", "--repo", str(repo), "--old-tests", "--only", "test_zz_alpha", "--looks-at"])
        return "OLD_TOOLS_TOO 1 of 1" in out.getvalue() and "tools/unlucky.txt 1" in out.getvalue()
    check("b20 513 it met a file only one of them has: both are run", both(load_tool_240("regress_all")))
    counting = place / "strace"
    counting.write_text(counting.read_text(encoding="utf-8").replace("#!/bin/sh\n", f"#!/bin/sh\necho x >> '{tmp}/started'\n"), encoding="utf-8")

    def runs(*more):
        (tmp / "started").write_text("", encoding="utf-8")
        with env_patch({"PATH": f"{place}{os.pathsep}{os.environ.get('PATH', '')}"}):
            code, said = ask("--looks-at", *more)
        return code, said, (tmp / "started").read_text(encoding="utf-8").count("x")
    suite.write_text(text.replace('    check("zz beta"', '    check("zz beta is broken", False)\n    check("zz beta"'), encoding="utf-8")
    first = runs()
    rows = log_lines(first[1], "OLD_SIDE")
    sides.write_text("".join(json.dumps(row) + "\n" for row in rows), encoding="utf-8")
    second = runs("--old-side", sides)
    same = lambda said: [line for line in said.splitlines() if not line.startswith(("OLD_TOOLS_TOO", "OLD_SEEN"))]  # noqa: E731
    check("ki561 what the old tools did in an earlier round is not asked again, and the answer is the same", [row["name"] for row in rows] == ["test_zz_alpha"] and (first[2], second[2]) == (2, 1)
          and first[0] == second[0] == 1 and same(first[1]) == same(second[1]) and "1 known from an earlier round" in second[1], (first[2], second[2], len(rows), second[1][-900:]))
    suite.write_text(text, encoding="utf-8")
    for what, old, new in (("whatever it met", "if every and not other:", "if every:"), ("only since the mark", "for paths in found.values() for path in paths}, found.get(name)", "for path in found.get(name, ())}, found.get(name)")):
        module = mutant(TOOLS / "regress_all.py", [(old, new)], "b20_513")
        if module is not None:
            killed(f"b20 513 the old tools are left out: {what}", not both(module))


def test_b20_516_a_call_answered_in_the_process_is_compared(tmp):
    """KI-516: the self-test answers most calls of a tool without a process of their own; the comparison of two versions saw none of those and still
    said that nothing got looser."""
    repo = f502_tier_repo(pathlib.Path(tmp) / "b20_516")
    suite = repo / "tools" / "selftest.py"
    door = "import sys\nprint('{\"decision\": \"block\"}' if 'open' in sys.stdin.read() + ' '.join(sys.argv[1:]) else 'fine')\n"
    ask_ = """    for args, given in ((["--say", "open"], ""), ([], "open"), (["--say", "shut"], "")):
        subprocess.run([sys.executable, "-I", "-X", "utf8", str(TOOLS / "door.py"), *args], input=given, capture_output=True, encoding="utf-8")
"""
    f502_write(repo, {"VERSION": "1.0.0\n", "tools/door.py": door, "tools/gate_check.py": P419_GATE, "tools/samples/orders/a.md": P419_ORDER,
                      "tools/selftest.py": suite.read_text(encoding="utf-8").replace('    check("zz alpha"', ask_ + '    check("zz alpha"')})
    subprocess.run(["git", "-C", str(repo), "add", "-A"], check=True, capture_output=True)
    b20_git(repo, "commit", "-qm", "old")
    b20_git(repo, "tag", "v1.0.0")
    ask = lambda tool=TOOLS / "regress_all.py": (lambda done: (done.returncode, done.stdout))(subprocess.run(  # noqa: E731
        [sys.executable, "-I", "-X", "utf8", str(tool), "--kept", "v1.0.0", "--repo", str(repo), "--old-tests", "--only", "test_zz_alpha"], stdin=subprocess.DEVNULL, capture_output=True, encoding="utf-8"))
    code, said = ask()
    check("b20 516 the same tool: each call is seen", code == 0 and "FOUNDATION: PASS from=v1.0.0 stopped_by_old=2 stopped_by_new=2 let_through=0" in said and "passed_by_old=1" in said and "not_seen=0" in said, said[-900:])
    f502_write(repo, {"tools/door.py": door.replace("sys.stdin.read() + ", "")})
    code, said = ask()
    check("b20 516 one that is let through now is named", code == 1 and "stopped_by_old=2 stopped_by_new=1 let_through=1" in said and "FAIL LOOSER test_zz_alpha door.py" in said, said[-900:])
    f502_write(repo, {"tools/door.py": door})
    text = (TOOLS / "regress_all.py").read_text(encoding="utf-8")
    for what, old, new, bad in (("nobody listens", 'if callable(suite_names.get("answer")):', "if False:", lambda code, said: code == 1 and "FAIL NOT_SEEN test_zz_alpha" in said and "3 calls in its own process, 0 written down" in said),
                                ("nobody listens and nobody counts", 'if callable(suite_names.get("answer")):', "if False:", lambda code, said: code == 2 and "stopped_by_old=0" in said and "FOUNDATION: NOT_COMPARED" in said)):
        changed = text.replace(old, new)
        if "counts" in what:
            changed = changed.replace("if answered and noted < int(answered[1]):", "if False:")
        loose = tmp / f"regress_{len(what)}" / "regress_all.py"
        f502_write(loose.parent, {loose.name: changed})
        for path in ("selftest.py", "_runtime.py", "variant_info.py"):
            shutil.copy2(TOOLS / path, loose.parent / path)
        code, said = ask(loose)
        check(f"b20 516 {what}", changed != text and text.count(old) == 1 and bad(code, said), (code, said[-900:]))


def test_b20_525_nothing_compared_is_no_pass(tmp):
    """KI-525: one group of the previous release, run by hand, said FOUNDATION: PASS after a comparison of nothing. Some groups call no tool; of others
    the calls were not recognized, for their folder has a name made up at each run."""
    repo = f502_tier_repo(pathlib.Path(tmp) / "b20_525")
    suite = repo / "tools" / "selftest.py"
    door = "import sys\nprint('{\"decision\": \"block\"}' if 'open' in sys.argv else 'fine')\n"
    ask_ = """    import uuid
    place = tempfile.mkdtemp(prefix="g_", dir=tempfile.mkdtemp())
    for word in ("open", "shut"):
        subprocess.run([sys.executable, "-I", "-X", "utf8", str(TOOLS / "door.py"), word, place + "/a", str(uuid.uuid4())], capture_output=True, encoding="utf-8")
"""
    f502_write(repo, {"VERSION": "1.0.0\n", "tools/door.py": door, "tools/gate_check.py": P419_GATE, "tools/samples/orders/a.md": P419_ORDER,
                      "tools/selftest.py": suite.read_text(encoding="utf-8").replace('    check("zz alpha"', ask_ + '    check("zz alpha"')
                      .replace('    check("zz beta"', """    check("zz beta quotes a run", not (TOOLS / "other.txt").is_file(), "selftest: 1/1 passed; skipped=0")\n    check("zz beta\"""")})
    subprocess.run(["git", "-C", str(repo), "add", "-A"], check=True, capture_output=True)
    b20_git(repo, "commit", "-qm", "old")
    b20_git(repo, "tag", "v1.0.0")

    def ask(*more, module=load_tool_240("regress_all")):
        with contextlib.redirect_stdout(io.StringIO()) as out:
            code = module.main(["--kept", "v1.0.0", "--repo", str(repo), "--old-tests", "--only", *more])
        return code, out.getvalue()
    why = "NOTHING_TO_COMPARE it calls no tool of that version: test_zz_beta"
    code, said = ask("test_zz_beta")
    check("b20 525 nothing compared: it says so, and it is no pass", code == 2 and "FOUNDATION: NOT_COMPARED 沒有比到" in said and why in said and "FOUNDATION: PASS" not in said, (code, said[-900:]))
    code, said = ask("test_zz_beta", "--dealt")
    check("b20 525 a machine that got only such groups: the reason stands in the log, and it is not red", code == 0 and "FOUNDATION: NOT_COMPARED 沒有比到" in said and why in said, (code, said[-900:]))
    code, said = ask("test_zz_alpha", "test_zz_beta")
    check("b20 525 the calls of a made-up folder are compared, and a group without any is named", code == 0 and "FOUNDATION: PASS from=v1.0.0 stopped_by_old=1 stopped_by_new=1" in said
          and "not_compared=0; passed_by_old=1" in said and why in said, (code, said[-900:]))
    module = mutant(TOOLS / "regress_all.py", [("nothing_at_all = not failed and not caught[0] + passed[0]", "nothing_at_all = False")], "b20_525")
    if module is not None:
        killed("b20 525 the verdict", ask("test_zz_beta", module=module)[0] == 0)
    loose, text = tmp / "regress_525" / "regress_all.py", (TOOLS / "regress_all.py").read_text(encoding="utf-8")  # a process of its own writes the calls down
    pattern = r"(?:[\\/]+(?:g|next_day)_[a-z0-9_]{8}(?![\w.-]))*"
    f502_write(loose.parent, {loose.name: text.replace(pattern, "")})
    for path in ("selftest.py", "_runtime.py", "variant_info.py"):
        shutil.copy2(TOOLS / path, loose.parent / path)
    done = subprocess.run([sys.executable, "-I", "-X", "utf8", str(loose), "--kept", "v1.0.0", "--repo", str(repo), "--old-tests", "--only", "test_zz_alpha"], stdin=subprocess.DEVNULL, capture_output=True, encoding="utf-8")
    killed("b20 525 a made-up folder", text.count(pattern) == 1 and done.returncode == 2 and "and none of the calls is one of this version: test_zz_alpha" in done.stdout)
    f502_write(repo, {"tools/other.txt": "x"})
    code, said = ask("test_zz_beta")
    check("b20 525 an old test that fails and quotes a run that passed has failed", code == 1 and "FAIL test_zz_beta" in said, (code, said[-900:]))
    f502_write(repo, {"tools/door.py": door.replace("'open'", "'closed'")})
    code, said = ask("test_zz_alpha")
    check("b20 525 one of them that is let through now is named", code == 1 and "FAIL LOOSER test_zz_alpha door.py" in said, (code, said[-900:]))


def test_b20_505_the_old_tests_are_those_that_version_runs(tmp):
    """KI-505: which tests of the previous release run here: those its own full run has, none that only stands in a text, and none left out. They run in a
    folder whose name says nothing, since an old test reads what a tool prints."""
    regress = load_tool_240("regress_all")
    code = {f"tools/{p.relative_to(TOOLS).as_posix()}": p.read_bytes() for p in suite_files(TOOLS)}
    here = [name for name, (_, text) in group_texts(suite_source(TOOLS)).items() if text]
    check("b20 505 this very copy: the list is that of the full run", sorted(regress.old_groups(code)) == sorted(here), sorted(set(regress.old_groups(code)) ^ set(here))[:9])
    repo = f502_tier_repo(pathlib.Path(tmp) / "b20_505")
    suite = repo / "tools" / "selftest.py"
    text = suite.read_text(encoding="utf-8").replace('    check("zz alpha"', """    where = "/".join(pathlib.Path(tempfile.gettempdir()).parts[-2:])
    check("zz alpha the folder: " + where, re.fullmatch(r"dw_[0-9]+/[ab][0-9]+", where))
    check("zz alpha\"""", 1)
    ghost = '\nMADE_UP = """\ndef main():\n        guarded(test_zz_ghost, tmp)\n"""\n\n\ndef main('
    f502_write(repo, {"VERSION": "1.0.0\n", "tools/gate_check.py": P419_GATE, "tools/samples/orders/a.md": P419_ORDER, "tools/selftest.py": text.replace("\ndef main(", ghost, 1)})
    subprocess.run(["git", "-C", str(repo), "add", "-A"], check=True, capture_output=True)
    b20_git(repo, "commit", "-qm", "old")
    b20_git(repo, "tag", "v1.0.0")
    code, said = b20_regress("--kept", "v1.0.0", "--repo", repo)
    check("b20 505 before a push the earlier self-test is asked", code == 0 and "OLD_GROUPS 3 in v1.0.0: its self-test was asked about 4 names" in said, said[-900:])
    ran = []
    for part in ("1/2", "2/2"):
        code, said = b20_regress("--kept", "v1.0.0", "--repo", repo, "--old-tests", "--part", part)
        ran += re.findall(r"^\[\d+/\d+\] ok (test_\w+)", said, re.M)
        check(f"b20 505 part {part} is green", "KEPT_BEHAVIOUR: PASS" in said, said[-900:])
    check("b20 505 each old test once, the made-up one never", sorted(ran) == ["test_zz_alpha", "test_zz_beta", "test_zz_other"], ran)
    ask = "import importlib.util, os, sys; s = importlib.util.spec_from_file_location('r', sys.argv[1]); r = importlib.util.module_from_spec(s); s.loader.exec_module(r); " \
          "os.access = lambda path, how: print('MARK', path, flush=True); r.record(sys.argv[2], sys.argv[3], ['--only', 'test_zz_beta'])"
    said = subprocess.run([sys.executable, "-I", "-X", "utf8", "-c", ask, str(TOOLS / "regress_all.py"), str(repo / "calls.txt"), str(suite)], cwd=repo, stdin=subprocess.DEVNULL, capture_output=True, encoding="utf-8").stdout
    check("b20 505 what an old test looks at is counted from its start, not from that of the program", 0 <= said.find("MARK /dw-selftest-group/test_zz_beta") < said.find("ok test_zz_beta"), said[-500:])
    recorded_as_it_was(tmp / "b20_505_as")
    tree = regress.tree_of("v1.0.0", repo)
    names = regress.old_groups(tree)
    for what, wrong, word in (("a name in a text", [*names, "test_zz_ghost"], "old group test_zz_ghost: that version does not run it"),
                              ("one left out", names[1:], f"old group {names[0]}: that version runs it, and the list of its tests leaves it out")):
        module = mutant(TOOLS / "regress_all.py", [("    return list(dict.fromkeys(names))\n\n\ndef groups_asked", f"    return {wrong!r}\n\n\ndef groups_asked")], "b20_505")
        if module is not None:
            out = io.StringIO()
            with contextlib.redirect_stdout(out):
                code = module.main(["--kept", "v1.0.0", "--repo", str(repo)])
            killed(f"b20 505 the list: {what}", code == 1 and word in out.getvalue())


def recorded_as_it_was(folder):
    """KI-642: what an old test does is the same while it is written down. A suite that has leaves_a_run() of its own (6.1.0) keeps the run of a yes when the
    conversation is written anew; and the answer of a guard the test made up, let go or stopped by a hair, is not taken for one of the starter."""
    suite = f502_write(folder, {
        "tools/consent.py": "MARKED = 'mark'\n\n\ndef seal_of(session, made):\n    return 'S-1'\n\n\ndef seal(*a):\n    return 'S-2'\n\n\ndef ready(*a):\n    return None\n\n\n"
                            "def grant(message, words, cwd, talk):\n    return {'session': 's', 'transcript': talk}, {'id': 'G-1', 'action': {'text': 'x'}}\n",
        "made/hook_guard.py": "import json, sys, time\n\n\ndef main():\n    time.sleep(json.load(sys.stdin)['ready'])\n    print('{}')\n    return 0\n",
        "tools/hook_guard.py": "def main():\n    print('{}')\n    return 0\n",
        "tools/selftest.py": """import importlib.util, json, pathlib, subprocess, sys
TOOLS = pathlib.Path(__file__).resolve().parent


def load(path, name):
    spec = importlib.util.spec_from_file_location(name, path)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


load(TOOLS / "consent.py", "one")
changed, talk = TOOLS.parent / "changed.py", TOOLS.parent / "talk.jsonl"
changed.write_text((TOOLS / "consent.py").read_text(encoding="utf-8"), encoding="utf-8")
module = load(TOOLS / "regress_all.py", "two").leaves_a_run(load(changed, "three"))
talk.write_text("first\\n", encoding="utf-8")
module.grant("first", ["x"], ".", str(talk))
talk.write_text("first\\nsecond\\n", encoding="utf-8")
print("KEPT", "mark S-1" in talk.read_text(encoding="utf-8"))
for where, wait in (("made", 0), ("made", 60), ("tools", 0)):
    subprocess.run([sys.executable, "-I", "-X", "utf8", str(TOOLS.parent / where / "safe_hook_guard.py"), "--answer-by", "1" if wait else "60"],
                   input=json.dumps({"ready": wait, "tool_name": "Bash", "tool_input": {"command": "git push origin main"}}), capture_output=True, encoding="utf-8")
"""}) / "tools/selftest.py"
    for place, name in (("tools", "regress_all.py"), ("tools", "safe_hook_guard.py"), ("made", "safe_hook_guard.py")):
        shutil.copy(TOOLS / name, folder / place)

    def said(tool):
        (folder / "calls").write_bytes(b"")
        done = subprocess.run([sys.executable, "-I", "-X", "utf8", str(tool), "--record", str(folder / "calls"), str(suite)], cwd=folder, stdin=subprocess.DEVNULL, capture_output=True, encoding="utf-8")
        return "KEPT True" in done.stdout, [(json.loads(json.loads(line)[2])[1].count('"ready": 60'), json.loads(line)[3]) for line in (folder / "calls").read_text(encoding="utf-8").splitlines()], done.stderr[-500:]
    got = said(TOOLS / "regress_all.py")
    check("b20 642 the run of a yes is there after the conversation is written anew", got[0], got)
    check("b20 642 taken: what the starter says when the time is over, and the guard of this version; not the one made up", got[1] == [(1, 2), (0, 0)], got)
    text = (TOOLS / "regress_all.py").read_text(encoding="utf-8")
    for what, was, now, wrong in (("a list of its own", "            module.RUNS = RUNS  #", "            pass  #", lambda got: not got[0]),
                                  ("the made-up guard is taken", "return path.name == \"safe_hook_guard.py\" and", "return False and", lambda got: len(got[1]) == 3),
                                  ("the starter's own answer is not", " and not re.search(r\"\\[HOOK_(?:BUSY|ERROR)\\]\", said)", "", lambda got: got[1] == [(0, 0)])):
        if text.count(was) != 1:
            check(f"b20 642 {what}: the line to change is there", False, text.count(was))
            continue
        other = f502_write(folder / "other", {"regress_all.py": text.replace(was, now)}) / "regress_all.py"
        killed(f"b20 642 {what}", wrong(said(other)))


def test_b20_513_an_old_test_starts_ready_made(tmp):
    """KI-513: the suite of the previous release is compiled once for all the processes that run it, and only that very file; the old tools are left out
    for a test that met nothing else than there."""
    regress = load_tool_240("regress_all")
    suite = f502_write(tmp / "b20_513", {"tools/selftest.py": "import sys\nif __name__ == '__main__':\n    print('RAN', sys.argv[1:], __file__ == sys.argv[0], sys.modules['__main__'].__file__ == __file__)\n"}) / "tools" / "selftest.py"
    raw, ready = suite.read_bytes(), tmp / "b20_513" / "program"

    def said(program, tool=TOOLS / "regress_all.py"):
        return subprocess.run([sys.executable, "-I", "-X", "utf8", str(tool), "--record", str(tmp / "calls.txt"), str(suite), *(["--program", str(program)] if program else []), "--only", "x"],
                              stdin=subprocess.DEVNULL, capture_output=True, encoding="utf-8").stdout.strip()
    ready.write_bytes(regress.suite_program(raw, suite, in_pieces))
    want = "RAN ['--only', 'x'] True True"
    check("b20 513 the same start either way", said(None) == said(ready) == want, (said(None), said(ready)))
    import marshal
    other = marshal.loads(ready.read_bytes())
    ready.write_bytes(marshal.dumps([other[0], [compile("print('READY')", str(suite), "exec")]]))
    check("b20 513 the program made before is what runs", said(ready) == "READY", said(ready))
    ready.write_bytes(marshal.dumps(["0" * 64, [compile("print('READY')", str(suite), "exec")]]))
    check("b20 513 one made from another file is not used", said(ready) == want, said(ready))
    ticks = iter([5, 5, 5, 6])
    regress.time = types.SimpleNamespace(time_ns=lambda: next(ticks), sleep=lambda seconds: None)
    regress.tempfile = types.SimpleNamespace(gettempdir=lambda: str(tmp / "b20_513"))
    check("b20 513 two that begin at the same moment have a folder each", [regress.own_folder().name, regress.own_folder().name] == ["dw_5", "dw_6"])
    loose = tmp / "b20_513" / "regress_all.py"
    loose.write_text((TOOLS / "regress_all.py").read_text(encoding="utf-8").replace("    if digest != hashlib.sha256(suite.read_bytes()).hexdigest():", "    if not program:", 1), encoding="utf-8")
    killed("b20 513 the digest is not compared", said(ready, loose) != want)
    (tmp / "b20_513" / "many").write_bytes(marshal.dumps([other[0], [compile(text, str(suite), "exec") for text in (
        "def never_git(facts):\n    return {'real'}\n\n\ndef run_groups():\n    return never_git({})\n\n\ndef a_group():\n    return never_git({})\n", "print(run_groups(), a_group())")]]))
    check("b20 513 only the runner does without the list of the groups that never look for git", said(tmp / "b20_513" / "many") == "set() {'real'}", said(tmp / "b20_513" / "many"))
    for what, was, now, want_ in (("a file more", ["a/x.py"], ["a/x.py", "a/y.py"], {"a/"}), ("a folder more", ["a/x.py"], ["a/x.py", "b/c/y.py"], {"./", "b", "b/", "b/c", "b/c/"}), ("the same names", ["a/x.py"], ["a/x.py"], set())):
        check(f"b20 513 what a test sees of the folders: {what}", folder_changes(was, now) == want_, folder_changes(was, now))


def test_b20_513_a_traced_run_takes_the_next_group(tmp):
    """KI-513: --looks-at gives each traced process the next group nobody has taken; a group whose process ends, and a traced run that ends, cost their
    group and no other."""
    repo = f502_tier_repo(pathlib.Path(tmp) / "b20_513_looks")
    if os.name == "nt":
        code, out = f502_tier_run(repo, "--looks-at")
        return check("b20 513 Windows has nothing to trace with: it says so and runs no group", code == 1 and "--looks-at needs Linux and strace" in out and "[1/" not in out, (code, out[-500:]))
    suite = repo / "tools" / "selftest.py"
    text = suite.read_text(encoding="utf-8")
    f502_write(tmp / "b20_513_bin", {"strace": """#!/bin/sh
while [ "$1" != "-o" ]; do shift; done
echo '7 access("/dw-selftest-group/test_zz_other", F_OK) = -1 ENOENT' > "$2"
echo "7 openat(AT_FDCWD<$PWD>, \\"tools/alpha.py\\", O_RDONLY) = 3<$PWD/tools/alpha.py>" >> "$2"
shift 2
exec "$@"
"""})
    (tmp / "b20_513_bin" / "strace").chmod(0o755)

    def ran(beta, jobs="2"):
        suite.write_text(text.replace('    check("zz beta"', f"    {beta}\n" + '    check("zz beta"'), encoding="utf-8")
        with env_patch({"PATH": f"{tmp / 'b20_513_bin'}{os.pathsep}{os.environ.get('PATH', '')}"}):
            return f502_tier_run(repo, "--looks-at", "--jobs", jobs)
    code, out = ran("pass")
    check("b20 513 every group once, and what it looked at", code == 0 and "selftest: 3/3 passed" in out and 'LOOKS test_zz_other ["tools/alpha.py"]' in out, out[-900:])
    code, out = ran("os._exit(3)")
    check("b20 513 a group whose process ends", code == 1 and "test_zz_beta DIED" in out and "selftest: 2/3 passed" in out, out[-900:])
    code, out = ran("os.kill(os.getppid(), 9); os._exit(0)", "1")
    check("b20 513 the traced run ends: what is left is a failure too", code == 1 and "test_zz_beta DIED: its process ended" in out and "test_zz_other DIED: never ran" in out and "selftest: 1/3 passed" in out, out[-900:])


def b20_regress(*args):
    return run("regress_all.py", *args)


def test_b20_speed_where_a_merged_check_went(tmp):
    """KI-472: every check of the old test files is found again, or named."""
    a = "test('menu', () => {\n  assert.equal(menu.length, 12);\n  assert.ok(page.title);\n});\n"
    b = "test('shop', () => {\n  assert.ok(page.title);\n  expect(cart.total).toBe(30);\n});\n"
    repo = tmp / "merge"
    f502_write(repo, {"tests/a.test.js": a, "tests/b.test.js": b})
    subprocess.run(["git", "init", "-q", str(repo)], check=True, capture_output=True)
    b20_git(repo, "add", "-A")
    b20_git(repo, "commit", "-qm", "old")

    def merged(text, *more, name="tests/all.test.js"):
        for file in (repo / "tests").glob("*"):
            file.unlink()
        f502_write(repo, {name: text})
        return b20_regress("--tests-from", "HEAD", "--repo", repo, *more)
    both = a + b
    code, said = merged(both)
    check("b20 472 merged into one file, all kept", code == 0 and "moved 4" in said and "CHECK_MAP: OK" in said, said)
    for what, text, want in (("two copies became one", a + b.replace("  assert.ok(page.title);\n", ""), "2 -> 1"), ("one is gone", both.replace("  expect(cart.total).toBe(30);\n", ""), "| gone |"),
                             ("rewritten: the new one stands beside it", both.replace("menu.length, 12", "menu.length, menu.length"), "menu.length, menu.length"), ("skipped from now on", both.replace("test('shop'", "test.skip('shop'"), "skipped from now on")):
        code, said = merged(text)
        check(f"b20 472 {what}", code == 1 and want in said and "CHECK_MAP: WARN" in said, said)
    code, said = merged(both, "--tests", "nothing/*")
    check("b20 472 a pattern that finds nothing is not checked", code == 3 and "CHECK_MAP: NOT_CHECKED" in said, said)
    old, new, told = tmp / "old.xml", tmp / "new.tap", tmp / "moved.json"
    old.write_text("<testsuites><testsuite><testcase name='menu'/><testcase name='shop'/><testcase name='slow'><skipped/></testcase></testsuite></testsuites>", encoding="utf-8")
    new.write_text("TAP version 13\nok 1 - menu\nok 2 - slow # SKIP\n1..2\n", encoding="utf-8")
    code, said = merged(both, "--old-logs", old, "--new-logs", new)
    check("b20 472 written there but never run", code == 1 and "ran before, not now | the logs | shop" in said and "slow" not in said, said)
    told.write_text(json.dumps({"expect(cart.total).toBe(30)": "tests/all: the sum is compared with the list"}), encoding="utf-8")
    code, said = merged(both.replace("  expect(cart.total).toBe(30);\n", ""), "--moved", told)
    check("b20 472 somebody said where it went", code == 0 and "explained 1" in said, said)


def test_b20_speed_every_test_file_by_itself(tmp):
    """KI-472: times, shares, and only the files a change can reach - when the list of what they look at is proven."""
    repo, table = tmp / "each", tmp / "each" / "TESTS.json"
    f502_write(repo, {"src/a.py": "A = 1\n", "conf.json": '{"n": 1}', "docs/x.md": "x\n",
                      "tests/test_a.py": "import sys\nsys.path.insert(0, 'src')\nimport a\nassert a.A == 1\nprint('ok')\n", "tests/test_conf.py": "import json\nassert json.load(open('conf.json'))['n'] == 1\n",
                      "tests/test_scan.py": "import pathlib\nprint(len(list(pathlib.Path('.').rglob('*.md'))), 'files clean')\n"})
    subprocess.run(["git", "init", "-q", str(repo)], check=True, capture_output=True)
    each = lambda *more: b20_regress("--each", table, "--repo", repo, *more)  # noqa: E731
    code, said = each()
    check("b20 472 no command: nothing ran", code == 2 and "EACH: NOT_RUN" in said, said)
    code, said = each("--learn", "--jobs", "2", "--", sys.executable, "-B", "{file}")
    data = json.loads(table.read_text(encoding="utf-8")) if table.is_file() else {"tests": {}}
    check("b20 472 every file ran and has its time", code == 0 and "EACH: PASS files=3 of 3" in said and len(data["tests"]) == 3 and all("seconds" in row for row in data["tests"].values()), (said, data))
    for name, only in (("a", ["src/"]), ("conf", ["tests/test_conf.py"]), ("scan", ["src/"])):
        data["tests"][f"tests/test_{name}.py"]["only"] = only
    data["all_when"] = ["package.json"]
    table.write_text(json.dumps(data), encoding="utf-8")
    code, said = each("--learn")
    rows = json.loads(table.read_text(encoding="utf-8"))["tests"]
    check("b20 472 a list is used only when it is proven", code == 0 and [("holds" in rows[f"tests/test_{n}.py"]) for n in ("a", "conf", "scan")] == [True, False, False] and said.count("ONLY_NOT_PROVEN") == 2, (said, rows))
    b20_git(repo, "add", "-A")
    b20_git(repo, "commit", "-qm", "x")
    (repo / "docs" / "x.md").write_text("y\n", encoding="utf-8")
    code, said = each("--changed", "HEAD")
    check("b20 472 the proven one stays out, by name", code == 0 and "files=2 of 3" in said and "NOT_RUN_HERE 1: tests/test_a.py" in said, said)
    (repo / "src" / "a.py").write_text("A = 2\n", encoding="utf-8")
    code, said = each("--changed", "HEAD")
    check("b20 472 a broken file turns the short run red", code == 1 and re.search(r"FAIL +[\d.]+s tests/test_a\.py", said) and "EACH: FAIL" in said, said)
    f502_write(repo, {"package.json": "{}"})
    code, said = each("--changed", "HEAD")
    check("b20 472 a file that changes everything: all", "files=3 of 3" in said and "package.json" in said, said)
    check("b20 472 a commit nobody knows: all", "files=3 of 3" in each("--changed", "no-such")[1], said)
    parts = [re.findall(r"^(?:OK|FAIL) +[\d.]+s (\S+)", each("--part", f"{k}/2")[1], re.M) for k in (1, 2)]
    check("b20 472 the parts are the whole", sorted(sum(parts, [])) == sorted(rows) and all(parts), parts)


def test_b20_speed_a_long_file_in_pieces(tmp):
    """KI-472: this file read in pieces is the same as in one, line numbers too; a cut inside a text is noticed; a worker starts from it."""
    import ast
    text = "'''A module.'''\nimport os\n\n\n@staticmethod\ndef a():\n    return f'{1}'\n\n\ndef b():\n    return '''\n\ndef not_one():\n    x\n'''\n\n\nclass Kind:\n    pass\n\n\nif os:\n    D = 1\nelse:\n    D = 2\n\n\ndef e():\n    pass\n" * 3
    show = lambda trees: [ast.dump(node, include_attributes=True) for tree in trees for node in tree.body]  # noqa: E731
    pieces = in_pieces(text, 20)
    check("b20 472 pieces are the whole", len(pieces) > 5 and show(tree for _, tree in pieces) == show([ast.parse(text)]), len(pieces))
    broken = False
    try:
        in_pieces(text + "def (:\n", 20)
    except SyntaxError:
        broken = True
    check("b20 472 a mistake in the file stays one", broken)
    code = STARTER.format(__import__("inspect").getsource(in_pieces))
    f502_write(tmp, {"long.py": "'''Doc.'''\nimport sys\n\n\ndef where():\n    raise ValueError(__file__)\n\n\n" + "def pad():\n    return 1\n\n\n" * 9000 + "print(__name__, __doc__, sys.argv[1:], __file__ == sys.argv[0])\nwhere()\n"})
    done = subprocess.run([sys.executable, "-I", "-X", "utf8", "-c", code, str(tmp / "long.py"), "--worker"], capture_output=True, encoding="utf-8", stdin=subprocess.DEVNULL)
    check("b20 472 a start in pieces is a start", "__main__ Doc. ['--worker'] True" in done.stdout and 'long.py", line 6, in where' in done.stderr, (done.stdout, done.stderr))


def test_b20_492_a_release_does_not_repeat_what_the_cloud_ran(tmp):
    """KI-492: release.py takes the repeated runs of the new tests from GitHub only when the newest finished run of this very commit is green and had them."""
    flow = "      - run: python tools/regress_all.py --new --count 2 --since previous\n"
    repo, sha = tmp / "b20_492", "a" * 40
    b20_suite_repo(repo)
    whole = [{"name": "x", "steps": [{"name": "Set up", "conclusion": "success"}, {"name": "new tests, 2 more runs", "conclusion": "success"}]}]

    def asked(module, runs, jobs=whole, text=flow, code=0, gh="gh"):
        def fake(args, *rest, **more):
            found = {"list": runs, "view": {"jobs": jobs}}[args[2]]
            return types.SimpleNamespace(returncode=code, stdout=found if isinstance(found, str) else json.dumps(found), stderr="")
        job = module.Release(repo, {**module.DEFAULTS, "remote": "gh", "branch": "main", "gh_repo": "me/x"}, False, False, None)
        job.target, job.at_head, module.run = sha, lambda name: text, fake
        module.shutil = types.SimpleNamespace(which=lambda name: gh)
        return job.cloud_regress()

    def one(number=5, status="completed", conclusion="success", head=sha):
        return {"databaseId": number, "status": status, "conclusion": conclusion, "headSha": head}
    red = [{"name": "x", "steps": [{"name": "new tests, 2 more runs", "conclusion": "failure"}]}]
    left = [{"name": "plan", "steps": [{"name": "new tests, shown by round ", "conclusion": "skipped"}]}]
    no = (("no run", [], {}), ("still running", [one(status="in_progress", conclusion="")], {}), ("a red run", [one(conclusion="failure")], {}),
          ("another commit", [one(head="b" * 40)], {}), ("green, and red after it", [one(), one(6, conclusion="failure")], {}),
          ("green, then red, and one that runs", [one(), one(6, conclusion="failure"), one(7, "queued", "")], {}), ("green, then cancelled", [one(), one(6, conclusion="cancelled")], {}),
          ("the runs were left out", [one()], {"jobs": [{"name": "x", "steps": []}]}), ("one of them not green", [one()], {"jobs": whole + red}), ("every such step was skipped", [one()], {"jobs": left}),
          ("one more run only", [one()], {"text": flow.replace("2 --since", "1 --since")}), ("only a comment says so", [one()], {"text": "# " + flow}),
          ("no workflow", [one()], {"text": None}), ("no gh", [one()], {"gh": None}), ("gh fails", [one()], {"code": 1}), ("not JSON", "x", {}))
    module = mutant(TOOLS / "release.py", [], "release_b20_492")
    check("b20 492: a green run of this commit with the repeated tests is taken", "GitHub run 5 " in (asked(module, [one()]) or ""))
    check("b20 499: a step that a round does not need is skipped, the others are the proof", "in 1 jobs" in (asked(module, [one()], jobs=whole + left) or ""))
    check("b20 502: the round of the push to main has not ended: the green one before it is the proof",
          all("GitHub run 5 " in (asked(module, [one(6, status, ""), one()]) or "") for status in ("queued", "in_progress")))
    for label, runs, more in no:
        check(f"b20 492: {label}: the tests run here", asked(module, runs, **more) is None)


def test_b20_502_what_can_stop_a_release_stops_it_before_the_push(tmp):
    """KI-502, KI-500: with no green round on GitHub the release says what would run on this computer and stops, dry run too; and a git without a
    name, no gh, or a local tag elsewhere stop it before anything outside has changed."""
    r, old = "release.py", rg410_entry("test_ki_908_old", added="1.0.0")
    work, cfg = ki004_release_repo(tmp, "b20_502_new", [rg410_entry("test_ki_900_good"), old])
    main = lambda repo: git_said(repo, "ls-remote", "origin", "refs/heads/main", "refs/tags/v1.1.0")  # noqa: E731
    before = main(work)
    for how in ((), ("--execute",)):
        expect(f"b20 502 no green round{' and --execute' * bool(how)}: it says what would run here, and stops", r, 1, "--repo", work, *cfg, *how,
               says=["3 runs of 1 new test(s) (added after 1.0.0) would run on this computer", "--tests-here", "RELEASE: FAIL"])
    check("b20 502 nothing went out", main(work) == before, main(work))
    work, cfg = ki004_release_repo(tmp, "b20_502_old", [old])
    expect("b20 502 nothing new: nothing to ask", r, 0, "--repo", work, *cfg, says="RELEASE: DRY_RUN")
    before, empty = main(work), tmp / "b20_502_gitconfig"
    empty.write_text("[user]\n\tuseConfigOnly = true\n", encoding="utf-8")
    nobody = {"GIT_CONFIG_GLOBAL": str(empty), "GIT_CONFIG_NOSYSTEM": "1"}, ("EMAIL", *(f"GIT_{who}_{what}" for who in ("AUTHOR", "COMMITTER") for what in ("NAME", "EMAIL")))
    module = mutant(TOOLS / r, [("                job.rehearse(version)\n", "                pass\n")], "release_b20_502")
    for what, prepare, said in (("git has no name", ("config", "--unset", "user.email"), "git has no name and email here"),
                                ("a local tag elsewhere", ("tag", "v1.1.0", "HEAD~1"), "a local tag v1.1.0 points at")):
        b20_git(work, *prepare)
        with env_patch(*nobody):
            for how in ((), ("--execute",)):
                expect(f"b20 502 {what}{' and --execute' * bool(how)}: stops", r, 1, "--repo", work, *cfg, *how, says=[said, "RELEASE: FAIL"])
            check(f"b20 502 {what}: nothing went out", main(work) == before, main(work))
        b20_git(work, "config", "user.email", "selftest@example.invalid")
    with env_patch(*nobody):
        out = ki004_mutant_out(module, ["--repo", work, *cfg, "--execute"])
    killed("b20 502 without the rehearsal the branch is public before it stops", main(work) != before and "RELEASE: FAIL" in out)


def test_b20_508_a_release_takes_the_whole_self_test_from_the_cloud(tmp):
    """KI-508: the self-test step ran DW's whole self-test on the user's computer although GitHub had run it for the same commit. It takes the newest finished
    round of this commit when that is green and whole, asks GitHub once for both steps, and else stops; a project's own command runs as before."""
    flow, repo, sha = "      - run: python tools/regress_all.py --new --count 2 --since previous\n", tmp / "b20_508", "a" * 40
    b20_suite_repo(repo)
    f502_write(repo, {"tools/regress_all.py": "", "tools/selftest.py": "print('selftest: 9/9 passed; skipped=0')\n", "tools/own.py": "print('12 passed')\n"})
    job_of = lambda *names, end="success", step="new tests, 2 more runs": [{"name": n, "conclusion": end, "steps": [{"name": step, "conclusion": end}]} for n in names]  # noqa: E731
    whole = job_of("selftest (3.9, 1)", "selftest-linux (3.9, 1)", "selftest-without-git", "selftest-linux-without-git", "selftest-new (3.9, 1/2)")

    def went(module, runs, jobs=whole, command=None, here=False, gh="gh", code=0, text=flow):
        """(OK, STOP or HERE when it ran on this computer; what it said; how often GitHub was asked)"""
        asked, ran, said = [], [], []

        def fake(args, *rest, **more):
            if args[0] != "gh":
                ran.append(args)
                return types.SimpleNamespace(returncode=0, stdout="selftest: 9/9 passed; skipped=0\n", stderr="")
            asked.append(args[2])
            return types.SimpleNamespace(returncode=code, stdout=json.dumps({"list": runs, "view": {"jobs": jobs}}[args[2]]), stderr="")
        job = module.Release(repo, {**module.DEFAULTS, "remote": "gh", "branch": "main", "gh_repo": "me/x", **({"selftest": command} if command else {})}, False, False, None)
        job.target, job.at_head, job.step, job.tests_here, module.run = sha, lambda name: text, lambda *a: said.append(" ".join(a)), here, fake
        module.shutil = types.SimpleNamespace(which=lambda name: gh)
        job.cloud_regress()
        try:
            job.selftest()
        except module.Stop as stop:
            return "STOP", f"{stop} {stop.next_step}", len(asked)
        return "HERE" if ran else "OK", " ".join(said), len(asked)

    def one(number=5, status="completed", conclusion="success", head=sha):
        return {"databaseId": number, "status": status, "conclusion": conclusion, "headSha": head}
    rows = [("a whole green round", "OK", [one()], {}), ("what the plan chose was counted", "OK", [one()], {"jobs": job_of("plan", "chosen-linux (1/2)", "counted")}),
            ("the round names the green one of these files", "OK", [one()], {"jobs": job_of("plan", step="new tests, shown by round 4")}),
            ("the push to main has not ended", "OK", [one(6, "in_progress", ""), one()], {}), ("green, and asked to run here", "OK", [one()], {"here": True}),
            ("no round", "STOP", [], {}), ("a red round", "STOP", [one(conclusion="failure")], {}), ("green, then red", "STOP", [one(), one(6, conclusion="failure")], {}),
            ("still running", "STOP", [one(status="in_progress", conclusion="")], {}), ("another commit", "STOP", [one(head="b" * 40)], {}),
            ("a part of the machines", "STOP", [one()], {"jobs": whole[1:]}), ("chosen and not counted", "STOP", [one()], {"jobs": job_of("plan", "chosen-linux (1/2)")}),
            ("nothing shown", "STOP", [one()], {"jobs": job_of("plan", end="skipped", step="new tests, shown by round ")}), ("no gh", "STOP", [one()], {"gh": None}),
            ("gh fails", "STOP", [one()], {"code": 1}), ("not to be read", "STOP", [{}], {}), ("no such workflow", "STOP", [one()], {"text": None}),
            ("nothing on GitHub, asked to run here", "HERE", [], {"here": True}), ("a project's own command", "HERE", [one()], {"command": "python tools/own.py"}),
            ("a project's own command, nothing on GitHub", "HERE", [], {"command": "python tools/own.py"}), ("a variant's self-test", "HERE", [one()], {"command": "python adapters/x/selftest_x.py"}),
            ("a part by the command", "STOP", [one()], {"command": "python tools/selftest.py --quick"})]

    def wrong(module):
        out = []
        for what, want, runs, more in rows:
            got, said, asked = went(module, runs, **more)
            out += [] if got == want and asked <= 2 else [f"{what}: {got}, asked {asked} times: {said}"]
            out += [] if got != "OK" or "https://github.com/me/x/actions/runs/5" in said else [f"{what}: no link: {said}"]
            out += [] if got != "STOP" or "--quick" in str(more) or "--tests-here" in said else [f"{what}: no way out: {said}"]
        return out
    path = TOOLS / "release.py"
    check("b20 508: whose word the self-test step takes", not wrong(mutant(path, [], "release_b20_508")), wrong(mutant(path, [], "release_b20_508")))
    for k, (what, old, new) in enumerate((("a red round", 'if newest["conclusion"] != "success":', "if False:"), ("a part of the machines", 'or green >= {"selftest", ', 'or green or {"selftest", '),
                                          ("another commit", 'r["headSha"] == self.target and ', ""), ("a round that runs", ' and r["status"] == "completed"]', "]"),
                                          ("a project's own command is left out", 'tools/selftest\\.py(?: --jobs[ =]\\d+)?"', '.*"'), ("nothing stops it", "            if not self.tests_here:\n                raise Stop(f\"GitHub shows no green round of {(self.target or self.head())[:10]} with the whole", "            if False:\n                raise Stop(f\"GitHub shows no green round of {(self.target or self.head())[:10]} with the whole"),
                                          ("GitHub is asked twice", 'if ("cloud", self.target) not in self.known:', "if True:"))):
        module = mutant(path, [(old, new)], f"release_b20_508_{k}")
        if module is not None:
            killed(f"b20 508: {what}", wrong(module))
    (repo / "tools" / "regress_all.py").unlink()
    check("b20 508: a project's own tools/selftest.py runs here", went(mutant(path, [], "release_b20_508_own"), [])[0] == "HERE")


def test_b20_494_the_tests_hold_no_line_a_release_stops_at(tmp):
    """6.0.0 KI-494: a made-up password in a test stopped the release at its last steps; every test file is read with the same rule here."""
    release = load_tool_240("release")
    secrets, privacy = release.secret_module(), release.privacy_module()
    root = TOOLS.parent
    allow = root / privacy.ALLOW_PATH
    rules, allows = privacy.rules_and_allows(root, allow.read_text(encoding="utf-8") if allow.is_file() else "")
    found = lambda text: [k for k, _ in release.line_findings(text, secrets, privacy, rules, allows)]  # noqa: E731
    check("b20 494 the rule sees a made-up password", "secret_assignment" in found("password" + "=hunter2SYNTHTAIL"))
    files = [*TOOLS.glob("selftest*.py"), *(TOOLS / "selftests").glob("*.py"), *(root / "adapters").glob("*/selftest*.py")]
    bad = [f"{p.name}:{n}" for p in files for n, line in enumerate(p.read_text(encoding="utf-8").splitlines(), 1) if "secret_assignment" in found(line)]
    check("b20 494 no test file holds a line the release stops at", len(files) > 1 and not bad, bad[:9])

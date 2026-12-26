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
            return "".join(f"2026-12-26T04:00:00.1Z {line}\r\n" for line in ([f"RUN_ON {system} python=3.12 jobs=4 groups={len(ended)}"]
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


def test_b20_speed_a_release_of_a_variant(tmp):
    """KI-471: the release round leaves the other Pythons to the base only when the base finished green with the same files."""
    copy = tmp / "b20_release"
    sha = b20_suite_repo(copy)
    green = {f"test_zz_{name}": "ok" for name in ("alpha", "beta", "red")}
    empty = {"windows_python": "", "linux_python": "", "pick_other": "", "proven": ""}

    def plan(runs):
        with contextlib.redirect_stdout(io.StringIO()):
            return release_plan(copy, b20_cloud(runs), {"GITHUB_REPOSITORY": "me/x-DIRECTOR-WORKER"})
    check("b20 471 release: the base leaves nothing out", plan({"DIRECTOR-WORK": [(1, sha, "success", green, True)]}) == empty)
    f502_write(copy, {"adapters/x/BASE_SYNC.json": '{"overrides": {"README.md": "why"}}', "README.md": "mine\n"})
    subprocess.run(["git", "-C", str(copy), "add", "-A"], check=True, capture_output=True)
    b20_git(copy, "commit", "-qm", "a variant")
    for end in ("failure", None):
        check(f"b20 471 release: the base run is {end}: everything", plan({"DIRECTOR-WORK": [(1, sha, end, green, True)]}) == empty)
    check("b20 471 release: no base run: everything", plan({}) == empty)
    got = plan({"DIRECTOR-WORK": [(1, sha, "success", green, True)]})
    check("b20 471 release: green with the same files: one Python on each system, and who was seen to need no platform file is not run again",
          got["windows_python"] == '["3.12"]' and got["linux_python"] == '["3.9"]' and got["proven"] == "--proven=test_zz_alpha,test_zz_beta", got)
    f502_write(copy, {"tools/alpha.txt": "mine", "adapters/x/BASE_SYNC.json": '{"overrides": {"README.md": "why", "tools/alpha.txt": "why"}}'})
    b20_git(copy, "commit", "-qam", "a tool of its own")
    got = plan({"DIRECTOR-WORK": [(1, sha, "success", green, True)]})
    check("b20 471 release: a tool the platform has its own copy of keeps every Python for who names it",
          got["windows_python"] == '["3.9", "3.12"]' and got["pick_other"] == "+zz_alpha", got)
    f502_write(copy, {"tools/beta.txt": "changed"})
    b20_git(copy, "commit", "-qam", "a shared file")
    check("b20 471 release: a shared file is not that of the base: everything", plan({"DIRECTOR-WORK": [(1, sha, "success", green, True)]}) == empty)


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
    """KI-471: a release leaves nothing out and an ordinary push says what it leaves out; every push runs exactly one of them."""
    folder = TOOLS.parent / ".github" / "workflows"
    flow, whole = ((folder / name).read_text(encoding="utf-8") for name in ("try.yml", "selftest.yml"))

    def wrong(flow, whole):
        jobs = {text: dict(re.findall(r"^  ([\w-]+):[ \t]*\n((?:(?:    .*|[ \t]*|  #.*)\n)+)", text.split("\njobs:\n", 1)[1] + "\n", re.M)) for text in (flow, whole)}
        out = [f"{name}: no time limit" for text in jobs for name, job in jobs[text].items() if not re.search(r"^    timeout-minutes: \d+", job, re.M)]
        out += ["an action without a commit" for text in jobs for use in re.findall(r"uses: (\S+)", text) if not re.search(r"@[0-9a-f]{40}$", use)]
        out += ["a newer push does not end the older run" for text in jobs if "\nconcurrency:" not in text or "cancel-in-progress: " not in text]
        ignored, wanted = (re.search(rf"^    {key}: \[(.*)\]", text, re.M) for key, text in (("branches-ignore", flow), ("branches", whole)))
        out += [] if ignored and wanted and {x.strip(' "') for x in wanted.group(1).split(",")} | {"gh-pages"} == {x.strip(' "') for x in ignored.group(1).split(",")} == {"main", "candidate/**", "gh-pages"} else ["a branch runs both or none"]
        left = [x for x in re.findall(r"--pick[^\n]*", whole) if "needs.plan.outputs.pick_other || 'all' }}" not in x]  # only what --release-plan says, else all
        out += ["a release leaves groups out"] * (bool(left) or "--cloud-plan" in whole or "--release-plan" not in whole) + ["main ends its own runs"] * ("github.ref != 'refs/heads/main'" not in whole)
        for system in ("windows", "linux"):
            job = jobs[flow].get(system, "")
            out += [] if f"needs.plan.outputs.pick_{system}" in job and f"fromJSON(needs.plan.outputs.{system})" in job and '--part ${{ matrix.part }} "--pick=$PICK"' in job else [f"{system} does not run what the plan says"]
        return out
    check("b20 471 the workflows", not wrong(flow, whole), wrong(flow, whole))
    for what, at, old, new in (("no time limit", 0, "    timeout-minutes: 20\n", ""), ("an action by its tag", 0, "@3d3c42e5aac5ba805825da76410c181273ba90b1", "@v7"), ("old runs go on", 1, "\nconcurrency:", "\nno:"),
                               ("a branch nobody tests", 0, '"candidate/**", ', '"candidate/**", "try/**", '), ("both on main", 0, "[main, ", "["), ("a part of the plan is lost", 0, "$PICK\"", "all\""),
                               ("a release leaves out what nobody planned", 1, "needs.plan.outputs.pick_other || 'all'", "'+gate'")):
        texts = [flow, whole]
        changed = texts[at].replace(old, new, 1)
        was = texts[at] != changed
        texts[at] = changed
        killed(f"b20 471 workflows: {what}", was and wrong(*texts))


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
    """KI-492: release.py takes the repeated runs of the new tests from GitHub only when the newest run of this very commit is green and had them."""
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
    no = (("no run", [], {}), ("still running", [one(status="in_progress", conclusion="")], {}), ("a red run", [one(conclusion="failure")], {}),
          ("another commit", [one(head="b" * 40)], {}), ("green, and red after it", [one(), one(6, conclusion="failure")], {}),
          ("the runs were left out", [one()], {"jobs": [{"name": "x", "steps": []}]}), ("one of them not green", [one()], {"jobs": whole + red}),
          ("one more run only", [one()], {"text": flow.replace("2 --since", "1 --since")}), ("only a comment says so", [one()], {"text": "# " + flow}),
          ("no workflow", [one()], {"text": None}), ("no gh", [one()], {"gh": None}), ("gh fails", [one()], {"code": 1}), ("not JSON", "x", {}))
    module = mutant(TOOLS / "release.py", [], "release_b20_492")
    check("b20 492: a green run of this commit with the repeated tests is taken", "GitHub run 5 " in (asked(module, [one()]) or ""))
    for label, runs, more in no:
        check(f"b20 492: {label}: the tests run here", asked(module, runs, **more) is None)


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

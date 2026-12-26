"""6.0.0 KI-480: heavy commands start when the computer has room, or go to the cloud."""
import contextlib


def test_b20_heavy_who_may_start(tmp):
    """KI-480: the measured load decides; whoever fits goes; nobody waits for ever; a measurement is alone."""
    tool, now = load_tool_240("heavy_run"), 10_000.0
    job = lambda name, since=0, **more: dict(dict(id=name, name=name, cores=1, mem=1, alone=False, minutes=None, since=now + since, what="", who=[]), **more)  # noqa: E731
    going = lambda name, start=-100, **more: job(name, **more) | {"start": now + start}  # noqa: E731
    why = lambda me, run=(), wait=(), idle=8.0, free=16.0: tool.why_wait({"run": list(run), "wait": list(wait)}, me, idle, free, now, 8)  # noqa: E731
    big, small = job("big", -60, cores=6), job("small", -5)
    check("b20 480 room: goes at once", why(small, [going("a")]) is None)
    check("b20 480 it is the load that counts, not how many", why(small, [going(f"r{n}") for n in range(12)], idle=3.0) is None)
    check("b20 480 no idle core: waits", "CPU" in str(why(small, [going("a")], idle=0.4)), why(small, [going("a")], idle=0.4))
    check("b20 480 nothing of the list runs: never blocked by the CPU", why(big, idle=0.0) is None)
    check("b20 480 no memory: waits, also alone on the list", "memory" in str(why(small, free=2.0)), why(small, free=2.0))
    check("b20 480 one that just started counts with what it asked for", "CPU" in str(why(small, [going("a", -3, cores=8)])))
    check("b20 480 a big one does not hold up a small one", why(small, [going("a")], [big], idle=2.0) is None)
    check("b20 480 but goes first when both fit", "big came first" in str(why(small, [going("a")], [big], idle=8.0)))
    check("b20 480 and is not passed after 25 minutes", "goes first" in str(why(small, [going("a")], [dict(big, since=now - 1501)], idle=2.0)))
    check("b20 480 what cannot be measured: what they asked for counts", why(small, [going("a", cores=7)], idle=None) is None and "CPU" in str(why(small, [going("a", cores=8)], idle=None)))
    probe = job("probe", -50, alone=True, minutes=10)
    check("b20 480 a measurement waits for all", "still running" in str(why(probe, [going("a")], [probe])) and why(probe, [], [probe]) is None)
    check("b20 480 meanwhile nothing new starts", "measure alone" in str(why(small, [going("a")], [probe])) and "measure alone" in str(why(small, [], [probe])))
    check("b20 480 except what ends before the others do", why(dict(small, minutes=2), [going("a", minutes=30)], [probe]) is None and why(dict(small, minutes=40), [going("a", minutes=30)], [probe]) is not None)
    check("b20 480 nothing starts beside it", "measures alone" in str(why(dict(small, minutes=1), [dict(probe, start=now)])))
    check("b20 480 one that hangs does not hold them for ever", tool.overdue(dict(probe, start=1.0)) and not tool.overdue(dict(probe, start=tool.time.time())))


def test_b20_heavy_runs_and_frees(tmp):
    """KI-480: the exit code is the command's own, two at once see each other, a killed one frees its place."""
    folder, tool = tmp / "list", load_tool_240("heavy_run")
    env = dict(os.environ, DW_HEAVY_DIR=str(folder), DW_HEAVY_POLL="0.2")
    start = lambda *args: subprocess.Popen([sys.executable, "-I", "-X", "utf8", str(TOOLS / "heavy_run.py"), *map(str, args)], env=env, cwd=tmp, stdin=subprocess.DEVNULL, stdout=subprocess.PIPE, stderr=subprocess.STDOUT, encoding="utf-8")  # noqa: E731

    def until(what, seconds=300):  # the event ends the wait; the seconds are only for one that never comes
        end = time.monotonic() + seconds
        while not what() and time.monotonic() < end:
            time.sleep(0.1)
        return what()
    one = start("here", "--mem", "0", "--", sys.executable, "-c", "import sys; print('did it'); sys.exit(7)")
    said = one.communicate(timeout=90)[0]
    check("b20 480 the exit code and the words of the command", one.returncode == 7 and "did it" in said and "ENDED exit=7" in said, (one.returncode, said))
    done = start("here", "--mem", "0", "--", sys.executable, "-c", "pass")
    done.communicate(timeout=90)
    said = start("minutes", "--", sys.executable, "-c", "pass").communicate(timeout=60)[0]
    check("b20 480 it knows how long that took", "MINUTES 0.0" in said, said)
    # somebody reads the list at the very moment it is written: on Windows the tool ended there, and its place was gone
    class Reading:
        """os, but the first two times the file cannot be replaced: it is being read."""
        refused = 0

        def __getattr__(self, name):
            return getattr(os, name)

        def replace(self, *args):
            Reading.refused += 1
            if Reading.refused <= 2:
                raise PermissionError(13, "being read")
            os.replace(*args)
    for module, good in ((load_tool_240("heavy_run"), True), (mutant(TOOLS / "heavy_run.py", [("range(200, -1, -1)", "range(0, -1, -1)")], "heavy_no_wait"), False)):
        module.os, Reading.refused, went = Reading(), 0, True
        try:
            with module.the_list(tmp / f"read_{good}") as data:
                data["took"]["x"] = [1]
        except PermissionError:
            went = False
        went = went and module.read(tmp / f"read_{good}")["took"] == {"x": [1]}
        check("b20 480 read while it is written: it waits and writes", went) if good else killed("b20 480 it does not wait for the reader", not went)
    flag = tmp / "go"
    hold = start("here", "--name", "holder", "--mem", "0", "--alone", "--", sys.executable, "-c", f"import pathlib, time\nwhile not pathlib.Path({str(flag)!r}).exists(): time.sleep(0.1)")
    check("b20 480 the measurement runs", until(lambda: any(job["name"] == "holder" and len(job["who"]) == 2 for job in tool.read(folder)["run"]) or hold.poll() is not None) and hold.poll() is None,
          (tool.read(folder), hold.poll(), hold.stdout.read() if hold.poll() is not None else ""))
    late = start("here", "--name", "late", "--mem", "0", "--max-wait", "1", "--", sys.executable, "-c", "print('never')")
    said = late.communicate(timeout=60)[0]
    check("b20 480 one that gives up did not run", late.returncode == 5 and "holder measures alone" in said and "never" not in said and not tool.read(folder)["wait"], (late.returncode, said))
    hold.kill()  # the tool is gone, its command still runs: the place is not free yet
    hold.wait()
    with tool.the_list(folder) as data:
        kept = [job["name"] for job in data["run"]]
    check("b20 480 the tool was killed, the command still runs: the place is taken", kept == ["holder"], kept)
    flag.write_text("", encoding="utf-8")

    def empty():
        with tool.the_list(folder) as data:
            return not data["run"]
    check("b20 480 the command is gone too: the place is free", until(empty), tool.read(folder))
    hold.stdout.close()


def test_b20_heavy_the_cloud(tmp):
    """KI-480: tests go to the cloud when the project has one; what is sent is the folder as it is, scanned first, and nothing is pushed."""
    repo, tool = tmp / "cloud", load_tool_240("heavy_run")
    f502_write(repo, {"app.py": "print(1)\n", ".github/workflows/own.yml": "on: push\n"})
    for args in (["init", "-q"], ["remote", "add", "origin", "https://github.com/example/shop.git"], ["add", "-A"], ["config", "user.name", "t"], ["config", "user.email", "t@example.com"], ["commit", "-qm", "x"]):
        subprocess.run(["git", "-C", str(repo), *args], check=True, capture_output=True)
    (repo / "new.py").write_text("print(2)\n", encoding="utf-8")
    env = dict(os.environ, DW_HEAVY_DIR=str(tmp / "list"))
    call = lambda *args: subprocess.run([sys.executable, "-I", "-X", "utf8", str(TOOLS / "heavy_run.py"), *args], cwd=repo, env=env, capture_output=True, encoding="utf-8", stdin=subprocess.DEVNULL)  # noqa: E731
    git = lambda *args: subprocess.run(["git", "-C", str(repo), *args], capture_output=True, encoding="utf-8").stdout  # noqa: E731
    before = git("status", "--porcelain"), git("rev-parse", "HEAD"), git("branch", "-a")
    done = call("cloud", "--name", "shop", "--", "python app.py", "python new.py")
    sha = (re.search(r"NEXT: git push origin ([0-9a-f]{40}):refs/heads/try/shop", done.stdout) or [None, ""])[1]
    check("b20 480 ready, and the push is for the one who may push", done.returncode == 0 and sha and "nothing is pushed yet" in done.stdout, done.stdout + done.stderr)
    files, flow = git("ls-tree", "-r", "--name-only", sha + "^"), git("show", f"{sha}:.github/workflows/heavy-run.yml")
    check("b20 480 the folder as it is, uncommitted files too", "new.py" in files and "own.yml" in files, files)
    check("b20 480 in the cloud only this one starts", git("ls-tree", "-r", "--name-only", sha, ".github/").split() == [".github/workflows/heavy-run.yml"] and '"python new.py"' in flow and "timeout-minutes" in flow and "contents: read" in flow, flow)
    check("b20 480 folder, commit and branches are as they were", before == (git("status", "--porcelain"), git("rev-parse", "HEAD"), git("branch", "-a")), before)
    call("cloud", "--name", "shop", "--", "python app.py")
    check("b20 480 the next one goes on from it: a plain push", subprocess.run(["git", "-C", str(repo), "merge-base", "--is-ancestor", sha, "refs/dw/heavy-shop"]).returncode == 0)
    (repo / "key.py").write_text("K = 'ghp_" + "a1B2" * 9 + "'\n", encoding="utf-8")
    done = call("cloud", "--name", "bad", "--", "python app.py")
    check("b20 480 a key in the folder: not ready", done.returncode == 1 and "NOT_CLEAN" in done.stdout and "git push" not in done.stdout and not git("for-each-ref", "refs/dw/heavy-bad"), done.stdout + done.stderr)
    said = lambda *args: call("where", *args, "--", "python", "app.py").stdout  # noqa: E731
    if tool.no_cloud(repo) is None:
        check("b20 480 the cloud first", "WHERE cloud" in said(), said())
        line = said().split("NEXT: ", 1)[1].splitlines()[0]
        done = subprocess.run(line.replace("python -I", f'"{sys.executable}" -I', 1), shell=True, cwd=repo / ".github", env=env, capture_output=True, encoding="utf-8", stdin=subprocess.DEVNULL)
        check("b20 480 the line it prints runs as it is, from any folder", "HEAVY_RUN: NOT_CLEAN" in done.stdout, (line, done.stdout, done.stderr))
    check("b20 480 private data stays here", "WHERE here: it reads private data" in said("--private"), said("--private"))
    check("b20 480 seconds stay here", "WHERE here" in said("--minutes", "0.5"), said("--minutes", "0.5"))
    git("remote", "set-url", "origin", "https://example.com/shop.git")
    check("b20 480 no GitHub: here, as before", "WHERE here: the project has no GitHub" in said(), said())
    answers = {"run": json.dumps([{"databaseId": 5, "status": "completed"}]), "view": json.dumps({"jobs": [{"name": "a", "conclusion": "success", "databaseId": 1}, {"name": "b", "conclusion": "failure", "databaseId": 2}]}),
               "api": "2026-12-26T04:00:00.0000000Z ##[group]Run bash\n2026-12-26T04:00:00.0000000Z ##[endgroup]\n2026-12-26T04:00:00.0000000Z the words\n2026-12-26T04:00:01.0000000Z Post job cleanup.\n2026-12-26T04:00:01.0000000Z git\n"}
    import argparse
    out, old = io.StringIO(), os.getcwd()
    git("remote", "set-url", "origin", "https://github.com/example/shop.git")
    os.chdir(repo)
    try:
        with contextlib.redirect_stdout(out):
            code = tool.cloud_wait(argparse.Namespace(remote="origin", sha="0" * 40, max_wait=0), lambda *args: answers["view" if args[1] == "view" else args[0]], lambda s: None)
    finally:
        os.chdir(old)
    check("b20 480 one of two failed: said, with its last words", code == 1 and "FAIL commands=2 failed=1" in out.getvalue() and out.getvalue().count("the words") == 2 and "Post job" not in out.getvalue(), out.getvalue())

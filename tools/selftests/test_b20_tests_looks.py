"""6.0.0 KI-482: reading the finished output of a program that ran in front is not polling; looking at running work still is."""


def b20_look(tmp, state, tool, given, response=None, session="s"):
    """What poll_hint.py says after one call; "" when it says nothing."""
    event = {"session_id": session, "tool_name": tool, "tool_input": given, "tool_response": response, "cwd": str(tmp)}
    done = subprocess.run([sys.executable, "-I", "-X", "utf8", str(TOOLS / "poll_hint.py"), "--state-dir", str(state)], input=json.dumps(event), capture_output=True, encoding="utf-8")
    check("b20 482 the hook never fails", done.returncode == 0, done.stderr[-300:])
    return json.loads(done.stdout)["hookSpecificOutput"]["additionalContext"] if done.stdout.strip() else ""


def test_b20_tests_what_ran_in_front_is_over(tmp):
    """WEB-28: a log written by a call in front, read by the next calls, brings no reminder: that call is over."""
    home = tmp / "front"
    home.mkdir()
    log = home / "ck4.txt"

    def say(command, session, write=None, **more):
        if write is not None:
            log.write_text(write, encoding="utf-8")
        return b20_look(home, home / "state", "Bash", {"command": command, **more}, "", session)

    for name, run in (("a redirect", "python check.py > ck4.txt 2>&1"), ("tee", "python check.py | tee ck4.txt"), ("PowerShell", "python check.py | Out-File -Encoding utf8 ck4.txt"),
                      ("a program started by its path", "& ./check.exe > ck4.txt")):
        says = [said for n in range(4) for said in (say(run, name, f"round {n}\n" * (n + 2)), say("tail -5 ck4.txt", name))]
        check(f"b20 482 four runs, each read once: {name}", not any(says), says)
    say("python check.py > ck4.txt 2>&1", "same", "done\n")
    says = [say("tail -5 ck4.txt", "same") for _ in range(4)] + [b20_look(home, home / "state", "Read", {"file_path": str(log)}, "", "same") for _ in range(3)]
    check("b20 482 the same short result read again, by its full path too", not any(says), says)


def test_b20_tests_running_work_is_still_seen(tmp):
    """The real polling of KI-426 is reminded of as before."""
    home = tmp / "runs"
    home.mkdir()
    log = home / "run.log"

    def say(command, session, more="", **given):
        with open(log, "a", encoding="utf-8") as fh:
            fh.write(more)
        return b20_look(home, home / "state", "Bash", {"command": command, **given}, "", session)

    for name, run in (("&", "python slow.py > run.log 2>&1 &"), ("nohup", "nohup python slow.py > run.log 2>&1 &"), ("Start-Process", "Start-Process python slow.py -RedirectStandardOutput run.log > run.log")):
        say(run, name)
        says = [say("tail -5 run.log", name, "more\n") for _ in range(3)]
        check(f"b20 482 work left running by a call in front: {name}", says[:2] == ["", ""] and "第 3 次" in says[2], says)
        say(run, name + " still")
        says = [say("tail -5 run.log", name + " still") for _ in range(3)]
        check(f"b20 482 also while it prints nothing: {name}", "第 3 次" in says[2], says)
    say("python slow.py > run.log", "job", run_in_background=True)
    says = [say("tail -5 run.log", "job", "more\n") for _ in range(2)]
    check("b20 482 the second look at work whose end is announced", says[0] == "" and "第 2 次" in says[1], says)
    say("python first.py > run.log", "grows", "a\n")
    says = [say("tail -5 run.log", "grows", "from somebody else\n") for _ in range(3)]
    check("b20 482 a file that goes on growing is running work, whoever began it", "第 3 次" in says[2], says)


def test_b20_490_a_platform_version_counts_its_own_modules(tmp):
    """KI-490: a group whose tool loads the modules of a platform version was seen here without them. In that version its mark is another one,
    so it runs without git too; the groups that have nothing to do with it stay as they were seen."""
    repo = f502_tier_repo(pathlib.Path(tmp) / "b20_490")
    (repo / "tools" / "alpha.py").write_text("A = 'block_rule_modules'\n", encoding="utf-8")
    code = "import runpy, json, sys; print(json.dumps(runpy.run_path(sys.argv[1], run_name='x')['group_marks']()))"
    marks = lambda: json.loads(subprocess.run([sys.executable, "-I", "-X", "utf8", "-c", code, str(repo / "tools" / "selftest.py")],
                                              capture_output=True, encoding="utf-8").stdout.splitlines()[-1])
    before = marks()
    f502_write(repo, {"adapters/x/VARIANT.json": json.dumps({"block_rule_modules": ["adapters/x/hook.py"]})})
    after = marks()
    check("b20 490 only the group whose tool loads them has to run again", {name for name in before if before[name] != after[name]} == {"test_zz_alpha"}, (before, after))

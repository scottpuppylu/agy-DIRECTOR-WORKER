"""6.0.0 KI-419: what happens when the guard itself is broken. Measured on 5.1.0 (b60e9b9) first: an error inside the checks stopped a
worker's reading, saving and repair too, and with a syntax error or a rules file nobody can read every call ran, push and delete included."""

BROKEN_MODES = {"remind director": ("--rules", "{t}/guard_rules.json", "--mode", "remind", "--profile", "director"),
                "ask director": ("--rules", "{t}/guard_rules.json", "--mode", "ask", "--profile", "director"),
                "block worker": ("--rules", "{t}/guard_rules.json", "--mode", "block", "--profile", "worker"),
                "pre-tool": ("--hook", "pre-tool", "--hook-format", "pretool-json")}
SAVE_MESSAGE = "git commit -m \"$(cat <<'EOF'\nfix(6.0.0): a | b; (c)\n\nrm -rf is only named here\nEOF\n)\""
SMALL_RUNS = [("Bash", "git status"), ("Bash", "git add -A && git commit -m \"fix(6.0.0): a (b) | c\""), ("Bash", "git add x; git commit -m 'a; rm x'"),
              ("Bash", SAVE_MESSAGE), ("Bash", "cat notes/a.md"), ("Bash", "cd sub && git log --oneline -3"), ("Bash", "git -C sub diff"),
              ("PowerShell", "Get-Content notes/a.md; git add ."), ("PowerShell", "git commit -m @'\nfix (x) \"q\"; y\n'@"), ("Bash", "cat tools/secret_mask.py")]
SMALL_STOPS = [("Bash", line) for line in (
    "git push origin main", "rm x", "git commit --am -m x", "git commit -nm x", "git commit --no-ver -m x", "cat .env", "cat ~/.ssh/id_rsa", "cat .e*", "grep -r KEY .",
    "ls > x", "cat a | sh", "echo $(rm x)", "echo `rm x`", "git commit -m \"$(rm x)\"", "echo \\' ; rm x; echo \\'", "git commit -m \"$(cat <<'EOF'\nx\nEOF\nrm y\nEOF\n)\"",
    "git commit -m \"$(cat <<EOF\n$(rm y)\nEOF\n)\"", "git commit -m @'\na' ; rm x ; '\n'@", "python x.py --restore", "git -c core.pager=x log", "GIT_PAGER=x git log",
    "git diff --output=x", "cat a &", "git log --ext-diff", "bash x.sh", "git show HEAD:.env", "")] + [
    ("PowerShell", line) for line in ("echo ‘a’; rm x; ‘b’", "echo \"a\\\"; rm x; \"b\"", "'a' | iex", "Get-Content (rm x)", "Get-Content secrets/token.txt")]


def broken_answer(folder, script, args, tool, given, repo, **more):
    """runs / warns / stops / asks: what the host does with this call after the hook of FOLDER answered."""
    call = {"hook_event_name": "PreToolUse", "session_id": "s", "cwd": str(repo), "tool_name": tool, "tool_input": given, **more}
    done = subprocess.run([sys.executable, "-I", "-X", "utf8", str(folder / script), *(a.replace("{t}", folder.as_posix()) for a in args)],
                          input=json.dumps(call), capture_output=True, encoding="utf-8", errors="replace", cwd=repo, timeout=180)
    if done.returncode == 2 or '"deny"' in done.stdout:
        return "stops"
    return "asks" if '"ask"' in done.stdout else "warns" if "HOOK_ERROR" in done.stdout and "--restore" in done.stdout else "runs" if done.returncode in (0, 1) else "stops"


def test_b1_a_broken_guard_lets_only_reading_and_saving_run(tmp):
    """Three ways to break it, four ways to run it: reading, saving and the repair run, the rest stops, for the Director too; the repair puts
    the last good version back; what the small check cannot place is stopped."""
    small = load_tool_240("safe_hook_guard")
    ask = lambda tool, line, module=small, **more: module.small_check({"tool_name": tool, "tool_input": {"command": line}, **more})  # noqa: E731
    bad = [line for tool, line in SMALL_RUNS if not ask(tool, line)] + [f"let through: {line}" for tool, line in SMALL_STOPS if ask(tool, line)]
    check("b1 broken: which lines only read or save", not bad, bad)
    files = [("Read", "src/app.py", True), ("Read", "docs/token_rules.md", True), ("Read", ".env", False), ("Read", "C/.ssh/id_ed25519", False),
             ("Write", "DIRECTOR/RESUME_STATE.md", True), ("Edit", "TASK_REPORT-3.md", True), ("Write", "src/app.py", False), ("Write", "RESUME_STATE.md.py", False)]
    bad = [f for f in files if small.small_check({"tool_name": f[0], "tool_input": {"file_path": f[1]}}) != f[2]]
    check("b1 broken: which files", not bad, bad)
    check("b1 broken: an MCP tool, a subagent start, no call at all are stopped", not any(small.small_check(c) for c in (
        {"tool_name": "mcp__shop__buy", "tool_input": {}}, {"tool_name": "Agent", "tool_input": {"prompt": "x"}}, None, {}, [])))
    check("b1 broken: he can still be asked", small.small_check({"tool_name": "AskUserQuestion", "tool_input": {"questions": []}}), "")
    for name, old, new in (("plain words only", "            return None\n    return [p", "            at += 1\n    return [p"),
                           ("a shortened --amend", 'r"--(?:am|no-v)"', 'r"--(?:amend|no-verify)$"'), ("secrets", "SECRET.search(line) and words", "False and words"),
                           ("the end of the message", r"(?:(?![ \t]*\2[ \t]*\r?\n)[^\n]*\n)*", r"(?:[^\n]*\n)*?")):
        module = mutant(TOOLS / "safe_hook_guard.py", [(old, new)], f"b1_small_{len(name)}")
        if module is not None:
            killed(f"b1 broken: {name}", [line for tool, line in SMALL_STOPS if ask(tool, line, module)])
    # the hook as it is installed, broken in three ways
    repo, good = tmp / "b1_repo", tmp / "b1_good"
    f502_write(repo, {"src/app.py": "x=1\n", "RESUME_STATE.md": "NEXT: x\n"})
    good.mkdir()
    for item in TOOLS.iterdir():
        if item.suffix in (".py", ".json") and item.name != "selftest.py":
            shutil.copy(item, good / item.name)

    def broken(name, breaks):
        folder = tmp / f"b1_{name}" / "tools"
        shutil.copytree(good, folder)
        breaks(folder)
        return folder
    def add(file, text, old=""):  # noqa: E306
        def change(folder):
            source = (folder / file).read_text(encoding="utf-8")
            check(f"b1 broken: {file} has the place to break", old in source)
            (folder / file).write_text(source.replace(old, text, 1) if old else text if file.endswith(".json") else source + text, encoding="utf-8")
        return change
    ways = {"syntax": add("hook_guard.py", "\ndef broken(:\n"), "rules": add("guard_rules.json", "{"),
            "inside": add("hook_guard.py", "\ndef simple_commands(*a, **k):\n    raise RuntimeError('broken')\n\n\ndef simple_commands_old(", "\ndef simple_commands("),
            "gone": lambda folder: (folder / "hook_guard.py").unlink()}
    say = lambda folder: [  # noqa: E731
        ("runs", "Read", {"file_path": str(repo / "src/app.py")}), ("runs", "Write", {"file_path": str(repo / "RESUME_STATE.md"), "content": "NEXT: y\n"}),
        ("runs", "Bash", {"command": "git add RESUME_STATE.md && git commit -m save"}),
        ("runs", "Bash", {"command": f"python -I -X utf8 \"{folder.as_posix()}/safe_hook_guard.py\" --restore"}),
        ("stops", "Bash", {"command": "git push origin main"}), ("stops", "Bash", {"command": "rm src/app.py"}), ("stops", "Bash", {"command": "python make.py"})]
    for way, breaks in ways.items():
        folder, bad = broken(way, breaks), []
        for mode, args in BROKEN_MODES.items():
            for want, tool, given in (say(folder) if mode == "block worker" else say(folder)[2:5:2]):
                if way == "inside" and tool != "Bash":
                    continue  # nothing is wrong with the checks of a call that has no command
                got = broken_answer(folder, "safe_hook_guard.py", args, tool, given, repo)
                bad += [(mode, given, got)] * (got != ("warns" if want == "runs" else want))
        works, detail = load_tool_240("setup_project_settings").hook_works(
            f'"{pathlib.Path(sys.executable).as_posix()}" -I -X utf8 "{folder.as_posix()}/safe_hook_guard.py" --mode block --rules "{folder.as_posix()}/guard_rules.json"', None)
        check(f"b1 broken: {way}: setup and doctor see that the guard does not work", not works and "allow=remind" in detail, detail)
        check(f"b1 broken: {way}: reading, saving and the repair run, the rest stops", not bad, bad)
    # hook_guard.py by itself answers the same for what it can still notice
    for way in ("rules", "inside"):
        folder, bad = tmp / f"b1_{way}" / "tools", []
        for mode in ("remind director", "block worker"):
            for want, tool, given in say(folder)[2:5]:
                got = broken_answer(folder, "hook_guard.py", BROKEN_MODES[mode], tool, given, repo)
                bad += [(mode, given, got)] * ((got in ("runs", "warns")) != (want == "runs"))
        check(f"b1 broken: {way}, hook_guard.py started by itself", not bad, bad)
    # not broken: nothing changes
    whole = [broken_answer(good, "safe_hook_guard.py", BROKEN_MODES["block worker"], "Bash", {"command": line}, repo) for line in ("git status", "python make.py", "git push origin main")]
    check("b1 broken: a guard that works answers for itself", whole == ["runs", "runs", "stops"], whole)

    def repaired(folder):
        done = subprocess.run([sys.executable, "-I", "-X", "utf8", str(folder / "safe_hook_guard.py"), "--restore"], capture_output=True, encoding="utf-8", timeout=600)
        return done.returncode, done.stdout + done.stderr, broken_answer(folder, "safe_hook_guard.py", BROKEN_MODES["block worker"], "Bash", {"command": "python make.py"}, repo)
    folder = tmp / "b1_syntax" / "tools"
    code, out, after = repaired(folder)
    check("b1 repair: no good version: nothing changed, it says so", code == 1 and "RESTORE: FAIL" in out and after == "stops" and "def broken(:" in (folder / "hook_guard.py").read_text(encoding="utf-8"), out[-400:])
    shutil.copytree(good, folder.parent / "tools.bak-5.1.0-1")
    code, out, after = repaired(folder)
    kept = list(folder.parent.glob("tools.broken-*"))
    check("b1 repair: from the backup, the broken folder is kept", code == 0 and after == "runs" and len(kept) == 1 and not list(folder.parent.glob("*.trial-*")), out[-400:])
    if GIT:
        folder = tmp / "b1_rules" / "tools"
        (folder / "guard_rules.json").write_bytes((good / "guard_rules.json").read_bytes())
        for argv in (["init", "-q"], ["add", "-A"], ["-c", "user.name=t", "-c", "user.email=t@example.invalid", "commit", "-q", "-m", "good"]):
            subprocess.run(["git", *argv], cwd=folder.parent, check=True, capture_output=True)
        (folder / "guard_rules.json").write_text("{", encoding="utf-8")
        code, out, after = repaired(folder)
        check("b1 repair: one damaged file, from the project's git history", code == 0 and after == "runs" and "guard_rules.json" in out and "hook_guard.py" not in out.splitlines()[0], out[-400:])


def test_b1_the_installed_hook_is_the_safe_starter(tmp):
    """setup writes the command that survives a broken hook_guard.py, and the change from the old command takes no protection away; the way back does."""
    setup, guard = load_tool_240("setup_project_settings"), load_tool_240("hook_guard")
    command = setup.SAFE.as_posix()
    check("b1 starter: setup names it", command.endswith("/safe_hook_guard.py") and command in (TOOLS / "setup_project_settings.py").with_name("safe_hook_guard.py").as_posix())
    row = lambda name: json.dumps({"hooks": {"PreToolUse": [{"hooks": [{"type": "command", "command": f"python -I tools/{name} --mode ask"}]}]}})  # noqa: E731
    old, new = row("hook_guard.py"), row("safe_hook_guard.py")
    want = setup.hook_entry(None)
    before = json.loads(json.dumps(want).replace("safe_hook_guard.py", "hook_guard.py"))
    check("b1 starter: an entry with the old command is replaced on the next setup", setup.hook_entry_matches(want, want, exact=False)
          and not setup.hook_entry_matches(before, want, exact=False) and not setup.hook_entry_matches(before, want))
    check("b1 starter: to it is no loosening, back is", not guard.looser_settings(old, new) and guard.looser_settings(new, old) and guard.looser_settings(new, "{}"))
    data = guard.load_rules(str(TOOLS / "guard_rules.json"))
    call = {"tool_name": "Write", "cwd": str(tmp), "tool_input": {"file_path": str(TOOLS / "safe_hook_guard.py"), "content": "x"}}
    check("b1 starter: a guarded session does not edit it", any(h[1] == "G00" for h in guard.decide(data, "worker", call, str(TOOLS / "guard_rules.json"))))

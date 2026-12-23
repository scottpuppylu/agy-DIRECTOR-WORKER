"""6.0.0: the hook setup writes, run by the hook shell, when the project AND the tools stand in a folder whose name the shell would change
($, a backtick; a backslash where a name can hold one). test_pb2_hook_quote_shell has only the project in such a folder."""

B2A_ODD = ["a$dw", "b`dw"] + ([] if os.name == "nt" else ["c\\dw"])


def b2a_odd_hook(folder, swaps=()):
    """[what is wrong] with the hook command written by the setup of a copy of the tools in FOLDER, run through the shell."""
    tools, repo, wrong = folder / "tools", folder / "repo", []
    tools.mkdir(parents=True)
    repo.mkdir()
    for path in TOOLS.iterdir():
        if path.is_file() and path.suffix in (".py", ".json") and path.name != "selftest.py":
            shutil.copy2(path, tools / path.name)
    setup = tools / "setup_project_settings.py"
    text = setup.read_text(encoding="utf-8")
    for old, new in swaps:
        if text.count(old) != 1:
            return [f"NOT FOUND ONCE: {old}"]
        text = text.replace(old, new)
    setup.write_text(text, encoding="utf-8")
    subprocess.run(["git", "init", "-q"], cwd=repo, check=True)
    (repo / ".git" / "info" / "exclude").write_text(".claude/settings.local.json\n", encoding="utf-8")
    flag, log = repo / "PAUSE.flag", repo / "audit.jsonl"
    args = [sys.executable, "-I", "-X", "utf8", str(setup), "--repo", str(repo), "--only-this", "--guard-profile", "worker", "--guard-mode", "block", "--pause-flag", flag.as_posix(),
            "--audit-log", log.as_posix()]
    done = subprocess.run([*args, "--apply"], capture_output=True, encoding="utf-8", timeout=300)
    written = repo / ".claude" / "settings.local.json"
    if not written.is_file():
        return [f"nothing written: {done.returncode} {(done.stdout + done.stderr)[-300:]}"]
    command = json.loads(written.read_text(encoding="utf-8"))["hooks"]["PreToolUse"][0]["hooks"][0]["command"]
    if "safe_hook_guard.py" not in command:
        wrong.append(f"the starter is not in it: {command}")

    def ask(line):
        call = {"hook_event_name": "PreToolUse", "session_id": "odd", "tool_name": "Bash", "tool_input": {"command": line}, "cwd": str(repo)}
        got = subprocess.run([doctor_quote_bash(), "-c", command], input=json.dumps(call), capture_output=True, encoding="utf-8", timeout=300, cwd=repo)
        return got.returncode, got.stdout + got.stderr
    code, out = ask("python make.py")  # the starter alone (hook_guard not found) would stop this one
    if code != 0:
        wrong.append(f"a normal line: {code} {out[-300:]}")
    code, out = ask("git push --force origin main")
    if code != 2 or "[G0" not in out:
        wrong.append(f"a forced push is not stopped by the rules: {code} {out[-300:]}")
    if not log.is_file():
        wrong.append("the action log is not where it was asked for")
    flag.write_text("paused", encoding="utf-8")
    code, out = ask("python make.py")
    flag.unlink()
    if code != 2 or "PAUSED" not in out:
        wrong.append(f"the pause flag is not found: {code} {out[-300:]}")
    again = subprocess.run(args, capture_output=True, encoding="utf-8", timeout=300)
    if again.returncode != 0 or "RESULT OK" not in again.stdout:
        wrong.append(f"the setup does not know its own command again: {again.returncode} {again.stdout[-300:]}")
    return wrong


def test_b2a_hook_runs_from_a_folder_the_shell_would_change(tmp):
    """The starter, the rules, the pause flag and the log are all found from such a folder; written in double quotes they are not."""
    if not shutil.which("git") or doctor_quote_bash() is None:
        return skip("b2a hook from an odd folder", "no git or no bash (Git Bash on Windows)")
    for name in B2A_ODD:
        check(f"b2a hook in a folder named {name}: runs through the shell", not (left := b2a_odd_hook(tmp / "b2aodd" / name)), left)
    left = b2a_odd_hook(tmp / "b2aodd_old" / "a$dw", [('if kind == "d" and Q_SPECIAL.search(value) else text)', "if False else text)")])
    killed("b2a hook in an odd folder: the $ word keeps its double quotes", bool(left) and not left[0].startswith("NOT FOUND"))

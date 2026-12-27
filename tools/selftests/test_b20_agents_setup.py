"""6.0.0 KI-476: what setup_project_settings.py adds: two subagent definitions with few tools, the word before a compaction, time limits."""


def b20_project(folder, files=None):
    """A git project with a home folder of its own; ask(*options) runs the setup there."""
    top, home = folder / "p", folder / "home"
    home.mkdir(parents=True)
    f502_write(top, {"DIRECTOR/RESUME_STATE.md": "PROGRESS: a\nDOING: b\nNEXT_STEP: c\nCOMMS: NONE\n", **(files or {})})
    subprocess.run(["git", "init", "-q", str(top)], check=True, capture_output=True)
    (top / ".git/info").mkdir(exist_ok=True)
    (top / ".git/info/exclude").write_bytes(b"/.claude/settings.local.json\n/DIRECTOR/\n")

    def ask(*options):
        done = subprocess.run([sys.executable, "-I", "-X", "utf8", str(TOOLS / "setup_project_settings.py"), "--repo", str(top), *map(str, options)],
                              capture_output=True, encoding="utf-8", errors="replace", env=dict(os.environ, HOME=str(home), USERPROFILE=str(home)))
        return done.returncode, done.stdout + done.stderr
    return top, home, ask


def test_b20_agents_written_and_taken_back(tmp):
    """KI-476: written when the setup writes, no change of the project for git, taken out again on request and then left out."""
    top, home, ask = b20_project(tmp / "b20_ag")
    folder, exclude = top / ".claude/agents", top / ".git/info/exclude"
    code, out = ask()
    check("b20 476 a look writes nothing", "dw-worker, dw-reader not there yet" in out and not folder.exists(), out)
    code, out = ask("--apply")
    setup = load_tool_240("setup_project_settings")
    texts = {name: (TEMPLATES / "agents" / f"{name}.md").read_text(encoding="utf-8") for name in ("dw-worker", "dw-reader")}
    check("b20 476 the text of the tool is the one in templates/agents", setup.AGENTS == texts)
    check("b20 476 written", code == 0 and {p.stem: p.read_text(encoding="utf-8") for p in folder.glob("*.md")} == texts, out)
    said = subprocess.run(["git", "status", "--porcelain", "-uall"], cwd=top, capture_output=True, encoding="utf-8").stdout
    check("b20 476 no change of the project", said == "", said)
    for name, text in texts.items():
        head = text.split("---")[1]
        tools = next(line for line in head.splitlines() if line.startswith("tools:"))
        check(f"b20 476 {name}: no model by name, no tool that brings the others back", f"name: {name}\n" in head and "\nmodel:" not in head
              and not re.search(r"(?i)haiku|sonnet|opus|fable|gpt|gemini", text) and not re.search(r"Agent|SendMessage|Skill|ToolSearch|mcp", tools), head)
    code, out = ask()
    check("b20 476 in place: nothing is said", code == 0 and "AGENTS" not in out, out)
    code, out = ask("--no-agents")
    check("b20 476 a look takes nothing out", "to take out" in out and len(list(folder.glob("*.md"))) == 2, out)
    code, out = ask("--no-agents", "--apply")
    check("b20 476 taken out, with the lines it wrote", code == 0 and not folder.exists() and exclude.read_bytes() == b"/.claude/settings.local.json\n/DIRECTOR/\n", out)
    memory = json.loads((top / ".git/director-work-config.json").read_text(encoding="utf-8"))
    check("b20 476 an older setup is not given an option it does not know", "--no-agents" not in memory["options"], str(memory))
    ask("--apply")
    check("b20 476 the no holds for the next run", not folder.exists())
    ask("--agents", "--apply")
    ask("--apply")
    check("b20 476 until it is taken back", len(list(folder.glob("*.md"))) == 2)


def test_b20_agents_of_the_project_stay(tmp):
    """KI-476: a definition of that name that is not ours, or ours changed by hand, is not touched: not by the setup, not by --no-agents."""
    ours = load_tool_240("setup_project_settings").AGENTS
    theirs = "---\nname: dw-worker\ndescription: mine\n---\nmine\n"
    cases = (("its own", {".claude/agents/dw-worker.md": theirs}, "dw-worker"), ("ours, changed", {".claude/agents/dw-worker.md": ours["dw-worker"] + "\n- 一行自己的\n"}, "dw-worker"),
             ("another file, the same name", {".claude/agents/team/helper.md": theirs.replace("dw-worker", '"dw-reader"')}, "dw-reader"))
    for number, (name, files, who) in enumerate(cases):
        top, home, ask = b20_project(tmp / f"b20_own{number}", files)
        for options in (("--apply",), ("--no-agents", "--apply")):
            code, out = ask(*options)
            kept = all((top / file).read_bytes() == text.encode("utf-8") for file, text in files.items())
            check(f"b20 476 {name}: stays ({options[0]})", code == 0 and kept and (options[0] != "--apply" or f"{who}: " in out and "stays the one in use" in out), out)
            other = "dw-reader" if who == "dw-worker" else "dw-worker"
            check(f"b20 476 {name}: the other one comes and goes ({options[0]})", (top / f".claude/agents/{other}.md").exists() == (options[0] == "--apply"), out)
        check(f"b20 476 {name}: no second one beside it", who == "dw-worker" or not (top / ".claude/agents/dw-reader.md").exists())
    top, home, ask = b20_project(tmp / "b20_home")
    f502_write(home, {".claude/agents/w.md": theirs})
    code, out = ask("--apply")
    check("b20 476 the user's own one wins, and his folder is only read", code == 0 and not (top / ".claude/agents/dw-worker.md").exists()
          and [p.name for p in (home / ".claude").rglob("*") if p.is_file()] == ["w.md"], out)


def b20_as_510(settings, change=lambda data: None):
    """The file as 5.1.0 left it: hook_guard.py itself, no time limit, no onFailure without a profile, no PreCompact."""
    data = json.loads(settings.read_text(encoding="utf-8").replace("safe_hook_guard.py", "hook_guard.py"))
    for hook in (h for entries in data["hooks"].values() for e in entries for h in e["hooks"]):
        hook.pop("timeout", None)
        if "--profile" not in hook["command"]:
            hook.pop("onFailure", None)
    data["hooks"].pop("PreCompact", None)
    change(data)
    settings.write_text(json.dumps(data, ensure_ascii=False), encoding="utf-8")


def b20_hooks(settings):
    """{(event, program): hook}. hook_json.py (the Claude Code version) only gives the answer of the program after it another form;
    fast_start.py (KI-517) only starts the program after it."""
    return {(event, next((n for n in re.findall(r"[\w-]+\.py", h["command"]) if n not in ("hook_json.py", "fast_start.py")), "")): h for event, entries in json.loads(settings.read_text(encoding="utf-8"))["hooks"].items()
            for e in entries for h in e["hooks"]}


def test_b20_agents_hooks_say_how_long(tmp):
    """KI-476: a guard cut off by the time limit let the call through, and without a limit it could hold a session for ten minutes. New and old
    installations get both; what somebody set by hand stays."""
    top, home, ask = b20_project(tmp / "b20_time", {"DIRECTOR/director_work.json": '{"schema_version": 1}'})  # --stop-gate of the Claude Code version needs a config
    settings = top / ".claude/settings.local.json"
    options = ("--guard-mode", "block", "--hooks", "--audit-log", top / "DIRECTOR/a.jsonl", "--resume-inject", "DIRECTOR/RESUME_STATE.md", "--stop-gate")
    code, out = ask(*options, "--apply")
    hooks = b20_hooks(settings) if settings.is_file() else {}
    guard = hooks.get(("PreToolUse", "safe_hook_guard.py"), {})
    stop = hooks.get(("Stop", "stop_gate.py"), {})
    check("b20 476 new: each hook has its limit, the guard stops what it cannot check", code == 0 and guard.get("timeout") == 90 and guard.get("onFailure") == "block"
          and stop.get("timeout") == (60 if "hook_json.py" in stop.get("command", "") else 90) and {h.get("timeout") for (e, n), h in hooks.items() if n not in ("safe_hook_guard.py", "stop_gate.py")} == {60}
          and all("onFailure" not in h for (event, _), h in hooks.items() if event != "PreToolUse"), out + str(hooks))
    check("b20 476 new: a second look finds nothing to do", ask(*options)[0] == 0)

    b20_as_510(settings)
    code, out = ask(*options)
    check("b20 476 old: the look names what is missing", code == 1 and "hook timeout" in out and "hooks.PreToolUse matcher" in out and "hooks.PreCompact resume_inject.py" in out, out)
    code, out = ask(*options, "--apply")
    check("b20 476 old: brought up", code == 0 and b20_hooks(settings) == hooks, out + str(b20_hooks(settings)))

    own = [{"type": "command", "command": "python mine.py"}, {"type": "command", "command": f'"{pathlib.Path(sys.executable).as_posix()}" -I -X utf8 "{(TOOLS / "regress_all.py").as_posix()}"'}]

    def by_hand(data):
        entry = data["hooks"]["PreToolUse"][0]["hooks"][0]
        entry.update(timeout=25, onFailure="continue")
        data["hooks"]["SessionStart"][0]["hooks"][0]["timeout"] = 7
        data["hooks"]["PostToolUse"].append({"matcher": "Edit", "hooks": own})
    b20_as_510(settings, by_hand)
    code, out = ask(*options, "--apply")
    after = b20_hooks(settings)
    guard = after[("PreToolUse", "safe_hook_guard.py")]
    check("b20 476 by hand: the limit and the answer of the guard stay, though its command changes", code == 0 and (guard["timeout"], guard["onFailure"]) == (25, "continue"), out + str(guard))
    check("b20 476 by hand: another hook's limit stays", after[("SessionStart", "resume_inject.py")]["timeout"] == 7, str(after))
    entry = json.loads(settings.read_text(encoding="utf-8"))["hooks"]["PostToolUse"][-1]
    check("b20 476 hooks of the project are left as they are, also one that runs another tool of ours", entry["hooks"] == own, str(entry))
    code, out = ask(*options)
    check("b20 476 by hand: and it is in place", code == 0, out)
    code, out = ask("--guard-mode", "remind", *options[2:], "--apply")
    check("b20 476 by hand: also in another mode", b20_hooks(settings)[("PreToolUse", "safe_hook_guard.py")]["onFailure"] == "continue", out)

    setup = load_tool_240("setup_project_settings")
    entry = lambda *a, **k: setup.hook_entry(*a, **k)["hooks"][0].get("onFailure")  # noqa: E731
    check("b20 476 which guards stop", [entry(None), entry(None, mode="ask"), entry(None, mode="block"), entry(tmp), entry(None, "worker")]
          == ["block"] * 5)  # 6.1.0 (KI-556): the remind mode too
    with_profile = {"hooks": [{"command": 'python hook_guard.py --profile worker', "onFailure": "continue"}]}
    check("b20 476 with a profile it is always block, as before", setup.keep_failure(setup.hook_entry(None, "worker"), with_profile)["hooks"][0]["onFailure"] == "block")


def test_b20_resume_hooks_come_and_go_together(tmp):
    """KI-476: the word before a compaction comes with --resume-inject and goes with it. Whatever happens to its program it ends in 0: exit 2, also
    Python's own for a file that is not there, would stop every compaction."""
    top, home, ask = b20_project(tmp / "b20_pair")
    settings = top / ".claude/settings.local.json"
    f502_write(top, {".claude/settings.local.json": json.dumps({"hooks": {"SessionStart": [{"hooks": [{"type": "command", "command": "python mine.py"}]}]}})})
    code, out = ask("--hooks", "--apply")
    check("b20 476 not without --resume-inject", code == 0 and "PreCompact" not in settings.read_text(encoding="utf-8"), out)
    plain = json.loads(settings.read_text(encoding="utf-8"))
    code, out = ask("--hooks", "--resume-inject", "DIRECTOR/RESUME_STATE.md", "--apply")
    hooks = b20_hooks(settings)
    check("b20 476 both are there and tried", code == 0 and "resume_inject=0" in out and "resume_inject.before_compact=0" in out and ("PreCompact", "resume_inject.py") in hooks, out)
    line = hooks[("PreCompact", "resume_inject.py")]["command"]
    call = json.dumps({"hook_event_name": "PreCompact", "trigger": "auto", "session_id": "s"})

    def before(command):
        done = subprocess.run(shlex.split(command), input=call, capture_output=True, encoding="utf-8", cwd=top)
        return done.returncode, done.stdout
    code, said = before(line)
    check("b20 476 it says what to keep", code == 0 and "只出現在工具結果裡的結論" in said, said)
    f502_write(tmp / "b20_two", {"resume_inject.py": "import sys\nprint('x')\nsys.exit(2)\n"})
    here = (TOOLS / "resume_inject.py").as_posix()
    check("b20 476 a program that ends in 2 does not stop the compaction", before(line.replace(here, (tmp / "b20_two/resume_inject.py").as_posix())) == (0, "x\n"))
    check("b20 476 nor one that is not there", before(line.replace(here, (tmp / "b20_two/gone.py").as_posix())) == (0, ""))
    def cap(*options, config=None):
        """The --max-bytes of the hook after an --apply with these options."""
        made = {"DIRECTOR/director_work.json": json.dumps({"schema_version": 1, "resume_inject": "DIRECTOR/RESUME_STATE.md", **(config or {})})}
        f502_write(top, made if config else {})
        code, out = ask("--hooks", *options, "--apply")
        for file in (top / "DIRECTOR/director_work.json", top / ".git/director-work-config.json"):
            file.unlink(missing_ok=True)
        return code, re.findall(r"--max-bytes (\d+)", b20_hooks(settings)[("SessionStart", "resume_inject.py")]["command"])
    resume = ("--resume-inject", "DIRECTOR/RESUME_STATE.md")
    settings.write_text(settings.read_text(encoding="utf-8").replace('RESUME_STATE.md\\""', 'RESUME_STATE.md\\" --max-bytes 2048"', 1), encoding="utf-8")
    check("b20 476 a cap written into the command by hand stays", "--max-bytes 2048" in settings.read_text(encoding="utf-8") and cap(*resume) == (0, ["2048"]))
    check("b20 476 a cap in the config is the one used, whatever the number", [cap(config={"resume_max_bytes": n}) for n in (2048, 3072, 5000)]
          == [(0, ["2048"]), (0, ["3072"]), (0, ["5000"])])
    long = "LANG: " + "x" * 30000 + "\nPROGRESS: a\nDOING: b\nNEXT_STEP: " + "y" * 30000 + "\nCOMMS: NONE\n"
    f502_write(top, {"DIRECTOR/RESUME_STATE.md": long})
    code, said = before(line)
    check("b20 476 under the 10,000 characters Claude Code takes, whatever is in the file", code == 0 and 300 < len(said) < 3000, str(len(said)))
    f502_write(top, {"DIRECTOR/director_work.json": json.dumps({"schema_version": 1, "resume_inject": "DIRECTOR/RESUME_STATE.md"})})
    code, out = ask("--no-resume-inject", "--hooks", "--apply")
    check("b20 476 not taken out against the project's config", code == 1 and "take it out there first" in out and ("PreCompact", "resume_inject.py") in b20_hooks(settings), out)
    (top / "DIRECTOR/director_work.json").unlink()
    (top / ".git/director-work-config.json").unlink(missing_ok=True)
    code, out = ask("--no-resume-inject", "--hooks", "--apply")
    check("b20 476 out together, the rest as it was", code == 0 and json.loads(settings.read_text(encoding="utf-8")) == plain, out)
    check("b20 476 and they stay out", ask("--hooks", "--apply")[0] == 0 and json.loads(settings.read_text(encoding="utf-8")) == plain)

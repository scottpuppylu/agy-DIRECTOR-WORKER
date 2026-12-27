"""6.0.0 乙3b, the three added at the end: which line names an old rule pack (KI-404, place 37), the project's own checks are tried at an install (B12), the check before a stop is offered once (B1)."""


def b3b_versions(module, root):
    """{the last word of the line: (is it certain, what it says)} of the lines install.old_versions names."""
    f502_write(root, {"DIRECTOR/INDEX.md": "\n".join([
        "規則包：DIRECTOR-WORK 5.1.0 one", "規則包版本是 v5.1.0 two", "DW_RULES = 5.1.0 three", "DW 5.1.0 needs Python 3.11.0 four",
        "DW needs Python 3.11.0 five", "the library is 1.2.3 six", "規則包 6.0.0 seven", "the editor add-on 5.0.9 eight", "this project follows DIRECTOR-WORK 5.1.0 nine"]) + "\n"})
    lines = (root / "DIRECTOR" / "INDEX.md").read_text(encoding="utf-8").splitlines()
    out = {}
    for said in module.old_versions(root / "DIRECTOR" / "tools", "6.0.0", "5.0.9"):
        n = int(re.search(r"INDEX\.md:(\d+)", said)[1])
        out[lines[n - 1].split()[-1]] = (module.NOT_SURE not in said, re.search(r"says (.+), the tools", said)[1])
    return out


def test_b3b_which_line_names_the_pack(tmp):
    """KI-404 (place 37), KI-515: only a field holds the pack's version for certain; its name in a sentence with another number is a hint, and --write leaves it alone."""
    install = load_tool_240("install")
    said, want = b3b_versions(install, tmp / "v"), {"one": (True, "5.1.0"), "three": (True, "5.1.0"), "eight": (False, "5.0.9"), "nine": (False, "5.1.0")}
    check("b3b 37: what is certain, what is only a hint, and what is neither", said == want, str(said))
    root = tmp / "w"
    f502_write(root, {"DIRECTOR/DIRECTOR_LOG.md": "# log\n", "DIRECTOR/INDEX.md": "DW_RULES = 5.1.0\nDW needs Python 3.11.0\n"})
    code, out = run("migrate_check.py", "--project", root, "--write")
    text = (root / "DIRECTOR" / "INDEX.md").read_text(encoding="utf-8")
    check("b3b 37: --write changes the pack's version and not another program's", code == 0 and "3.11.0\n" in text and "DW_RULES = 5.1.0" not in text, text + out[-600:])


def test_b3b_own_checks_are_tried(tmp):
    """B12: an install tries the project's own checks once with the new tools: a broken one is named and stops nothing."""
    install = load_tool_240("install")
    tools = tmp / "own" / "DIRECTOR" / "tools"
    check("b3b own checks: a project without any hears nothing", install.own_checks(tools) == [])
    good = "def check(gate, facts):\n    return []\n"
    for name, text, what in (("good", good, "~ LOCAL_CHECKS: files=1 broken=0"), ("bad", "def check(:\n", "BROKEN mine.py")):
        f502_write(tools, {"local_checks/mine.py": text})
        code, out = run("install.py", "install", "--rules", TOOLS.parent, "--to", tools, "--execute")
        check(f"b3b own checks: {name}: tried, and the install is done", code == 0 and "INSTALL: DONE" in out and what in out, out[-900:])
        shutil.rmtree(tools)


def b3b_offer(tmp, hooks, record=None, module=None):
    repo = tmp / "DIRECTOR"
    f502_write(tmp, {"DIRECTOR/director_work.json": '{\n  "schema_version": 1\n}\n', ".claude/settings.local.json": json.dumps({"hooks": hooks}), **({"DIRECTOR/UPGRADES.md": record} if record else {})})
    module = module or load_tool_240("install")
    return "\n".join(module.upgrade_lines(repo / "tools", TOOLS.parent, "6.0.0", "5.1.0", True))


def test_b3b_stop_check_is_offered_once(tmp):
    """B1: a project that runs hooks but not the check before a stop is asked once, at an upgrade; yes adds that one hook and nothing else; no answer is never asked again."""
    own = {"PreToolUse": [{"matcher": "Bash", "hooks": [{"type": "command", "command": "python mine.py"}]}]}
    repo = repo_502(tmp / "ask")
    f502_write(repo, {".gitignore": ".claude/settings.local.json\n"})
    out = b3b_offer(repo, own)
    if load_tool_240("variant_info").hook_files() is not None:  # a platform edition: its own setup connects the check, so Claude Code's settings are not asked about
        return check("b3b stop check: a platform with its own hook files is not asked", "[stop_gate]" not in out, out)
    check("b3b stop check: offered at the upgrade", "停下前先檢查" in out and "[stop_gate]" in out, out)
    check("b3b stop check: not asked a second time", "[stop_gate]" not in b3b_offer(repo, own) and "[stop_gate]" not in run("migrate_check.py", "--project", repo)[1])
    code, out = run("migrate_check.py", "--project", repo, "--answer", "stop_gate=change", "--words", "接上")
    data = json.loads((repo / "DIRECTOR" / "director_work.json").read_text(encoding="utf-8"))
    check("b3b stop check: yes is kept and the one command is printed", code == 0 and data == {"stop_gate_hook": True, "schema_version": 1} and "--stop-gate-only" in out, out)
    line = next((x.split("：", 1)[1] for x in out.splitlines() if x.startswith("NEXT 接上")), "")
    line = [w.strip('"') for w in re.findall(r'"[^"]*"|\S+', line)]
    line[4:5] = [str(TOOLS / "setup_project_settings.py")]
    done = subprocess.run(line, capture_output=True, encoding="utf-8", errors="replace")
    now = json.loads((repo / ".claude" / "settings.local.json").read_text(encoding="utf-8"))
    check("b3b stop check: that hook and nothing else", done.returncode == 0 and "STOP_GATE: SET" in done.stdout and list(now) == ["hooks"] and sorted(now["hooks"]) == ["PreToolUse", "Stop"]
          and now["hooks"]["PreToolUse"] == own["PreToolUse"] and "stop_gate.py" in str(now["hooks"]["Stop"]), done.stdout + done.stderr + str(now))
    again = subprocess.run(line, capture_output=True, encoding="utf-8", errors="replace")
    check("b3b stop check: a second time changes nothing", again.returncode == 0 and "already there" in again.stdout, again.stdout + again.stderr)
    for name, hooks in {"it is there": {"Stop": [{"hooks": [{"type": "command", "command": 'python "x/stop_gate.py" --hook stop'}]}]}, "no hooks at all": {}}.items():
        other = repo_502(tmp / name.replace(" ", "_"))
        check(f"b3b stop check: not offered when {name}", "[stop_gate]" not in b3b_offer(other, hooks))

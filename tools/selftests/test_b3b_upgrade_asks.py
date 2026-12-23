"""6.0.0 乙3b: what an upgrade asks once and makes, and which old settings it changes by itself (KI-360, KI-422, KI-426)."""


def test_b3b_asked_once(tmp):
    """KI-360, KI-422: DW's old 250000 and the checks the project has switched off are asked about in one message; without an answer all stays."""
    migrate, root = load_tool_240("migrate_check"), tmp / "asks"
    asked = not load_tool_240("variant_info").without("compact_window")  # a platform without that setting: the question is not there, and 250000 stays
    director, config = root / "DIRECTOR", root / "DIRECTOR" / "director_work.json"
    text = ('{\n  "window": 250000,\n  "inject_scan": false,\n  "runtime": {\n    "danger": {"off": ["D03", "D06"]},\n    "hints": {"off": ["H-355"]},\n'
            '    "stop_gate": {"done_needs_output": false}\n  },\n  "project_rules": [{"rule": "nothing_checked", "use": "off", "source": "CLAUDE.md:1"}],\n  "mine": [1,2]\n}\n')
    f502_write(root, {"DIRECTOR/director_work.json": text, "DIRECTOR/DIRECTOR_LOG.md": "# log\n", "CLAUDE.md": "x\n"})
    asks = {q["key"]: q["ask"] for q in migrate.questions(director, config)}
    want = {"window", "inject_scan", "danger:D03", "danger:D06", "hints:H-355", "stop_gate.done_needs_output", "rule:nothing_checked"} - (set() if asked else {"window"})
    check("b3b asks: each of them, nothing else", set(asks) == want, str(sorted(set(asks) ^ want)))
    check("b3b asks: 40 萬 with why, and that it is a calculation", not asked or all(w in asks.get("window", "") for w in ("40 萬", "兩到四成", "不是實測")), asks.get("window"))
    check("b3b asks: a deletion is still asked about with the rule off", "每次先問你" in migrate.STILL_ASKED["D04"] and all("同意了也不由 AI 做" in asks.get(f"danger:{i}", migrate.STILL_ASKED[i]) for i in ("D01", "D02", "D03", "D05")), str(asks))
    for other in ('{"window": 300000}', '{"window": 400000}', "{}", '{"runtime": {"danger": {"off": []}, "loop_guard": {}}}'):
        config.write_text(other, encoding="utf-8")
        check(f"b3b asks: nothing for {other}", not migrate.questions(director, config))
    config.write_text("{}", encoding="utf-8")
    check("b3b asks: 250000 only in the settings file", [q["key"] for q in migrate.questions(director, config, [250000])] == ["window"] * asked
          and not migrate.questions(director, config, [300000]))
    config.write_text(text, encoding="utf-8")
    call = lambda *args: run("migrate_check.py", "--project", root, *args)  # noqa: E731
    code, out = call()
    check("b3b asks: one list, a no-answer changes nothing", code == 0 and out.count("ASK_USER") == 1 and "[danger:D06]" in out and config.read_text(encoding="utf-8") == text, out[-900:])
    expect("b3b asks: his words are needed", "migrate_check.py", 2, "--project", root, "--answer", "inject_scan=change", says="--words")
    expect("b3b asks: a key that is not open", "migrate_check.py", 2, "--project", root, "--answer", "danger:D01=keep", "--words", "x", says="danger:D01")
    code, out = call(*["--answer", "window=change"] * asked, "--answer", "danger:D03=keep", "--answer", "danger:D06=change", "--answer", "stop_gate.done_needs_output=change",
                     "--answer", "rule:nothing_checked=change", "--answer", "inject_scan=change", "--words", "照你說的|改，D03 照舊")
    now = json.loads(config.read_text(encoding="utf-8"))
    check("b3b asks: only what he said yes to is changed", code == 0 and now == {"window": 400000 if asked else 250000, "inject_scan": True, "runtime": {
        "danger": {"off": ["D03"]}, "hints": {"off": ["H-355"]}, "stop_gate": {"done_needs_output": True}}, "project_rules": [], "mine": [1, 2]}, str(now))
    check("b3b asks: the file from before is kept", any(p.read_bytes().decode("utf-8").replace("\r\n", "\n") == text for p in director.rglob("director_work.json") if p != config))
    record = (director / "UPGRADES.md").read_text(encoding="utf-8")
    check("b3b asks: his words are in the record", record.count("照你說的／改，D03 照舊") == 5 + asked and "| danger:D03 | 關著 | 照舊 |" in record, record)
    code, out = call()
    check("b3b asks: only what he has not answered is still open", "[hints:H-355]" in out and "D03" not in out and "[window]" not in out, out[-900:])


def test_b3b_text_of_the_config(tmp):
    """KI-360: one value of the config is changed and the rest of its text stays as the project wrote it."""
    migrate = load_tool_240("migrate_check")
    for text, key, want in ((' {"window": 250000,\t"a":1}', "window", ' {"window": 400000,\t"a":1}'),
                            ('{"runtime": {"danger": {"off": ["D01", "D02"]}}, "x": ["D01", "D02"]}', "danger:D02", '{"runtime": {"danger": {"off": ["D01"]}}, "x": ["D01", "D02"]}'),
                            ('{"x":\n [1], "inject_scan": false}', "inject_scan", '{"x":\n [1], "inject_scan": true}')):
        got = migrate.change_config(text, key)
        check(f"b3b config {key}: only that value", got == want, got)


def test_b3b_empty_tables(tmp):
    """KI-422: an upgrade makes the two tables --final reads, empty, and never touches one that is there or that the project keeps elsewhere."""
    install, gate = load_tool_240("install"), load_tool_240("gate_check")
    root = tmp / "papers"
    f502_write(root, {"DIRECTOR/director_work.json": "{}", "CLAUDE.md": "x\n"})
    director = root / "DIRECTOR"
    made = install.papers(director / "tools", TOOLS.parent)
    check("b3b tables: both are made", len(made) == 2 and (director / "KNOWN_ISSUES.md").is_file() and (director / "ANTI_REPEAT_INDEX.md").is_file(), str(made))
    for name in ("KNOWN_ISSUES.md", "ANTI_REPEAT_INDEX.md"):
        rows = [line for line in (director / name).read_text(encoding="utf-8").splitlines() if line.startswith("|")]
        check(f"b3b tables: {name} has its columns and no example row", rows and len(rows) % 2 == 0 and all(set(r) <= set("|- ") for r in rows[1::2])
              and not any(set(r) <= set("|- ") for r in rows[::2]), str(rows))
    said = gate.anti_repeat_problems(director, []), gate.known_issues_problems(director, None, [])
    check("b3b tables: --final has nothing to say about empty ones", said == ([], []), str(said))
    (director / "KNOWN_ISSUES.md").write_text("mine\n", encoding="utf-8")
    check("b3b tables: one that is there stays", not install.papers(director / "tools", TOOLS.parent) and (director / "KNOWN_ISSUES.md").read_text(encoding="utf-8") == "mine\n")
    other = tmp / "papers2"
    f502_write(other, {"CLAUDE.md": "x\n", "DIRECTOR/director_work.json": json.dumps({"project_rules": [
        {"rule": "known_issues_file", "use": "off", "source": "CLAUDE.md:1"}, {"rule": "anti_repeat_file", "use": "docs/LESSONS.md", "source": "CLAUDE.md:1"}]})})
    check("b3b tables: the project's own place or `off` is respected", not install.papers(other / "DIRECTOR/tools", TOOLS.parent) and not list(other.rglob("KNOWN_ISSUES.md")))


def test_b3b_window(tmp):
    """KI-360: 400000 for a project without a number; one that is there stays unless it is given."""
    repo = repo_502(tmp / "window")
    (repo / ".gitignore").write_text(".claude/settings.local.json\n", encoding="utf-8")
    path = repo / ".claude" / "settings.local.json"

    def now(*args):
        code, out = run("setup_project_settings.py", "--repo", repo, *args, "--apply")
        data = json.loads(path.read_text(encoding="utf-8"))
        return data["autoCompactWindow"], data["env"]["CLAUDE_CODE_AUTO_COMPACT_WINDOW"]
    check("b3b window: a new project gets 400000", now() == (400000, "400000"))
    for number in (250000, 300000):
        check(f"b3b window: {number} is set", now("--window", number) == (number, str(number)))
        memory = repo / ".git" / "director-work-config.json"
        memory.unlink(missing_ok=True)  # an upgrade that does not say a number
        check(f"b3b window: {number} stays without a word about it", now() == (number, str(number)))


def test_b3b_poll_hint_matcher(tmp):
    """KI-426: the matcher DW gave before is widened; the project's own matcher and its own hooks stay."""
    setup = load_tool_240("setup_project_settings")
    ours, theirs = {"type": "command", "command": "py x/DIRECTOR/tools/poll_hint.py"}, {"type": "command", "command": "python mine.py"}
    wide = setup.POLL_MATCHER
    cases = [("DW's old one", [("Bash|PowerShell", [ours])], [(wide, [ours])]), ("the other order", [("PowerShell|Bash", [ours])], [(wide, [ours])]),
             ("shared with a project hook", [("Bash|PowerShell", [theirs, ours])], [("Bash|PowerShell", [theirs]), (wide, [ours])]),
             ("the project's choice", [("Bash", [ours])], None), ("every tool", [("*", [ours])], None), ("new already", [(wide, [ours])], None),
             ("not poll_hint", [("Bash|PowerShell", [theirs])], None), ("none", [], None)]

    def wrong(module):
        out = []
        for name, before, after in cases:
            entries = [{"matcher": m, "hooks": list(hooks)} for m, hooks in before]
            got = module.poll_wider({"hooks": {"PostToolUse": entries}})
            if got != (None if after is None else [{"matcher": m, "hooks": hooks} for m, hooks in after]):
                out.append((name, got))
        return out
    check("b3b poll_hint matcher", not wrong(setup), str(wrong(setup)))
    check("b3b poll_hint: the project's hook is not lost", all(theirs in e["hooks"] for e in setup.poll_wider({"hooks": {"PostToolUse": [{"matcher": "Bash|PowerShell", "hooks": [theirs, ours]}]}})[:1]))
    readme = (TOOLS / "README.md").read_text(encoding="utf-8")
    check("b3b poll_hint: tools/README.md gives the same matcher", f'"{wide}"' in readme or f"`{wide}`" in readme.replace("\\|", "|"))

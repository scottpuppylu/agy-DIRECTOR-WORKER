"""6.0.0 KI-442: that the usage cannot be read is said once in a conversation. KI-444: doctor reads the hook files of the platform."""


def test_b20_usage_unknown_once(tmp):
    """KI-442: the same reason once in a conversation, a new one again; the wrap-up and stop lines on every call as before."""
    d = tmp / "b20usage"
    usage, cfg = d / "usage.json", f502_write(d, {"director_work.json": json.dumps({"runtime": {"usage": {"file": "usage.json"}}})}) / "director_work.json"

    def level(pct):
        usage.write_text(json.dumps({"rate_limits": {"five_hour": {"used_percentage": pct}}}), encoding="utf-8")

    def wrong(module):
        bad = []
        shutil.rmtree(d / ".dw_state", ignore_errors=True)
        usage.unlink(missing_ok=True)
        rt = module.rt

        def call(name, want, session="S1", command="git status", agent=None, config=cfg):
            data = {"tool_name": "Bash", "tool_input": {"command": command}, "cwd": str(d), "agent_id": agent, **({"session_id": session} if session else {})}
            rt.read_hook_input = lambda: data
            code, out = main_out(module, "--hook", "pre-tool", "--config", config)
            if (code, want in out if want else not out.strip()) != (2 if want == "USAGE_STOP" else 0, True):
                bad.append(f"{name}: {code} {out.strip()[:200]!r}, wanted {want!r}")
        lost, heavy = "USAGE_UNKNOWN cannot read", "python -I -X utf8 tools/selftest.py"
        call("the first call of a conversation", lost)
        call("the second", "")
        call("the third, another command", "", command=heavy)
        call("another conversation", lost, session="S2")
        call("a subagent has a conversation of its own", lost, agent="a1")
        call("that subagent again", "", agent="a1")
        call("no session named: always", lost, session=None)
        call("no session named, again", lost, session=None)
        usage.write_text("{broken", encoding="utf-8")
        call("another reason", "USAGE_UNKNOWN not JSON")
        call("that reason again", "")
        level(82)
        call("the wrap-up line", "USAGE_WRAP_UP")
        call("the wrap-up line on every call", "USAGE_WRAP_UP")
        level(90)
        call("the stop line blocks", "USAGE_STOP", command=heavy)
        call("and blocks again", "USAGE_STOP", command=heavy)
        call("light work at the stop line is reminded every time", "USAGE_WRAP_UP")
        usage.write_text("{broken", encoding="utf-8")
        call("it was known in between: said again", "USAGE_UNKNOWN not JSON")
        call("and once", "")
        (d / "bad.json").write_text('{"runtime": 1}', encoding="utf-8")
        call("a config that cannot be read", "USAGE_UNKNOWN", session="S3", config=d / "bad.json")
        call("the same config again", "", session="S3", config=d / "bad.json")
        return bad
    check("b20 442 said once, the lines on every call", not (left := wrong(load_tool_240("usage_line"))), "\n".join(left))
    for name, swap in (("said on every call", ("        if said.get(who) == why:", "        if False:")),
                       ("never again after it was known", ("    unknown_once(call, None, folder)\n", "")),
                       ("one conversation silences the other", ('    who, left = f"{session}/{call.get(\'agent_id\') or \'\'}", why', '    who, left = "-", why'))):
        module = mutant(TOOLS / "usage_line.py", [swap], f"b20_442_{name}")
        if module:
            killed(f"b20 442 {name}", wrong(module))
    module = load_tool_240("usage_line")
    module.rt.ready_state_dir = lambda folder: (_ for _ in ()).throw(OSError("read only"))
    module.rt.read_hook_input = lambda: {"tool_name": "Bash", "tool_input": {"command": "git status"}, "session_id": "S9", "cwd": str(d)}
    out = [main_out(module, "--hook", "pre-tool", "--config", cfg)[1] for _ in range(2)]
    check("b20 442 no place to keep it: said once per call, never lost", all(o.count("USAGE_UNKNOWN") == 1 for o in out), out)


def test_b20_doctor_reads_the_platform(tmp):
    """KI-444: on a platform with hook files of its own doctor looks there, says what it did not run, and still says what is missing."""
    d = tmp / "b20doctor"
    repo, home, dw = d7_git_repo(d / "proj"), d / "home", d / "dw"
    (home / ".claude").mkdir(parents=True)
    (repo / ".own").mkdir()
    program = f502_write(repo, {"DIRECTOR/adapters/x/x_hook.py": "print(1)\n"}) / "DIRECTOR" / "adapters" / "x" / "x_hook.py"
    named = {"files": [".own/hooks.json", "~/.own/hooks.json"], "runs": {"x_hook.py": {"PreToolUse": ["hook_guard"], "PostToolUse": ["audit_log"]}}}

    def variant(value):
        f502_write(dw, {"tools/x.txt": "", "adapters/x/VARIANT.json": json.dumps({"hook_files": value} if value else {})})

    def hooks(*events, at=repo, path=program):
        f502_write(at, {".own/hooks.json": json.dumps({"hooks": {e: [{"hooks": [{"type": "command", "command": f"& 'python' '-I' '{path}' '--director' 'x'"}]}] for e in events}})})

    def said(*more):
        out = run("doctor.py", "--repo", repo, "--home", home, "--managed", d / "managed.json", "--variant-tools", dw / "tools", *more)[1]
        return {row.split(":", 1)[0]: row for row in (" ".join(line.split()) for line in out.splitlines()) if re.match(r"[A-Z_]+ (hook|audit|install)", row)}, out
    variant(named)
    hooks("PreToolUse", "PostToolUse")
    rows, out = said()
    check("b20 444 wired: not called missing, and not called tested", "CONFIGURED_NOT_VERIFIED hook_guard" in rows and "CONFIGURED_NOT_VERIFIED audit_log" in rows
          and "not run here" in rows["CONFIGURED_NOT_VERIFIED hook_guard"] and "WARN hook_guard pre-tool" not in rows, out)
    hooks("Stop")
    rows, out = said()
    check("b20 444 not wired is still missing", "MISSING hook_guard" in rows and "MISSING audit_log" in rows and ".own/hooks.json" in rows["MISSING hook_guard"], out)
    hooks("PreToolUse", path=repo / "gone" / "x_hook.py")
    rows, out = said()
    check("b20 444 wired to a program that is gone", "NOT_ENFORCED hook_guard" in rows and "NOT_ENFORCED hook script" in rows, out)
    (repo / ".own" / "hooks.json").unlink()
    rows, out = said()
    check("b20 444 no hook file at all", "MISSING hook_guard" in rows and "MISSING audit_log" in rows, out)
    hooks("PreToolUse", "PostToolUse", at=home)
    rows, out = said()
    check("b20 444 the one in the home folder counts", "CONFIGURED_NOT_VERIFIED hook_guard" in rows, out)
    log = d / "actions.jsonl"
    rg_hook_400("audit_log.py", ["append", "--log", log], {"hook_event_name": "PostToolUse", "session_id": "S1", "tool_name": "Bash", "tool_input": {"command": "ls"}})
    usual = repo / ".git" / "director-audit" / f"{repo.name}-host.jsonl"
    usual.parent.mkdir()
    shutil.copy(log, usual)
    hooks("PreToolUse", at=home)
    rows, out = said()
    check("b20 444 the usual log is there: the adapter writes it without a word in a settings file", "CONFIGURED_NOT_VERIFIED audit_log" in rows, out)
    hooks("SessionStart", at=home)
    rows, out = said()
    check("b20 444 an old log and no hook any more is still missing", "MISSING audit_log" in rows, out)
    usual.unlink()
    cfg = f502_write(d, {"director_work.json": json.dumps({"audit_log": log.as_posix()})}) / "director_work.json"
    hooks("PreToolUse", at=home)
    rows, out = said("--config", cfg)
    check("b20 444 a log the adapter writes itself is verified", "ENFORCED audit_log" in rows, out)
    log.write_text(log.read_text(encoding="utf-8").replace("Bash", "Bosh"), encoding="utf-8")
    rows, out = said("--config", cfg)
    check("b20 444 and a changed log is found", "NOT_ENFORCED audit_log" in rows, out)
    variant({"none": "no hook file here"})
    rows, out = said()
    check("b20 444 a platform without a hook file: not checked, not missing, no pass", "INFO hook_guard" in rows and "not checked" in rows["INFO hook_guard"]
          and "MISSING hook_guard" not in rows, out)
    variant({"files": 3})
    rows, out = said()
    check("b20 444 a field that cannot be read is said", "WARN hook files" in rows and "MISSING hook_guard" not in rows, out)
    variant(None)
    rows, out = said()
    check("b20 444 Claude Code's settings count where no variant names files", "MISSING hook_guard" in rows and "setup_project_settings.py" in rows["MISSING hook_guard"], out)

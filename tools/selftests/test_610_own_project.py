"""6.1.0 KI-521: a DIRECTOR at the top of a disk or in the home folder is that folder's own. Tools started in a loose folder below it wrote approvals,
reminders and questions there. A folder made here is the home folder of the tools under test; no real drive root is looked at."""
import contextlib


def disk_521(tmp, name):
    """home/ is wide. DIRECTOR/ in it is an old project with a log, settings and records; loose/ belongs to nobody; repo/ is a git project without
    a DIRECTOR; app/ is a project without git; owner/ has the DIRECTOR beside its worktree."""
    home = (tmp / name / "home").resolve()
    f502_write(home, {"DIRECTOR/DIRECTOR_LOG.md": "x\n", "DIRECTOR/BRIEF.md": "# x\n", "loose/deep/x.txt": "x\n", "loose/BRIEF.md": "# x\n",
                      "DIRECTOR/director_work.json": json.dumps({"runtime": {"roles": {"director_sessions": ["the-director"]}}}),
                      "app/DIRECTOR/DIRECTOR_LOG.md": "x\n", "app/src/deep/x.txt": "x\n", "repo/src/x.py": "x\n",
                      "owner/DIRECTOR/director_work.json": "{}", "owner/tree/x.txt": "x\n"})
    for repo in ("repo", "owner/tree"):
        subprocess.run(["git", "init", "-q", str(home / repo)], check=True, capture_output=True)
    return home


@contextlib.contextmanager
def at_home_521(home):
    kept = {k: os.environ.get(k) for k in ("HOME", "USERPROFILE", "CLAUDE_CODE_SESSION_ID", "CLAUDE_CONFIG_DIR", "CLAUDE_PROJECT_DIR")}
    try:
        for key in kept:
            os.environ.pop(key, None)
        os.environ.update(HOME=str(home), USERPROFILE=str(home))
        yield
    finally:
        for key, value in kept.items():
            os.environ.pop(key, None)
            os.environ.update({} if value is None else {key: value})


def tool_521(cwd, name, *args, call=None):
    """(exit code, what it printed) of a tool started in CWD; CALL: the input of a hook."""
    done = subprocess.run([sys.executable, "-I", "-X", "utf8", str(TOOLS / name), *map(str, args)], cwd=cwd, capture_output=True, encoding="utf-8",
                          input=json.dumps({"cwd": str(cwd), "session_id": "s-521", **call}) if call is not None else "")
    return done.returncode, done.stdout + done.stderr


def alone_521(runtime, home):
    """A checkout above the temporary folder says nothing here."""
    real = runtime.git_folders

    def git_folders(folder):
        top, common = real(folder)
        return (top, common) if top and (top == home or home in top.parents) else (None, None)
    runtime.git_folders = git_folders
    return runtime


def all_521(folder):
    """{file: its bytes} below FOLDER."""
    return {p.relative_to(folder).as_posix(): p.read_bytes() for p in sorted(folder.rglob("*")) if p.is_file()}


def wrong_521(runtime, home):
    """The places the lookup gets wrong."""
    state, far = ".dw_state", home / "DIRECTOR"
    cases = {
        "loose folder": (home / "loose", None), "deep below it": (home / "loose/deep", None),
        "in the wide folder itself": (home, far / state), "in its DIRECTOR": (far, far / state), "below its DIRECTOR": (far / "orders", far / state),
        "a project without git, from deep inside": (home / "app/src/deep", home / "app/DIRECTOR" / state), "a git project without DIRECTOR": (home / "repo/src", None),
    }
    out = [f"{name}: {runtime.project_state(folder)}" for name, (folder, want) in cases.items() if runtime.project_state(folder) != want]
    out += [f"state of {name}: {runtime.state_home(folder)}" for name, folder, want in (("loose", home / "loose", home / "loose" / state), ("repo", home / "repo/src", home / "repo" / state),
            ("home", home, far / state)) if runtime.state_home(folder) != want]
    config = far / "director_work.json"
    out += [f"config of {name}: {got}" for name, got, want in (
        ("a loose folder", runtime.config_for(home / "loose"), None), ("a repo below the wide folder", runtime.config_for(home / "repo"), None),
        ("the wide folder", runtime.config_for(home), str(config)), ("one that is given", runtime.config_for(home / "loose", str(config)), str(config)),
        ("a guard", runtime.config_for(home / "repo", stops=True), str(config)),
        ("DIRECTOR beside a worktree", runtime.config_for(home / "owner/tree"), str(home / "owner/DIRECTOR/director_work.json")),
        ("records of tools", runtime.tool_home(home / "loose"), None)) if got != want]
    out += [f"said in {name}: {runtime.no_project(folder)}" for name, folder, want in (("loose", home / "loose", True), ("repo", home / "repo", True), ("home", home, False),
            ("app", home / "app/src", False), ("owner", home / "owner/tree", False)) if ("這裡找不到專案" in runtime.no_project(folder)) != want]
    return out


def test_610_a_disk_is_no_project(tmp):
    """Where a tool finds its project: a wide folder counts from inside, when it is given, or when both are in one checkout."""
    home = disk_521(tmp, "k521a")
    with at_home_521(home):
        runtime = alone_521(load_tool_240("_runtime"), home)
        wrong = wrong_521(runtime, home)
        check("ki521 the place of a project", not wrong, wrong)
        top = pathlib.Path(home.anchor)
        check("ki521 the top of a disk is wide, a folder is not", runtime.wide(top) and runtime.wide(home) and not runtime.wide(home.parent) and not runtime.wide(home / "app"))
        config = home / "DIRECTOR/director_work.json"
        runtime.remember_config(home / "repo", config)
        check("ki521 a repo that was set up with it goes on with it", runtime.config_for(home / "repo") == str(config) and not runtime.no_project(home / "repo"))
        (home / "repo/.git" / runtime.CONFIG_MEMORY).unlink()
        for name, swaps in (("nobody stops at a wide folder", [("        if far and not passed:\n            break\n", ""), ("STATE_DIR_NAME if far == passed else None", "STATE_DIR_NAME")]),
                            ("the wide folder itself is refused", [("far = place != folder and wide(place)", "far = wide(place)")]),
                            ("home is not wide", [("return place.parent == place or place in (pathlib.Path.home(), pathlib.Path.home().resolve())", "return place.parent == place")]),
                            ("settings beside a folder count everywhere", [("if stops or not wide(top.parent) else []", "")]),
                            ("a guard loses the settings", [("if stops or not wide(top.parent) else []", "if not wide(top.parent) else []")]),
                            ("DIRECTOR beside a worktree is lost", [("if stops or not wide(top.parent) else []", "if stops else []")])):
            module = mutant(TOOLS / "_runtime.py", swaps, "ki521_mutant")
            if module is not None:
                killed(f"ki521 {name}", wrong_521(alone_521(module, home), home))
        subprocess.run(["git", "init", "-q", str(home)], check=True, capture_output=True)
        check("ki521 one checkout: what is below belongs to it", runtime.project_state(home / "loose/deep") == home / "DIRECTOR/.dw_state" and not runtime.no_project(home / "loose"))
        shutil.rmtree(home / ".git", ignore_errors=True)


def test_610_nothing_is_written_into_another_project(tmp):
    """The tools and hooks that keep something, started in a loose folder and in a repo: DIRECTOR of the wide folder stays as it was. In that folder
    itself they go on writing there."""
    home = disk_521(tmp, "k521b")
    chat = home / "loose/chat.jsonl"
    chat.write_text(json.dumps({"type": "user", "uuid": "message-1", "timestamp": "2026-12-27T01:00:00.000Z", "origin": {"kind": "human"},
                                "message": {"role": "user", "content": "x"}}) + "\n", encoding="utf-8")
    push = {"tool_name": "Bash", "tool_input": {"command": "git push origin main"}, "transcript_path": str(chat), "hook_event_name": "PreToolUse"}

    def all_of_them(cwd):
        order = f502_write(cwd, {"WO-001.md": "# WO-001\nWO: WO-001 rev 1\n"}) / "WO-001.md"
        talk = ("--session", "s-521", "--transcript", chat, "--cwd", cwd)
        return {
            "consent tool": tool_521(cwd, "consent.py", "tool", "mcp__mail__send", "送出", "x", *talk),
            "rule_hints approve": tool_521(cwd, "rule_hints.py", "approve", "--action", "push", "--words", "x", "--scope", "x", "--source", "x"),
            "timer-add": tool_521(cwd, "stop_gate.py", "timer-add", "--id", "t", "--at", "2099-01-01T00:00:00+00:00", "--what", "x"),
            "stop hook": tool_521(cwd, "stop_gate.py", "--hook", "stop", call={"hook_event_name": "Stop", "transcript_path": str(chat)}),
            "guard": tool_521(cwd, "hook_guard.py", "--rules", TOOLS / "guard_rules.json", "--mode", "block", "--profile", "worker", call=push),
            "guard, pre-tool": tool_521(cwd, "hook_guard.py", "--hook", "pre-tool", call=push),
            "loop_guard": tool_521(cwd, "loop_guard.py", "hook", call=push),
            "usage": tool_521(cwd, "usage_line.py", "--hook", "pre-tool", call=push),
            "language": tool_521(cwd, "lang_check.py", "--hook", "stop", call={"hook_event_name": "Stop", "transcript_path": str(chat)}),
            "dispatch": tool_521(cwd, "dispatch_check.py", "--order", order),
            "dw": tool_521(cwd, "dw.py", "health"),
        }

    with at_home_521(home):
        before = all_521(home / "DIRECTOR")
        for place in ("loose", "repo"):
            said = all_of_them(home / place)
            after = all_521(home / "DIRECTOR")
            check(f"ki521 {place}: nothing new in the DIRECTOR of the wide folder", after == before, sorted(k for k in after if after[k] != before.get(k)))
            check(f"ki521 {place}: a push is stopped as before", said["guard"][0] == 2, said["guard"])
            check(f"ki521 {place}: he is told that there is no project", "這裡找不到專案" in said["dw"][1] and ("這裡找不到專案" in said["consent tool"][1]) == (place == "loose"),
                  (said["dw"], said["consent tool"]))
        own = load_tool_240("_runtime").state_home(home / "loose")  # the folder itself, unless the temporary folder is in a checkout
        check("ki521 loose: the records are kept, in the folder itself", home not in own.parents or own == home / "loose/.dw_state", own)
        check("ki521 loose: each of them", (own / "dw-consents/judgements.json").is_file() and (own / "approvals.json").is_file(), own)
        said = all_of_them(home)
        kept = set(all_521(home / "DIRECTOR/.dw_state")) if (home / "DIRECTOR/.dw_state").is_dir() else set()
        check("ki521 a project that does stand there keeps its records", {"approvals.json", "wake_timers.json", "dw-consents/judgements.json"} <= kept and "這裡找不到專案" not in said["consent tool"][1],
              sorted(kept))


def less_521(consent, home, chat, message):
    """What was stopped by the older records and is not any more: read as another process does, with nothing remembered."""
    out, loose, state = [], str(home / "loose"), home / "DIRECTOR/.dw_state/dw-consents"
    (consent.home(loose) / "chat521.json").unlink(missing_ok=True)  # what the last look left
    before = all_521(state)
    if consent.tool_kind(loose, "mcp__x__wipe") != "刪除":
        out.append("a tool registered as deleting is not one any more")
    if consent.tool_kind(loose, "mcp__x__look") is not None:
        out.append("a tool is let through by what another project registered")
    try:
        found = consent.look_up(consent.resolve(["git", "tag", "-d", "v0"], loose), {"cwd": loose, "transcript_path": str(chat), "tool_input": {}})[0]
    except TypeError as error:  # a yes with nothing that says how far the conversation was read
        found = error
    if found is not None:
        out.append("a yes that is recorded there is taken for one")
    try:
        consent.grant(message, ["git", "tag", "-d", "v1"], loose, "chat521", chat)
        out.append("words that were taken back are a yes again")
    except consent.NoConsent:
        pass
    if all_521(state) != before:
        out.append("something was written there")
    return out


def test_610_a_guard_stops_no_less(tmp):
    """What older versions recorded in that DIRECTOR: a no goes on counting for the folders below, a yes does not, and nothing is written there. A
    pause and the settings a guard reads from there stop as before."""
    home = disk_521(tmp, "k521c")
    chat = home / "chat521.jsonl"
    now = (datetime.datetime.now(datetime.timezone.utc) - datetime.timedelta(hours=1)).strftime("%Y-%m-%dT%H:%M:%S.000Z")
    chat.write_text("".join(json.dumps({"type": "user", "uuid": ident, "timestamp": now, "origin": {"kind": "human"}, "message": {"role": "user", "content": text}}) + "\n"
                            for ident, text in (("message-0", "刪掉標籤 v0"), ("message-1", "刪掉標籤 v1"))), encoding="utf-8")
    loose, state = str(home / "loose"), home / "DIRECTOR/.dw_state"
    with at_home_521(home):
        consent = load_tool_240("consent")
        now_home, consent.home = consent.home, lambda folder: state / "dw-consents"  # as an older version found it
        for kind, name in (("刪除", "wipe"), ("查詢", "look")):
            consent.tool_known(loose, f"mcp__x__{name}", kind, session="chat521", transcript=str(chat))
        consent.grant("message-0", ["git", "tag", "-d", "v0"], loose, "chat521", chat)
        book, grant = consent.grant("message-1", ["git", "tag", "-d", "v1"], loose, "chat521", chat)
        path = state / "dw-consents/chat521.json"
        data = json.loads(path.read_text(encoding="utf-8"))
        for one in data["grants"]:
            if one["id"] == grant["id"]:
                one.update(state="不同意", last={"judgement": "不同意", "words": "x", "message": "message-2"}, back={"said": now})
        path.write_text(json.dumps(data), encoding="utf-8")
        consent.home = now_home
        wrong = less_521(consent, home, chat, "message-1")
        check("ki521 what was stopped is stopped", not wrong, wrong)
        for name, swaps in (("the older records are not read", [("        PASSED[place] = passed / FOLDER\n", "        pass\n")]),
                            ("a registered tool is forgotten", [("    if place in PASSED:\n", "    if False:\n")]),
                            ("a tool that only looks counts too", [(" and row[\"judgement\"] != ANSWERS[0] and KINDS.get(row[\"judgement\"]) is not False", "")]),
                            ("an open yes counts too", [('ended = [g if g["state"] != "open" else dict(g, state="done") for g in data["grants"] if g["state"] != "open" or g.get("first")]',
                                                         'ended = data["grants"]')])):
            module = mutant(TOOLS / "consent.py", swaps, "ki521_consent")
            if module is not None:
                killed(f"ki521 {name}", less_521(module, home, chat, "message-1"))
        module = mutant(TOOLS / "hook_guard.py", [], "ki521_guard")
        check("ki521 who the director is, is read as before", module.project_roles(None, str(home / "repo")).get("director_sessions") == ["the-director"])
        (home / "DIRECTOR/PAUSE").write_text("x\n", encoding="utf-8")
        flag = tool_521(home / "loose", "pause_ctl.py", "--hook", "pre-tool", call={"tool_name": "Write", "tool_input": {"file_path": "x.txt", "content": "x"}})
        check("ki521 a pause stops the folders below as before", flag[0] == 2, flag)

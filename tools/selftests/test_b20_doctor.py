"""6.0.0: doctor.py (KI-456 a name for a conversation id, KI-488 where a record may go, KI-479 the table of the guards), migrate_check.py (KI-461)
and notices.py (KI-479: a reminder is looked at again before it goes out)."""


def test_b20_456_a_name_is_no_id(tmp):
    """KI-456: a name in director_sessions switches the Director off without a word; the same in every script. An id, an empty list and a project
    that tells its Director in another way are left alone."""
    doctor, ident = load_tool_240("doctor"), "11111111-2222-4333-8444-555555555555"
    home, repo = f502_write(tmp / "home456", {f".claude/projects/p/{ident}.jsonl": "{}\n"}), tmp / "專案456"
    config = f502_write(repo, {"DIRECTOR/DIRECTOR_LOG.md": "# log\n"}) / "DIRECTOR" / "director_work.json"

    def said(roles, at=home):
        rows = {}
        config.write_text(json.dumps({} if roles is None else {"runtime": {"roles": roles}}, ensure_ascii=False), encoding="utf-8")
        doctor.director_ids(lambda status, name, detail, *_: rows.update({status: detail}), config, at)
        return rows
    for name in ("總監", "el jefe 2"):
        rows = said({"director_sessions": [name]})
        check(f"b20 456 {name}: a warning with the name in it, and what to do", set(rows) == {"WARN"} and f"「{name}」" in rows["WARN"]
              and all(w in rows["WARN"] for w in ("拿掉這一行", "director_names", "director_may_write")), rows)
    check("b20 456 a text instead of a list", "WARN" in said({"director_sessions": ident}))
    for roles in (None, {}, {"director_sessions": []}, {"director_names": ["總監"]}, {"director_sessions": [ident]}):
        check(f"b20 456 nothing to say: {roles}", not said(roles))
    for what, rows, word in (("one id is right", said({"director_sessions": [ident, "總監"]}), "「總監」"),
                             ("told by a variable as well", said({"director_sessions": ["總監"], "identity_env": "WHO"}), "「總監」"),
                             ("an id this computer does not have", said({"director_sessions": [ident.replace("1", "9")]}), "分不出來"),
                             ("no place to look in", said({"director_sessions": [ident]}, tmp / "nohome"), "沒查")):
        check(f"b20 456 {what}: said, no warning", set(rows) == {"INFO"} and word in rows["INFO"], rows)
    said({"director_sessions": ["總監"]})
    d7_git_repo(repo)
    out = run("doctor.py", "--repo", repo, "--home", home, "--managed", tmp / "none.json", "--variant-tools", tmp / "none")[1]
    check("b20 456 doctor itself says it", re.search(r"(?m)^WARN +director_sessions: .*「總監」", out), out[-900:])


def b20_record(log, cwd, temp, row='{"session_id": "s1", "file_path": "RULES.md"}'):
    """(was it written, stderr) of doctor.py --rules-load-record LOG, with TEMP as the temp folder."""
    before = pathlib.Path(cwd, log).read_bytes() if pathlib.Path(cwd, log).is_file() else b""
    env = {**os.environ, "TEMP": str(temp), "TMP": str(temp), "TMPDIR": str(temp), "HOME": str(temp / "h"), "USERPROFILE": str(temp / "h")}
    env.pop("CLAUDE_PROJECT_DIR", None)
    done = subprocess.run([sys.executable, "-I", "-X", "utf8", str(TOOLS / "doctor.py"), "--rules-load-record", str(log)], cwd=cwd, env=env, input=row, capture_output=True, encoding="utf-8")
    after = pathlib.Path(cwd, log).read_bytes() if pathlib.Path(cwd, log).is_file() else b""
    check(f"b20 488 {pathlib.Path(log).name}: a hook is never stopped", done.returncode == 0 and "Traceback" not in done.stderr, done.stderr[-300:])
    return after != before and after.startswith(before), done.stderr, after != before


def test_b20_488_only_into_a_record(tmp):
    """KI-488: the option wrote into any file. Now only a record of DW; every place 5.1.0 was set up with goes on working, also for a path in Chinese."""
    import types
    top, temp = tmp / "專案 488", tmp / "temp488"
    temp.mkdir()
    repo = d7_git_repo(top)
    config = {"runtime": {"rules_load": {"log": "rules_load.jsonl", "sessions_log": "紀錄/sessions.txt"}}}
    old = '{"session_id":"s0","recorded_at":"2026-01-01T00:00:00Z"}\n'
    hook = {"hooks": {"InstructionsLoaded": [{"hooks": [{"type": "command", "command": f'python -I -X utf8 "x/doctor.py" --rules-load-record "{(repo / "own place" / "loads.txt").as_posix()}"'}]}]}}
    f502_write(repo, {"DIRECTOR/director_work.json": json.dumps(config, ensure_ascii=False), "DIRECTOR/DIRECTOR_LOG.md": "# log\n", "src/app.py": "print(1)\n",
                      "DIRECTOR/紀錄/sessions.txt": old, "DIRECTOR/.dw_state/kept.jsonl": '{"approved": true}\n', "DIRECTOR/.dw_state/old.jsonl": old,
                      ".claude/settings.json": json.dumps(hook, ensure_ascii=False), "DIRECTOR/BRIEF.md": "# card\n"})
    for name in ("DIRECTOR/rules_load.jsonl", "DIRECTOR/紀錄/sessions.txt", "DIRECTOR/.dw_state/codex-rules.jsonl", "DIRECTOR/.dw_state/old.jsonl", "own place/loads.txt"):
        wrote, err, _ = b20_record(name, repo, temp)
        check(f"b20 488 written as before: {name}", wrote and "WARN" not in err, err)
    wrote, err, _ = b20_record(repo / "DIRECTOR/rules_load.jsonl", tmp, temp)
    check("b20 488 a hook started in another folder: the config beside the record is found", wrote, err)
    check("b20 488 the try of the installer, in the temp folder", b20_record(temp / "InstructionsLoaded.jsonl", repo, temp)[0])
    rows = [json.loads(x) for x in (repo / "DIRECTOR/rules_load.jsonl").read_text(encoding="utf-8").splitlines()]
    check("b20 488 the rows are the same as before", len(rows) == 2 and all(r["file_path"] == "RULES.md" and r["recorded_at"] for r in rows), rows)
    doctor = load_tool_240("doctor")
    doctor.tempfile = types.SimpleNamespace(gettempdir=lambda: str(temp))
    for name in ("src/app.py", "src/new.jsonl", "DIRECTOR/BRIEF.md", "DIRECTOR/director_work.json", "DIRECTOR/.dw_state/kept.jsonl", "DIRECTOR/.dw_state/sub/x.jsonl", "DIRECTOR/.dw_state/x.py",
                 ".git/x.jsonl", ".git/dw-consents/rules.jsonl", "DIRECTOR/.dw_state/../BRIEF.md", ".claude/settings.json"):
        check(f"b20 488 no record: {name}", doctor.not_a_record(repo / name))
    _, err, changed = b20_record(repo / "src/app.py", repo, temp)
    check("b20 488 not written, and it says where it may go", not changed and "RULES_LOAD_RECORD not written" in err and "runtime.rules_load" in err, err[-300:])
    if os.name != "nt":  # a link needs a right of its own on Windows
        (repo / "DIRECTOR/.dw_state/link.jsonl").symlink_to(repo / "src/app.py")
        check("b20 488 a link out of the folder is not followed", doctor.not_a_record(repo / "DIRECTOR/.dw_state/link.jsonl"))


def test_b20_461_no_spec_gate(tmp):
    """KI-461: an upgrade tells a project that decided against the spec gate that the hook of its platform stops all the same."""
    import shutil
    director = tmp / "升級" / "DIRECTOR"
    shutil.copytree(TOOLS, director / "tools", ignore=shutil.ignore_patterns("selftest*", "__pycache__", "samples"))

    def said(config, variant):
        shutil.rmtree(director / "adapters", ignore_errors=True)
        if variant is not None:
            f502_write(director, {"adapters/x/VARIANT.json": json.dumps(variant)})
        f502_write(director, {"director_work.json": json.dumps(config, ensure_ascii=False), "DIRECTOR_LOG.md": "# log\n"})
        done = subprocess.run([sys.executable, "-I", "-X", "utf8", str(director / "tools" / "migrate_check.py"), "--project", str(director.parent)], capture_output=True, encoding="utf-8")
        check("b20 461 only a report", done.returncode == 0, done.stdout[-400:] + done.stderr[-400:])
        return done.stdout
    out = said({"tools_not_used": {"spec_gate": "使用者決定不用"}}, {})
    check("b20 461 said with his reason and what to do", "~ SPEC_GATE [manual]" in out and "使用者決定不用" in out and "KI-286" in out, out[-900:])
    check("b20 461 without a reason: that it does not count", "沒有寫理由" in said({"tools_not_used": {"spec_gate": " "}}, {}))
    for name, config, variant in (("used", {}, {}), ("another tool", {"tools_not_used": {"lang_check": "x"}}, {}), ("no platform", {"tools_not_used": {"spec_gate": "x"}}, None),
                                  ("a platform without hooks", {"tools_not_used": {"spec_gate": "x"}}, {"hook_files": {"none": "no hooks"}})):
        check(f"b20 461 nothing to say: {name}", "SPEC_GATE [" not in said(config, variant))


def test_b20_479_a_settled_reminder_stays_home(tmp):
    """KI-479: what the project's lists said a while ago is looked at again before it goes out. Not sure, or nothing to look at: it goes out."""
    import datetime
    now = datetime.datetime.now().astimezone()
    earlier = now - datetime.timedelta(hours=1)
    head = "| ID | 問題 | 嚴重度 | 負責工單 | 狀態 | 證據 |\n|---|---|---|---|---|---|\n"
    row = "| KI-{} | 壞了 | P1 | WO-1 | {} | {} |\n"
    notices = load_tool_240("notices")

    def project(name, *open_now, at=earlier):
        """A project whose box says two rows are open, and in which now only OPEN_NOW are."""
        director = f502_write(tmp / name, {"DIRECTOR/director_work.json": "{}", "DIRECTOR/DIRECTOR_LOG.md": "# log\n", "DIRECTOR/r.md": "ok\n",
                                           "DIRECTOR/KNOWN_ISSUES.md": head + row.format(1, "open", "") + row.format(2, "open", "")}) / "DIRECTOR"
        state = director / ".dw_state"
        check(f"b20 479 {name}: it was looked at", notices.project_check(state, now=at) and "2 open" in str(notices.read_box(state).get("project")), notices.read_box(state))
        (director / "KNOWN_ISSUES.md").write_text(head + "".join(row.format(n, "open", "") if n in open_now else row.format(n, "done-with-evidence", "r.md:1") for n in (1, 2)), encoding="utf-8")
        return state
    state = project("settled")
    check("b20 479 settled since: not said, and gone", not any("KNOWN_ISSUES" in t for t in notices.take(state, "s")) and "KNOWN_ISSUES" not in str(notices.read_box(state)), notices.read_box(state))
    state = project("still", 1, 2)
    check("b20 479 still open: said once", "2 open" in "\n".join(notices.take(state, "s")) and notices.take(state, "s") == [])
    state = project("half", 2)
    said = "\n".join(notices.take(state, "s"))
    check("b20 479 half of it settled: what is left", "1 open (KI-2)" in said and "KI-1," not in said, said)
    state = project("new", at=now)
    check("b20 479 looked at just now: said without another look", "2 open" in "\n".join(notices.take(state, "s")))
    state = project("stop")
    for source in ("stop:s", "heard:s", "long:a"):
        notices.post(state, source, f"kept {source}", earlier)
    said = "\n".join(notices.take(state, "s", 9))
    check("b20 479 what nothing can look at again goes out", all(f"kept {x}" in said for x in ("stop:s", "heard:s", "long:a")), said)
    for name in ("request_ledger", "known_issues_check", "tool_use"):
        broken = load_tool_240("notices")
        whole = broken._load
        broken._load = lambda n, whole=whole, name=name: (_ for _ in ()).throw(OSError("away")) if n == name else whole(n)
        state = project(f"broken_{name}")
        check(f"b20 479 {name} fails: said", "2 open" in "\n".join(broken.take(state, "s")))
    state, looks = project("once", 1, 2), []
    real = notices.looked
    notices.looked = lambda *a: looks.append(1) or real(*a)
    for _ in range(3):
        notices.waiting(state, "s")
    check("b20 479 looked at once, not at every call", len(looks) == 1, looks)
    lazy = mutant(TOOLS / "notices.py", [("    rows = still_open(state_dir, rows, now)\n", "")], "b20 479")
    check("b20 479 killed: without the look the old text goes out", lazy is None or "2 open" in "\n".join(lazy.take(project("lazy"), "s")))


def test_b20_479_guard_table(tmp):
    """KI-479: the table of the guards is made from the code; what it says and what the code does are held against each other."""
    host = {"platform": "x", "answer": "adapters/x/h.py LIMIT", "wait": "adapters/x/s.py WAIT:guard", "late": "stops", "broken": "stops", "asks": False,
            "stops_with": {"key": "onFailure", "value": "block", "in": "adapters/x/s.py", "since": "9.1"}, "source": "https://example.invalid/hooks", "looked": "2026-12-26"}

    def table(name, field, code='WAIT = {"guard": 90}\nHOOK = {"onFailure": "block"}\n', doc=None):
        top = f502_write(tmp / name, {"tools/x.txt": "", "adapters/x/VARIANT.json": json.dumps(field), "adapters/x/h.py": "LIMIT, OTHER = 34, 5\n", "adapters/x/s.py": code})
        return run("doctor.py", "--guard-table", f"甲={top}", *(["--guard-doc", doc] if doc else []))
    code, out = table("good", {"guard_host": host})
    check("b20 479 table: the numbers are read from the code", code == 0 and "| 甲 | 34 秒 | 90 秒 | 停下（onFailure，9.1 起） | 停下（同左） | 不能 | https://example.invalid/hooks（2026-12-26） |" in out, out)
    doc = tmp / "doc.md"
    doc.write_text("# x\n\n" + out, encoding="utf-8")
    check("b20 479 table: the document has it", table("good", {"guard_host": host}, doc=doc)[0] == 0)
    code, out = table("good", {"guard_host": host}, 'WAIT = {"guard": 60}\nHOOK = {"onFailure": "block"}\n', doc)
    check("b20 479 table: the code changed, the document did not", code == 1 and "out of date" in out, out)
    code, out = table("bad", {"guard_host": host}, 'WAIT = {"guard": 90}\n# onFailure is not written\n')
    check("b20 479 table: it says stop and the code does not ask for it", code == 1 and "does not write onFailure" in out, out)
    code, out = table("goes", {"guard_host": {**host, "late": "goes_on", "broken": "goes_on"}}, 'WAIT = {"guard": 90}\n')
    check("b20 479 table: it says that the call runs, and nothing asks for a stop", code == 0 and out.count("照樣執行") == 2, out)
    code, out = table("moved", {"guard_host": {**host, "answer": "adapters/x/h.py GONE"}})
    check("b20 479 table: a number that is not there is no pass", code == 1 and "沒查" in out and "has no GONE" in out, out)
    code, out = table("nobody", {})
    check("b20 479 table: nobody looked: said, no failure", code == 0 and "沒有 guard_host" in out and "not_checked=1" in out, out)
    code, out = table("none", {"hook_files": {"none": "沒有掛鉤檔"}})
    check("b20 479 table: a platform without hooks", code == 0 and "DW 擋不到：沒有掛鉤檔" in out, out)
    check("b20 479 table: a folder that is not there", run("doctor.py", "--guard-table", f"乙={tmp / 'away'}")[0] == 1)

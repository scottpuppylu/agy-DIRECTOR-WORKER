"""6.0.0 乙3a (N2, B12, B14, B16 of the unused safeguards; the three small tools of KI-371): what nobody remembered to run is run where it is
needed: a registered file is read at once, a project's own check is tried, a handover is checked, the known traps are searched."""


def test_b3a_registered_files_are_read_at_once(tmp):
    """N2 (KI-420): a registered file in another format says that nothing is read from it; one that is read gives its number; none is needed."""
    top, gate, hints = tmp / "b3a_papers", load_tool_240("gate_check"), load_tool_240("rule_hints")
    rules = {"project_rules": [{"rule": "known_issues_file", "use": "docs/問題.md", "source": "RULES.md:1"}, {"rule": "anti_repeat_file", "use": "off", "source": "RULES.md:1"}]}
    bad = "| 編號 | 說明 | 進度 |\n|---|---|---|\n| 甲 | 壞了 | 還沒 |\n"
    good = "| ID | 問題 | 嚴重度 | 負責工單 | 狀態 | 證據 |\n|---|---|---|---|---|---|\n| KI-1 | 壞了 | P1 | WO-1 | open | |\n"
    f502_write(top, {"DIRECTOR/director_work.json": json.dumps(rules, ensure_ascii=False), "DIRECTOR/RULES.md": "規則\n", "DIRECTOR/docs/問題.md": bad})
    look = lambda: run("gate_check.py", "--papers", top / "DIRECTOR")  # noqa: E731
    code, out = look()
    check("b3a N2 a table nothing is read from", code == 1 and "PAPER_NOT_READ 已知問題總表 問題.md" in out and "一筆都讀不到" in out and "防重犯" not in out, out)
    said = hints.for_event("PostToolUse", {"tool_name": "Write", "session_id": "s", "cwd": str(top), "tool_input":
                           {"file_path": "DIRECTOR/director_work.json", "content": json.dumps(rules)}}, top, state_dir=top / "state")
    check("b3a N2 said the moment it is registered", any("H-420" in x and "問題.md" in x for x in said), said)
    (top / "DIRECTOR/docs/問題.md").write_text(good, encoding="utf-8")
    code, out = look()
    check("b3a N2 one that is read says how many", code == 0 and "讀到 1 筆" in out, out)
    none = tmp / "b3a_papers_none/p/q"
    f502_write(none, {"x.md": ""})
    check("b3a N2 nothing registered and nothing there is no pass and no problem", run("gate_check.py", "--papers", none)[0] == 3 and gate.papers_read(none) == ([], []))
    runtime = load_tool_240("_runtime")
    check("b3a N2 the one entry reads the registered file, not only DW's name", runtime.registered("known_issues_file", top / "DIRECTOR").name == "問題.md"
          and runtime.registered("anti_repeat_file", top / "DIRECTOR") is None)


def test_b3a_own_request_and_frozen_lists(tmp):
    """B10, B11 (KI-420): the project's own request list and frozen list, under their own names, are the ones the checks read."""
    top, ledger, gate = tmp / "b3a_own_lists", load_tool_240("request_ledger"), load_tool_240("gate_check")
    template = (TOOLS.parent / "templates/REQUESTS.md").read_text(encoding="utf-8")
    frozen = (TOOLS.parent / "templates/FROZEN_LIST.md").read_text(encoding="utf-8")
    rules = {"project_rules": [{"rule": "requests_file", "use": "list/要求.md", "source": "RULES.md:1"}, {"rule": "frozen_file", "use": "list/基準.md", "source": "RULES.md:1"}]}
    f502_write(top, {"DIRECTOR/DIRECTOR_LOG.md": "x\n", "DIRECTOR/RULES.md": "規則\n", "DIRECTOR/director_work.json": json.dumps(rules, ensure_ascii=False),
                     "DIRECTOR/list/要求.md": template, "DIRECTOR/list/基準.md": frozen})
    director = top / "DIRECTOR"
    check("b3a B10 the registered list is the one that is read", ledger.listed(director) == director / "list/要求.md" and ledger.listed(tmp / "b3a_x/p/q") == tmp / "b3a_x/p/q/REQUESTS.md"
          and ledger.init(director) is None)
    said = " ".join(gate.papers_read(director)[0] + gate.papers_read(director)[1])
    check("b3a B11 both are read at once", "要求.md" in said and "基準.md" in said, said)
    (director / "list/要求.md").write_text("id\twhat\n1\tbig menu\n", encoding="utf-8")
    check("b3a B10 a list in another format is said to give nothing", "一筆都讀不到" in " ".join(gate.papers_read(director)[0]), gate.papers_read(director))
    notes = []
    (director / "list/基準.md").unlink()
    gate.frozen_notes(director, notes)
    check("b3a B11 a registered frozen list that is gone is no silence", any("NOT_CHECKED 基準.md" in n for n in notes), notes)


def test_b3a_own_checks_are_tried(tmp):
    """B12 (KI-420): doctor.py --local-checks runs each of the project's own checks once: one that loads and then fails is BROKEN."""
    doctor = load_tool_240("doctor")
    runtime = load_tool_240("_runtime")
    folder = tmp / "b3a_own/local_checks"
    f502_write(folder, {"fine.py": "GATES=('stop_gate',)\ndef check(gate, context):\n    return [('WARN', 'three left')]\n",
                        "later.py": "def check(gate, context):\n    return context['nothing_of_that_name']\n"})
    real = (runtime.local_check_files, runtime.local_checks)
    runtime.local_check_files, runtime.local_checks = (lambda *a: real[0](folder)), (lambda gate, context: real[1](gate, context, folder))
    load = doctor.load
    doctor.load = lambda name, *a: runtime if name == "_runtime" else load(name, *a)
    argv = sys.argv
    import contextlib
    try:
        sys.argv = ["doctor.py", "--local-checks", "--repo", str(tmp)]
        out = io.TextIOWrapper(io.BytesIO(), encoding="utf-8", write_through=True)
        with contextlib.redirect_stdout(out):
            code = doctor.main()
        said = out.buffer.getvalue().decode("utf-8")
        check("b3a B12 the one that fails when it is asked", code == 1 and "BROKEN later.py" in said and "KeyError" in said and "OK fine.py" in said and "three left" in said, said)
        (folder / "later.py").unlink()
        out = io.TextIOWrapper(io.BytesIO(), encoding="utf-8", write_through=True)
        with contextlib.redirect_stdout(out):
            code = doctor.main()
        check("b3a B12 one that has something to say is not broken", code == 0, out.buffer.getvalue().decode("utf-8"))
    finally:
        sys.argv = argv


def test_b3a_a_handover_is_checked(tmp):
    """B14 (KI-394): the first conversation after an export runs verify by itself, once; the same hands going on hear nothing; another account
    with no export is told."""
    top = tmp / "b3a_handover"
    files = {f"DIRECTOR/{n}": f"# {n}\n" for n in ("BRIEF.md", "DECISION_REGISTER.md", "RESUME_STATE.md", "PO_PENDING.md", "DIRECTOR_LOG.md")}
    f502_write(top, {**files, "DIRECTOR/INDEX.md": "\n".join(f"- `{n.split('/')[1]}`" for n in files) + "\n"})
    director, inject = top / "DIRECTOR", load_tool_240("resume_inject")
    take = lambda who: run("handoff.py", "takeover", "--director", director, "--session", who)  # noqa: E731
    code, out = take("a")
    check("b3a B14 no handover: quiet", code == 0 and out.strip() == "HANDOFF_TAKEOVER: OK 沒有換手" and inject.taken_over(director, "a") == [], out)
    run("handoff.py", "export", "--director", director)
    check("b3a B14 the one who exported comes back: quiet, and the list stays unread for the next one", take("a")[0] == 0)
    (director / "DIRECTOR_LOG.md").write_text("# changed after the export\n", encoding="utf-8")
    said = inject.taken_over(director, "b")
    check("b3a B14 the next conversation is told what does not match", said and "換了人接手" in said[0] and "STALE" in " ".join(said), said)
    run("handoff.py", "export", "--director", director)
    check("b3a B14 it matches: quiet, and not looked at again", take("b")[0] == 0 and "沒有換手" in take("c")[1])
    seen = director / ".dw_state/handoff_seen.json"
    data = json.loads(seen.read_text(encoding="utf-8"))
    seen.write_text(json.dumps({**data, "who": "somebody"}), encoding="utf-8")
    code, out = take("d")
    check("b3a B14 another account and no new export", code == 1 and "HANDOFF_NO_EXPORT" in out, out)
    check("b3a B14 no path of the account is kept", str(pathlib.Path.home()) not in seen.read_text(encoding="utf-8"))


def test_b3a_traps_are_searched_at_hand_in(tmp):
    """B16 (KI-405): the files an order changed are searched for the known traps; other files are not."""
    top = tmp / "b3a_traps"
    f502_write(top, {"src/a.py": "ok\n", "src/old.py": "eval(x)\n", "KNOWN_TRAPS.md": "| ID | 陷阱 | 檢查指令 |\n|---|---|---|\n| T-1 | eval | `pygrep: eval\\(` `files: \\.py$` |\n"})
    git = lambda *a: subprocess.run(["git", "-C", str(top), "-c", "user.name=t", "-c", "user.email=t@example.invalid", *a], capture_output=True, encoding="utf-8")  # noqa: E731
    git("init", "-q"), git("add", "-A"), git("commit", "-qm", "a")
    base = git("rev-parse", "HEAD").stdout.strip()
    f502_write(top, {"DIRECTOR/orders/WO-1.md": f"BASE_REF = {base}\nSCOPE:\n- src/**\n", "src/a.py": "ok\neval(y)\n"})
    order = top / "DIRECTOR/orders/WO-1.md"
    look = lambda: run("trap_export.py", top / "KNOWN_TRAPS.md", "--order", order, "--repo", top)  # noqa: E731
    code, out = look()
    check("b3a B16 the changed file, not the older one", code == 1 and "a.py:2" in out and "old.py" not in out, out)
    notes = load_tool_240("gate_check").trap_notes(order, str(top), None)
    check("b3a B16 said at the hand-in too", len(notes) == 1 and "WARN TRAP T-1" in notes[0], notes)
    (top / "src/a.py").write_text("ok\nfine\n", encoding="utf-8")
    check("b3a B16 none there: a pass that says how many files", look()[0] == 0 and "掃了" in load_tool_240("gate_check").trap_notes(order, str(top), None)[0])
    out = run("dw.py", "done", top / "r.md", order, "--repo", top, "--dry-run")[1]
    check("b3a B16 one of the checks of dw.py done", "踩過的陷阱: trap_export.py" in out, out)


def test_b3a_three_small_tools(tmp):
    """KI-371: a scan inside the project's own hook program is in place; status_gen reads director_work.json; a margin has a unit."""
    top, setup = tmp / "b3a_small", load_tool_240("setup_project_settings")
    f502_write(top, {"my_hook.py": '"""runs things"""\nimport subprocess\nsubprocess.run(["python", "tools/inject_scan.py", "hook"])\n',
                     "other.py": '"""inject_scan.py is not run here"""\n# inject_scan.py\nprint(1)\n',
                     "director_work.json": json.dumps({"schema_version": 1, "window": 250000, "status": {"name": "x", "logs": ["a.log"]}}), "bad/director_work.json": '{"schema_version": 1}'})
    hook = lambda name: {"hooks": {"PostToolUse": [{"matcher": "Read", "hooks": [{"type": "command", "command": f'python -I "{(top / name).as_posix()}"'}]}]}}  # noqa: E731
    check("b3a small: a scan inside the project's own program", setup.together(hook("my_hook.py"), "PostToolUse", "inject_scan.py"))
    check("b3a small: a program that only mentions it is no scan", not setup.together(hook("other.py"), "PostToolUse", "inject_scan.py")
          and not setup.together({"hooks": {"PostToolUse": [{"hooks": [{"command": f'python "{(TOOLS / "audit_log.py").as_posix()}"'}]}]}}, "PostToolUse", "inject_scan.py"))
    status, reset, stop = load_tool_240("status_gen"), load_tool_240("reset_time"), "stop_gate.py"
    check("b3a small: status_gen reads the project's settings", status.load_config(top / "director_work.json") == {"name": "x", "logs": ["a.log"]})
    code, out = run("status_gen.py", "--config", top / "bad/director_work.json", "--out", top / "s.py")
    check("b3a small: without the block it says where the keys are", code != 0 and "templates/status_director.json" in out + LAST_RUN["stderr"], out)
    at = ["--official", "2031-01-01T00:00:00+00:00", "--now", "2030-12-31T00:00:00+00:00"]
    wake = {m: re.search(r"wake_at=(\S+)", run("reset_time.py", *at, "--margin", m)[1]).group(1) for m in ("120", "120s", "2m")}
    out = [run(stop, "wake", "--window", "5h", "--reset", "2031-01-01T00:00:00+00:00", "--now", at[3], "--margin", m)[1] for m in ("2", "2m", "120s")]
    check("b3a small: one way to write a margin in both tools, the old numbers as before", len(set(wake.values())) == 1 and len(set(out)) == 1 and "00:02:00" in out[0], f"{wake} {out}")
    check("b3a small: another unit is refused", run("reset_time.py", *at, "--margin", "2h")[0] == 2 and run(stop, "wake", "--window", "5h", "--reset", "UNKNOWN", "--margin", "9m")[0] == 2)
    del reset

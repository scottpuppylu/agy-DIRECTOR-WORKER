"""6.0.0 乙3a (KI-371): one state folder for a project, whichever folder a hook or a tool is started in; what older versions kept elsewhere is
taken over once and never lost."""


def test_b3a_one_state_folder(tmp):
    """The same place from every folder of the project; a worktree, a repo inside a repo and a folder of its own name keep theirs."""
    runtime, notices, consent = load_tool_240("_runtime"), load_tool_240("notices"), load_tool_240("consent")
    top = (tmp / "b3a_state").resolve()
    f502_write(top, {"p/DIRECTOR/DIRECTOR_LOG.md": "x\n", "p/director_work.json": "{}", "p/src/a/x.txt": "", "p/inner/x.txt": "", "p/tree/.git": "gitdir: elsewhere\n",
                     "plain/sub/x.txt": ""})
    for name in ("p", "p/inner"):
        subprocess.run(["git", "init", "-q", str(top / name)], capture_output=True)
    home = top / "p/DIRECTOR/.dw_state"
    places = {n: runtime.at(top / n, ".dw_state") for n in ("p", "p/DIRECTOR", "p/src/a")}
    check("b3a state: one folder from everywhere in the project", set(places.values()) == {home}, places)
    check("b3a state: the reminders and what is kept in it are there too", notices.home(top / "p/src/a") == home and runtime.at(top / "p/src", ".dw_state/wake_timers.json") == home / "wake_timers.json")
    check("b3a state: a repo inside and a worktree keep their own", runtime.at(top / "p/inner", ".dw_state") == top / "p/inner/.dw_state"
          and runtime.at(top / "p/tree", ".dw_state") == top / "p/tree/.dw_state")
    check("b3a state: a folder the project named is used as it is", runtime.at(top / "p/src", "my_state") == top / "p/src/my_state"
          and runtime.at(top / "p", str(top / "abs")) == top / "abs")
    check("b3a state: no git and no project: the folder itself", runtime.at(top / "plain/sub", ".dw_state") == top / "plain/sub/.dw_state")
    f502_write(top, {"loose/director_work.json": "{}", "loose/other/dw.json": "{}"})
    check("b3a state: no git, settings in a folder above are another project's", runtime.at(top / "loose/other", ".dw_state") == top / "loose/other/.dw_state"
          and runtime.at(top / "loose", ".dw_state") == top / "loose/.dw_state")
    del consent


def test_b3a_older_state_is_taken_over(tmp):
    """notices_rest.json, problems.json, hints_count.json, tool_talks.json, approvals and line-by-line logs from the older folder: nothing is lost,
    the newer record wins, the older files stay, and it happens once."""
    runtime, hints = load_tool_240("_runtime"), load_tool_240("rule_hints")
    top = (tmp / "b3a_older").resolve()
    old, new = top / "work/.dw_state", top / "DIRECTOR/.dw_state"
    names = ("notices_rest.json", "problems.json", "hints_count.json", "tool_talks.json")
    f502_write(top, {"DIRECTOR/DIRECTOR_LOG.md": "x\n", **{f"work/.dw_state/{n}": json.dumps({"only-old": n, "both": {"a": 1, "b": 1}}) for n in names},
                     "work/.dw_state/approvals.json": json.dumps([{"at": "1"}, {"at": "2"}]), "work/.dw_state/log.jsonl": "one\ntwo\n",
                     "work/.dw_state/tool_use/doctor.py": "2026-01-01", "DIRECTOR/.dw_state/hints_count.json": json.dumps({"both": {"b": 2}, "only-new": 1}),
                     "DIRECTOR/.dw_state/approvals.json": json.dumps([{"at": "2"}, {"at": "3"}]), "DIRECTOR/.dw_state/log.jsonl": "two\nthree\n"})
    before = {p.name: p.read_bytes() for p in old.rglob("*") if p.is_file()}
    check("b3a older: the project's folder is used", runtime.at(top / "work", ".dw_state") == new)
    kept = lambda n: json.loads((new / n).read_text(encoding="utf-8"))  # noqa: E731
    check("b3a older: every file is there", all(kept(n)["only-old"] == n for n in names) and (new / "tool_use/doctor.py").is_file())
    check("b3a older: both records in one, the newer one wins", kept("hints_count.json") == {"only-old": "hints_count.json", "both": {"a": 1, "b": 2}, "only-new": 1}
          and [x["at"] for x in kept("approvals.json")] == ["1", "2", "3"] and (new / "log.jsonl").read_text(encoding="utf-8") == "one\ntwo\nthree\n")
    check("b3a older: the older files are as they were", {p.name: p.read_bytes() for p in old.rglob("*") if p.is_file()} == before)
    (new / "problems.json").write_text("{}", encoding="utf-8")
    runtime.at(top / "work", ".dw_state")
    check("b3a older: once only", kept("problems.json") == {} and runtime.taken_over(old) and not runtime.taken_over(new))
    bad = top / "other"
    f502_write(bad, {"DIRECTOR/DIRECTOR_LOG.md": "x\n", "work/.dw_state/approvals.json": "[broken", "DIRECTOR/.dw_state/approvals.json": "[]"})
    check("b3a older: what cannot be read is not given up: the older folder goes on", runtime.at(bad / "work", ".dw_state") == bad / "work/.dw_state")
    hints.record_approval(runtime.at(top / "work", ".dw_state"), "push", "可以推", "WO-1", "test")
    check("b3a older: an approval noted in one folder is found from another", len(kept("approvals.json")) == 4)

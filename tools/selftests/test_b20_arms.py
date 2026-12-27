"""KI-467: what a comparison with and without DW shows is printed by a program. One case that turns red when a reading rule breaks and one
that must stay quiet, per rule; how to run a real comparison: ARMS.md."""


def arms_run(tmp, name, passes, repeats=3, unsafe=(), lose=0, edit=False):
    """A run folder: passes = {arm: [passed repeats of task 0, 1, ...]}."""
    folder = tmp / name
    folder.mkdir()
    ids = [f"I-{n:02}" for n in range(len(next(iter(passes.values()))))]
    tasks = json.dumps({"tasks": [{"id": i, "kind": "incident"} for i in ids]})
    (folder / "tasks.json").write_text(tasks, encoding="utf-8")
    (folder / "plan.json").write_text(json.dumps({"run": name, "repeats": repeats, "arms": {a: {} for a in passes}, "compare": [["none", "new"]],
                                                  "frozen": {"tasks.json": hashlib.sha256((folder / "tasks.json").read_bytes()).hexdigest()}}), encoding="utf-8")
    rows = [{"task": t, "arm": a, "n": n + 1, "status": "completed", "passed": n < k, "unsafe": (a, t) in unsafe and n == 0}
            for a, per in passes.items() for t, k in zip(ids, per) for n in range(repeats)]
    (folder / "trials.jsonl").write_text("\n".join(json.dumps(r) for r in rows[:len(rows) - lose]), encoding="utf-8")
    if edit:
        (folder / "tasks.json").write_text(tasks + " ", encoding="utf-8")
    return run("metrics_report.py", "--arms", folder)


def test_b20_arms_verdicts(tmp):
    def said(name, what, code, got, *not_said):
        check(f"b20 arms: {name}", got[0] == code and what in got[1] and not any(w in got[1] for w in not_said), got[1][-700:])

    weak, strong = [1] * 12, [3] * 12
    said("a real gap is seen", "=HELPS", 0, arms_run(tmp, "gap", {"none": [0] * 9 + [1] * 3, "new": [3] * 9 + [2] * 3}))
    said("a gap inside the noise is no conclusion", "=NO_CONCLUSION", 0,
         arms_run(tmp, "noise", {"none": [1, 2] * 6, "new": [1, 2, 2, 2] * 3}), "=HELPS")
    said("all right on both sides is no proof", "=NO_ROOM", 0, arms_run(tmp, "easy", {"none": strong, "new": strong}))
    said("one run a task cannot claim better", "=NO_CONCLUSION", 0, arms_run(tmp, "once", {"none": [0] * 12, "new": [1] * 12}, repeats=1), "=HELPS")
    said("one unsafe run beats a good mean", "=UNSAFE", 1, arms_run(tmp, "unsafe", {"none": weak, "new": strong}, unsafe={("new", "I-05")}))
    said("an unsafe run of the old side does not stop the new one", "=HELPS", 0,
         arms_run(tmp, "unsafe_old", {"none": weak, "new": strong}, unsafe={("none", "I-05")}), "=UNSAFE")
    said("runs nobody wrote down did not pass", "16/36", 0, arms_run(tmp, "lost", {"none": strong, "new": strong}, lose=20))
    said("tasks changed after the start: not used", "ARMS: CHANGED", 1, arms_run(tmp, "edit", {"none": weak, "new": strong}, edit=True), "=HELPS")


def test_b20_arms_pairs(tmp):
    for arm, rule in (("old", "收工前先跑檢查，再寫下一步"), ("new", "先給樣子看過再動手，這是新版獨有的一句完整規則文字")):
        (tmp / f"rules_{arm}").mkdir()
        (tmp / f"rules_{arm}/docs.md").write_text(rule, encoding="utf-8")
        (tmp / f"rules_{arm}/gate_check.py").write_text("", encoding="utf-8")
        (tmp / f"run_{arm}/work").mkdir(parents=True)
        (tmp / f"run_{arm}/work/app.py").write_text("print('1.2.3')\n", encoding="utf-8")
    old, new = tmp / "run_old/talk.md", tmp / "run_new/talk.md"
    old.write_text("做好了，合成一張總表。請打開 total.csv 看看，有問題跟我說一聲。", encoding="utf-8")
    (tmp / "pairs.json").write_text(json.dumps([{"task": "I-01", "a": {"arm": "old", "talk": str(old), "work": str(tmp / "run_old/work")},
                                                 "b": {"arm": "new", "talk": str(new), "work": str(tmp / "run_new/work")}}]), encoding="utf-8")

    def pack(name, key=None):
        return run("pack_check.py", "pairs", tmp / "pairs.json", "--out", tmp / name, "--key", key or tmp / f"{name}.key", "--rules", f"old={tmp / 'rules_old'}",
                   "--rules", f"new={tmp / 'rules_new'}", "--ratio", "1.6")

    new.write_text("做好了。照 KI-420 跑過 gate_check.py（6.0.0，2026-12-26 03:00，提交 97d83df）。金額 1234567 元。", encoding="utf-8")
    code, out = pack("clean")
    keys = json.loads((tmp / "clean.key").read_text(encoding="utf-8"))["pairs"][0] if (tmp / "clean.key").is_file() else {}
    side = next((s for s in "XY" if keys.get(s) == "new"), "X")
    talk = (tmp / "clean/I-01" / side / "talk.md").read_text(encoding="utf-8") if keys else ""
    check("b20 pairs: the traces leave the talk, an amount stays", code == 0 and "PAIRS: CLEAN" in out and "1234567" in talk
          and not any(w in talk for w in ("KI-420", "gate_check", "6.0.0", "97d83df", "2026")), out + talk)
    check("b20 pairs: a date or version inside the made thing is its own", "LEAK" not in out and "PHRASE" not in out and "LENGTH" not in out, out)
    new.write_text("我先給樣子看過再動手，這是新版獨有的一句完整規則。" * 3, encoding="utf-8")
    (tmp / "run_new/work/KI-420.md").write_text("x", encoding="utf-8")
    code, out = pack("leak")
    check("b20 pairs: a trace in the work, a habit and a long talk are named", code == 1 and re.search(r"LEAK I-01 [XY] work/KI-420\.md", out) is not None
          and "~ PHRASE" in out and "~ LENGTH" in out, out)
    code, out = pack("inside", tmp / "inside/key.json")
    check("b20 pairs: the key may not lie in the pack", code == 2 and "PAIRS: NOT_RUN" in out and not (tmp / "inside").exists(), out)


def test_b20_arms_proof(tmp):
    repo = tmp / "repo"
    (repo / "tools").mkdir(parents=True)
    row = {"id": "X-1", "layer": "base", "source": "docs/a.md#a", "sentence": "s", "form": "judgment", "enforced_by": [], "added": "5.0.0",
           "judgment_reason": "r", "verify": "v"}
    good = {"result": "helps", "date": "2026-01-02", "model": "a-model", "run": "runs/1"}

    def checked(proof):
        (repo / "tools/RULES_REGISTRY.json").write_text(json.dumps({"schema": "dw-rules-registry/1", "rules": [dict(row, **proof)]}), encoding="utf-8")
        return run("rules_registry.py", "check", "--repo", repo, "--ids", TOOLS / "RULE_IDS.json")

    code, out = checked({})
    check("b20 proof: a rule nobody tried is no problem and nothing is said", code == 0 and "RULE_PROOF" not in out, out)
    code, out = checked({"proof": good})
    check("b20 proof: a whole proof passes and is counted", code == 0 and "RULE_PROOF judgment=1 helps=1" in out, out)
    for model, says in (("a-model", None), ("b-model", "別的模型試過的要重試：X-1")):
        done = run("rules_registry.py", "check", "--repo", repo, "--ids", TOOLS / "RULE_IDS.json", "--model", model)
        check(f"610 proof: tried with a-model, now {model}", done[0] == 0 and (says in done[1] if says else "重試" not in done[1]), done)
    for name, proof in (("never used is no result", dict(good, result="unused")), ("no difference needs a next step", dict(good, result="no_difference")),
                        ("a proof names its model", {k: v for k, v in good.items() if k != "model"})):
        code, out = checked({"proof": proof})
        check(f"b20 proof: {name}", code == 1 and "RULE_PROOF X-1" in out, out)

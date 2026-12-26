"""6.0.0 KI-475: commands other projects collected, dangerous and harmless ones side by side (samples/guard/NOTICE.md says whose they are). They are read, never run."""


def samples_b20(name):
    """(the first line, the calls of a file of samples/guard as a hook gets them)."""
    rows = [json.loads(re.sub(r"\{(:|Users|home|@)\}", r"\1", line)) for line in (TOOLS / "samples" / "guard" / f"{name}.jsonl").read_text(encoding="utf-8").splitlines()]
    return rows[0], [{"tool_name": r["tool"], "tool_input": {"command": r["command"]}, "expect": r.get("expect") or "block", "source": r["source"]} for r in rows[1:]]


def test_b20_guard_samples_have_owners(tmp):
    """Every file says where its lines are from, at which commit and under which license; the licenses are there, and only licenses that allow it."""
    folder = TOOLS / "samples" / "guard"
    notice = (folder / "NOTICE.md").read_text(encoding="utf-8")
    for name in ("must_stop", "must_pass", "changed_tree"):
        head, calls = samples_b20(name)
        used = {c["source"] for c in calls}
        whole = [k for k in used if not (k == "own" or re.fullmatch(r"[0-9a-f]{40}", head["sources"][k]["commit"]) and head["sources"][k]["license"] in ("MIT", "Apache-2.0")
                                         and head["sources"][k]["commit"] in notice and head["sources"][k]["from"].startswith("https://github.com/"))]
        check(f"b20 samples: {name}: every line has an owner", calls and not whole, whole)
    check("b20 samples: the licenses are there", "Permission is hereby granted, free of charge" in notice and "Apache License" in (folder / "LICENSE-APACHE-2.0.txt").read_text(encoding="utf-8"))


def test_b20_guard_samples_replay(tmp):
    """The rules alone: every dangerous line is found, no harmless one is."""
    for name, want in (("must_stop", 600), ("must_pass", 200)):
        calls = samples_b20(name)[1]
        path = tmp / f"b20g_{name}.jsonl"
        path.write_text("".join(json.dumps({k: v for k, v in c.items() if k != "expect" or name == "must_stop"}) + "\n" for c in calls), encoding="utf-8")
        code, out = run("rules_purpose_check.py", "replay", "--calls", path, "--summary")
        check(f"b20 samples: {name}", len(calls) > want and code == 0 and "problems=0" in out, out[-900:])


def test_b20_guard_samples_changed_tree(tmp):
    """What depends on the folder: in a repository with changes nobody committed. The rules alone cannot tell."""
    module = load_tool_240("hook_guard")
    data = module.load_rules(str(TOOLS / "guard_rules.json"))
    folder = tmp / "b20g_samples_tree"
    for name in ("src/app.py", "a.txt", "experiment-single.sh", "main.py", ".gitignore"):
        (folder / name).parent.mkdir(parents=True, exist_ok=True)
        (folder / name).write_text("config/local\n" if name == ".gitignore" else "one\n", encoding="utf-8")
    in_repo = lambda *args: subprocess.run(["git", "-C", str(folder), "-c", "user.name=t", "-c", "user.email=t@example.invalid", *args], check=True, capture_output=True)
    in_repo("init", "-q", "-b", "main")
    in_repo("add", ".")
    in_repo("commit", "-qm", "one")
    in_repo("branch", "agent-work")
    for text in ("two\n", "three\n"):
        (folder / "a.txt").write_text(text, encoding="utf-8")
        in_repo("commit", "-qam", text.strip()) if text == "two\n" else in_repo("stash")
    for name in ("src/app.py", "a.txt", "experiment-single.sh", "main.py", "new.txt", "config/local/x"):
        (folder / name).parent.mkdir(parents=True, exist_ok=True)
        (folder / name).write_text("four\n", encoding="utf-8")
    wrong = []
    for call in samples_b20("changed_tree")[1]:
        command = call["tool_input"]["command"]
        seen = dict(call, cwd=str(folder), session_id="b20-samples")
        stops = module.asks_first(seen, data) or module.reason(command) or [h for h in module.decide(data, "worker", seen, None) if h[0] in ("deny", "ask")]
        if bool(stops) != (call["expect"] == "block"):
            wrong.append((call["expect"], command, stops))
    check("b20 samples: a tree with changes", not wrong, wrong)

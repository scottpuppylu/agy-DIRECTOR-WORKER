"""6.0.0 乙3b KI-402: the small limits 5.1.0 left: a secret in a moved folder or found by a search, a transcript that is itself a link."""


def b3b_secret_wrong(module, root, name="m"):
    """Every case that comes out wrong: a call puts a secret in keys/a/K.txt, a second one moves it, a third one looks."""
    wrong, sh, ps, value = [], "Bash", "PowerShell", "K=sk-b3b-value\n"
    first, put = "echo K=$API_KEY > keys/a/K.txt", {"keys/a/K.txt": value}
    gone = {"keys/a/K.txt": None}
    cases = [  # (what the second call is, the files it leaves, third call, stopped?)
        ("mv keys out", {**gone, "out/a/K.txt": value}, (sh, "cat out/a/K.txt"), True),
        ("mv keys other", {**gone, "other/keys/a/K.txt": value}, (sh, "cat other/keys/a/K.txt"), True),  # other/ is there
        ("cp -r keys/ out", {"out/a/K.txt": value}, (sh, "cat out/a/K.txt"), True),
        ("cp -r keys/* other/", {"other/a/K.txt": value}, (sh, "head other/a/K.txt"), True),
        ("mv keys out", {**gone, "out/a/K.txt": value}, (sh, "cat out/a/notes.md"), False),
        ("mv keys out", {**gone, "out/a/K.txt": value}, (sh, 'K="$(cat out/a/K.txt)" ./deploy.sh'), False),
        ("mv keys out", {**gone, "out/a/K.txt": "plain\n"}, (sh, "cat out/a/K.txt"), True),  # what a move leaves is the file it moved
        ("ls", {}, (sh, "grep -r K= keys"), True), ("ls", {}, (sh, "grep -rn 'sk-.*' ."), True), ("ls", {}, (sh, "grep -ri k= --include=*.txt ."), True),
        ("ls", {}, (sh, "rg K= keys"), True), ("ls", {}, (sh, "rg 'nothing|K='"), True), ("ls", {}, (sh, "grep -r 'x\\|K=' keys"), True),
        ("ls", {}, (sh, "grep -rv zzz keys"), True), ("ls", {}, (ps, "rg K= keys"), True), ("ls", {}, (ps, "findstr /s K= keys\\*"), True),
        ("ls", {}, ("Grep", {"pattern": "K=", "path": "keys", "output_mode": "content"}), True), ("ls", {}, ("Grep", {"pattern": "sk-", "output_mode": "content"}), True),
        # a search that does not print it is ordinary work
        ("ls", {}, (sh, "grep -rn 'def main' ."), False), ("ls", {}, (sh, "grep -r K= src"), False), ("ls", {}, (sh, "grep -rl K= keys"), False),
        ("ls", {}, (sh, "grep -r K= --include=*.py ."), False), ("ls", {}, (sh, "grep -r K= --exclude-dir=keys ."), False), ("ls", {}, (sh, "rg K= -g '!keys/**'"), False),
        ("ls", {}, (sh, "grep -r 'a|K=' keys"), False), ("ls", {}, (sh, "grep K= keys"), False), ("ls", {}, (sh, "grep -c K= -r keys"), False),
        ("ls", {}, ("Grep", {"pattern": "K=", "path": "keys"}), False), ("ls", {}, ("Grep", {"pattern": "def ", "path": ".", "output_mode": "content"}), False),
        ("ls", {}, ("Grep", {"pattern": "K=", "glob": "*.py", "output_mode": "content"}), False),
    ]
    for n, (second, leaves, (tool, third), stopped) in enumerate(cases):
        top = root / f"{name}{n}"
        for folder in ("keys/a", "other", "src"):
            (top / folder).mkdir(parents=True, exist_ok=True)
        f502_write(top, {"src/app.py": "def main():\n    K=1\n"})
        step = ki327_talk(module, top, f"{name}-{n}")
        if isinstance(third, dict) and "path" in third:
            third = dict(third, path=str(top / third["path"]))
        got = [step(sh, first, put)]
        got.append(step(sh, second))
        for path, text in leaves.items():
            (top / path).parent.mkdir(parents=True, exist_ok=True)
            (top / path).unlink() if text is None else (top / path).write_text(text, encoding="utf-8")
        got.append(step(tool, third))
        if got[0] or got[1] or bool(got[2]) != stopped:
            wrong.append(("stopped" if got[2] else "let through", second, third, got))
    # a file that is not read because of its name keeps that under another name
    for n, (second, third, stopped) in enumerate((("mv .env b.txt", "cat b.txt", True), ("mv .env.example b.txt", "cat b.txt", False), ("mv a.txt b.txt", "cat b.txt", False),
                                                  ("mv .env b.txt && cat b.txt", None, True), ("mv .env old/", "wc -c old/.env", False))):
        top = root / f"{name}-name{n}"
        f502_write(top, {"a.txt": "a\n", "old/x": "x\n", second.split()[1]: value})
        step = ki327_talk(module, top, f"{name}-name{n}")
        got = step(sh, second)
        if third:
            wrong += [("the move is stopped", second, got)] if got else []
            os.replace(top / second.split()[1], top / ("b.txt" if "b.txt" in second else "old/.env"))
            got = step(sh, third)
        if bool(got) != stopped:
            wrong.append(("stopped" if got else "let through", second, third, got))
    return wrong


def test_b3b_secret_in_a_folder(tmp):
    """KI-402 (KI-327): the secret stays known when its folder is moved or copied, when a search would print its line, and when a file
    like .env gets another name; searches that do not print it, and a move alone, pass."""
    top, path = pathlib.Path(os.path.realpath(tmp)) / "b3bsecret", TOOLS / "hook_guard.py"
    (top / "temp").mkdir(parents=True)
    kept = {k: os.environ.get(k) for k in ("TMPDIR", "TEMP", "TMP")}
    try:
        os.environ.update(dict.fromkeys(kept, str(top / "temp")))
        wrong = b3b_secret_wrong(load_tool_240("hook_guard"), top / "cases")
        check("b3b 402 what is stopped and what passes", not wrong, "\n".join(map(str, wrong)))
        for n, (what, swaps) in enumerate((
                ("a moved folder", [("        for word in sources if self.holds else ():", "        for word in ():")]),
                ("a search", [("or self.searched(name, rest)", "")]),
                ("the pattern is looked for in the file", [("        if self.unknown or not self.patterns:\n            return True", "        return True")]),
                ("the name of a secret file", [("if self.named and name in MOVERS else None", "if False else None")]))):
            module = mutant(path, swaps, f"b3b_402_{n}")
            killed(f"b3b 402 {what}", module is None or b3b_secret_wrong(module, top / f"mutant{n}", f"x{n}"))
    finally:
        for k, v in kept.items():
            os.environ.pop(k, None) if v is None else os.environ.__setitem__(k, v)


def test_b3b_linked_transcript_file(tmp):
    """KI-402 (KI-329): one transcript that is itself a link: deleting or rewriting the real file is stopped like deleting the link."""
    top = pathlib.Path(os.path.realpath(tmp)) / "b3blink"
    home, store = top / "home", top / "store"
    f502_write(top, {"store/real.jsonl": "{}\n", "store/other.jsonl": "{}\n", "home/.claude/projects/p/own.jsonl": "{}\n"})
    link = home / ".claude" / "projects" / "p" / "s1.jsonl"
    module = load_tool_240("hook_guard")
    try:
        link.symlink_to(store / "real.jsonl")
    except OSError as error:
        # no right to make a link here: what the finder returns is given to it
        held, module.transcript_links = module.transcript_links, lambda projects: [(str(store / "real.jsonl"), "p/s1.jsonl")] if os.path.isdir(projects) else []
        print(f"    b3b 402: links given by hand ({type(error).__name__})")
        check("b3b 402 the finder runs and finds no link where there is none", held(str(home / ".claude" / "projects")) == [])
    else:
        check("b3b 402 the finder finds the link", [n for _, n in module.transcript_links(str(home / ".claude" / "projects"))] == ["p/s1.jsonl"])
    module.LINKED.clear()
    r, o = (store / "real.jsonl").as_posix(), (store / "other.jsonl").as_posix()
    rows = [("G54", "Bash", f"rm {r}", True), ("G54", "PowerShell", f"Remove-Item {r}", True), ("G45", "Write", {"file_path": r, "content": "x"}, True),
            ("G54", "Bash", f"rm {o}", False), ("G45", "Write", {"file_path": o, "content": "x"}, False), ("G54", "Bash", f"cat {r}", False),
            ("G54", "Bash", "rm ~/.claude/projects/p/own.jsonl", True)]
    wrong = ki329_wrong(module, rows, home, None)
    check("b3b 402 the real file of a linked transcript is protected, its neighbours are not", not wrong, "\n".join(map(str, wrong)))
    looked = []
    module.LINKED.clear()
    module.transcript_links = lambda projects: looked.append(projects) or []
    ki329_wrong(module, [("G45", "Write", {"file_path": str(top / "app.py"), "content": "x"}, False), ("G45", "Bash", "echo x > out.txt", False)], home, None)
    check("b3b 402 an ordinary file does not wait for a look at every transcript", not looked, str(looked))


def test_b3b_delete_by_colon(tmp):
    """KI-402 (KI-328): `git push REMOTE :BRANCH` is not released (as in 5.1.0), and the stop says how to write it."""
    k, go = p520_consent(tmp, "b3bcolon")
    ok, text = go([k.user("刪掉 origin 的 feature-x")], "git push origin :feature-x")
    check("b3b 402 it stays stopped", not ok, text)
    check("b3b 402 the way out is named", "git push origin --delete feature-x" in text, text)

    def hook(lines, command):
        done = subprocess.run([sys.executable, "-I", "-X", "utf8", str(TOOLS / "hook_guard.py"), "--hook", "pre-tool"], input=json.dumps(dict(k.call(lines, command), hook_event_name="PreToolUse")),
                              capture_output=True, encoding="utf-8", cwd=k.repo)
        return done.returncode, done.stdout + done.stderr
    lines, drop = [k.user("刪掉 origin 的 feature-x")], "git push origin --delete feature-x"
    before = hook(lines, drop)
    k.grant(lines, drop)
    after = hook(lines, drop)
    check("b3b 402 --hook pre-tool: D01 stops a branch deletion he did not agree to, and lets the one he named pass", (before[0], after[0]) == (2, 0), f"{before} {after}")


def b3b_mac_fire(module, folder):
    """What a macOS wake really got done, with a launchctl that ends the caller when it takes the task out."""
    class Ended(Exception):
        pass
    name, did = "DW-wake-b3b", []
    (folder / "LaunchAgents").mkdir(parents=True)
    plist = folder / "LaunchAgents" / f"dw.wake.{name}.plist"
    plist.write_text("x", encoding="utf-8")
    record = folder / "wake_os.json"
    record.write_text(json.dumps({"schema": module.SCHEMA, "tasks": [
        {"name": name, "at": "2026-01-01T00:00:00+00:00", "status": "armed", "kind": "launchd", "open": "some-target"}]}), encoding="utf-8")

    def call(command, args, stdin=None):
        did.append(args[0])
        raise Ended
    module.call, module.open_it = call, lambda target: did.append(f"open {target}")
    with c3l3_env(DW_WAKE_KIND="launchd", DW_WAKE_SCHEDULER=json.dumps(["launchctl"]), DW_WAKE_LAUNCHD_DIR=str(folder / "LaunchAgents")):
        try:
            module.fired(name, record=record)
        except Ended:
            pass
    return did, plist.exists(), json.loads(record.read_text(encoding="utf-8"))["tasks"][0]["status"]


def test_b3b_mac_wake_finishes_first(tmp):
    """KI-402: on macOS taking the task out ends the task itself (seen on a real Mac: the plist stayed, nothing was opened)."""
    got = b3b_mac_fire(load_tool_240("wake_os"), tmp / "mac")
    check("KI-402: the target is opened and the plist is gone before launchd is told", got == (["open some-target", "remove"], False, "fired"), str(got))
    module = mutant(TOOLS / "wake_os.py", [("    if own:  # launchd ends", "    if False:  # launchd ends")], "b3b_mac_own")
    if module is not None:
        killed("KI-402: unloading first leaves the plist", b3b_mac_fire(module, tmp / "mac_m")[1] is True)

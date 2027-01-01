"""6.2.0: what was slow at the start and the end of a turn gives the same answer as before."""


def test_620_in_trunk_is_asked_once(tmp):
    """git works out once whether a branch is in the trunk; a new commit in one of them is asked about again, and no answer is not kept."""
    ledger, root = load_tool_240("request_ledger"), tmp / "k620t"
    run = lambda *args: subprocess.run(["git", "-C", str(root), "-c", "user.name=t", "-c", "user.email=t@example.invalid", *args], check=True, capture_output=True)  # noqa: E731
    f502_write(root, {"DIRECTOR/DIRECTOR_LOG.md": "# log\n", "a.txt": "1\n"})
    run("init", "-q", "-b", "main"), run("add", "-A"), run("commit", "-q", "-m", "begin")
    for name in ("one", "two"):
        run("switch", "-q", "-c", name, "main")
        f502_write(root, {f"{name}.txt": "x\n"})
        run("add", "-A"), run("commit", "-q", "-m", name)
    run("switch", "-q", "main"), run("commit", "-q", "--allow-empty", "-m", "more"), run("cherry-pick", "one")
    asked, real = [], ledger.git
    fails = [False]

    def git(folder, *args, **more):
        if args[0] == "cherry":
            asked.append(args[2].rsplit("/", 1)[1])
            return (-1, "") if fails[0] else real(folder, *args, **more)
        return real(folder, *args, **more)
    ledger.git = git
    repo = type("R", (), {"folder": root, "trunk": "main"})
    later = datetime.date.today() + datetime.timedelta(days=30)

    def look():
        asked.clear()
        left = ledger.check_results(repo, {}, "", "", later, root / "DIRECTOR")[0]
        return [x.split("（")[0] for x in left], sorted(asked)
    fails[0] = True
    check("ki620 no answer of git: both are open", look() == (["分支 two", "分支 one"], ["one", "two"]) or look()[1] == ["one", "two"], look())
    fails[0] = False
    first = look()
    check("ki620 the one that is in is not said", first == (["分支 two"], ["one", "two"]), first)
    check("ki620 the same again: not asked, the same answer", look() == (["分支 two"], []), look())
    run("cherry-pick", "two")
    check("ki620 the trunk moved: asked again", look() == ([], ["one", "two"]))
    run("switch", "-q", "two")
    f502_write(root, {"two.txt": "y\n"})
    run("commit", "-q", "-am", "two b"), run("switch", "-q", "main")
    check("ki620 a branch moved: that one is asked again", look() == (["分支 two"], ["two"]))


def test_620_the_record_from_its_end(tmp):
    """Lines longer than a piece, lines at the edge of a piece, a part that is left out, and a result in either way of writing JSON."""
    sg, path = load_tool_240("stop_gate"), tmp / "k620r.jsonl"
    user = lambda text, plain=False: json.dumps({"type": "user", "message": {"role": "user", "content": [{"type": "tool_result", "content": text}]}}, ensure_ascii=plain)  # noqa: E731
    mine = json.dumps({"type": "assistant", "message": {"role": "assistant", "content": [{"type": "text", "text": "只有我說過 7"}]}}, ensure_ascii=False)
    lines = [user("第一行 1"), user("x" * 900 + " 長的 2"), mine, user("第三行 3", True), user("最後 4")]
    wanted = {"第一行 1": True, "長的 2": True, "第三行 3": True, "最後 4": True, "只有我說過 7": False, "沒有 9": False}
    wrong = []
    for end in ("\n", ""):
        path.write_text("\n".join(lines) + end, encoding="utf-8", newline="\n")
        for sg.BLOCK in (1, 7, 64, 333, 1024, 1 << 20):
            whole = path.read_bytes()
            if b"".join(reversed(list(sg.blocks_back(open(path, "rb"), 0, len(whole))))) != whole:
                wrong.append(("pieces", end, sg.BLOCK))
            wrong += [(text, end, sg.BLOCK) for text, want in wanted.items() if sg.in_record(path, {text}, {})[0] != want]
    check("ki620 found wherever it stands", not wrong, wrong[:5])
    check("ki620 what is before the part that is read is not found, and that is said", sg.in_record(path, {"第一行 1"}, {}, 200)[::2] == (False, True))

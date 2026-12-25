"""6.0.0 KI-445, KI-446, KI-447: 已生效 is checked by what the commit did, not by its title or its number."""

B20_ITEMS = [f"def entry_{n}(menu):\n    return menu.add('item {n}', order={n * 7})\n" for n in range(12)]
B20_MENU = "".join(B20_ITEMS)
B20_APP = "import sys\n\nshop = {}\nsound = True\n\ndef run():\n    return shop\n"
B20_START = {"src/app.py": B20_APP.format("False"), "src/logo.bin": "\0one", "src/old.py": "ads = 1\nshow_ads(ads)\ntrack(ads)\n", "conf.yml": "top:\n  on: true\nlow:\n  on: false\n",
             "flags.json": '{"shop": false}'}
B20_GONE, B20_LOOK = "REQUEST_NOT_DELIVERED", "REQUEST_CHANGED_LATER"


def b20_stories():
    """{name: (steps, code wanted)}. A step is (branch, title, files it leaves changed: text, or None for a file taken out, branch merged in or None);
    the step whose title is `it` is the commit named as evidence, `main` is the delivered version."""
    menu, on = {"src/menu.py": B20_MENU}, {"src/app.py": B20_APP.format("True")}
    it, ships = {**menu, **on}, []
    undo = {"src/menu.py": None, "src/app.py": B20_START["src/app.py"]}
    half = {"src/menu.py": "".join(B20_ITEMS[:2]) + "def rows(menu):\n    menu.fill(range(2, 12))\n"}
    other = ("main", "other work", {"src/other.py": "other = 1\n"}, None)
    tuned = B20_MENU.replace("order=77", "order=78")

    def after(*later, first=None):
        return [("main", "it", first or it, None), *(("main", "later", files, None) for files in later)]

    def side(*later, first=None):
        return [("side", "it", first or menu, None), other, *later]
    text, ads = {"src/hello.py": "print('hello to everybody')\n"}, {"src/old.py": "ads = 1\n"}
    return {
        "in the version": (after(), ""),
        "never merged": (side(), B20_GONE),
        "another commit with the same title": (side(("main", "it", {"src/unrelated.py": "nothing = 1\n"}, None)), B20_GONE),
        "picked under another title": (side(("main", "a new title", menu, None)), ""),
        "squashed with more work": (side(("side", "second half", menu, None), ("main", "menu (#12)", menu, None), first={"src/menu.py": "".join(B20_ITEMS[:6])}), ""),
        "squashed, and rewritten in part later": (side(("main", "menu (#12)", menu, None), ("main", "later", half, None)), B20_LOOK),
        "squashed and reverted": (side(("main", "menu (#12)", menu, None), ("main", "Revert", {"src/menu.py": None}, None)), B20_GONE),
        "the version has the older try, not the correction": (side(("main", "an older try", {"src/menu.py": B20_MENU.replace("order=77", "order=0")}, None)), B20_GONE),
        "reverted": (after(undo), B20_GONE),
        "taken out by hand under a harmless title": (after({"src/menu.py": "pass\n", "src/app.py": B20_START["src/app.py"]}), B20_GONE),
        "reverted and put back": (after(undo, it), ""),
        "only its switch turned back": (after({"src/app.py": B20_START["src/app.py"]}), B20_LOOK),
        "most of it rewritten": (after(half), B20_LOOK),
        "a third of it taken out": (after({"src/menu.py": "".join(B20_ITEMS[:8])}), B20_LOOK),
        "its file deleted": (after({"src/menu.py": None}, first=menu), B20_GONE),
        "one line of many tuned": (after({"src/menu.py": tuned}), ""),
        "a third of the lines tuned": (after({"src/menu.py": re.sub(r"order=(\d*[02468])\)", r"order=\g<1>1)", B20_MENU)}), ""),
        "indented and spaced anew": (after({"src/menu.py": "".join("  " + l.replace("    ", "\t") + "\r\n" for l in B20_MENU.splitlines())}), ""),
        "more code around it": (after({"src/menu.py": "import os\n" + B20_MENU + "\ndef more():\n    return os\n"}), ""),
        "its file has another name": (after({"src/menu.py": None, "src/ui/shop_menu.py": B20_MENU}), ""),
        "another name, and a small fix": (after({"src/menu.py": None, "src/ui/shop_menu.py": "import os\n" + tuned}), ""),
        "a part moved to a new file": (after({"src/menu.py": "".join(B20_ITEMS[:6]), "src/rows.py": "".join(B20_ITEMS[6:])}), ""),
        "lines taken out": (after(first=ads), ""),
        "lines taken out are back": (after({"src/old.py": B20_START["src/old.py"]}, first=ads), B20_GONE),
        "lines taken out on a branch only": (side(first=ads), B20_GONE),
        "a file taken out": (after(first={"src/old.py": None}), ""),
        "a file taken out is back": (after({"src/old.py": B20_START["src/old.py"]}, first={"src/old.py": None}), B20_GONE),
        "a picture": (after(first={"src/logo.bin": "\0two"}), ""),
        "a picture on a branch only": (side(first={"src/logo.bin": "\0two"}), B20_GONE),
        "a newer picture": (after({"src/logo.bin": "\0three"}, first={"src/logo.bin": "\0two"}), B20_LOOK),
        "the old picture is back": (after({"src/logo.bin": "\0one"}, first={"src/logo.bin": "\0two"}), B20_GONE),
        "a line that stands elsewhere too, turned back": (after({"conf.yml": "# notes\ntop:\n  on: true\nlow:\n  on: false\n"}, first={"conf.yml": "top:\n  on: true\nlow:\n  on: true\n"}), B20_GONE),
        "a line that stands elsewhere too, still there": (after({"conf.yml": "# notes\ntop:\n  on: true\nlow:\n  on: true\n"}, first={"conf.yml": "top:\n  on: true\nlow:\n  on: true\n"}), ""),
        "a longer line with it inside": (after({"flags.json": '{"shop": true, "sale": 1}'}, first={"flags.json": '{"shop": true}'}), B20_LOOK),
        "commented out": (after({"src/hello.py": "# print('hello to everybody')\n"}, first=text), B20_LOOK),
        "a merge as evidence": ([("side", "menu", menu, None), other, ("main", "it", menu, "side")], ""),
        "a merge that was reverted": ([("side", "menu", menu, None), other, ("main", "it", menu, "side"), ("main", "Revert", {"src/menu.py": None}, None)], B20_GONE),
        "records written anew say nothing": (after({"DIRECTOR/RESUME_STATE.md": "all new\n"}, first={**menu, "DIRECTOR/RESUME_STATE.md": "".join(f"step {n}\n" for n in range(60))}), ""),
        "only blank lines on a branch": (side(first={"src/old.py": "ads = 1\n\nshow_ads(ads)\ntrack(ads)\n"}), B20_GONE),
    }


def b20_history(root, stories):
    """Writes every story into the repo in one go, each on branches of its own; {name: {title: commit, "end": the last one of main}}."""
    out, marks = [], {}

    def data(text):
        raw = text.encode("utf-8")
        out.append(b"data %d\n" % len(raw) + raw + b"\n")

    def commit(ref, title, files, parents):
        mark = len(marks) + 1
        marks[mark] = None
        out.append(f"commit {ref}\nmark :{mark}\ncommitter T <t@example.invalid> {1790000000 + mark} +0000\n".encode())
        data(title)
        out.extend(f"{word} :{p}\n".encode() for word, p in zip(("from", "merge"), parents))
        for path, text in files.items():
            if text is None:
                out.append(f"D {path}\n".encode())
            else:
                out.append(f"M 100644 inline {path}\n".encode())
                data(text)
        return mark
    start, said = commit("refs/heads/start", "start", B20_START, ()), {}
    for number, (name, (steps, _)) in enumerate(stories.items()):
        at = {"main": start, "side": start}
        for branch, title, files, merged in steps:
            at[branch] = commit(f"refs/heads/s{number}/{branch}", title, files, [at[branch], *([at[merged]] if merged else [])])
            said.setdefault(name, {}).setdefault(title, at[branch])
        said[name]["end"] = at["main"]
    subprocess.run(["git", "-C", str(root), "fast-import", "--quiet", "--export-marks=marks.txt"], input=b"".join(out), check=True, capture_output=True)
    marks = {int(line.split()[0][1:]): line.split()[1] for line in (root / "marks.txt").read_text(encoding="utf-8").splitlines()}
    return {name: {title: marks[m] for title, m in row.items()} for name, row in said.items()}


def b20_found(module, repo, sha, rev, proof=""):
    """(the codes, the texts) for one 已生效 row that names this commit."""
    repo.version, repo.delivered = rev, module.Delivery(repo)
    found, seen = module.check_requests([["R-1", "選單", "選單", "已生效", f"提交 {sha} {proof}", "甲", "2026-12-01"]], repo, datetime.date(2026, 12, 26))
    return " ".join(found), " ".join(x for v in found.values() for x in v), seen


def b20_repo(tmp, name):
    root = tmp / name
    (root / "DIRECTOR").mkdir(parents=True)
    p520_git(root, "init", "-q", "-b", "main")
    return root


def test_b20_delivered_by_content(tmp):
    """KI-445 (a title is no proof), KI-446 (reverted or taken out later), KI-447 (the same content under another number): 39 histories."""
    root, stories = b20_repo(tmp, "b20"), b20_stories()
    commits = b20_history(root, stories)

    def wrong(module, names=stories):
        bad, repo = [], module.Repo(root, commits["in the version"]["end"], None, root / "DIRECTOR")
        for name in names:
            got, said, _ = b20_found(module, repo, commits[name]["it"], commits[name]["end"])
            if got != stories[name][1]:
                bad.append(f"{name}: {got or 'silent'}, wanted {stories[name][1] or 'silent'} {said}")
        return bad
    tool = TOOLS / "request_ledger.py"
    check("b20 445 what the commit did is looked for", not (left := wrong(load_tool_240("request_ledger"))), "\n".join(left))
    for name, swap, story in (
            ("a revert", ('        return "reverted" if undone else "gone", kept', '        return "whole", kept'), "reverted"),
            ("a switch turned back", ('        if undone:\n            return "back", kept', "        if False:\n            pass"), "only its switch turned back"),
            ("a branch that was never merged", ('                state, title = "missing",', '                state, title = "whole",'), "another commit with the same title"),
            ("the older try", ('        if not inside and state != "whole":', '        if not inside and state != "minor":'), "the version has the older try, not the correction"),
            ("lines that are back", ("            out[\"back\"] += back", "            pass"), "lines taken out are back")):
        module = mutant(tool, [swap], f"b20_{name}")
        if module:
            killed(f"b20 446 {name}", wrong(module, [story]))


def test_b20_the_director_looked(tmp):
    """What was changed later is asked about once: 看過 k... holds for that state of the lines, not for another one, not without a word, and not for
    what never got into the version."""
    menu = {"src/menu.py": B20_MENU}
    half = "".join(B20_ITEMS[:2]) + "def rows(menu):\n    menu.fill(range(2, 12))\n"
    chain = [("main", "it", menu, None), ("main", "half", {"src/menu.py": half}, None),
             ("main", "around", {"src/menu.py": "import os\n" + half.replace("def rows", "SIZE = 12\n\ndef rows").replace("SIZE = 12\n\n", "") + "def more():\n    return os\n", "src/other.py": "x = 1\n"}, None),
             ("main", "other lines", {"src/menu.py": "import os\n" + half, "src/other.py": "x = 2\n"}, None),
             ("main", "again", {"src/menu.py": half.replace("menu.fill(range(2, 12))", "pass")}, None), ("main", "gone", {"src/menu.py": None}, None),
             ("side", "never", {"src/side.py": B20_MENU.replace("item", "row")}, None)]
    root = b20_repo(tmp, "b20look")
    sha, module = b20_history(root, {"chain": (chain, "")})["chain"], load_tool_240("request_ledger")
    repo = module.Repo(root, sha["end"])

    def ask(rev, proof="", it="it"):
        return b20_found(module, repo, sha[it], sha[rev], proof)
    code, said, _ = ask("half")
    key = (re.search(r"k([0-9a-f]{8})", said) or ["", ""])[1]
    check("b20 446 a key to answer with", code == B20_LOOK and key, f"{code} {said}")
    for name, rev, proof, want in (("read, with a reason", "half", f"看過 k{key} 改寫成一次排完", ""), ("in back quotes", "half", f"看過 `k{key}` 改寫成一次排完", ""),
                                   ("no word of what was seen", "half", f"看過 k{key}", B20_LOOK), ("another key", "half", "看過 k00000000 改寫過", B20_LOOK),
                                   ("only the key, nobody says it was read", "half", f"k{key} 改寫過", B20_LOOK),
                                   ("a later version, other lines changed: not asked again", "other lines", f"看過 k{key} 改寫過", ""),
                                   ("those lines changed again: asked again", "again", f"看過 k{key} 改寫過", B20_LOOK),
                                   ("and taken out: asked again", "gone", f"看過 k{key} 改寫過", B20_GONE)):
        got, text, _ = ask(rev, proof)
        check(f"b20 446 {name}", got == want, f"{got} {text}")
    code, said, _ = ask("gone")
    gone = (re.search(r"k([0-9a-f]{8})", said) or ["", ""])[1]
    check("b20 446 all of it gone can be answered too", code == B20_GONE and gone and ask("gone", f"看過 k{gone} 使用者改用搜尋")[0] == "", f"{code} {said}")
    code, said, _ = ask("end", it="never")
    check("b20 445 never merged has no key: it is merged, not read", code == B20_GONE and not re.search(r"k[0-9a-f]{8}", said), f"{code} {said}")
    module = mutant(TOOLS / "request_ledger.py", [('key.lower() == left["key"]', "True")], "b20_key")
    if module:
        killed("b20 446 any key will do", [1] if ask("half", "看過 k00000000 改寫過")[0] == "" else [])


def test_b20_in_time(tmp):
    """A big project has a limit: what was not looked at is said, never a pass; at a hook the rest comes the next time, and what was found is kept."""
    menu = {"src/menu.py": B20_MENU}
    root = b20_repo(tmp, "b20time")
    sha = b20_history(root, {"s": ([("main", "it", menu, None), ("side", "never", {"src/side.py": "x = 1\n"}, None), ("main", "later", {"src/other.py": "y = 1\n", "src/more.py": "z = 1\n"}, None),
                                    ("main", "tuned", {"src/menu.py": B20_MENU.replace("order=77", "order=78")}, None)], "")})["s"]
    director, module = root / "DIRECTOR", load_tool_240("request_ledger")
    (director / "REQUESTS.md").write_text(P520_REQ + f"| R-1 | 選單 | 選單 | 已生效 | 提交 {sha['it']} | 甲 | 2026-12-01 |\n", encoding="utf-8")
    kept = module._load("_runtime").state_home(director) / module.DELIVERED
    look = lambda rev, **more: module.look(director, rev=sha[rev], today=datetime.date(2026, 12, 26), **more)  # noqa: E731
    module.COMMIT_QUICK = module.COMMIT_SECONDS = 0
    quick, full = look("it", quick=True), look("it")
    said = "\n".join(full["lines"])
    check("b20 446 no time at a hook: said, no warning, not kept", any("COMMITS_UNFINISHED" in l for l in quick["lines"]) and "REQUEST_UNSEEN" not in quick["stops"]
          and "還沒對" in "\n".join(quick["scope"]) and not kept.exists(), quick["lines"])
    check("b20 446 no time by hand: it cannot be told, and that stops a version", "REQUEST_UNSEEN" in full["stops"] and "查不出來" in said, said)
    code, _, _ = b20_found(module, module.Repo(root, sha["it"]), sha["it"], sha["it"], "看過 k" + (re.search(r"k([0-9a-f]{8})", said) or ["", "none"])[1] + " 選單看得到")
    check("b20 446 the director saw it in the product", code == "", code)
    module = load_tool_240("request_ledger")
    first = look("later")
    check("b20 446 there: kept", not first["stops"] and json.loads(kept.read_text(encoding="utf-8"))["commits"][sha["it"]]["state"] == "whole", first["lines"])
    asked, real = [], module.Delivery.look
    module.Delivery.look = lambda self, full: asked.append(full) or real(self, full)
    look("later")
    check("b20 446 the same version is not looked at twice", not asked, asked)
    look("tuned")
    check("b20 446 a version that touched its file is", asked == [sha["it"]], asked)
    look("later")
    look("it")
    check("b20 446 back to the older one: looked at again; one that left its files alone is not", len(asked) == 2, asked)
    module.LOOK_FILES = 1
    (director / "REQUESTS.md").write_text(P520_REQ + f"| R-1 | 選單 | 選單 | 已生效 | 提交 {sha['later']} | 甲 | 2026-12-01 |\n", encoding="utf-8")
    said = "\n".join(look("tuned")["scope"])
    check("b20 446 a commit with too many files: said that a part was looked at", "只抽看 1 個檔" in said, said)

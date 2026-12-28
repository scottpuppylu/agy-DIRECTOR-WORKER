"""6.1.0 KI-515: a check goes by facts, never by what the words seem to mean. Each group has the wrong answers the audit found (the same thing said in
Chinese, English, Japanese or in other words must give one answer) and, beside them, the real problem the old word list caught, still caught by a fact."""


def w610_order(root, name="WO-001-a.md", scope="src/**", ac=None, extra=""):
    text = ORDER.format(base="abc123").replace("- src/**\n", f"- {scope}\n") + extra
    return _write_text(root / name, text if ac is None else text.replace("| AC-1 | parser accepts empty input | run test_parser | exit 0 | | | |", ac))


def test_610_words_what_an_order_names(tmp):
    """A1: SCOPE, FORBIDDEN and REQUIRED_CHANGES name a file, a folder or a glob; an entry that names none fails in every language. A word such as
    `etc.` inside a sentence or a name fails nothing."""
    root = tmp / "w610_order"
    root.mkdir()
    subprocess.run(["git", "init", "-q"], cwd=root, check=True, capture_output=True)
    (root / "assets").mkdir()
    (root / "game/levels").mkdir(parents=True)
    code_of = lambda **more: run("gate_check.py", "--order", w610_order(root, **more), cwd=root)  # noqa: E731
    for name, scope in {"zh": "相關檔案", "zh sentence": "其他必要的檔案", "en": "whatever is needed", "en word": "tbd", "ja": "関連ファイル", "es": "los archivos necesarios",
                        "after a glob": "src/** etc.", "after a folder": "app/ 等等", "case": "視情況"}.items():
        code, out = code_of(scope=scope)
        check(f"610 a1 {name}: names no file, told how to write it", code == 1 and f"SCOPE: vague entry: {scope}" in out and "反引號" in out, out[-600:])
    for name, scope in {"a folder that is there": "assets", "one beside DIRECTOR, in the folder of the code": "levels", "a new folder": "新功能/", "a name with a word of the old list": "docs/適當/**", "exactly this name": "`相關檔案`",
                        "a note": "src/**（新）", "spaces": "docs/my notes.md", "a comment": "src/**  # 等等", "nothing": "NONE"}.items():
        code, out = code_of(scope=scope)
        check(f"610 a1 {name}: fine", code == 0 and "vague" not in out, out[-600:])
    code, out = code_of(scope="w610samples")
    check("610 a1 a bare name, and nothing of the project is here: said, not stopped", code == 0 and "NOT_CHECKED SCOPE: w610samples" in out, out[-600:])
    code, out = code_of(scope="assets\n- w610samples")
    check("610 a1 a bare name that is not there, in a project that is", code == 1 and "vague entry: w610samples" in out, out[-600:])
    code, out = code_of(extra="\nThe samples are read from `parts/a.csv`.\n", scope="parts")
    check("610 a1 a folder the order names elsewhere: fine", code == 0, out[-600:])
    forbid = lambda *items: run("gate_check.py", "--order", _write_text(root / "WO-001-a.md", re.sub(r"(FORBIDDEN:\n)(- .*\n)+", lambda m: m[1] + "".join(f"- {i}\n" for i in items), ORDER.format(base="abc123"))), cwd=root)  # noqa: E731
    for words in ("其他所有專案檔案", "anything else", "その他すべて"):
        code, out = forbid("docs/**", words, words + " 2")
        check(f"610 a1 FORBIDDEN, {words} beside a place, below a folder of SCOPE: every one at once", code == 1 and f"FORBIDDEN: vague entry: {words}、{words} 2（" in out, out[-600:])
        code, out = forbid(words)
        check(f"610 a1 FORBIDDEN, {words}: no entry names a place", code == 1 and f"FORBIDDEN: vague entry: {words}" in out, out[-600:])
    gate = mutant(TOOLS / "gate_check.py", [('if key != "FORBIDDEN" and not names_place(item, text, roots):', "if False:")], "w610_place")
    if gate is not None:
        killed("610 a1 the entry", not any("vague entry" in p for p in gate.check_order(w610_order(root, scope="関連ファイル").read_text(encoding="utf-8"), [])))
    wrong_disk = mutant(TOOLS / "gate_check.py", [("    return any(on_disk(root, bare) for root in roots) or", "    return")], "w610_disk")
    if wrong_disk is not None:
        killed("610 a1 the disk", any("vague entry" in p for p in wrong_disk.check_order(w610_order(root, scope="assets").read_text(encoding="utf-8"), [], [root])))


def test_610_words_what_forbidden_protects(tmp):
    """A1: below a folder of SCOPE a FORBIDDEN entry that names no place protects nothing (scope_check.py passes the change), so the order stops and shows how
    to write it; beside SCOPE entries that are single files it is said, for any other file is outside anyway (not in a shared checkout: it stops there too). Two fixed forms hold no path."""
    root = tmp / "w610_forbidden"
    root.mkdir()
    git = lambda *a: subprocess.run(["git", "-c", "user.name=t", "-c", "user.email=t@example.invalid", *a], cwd=root, check=True, capture_output=True, text=True).stdout.strip()  # noqa: E731
    git("init", "-q")
    f502_write(root, {"src/pay/charge.py": "a = 1\n", "src/menu/list.py": "a = 1\n", "src/.hidden/x.py": "a = 1\n", "LICENSE": "free\n", "money.py": "a = 1\n"})
    git("add", "-A")
    git("commit", "-qm", "base")
    base = git("rev-parse", "HEAD")
    orders = tmp / "w610_forbidden_orders"
    orders.mkdir()

    def order(scope, forbidden, name="WO-001-a.md"):
        text = re.sub(r"(SCOPE:\n)(- .*\n)+", lambda m: m[1] + "".join(f"- {s}\n" for s in scope), ORDER.format(base=base), count=1)
        return _write_text(orders / name, re.sub(r"(FORBIDDEN:\n)(- .*\n)+", lambda m: m[1] + "".join(f"- {i}\n" for i in forbidden), text))
    look = lambda scope, *forbidden: run("gate_check.py", "--order", order(scope, forbidden), cwd=root)  # noqa: E731
    held = lambda: run("scope_check.py", "--order", orders / "WO-001-a.md", "--repo", root)  # noqa: E731
    for name, scope in {"a glob": ["src/**"], "a folder": ["src/"], "a folder without a slash": ["src"], "one folder among files": ["money.py", "src/*.py"]}.items():
        code, out = look(scope, "docs/**", "別人正在寫的部分")
        check(f"610 a1 SCOPE has {name}: stopped", code == 1 and "FORBIDDEN: vague entry: 別人正在寫的部分" in out, out[-600:])
    code, out = look(["src/**"], "docs/**", "the important part", "別人正在寫的部分")
    check("610 a1 all at once, both forms to copy, and what is there", code == 1 and "vague entry: the important part、別人正在寫的部分（" in out and "`- ACTION: the important part`" in out
          and "`- OUTSIDE_SCOPE`" in out and "SCOPE 底下有：src/menu/、src/pay/。" in out and ".hidden" not in out, out[-900:])
    for name, forbidden in {"the path": ["docs/**", "src/pay/**"], "what is not done": ["ACTION: 不推送", "ACTION：no new packages", "`ACTION: x`"], "everything else": ["OUTSIDE_SCOPE"], "nothing": ["NONE"]}.items():
        code, out = look(["src/**"], *forbidden)
        check(f"610 a1 {name}: fine", code == 0 and "指不出" not in out and "NOT_CHECKED FORBIDDEN" not in out, out[-600:])
    code, out = look(["src/**"], "docs/**", "ACTION:")
    check("610 a1 ACTION without what", code == 1 and "ACTION: 後面是空的" in out, out[-600:])
    code, out = look(["src/**"], "ACTION: <填這裡>")
    check("610 a1 ACTION left to fill in", code == 1 and "placeholder left" in out, out[-600:])
    code, out = look(["ACTION: 不推送"], "NONE")
    check("610 a1 ACTION is no SCOPE", code == 1 and "SCOPE: vague entry" in out, out[-600:])
    f502_write(root, {"src/pay/charge.py": "a = 2\n"})
    for name, forbidden, want in (("words protect nothing", ["docs/**", "付款那一段"], 0), ("the path does", ["docs/**", "src/pay/**"], 1), ("the fixed forms hold no path", ["ACTION: 不推送", "OUTSIDE_SCOPE"], 0)):
        order(["src/**"], forbidden)
        code, out = held()
        check(f"610 a1 a change below SCOPE: {name}", code == want, out[-600:])
    f502_write(root, {"src/pay/charge.py": "a = 1\n", "money.py": "a = 2\n"})
    for scope in (["src/menu/list.py"], ["src/menu/list.py", "LICENSE"]):
        code, out = look(scope, "docs/**", "其他相關檔案")
        check(f"610 a1 SCOPE is {len(scope)} single files: said, not stopped", code == 0 and "FORBIDDEN: 其他相關檔案: 指不出是哪個檔" in out, out[-600:])
        code, out = held()
        check(f"610 a1 SCOPE is {len(scope)} single files: another file is outside", code == 1 and "OUTSIDE   money.py" in out, out[-600:])
    text = order(["src/menu/list.py"], ["docs/**", "其他相關檔案"]).read_text(encoding="utf-8")
    _write_text(orders / "WO-001-a.md", text.replace("BASE_REF ", "WORKTREE       = 共用 checkout\nBASE_REF ", 1))
    code, out = held()
    check("610 a1 a shared checkout: another file that changed is not checked", code == 0 and "OTHER     money.py" in out, out[-600:])
    code, out = run("gate_check.py", "--order", orders / "WO-001-a.md", cwd=root)
    check("610 a1 a shared checkout: so it stops there too", code == 1 and "FORBIDDEN: vague entry: 其他相關檔案" in out, out[-600:])
    shared = (orders / "WO-001-a.md").read_text(encoding="utf-8")
    gate = load_tool_240("gate_check")
    old, notes = order(["src/**"], ["docs/**", "其他相關檔案"]).read_text(encoding="utf-8"), []
    check("610 a1 sent under older rules and not changed: said, not stopped", not any("vague" in p for p in gate.check_order(old, notes, [root], True)) and any("vague entry: 其他相關檔案" in n for n in notes), str(notes))
    stops = lambda m, scope, *forbidden: any("vague" in p for p in m.check_order(order(scope, forbidden).read_text(encoding="utf-8"), [], [root]))  # noqa: E731
    for tag, edit, seen in (("folder", ("if vague and (folders or ", "if vague and ("), lambda m: not stops(m, ["src/**"], "docs/**", "其他相關檔案")),
                            ("single files", ("if vague and (folders or ", "if vague and (True or "), lambda m: stops(m, ["src/menu/list.py"], "docs/**", "其他相關檔案")),
                            ("a shared checkout", (' or sibling_tool("scope_check").shared_mode(text, False)):', "):"), lambda m: not any("vague" in p for p in m.check_order(shared, [], [root]))),
                            ("fixed forms", ('if sibling_tool("scope_check").names_files(item)]', "]"), lambda m: stops(m, ["src/**"], "docs/**", "ACTION: 不推送"))):
        bad = mutant(TOOLS / "gate_check.py", [edit], f"w610_forbid_{len(tag)}")
        if bad is not None:
            killed(f"610 a1 FORBIDDEN, {tag}", seen(bad))


def test_610_words_what_a_row_is_checked_by(tmp):
    """A1: an AUTO row can be told passed or not by somebody else: how it is checked (or CHECKS) holds a command or a file, and what is expected something to
    compare with. Each cell stands by itself, in any language; which words are vague is not guessed. A row a person looks at is never stopped for its words."""
    root = tmp / "w610_rows"
    root.mkdir()
    head = "| ID | 類型 | 要求 | 驗證方法 | 預期 |\n|---|---|---|---|---|\n"
    made = ORDER.format(base="abc123")
    made = made[:made.index("| ID |")] + "{}\n" + made[made.index("- DELIVERABLES"):]

    def look(*rows, extra="", kind="AUTO"):
        body = head + "".join(f"| AC-{n} | {kind} | " + " | ".join(cells) + " |\n" for n, cells in enumerate(rows, 1))
        return run("gate_check.py", "--order", _write_text(root / "WO-001-a.md", made.replace("{}", body) + extra), cwd=root)

    checks = '\nCHECKS:\n- AC-1: ["python", "-m", "unittest"]\n'
    for name, cells in {"the words on the button": ("最後一項的文字改成「其他等等」", "開 `app.html` 看選單", "看到「其他等等」"), "in Japanese": ("最後の項目を『その他など』にする", "app.html を開く", "『その他など』が見える"),
                        "a number": ("適當的留白", "量 shots/home.png 左右", "左右各 24 px"), "a command as it is typed": ("全套仍全綠", "python -m unittest", "exit 0"),
                        "a state is the exit code of a command": ("全套仍全綠", "python -m unittest", "PASS"), "a program": ("the table is right", "run tools/table.py", "OK")}.items():
        code, out = look(cells)
        check(f"610 a1 row, {name}: fine", code == 0, out[-600:])
    good = ("空白檔 a.csv 不會當掉", "`python -m unittest tests.test_a`", "exit 0")
    for words in ("適當處理輸入", "順一順", "handle errors properly", "うまく動く", "合理/清楚"):
        code, out = look((good[0], words, good[2]))
        check(f"610 a1 row, how: {words}: which cell, and what to write", code == 1 and "AC-1: 判不出過不過：「怎麼驗」" in out and "「預期」" not in out and "看 `a.csv`" in out and "REVIEW" in out, out[-600:])
        code, out = look((good[0], good[1], words))
        check(f"610 a1 row, expected: {words}: the file in another cell does not help", code == 1 and "AC-1: 判不出過不過：「預期」" in out and "`exit 0`" in out and "「怎麼驗」" not in out, out[-600:])
        check(f"610 a1 row, {words}: a command in CHECKS settles it, whatever the cells say", look((words, words, words), extra=checks)[0] == 0)
        check(f"610 a1 row, a person looks: {words}", look((words, words, words), kind="REVIEW")[0] == 0 == look((words, words, words), kind="PO")[0])
    code, out = look(good, ("26 張帳單", "跑CHECKS AC-1", "全過"), ("26 張帳單", "和 CHECKS AC-9 一起跑", "全過"), extra=checks)
    check("610 a1 row, the command of another row it names settles it, when it is there", code == 1 and "AC-2: 判不出" not in out and "AC-3: 判不出過不過" in out, out[-600:])
    code, out = look((good[0], "看 a.csv", "PASS"))
    check("610 a1 row, a state with no command says nothing", code == 1 and "「預期」" in out, out[-600:])
    code, out = look(("x", "看一下", "很好"), good, ("y", "看一下", "很好"), ("z", "看一下", "3 筆"))
    check("610 a1 row, every row that lacks something at once, with a line to copy", [out.count(f"AC-{n}: 判不出過不過") for n in (1, 2, 3, 4)] == [1, 0, 1, 1] and '- AC-3: ["python"' in out, out[-900:])
    code, out = look((good[0], good[1], "見 AC-2"))
    check("610 a1 row, the number of a row is nothing to compare with", code == 1 and "「預期」" in out, out[-600:])
    for cell in ("TBD", "todo"):
        code, out = look((good[0], good[1], cell))
        check(f"610 a1 row, only {cell}: not written yet", code == 1 and f"AC-1 expected: not written yet: {cell}" in out, out[-600:])
    plain = "| AC-1 | {} | {} | {} | | | |"  # an older form, with no types: the three cells together, unless it is written for these rules
    code_of = lambda extra, *cells: run("gate_check.py", "--order", w610_order(root, ac=plain.format(*cells), extra=extra), cwd=root)  # noqa: E731
    check("610 a1 row, no types", [code_of("", "順一順", "看一下", "順了")[0], code_of("", "順一順", "看一下", "3 筆")[0]] == [1, 0])
    code, out = code_of("\nDW_RULES = 6.1.0\n", "順一順", "看一下", "3 筆")
    check("610 a1 row, no types in an order for these rules is AUTO", "「怎麼驗」" in out, out[-600:])
    vague = made.replace("{}", head + f"| AC-1 | AUTO | {good[0]} | 適當處理輸入 | 適當處理輸入 |\n")
    for name, old, instead, gone in (("how", "if how.strip() and not WAY.search(how):", "if False:", "「怎麼驗」"), ("expected", 'if wanted.strip() and not SEEN.search(', 'if False and not SEEN.search(', "「預期」")):
        without = mutant(TOOLS / "gate_check.py", [(old, instead)], f"w610_{name}")
        if without is not None:
            killed(f"610 a1 row, {name}", gone not in "".join(without.check_order(vague, [])))
    without = mutant(TOOLS / "gate_check.py", [("    if ac in checks or any(", "    if any(")], "w610_checks")
    if without is not None:
        killed("610 a1 row, CHECKS", any("判不出" in p for p in without.check_order(vague + checks, [])) and not any("判不出" in p for p in load_tool_240("gate_check").check_order(vague + checks, [])))


def test_610_words_an_order_already_sent(tmp):
    """A1: an order approved under older rules and not changed since goes on: the three real orders of 6.0.0, in work and handed in. The one of them these rules
    stop when it is new stands in orders_sent/; those in orders/ pass as they are, or the next version has nothing to break (KI-642)."""
    gate = load_tool_240("gate_check")
    regress, now = load_tool_240("regress_all"), {}
    regress.broken_orders = lambda text: [("as it is", text)]
    for side in ("old", "dw"):
        shutil.copytree(TOOLS, tmp / "w642" / side / "tools", ignore=lambda folder, names: [n for n in names if (pathlib.Path(folder) / n).is_dir() or n == "selftest.py"])
    for what, more in (("those of orders/", []), ("the old form too", [TOOLS / "samples/orders_sent/review.md"])):
        shutil.rmtree(tmp / "w642/orders", ignore_errors=True)
        tree = {regress.ORDERS + ("old_" * (file in more) + file.name): file.read_bytes() for file in [*(TOOLS / "samples/orders").glob("*.md"), *more]}
        try:
            now[what] = regress.order_examples(tmp / "w642", tree, "this version", [])[:4]
        except ValueError as error:
            now[what] = str(error)
    check("610 sent: every order regress_all.py breaks for the next version passes in this one", now["those of orders/"] == (1, 1, 5, 0), now)  # one lacks what the strict settings ask for
    check("610 sent: one that does not is named, with the reason", "plain old_review: as it is (" in now["the old form too"] and "判不出" in now["the old form too"], now)
    for file in sorted([*(TOOLS / "samples/orders").glob("*.md"), *(TOOLS / "samples/orders_sent").glob("*.md")], key=lambda p: (p.name, p.parent.name)):
        if file.name == "review.md" and file.parent.name == "orders":
            continue  # as it is written for these rules
        home = tmp / f"w610_{file.stem}"
        old = file.read_text(encoding="utf-8-sig").replace("\r\n", "\n")
        f502_write(home, {f"orders/{file.name}": old, "DIRECTOR_LOG.md": "# log\n"})
        path = home / "orders" / file.name
        rows = lambda: [p for p in gate.check_order(old, [], [home], gate.was_sent(path, old, path.read_bytes())) if "判不出" in p]  # noqa: E731
        want = {"build": [], "review": ["AC-2", "AC-3", "AC-4", "AC-6"], "tests": []}[file.stem]
        check(f"610 sent: {file.stem} not sent yet: the rows nobody can judge", [p.split(":")[0] for p in rows()] == want, rows())
        name = gate.order_key(gate.order_identity(old, path)[0])
        _write_text(home / "DIRECTOR_LOG.md", f"2026-12-20 10:00 +08:00 | DISPATCH {name} rev=1 sha={gate.order_hash(path.read_bytes())} | ACK_BY=2026-12-21T10:00+08:00\n")
        code, said = run("gate_check.py", "--order", path, cwd=home)
        check(f"610 sent: {file.stem}, approved under 6.0.0, goes on", code == 0 and "不重驗" in said, said[-900:])
        lines = "\n".join(f"| {ac} | exit 0 | e.json | {'PASS' if row['type'] == 'AUTO' else 'READY_FOR_REVIEW'} |" for ac, row in gate.ac_table(old).items())
        report = _write_text(home / "report.md", match_report(lines.splitlines(), "PASS", gate.order_hash(path.read_bytes())).replace("WO-001", name))
        code, said = run("gate_check.py", "--match", report, path, "--dispatch-log", home / "DIRECTOR_LOG.md", cwd=home)
        check(f"610 sent: {file.stem} is handed in", not re.search("判不出|vague", said) and (code == 0 or gate.RUNTIME.order_level(old)[0] == "Strict"), said[-900:])  # a Strict one needs a commit and its evidence too
        old = old.replace("| AC-1 |", "| AC-1  |", 1)
        _write_text(path, old)
        check(f"610 sent: {file.stem} changed after it went out: looked at again", [p.split(":")[0] for p in rows()] == want, rows())
    wrong = mutant(TOOLS / "gate_check.py", [("            return sent[-1] == order_hash(data)", "            return False")], "w610_sent")
    if wrong is not None:
        _write_text(home / "DIRECTOR_LOG.md", f"2026-12-20 10:00 +08:00 | DISPATCH {name} rev=1 sha={gate.order_hash(path.read_bytes())} | ACK_BY=2026-12-21T10:00+08:00\n")
        killed("610 sent", gate.was_sent(path, old, path.read_bytes()) and not wrong.was_sent(path, old, path.read_bytes()))


W610_CARD = """# Card
- PROJECT（名前）：倉庫アプリ
- MODE：一般
- STATUS（状態）：LOCKED
- REVISION（版）：1
- CONFIRMED_AT（確認時刻）：2026-01-02 10:00
- CONFIRMED_WORDS（確認の言葉）：これでお願いします
- ONE_LINE（ひとこと）：倉庫の人が在庫を数えるための画面

| ID | CLASS | 内容 | できたと言える条件 |
|---|---|---|---|
| B-1 | FOR_WHOM だれ | 倉庫の担当者 | 朝の棚卸しで使える |
| B-2 | MUST_HAVE 必須 | 数を入れるボタン | 押すと数が増える |
| B-3 | MUST_NOT だめ | 広告 | どこにも出ない |

## LIMITS 制限

- 無料

## OPEN_ITEMS 未決

- SETTLED: 色は青
- DEFERRED: 使用者 “あとで決める”

## PRIOR_ART 既存の調査

- 三つ見て、一つ目を使う
"""
W610_KEYS = {"PROJECT（名前）": "專案", "MODE": "模式", "STATUS（状態）": "狀態", "REVISION（版）": "版次", "CONFIRMED_AT（確認時刻）": "使用者確認時間", "CONFIRMED_WORDS（確認の言葉）": "使用者確認原話",
             "ONE_LINE（ひとこと）": "一句話", "| ID | CLASS |": "| 編號 | 類別 |", "FOR_WHOM だれ": "給誰", "MUST_HAVE 必須": "一定要有", "MUST_NOT だめ": "絕對不要", "LIMITS 制限": "限制",
             "OPEN_ITEMS 未決": "未決事項", "SETTLED": "已解決", "DEFERRED": "暫緩", "PRIOR_ART 既存の調査": "現成方案調查"}


def test_610_words_a_card_in_another_language(tmp):
    """Section 5: the card of a user who does not read Chinese has the fixed keys and his own names beside them: the same answers as the Chinese card, and
    the same rows are the user's to take away. What is not filled in still stops."""
    spec, gate = load_tool_240("spec_gate"), load_tool_240("gate_check")
    chinese = W610_CARD
    for key, name in W610_KEYS.items():
        chinese = chinese.replace(key, name)
    check("610 card: whole in Chinese and in Japanese", spec.content_problems(chinese) == [] == spec.content_problems(W610_CARD), spec.content_problems(W610_CARD))
    strip = lambda text: [kind for kind, _ in spec.kept_rows(text).values()]  # noqa: E731
    check("610 card: the rows only he takes away", strip(chinese) == strip(W610_CARD) == ["一定要有", "絕對不要"], spec.kept_rows(W610_CARD))
    check("610 card: what an order pins", all(gate.brief_is_locked(t) and gate.brief_revision(t) == 1 and set(gate.brief_table(t)[0]) == {"B-1", "B-2", "B-3"} for t in (chinese, W610_CARD)))
    for name, key, code in (("the state", "- STATUS（状態）：LOCKED\n", "NOT_LOCKED"), ("his words", "- CONFIRMED_WORDS（確認の言葉）：これでお願いします\n", "NO_CONFIRM_WORDS"),
                            ("the limits", "## LIMITS 制限\n", "INCOMPLETE_SPEC"), ("for whom", "| B-1 | FOR_WHOM だれ | 倉庫の担当者 | 朝の棚卸しで使える |\n", "INCOMPLETE_SPEC"),
                            ("what others made", "- 三つ見て、一つ目を使う\n", "NO_PRIOR_ART"), ("how it was put off", " “あとで決める”", "OPEN_ITEMS")):
        found = [c for c, _ in spec.content_problems(W610_CARD.replace(key, "\n" if key.startswith(" ") else ""))]
        check(f"610 card: without {name}", code in found, found)
    wrong = mutant(TOOLS / "spec_gate.py", [('COMMON.own_names(text, "brief"), flags', "text, flags")], "w610_card")
    if wrong is not None:
        killed("610 card", wrong.content_problems(W610_CARD) != [])


def test_610_words_a_verdict_in_another_language(tmp):
    """Section 5: the parts of a verdict by their fixed keys; one missing, or a next step that is none of DW's, still stops."""
    gate = load_tool_240("gate_check")
    chinese = VERDICT.format(verdict="PASS", step="ACCEPT_AND_CLOSE")
    english = re.sub(r"(?m)^.*工程.*$", "ENGINEERING PASS / PRODUCT PASS / USER_ACCEPTANCE pending", chinese).replace("下一步", "NEXT_STEP（つぎ）")
    check("610 verdict: both languages", gate.check_verdict(chinese, []) == [] == gate.check_verdict(english, []) and "工程" not in english, gate.check_verdict(english, []))
    for name, old, new in (("one part missing", "USER_ACCEPTANCE pending", "the owner has not looked"), ("no such step", "ACCEPT_AND_CLOSE", "send it"), ("no step", "NEXT_STEP（つぎ）", "Next")):
        found = gate.check_verdict(english.replace(old, new), [])
        check(f"610 verdict: {name}", len(found) == 1, found)
    check("610 verdict: the program that counts them reads both", load_tool_240("metrics_report").next_step(english) == "ACCEPT_AND_CLOSE" == load_tool_240("metrics_report").next_step(chinese))


def test_610_words_handing_in_in_another_language(tmp):
    """A3, A12 and section 5: the three parts by name or key; the last cell of a decision holds the sentence that undoes it, whatever the words. A part, a
    sentence or a decision that is missing stops, and so does a date with no source: none beside it, and not a day he or a decision names."""
    ledger = load_tool_240("request_ledger")
    say = lambda undo, one="## 頼まれたこと <!-- ASKED -->": (  # noqa: E731
        f"<!-- dw: po-message -->\n{one}\nできました。\n## こちらで決めたこと <!-- DECIDED_FOR_YOU -->\n| 決めたこと | 理由 | 戻すとき |\n|---|---|---|\n| 見出しを青に | 「見にくい」と言われた | {undo} |\n"
        "## 残っていること <!-- STILL_OPEN -->\nなし。\n")
    fine = {"zh": "不喜歡就說「還原標題」", "zh as before": "「標題改回去」", "en": 'say "undo the title"', "ja": "『元に戻して』と言う", "es": "di «deshacer»"}
    check("610 a3 the sentence is there, in any language", (bad := {k: ledger.handover_problems(say(v)) for k, v in fine.items() if ledger.handover_problems(say(v))}) == {}, bad)
    for name, undo in {"nothing": "", "it cannot be said": "不能改回", "no sentence": "hard to say", "not filled in": "？"}.items():
        check(f"610 a3 no sentence: {name}", any("PO_HANDOVER" in p for p in ledger.handover_problems(say(undo))), ledger.handover_problems(say(undo)))
    found = ledger.handover_problems(say("「戻して」", "## はじめに"))
    check("610 a3 a part is missing: which, and its key", len(found) == 1 and "ASKED" in found[0], found)
    soon, later = (datetime.date.today() + datetime.timedelta(days=n) for n in (40, 41))
    home = tmp / "w610_dates"
    f502_write(home, {"REQUESTS.md": f"| 編號 | 要求 | 在成品裡怎麼看到 | 狀態 | 證據 | 負責人 | 期限 |\n|---|---|---|---|---|---|---|\n| RQ-1 | {soon.month}/{soon.day} 要展示 | 頁面 | 未生效 | | 甲 | {later} |\n",
                      "DECISION_REGISTER.md": f"| ID | 日期時間 | 決定 |\n|---|---|---|\n| DD-7 | 2026-01-02 | {soon + datetime.timedelta(days=2)} 前交 |\n"})
    dated = lambda words: [p for p in ledger.handover_problems(say("「戻して」") + words + "\n", home) if "DATE_NO_SOURCE" in p]  # noqa: E731
    check("610 a12 a date with a source, by facts", [w for w in (f"DD-7 で決めた {later}", f"{soon} に見せる", f"{soon + datetime.timedelta(days=2)} に渡す", f"{later}（來源：公告）") if dated(w)] == [])
    check("610 a12 a date nobody named, or only the ledger's own deadline: stops", all(len(dated(w)) == 1 for w in (f"{later} に終わる", f"done by {later}")), dated(f"{later} に終わる"))
    message = _write_text(home / "message.md", say("「戻して」") + f"{soon} に見せる\n")
    check("610 a12 the command looks in the records beside the message", run("gate_check.py", "--po-message", message)[0] == 0 and run("gate_check.py", "--po-message", _write_text(home / "m2.md", say("「戻して」") + f"{later} に\n"))[0] == 1)
    times = load_tool_240("check_future_time")
    far = datetime.datetime.fromisoformat("2026-06-01T00:00:00+08:00")
    check("610 a12 the same day of another year is another day", times.unsourced("2027-08-01 完成", far, "2026-08-01 前") != [] and times.unsourced("2027-08-01 完成", far, "8/1 前") == [] == times.unsourced("2026-08-01 完成", far, "2026-08-01 前"))
    for user, mark in (("ja", True), ("zh-TW", False)):
        root = tmp / f"w610_hand_{user}"
        f502_write(root, {"DIRECTOR/REQUESTS.md": "# r\n", "DIRECTOR/DECISION_REGISTER.md": "# d\n", "DIRECTOR/director_work.json": json.dumps({"language": {"user": user}})})
        draft = ledger.handover(root / "DIRECTOR")
        check(f"610 a3 the draft for {user}", all((f"<!-- {key} -->" in draft) == mark for key in ledger.HEADINGS), draft)
    wrong = mutant(TOOLS / "request_ledger.py", [("for r in rows if not IN_QUOTES.search(", "for r in rows if None is re.search(r\"\", ")], "w610_undo")
    if wrong is not None:
        killed("610 a3", wrong.handover_problems(say("")) == [])


def test_610_words_who_reviews_the_coordinator(tmp):
    """A10: the coordinator is the name an order says ISSUED_BY, a name of the settings or DW's role name, whole; a name that only holds one is somebody
    else, and a coordinator by any other title is found by the order."""
    gate = load_tool_240("gate_check")
    base = tmp / "w610_who"
    (base / "orders").mkdir(parents=True)
    _write_text(base / "orders" / "WO-1.md", "ISSUED_BY = 專案主持人（甲） 2026-01-02 10:00\n")
    names = gate.coordinator_aliases(base, None, [])
    said = {who: gate.same_name(who, names) for who in ("總監", "總監（Claude B）", "總監 B", "Director", "專案主持人", "session「專案主持人」", "PO 請的外部審查員（不歸總監管）", "Art Director Chen (client side)",
                                                        "PM Lin", "副總監助理")}
    check("610 a10 who is the coordinator", [w for w, yes in said.items() if yes] == ["總監", "總監（Claude B）", "總監 B", "Director", "專案主持人", "session「專案主持人」"], said)
    _write_text(base / "orders" / "WO-1.md", "PRIMARY_WORKER = x\n")
    notes = []
    gate.coordinator_review_problems(base, notes)
    check("610 a10 nobody says who it is: not looked at, in so many words", any("NOT_CHECKED COORDINATOR names" in n for n in notes), notes)


def test_610_words_a_name_that_holds_the_coordinators(tmp):
    """KI-515: a name that only holds the coordinator's (Claude 總監, Director Opus) was taken for somebody else, so the coordinator could sign for his own
    work under it; 6.0.1 stopped that. It counts as the coordinator until the Director kept one line that it is another person (Art Director Chen)."""
    base = tmp / "w610_holds"
    f502_write(base, {"orders/WO-001-a.md": "PRIMARY_WORKER = 總監\nDW_RULES = 6.0.0\n", "evidence/DELIVERY.json": json.dumps({"order": "WO-001", "candidate": "a" * 40, "verdict": "V.md"})})

    def look(module, reviewer, managed="PO"):
        _write_text(base / "V.md", f"# GATE VERDICT\nREVIEWER: {reviewer}\nMANAGED_BY: {managed}\n")
        notes = []
        return module.coordinator_review_problems(base, notes), " ".join(notes)
    gate = load_tool_240("gate_check")
    signs = {who: bool(look(gate, who)[0]) for who in ("總監", "Claude 總監", "總監本人", "Director Opus", "小王", "PO")}
    check("610 a10 his own name with something beside it signs nothing", list(signs.values()) == [True] * 4 + [False] * 2, signs)
    check("610 a10 nor does one who answers to him", bool(look(gate, "小王", "Claude 總監")[0]) and not look(gate, "小王", "PO")[0])
    found, notes = look(gate, "Art Director Chen")
    line = re.search(r"judged (J-\w+) 同意", notes)
    check("610 a10 another person with such a title: stopped once, with the line that says so", bool(found) and line is not None, notes)
    run("consent.py", "judged", line[1] if line else "J-0", "同意", "--cwd", base, "--note", "客戶的美術總監，不是我")
    check("610 a10 kept: goes, and the reason is printed", not look(gate, "Art Director Chen")[0] and "客戶的美術總監" in look(gate, "Art Director Chen")[1] and bool(look(gate, "Claude 總監")[0]), look(gate, "Art Director Chen"))
    broken = mutant(TOOLS / "gate_check.py", [("            read[name] = named_as(name, coordinators)\n", "            read[name] = False\n")], "w610_holds")
    if broken is not None:
        killed("610 a10 a name that holds his", not look(broken, "Claude 總監")[0])


def test_610_words_times_units_and_reviews(tmp):
    """A12, B4, B13: which time is a record is seen from its place; a unit is asked for in a performance row only; a review that ran is seen from its fields."""
    times, now = load_tool_240("check_future_time"), datetime.datetime.fromisoformat("2026-12-12T15:45:00+08:00")
    is_record = lambda line: bool(times.future_stamps(line, now, tz=now.tzinfo, fields=True))  # noqa: E731
    stop = ("UPDATED: 2027-01-25 10:00 下次再補細節", "UPDATED: 2027-01-25 10:00 次は試験", "ts: 2027-01-25 10:00 until tests", "2027-01-25 10:00 | DISPATCH WO-3", "RAN: 2027-01-25 10:00")
    go = ("- 2027-01-25 10:00 店慶活動", "- 2027-01-25 10:00 記念イベント", "| 2027-01-25 10:00 | open day |", "UPDATED: 2027-01-25 10:00（未來）", "UPDATED: 2026-12-12 15:40")
    check("610 a12 a record later than now, whatever words follow", [x for x in stop if not is_record(x)] == [] and [x for x in go if is_record(x)] == [], [x for x in stop + go if is_record(x)])
    path = _write_text(tmp / "w610_days.md", "\n".join(go[:3]) + "\n")
    code, out = run("check_future_time.py", "scan", path, "--now", now.isoformat(), "--tz", "+08:00")
    check("610 a12 a line that begins with a later time stops as well", code == 1 and out.count("WARN FUTURE_TIMESTAMP") == 3 and "future=3 fields=0" in out, out)
    code, out = run("check_future_time.py", "scan", _write_text(path, "\n".join(x + "（未來）" for x in go[:3]) + "\n"), "--now", now.isoformat(), "--tz", "+08:00")
    check("610 a12 the mark lets it go in any language", code == 0 and "future=0" in out, out)
    gate, notes = load_tool_240("gate_check"), []
    gate.review_flow_problems("report", "RESULT: PASS\n這份說明介紹盲審制度，也講 review pack 怎麼包。\n", None, notes)
    check("610 b13 a text about reviews", notes == [], notes)
    gate.review_flow_problems("report", "RESULT: PASS\nBLIND_AUDIT: PASS calls=20 outside=0\n", None, notes)
    check("610 b13 a review that ran and names no pack", any("WARN REVIEW_PACK" in n for n in notes), notes)


def test_610_words_rows_and_reasons_of_a_plan(tmp):
    """A4, A5: a row of the plan is seen from its cells: both empty, or one that is a state and nothing else, stops; a sentence that holds such a word goes. A
    reason is there or not, in any words; what it says is printed for the Director. A foundation entry takes the user's words when the field says 是 too."""
    rows, plan = load_tool_240("plan_rows_check"), load_tool_240("plan_check")
    plain, both = "| # | 事 | 狀態 |\n|---|---|---|\n", "| 事 | 負責 | 叫醒 |\n|---|---|---|\n"
    go = (plain + "| 1 | 選色 | 等 PO 挑喜歡的配色 |\n", plain + "| 1 | 倉庫頁 | 修正「沒人追」以外的狀態不明 icon |\n", plain + "| 1 | 色 | お客様が好きな色を選ぶのを待つ |\n", both + "| 匯出 | 甲 | 12-30 |\n")
    check("610 a4 a word inside a sentence", [t for t in go if rows.problems(t, "p")] == [], [rows.problems(t, "p") for t in go])
    stop = {plain + "| 1 | 守門漏洞 | 沒人追 |\n": "PLAN_ORPHAN_ROW", plain + "| 1 | 守門漏洞 | **❓** |\n": "PLAN_ORPHAN_ROW", plain + "| 1 | 跑一次測試 | 等 PO |\n": "PLAN_WAIT_OWNER_NO_REASON",
            both + "| 匯出功能，先擱著 | | |\n": "PLAN_ROW_NOBODY", both + "| 書き出し、保留 | — | — |\n": "PLAN_ROW_NOBODY", both + "| nobody has it | | |\n": "PLAN_ROW_NOBODY"}
    check("610 a4 a row with nowhere to go, in any language", all(code in " ".join(rows.problems(t, "p")) for t, code in stop.items()), [rows.problems(t, "p") for t in stop])

    def look(cell, foundation=()):
        problems, notes = [], []
        plan.check_ar([dict(id="WO-1", line=1, ar=cell, has_ar=True)], None, plan.DECISION, problems, notes, set(foundation))
        return " ".join(p.split()[0] for p in problems), " ".join(notes)
    for cell in ("取代 AR-3，舊做法太慢了；違反：否", "取代 AR-3：太慢；違反：否", "supersedes AR-3, too slow; violates: no", "跟 AR-3 不一致；違反：否", "一致 AR-3，只多一個欄位"):
        problems, notes = look(cell)
        check(f"610 a5 goes, and what it adds is shown: {cell}", problems == "" and "READ PLAN_AR WO-1" in notes and cell[:6] in notes, (problems, notes))
    for cell in ("符合 AR-3；違反：否", "AR-3 と同じ；違反：否", "符合 AR-3", "AR-3 をやめる；違反：是 → DD-5"):
        check(f"610 a5 neither form: held until the Director has read it: {cell}", look(cell)[0] == "PLAN_AR_READ", look(cell))
    check("610 a5 the plain form is not repeated", "READ" not in look("一致 AR-3、AR-4；違反：否")[1])
    for cell, code in (("AR-3", "PLAN_AR_NO_STANCE"), ("AR-3；違反：否", "PLAN_AR_NO_STANCE"), ("AR-3；違反：是 → DD-5", "PLAN_AR_NO_STANCE"), ("取代 AR-3；違反：否", "PLAN_SUPERSEDE_NO_REASON"), ("取代 AR-3 和 AR-4（部分）；違反：否", "PLAN_SUPERSEDE_NO_REASON"),
                       ("supersedes AR-3; violates: no", "PLAN_SUPERSEDE_NO_REASON"), ("取代 AR-3，太慢；違反：是", "PLAN_VIOLATION_NO_RULING"), ("", "PLAN_NO_AR")):
        check(f"610 a5 stops: {cell or 'nothing'}", look(cell)[0] == code, look(cell))
    check("610 a5 a foundation entry, whatever word replaces it", "PLAN_FOUNDATION_NO_WORDS" in look("AR-3 をやめる、遅い；違反：是 → DD-5", ["AR-3"])[0]
          and look("取代 AR-3、使用者：「不要了」；違反：是 → DD-5", ["AR-3"])[0] == "")
    wrong = mutant(TOOLS / "plan_check.py", [(' or violation(cell)[0] == "yes" else set()', " else set()")], "w610_plan")
    if wrong is not None:
        plan = wrong
        killed("610 a5 foundation", "FOUNDATION" not in look("AR-3 をやめる、遅い；違反：是 → DD-5", ["AR-3"])[0])
    wrong = mutant(TOOLS / "plan_check.py", [("elif own_words(cell) and not FORM.search(cell):", "elif False:")], "w610_plan_read")
    if wrong is not None:
        plan = wrong
        killed("610 a5 read", look("符合 AR-3；違反：否")[0] == "")


def test_610_words_examples_are_run(tmp):
    """A8: an order that changes a file of blocking rules has its section of examples (FB_MISSING); at the hand-in the must-pass examples of every rule are
    run with the changed copy too, and one that is missing or stopped fails. The release runs the same check: the whole self-test holds it and a part of it is refused."""
    root = tmp / "w610_fb"
    folders = {"zh": "## 不誤擋\n", "ja": "## 止めてはいけない例\n- 目的：秘密を読ませない\n", "none": ""}
    f502_write(root, {f"{k}.md": f"LANG = {k}\nTRACES_TO = NONE\nSCOPE:\n- tools/guard_rules.json\n{v}1. `git status`\n" for k, v in folders.items()})
    for name in folders:
        code, out = run("dispatch_check.py", "--order", root / f"{name}.md", "--strict")
        check(f"610 a8 {name}: not the whole section: it waits", code == 1 and "FAIL FB_MISSING" in out, out[-600:])
    dw = load_tool_240("dw")
    rows = lambda order: [(what, tool, isinstance(args, dw.Skip)) for what, tool, args in dw.false_block(str(order), TOOLS.parent)]  # noqa: E731
    check("610 a8 the hand-in runs the examples of the changed copy", rows(root / "ja.md")[0] == ("每條規則一定要放行的例子", None, False) and rows(root / "zh.md")[1][2] is False, rows(root / "ja.md"))
    _write_text(root / "docs.md", "SCOPE:\n- docs/a.md\n")
    check("610 a8 an order that changes no rule runs nothing", [r[2] for r in rows(root / "docs.md")] == [True])
    rules = json.loads((TOOLS / "guard_rules.json").read_text(encoding="utf-8"))
    for name, change, says in (("one example only", {"example_allow": [{"tool_name": "Bash", "tool_input": {"command": "git status"}}]}, "1 example_allow"),
                               ("an example is stopped", {"example_allow": [{"tool_name": "Bash", "tool_input": {"command": "rm -rf build"}}] * 3}, "is stopped by")):
        broken = json.loads(json.dumps(rules))
        next(r for r in broken["rules"] if r["id"] == "G01").update(change)
        path = _write_text(root / "rules.json", json.dumps(broken, ensure_ascii=False))
        code, out = run("rules_purpose_check.py", "check", "--rules", path)
        check(f"610 a8 {name}: the hand-in and the release stop", code == 1 and says in out, out[-400:])
    release = load_tool_240("release")
    kind = next(c for c in vars(release).values() if isinstance(c, type) and hasattr(c, "cloud_selftest"))
    try:
        said = kind.selftest(types.SimpleNamespace(config={"selftest": "python tools/selftest.py --only test_b1_old_and_new"}))
    except release.Stop as error:
        said = str(error)
    check("610 a8 a part of the self-test releases nothing", "only a part" in str(said), said)
    wrong = mutant(TOOLS / "dw.py", [('str(tool), "check"]', 'str(tool), "--help"]')], "w610_dw")
    if wrong is not None:
        killed("610 a8 the hand-in runs something else", "check" not in wrong.false_block(str(root / "ja.md"), TOOLS.parent)[0][2])


def test_610_words_reports_go_by_exit_codes(tmp):
    """A13, B12: only exit=n is a claim about the result; a run that failed and is not said to have failed stops under RESULT: PASS whatever the line says, and is
    listed otherwise. Whether an order asks for tests is seen from its lists and AUTO rows."""
    report = load_tool_240("report_vs_audit")
    lines = {"none passed": "- `pytest -q`：沒有一項通過", "all green": "- `pytest -q`：綠燈，全過", "ja": "- `pytest -q`：全部通りました", "en": "- `pytest -q` PASS"}
    runs = [{"kind": "result", "seq": 7, "ts": "2026-01-02T00:00:00Z", "tool": "Bash", "input": json.dumps({"command": "pytest -q"}), "result": {"status": "error"}}]
    report.prepare(runs)
    look = lambda line, **more: report.check(dict(report.claim_from(line, "pytest -q", True), **more), runs, datetime.timedelta(0), 5, "s")  # noqa: E731
    for name, line in lines.items():
        check(f"610 a13 {name}: no claim is read out of it", report.claim_from(line, "pytest -q", True)["exit"] is None and look(line)[0] == [] and "log says error" in look(line)[2], look(line))
        check(f"610 a13 {name}: under RESULT: PASS the failed run stops", len(look(line, passed=True)[0]) == 1 and report.fail_classes(look(line, passed=True)[0]) == ["結束碼不符"], look(line, passed=True))
    check("610 a13 said to have failed: it goes", look("- `pytest -q` exit=1", passed=True)[0] == [] and look("- `pytest -q` exit=0")[0] != [])
    for text, asks in (("- 跑完行銷測試的那份問卷要放附件", False), ("run the page past the tests team first", False), ("CHECKS:\n- 把 tests/ 全部走過一遍", True), ("| AC-1 | AUTO | x |", True)):
        check(f"610 b12 {text[:12]}: asks for a run", (report.wants_tests(text) is not None) == asks, report.wants_tests(text))
    for text, warned in (("TESTS: 綠燈，沒問題\n", True), ("TESTS: 全部通りました\n", True), ("TESTS: NONE\n", False), ("EVIDENCE: evidence/a.png\n", False)):
        check(f"610 b12 {text[:12].strip()}: filled in with no command", report.no_run_warning(text, [], None).startswith("WARN") == warned, report.no_run_warning(text, [], None))
    wrong = mutant(TOOLS / "report_vs_audit.py", [('        if claim.get("passed"):', "        if False:")], "w610_rva")
    if wrong is not None:
        report = wrong
        killed("610 a13", look(lines["en"], passed=True)[0] == [])


def test_610_words_orders_before_they_go_out(tmp):
    """B1, B2, B11: new files in SCOPE, the TRACES_TO field and how much is filled in; no word of the order is looked for."""
    root = tmp / "w610_orders"
    f502_write(root, {"repo/src/a.py": "x\n", "repo/orders/x": ""})
    (root / "repo" / ".git").mkdir()
    prior, sent = load_tool_240("prior_art_check"), load_tool_240("dispatch_check")
    def look(goal, new=""):  # noqa: E306
        text = f"DW_RULES = 6.0.0\nRESEARCH_CLASS = ROUTINE\nSCOPE:\n- src/a.py\n{new}\n{goal}\n"
        return any("RESEARCH_CLASS_SUSPECT" in n for n in prior.check(text, root / "repo/orders/WO-1.md")[1])
    for goal in ("把『付費』標籤的顏色改成藍色", "修正公式欄位的錯字", "照業界頁的現有樣式改字級", "algorithm ページの誤字"):
        check(f"610 b1 {goal}: goes", not look(goal))
    for goal in ("寫一個自動剪影片的程式", "新しい仕組みを作る"):
        check(f"610 b1 {goal}: something new is made", look(goal, "- src/cut.py\n"))
    for text, bad in (("TRACES_TO = NONE\nPO 決定頁的標題改成藍色。\n- 欄位名稱：PO 核准日期\n", False), ("TRACES_TO = DD-12, B-3\nThe client okayed the release.\n", False),
                      ("TRACES_TO = PO 01-02「先做這個」\n", False), ("TRACES_TO = 老闆說這版可以直接上\n", True), ("TRACES_TO = the client okayed it\n", True), ("TRACES_TO = PO 說可以\n", True)):
        said = sent.source_warnings(_write_text(root / "o.md", text))
        check(f"610 b2 {text[12:30].strip()}", bool(said) == bad, said)
    for text, blank in (("# WO-3\n担当: 田中\n対象: app/login.py のボタン\n合格: 画面で押すと閉じる\n", False), ("# WO-3\nTanaka does it\nthe button closes\n", False), ("# WO-3\n這件事完成之後再說\n", True),
                        ("# WO-3\nLANG = ja\n担当: <誰>\n対象:\n## 合格\n<ここ>\n", True)):
        check(f"610 b11 {text[6:20]!r}", bool(sent.blank_order(_write_text(root / "b.md", text))) == blank)
    for name, tool, swap, bad in (("b1", "prior_art_check.py", ("        if new_files(text, order_path):", "        if False:"), lambda m: not any("SUSPECT" in n for n in m.check(
                                       "DW_RULES = 6.0.0\nRESEARCH_CLASS = ROUTINE\nSCOPE:\n- src/a.py\n- src/cut.py\n", root / "repo/orders/WO-1.md")[1])),
                                  ("b2", "dispatch_check.py", ("    if not said or re.search(", "    if True or re.search("), lambda m: not m.source_warnings(_write_text(root / "o.md", "TRACES_TO = PO 說可以\n")))):
        module = mutant(TOOLS / tool, [swap], "w610_" + name)
        if module is not None:
            killed("610 " + name, bad(module))


def test_610_words_a_name_windows_cannot_have(tmp):
    """KI-515: a blank order says `WORKTREE = <path>`, a record may name `build/*`. Path.resolve() of an older Python 3.9 on Windows raises WinError 123 on
    such a name; a value read from a file never goes through it, so the check gives its answer on every system."""
    base, real = tmp / "w610_names", pathlib.Path.resolve
    base.mkdir()

    def old(self, *args, **more):
        if re.search(r'[<>*?"|]', str(self)):
            raise OSError(22, "The filename, directory name, or volume label syntax is incorrect", str(self), 123)
        return real(self, *args, **more)

    def answers(gate, name="<path>"):
        return (base in gate.order_roots(base / "WO-1.md", f"WORKTREE = `{name}`\n", base), "not found" in " ".join(gate.acceptance_product({"entry": name}, base)[0]))

    def raises(module):
        try:
            answers(module)
        except OSError:
            return True
        return False
    tools = {name: load_tool_240(name) for name in ("gate_check", "delete_guard", "handoff", "_runtime")}
    broken = mutant(TOOLS / "gate_check.py", [("os.path.dirname(os.path.realpath(p)) != os.path.realpath(p)]", "p.resolve() != p.resolve().parent]")], "w610_names_gate")
    pathlib.Path.resolve = old
    try:
        check("610 names: an order and a record are looked up", [answers(tools["gate_check"], n) for n in ("<路徑>", "build/*", 'a"b')] == [(True, True)] * 3)
        check("610 names: the deletion list, the manifest of a handover, the files beside DIRECTOR", tools["delete_guard"].write_record(base, ["build/*"]) is not None
              and len(tools["handoff"].repos_from(types.SimpleNamespace(repo=None), base, {"repos": [{"path": "<x>"}]})) == 1 and tools["_runtime"].not_dw(["<x>"], base) == ["<x>"])
        killed("610 names", broken is None or raises(broken))
    finally:
        pathlib.Path.resolve = real

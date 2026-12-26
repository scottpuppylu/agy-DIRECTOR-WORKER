"""6.0.0 KI-457: an order with no DW_RULES line is an old one only when the project's records say so."""

B20_LOOSE = """# WO-{n} {title}

ISSUED_BY = 總監 {day}
SCOPE:
- site/index.html

照使用者說的改，做完截圖。
"""


def b20_days(back):
    return (datetime.datetime.now() - datetime.timedelta(days=back)).replace(microsecond=0)


def b20_commit(root, back, message="work"):
    stamp = b20_days(back).strftime("%Y-%m-%dT%H:%M:%S")
    p520_git(root, "add", "-A")
    done = subprocess.run(["git", "-C", str(root), "commit", "-q", "-m", message], capture_output=True, encoding="utf-8", errors="replace",
                          env=dict(os.environ, GIT_AUTHOR_DATE=stamp, GIT_COMMITTER_DATE=stamp))
    assert done.returncode == 0, done.stderr


def b20_project(tmp, name, since=30, files=None):
    """A project that got DW 6 SINCE days ago (None: nobody wrote it down); FILES were committed 60 days ago."""
    root = tmp / name
    f502_write(root, {"site/index.html": "<h1>a</h1>\n", "DIRECTOR/director_work.json": '{"schema_version": 1}', "DIRECTOR/DIRECTOR_LOG.md": "# log\n", **(files or {})})
    for args in (("init", "-q"), ("config", "user.name", "selftest"), ("config", "user.email", "selftest@example.invalid")):
        p520_git(root, *args)
    b20_commit(root, 60)
    if since is not None:
        f502_write(root, {"DIRECTOR/tools/INSTALL_MANIFEST.json": json.dumps({"version": "6.0.0", "files": [], "since": {"6": b20_days(since).isoformat()}})})
    return root


def b20_order(n=37, title="首頁換成新的樣子", back=0):
    return B20_LOOSE.format(n=n, title=title, day=b20_days(back).strftime("%Y-%m-%d"))


def b20_send(root, name="WO-37.md", text=None):
    path = root / "DIRECTOR/orders" / name
    if text is not None:
        path.parent.mkdir(parents=True, exist_ok=True)
        _write_text(path, text)
    code, out = run("dispatch_check.py", "--order", path)
    lines = [line for line in out.splitlines() if re.search(r"ORDER_FIELDS .*少 \d+ 項", line)]
    return code, lines[0] if len(lines) == 1 else "", out


def b20_dw(root, name="WO-37.md"):
    done = subprocess.run([sys.executable, "-I", "-X", "utf8", str(TOOLS / "dw.py"), "dispatch", str(root / "DIRECTOR/orders" / name), "--repo", str(root)],
                          capture_output=True, encoding="utf-8", cwd=root)
    return done.stdout + done.stderr


def test_b20_an_order_after_the_upgrade_is_a_new_one(tmp):
    """The order that lacks most parts and has no DW_RULES line went out with DW dispatch: OK. Whatever record says that it came after the upgrade
    (install, UPGRADES.md, an order for DW 6, the title of another work under the same name), it is held, with how many parts are missing."""
    root = b20_project(tmp, "b20_new")
    code, line, out = b20_send(root, text=b20_order())
    lacks = int((re.search(r"少 (\d+) 項", line) or [0, 0])[1])
    check("b20 457 the order that came after the upgrade does not go", code == 1 and line.startswith("FAIL ORDER_FIELDS WO-37.md") and lacks >= 10, (line, out[-1500:]))
    check("b20 457 the count is that of the lines", lacks == sum(row.startswith("  - ") for row in out.splitlines()), out[-2500:])
    check("b20 457 the parts only a new order has are looked at too", "  - 想過: missing" in out and "  - DW_RULES: missing" in out, out[-2500:])
    said = b20_dw(root)
    check("b20 457 dw.py says how many and counts it", f"少 {lacks} 項" in said and re.search(r"(?m)^TODO dw dispatch: .*工單", said) and "DW dispatch: TODO" in said, said[-1500:])
    b20_commit(root, 0)
    check("b20 457 committed after the upgrade", b20_send(root)[0] == 1)

    root = b20_project(tmp, "b20_upgrades", None, {"DIRECTOR/UPGRADES.md": "# 升級\n\n| 時間 | 版本 | 項目 | 現在 | 結果 | 原話 |\n|---|---|---|---|---|---|\n"
                                                   f"| {b20_days(20):%Y-%m-%d %H:%M} | 6.0.0 | 換版本 | 5.1.0 | 升到 6.0.0 | — |\n"})
    code, line, out = b20_send(root, text=b20_order())
    check("b20 457 only the record of the upgrade", code == 1 and "UPGRADES.md" in line, (line, out[-1500:]))

    root = b20_project(tmp, "b20_first_six", None)
    f502_write(root, {"DIRECTOR/orders/WO-30.md": "# WO-30 x\nDW_RULES = 6.0.0\n"})
    b20_commit(root, 9)
    code, line, out = b20_send(root, text=b20_order())
    check("b20 457 the project has an order for DW 6 already", code == 1 and "第一張 6.0.0 工單" in line, (line, out[-1500:]))

    root = b20_project(tmp, "b20_over", files={"DIRECTOR/orders/WO-37.md": b20_order(title="音樂不要循環播放", back=60)})
    code, line, out = b20_send(root, text=b20_order())
    check("b20 457 other work under the name of an old order", code == 1 and "另一件事" in line, (line, out[-1500:]))

    good = (TOOLS / "selftests/test_b2a_dispatch.py").read_text(encoding="utf-8").split('B2A_ORDER = """')[1].split('"""')[0]
    whole = good.replace("DW_RULES       = 6.0.0\n", "")
    root = b20_project(tmp, "b20_one", files={"research/grass.md": "草\n", "Assets/Taipei/grass.mat": "a\n"})
    code, line, out = b20_send(root, "WO-7.md", whole.replace("2026-12-23", f"{b20_days(0):%Y-%m-%d}"))
    check("b20 457 only the version is missing: said, not held", code == 0 and "少 1 項" in line and "只少 DW_RULES 這一行" in line and "不擋" in line, (line, out[-1500:]))
    code, line, out = b20_send(root, "WO-7.md", whole.replace("2026-12-23", f"{b20_days(0):%Y-%m-%d}").replace("想過", "想"))
    check("b20 457 the version and one more part: held", code == 1 and line.startswith("FAIL"), (line, out[-1500:]))
    code, line, out = b20_send(root, "WO-7.md", good)
    check("b20 457 a whole order goes and nothing is said", code == 0 and not line, out[-1500:])


def test_b20_an_old_order_stays_an_old_one(tmp):
    """What must not be held: an order from before the upgrade, also with a word put right, moved to another folder or not in git; a form the
    project registered; an older DW_RULES. What the records do not settle is said and not guessed."""
    old, fixed = b20_order(back=60), b20_order(back=60).replace("截圖", "再截圖")

    def told(name, root, given=None, file="WO-37.md", mark="~ NOTE ORDER_FIELDS"):
        code, line, out = b20_send(root, file, given)
        check(f"b20 457 not held: {name}", code == 0 and line.startswith(mark) and "不擋" in line, (code, line, out[-1500:]))
        return line
    root = b20_project(tmp, "b20_old", files={"DIRECTOR/orders/WO-37.md": old})
    told("there before the upgrade", root)
    told("a word put right", root, fixed)
    said = b20_dw(root)
    check("b20 457 dw.py says how many, it is no thing to do", re.search(r"少 \d+ 項", said) and not re.search(r"(?m)^TODO dw dispatch: .*工單", said), said[-1500:])
    b20_commit(root, 1)
    told("a word put right and committed", root)
    p520_git(root, "mv", "DIRECTOR/orders/WO-37.md", "DIRECTOR/orders/WO-37-x.md")
    (root / "DIRECTOR/orders/done").mkdir()
    p520_git(root, "mv", "DIRECTOR/orders/WO-37-x.md", "DIRECTOR/orders/done/WO-37.md")
    b20_commit(root, 0)
    told("moved to another folder", root, file="done/WO-37.md")

    root = b20_project(tmp, "b20_no_git_date")
    f502_write(root, {"DIRECTOR/orders/WO-37.md": old})
    os.utime(root / "DIRECTOR/orders/WO-37.md", (b20_days(50).timestamp(),) * 2)
    told("never committed, its own date", root)
    f502_write(root, {"DIRECTOR/DIRECTOR_LOG.md": f"{b20_days(50).isoformat()} | DISPATCH WO-37 rev=1 sha={'a' * 64} | class=dev\n"})
    told("never committed, handed out before the upgrade", root, fixed)

    root = b20_project(tmp, "b20_own", files={"CLAUDE.md": "工單用我們自己的格式：docs/order.md\n"})
    f502_write(root, {"DIRECTOR/director_work.json": json.dumps({"schema_version": 1, "project_rules": [{"rule": "order_form", "use": "docs/order.md", "source": "CLAUDE.md:1"}]})})
    check("b20 457 the registered form is named", "CLAUDE.md:1" in told("a form the project registered", root, b20_order()))
    code, _, out = b20_send(root, text="DW_RULES = 6.0.0\n" + b20_order())
    check("b20 457 an order that says 6.0.0 itself is held also there", code == 1, out[-1500:])
    root = b20_project(tmp, "b20_510")
    told("an order that says 5.1.0", root, "DW_RULES = 5.1.0\n" + b20_order())

    unsure = "~ NOTE NOT_CHECKED ORDER_FIELDS"
    root = b20_project(tmp, "b20_nobody", None)
    check("b20 457 no record at all: said", "查不到什麼時候升到" in told("no record of an upgrade", root, b20_order(), mark=unsure))
    said = b20_dw(root)
    check("b20 457 dw.py lists it as not checked", re.search(r"(?m)^NOT_CHECKED dw dispatch: .*工單是不是升級前的", said) and re.search(r"少 \d+ 項", said), said[-1500:])
    root = b20_project(tmp, "b20_two_dates")
    check("b20 457 the dates do not agree: said", "對不上" in told("its own date is before the upgrade", root, old, mark=unsure))
    away, root = b20_project(tmp, "b20_away"), tmp / "b20_moved"
    for n in (37, 38):
        f502_write(away, {f"DIRECTOR/orders/WO-{n}.md": B20_LOOSE.format(n=n, title="x", day="")})
        os.utime(away / f"DIRECTOR/orders/WO-{n}.md", (b20_days(50).timestamp(),) * 2)
    shutil.copytree(away, root, ignore=shutil.ignore_patterns(".git"))
    p520_git(root, "init", "-q")
    check("b20 457 the project was copied, then a word put right: said", "看不出來" in told(
        "copied to another disk", root, B20_LOOSE.format(n=37, title="x", day="").replace("截圖", "再截圖"), mark=unsure))
    root = b20_project(tmp, "b20_before_first", None, {"DIRECTOR/orders/WO-37.md": old})
    f502_write(root, {"DIRECTOR/orders/WO-38.md": "# WO-38 x\nDW_RULES = 6.0.0\n"})
    b20_commit(root, 9)
    check("b20 457 before the first order for DW 6: said", "分不出" in told("older than the first order for DW 6", root, mark=unsure))


def b20_earlier(said):
    """{path: text} of orders from before the upgrade, one for each of SAID: does it have a DW_RULES line?"""
    return {f"DIRECTOR/orders/WO-{n}.md": ("DW_RULES = 5.1.0\n" if wrote else "") + b20_order(n, "x", 60) for n, wrote in enumerate(said, 10)}


def test_b20_the_form_a_project_had_before(tmp):
    """The project's own form wins: where most of the last orders before the upgrade had no DW_RULES line, a new one without it is not held and
    the Director is told once to register the form. Where they had it, it was left out and the order is held."""
    ask = "登記 order_form，或改用新範本"
    root = b20_project(tmp, "b20_form", files=b20_earlier([0, 0, 0, 1, 0]))
    code, line, out = b20_send(root, text=b20_order())
    check("b20 457 own form: not held, how many parts is said", code == 0 and line.startswith("~ NOTE ORDER_FIELDS") and int(re.search(r"少 (\d+) 項", line)[1]) >= 10
          and "5 張工單有 4 張沒寫" in line, (code, line, out[-1500:]))
    check("b20 457 own form: every part is listed, none cut off", sum(row.startswith("  ~ - ") for row in out.splitlines()) == int(re.search(r"少 (\d+) 項", line)[1])
          and "- FORBIDDEN: missing" in out, out[-2500:])
    check("b20 457 own form: the Director is told to register it", ask in line, line)
    check("b20 457 own form: no reminder of the new template's step lines", "ORDER_STEP" not in out, out[-1500:])
    said = b20_dw(root)
    check("b20 457 own form: dw.py says it, it is no thing to do", ask in said and re.search(r"少 \d+ 項", said) and not re.search(r"(?m)^TODO dw dispatch: .*工單", said), said[-1500:])
    code, line, out = b20_send(root, "WO-38.md", b20_order(38, "選單換新"))
    check("b20 457 own form: the next order is counted, not told again", code == 0 and re.search(r"少 \d+ 項", line) and ask not in line, (code, line))
    code, _, out = b20_send(root, "WO-39.md", "DW_RULES = 6.0.0\n" + b20_order(39, "y"))
    check("b20 457 own form: an order that says 6.0.0 is held", code == 1, out[-1500:])

    root = b20_project(tmp, "b20_wrote", files=b20_earlier([1, 0, 1, 1, 0]))
    code, line, out = b20_send(root, text=b20_order())
    check("b20 457 most had the line: held", code == 1 and line.startswith("FAIL ORDER_FIELDS"), (code, line, out[-1500:]))

    # the line is younger than the project: many old orders cannot have it, the last ones do
    files = b20_earlier([0] * 9)
    root = b20_project(tmp, "b20_took_it_up", files=files)
    f502_write(root, {f"DIRECTOR/orders/WO-{n}.md": "DW_RULES = 4.0.0\n" + b20_order(n, "x", 40) for n in (20, 21, 22)})
    b20_commit(root, 40)
    code, line, out = b20_send(root, text=b20_order())
    check("b20 457 the last ones had the line, the first ones could not: held", code == 1 and line.startswith("FAIL ORDER_FIELDS"), (code, line, out[-1500:]))

    # orders and pages from after the upgrade say nothing about the form before it
    root = b20_project(tmp, "b20_after", files={"DIRECTOR/orders/README.md": "工單放這裡\n"})
    f502_write(root, {f"DIRECTOR/orders/WO-{n}.md": b20_order(n, "x", 5) for n in (30, 31, 32)})
    b20_commit(root, 5)
    code, line, out = b20_send(root, text=b20_order())
    check("b20 457 no order from before the upgrade: held like a new one", code == 1 and line.startswith("FAIL ORDER_FIELDS"), (code, line, out[-1500:]))


def test_b20_the_new_pages_are_in_use(tmp):
    """KI-457: a project with a form of its own took the new pages up after the upgrade: an order that leaves the line out is held. One or two of
    them are no habit, and a project that wrote the line before the upgrade never gets a form of its own by leaving it out."""
    for name, before, after, held in (("three of five", [0, 0, 0, 0, 0], [1, 0, 1, 0, 1], True), ("two of five", [0, 0, 0, 0, 0], [1, 0, 1, 0, 0], False), ("only one so far", [0, 0, 0, 0, 0], [1], False),
                                      ("wrote it, then left it out five times", [1, 1, 1, 1, 1], [0, 0, 0, 0, 0], True)):
        root = b20_project(tmp, "b20_use_" + re.sub(r"\W+", "_", name), files=b20_earlier(before))
        for n, has in enumerate(after):
            f502_write(root, {f"DIRECTOR/orders/WO-{20 + n}.md": ("DW_RULES = 6.0.0\n" if has else "") + b20_order(20 + n, "x", 20 - n)})
            b20_commit(root, 20 - n)
        code, line, out = b20_send(root, text=b20_order())
        check(f"b20 457 {name}", (code == 1 and line.startswith("FAIL ORDER_FIELDS")) if held else (code == 0 and "專案用的是自己的格式" in line), (code, line, out[-900:]))

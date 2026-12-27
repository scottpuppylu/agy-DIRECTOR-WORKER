"""6.0.0 KI-465, KI-466 and the false alarm of KI-446: the checks of the request table run on what the user gets, and a tuned line is no lost one."""
import contextlib

B20R_DAY = datetime.date(2026, 12, 26)
B20R_PY = f'"{sys.executable}"'


def b20r_row(proof, state="已生效", ident="R-1"):
    return f"| {ident} | 商店選單 | 主選單 | {state} | {proof} | 甲 | 2026-12-01 |\n"


def b20r_look(module, root, proof, state="已生效", **more):
    _write_text(root / "DIRECTOR" / "REQUESTS.md", P520_REQ + b20r_row(proof, state))
    found = module.look(root / "DIRECTOR", today=B20R_DAY, words=False, **more)
    codes = sorted(line.split()[1] for line in found["lines"] if line.split()[1].startswith("REQUEST_"))
    return " ".join(codes), "\n".join(found["lines"] + found["scope"]), found["stops"]


def b20r_shop(tmp, name):
    """A project whose second commit adds the shop, with one check that looks at it and one that always passes."""
    root = p520_project(tmp / name, {".gitignore": "out/\nout_pid.txt\n", "app.py": "def menu():\n    return ['play']\n", "old.py": "legacy_button = 1\n", "flags.json": '{"ads": true}\n'})
    it = p520_commit(root, "shop", {"app.py": "import shop\n\ndef menu():\n    return ['play', shop.NAME]\n", "shop.py": "NAME = 'shop'\n",
                                    "checks/see.py": "import sys\nsys.path.insert(0, '.')\nfrom app import menu\nassert 'shop' in menu()\n",
                                    "checks/nothing.py": "print('all fine')\n", "checks/needs.py": "import not_installed_anywhere\n",
                                    "checks/slow.py": "import os, time\nopen('out_pid.txt', 'w').write(str(os.getpid()))\ntime.sleep(60)\n"})
    return root, it


def test_b20_req_a_tuned_line_is_there(tmp):
    """The only line of a commit got another value or name later, in its place: looked at once, no stop. Taken out, turned off or reverted: it stops."""
    root = p520_project(tmp / "b20r_tuned", {"game.py": "speed = 5\nprint(speed)\n", "ui.py": "import game\n\ngame.start()\n"})
    module = load_tool_240("request_ledger")
    start, two = p520_git(root, "rev-parse", "HEAD"), "import game\n\nshop_menu(game, 3)\ngame.start()\n"
    look, stop = "REQUEST_CHANGED_LATER", "REQUEST_NOT_DELIVERED"
    lamp = "add(name='night', shade=[0.60, 0.62, 0.66], fold=2.0, lift=1.05, tint=[0.05, 0.05, 0.06], share=0.55, angle={}, height=51{})\n"
    before, lit = {"lamp.py": lamp.format(298, "")}, {"lamp.py": lamp.format(335, ", sun=1.25")}
    stories = {
        "a value, and another one later": ({"game.py": "speed = 6\nprint(speed)\n"}, {"game.py": "speed = 9\nprint(speed)\n"}, look),
        "a new line, its value changed": ({"ui.py": two}, {"ui.py": two.replace("3", "12")}, look),
        "a new line, its name changed": ({"ui.py": two}, {"ui.py": two.replace("shop_menu", "store_menu")}, look),
        "a word in quotes changed": ({"ui.py": two.replace("3", "'Shop'")}, {"ui.py": two.replace("3", "'The new shop'")}, look),
        "one long line of settings, others came between": (lit, {"lamp.py": lit["lamp.py"].replace("fold=2.0, lift=1.05", "foot=0.42, lift=1.1, fold=2.0, stand=3")}, look),
        "one long line of settings, its own turned back": (lit, {"lamp.py": before["lamp.py"].replace("fold=2.0, lift=1.05", "foot=0.42, lift=1.1, fold=2.0, stand=3")}, stop),
        "one long line of settings, turned off beside what it added": (lit, {"lamp.py": lit["lamp.py"].replace("fold=2.0", "foot=0.42, fold=2.0, enabled=False")}, look),
        "reverted": ({"game.py": "speed = 6\nprint(speed)\n"}, {"game.py": "speed = 5\nprint(speed)\n"}, stop),
        "the line taken out": ({"ui.py": two}, {"ui.py": "import game\n\ngame.start()\n"}, stop),
        "the file taken out": ({"ui.py": two}, {"ui.py": None}, stop),
        "turned off": ({"game.py": "speed = 5\nprint(speed)\nshop = True\n"}, {"game.py": "speed = 5\nprint(speed)\nshop = False\n"}, stop),
        "set to 0": ({"ui.py": two}, {"ui.py": two.replace("3", "0")}, stop),
        "something else stands there now": ({"ui.py": two}, {"ui.py": two.replace("shop_menu(game, 3)", "raise SystemExit")}, stop)}

    def wrong(tool):
        bad = []
        for name, (_, _, want) in stories.items():
            repo = tool.Repo(root, commits[name][1])
            found, _ = tool.check_requests(tool.request_rows(b20r_row(f"提交 {commits[name][0]}")), repo, B20R_DAY)
            if list(found) != [want]:
                bad.append(f"{name}: {found}")
        return bad
    p520_git(root, "switch", "-q", "--detach", start)
    start, commits = p520_commit(root, "the lamp", before), {}
    for name, (first, later, _) in stories.items():
        p520_git(root, "switch", "-q", "--detach", start)
        it = p520_commit(root, "it", first)
        for path in [p for p, text in later.items() if text is None]:
            (root / path).unlink()
        commits[name] = (it, p520_commit(root, "later", {p: t for p, t in later.items() if t is not None}))
    check("b20 req a tuned line is no lost one", not (left := wrong(module)), "\n".join(left))
    for name, swap in {"tuned": ("tuned >= TUNED:", "False:"), "off": ("if x != y and (", "if False and ("), "said": ("return all(\"\\0\" + ", "return False and all(\"\\0\" + ")}.items():
        broken = mutant(TOOLS / "request_ledger.py", [swap], f"b20r_{name}")
        if broken:
            killed(f"b20 req {name}", wrong(broken))


def test_b20_req_checks_on_the_delivered_version(tmp):
    """KI-465: passed, not passed, could not run; and only where the folder is the delivered commit with nothing uncommitted."""
    root, _ = b20r_shop(tmp, "b20r_run")
    module = load_tool_240("request_ledger")
    failed, unknown, elsewhere = "REQUEST_CHECK_FAILED", "REQUEST_CHECK_UNKNOWN", "REQUEST_CHECK_NOT_RUN"
    cases = {"passes": (f"檢查 `{B20R_PY} checks/see.py`", ""), "does not pass": (f"檢查 `{B20R_PY} -c \"raise SystemExit(1)\"`", failed),
             "no such program": ("檢查 `no_such_program_b20 --all`", unknown), "no such program, second in line": (f"檢查 `{B20R_PY} checks/nothing.py && no_such_program_b20`", unknown),
             "no such file": (f"檢查 `{B20R_PY} -I -X utf8 checks/gone.py`", unknown), "something is not installed": (f"檢查 `{B20R_PY} checks/needs.py`", unknown),
             "a part of the project is missing": (f"檢查 `{B20R_PY} -c \"import shop.gone\"`", failed),
             "words only": ("1.0.0 的主選單看得到", ""), "an ordinary shell line": ("檢查 `echo fine`", "")}
    got = {name: b20r_look(module, root, proof, run=True)[0] for name, (proof, _) in cases.items()}
    check("b20 req 465 three answers", got == {name: want for name, (_, want) in cases.items()}, got)
    module.CHECK_SECONDS = 2
    began = time.monotonic()
    code, said, stops = b20r_look(module, root, f"檢查 `{B20R_PY} checks/slow.py`", run=True)
    check("b20 req 465 too long: said, ended, no stop", code == unknown and "沒跑完" in said and not stops and time.monotonic() - began < 40, said)
    pid = (root / "out_pid.txt").read_text(encoding="utf-8") if (root / "out_pid.txt").is_file() else None
    check("b20 req 465 what the shell started is ended too", pid is None or load_tool_240("proc_tree")._created(int(pid)) is None, pid)
    module = load_tool_240("request_ledger")
    code, said, _ = b20r_look(module, root, f"檢查 `{B20R_PY} checks/nothing.py`；檢查 `{B20R_PY} checks/see.py`", run=True)
    check("b20 req 465 all of them have one time", code == "" and "2 個檢查指令" in said, said)
    f502_write(root, {"DIRECTOR/director_work.json": '{"requests": {"check_seconds": 0.5}}'})
    code, said, _ = b20r_look(module, root, f"檢查 `{B20R_PY} checks/see.py`", run=True)
    check("b20 req 465 the time is over: not run, said", code == unknown and "還沒跑" in said, said)
    f502_write(root, {"DIRECTOR/director_work.json": "{}"})
    see = f"檢查 `{B20R_PY} checks/see.py`"
    check("b20 req 465 the records and what git ignores do not count", b20r_look(module, root, see, run=True)[0] == "" and not (f502_write(root, {"out/x.txt": "x"}) and b20r_look(module, root, see, run=True)[0]))
    broken = f502_write(root, {"app.py": "def menu():\n    return ['shop']\n"}) and b20r_look(module, root, see, run=True)
    check("b20 req 465 a file is not committed: not run, no pass", broken[0] == elsewhere and "app.py" in broken[1] and not broken[2], broken[1])
    p520_git(root, "checkout", "-q", "app.py")
    f502_write(root, {"extra.py": "x = 1\n"})
    check("b20 req 465 a new file nobody has: not run", b20r_look(module, root, see, run=True)[0] == elsewhere)
    (root / "extra.py").unlink()
    p520_git(root, "tag", "v1.0.0")
    p520_commit(root, "after the version", {"more.py": "x = 1\n"})
    check("b20 req 465 the folder is ahead of the version: not run", b20r_look(module, root, see, run=True)[0] == elsewhere)
    check("b20 req 465 the commit that goes out", b20r_look(module, root, see, run=True, rev="HEAD")[0] == "")
    check("b20 req 465 not asked: not run, as before", "1 個檢查指令沒有執行" in b20r_look(module, root, see)[1])


def test_b20_req_a_check_sees_its_change(tmp):
    """KI-465: a check that also passes without the change proves nothing. It is tried in a folder of its own; the user's folder stays as it is."""
    root, it = b20r_shop(tmp, "b20r_prove")
    module = load_tool_240("request_ledger")
    tests_only = p520_commit(root, "tests only", {"tests/test_more.py": "x = 1\n"})
    p520_git(root, "switch", "-q", "-c", "idle")
    p520_git(root, "switch", "-q", "main")
    state = lambda: (p520_git(root, "status", "--porcelain", "--ignored", "--", ".", ":!DIRECTOR"), p520_git(root, "rev-parse", "HEAD"), p520_git(root, "branch", "-a"), p520_git(root, "stash", "list"),  # noqa: E731
                     {p.relative_to(root).as_posix(): p.read_bytes() for p in root.rglob("*") if p.is_file() and ".git" not in p.parts and "DIRECTOR" not in p.parts})
    before, nothing = state(), "REQUEST_CHECK_PROVES_NOTHING"
    ask = lambda proof, tool=module, **more: b20r_look(tool, root, proof, run=True, prove=True, **more)  # noqa: E731
    code, said, stops = ask(f"提交 {it}，檢查 `{B20R_PY} checks/nothing.py`")
    check("b20 req 465 it passes without the change: told, no stop", code == nothing and not stops, said)
    key = (re.search(r"k([0-9a-f]{8})", said) or ["", ""])[1]
    check("b20 req 465 answered once", ask(f"提交 {it}，檢查 `{B20R_PY} checks/nothing.py`，看過 k{key} 只確認開得起來")[0] == "")
    fine = {"a check that looks": f"提交 {it}，檢查 `{B20R_PY} checks/see.py`", "a command that reads the file": f"提交 {it}，檢查 `git --version && {B20R_PY} -c \"open('shop.py')\"`"}
    got = {name: ask(proof) for name, proof in fine.items()}
    check("b20 req 465 a check that sees it is left alone", all(code == "" and "試不出" not in said for code, said, _ in got.values()), got)
    cannot = {"only tests changed": f"提交 {tests_only}，檢查 `{B20R_PY} checks/see.py`", "no commit": f"檢查 `{B20R_PY} checks/nothing.py`",
              "a path into the folder": f"提交 {it}，檢查 `{B20R_PY} {(root / 'checks' / 'nothing.py').as_posix()}`"}
    got = {name: ask(proof) for name, proof in cannot.items()}
    check("b20 req 465 what cannot be tried is said, not told off", all(code == "" and "試不出" in said for code, said, _ in got.values()), got)
    table = "## 使用者糾正過的事\n| 編號 | 使用者原話 | 規則 | 再犯次數 | 自動檢查 |\n|---|---|---|---|---|\n"
    told = {}
    for name, how in (("proves nothing", f"`{B20R_PY} checks/nothing.py` {it}"), ("sees it", f"`{B20R_PY} checks/see.py` {it}"), ("a file name only", "checks/see.py")):
        f502_write(root, {"DIRECTOR/ANTI_REPEAT_INDEX.md": table + f"| US-01 | 選單少了商店 | 選單要有商店 | 2 | {how} |\n"})
        told[name] = [line for line in module.look(root / "DIRECTOR", run=True, prove=True)["lines"] if "CORRECTION_NO_CHECK" in line]
    (root / "DIRECTOR" / "ANTI_REPEAT_INDEX.md").unlink()
    check("610 a check stands for the long words only when it fails without the fix", "等於沒守住" in str(told["proves nothing"]) and not told["sees it"] and not told["a file name only"], told)
    f502_write(root, {"DIRECTOR/notes.md": "x"})
    check("b20 req 465 the user's folder, branches and stash are as before", state() == before)
    check("b20 req 465 no folder is left behind", not list(pathlib.Path(tempfile.gettempdir()).glob("dw_check_*/version/checks/nothing.py")))
    check("b20 req 465 only for a version for the user", b20r_look(module, root, f"提交 {it}，檢查 `{B20R_PY} checks/nothing.py`", run=True)[0] == "")
    broken = mutant(TOOLS / "request_ledger.py", [('return {"ok": "no", "no": "yes"}', 'return {"ok": "yes", "no": "yes"}')], "b20r_prove")
    if broken:
        killed("b20 req 465 a check that proves nothing", [1] if not ask(f"提交 {it}，檢查 `{B20R_PY} checks/nothing.py`", broken)[0] else [])


def test_b20_req_not_done_is_really_gone(tmp):
    """KI-466: 不做 with a proof is looked for in the delivered version; what cannot be asked is said, never "it is gone"; without a proof nothing is said."""
    root, _ = b20r_shop(tmp, "b20r_gone")
    p520_commit(root, "take the old button out", {"old.py": "x = 1\n"})
    module, there = load_tool_240("request_ledger"), "REQUEST_STILL_THERE"
    cases = {
        "the word is there": ("沒有 `return ['play', shop.NAME]` 在 app.py", there), "the switch is on": ("不放廣告，開關 flags.json:ads=false", there),
        "the check says it is there": (f"檢查 `{B20R_PY} -c \"raise SystemExit(1)\"`", there),
        "gone": ("沒有 `legacy_button` 在 old.py", ""), "gone everywhere": ("沒有 `legacy_button` 在 .", ""), "the switch is as written": ("開關 flags.json:ads=true", ""),
        "the check says it is gone": (f"檢查 `{B20R_PY} checks/nothing.py`", ""), "only a reason": ("使用者改用系統主題", "")}
    got = {name: b20r_look(module, root, proof, "不做", run=True) for name, (proof, _) in cases.items()}
    check("b20 req 466 there or gone", {n: g[0] for n, g in got.items()} == {n: want for n, (_, want) in cases.items()} and not any(g[2] for g in got.values()), {n: g[0] for n, g in got.items()})
    check("b20 req 466 what was looked at is said", "1 個寫不做、確認過成品裡沒有的" in got["gone"][1] and "確認過" not in got["only a reason"][1], got["gone"][1])
    unsure = {"a folder that is not there": "沒有 `legacy_button` 在 srcc", "a word that never was": "沒有 `legcy_buton` 在 .", "no such switch": "開關 flags.json:adds=false", "no such file": "開關 flag.json:ads=false"}
    got = {name: b20r_look(module, root, proof, "不做", run=True) for name, proof in unsure.items()}
    check("b20 req 466 cannot be told: said so", all(code == "" and "查不出來還在不在" in said and "確認過" not in said for code, said, _ in got.values()), got)
    code, said, _ = b20r_look(module, root, "檢查 `no_such_program_b20`", "不做", run=True)
    check("b20 req 466 a check that cannot run is no proof", code == "REQUEST_CHECK_UNKNOWN", said)


def test_b20_req_release_runs_the_checks(tmp):
    """KI-465: release.py runs them for a version for the user and stops at one that does not pass; a test version is as before."""
    release = load_tool_240("release")
    root, it = b20r_shop(tmp, "b20r_ship")
    f502_write(root, {"DIRECTOR/orders/WO-1.md": "# WO-1\nDW_RULES = 6.0.0\nR-1\n"})
    p520_commit(root, "order")

    def step(version, proof):
        _write_text(root / "DIRECTOR" / "REQUESTS.md", P520_REQ + b20r_row(proof))
        seen, said = [], io.StringIO()
        job = types.SimpleNamespace(repo=root, director=root / "DIRECTOR", releasing=version, target=p520_git(root, "rev-parse", "HEAD"), step=lambda *what: seen.append(what))
        with contextlib.redirect_stdout(said):
            try:
                release.Release.requests(job)
            except release.Stop as stop:
                return f"STOP {stop}\n{said.getvalue()}"
        return seen[0][1] + said.getvalue()
    fails, idle = f"檢查 `{B20R_PY} -c \"raise SystemExit(1)\"`", f"提交 {it}，檢查 `{B20R_PY} checks/nothing.py`"
    got = step("1.1.0", fails)
    check("b20 req 465 it does not pass: this version does not go out", got.startswith("STOP") and "REQUEST_CHECK_FAILED" in got, got)
    got = step("1.1.0-beta.1", fails)
    check("b20 req 465 a test version: not run, said", not got.startswith("STOP") and "檢查指令沒有執行" in got, got)
    got = step("1.1.0", idle)
    check("b20 req 465 a check that proves nothing is told", got.startswith("WARN") and "REQUEST_CHECK_PROVES_NOTHING" in got, got)
    got = step("1.1.0", "檢查 `no_such_program_b20`")
    key = (re.search(r"k([0-9a-f]{8})", got) or ["", ""])[1]
    check("b20 req 465 the only proof cannot run: this version does not go out", got.startswith("STOP") and "REQUEST_CHECK_UNSEEN" in got, got)
    got = step("1.1.0", f"檢查 `no_such_program_b20`，看過 k{key} 主選單有商店")
    check("b20 req 465 the director looked at it himself: it goes out", not got.startswith("STOP") and "REQUEST_CHECK_UN" not in got, got)
    check("b20 req 465 a number with no words is no look", step("1.1.0", f"檢查 `no_such_program_b20`，看過 k{key}").startswith("STOP"))
    for name, more in {"a commit": f"提交 {it}", "a switch": "開關 flags.json:ads=true", "a check that passes": f"檢查 `{B20R_PY} checks/see.py`"}.items():
        got = step("1.1.0", f"{more}，檢查 `no_such_program_b20`")
        check(f"b20 req 465 it cannot run, but {name} holds: told", got.startswith("WARN") and "REQUEST_CHECK_UNKNOWN" in got, got)
    see = f"檢查 `{B20R_PY} checks/see.py`"
    f502_write(root, {"extra.py": "x = 1\n"})  # a file nobody committed: the folder is not what goes out, so nothing runs
    got = step("1.1.0", see)
    check("b20 req 465 the only proof was not run: this version does not go out", got.startswith("STOP") and "REQUEST_CHECK_UNSEEN" in got and "切到要發的提交、把檔提交掉再跑" in got, got)
    key = (re.search(r"k([0-9a-f]{8})", got) or ["", ""])[1]
    check("b20 req 465 not run, and the director looked: it goes out", not step("1.1.0", f"{see}，看過 k{key} 主選單有商店").startswith("STOP"))
    got = step("1.1.0", f"提交 {it}，{see}")
    check("b20 req 465 not run, but a commit holds: told", got.startswith("WARN") and "REQUEST_CHECK_NOT_RUN" in got and "UNSEEN" not in got, got)
    got = step("1.1.0-beta.1", see)
    check("b20 req 465 not run in a test version: no stop", not got.startswith("STOP") and "UNSEEN" not in got, got)
    (root / "extra.py").unlink()
    got = b20r_look(load_tool_240("request_ledger"), root, "檢查 `no_such_program_b20`", run=True, rev="HEAD")
    check("b20 req 465 by hand it is only told", got[0] == "REQUEST_CHECK_UNKNOWN" and not got[2], got[1])
    got = step("1.1.0", f"提交 {it}，檢查 `{B20R_PY} checks/see.py`")
    check("b20 req 465 a good one goes out", not got.startswith("STOP") and "REQUEST_CHECK" not in got, got)

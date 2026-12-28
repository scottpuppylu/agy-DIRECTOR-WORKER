"""6.0.0: what the final acceptance found: a typo waits for no card, a sample of the tools is no message to the user, an upgrade narrows no list, and more."""


def fix11_repo(tmp, name, files, config="{}"):
    root = tmp / name
    f502_write(root, {"DIRECTOR/director_work.json": config, "DIRECTOR/DIRECTOR_LOG.md": "# log\n", ".gitignore": "DIRECTOR/\n", **files})
    for args in (("init", "-q", "-b", "main"), ("config", "user.email", "a@example.com"), ("config", "user.name", "a"), ("config", "core.autocrlf", "false"),
                 ("add", "-A"), ("commit", "-q", "-m", "one")):
        subprocess.run(["git", *args], cwd=root, check=True, capture_output=True)
    return root


def fix11_edit(root, name, old, new, session="s", **more):
    return dict({"tool_name": "Edit", "tool_input": {"file_path": str(root / name), "old_string": old, "new_string": new}, "cwd": str(root), "session_id": session}, **more)


def fix11_line(root, command, tool="Bash", session="s"):
    return {"tool_name": tool, "tool_input": {"command": command}, "cwd": str(root), "session_id": session}


def test_fix11_a_typo_waits_for_no_card(tmp):
    """B-1: before the card is approved a change of three lines in a file git has runs, and its commit; all else waits as before."""
    spec, guard = load_tool_240("spec_gate"), load_tool_240("hook_guard")
    lines = "".join(f"line {n}\n" for n in range(40))
    root = fix11_repo(tmp, "fix11a", {"a.js": lines, "b.js": lines, "c.js": lines, "d.js": lines, "core.js": lines, "docs/x.md": "接水裹\n"},
                      '{"runtime": {"roles": {"core_files": ["core.js"]}}}')
    director = root / "DIRECTOR"

    def ask(call):
        return spec.small_fix(call, director, guard)

    ok, said = ask(fix11_edit(root, "docs/x.md", "接水裹", "接水果"))
    check("fix11 small: a typo runs, said once", ok and len(said) == 1 and "SMALL_FIX" in said[0], (ok, said))
    (root / "docs/x.md").write_text("接水果\n", encoding="utf-8")
    ok, said = ask(fix11_edit(root, "a.js", "line 1\nline 2\nline 3\n", "one\ntwo\nthree\n"))
    check("fix11 small: three lines, not said again", ok and said == [], (ok, said))
    for command, tool in (("git commit -am 'typo'", "Bash"), ("git add docs/x.md && git commit -m 'typo'", "Bash"), ("git status; git add -A; git commit -m typo", "PowerShell"),
                          ("git commit -m \"$(cat <<'EOF'\ntypo; rm -rf x\n\nCo-Authored-By: x\nEOF\n)\" -- docs/x.md", "Bash")):
        got = ask(fix11_line(root, command, tool))
        check(f"fix11 small: {command[:40]!r} runs", got[0], got)
    for what, call in {"four lines": fix11_edit(root, "b.js", "line 1\nline 2\nline 3\nline 4\n", "1\n2\n3\n4\n"),
                       "a whole file": {"tool_name": "Write", "tool_input": {"file_path": str(root / "b.js"), "content": lines + "x\n"}, "cwd": str(root), "session_id": "s"},
                       "a new file": fix11_edit(root, "new.js", "", "x\n"), "a core file": fix11_edit(root, "core.js", "line 1\n", "x\n"),
                       "a file of DIRECTOR": fix11_edit(root, "DIRECTOR/DIRECTOR_LOG.md", "log", "x"), "text that is not there": fix11_edit(root, "b.js", "nowhere", "x"),
                       "a long text in one line": fix11_edit(root, "b.js", "line 5\n", "x" * 900 + "\n"), "all lines at once": fix11_edit(root, "b.js", "line", "x", tool_input={
                           "file_path": str(root / "b.js"), "old_string": "line", "new_string": "x", "replace_all": True}),
                       "a subagent": fix11_edit(root, "b.js", "line 1\n", "x\n", agent_id="a1")}.items():
        got = ask(call)
        check(f"fix11 small: {what} waits", not got[0], got)
    (root / "new.js").write_text("x\n", encoding="utf-8")
    for command in ("git add -A && git commit -m x", "git add new.js", "git commit -am x && git push", "git commit --amend -m x", "git commit --no-verify -am x", "git commit -m \"$(rm -rf b.js)\" -a",
                    "git -c core.hooksPath=x commit -am x", "GIT_DIR=y git commit -am x", "git commit -am x > b.js", "echo x > b.js; git commit -am x", "bash -c 'git commit -am x; touch y'", "git commit -m x",
                    "git checkout -- a.js", "git commit -am x --allow-empty", "git add \"$F\" && git commit -m x"):
        got = ask(fix11_line(root, command))
        check(f"fix11 small: {command!r} waits", not got[0], got)
    (root / "new.js").unlink()
    (root / "a.js").write_text(lines.replace("line 1\nline 2\nline 3\n", "one\ntwo\nthree\n"), encoding="utf-8")
    done = ask(fix11_edit(root, "b.js", "line 10\nline 11\nline 12\n", "1\n2\n3\n"))[0]
    (root / "b.js").write_text(lines.replace("line 10\nline 11\nline 12\n", "1\n2\n3\n"), encoding="utf-8")
    got = ask(fix11_edit(root, "c.js", "line 1\n", "x\n"))
    check("fix11 small: a fourth file waits", done and not got[0] and "4 個檔" in "".join(got[1]), (done, got))
    (root / "b.js").write_text(lines.replace("line 1\n", "x\n").replace("line 20\n", "y\nz\n").replace("line 30\nline 31\nline 32\nline 33\nline 34\nline 35\n", "1\n2\n3\n4\n5\n6\n"), encoding="utf-8")
    got = ask(fix11_line(root, "git commit -am x"))
    check("fix11 small: a commit of more than ten lines waits", not got[0], got)
    subprocess.run(["git", "commit", "-qam", "two"], cwd=root, check=True, capture_output=True)
    check("fix11 small: after the commit the count starts again", ask(fix11_edit(root, "c.js", "line 1\n", "x\n"))[0])
    (director / "director_work.json").write_text("{", encoding="utf-8")
    check("fix11 small: core files not readable, waits", not ask(fix11_edit(root, "d.js", "line 1\n", "x\n"))[0])
    # files the installation changed, or the user's own unfinished work, do not use the count up
    other = fix11_repo(tmp, "fix11b", dict({f"{n}.js": lines for n in "abcdef"}, **{"long.md": "一二三四五六七八九十" * 100 + "\n"}))
    for n in "abcde":
        (other / f"{n}.js").write_text(lines + "mine\n" * 20, encoding="utf-8")
    check("fix11 small: beside the user's unfinished work", spec.small_fix(fix11_edit(other, "f.js", "line 1\n", "x\n"), other / "DIRECTOR", guard)[0])
    check("fix11 small: a typo in a long paragraph", spec.small_fix(fix11_edit(other, "long.md", "九十\n", "九十。\n"), other / "DIRECTOR", guard)[0])
    wrong = mutant(TOOLS / "spec_gate.py", [("if lines > SMALL_LINES:", "if False:")], "small lines")
    killed("small lines", wrong and wrong.small_fix(fix11_edit(other, "f.js", "line 1\nline 2\nline 3\nline 4\nline 5\n", "x\n1\n2\n3\n4\n"), other / "DIRECTOR", guard)[0])


def test_fix11_dw_samples_are_no_message(tmp):
    """B-2: the sample messages of the tools and of their backups, newer than everything else, are not what the user got."""
    root = tmp / "fix11c"
    f502_write(root, {"DIRECTOR/director_work.json": "{}", "DIRECTOR/DIRECTOR_LOG.md": "# log\n"})
    director = root / "DIRECTOR"
    for _ in range(2):
        code, out = run("install.py", "install", "--to", director / "tools", "--rules", TOOLS.parent, "--execute")
        (director / "tools" / "own.md").write_text("mine\n", encoding="utf-8")
        (director / "tools" / "samples" / "plain_good.md").write_bytes((TOOLS / "samples" / "plain_good.md").read_bytes() + b"x\n")
    check("fix11 samples: installed, with a backup", code == 0 and list(director.glob("tools.bak-*")), out[-400:])
    ledger = load_tool_240("request_ledger")
    check("fix11 samples: none is a message", ledger.messages_to_po(director) == [], ledger.messages_to_po(director))
    mark = "<!-- dw: po-message -->\n# 交件\n"
    f502_write(root, {"DIRECTOR/reports/m.md": mark, "DIRECTOR/tools_notes/plain_good.md": mark, "DIRECTOR/tools/samples_of_mine.md": mark})
    for path in list(director.rglob("plain_*.md")):
        if "samples" in path.parts:
            os.utime(path, (time.time() + 500, time.time() + 500))
    found = sorted(p.relative_to(director).as_posix() for p in ledger.messages_to_po(director))
    check("fix11 samples: the project's own are, whatever their name", found == ["reports/m.md", "tools/samples_of_mine.md", "tools_notes/plain_good.md"], found)


def test_fix11_an_upgrade_narrows_no_list(tmp):
    """B-3: `README.md` already meant any folder in 5.1.0. Only a project that had an older version gets `/README.md`, never in a finished order."""
    order = "# {0} x\nFORBIDDEN:\n- README.md\n- *.env\n"
    log = "# LOG\n2026-12-01 | DISPATCH WO-002 rev=1 sha=" + "a" * 64 + "\n2026-12-02 | WO-003 PASS | DD-01\n2026-12-03 | DONE WO-004 | x\n"

    def project(name, versions, rules=""):
        root = tmp / name
        f502_write(root, {"DIRECTOR/director_work.json": '{"protected_tests": ["test_a.py"]}', "DIRECTOR/DIRECTOR_LOG.md": log, "DIRECTOR/reviews/WO-005-verdict.md": "VERDICT: PASS\n",
                          "DIRECTOR/DIRECTOR_OPERATING_RULES.md": rules, **{f"DIRECTOR/orders/WO-00{n}.md": order.format(f"WO-00{n}") for n in range(1, 6)},
                          **{f"DIRECTOR/tools.bak-{v}-20261201-0{n}0000/INSTALL_MANIFEST.json": json.dumps({"schema": "dw-install/1", "version": v, "files": []}) for n, v in enumerate(versions)}})
        code, out = run("migrate_check.py", "--project", root, "--write")
        return out, {p.stem[-1]: p.read_text(encoding="utf-8") for p in sorted((root / "DIRECTOR" / "orders").glob("*.md"))}

    same = {str(n): order.format(f"WO-00{n}") for n in range(1, 6)}
    for name, versions, rules in (("fix11d", ["5.1.0+cld.6"], ""), ("fix11e", ["5.1.0", "6.0.0"], "DIRECTOR-WORK 5.1.0\n")):
        out, texts = project(name, versions, rules)
        check(f"fix11 scope: {versions}: nothing listed, nothing changed", texts == same and "SCOPE_BARE" not in out, out[-600:])
    out, texts = project("fix11f", ["5.0.2+cld.1", "6.0.0"])
    check("fix11 scope: from 5.0.2 the open order is changed, the others are not", texts == dict(same, **{"1": same["1"].replace("README", "/README").replace("*.env", "/*.env")}), texts)
    check("fix11 scope: a dispatched or reviewed one is listed, a finished one is not", [f"WO-00{n}.md" in out for n in range(1, 6)] == [True, True, False, False, True], out[-900:])
    for name, versions in (("fix11g", []), ("fix11h", ["5.0.2", "5.1.0"])):
        out, texts = project(name, versions)
        check(f"fix11 scope: {versions}: not known which, only said", texts == same and "SCOPE_BARE [manual]" in out and "SCOPE_BARE [auto]" not in out, out[-600:])


def test_fix11_the_line_that_goes_back(tmp):
    """B-4: a backup named 5.1.0+cld.6 is not found as 5.1.0: the whole line of that platform is printed, and a dry run prints it again."""
    pack = tmp / "fix11pack"
    shutil.copytree(TOOLS, pack / "tools", ignore=shutil.ignore_patterns("selftest*", "samples", "__pycache__"))
    shutil.copytree(TOOLS.parent / "templates", pack / "templates")
    f502_write(pack, {"VERSION": "6.0.0+oth.2\n", "adapters/other/VARIANT.json": '{"rollback_command": "adapters/other/setup.py rollback"}', "adapters/other/setup.py": "x = 1\n"})
    root = tmp / "fix11i"
    f502_write(root, {"DIRECTOR/director_work.json": "{}", "DIRECTOR/DIRECTOR_LOG.md": "# log\n"})
    to = root / "DIRECTOR" / "tools"

    def go(*args):
        done = subprocess.run([sys.executable, "-I", "-X", "utf8", str(pack / "tools" / "install.py"), *map(str, args)], capture_output=True, encoding="utf-8", cwd=root)
        return done.returncode, done.stdout + done.stderr

    go("install", "--to", to, "--execute")
    record = json.loads((to / "INSTALL_MANIFEST.json").read_text(encoding="utf-8"))
    (to / "INSTALL_MANIFEST.json").write_text(json.dumps(dict(record, version="5.1.0+oth.1")), encoding="utf-8")
    code, first = go("install", "--to", to, "--execute")
    line = next((x for x in first.splitlines() if x.startswith("~ BACK")), "")
    check("fix11 back: the upgrade prints the platform's line", code == 0 and "setup.py" in line and "--version 5.1.0+oth.1 --execute" in line, first[-600:])
    before = {p: p.read_bytes() for p in to.rglob("*") if p.is_file()}
    code, out = go("rollback", "--to", to, "--version", "5.1.0", "--execute")
    check("fix11 back: --version 5.1.0 changes nothing and prints that line", code == 2 and line in out.splitlines() and before == {p: p.read_bytes() for p in to.rglob("*") if p.is_file()}, out[-600:])
    code, out = go("rollback", "--to", to)
    check("fix11 back: the line is printed again when it was lost", code == 0 and line in out.splitlines(), out[-600:])
    code, out = go("rollback", "--to", to, "--version", "4.0.0")
    check("fix11 back: no such version is said as before", code == 2 and "there is no backup of 4.0.0" in out, out[-400:])
    said = (TOOLS.parent / "docs" / "15_upgrading.md").read_text(encoding="utf-8") + (TOOLS.parent / "CHANGELOG.md").read_text(encoding="utf-8").split("\n## 5.")[0]
    check("fix11 back: the pages name no version to type", "--version 5.1.0 --execute" not in said and "~ BACK" in said)


def test_fix11_a_decision_that_names_what_others_wait_for(tmp):
    """B-5: whatever words a new or changed decision uses, an ID (any prefix) that others wait for is asked about once; the fixed forms are listed as before."""
    root = tmp / "fix11j"
    head = "# 登記\n\n| 編號 | 日期 | 決定 | 理由 | 狀態 |\n|---|---|---|---|---|\n"
    old = "| DD-01 | 2026-12-01 | 先做比賽 | 快 | 有效 |\n| LO-154 | 2026-12-01 | 下一次拍圖 | 省事 | 有效 |\n"
    later = "| 代號 | 清單 | 內容 | 結果 | 依據 | 負責人 | 叫醒時機 |\n|---|---|---|---|---|---|---|\n"
    items = ["- 帽子", "- 手套", "- 鞋子"]
    ledger = load_tool_240("request_ledger")
    rows = "".join(f"| {ledger.later_key(line)} | BACKLOG.md | x | 有主 | 等 {wait} | 甲 | {wait} |\n" for line, wait in zip(items, ("LO-154", "LO-154", "WO-055")))
    f502_write(root, {"DIRECTOR/director_work.json": '{"requests": {"later_lists": ["BACKLOG.md"]}}', "DIRECTOR/DIRECTOR_LOG.md": "# log\n", "DIRECTOR/BACKLOG.md": "\n".join(items) + "\n",
                      "DIRECTOR/LATER.md": later + rows, "DIRECTOR/DECISION_REGISTER.md": head + old, "DIRECTOR/REQUESTS.md": "# r\n"})
    director = root / "DIRECTOR"

    def ask(*args):
        code, out = run("request_ledger.py", args[0], "--director", director, *args[1:])
        return code, out

    def told(text):
        (director / "DECISION_REGISTER.md").write_text(head + text, encoding="utf-8")
        out = ask("check")[1]
        return [code for code in ("DECISION_MENTIONS", "LATER_WAKE_GONE") if code in out], out

    check("fix11 mentions: nothing names what others wait for", told(old)[0] == [])
    for words in ("取代 LO-154", "取消 LO-154，整批不做", "LO-154 作廢", "LO-154 先不用了", "取消 WO-055", "WO-055 作廢", "那一輪拍圖（LO-154）改成下個月再說"):
        got, out = told(old + f"| DD-02 | 2026-12-02 | {words} | 沒空 | 有效 |\n")
        check(f"fix11 mentions: {words!r} is asked", got == ["DECISION_MENTIONS"] and "DD-02 提到" in out and ("有 2 件" if "LO" in words else "有 1 件") in out, out[-700:])
    got, out = told(old + "\n## DD-03 拍圖\n- 做法：LO-154 那批先放著。\n")
    check("fix11 mentions: a decision written as a section", got == ["DECISION_MENTIONS"] and "DD-03 提到 LO-154" in out, out[-700:])
    got, out = told(old.replace("下一次拍圖 | 省事 | 有效", "下一次拍圖 | 省事 | 不拍了"))
    check("fix11 mentions: the decision itself in other words", got == ["DECISION_MENTIONS"] and "LO-154 改過了" in out, out[-700:])
    got, out = told(old.replace("下一次拍圖 | 省事 | 有效", "下一次拍圖 | 省事 | 取消"))
    check("fix11 mentions: a fixed form is listed as before", got == ["LATER_WAKE_GONE"], out[-700:])
    row = "| DD-02 | 2026-12-02 | LO-154 先不用了 | 沒空 | 有效 |\n"
    told(old + row)
    key = re.search(r"M-[0-9a-f]{8}", ask("mentions")[1])
    code, out = ask("mentions", "--key", key[0] if key else "M-0", "--answer", "算數", "--note", "只是改日期")
    check("fix11 mentions: answered once, not asked again", code == 0 and told(old + row)[0] == [] and "items=0" in ask("mentions")[1], out)
    check("fix11 mentions: the row changed, asked again", told(old + row.replace("沒空", "不想做"))[0] == ["DECISION_MENTIONS"])
    code, out = ask("mentions", "--key", "all", "--answer", "不算")
    got, said = told(old + row.replace("沒空", "不想做"))
    check("fix11 mentions: 不算 lists the ones that wait", code == 0 and got == ["LATER_WAKE_GONE"] and "還有 2 件在等" in said, said[-700:])
    check("fix11 mentions: a key nobody gave", ask("mentions", "--key", "M-00000000", "--answer", "算數")[0] == 1)


FIX11_SECRETS = ["DB_PASSWORD=synthtail", "MYSQL_ROOT_PASSWORD=synthtail docker compose up", "POSTGRES_PASSWORD=postgres_password", "password = synthtail", "SECRET=thisisasynthtail",
                 "SECRET_KEY=django.secret.key", "API_KEY=prod.key.live", "PASSWORD=correct.horse.battery", "password=correct_password(1)", "password = correct_password (temp)",
                 "password = correct(horse)battery", "PASSWORD = correct_password(1)", "password: correct_password(1)", "password=$synthtail", "password=${synthtail", "password={{synthtail",
                 "password=string", "password: write", "token=null", "PASSWORD=/abc/", "password = synth[0]", "docker run -e PASSWORD=pass(1) img", "Server=x;Password=my_pass(1);",
                 "https://h.example/?user=a&password=pass(1)", "--password=password", "--password password", "PASSWORD=PASSWORD", "export token=abc.def.ghi", "postgres://admin:123?pw@host/x",
                 "postgres://admin:123?a=b@host/x", "set PASSWORD=none", "password: secret.value.here", "secret: optional", "password = new synthtail", "SECRET=new Secret(1)", "password: string-theory",
                 "api_key: prod.api_key", "password = my.password.x", "password=token", "password: true-love"]
FIX11_CODE = ["token=token", "password=password, user=user", "token = self.token", "api_key = settings.api_key", "self.token = token", "token: string;", "password: str = None", "password: string | null",
              "const TOKEN = new RegExp(source)", "const token = process.env.API_TOKEN;", 'token = os.environ["X"]', "TOKEN=${TOKEN}", "TOKEN=$CI_TOKEN", "token = make_token(user)",
              "login(user, password=get_password(user))", "token = await getToken();", "{ token: getToken(), a: 1 }", "secret = None", '"auth": true,', "id-token: write"]


def test_fix11_a_secret_in_plain_words_is_masked(tmp):
    """甲-1: a password with no quotes and no digit is masked as in 5.1.0. Only what can be nothing but program text is left as it is."""
    def wrong(module):
        return [t for t in FIX11_SECRETS if "[MASKED:" not in module.mask(t)[0]] + [t for t in FIX11_CODE if module.mask(t)[0] != t]

    mask = load_tool_240("secret_mask")
    check("fix11 mask: secrets are masked, program text is kept", wrong(mask) == [], wrong(mask))
    for name, text, code in (("a.env", "DB_PASSWORD=synthtail\n", 1), (".env.local", "password = correct_password(1)\n", 1), ("b.py", "token = make_token(user)\n", 0), ("c.env", "PASSWORD=${PASSWORD}\n", 0)):
        (tmp / name).write_text(text, encoding="utf-8")
        got, out = run("secret_mask.py", "--check", tmp / name)
        check(f"fix11 mask: --check {name}", got == code, out)
    log = tmp / "fix11.jsonl"
    call = {"tool_name": "Bash", "tool_input": {"command": "MYSQL_ROOT_PASSWORD=synthtail docker compose up"}, "cwd": str(tmp), "session_id": "s", "hook_event_name": "PostToolUse", "tool_response": {"stdout": "x"}}
    subprocess.run([sys.executable, "-I", "-X", "utf8", str(TOOLS / "audit_log.py"), "append", "--log", str(log)], input=json.dumps(call).encode("utf-8"), capture_output=True, cwd=tmp)
    said = log.read_text(encoding="utf-8")
    check("fix11 mask: the action log does not hold it", "MASKED:assignment" in said and "synthtail" not in said, said[-300:])
    long = ("token = f(" + "(" * 20000, "token = " + "a." * 2500, "token = f(x), " * 3000, '{"token":"' + "password=a(" * 9000)
    cost = [round(effort(lambda: mask.mask(text)), 1) for text in long]  # noqa: B023 - called at once
    check("fix11 mask: a long line does not hold it up", max(cost) < 10, cost)  # Windows, 2026-12-28: 0.6 at most, broken 73; in the cloud all takes about twice that
    source = (TOOLS / "secret_mask.py").read_text(encoding="utf-8")
    call = next(row for row in source.splitlines() if row.startswith("CALL = "))
    module = mutant(TOOLS / "secret_mask.py", [(call, call.replace(r"(?:[^()\n]|", r"(?:[^\n]|"))], "fix11mask_no_end")
    killed("fix11 mask: a call without an end is looked for", module and effort(lambda: module.mask(long[2]), 1) > 10)

    def read(module):
        """KI-642: how many characters are read before a name to tell what it is, for one of the text. Counted, not timed: the same on every computer."""
        class Text(str):
            def __getitem__(self, key):
                got = str.__getitem__(self, key)
                taken.append(len(got))
                return got
        real, text, taken = module.program_text, Text(long[2]), []
        module.program_text = lambda given, *a, **k: real(text if given == long[2] else given, *a, **k)
        try:
            module.mask(long[2])
        finally:
            module.program_text = real
        return sum(taken) / len(text)
    much = read(mask)
    check("fix11 mask: only what stands near a name is read", 0 < much < 400, much)
    module = mutant(TOOLS / "secret_mask.py", [('start) + 1, start - 2000)', 'start) + 1, 0)')], "fix11mask_whole_line")
    killed("fix11 mask: the whole line is looked through at every name", module and read(module) > 400)
    for what, swap in (("a line NAME=value", ("if joined and not inside:", "if False:")), ("a name in capitals", ("called = not capitals and", "called ="))):
        module = mutant(TOOLS / "secret_mask.py", [swap], "fix11mask")
        killed(f"fix11 mask {what}", module and wrong(module))


def test_fix11_a_test_version_goes_out(tmp):
    """B-6: 1.1.0-beta.1 and -rc.1 go out, marked as test versions; behind a + stands a platform, never a test version."""
    origin, base, config = rel_origin(tmp, "fix11_beta")
    r, cfg = "release.py", ("--config", config)
    work = rel_clone(origin, base / "work")
    rel_commit(work, "1.1.0-beta.1")
    expect("fix11 test version: -beta.1 passes and is no latest release", r, 0, "--repo", work, *cfg,
           says=["STEP version: OK 1.1.0-beta.1", "--prerelease --verify-tag", "STEP describe: SKIP"], lacks=["--latest", "gh repo edit"])
    for tag in ("v1.1.0-beta.1", "v1.1.0-beta.2"):
        rel_git(work, "tag", "-a", tag, "-m", tag)
        rel_git(work, "push", "-q", "origin", f"refs/tags/{tag}")
    for name, version, code, says in (("rc", "1.1.0-rc.1", 0, "STEP version: OK"), ("next", "1.2.0-beta.1", 0, "STEP version: OK"), ("skip", "1.1.0-beta.4", 1, "the next one is -beta.3"),
                                      ("final", "1.1.0", 0, "--latest --verify-tag"), ("plus", "1.1.0+beta.1", 1, "a test version is 1.1.0-beta.1"), ("bare", "1.1.0-beta", 1, "1.2.0-beta.1"),
                                      ("old", "1.1.0-x.1", 1, "uses the old -<label>.<n> mark")):
        copy = rel_clone(origin, base / name)
        rel_commit(copy, version)
        expect(f"fix11 test version: {version}", r, code, "--repo", copy, *cfg, says=says)
    module = load_tool_240("release")
    text = "## 2.0.0\n\n- x\n\n## 2.0.0-beta.1\n\n- x\n\n## 1.0.0\n\n- x\n"
    check("fix11 test version: a test version does not stand in for the upgrade part of a major version", module.major_upgrade_problem(text, "2.0.0") is not None)
    common = load_tool_240("_common")
    check("fix11 test version: only these are test versions", [v for v in ("1.0.0", "1.0.0+cld.1", "1.0.0-cld.1", "1.0.0+rc.1", "1.0.0-rc.1", "v1.0.0-beta.2") if common.test_version(v)] == ["1.0.0-rc.1", "v1.0.0-beta.2"])


def test_fix11_evidence_nobody_read_is_no_ok(tmp):
    """B-7: dw.py done brings the evidence folder by itself; evidence that is gone is not checked, and that is never OK."""
    root = tmp / "fix11_proof"
    order = "# WO-001 x\nWORK_LEVEL: Lite\nSCOPE:\n- a.txt\n\n| ID | 類型 | 條件 |\n|---|---|---|\n| AC-1 | AUTO | works |\n"
    report = "RESULT: PASS\n\n| ID | 實際 | 證據 | 狀態 |\n|---|---|---|---|\n| AC-1 | works | e1.json | PASS |\n"
    f502_write(root, {"DIRECTOR/director_work.json": '{"schema_version": 1}', "DIRECTOR/orders/WO-001.md": order, "DIRECTOR/reports/WO-001.md": report, "a.txt": "x\n", "DIRECTOR/evidence/WO-001/e1.json": "{}"})
    entry, files = load_tool_240("dw"), (root / "DIRECTOR/reports/WO-001.md", root / "DIRECTOR/orders/WO-001.md")
    find = lambda: entry.evidence_of(*map(str, files), root / "DIRECTOR", root)  # noqa: E731
    done = lambda: run("dw.py", "done", *files, "--repo", root)  # noqa: E731
    check("fix11 evidence: the folder is found below DIRECTOR/evidence", find() == (root / "DIRECTOR/evidence/WO-001").resolve(), find())
    code, out = done()
    check("fix11 evidence: it is read (an empty record is none)", code == 1 and "e1.json is not an evidence_record file" in out, out[:900])
    shutil.rmtree(root / "DIRECTOR/evidence")
    code, out = done()
    check("fix11 evidence: gone is named under what was not checked", "證據（報告寫的證據一個都找不到：e1.json）" in out.split("NOT_CHECKED dw done:")[-1], out[-900:])
    said = {"n": 0}

    def fake(row, repo, seconds):
        said["n"] += 1
        return (row[0], row[1], None, str(row[2])) if isinstance(row[2], entry.Skip) else (row[0], row[1], 0, "all: OK")
    real, stdout = entry.ask, sys.stdout
    try:
        entry.ask, sys.stdout = fake, io.TextIOWrapper(io.BytesIO(), encoding="utf-8", write_through=True)
        code = entry.main(["done", *map(str, files), "--repo", str(root)])
        out = sys.stdout.buffer.getvalue().decode("utf-8")
    finally:
        entry.ask, sys.stdout = real, stdout
    check("fix11 evidence: everything else fine, and still no OK", said["n"] and code == 2 and "DW done: OK" not in out, out[-600:])
    f502_write(root, {"DIRECTOR/reports/WO-001.md": report.replace("e1.json", "NONE").replace("| PASS |", "| FAIL |").replace("RESULT: PASS", "RESULT: FAIL")})
    check("fix11 evidence: a report that names none is not asked for a folder", find() is None, find())


def test_fix11_the_draft_names_what_is_left(tmp):
    """B-8: put-off work with an owner, an open to-do and an open question stand under what is not done yet."""
    ledger = load_tool_240("request_ledger")
    line = "- 球門網子要會動"
    register = ("## C. 待 PO 決定\n| ID | 開立時間 | 問題 | 建議 | 狀態 |\n|---|---|---|---|---|\n| OD-01 | | | | open |\n| OD-02 | 2026-01-01 | 要不要雨天 | 要 | open |\n| OD-03 | 2026-01-01 | 用哪個字型 | A | closed |\n\n"
                "## D. 總待辦\n| ID | 開立時間 | 待辦 | 來源 | 負責 | 狀態 | 理由 |\n|---|---|---|---|---|---|---|\n| TODO-01 | | | | | open | |\n| TODO-02 | 2026-01-01 | 補音效 | PO-1 | 甲 | open | |\n| TODO-03 | 2026-01-01 | 換皮膚 | PO-1 | 甲 | done | |\n")
    page = "# x\n\n## 未關閉\n\nID: OD-04\nCREATED: 2026-01-01 10:00\nSTATUS: open\nQUESTION: 開場要不要音樂\n\n## 已關閉\n"
    table = f"| 代號 | 清單 | 內容 | 結果 | 依據 | 負責 | 叫醒 |\n|---|---|---|---|---|---|---|\n| {ledger.later_key(line)} | BACKLOG.md | 球門網子要會動 | 有主 | DD-9 | 乙 | 2099-01-01 |\n"
    asks = "| 編號 | 要求 | 在成品裡怎麼看到 | 狀態 | 證據 | 負責人 | 期限 |\n|---|---|---|---|---|---|---|\n| RQ-1 | 光影 | 近拍 | 已生效 | v1 | 甲 | |\n"
    root = tmp / "fix11_left"
    f502_write(root, {"DIRECTOR/director_work.json": json.dumps({"schema_version": 1, "requests": {"later_lists": ["BACKLOG.md"]}}), "DIRECTOR/DECISION_REGISTER.md": register, "DIRECTOR/PO_PENDING.md": page,
                      "DIRECTOR/LATER.md": table, "DIRECTOR/REQUESTS.md": asks, "BACKLOG.md": line + "\n"})
    code, draft = run("request_ledger.py", "handover", "--director", root / "DIRECTOR")
    left = draft.split("## 還有什麼沒做")[1]
    check("fix11 draft: all four are there", code == 0 and all(x in left for x in ("球門網子要會動", "負責：乙", "TODO-02 補音效", "OD-02 要不要雨天", "OD-04 開場要不要音樂")) and "沒有。" not in left, left)
    check("fix11 draft: what is closed and the empty sample rows are not", not any(x in left for x in ("TODO-01", "TODO-03", "OD-01", "OD-03")), left)
    file = root / "DIRECTOR/message.md"
    file.write_text(draft, encoding="utf-8")
    code, out = run("gate_check.py", "--po-message", file)
    check("fix11 draft: it passes the check of messages", code == 0, out)


def test_fix11_the_first_order_finds_its_tables(tmp):
    """B-9, B-10: a table the install made and nobody has filled yet is no failure; a project whose records came after the install gets
    its tables when the first order goes out."""
    root = tmp / "fix11_first"
    f502_write(root, {"DIRECTOR/director_work.json": '{"schema_version": 1}', "DIRECTOR/orders/WO-001.md": "# WO-001 x\nWORK_LEVEL: Lite\nSCOPE:\n- a.txt\n", "a.txt": "x\n"})
    subprocess.run(["git", "init", "-q", str(root)], check=True)
    names = [root / "DIRECTOR" / n for n in ("ANTI_REPEAT_INDEX.md", "KNOWN_ISSUES.md", "REQUESTS.md")]
    order = root / "DIRECTOR/orders/WO-001.md"
    run("dw.py", "dispatch", order, "--repo", root, "--dry-run")
    check("fix11 first order: a dry run makes nothing", not any(n.exists() for n in names))
    code, out = run("dw.py", "dispatch", order, "--repo", root)
    check("fix11 first order: the three tables are made and looked at", all(n.is_file() for n in names) and "沒有 ANTI_REPEAT_INDEX.md" not in out and "沒有 KNOWN_ISSUES.md" not in out and "PAPER_MADE" in out, out)
    code, out = run("gate_check.py", "--papers", root / "DIRECTOR")
    check("fix11 first order: empty is no failure", code == 0 and "還是空的" in out, out)
    code, out = run("dw.py", "list", "--repo", root)
    check("fix11 first order: list has nothing to do", "TODO dw list" not in out, out)
    before = [n.read_bytes() for n in names]
    run("dispatch_check.py", "--order", order)
    check("fix11 first order: a table that is there is left alone", before == [n.read_bytes() for n in names])
    for name in names:
        name.unlink()
    run("dispatch_check.py", "--order", order)
    check("fix11 first order: the order check makes them too", all(n.is_file() for n in names))
    log = root / "DIRECTOR/DIRECTOR_LOG.md"
    log.write_text("DISPATCH WO-000 rev=1 sha=" + "a" * 64 + "\n", encoding="utf-8")
    names[0].rename(root / "gone.md")
    code, out = run("dw.py", "dispatch", order, "--repo", root)
    check("fix11 first order: a table that got lost later is named, not replaced", not names[0].exists() and "沒有 ANTI_REPEAT_INDEX.md" in out, out)
    ledger = root / "DIRECTOR/KNOWN_ISSUES.md"
    text = ledger.read_text(encoding="utf-8")
    for what, own in (("rows under other columns", "| 名稱 | 說明 |\n|---|---|\n| a | b |\n"), ("both", text + "\n| 名稱 | 說明 |\n|---|---|\n| a | b |\n"), ("an empty table of another form", "| 名稱 | 說明 |\n|---|---|\n")):
        ledger.write_text(own, encoding="utf-8")
        code, out = run("gate_check.py", "--papers", root / "DIRECTOR")
        check(f"fix11 first order: {what} still fails", code == 1 and "PAPER_NOT_READ" in out, out)


def test_fix11_a_sample_run_takes_no_reminder(tmp):
    """B-12: a hook run by setup or doctor on a sample gets no reminder that waits for the conversation, so the hook test does not fail on
    it and the reminder is still there for the conversation."""
    hints, root = load_tool_240("rule_hints"), tmp / "fix11_sample"
    f502_write(root, {"DIRECTOR/director_work.json": json.dumps({"schema_version": 1, "language": {"user": "zh-Hant-TW"}})})
    call = {"hook_event_name": "PreToolUse", "tool_name": "Agent", "tool_input": {"prompt": "Look at the code and tell what it does. " * 5}, "session_id": "s", "cwd": str(root)}
    was = os.environ.pop("DW_HOOK_SAMPLE", None)
    try:
        os.environ["DW_HOOK_SAMPLE"] = "1"
        sample = hints.hook_lines("PreToolUse", call, root, state_dir=root / ".s")
        del os.environ["DW_HOOK_SAMPLE"]
        real = hints.hook_lines("PreToolUse", call, root, state_dir=root / ".s")
    finally:
        os.environ.pop("DW_HOOK_SAMPLE", None)
        if was is not None:
            os.environ["DW_HOOK_SAMPLE"] = was
    check("fix11 sample: no line for the sample, the line for the conversation", sample == [] and any("H-182" in line for line in real), (sample, real))


def test_fix11_the_next_lines_are_all_there_is_to_do(tmp):
    """B-13: an upgrade prints the platform's own command after the base's, ready to run; without the field nothing more, with a wrong one it is said."""
    spec = importlib.util.spec_from_file_location("fix11_b3b", TOOLS / "selftests" / "test_b3b_upgrade.py")
    b3b = importlib.util.module_from_spec(spec)
    vars(b3b).update({k: v for k, v in check.__globals__.items() if not k.startswith(("__", "test_"))})
    spec.loader.exec_module(b3b)
    for name, field, want in (("none", None, 0), ("own", "adapters/other/setup.py apply", 1), ("not there", "adapters/other/gone.py", 0)):
        repo, tools, _, new = b3b.b3b_project(tmp / ("next_" + name.replace(" ", "")))
        f502_write(new, {"adapters/other/setup.py": "", "adapters/other/VARIANT.json": json.dumps({"setup_command": field} if field else {})})
        code, out = b3b.b3b_run({}, "install", "--rules", new, "--to", tools, "--execute")
        lines = [x for x in out.splitlines() if x.startswith("NEXT 再換")]
        check(f"fix11 next: {name}", code == 0 and len(lines) == want and all(x.endswith(f'"{(new / "adapters/other/setup.py").as_posix()}" apply --repo "{repo.resolve().as_posix()}" --tools "{tools.resolve().as_posix()}"') for x in lines), lines or out[-600:])
        check(f"fix11 next: {name}: a wrong field is said", ("setup_command is written" in out) == (name == "not there"), out[-600:])


def test_fix11_small_things_that_looked_wrong(tmp):
    """B-14, B-15, B-16, B-18: the project's own limit of the state file, what a switched-off reminder is about, no pin without a page, and
    `later` names the rows `check` complains about."""
    root = tmp / "fix11_small"
    line = "- 球門網子要會動"
    key = load_tool_240("request_ledger").later_key(line)
    f502_write(root, {"DIRECTOR/director_work.json": json.dumps({"schema_version": 1, "resume": {"max_bytes": 40960}, "runtime": {"hints": {"off": ["H-182"]}}, "requests": {"later_lists": ["BACKLOG.md"]}}),
                      "DIRECTOR/RESUME_STATE.md": "# R\n" + "- 一行紀錄\n" * 1800, "BACKLOG.md": line + "\n", "DIRECTOR/DIRECTOR_STATE.md": "# S\nUPDATED: 2026-01-01 10:00\nPO_PAGE_URL: NONE reason=沒有網頁\n## 專案概況\n## 各工作線狀態\n## 下一步\n",
                      "DIRECTOR/LATER.md": f"| 代號 | 清單 | 內容 | 結果 | 依據 | 負責 | 叫醒 |\n|---|---|---|---|---|---|---|\n| {key} | BACKLOG.md | 球門網子要會動 | 有主 | | 乙 | 之後 |\n"})
    config = root / "DIRECTOR/director_work.json"
    look = lambda: run("stop_gate.py", "leftovers", "--config", config)[1]  # noqa: E731
    check("fix11 small: the project's own limit of the state file holds", (root / "DIRECTOR/RESUME_STATE.md").stat().st_size > 20480 and "RESUME_BIG" not in look(), look())
    config.write_text(config.read_text(encoding="utf-8").replace("40960", "20480"), encoding="utf-8")
    check("fix11 small: over that limit it is still said", "RESUME_BIG" in look(), look())
    asks = {q["key"]: q["ask"] for q in load_tool_240("migrate_check").questions(root / "DIRECTOR", config)}
    check("fix11 small: a reminder is named by what it is about", "子代理" in asks.get("hints:H-182", ""), asks)
    code, out = run("migrate_check.py", "--project", root)
    check("fix11 small: no page, so nothing to pin", "PO_PAGE_PINNED" not in out, out[-600:])
    code, out = run("request_ledger.py", "later", "--director", root / "DIRECTOR")
    check("fix11 small: later names the row that lacks a cell", "items=0 unfinished=1" in out and "沒寫看得到的叫醒時機" in out and key in out, out)


def test_fix11_a_base_of_head_becomes_a_commit(tmp):
    """B-17: `BASE_REF = HEAD` compares a committed change with itself; the order gets the number of the commit when it goes out."""
    root = tmp / "fix11_head"
    text = "# WO-001 x\nBASE_REF = HEAD（現在）\nSCOPE:\n- a.txt\nFORBIDDEN:\n- /b.txt\n"
    f502_write(root, {"DIRECTOR/director_work.json": '{"schema_version": 1}', "DIRECTOR/DIRECTOR_LOG.md": "# log\n", "DIRECTOR/orders/WO-001.md": text, "a.txt": "x\n"})
    git = lambda *a: subprocess.run(["git", "-C", str(root), "-c", "user.name=t", "-c", "user.email=t@example.invalid", *a], capture_output=True, encoding="utf-8").stdout.strip()  # noqa: E731
    order, tool = root / "DIRECTOR/orders/WO-001.md", load_tool_240("have_it")
    git("init", "-q")
    check("fix11 base: no commit yet is said", "還沒有任何提交" in (tool.pin_base(order) or "") and order.read_text(encoding="utf-8") == text)
    git("add", "-A"), git("commit", "-qm", "a")
    head = git("rev-parse", "HEAD")
    code, out = run("dw.py", "dispatch", order, "--repo", root)
    now = order.read_text(encoding="utf-8")
    check("fix11 base: the commit stands in the order", f"BASE_REF = {head}（現在）" in now and "BASE_PINNED" in out, now)
    check("fix11 base: the hash printed is the one of the changed order", load_tool_240("gate_check").order_hash(order.read_bytes()) in out, out)
    (root / "b.txt").write_text("out of scope\n", encoding="utf-8")
    git("add", "-A"), git("commit", "-qm", "b")
    code, out = run("scope_check.py", "--order", order, "--repo", root)
    check("fix11 base: a committed change out of scope is seen", code == 1 and "b.txt" in out, out)
    order.write_text(text, encoding="utf-8")
    code, out = run("scope_check.py", "--order", order, "--repo", root)
    check("fix11 base: a base of HEAD is said at the hand-in", "BASE_IS_HEAD" in out, out)
    (root / "DIRECTOR/DIRECTOR_LOG.md").write_text("DISPATCH WO-001 rev=1 sha=" + "a" * 64 + "\n", encoding="utf-8")
    check("fix11 base: an order that went out is not changed", "已經派出" in tool.pin_base(order) and order.read_text(encoding="utf-8") == text)
    order.write_text(text.replace("HEAD（現在）", "origin/main @ abc1234"), encoding="utf-8")
    check("fix11 base: a base with a number is left alone", tool.pin_base(order) is None)

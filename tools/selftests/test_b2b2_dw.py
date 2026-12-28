"""6.0.0 乙2b2 one way in: tools/dw.py (KI-386, KI-405)."""


def b2b2_dw(root, *args):
    done = subprocess.run([sys.executable, "-I", "-X", "utf8", str(TOOLS / "dw.py"), *map(str, args), "--repo", str(root)], capture_output=True,
                          encoding="utf-8", cwd=root)
    return done.returncode, done.stdout + done.stderr


def test_b2b2_one_way_in(tmp):
    """KI-386: eight words, each runs the tools of its moment, says first what is due, ends the same way and names what it did not look at."""
    root = tmp / "way_in"
    day = (datetime.date.today() - datetime.timedelta(days=30)).isoformat()
    f502_write(root, {"DIRECTOR/director_work.json": '{"schema_version": 1}', "DIRECTOR/RESUME_STATE.md": "# R\n做到哪：做到第三步\n",
                      "DIRECTOR/DIRECTOR_LOG.md": f"DISPATCH WO-9 rev=1 sha={'a' * 64} | ACK_BY={day}T00:00:00+08:00\n", "DIRECTOR/orders/WO-1.md": "# WO-1 x\n",
                      "a.txt": "x\n"})
    entry = load_tool_240("dw")
    text = (TOOLS / "dw.py").read_text(encoding="utf-8")
    words = re.search(r'choices=\[(.*?)\]', text).group(1).replace('"', "").split(", ")
    check("b2b2 386 eight words", words == ["start", "dispatch", "list", "done", "health", "usage", "pretest", "have"], str(words))
    for word in words:
        files = {"dispatch": [root / "DIRECTOR/orders/WO-1.md"], "done": [root / "r.md", root / "DIRECTOR/orders/WO-1.md"]}.get(word, [])
        code, out = b2b2_dw(root, word, *files, "--dry-run")
        named = re.findall(r"(\w+)\.py", out)
        check(f"b2b2 386 {word}: every tool it names is there", code == 0 and all((TOOLS / f"{n}.py").is_file() for n in named), out[-500:])
        rows = entry.plan(word, [str(f) for f in files], root, root / "DIRECTOR", root / "DIRECTOR/director_work.json", 7)
        for _, tool, args in rows:  # the options it uses are options the tool has
            if tool and not isinstance(args, entry.Skip):
                shown = subprocess.run([sys.executable, "-I", "-X", "utf8", str(TOOLS / f"{tool}.py"), *(["report"] if tool == "poll_hint" else []), "--help"],
                                       capture_output=True, encoding="utf-8").stdout
                wrong = [a for a in args if a.startswith("--") and a not in shown]
                check(f"b2b2 386 {word}: {tool} has these options", not wrong, str(wrong))
    code, out = b2b2_dw(root, "start")
    last = out.strip().splitlines()
    check("b2b2 386 what is due comes first", "DUE_ACK WO-9" in last[0], out[:600])
    check("b2b2 386 the state is shown", "做到第三步" in out, out[-900:])
    check("b2b2 386 the same end everywhere", any(line.startswith("CHECKED dw start: 4 項") and "、換手、" in line for line in last) and re.match(
        r"DW start: TODO ran=4 not_checked=\d+ todo=\d+$", last[-1]) and code == 1, "\n".join(last[-4:]))
    check("b2b2 405 no hook is wired: said, with what that means", "GUARDS 接了：" in out and "沒接：" in out, out[-900:]) if not entry.wiring(root, None)[0] else None
    code, out = b2b2_dw(root, "list")
    check("b2b2 386 what is not there is not checked, with the reason", "NOT_CHECKED dw list:" in out and "沒有 KNOWN_ISSUES.md" in out and "沒有 PLAN.md" in out, out[-700:])
    (tmp / "nowhere_dw").mkdir()
    code, out = b2b2_dw(tmp / "nowhere_dw", "list")
    check("b2b2 386 no project is no pass", code == 2 and "NOT_CHECKED" in out, out[-300:])
    check("b2b2 386 done needs two files", b2b2_dw(root, "done", "a.txt")[0] == 2)


def test_b2b2_one_broken_tool_does_not_stop_the_rest(tmp):
    """KI-386: a tool that breaks, is missing or takes too long is named as not checked, and the others still run; pretest runs only what is set up."""
    root, tools = tmp / "broken_way", tmp / "broken_tools"
    f502_write(root, {"DIRECTOR/director_work.json": json.dumps({"schema_version": 1, "pretest": {
        "own ok": {"cmd": ["{python}", "-c", "print('fine')"]}, "own bad": {"cmd": ["{python}", "-c", "print('FAIL x'); raise SystemExit(1)"]}}}),
        "DIRECTOR/DIRECTOR_LOG.md": "# log\n", "DIRECTOR/RESUME_STATE.md": "# R\n做到哪：x\n"})
    shutil.copytree(TOOLS, tools, ignore=shutil.ignore_patterns("__pycache__", "selftest*", "samples"))
    (tools / "request_ledger.py").write_text("raise ValueError('broken')\n", encoding="utf-8")
    ask = lambda *args: subprocess.run([sys.executable, "-I", "-X", "utf8", str(tools / "dw.py"), *args, "--repo", str(root)], capture_output=True, encoding="utf-8")  # noqa: E731
    slow = lambda argv: 9 if "stop_gate.py" in str(argv) else 0  # noqa: E731 - seconds this tool takes; the others are waited for, however busy the computer is
    with own_clock(slow):
        done = ask("start", "--timeout", "8")
    end = done.stdout.strip().splitlines()[-1]
    check("b2b2 386 a broken one and a slow one are named, the third ran", "做到哪：x" in done.stdout and "要求和到期的事（" in done.stdout
          and "沒收尾的工作（超過 8 秒）" in done.stdout and "NOT_CHECKED ran=2" in end and "2 項：接續檔、換手\n" in done.stdout and done.returncode == 2, done.stdout[-900:] + done.stderr[-300:])
    text = (tools / "dw.py").read_text(encoding="utf-8")
    check("b2b2 386 the line the mutation changes is there", text.count("timeout=seconds, cwd=repo") == 1)
    (tools / "dw.py").write_text(text.replace("timeout=seconds, cwd=repo", "cwd=repo"), encoding="utf-8")
    with own_clock(slow):
        killed("b2b2 386 a slow tool is waited for", "超過 8 秒" not in ask("start", "--timeout", "8").stdout)
    (tools / "dw.py").write_text(text, encoding="utf-8")
    done = ask("pretest")
    check("b2b2 386 pretest: what is set up runs, the rest is not checked", "== own ok" in done.stdout and "TODO dw pretest: 1 own bad" in done.stdout
          and "hash_check（專案沒有設定）" in done.stdout and done.returncode == 1, done.stdout[-900:])

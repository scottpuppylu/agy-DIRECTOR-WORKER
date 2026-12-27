"""6.0.0: faults found while the version for a platform without hooks was built: a default of its own, its way back, the folder an upgrade keeps, a platform
with no hook file, a list of files in one delete, checks of its own, asking before doing, and conversations in another form."""


def fix9_load(tools, *names):
    out = []
    for name in names:
        spec = importlib.util.spec_from_file_location(f"fix9_{name}", tools / f"{name}.py")
        out.append(importlib.util.module_from_spec(spec))
        spec.loader.exec_module(out[-1])
    return out


def fix9_beside(name):
    """The helpers of another file of this folder, loaded with the names of selftest.py as the suite does it."""
    spec = importlib.util.spec_from_file_location(f"fix9_{name}", TOOLS / "selftests" / f"{name}.py")
    module = importlib.util.module_from_spec(spec)
    vars(module).update({k: v for k, v in check.__globals__.items() if not k.startswith(("__", "test_"))})
    spec.loader.exec_module(module)
    return module


def fix9_pack(folder, variant, **files):
    """The tools beside one platform folder with this VARIANT.json; -> the tools folder."""
    shutil.copytree(TOOLS, folder / "tools", ignore=shutil.ignore_patterns("selftest*", "samples", "__pycache__"))
    f502_write(folder, {"adapters/other/VARIANT.json": json.dumps(variant), **files})
    return folder / "tools"


def test_fix9_the_words_group_on_a_platform_with_another_default(tmp):
    """The group of KI-408 asks what light below standard needs; it sets that itself, so it holds in a platform version whose default is light."""
    here, before = check.__globals__, len(failures)
    load, change = here["load_tool_240"], here["mutant"]

    def light(module):
        if hasattr(module, "DEFAULT_STRENGTH"):
            module.DEFAULT_STRENGTH = "light"
        return module
    try:
        here.update(load_tool_240=lambda name: light(load(name)), mutant=lambda *a, **k: light(change(*a, **k)))
        (tmp / "fix9light").mkdir()
        here["test_ki_408_the_words_go_to_the_model"](tmp / "fix9light")
        failed = failures[before:]
    except Exception as error:  # noqa: BLE001 - the group itself broke
        failed = [f"{type(error).__name__}: {error}"]
    finally:
        here.update(load_tool_240=load, mutant=change)
    del failures[before:]
    check("fix9 default: the group passes where the default is light", failed == [], failed[:2])


def test_fix9_the_way_back_of_a_platform(tmp):
    """rollback_command in VARIANT.json is the line an upgrade prints for going back; without it, or with one that cannot be used, install.py rollback."""
    b3b = fix9_beside("test_b3b_upgrade")
    for name, field, want in (("none", None, "tools/install.py"), ("own", "adapters/other/setup.py rollback", "adapters/other/setup.py"), ("not there", "adapters/other/gone.py", "tools/install.py")):
        repo, tools, _, new = b3b.b3b_project(tmp / name.replace(" ", ""))
        f502_write(new, {"adapters/other/setup.py": "", "adapters/other/VARIANT.json": json.dumps({"rollback_command": field} if field else {})})
        code, out = b3b.b3b_run({}, "install", "--rules", new, "--to", tools, "--execute")
        line = next((x for x in out.splitlines() if x.startswith("~ BACK")), "")
        folder = tools.parent if name == "own" else tools
        check(f"fix9 way back: {name}: the line", code == 0 and line.endswith(f'"{(new / want).as_posix()}" rollback --to "{folder.as_posix()}" --version 5.1.0 --execute'), line or out[-500:])
        check(f"fix9 way back: {name}: what is wrong with the field is said", ("NOT_CHECKED" in out and "rollback_command is written" in out) == (name == "not there"), out[-700:])


def test_fix9_a_backup_folder_is_no_platform(tmp):
    """The folder adapters/NAME.bak-... that an upgrade keeps is no second platform for any tool that looks through adapters/."""
    guard = 'BLOCK_RULES = [\n    {"id": "OTHER_X"},\n]\n'
    files = {"other.py": guard, "EFFORT_TABLE_X.json": '{"dev": ["high"]}', "RULES_REGISTRY.json": "{}", "REGRESSIONS.json": '{"tests": []}', "BASE_SYNC.json": "{}", "selftest_other.py": "def test_old_one():\n    pass\n",
             "VARIANT.json": "{}", "clean_up.py": "x = 1\n"}
    top = tmp / "fix9bak"
    ids = json.loads((TOOLS / "RULE_IDS.json").read_text(encoding="utf-8"))
    ids["variants"]["other"] = {"prefix": "OTHER"}
    f502_write(top, {"tools/RULE_IDS.json": json.dumps(ids), **{f"adapters/other/{n}": t for n, t in files.items()}})
    rules, dispatch, sync, regress, known, stock = (load_tool_240(n) for n in ("rules_registry", "dispatch_check", "base_sync_check", "regress_all", "known_issues_check", "check_inventory"))

    def look():
        try:
            table = dispatch.adapter_table(top).parent.name
        except ValueError as error:
            table = str(error)
        try:
            synced = sync.find_registry(top).parent.name
        except sync.CannotRun as error:
            synced = str(error)
        return {"ids": rules.id_problems(top), "registries": len(rules.registry_files(top)), "effort": table, "sync": synced, "test": regress.elsewhere(top, None, "test_old_one"),
                "names": sorted(rules.suite_tests(top)), "stock": sorted(r["name"] for r in stock.the_map(top)[0])}
    one = look()
    f502_write(top, {f"adapters/other.bak-6.0.0-20261222/{n}": t.replace("test_old_one", "test_gone") for n, t in files.items()})
    two = look()
    check("fix9 backup: every tool sees what it saw before the upgrade", one == two and one["ids"] == [] and one["effort"] == "other", {k: (one[k], two[k]) for k in one if one[k] != two[k]})
    check("fix9 backup: a test that is only in the backup is no test", "test_gone" not in rules.suite_tests(top) | known.test_names(None, [top])[0])
    f502_write(top, {"adapters/second/other.py": guard, "adapters/second/EFFORT_TABLE_X.json": "{}"})
    three = look()
    check("fix9 backup: a real second platform is still told", any("adapters/second" in p for p in three["ids"]) and "2 adapters" in three["effort"], three)


def test_fix9_a_platform_without_a_hook_file(tmp):
    """"hook_files": {"none": WHY} says that a platform has no hook file: nothing passes for connected, and the health check and the way back say that nothing was looked
    at. An empty list or an empty reason stays an error."""
    repo = tmp / "fix9repo"
    claude = {"hooks": {"PreToolUse": [{"hooks": [{"command": "python DIRECTOR/tools/safe_hook_guard.py"}]}]}}
    f502_write(repo, {"DIRECTOR/director_work.json": "{}", ".claude/settings.json": json.dumps(claude)})
    subprocess.run(["git", "init", "-q", str(repo)], check=True, capture_output=True)
    tools = fix9_pack(tmp / "fix9none", {"hook_files": {"none": "只有推送前的檢查"}})
    dw, install, info = fix9_load(tools, "dw", "install", "variant_info")
    have, missing = dw.wiring(repo, None)
    check("fix9 no hook file: nothing passes for connected, also not the settings of Claude Code", have == {} and "hook_guard" in missing, (have, missing))
    back = install.platform_hooks([repo])
    check("fix9 no hook file: going back says that none was looked at", len(back) == 1 and "只有推送前的檢查" in back[0] and "none was looked at" in back[0] and install.no_stop_check(repo / "DIRECTOR" / "tools", repo) == [], back)
    dw.plan = lambda *_a, **_k: []
    code, said = p520_main(dw, ["health", "--repo", repo])
    check("fix9 no hook file: the health check says what it did not look at and is no pass", code == 2 and "這個平台沒有掛鉤檔：只有推送前的檢查" in said and "掛鉤檔：平台版寫明沒有" in said
          and "NOT_CHECKED ran=0" in said, said)
    for value in ({"files": []}, {"none": ""}, {"none": " "}, {"none": "x", "files": []}, []):
        (tools.parent / "adapters/other/VARIANT.json").write_text(json.dumps({"hook_files": value}), encoding="utf-8")
        try:
            got = info.hook_files()
        except ValueError as error:
            got = str(error)
        check(f"fix9 no hook file: {json.dumps(value)} is not a way to say it", "hook_files is written" in str(got) and info.no_hook_file() == "", got)


# a.txt, b.txt and `e,f.txt` are in no commit; t1.txt, t2.txt are, unchanged; none.txt is not there
FIX9_ASKED = [f"{name} {rest}" for name in ("Remove-Item", "ri", "del", "rd", "rm", "erase", "rmdir") for rest in ("a.txt,b.txt", "t1.txt,a.txt")] + [
    "Remove-Item a.txt", "Remove-Item 'a.txt','b.txt'", 'Remove-Item "a.txt","b.txt"', "Remove-Item a.txt, t1.txt", "Remove-Item a.txt , t1.txt", "Remove-Item -LiteralPath a.txt,b.txt", "Remove-Item -LiteralPath:a.txt,b.txt",
    "Remove-Item -Path 'a.txt','b.txt' -Force", "Remove-Item t1.txt,a.txt -ea 0", "Remove-Item @('a.txt','b.txt')", "Remove-Item @('a.txt')", "Remove-Item -LiteralPath @('t1.txt', 'a.txt')", "Remove-Item ('a.txt','b.txt')",
    "'a.txt','b.txt' | Remove-Item", "'a.txt','b.txt' | % { Remove-Item $_ }", "Get-ChildItem *.txt | ri", "Remove-Item none.txt; 'a.txt' | Remove-Item", "foreach ($f in 'a.txt','b.txt') { Remove-Item $f }",
    "$f = 'a.txt','b.txt'; Remove-Item $f", "$f = 'a.txt'; Remove-Item $f", "$f = 't1.txt'; Remove-Item $f,a.txt", "Remove-Item @p", "Remove-Item $PWD/a.txt,$PWD/b.txt", "Remove-Item [ab].txt", "Remove-Item 'e,f.txt'", "Remove-Item a.txt,\n b.txt", "Remove-Item t1.txt,\na.txt",
    "& Remove-Item a.txt,b.txt", "powershell -Command \"Remove-Item a.txt,b.txt\"", "cmd /c del a.txt,b.txt", "cmd /c \"del t1.txt=a.txt\"", "python -c \"import os; os.remove('e,f.txt')\""]
FIX9_ASKED_BASH = ["rm t1.txt a.txt", "rm e,f.txt", "rm [ab].txt", "pwsh -c 'Remove-Item a.txt,b.txt'", "cmd //c del a.txt,b.txt", "cmd /c 'del a.txt,b.txt'", "rm none.txt; echo a.txt | xargs rm"]
FIX9_QUIET = ["Remove-Item t1.txt,t2.txt", "Remove-Item 't1.txt', 't2.txt'", "ri -LiteralPath t1.txt,t2.txt", "ri -LiteralPath:t1.txt,t2.txt", "Remove-Item @('t1.txt','t2.txt') -Force", "Remove-Item none.txt,none2.txt",
              "Remove-Item none.txt, t1.txt -ea 0", "Remove-Item 'none,x.txt'", "cmd /c del t1.txt,t2.txt", "$f = 't1.txt'; Remove-Item $f", "$f = 'none.txt'; if (Test-Path $f) { Remove-Item -LiteralPath $f -Force }", "Write-Output 'Remove-Item a.txt,b.txt'", "Get-Content a.txt,b.txt", "Copy-Item a.txt,b.txt sub", "Remove-Item Env:FOO"]
FIX9_QUIET_BASH = ["rm t1.txt t2.txt", "rm none.txt", "echo 'Remove-Item a.txt,b.txt'", "git rm --cached t1.txt"]


def test_fix9_a_list_of_files_is_asked_like_one(tmp):
    """A delete that takes several files in one word (a,b), an array, a pipe or a loop is asked about first like the delete of one; what can be had again is not; his
    yes covers exactly the names of the list; files this conversation made are not asked about, one or many."""
    k = Ki299(tmp / "fix9list") if (tmp / "fix9list").mkdir() is None else None
    git = lambda *a: subprocess.run(["git", "-c", "user.name=t", "-c", "user.email=t@example.invalid", *a], cwd=k.repo, check=True, capture_output=True)  # noqa: E731
    f502_write(k.repo, {"t1.txt": "1", "t2.txt": "2"})
    git("add", "."), git("commit", "-q", "-m", "t")
    f502_write(k.repo, {"a.txt": "a", "b.txt": "b", "e,f.txt": "e"})
    guard, hi, fix8 = load_tool_240("hook_guard"), [k.user("嗨")], fix9_beside("test_fix8_base")
    ask = lambda c, tool="PowerShell", lines=hi: guard.asks_first(k.call(lines, c, tool), profile="director")  # noqa: E731
    wrong = [c for c in FIX9_ASKED if not ask(c)] + [c for c in FIX9_ASKED_BASH if not ask(c, "Bash")]
    check(f"fix9 list: {len(FIX9_ASKED) + len(FIX9_ASKED_BASH)} deletes of something that is gone then are asked about", wrong == [], wrong)
    wrong = [c for c in FIX9_QUIET if ask(c)] + [c for c in FIX9_QUIET_BASH if ask(c, "Bash")]
    check(f"fix9 list: {len(FIX9_QUIET) + len(FIX9_QUIET_BASH)} lines that lose nothing are not", wrong == [], wrong)
    yes = [k.user("a.txt 和 b.txt 可以刪")]
    guard.load_consent = lambda: k.consent
    for line in ("Remove-Item a.txt,b.txt", "Remove-Item 'a.txt', 'b.txt'", "Remove-Item -LiteralPath:a.txt,b.txt", "del a.txt,b.txt"):
        printed = fix8.fix8_printed(ask(line)[2])
        check(f"fix9 list: {line}: the text prints the line that records it", len(printed) == 1, ask(line))
        why = k.grant(yes, "x", consent=types.SimpleNamespace(NoConsent=k.consent.NoConsent, grant=lambda m, _w, *a, **more: k.consent.grant(m, fix8.fix8_words(k.consent, shlex.split(printed[0])), *a, **more)))
        check(f"fix9 list: {line}: he named both, so it goes", why == "" and ask(line, lines=yes) is None, (why, ask(line, lines=yes)))
        check(f"fix9 list: {line}: a third file is not in it", ask("Remove-Item a.txt,b.txt,'e,f.txt'", lines=yes) is not None)
        check(f"fix9 list: {line}: the line that goes on takes more than its names", ask("Remove-Item a.txt,\n'e,f.txt'", lines=yes) is not None)
    said = k.grant([k.user("a.txt 可以刪")], "Remove-Item a.txt,b.txt")
    check("fix9 list: a name he did not say is refused", "b.txt" in said and "刪除要點名" in said, said)
    k.forget()
    own = Ki298(tmp / "fix9own")
    for line in FIX9_OWN:
        got = guard.asks_first(own.call(line, tool="PowerShell"), profile="worker")
        check(f"fix9 list: {line}: made here a moment ago, not asked", got is None, got)
    for line in ("Remove-Item own_1.txt,late.txt", "Remove-Item over.txt,own_1.txt"):
        check(f"fix9 list: {line}: one of them somebody else's: asked", guard.asks_first(own.call(line, tool="PowerShell"), profile="worker") is not None)


FIX9_OWN = ("Remove-Item own_1.txt", "Remove-Item own_1.txt,own_2.txt", "Remove-Item @('own_1.txt','own_2.txt')")


FIX9_READER = '''def spoken(entry):
    return {"id": entry["key"], "text": entry["said"], "sure": True, "at": entry["when"]} if entry.get("by") == "person" else None
def id_of(entry):
    return entry.get("key")
MORE
'''
FIX9_CALLS = '''def calls_of(entry):
    if entry.get("by") == "model" and "ran" in entry:
        return [{"id": entry["key"], "name": "shell", "input": {"command": entry["ran"]}}]
    if entry.get("by") == "tool":
        return [{"id": entry["of"], "text": entry["out"], "failed": entry["bad"], "at": entry["when"]}]
    return []
'''


def fix9_run(ident, line, said, now):
    """The lines a run leaves in a conversation of FIX9_CALLS."""
    return [{"key": ident, "by": "model", "when": now, "ran": line}, {"key": ident + "x", "by": "tool", "when": now, "of": ident, "out": said, "bad": False}]


def test_fix9_a_platforms_checks_of_words(tmp):
    """read_and_go in VARIANT.json adds the names of a platform's own checks that stop at words; a name nobody knows, or one of the base with another meaning, lets nothing go."""
    top = tmp / "fix9top"
    top.mkdir()
    tools = fix9_pack(tmp / "fix9words", {"read_and_go": {"other_talk": "平台自己的字句檢查"}})
    runtime, consent = fix9_load(tools, "_runtime", "consent")
    left, said = runtime.director_read("other_talk", top, ["TALK_X: 這一句"])
    key = re.search(r"J-[0-9a-f]{8}", "".join(said))
    check("fix9 words: a check of the platform can be read and let go", left == ["TALK_X: 這一句"] and key, said)
    code, out = p520_main(consent, ["judged", key.group(0) if key else "J-0", "同意", "--note", "這一句是在引用別人的話", "--cwd", str(top)])
    check("fix9 words: with one line why it goes, and the other one does not", code == 0 and runtime.director_read("other_talk", top, ["TALK_X: 這一句"])[0] == [] and runtime.director_read("other_talk", top, ["TALK_Y"])[0] == ["TALK_Y"], out)
    left, said = runtime.director_read("nobody_knows", top, ["Z"])
    check("fix9 words: a name nobody knows stays stopped and says so", left == ["Z"] and "記不了" in "".join(said), said)
    for field in ({"survey": "什麼都可以"}, {"Bad Name": "x"}, ["other_talk"], {"other_talk": ""}):
        (tools.parent / "adapters/other/VARIANT.json").write_text(json.dumps({"read_and_go": field}, ensure_ascii=False), encoding="utf-8")
        left, said = runtime.director_read("survey", top, ["Q"])
        check(f"fix9 words: {json.dumps(field, ensure_ascii=False)} lets nothing go", left == ["Q"] and "READ_AND_GO ValueError" in "".join(said), said)


def test_fix9_a_look_is_no_use(tmp):
    """A platform that asks before it does a thing says so (call["look"]): the look takes no use, the thing takes one, and one yes never does it twice."""
    push, tool = "git push origin main", "mcp__shop__send_mail"
    k = Ki299(tmp / "fix9look") if (tmp / "fix9look").mkdir() is None else None
    clock, yes = [0], [k.user("推 main，還有把信寄給甲")]
    base = datetime.datetime.now().astimezone()

    def fresh(words, **more):
        k.grant(yes, words, **more)
        return list(yes)

    def ask(lines, look=False, action=push, later=0):
        call = dict(k.call(lines, action), **({"look": True} if look else {}))
        return bool(k.consent.check(k.consent.resolve(shlex.split(action), str(k.repo)) if action == push else k.consent.tool_action(call, tool), call, base + datetime.timedelta(minutes=later))[0])
    ran = lambda command, name="Bash": dict(k.agent(command=command), message={"role": "assistant", "content": [{"type": "tool_use", "id": "x", "name": name, "input": {"command": command}}]})  # noqa: E731
    mine = f'python -I -X utf8 "{(TOOLS / "hook_guard.py").as_posix()}" --command "{push}"'
    for name, action, words, more in (("a push, --times 1", push, push, {"times": 1}), ("a tool", tool, tool, {})):
        lines = fresh(words, **more)
        check(f"fix9 look: {name}: asked, then done, then no more", [ask(lines, True, action), ask(lines, False, action), ask(lines, False, action), ask(lines, True, action)] == [True, True, False, False])
        lines = fresh(words, **more)
        check(f"fix9 look: {name}: without a look it is one use as before", [ask(lines, False, action), ask(lines, False, action)] == [True, False])
        lines = fresh(words, **more)
        got = [ask(lines, True, action), ask(lines + [ran(mine)], True, action), ask(lines + [ran(mine)], False, action), ask(lines + [ran(mine)], False, action)]
        check(f"fix9 look: {name}: asked twice with nothing done in between, one use", got == [True, True, True, False], got)
        for what, line in (("the thing itself", ran(action if action == push else "x", "Bash" if action == push else tool)), ("a script", ran("sh send.sh")), ("a runner of the pack", ran(f'python "{(TOOLS / "evidence_record.py").as_posix()}" run -- {push}')),
                           ("the check and more", ran(mine + "; sh send.sh")), ("a subagent", ran("x", "Agent"))):
            lines = fresh(words, **more)
            got = [ask(lines, True, action), ask(lines + [line], True, action), ask(lines + [line], False, action)]
            check(f"fix9 look: {name}: {what} ran after the look: that was the use", got == [True, False, False], got)
    lines = fresh(push, times=2)
    check("fix9 look: two times are two", [ask(lines, look) for look in (True, False, True, False, True, False)] == [True, True, True, True, False, False])
    lines = fresh(push)
    check("fix9 look: a yes for one time: the look does not start its minutes", [ask(lines, True), ask(lines, False, later=30), ask(lines, False, later=35), ask(lines, False, later=50)] == [True, True, True, False])
    lines = fresh(push)
    check("fix9 look: what may have been done after the look ends with its minutes", [ask(lines, True), ask(lines + [ran("sh send.sh")], True, later=30)] == [True, False])
    lines = fresh(push, times=1)
    first = ask(lines, True)
    check("fix9 look: what he says after the look counts for the thing", [first, ask(lines + [k.user("先不要", 0)], False)] == [True, False])


def test_fix9_what_ran_in_another_form(tmp):
    """Which commands ran, and whether a conversation is the platform's own, is asked from the platform's reader; when nobody can tell, that is said and is no pass."""
    k = Ki299(tmp / "fix9form") if (tmp / "fix9form").mkdir() is None else None
    push, row = "git push origin main", lambda n, by, hours=0.5, **more: {"key": f"line-{n:06}", "by": by, "when": k.at(hours), **more}  # noqa: E731
    asked, moved = [row(1, "person", 1, said="推 main")], row(2, "model", ran="git remote set-url origin https://example.invalid/y.git")
    config, old = k.repo / ".git" / "config", time.time() - 7200

    def write(rows, where=None):
        path = where or k.transcript
        f502_write(path.parent, {path.name: "".join(json.dumps(x, ensure_ascii=False) + "\n" for x in rows)})
        return path
    for kind, more in (("with calls_of", FIX9_CALLS), ("without calls_of", ""), ("a calls_of that breaks", "def calls_of(entry):\n    return entry['nothing']\n")):
        tools = fix9_pack(tmp / f"p{len(more)}", {"consent_reader": "adapters/other/reader.py"}, **{"adapters/other/reader.py": FIX9_READER.replace("MORE", more)})
        consent, reads = run_leaver()(fix9_load(tools, "consent")[0], fix9_run), kind == "with calls_of"

        def grant(rows, age=old, **options):
            k.forget()
            os.utime(config, (age, age))
            try:
                return consent.grant("line-000001", shlex.split(push), str(k.repo), "chat", write(rows), **options)[1]
            except consent.NoConsent as error:
                return str(error)
        got = grant([*asked, moved])
        check(f"fix9 form: {kind}: the remote was changed after he spoke", "改過 git 遠端設定" in str(got) if reads else isinstance(got, dict) and "整台電腦共用的 git 設定沒查" in got.get("not_checked", ""), got)
        got = grant(asked)
        check(f"fix9 form: {kind}: nothing changed: recorded, and what was not looked at is written down", isinstance(got, dict) and ("not_checked" in got) == (not reads), got)
        if not reads:
            got = grant(asked, time.time())
            check(f"fix9 form: {kind}: the settings file is newer than his words: not taken for unchanged", "沒辦法確定" in str(got), got)
            code, out = p520_main(consent, ["grant", "--message", "line-000001", "--session", "chat", "--transcript", str(k.transcript), "--cwd", str(k.repo), "--", *shlex.split(push)]) if os.utime(config, (old, old)) is None else (1, "")
            check(f"fix9 form: {kind}: the command prints it", code == 0 and "NOT_CHECKED" in out, out)
        # the checks ran, passed, or nobody can tell
        since = datetime.datetime.now(datetime.timezone.utc) - datetime.timedelta(hours=2)
        for name, out, want in (("passed", {"out": "PASS", "bad": False}, True), ("failed", {"out": "PASS", "bad": True}, False), ("does not say", {"out": "PASS", "bad": None}, False), ("looked at nothing", {"out": "X: NOT_CHECKED", "bad": False}, False)):
            write([*asked, row(2, "model", ran="python check.py"), row(3, "tool", of="line-000002", **out)])
            try:
                got = consent.ran_after(k.transcript, "check.py", since)[0]
            except consent.NoConsent as error:
                got = str(error)
            check(f"fix9 form: {kind}: checks: {name}", (got == "python check.py") == (want and reads) and (reads or "讀不" in got), got)
        if not reads:
            grant(asked, times=1)
            action, call = consent.resolve(shlex.split(push), str(k.repo)), {"cwd": str(k.repo), "session_id": "chat", "transcript_path": str(k.transcript), "look": True}
            found, why = consent.check(action, call)
            check(f"fix9 form: {kind}: nobody can see how a yes was recorded: it does not count, and it says so (KI-586)", found is None and "看不出登記它的那一次執行" in why, why)
            consent.proved = lambda book, one: ""  # were it seen how it was recorded: whether it was used cannot be told either, so it goes neither time
            grant(asked, times=1)
            first = consent.check(action, call)
            write([*asked, row(2, "model", ran="sh send.sh")])
            again = consent.check(action, call)
            check(f"fix9 form: {kind}: a second look cannot be told from a use", not first[0] and not again[0] and "讀" in first[1] and "calls_of" in first[1], (first, again))
    # the platform keeps each day's conversations in a folder of its own
    for kind, more, want in (("says which are its own", "def same_host(kept, source):\n    return 'days' in kept and 'days' in source\n", True), ("does not say", "", False), ("says something else than yes", "def same_host(kept, source):\n    return 'maybe'\n", False)):
        tools = fix9_pack(tmp / f"h{len(more)}", {"consent_reader": "adapters/other/reader.py"}, **{"adapters/other/reader.py": FIX9_READER.replace("MORE", FIX9_CALLS + more)})
        consent = run_leaver()(fix9_load(tools, "consent")[0], fix9_run)
        k.forget()
        os.utime(config, (old, old))
        first, second = write(asked, k.home / "days" / "22" / "one.jsonl"), write(asked, k.home / "days" / "23" / "one.jsonl")
        consent.grant("line-000001", shlex.split(push), str(k.repo), "one", first)
        action = consent.resolve(shlex.split(push), str(k.repo))
        found, why = consent.check(action, {"cwd": str(k.repo), "session_id": "one", "transcript_path": str(second)})
        check(f"fix9 form: the reader {kind}", bool(found) == want and (want or kind != "does not say" or "所以沒有算" in why), (found, why))


def test_fix9_an_approval_in_another_conversations_words(tmp):
    """KI-018: a line that says it came from another conversation, a teammate or the platform is no word of the user: no approval, verified or not, rests on it."""
    ask = ki031_agent("整張卡在上面，這樣對嗎？")
    for kind in ("peer", "teammate", "task-notification"):
        at, brief = ki031_brief(tmp, "fix9_" + kind)
        code, out = run("spec_gate.py", "approve", "--brief", brief, "--from-chat", "--transcript", ki031_transcript(at / "t.jsonl", [ki031_user("先看一下"), ask, ki031_user(KI031_WORDS, origin={"kind": kind})]))
        check(f"fix9 sender: {kind}: not his words, not approved", code == 1 and "NO_USER_WORDS" in out and "verified=true" not in out, out)

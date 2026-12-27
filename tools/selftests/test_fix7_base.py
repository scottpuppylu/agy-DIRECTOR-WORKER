"""6.0.0: what a yes to a delete names and holds, and what is not Claude's own place: seven faults found while a platform version was built on the base."""


def fix7_repo(tmp, name, folders=("old_data",)):
    """(Ki299 helper, its hook in one process): a repository with FOLDERS that git does not hold, one file in each."""
    (tmp / name).mkdir()
    k = Ki299(tmp / name)
    for folder in folders:
        (k.repo / folder).mkdir(parents=True, exist_ok=True)
        (k.repo / folder / "one.txt").write_text("x", encoding="utf-8")
    guard = mutant(TOOLS / "hook_guard.py", [], name + "_guard")
    data = guard.load_rules(str(TOOLS / "guard_rules.json"))

    def go(said, command, consent=None, tool="Bash"):
        guard.load_consent = lambda: consent or k.consent
        _, done, notes = guard.released(k.call(said, command, tool), command, "powershell" if tool == "PowerShell" else "bash", data=data)
        return bool(done), " ".join(notes)
    return k, go


FIX7_STOP = {  # name: (what he said, the command). None of these names the folder that would go
    "a full stop": ("好，可以刪. 謝謝.", "rm -rf ."), "a full stop and a slash": ("Clean up ./ please.", "rm -rf ./"), "two dots": ("刪掉暫存 .. 然後繼續", "rm -rf .."),
    "two dots and a slash": ("see ../ and go on", "rm -rf ../"), "the way back": ("sub/.. 看過了", "rm -rf sub/.."), "the root": ("好 / 可以", "rm -rf /"), "a disk": ("看一下 DISK 的空間，好", "rm -rf DISK"), "every file": ("* 都看過了", "rm -rf *"), "an empty name": ("好，可以刪", "rm -rf ''"), "nothing said about the root": ("好，可以刪", "rm -rf /"),
    "home": ("大概 ~ 三個可以刪", "rm -rf ~"), "home by its last name": ("the HOMENAME said yes", "rm -rf ~"), "one letter": ("delete a file, plan b is fine", "rm -rf b"), "one letter, chosen": ("b", "rm -rf b"),
    "this folder by its variable": ("好，$PWD 看過了", "rm -rf $PWD"), "a longer name": ("刪掉 old_data2 和 old_data/one.txt", "rm -rf old_data"), "inside it": ("刪掉 old_data/圖片", "rm -rf old_data"),
    "a worktree by a dot": ("移除舊的. 謝謝.", "git -C ../wt-old worktree remove .")}
FIX7_GO = {
    "the name": ("old_data 可以刪.", "rm -rf old_data"), "a slash at the end": ("可以刪：old_data/", "rm -rf old_data"), "a slash, then more": ("old_data/，和別的", "rm -rf old_data/"),
    "from here": ("刪 ./old_data 就好", "rm -rf old_data"), "from here in the command": ("刪 old_data 就好", "rm -rf ./old_data/"), "back slashes": ("刪 .\\old_data\\ 就好", "rm -rf old_data"),
    "the whole path, back slashes": ("刪 FULL\\old_data\\ 就好", "rm -rf old_data"), "one letter in quotes": ("刪掉 `b` 資料夾", "rm -rf b"), "one letter from here": ("刪掉 ./b", "rm -rf b"),
    "one letter in a list": ("這些可以刪：\n- b\n- old_data/", "rm -rf b old_data"), "the folder's own name": ("整個 repo 資料夾可以刪", "rm -rf ../repo")}


def test_fix7_a_dot_is_no_name(tmp):
    """Consent to a whole folder comes from its name or full path in his words, never from a full stop, a slash, a tilde or a single letter; and a name
    counts however its path is written."""
    k, go = fix7_repo(tmp, "fix7dot", ("old_data", "b", "sub"))
    home = tmp / "fix7dot" / "somebody"  # a home of its own: a real one holds so many files that listing them (120 s at most) decided the answer
    home.mkdir()
    (home / "one.txt").write_text("x", encoding="utf-8")
    with env_patch(dict.fromkeys(("HOME", "USERPROFILE"), str(home))):
        fix7_names(k, go, home)


def fix7_names(k, go, home):
    own = {"HOMENAME": home.name, "FULL": str(k.repo), "DISK": "C" + ":/"}

    def wrong(consent):
        consent._load, consent.git_folder = k.consent._load, k.consent.git_folder
        out = []
        for good, cases in ((False, FIX7_STOP), (True, FIX7_GO)):
            for name, (words, command) in cases.items():
                for old, new in own.items():
                    words, command = words.replace(old, new), command.replace(old, new)
                said = [k.user(words)]
                why = k.grant(said, command, consent=consent)
                if (not why) != good:
                    out.append(f"{name}: {why or 'recorded'}")
                elif good and not go(said, command, consent)[0]:
                    out.append(f"{name}: {go(said, command, consent)[1]}")
        return out
    check("fix7 a dot is no name", pathlib.Path.home() == home and not (left := wrong(k.consent)), left)
    before = os.environ.get("PWD")
    try:  # $PWD is the folder the line runs in, not the one this hook was started in
        os.environ["PWD"] = str(k.repo / "old_data").replace("\\", "/")
        got = {c: k.grant([k.user("old_data、my_pwd、PWD.txt 可以刪")], c) for c in ("rm -rf $PWD", 'rm -rf "${PWD}"', "rm -rf old_data", "rm -rf my_pwd", "rm PWD.txt")}
    finally:
        os.environ.pop("PWD", None) if before is None else os.environ.update(PWD=before)
    check("fix7 $PWD is not known here, a name with pwd in it is", [bool(v) for v in got.values()] == [True, True, False, False, False], got)
    for what, swaps in (
            ("a mark that stands in every text", [('    if not re.search(r"\\w", word):\n        return False', "    if False:\n        return False"), ('if re.search(r"\\w", w.rsplit("/", 1)[-1]) and', "if")]),
            ("a letter is a name", [('.split("/")) < 2 and', '.split("/")) < 0 and')]),
            ("home by its last name", [('.startswith(full.lower() + "/"):', '.startswith("?"):')]),
            ("a slash at the end is another name", [("if folder else (\"\", \"\")", "if False else (\"\", \"\")")])):
        module = mutant(TOOLS / "consent.py", swaps, "fix7dot")
        if module:
            killed(f"fix7 {what}", wrong(module))


FIX7_LATER = {  # name: (what happens in the folder after the yes, does the delete still run)
    "nothing": (lambda f: None, True), "a file goes": (lambda f: (f / "one.txt").unlink(), True), "a cache of a tool": (lambda f: f502_write(f, {"__pycache__/a.pyc": "x"}), True),
    "a file that was there is read and saved": (lambda f: (f / "one.txt").write_text("y", encoding="utf-8"), True), "an empty folder": (lambda f: (f / "empty").mkdir(), True),
    "a file comes": (lambda f: (f / "new work.txt").write_text("x", encoding="utf-8"), False), "deeper down": (lambda f: f502_write(f, {"sub/deep/new.txt": "x"}), False),
    "one goes, one comes": (lambda f: (f / "one.txt").rename(f / "other.txt"), False)}


def test_fix7_a_yes_to_a_folder_is_a_yes_to_what_was_in_it(tmp):
    """Files that came into a folder after the user agreed to delete it are not in what he agreed to; what was there still goes."""
    k, go = fix7_repo(tmp, "fix7later")
    folder, said, drop = k.repo / "old_data", [k.user("old_data 可以刪")], "rm -rf old_data"

    def fresh():
        shutil.rmtree(folder, ignore_errors=True)
        f502_write(folder, {"one.txt": "x", "sub/two.txt": "x"})

    def wrong(consent):
        consent._load, consent.git_folder = k.consent._load, k.consent.git_folder
        out = []
        for name, (happens, runs) in FIX7_LATER.items():
            fresh()
            out += [f"{name}: {x}" for x in [k.grant(said, drop, consent=consent)] if x]
            happens(folder)
            ok, why = go(said, drop, consent)
            out += [f"{name}: {ok} {why}"] * (ok != runs or not runs and "多了 1 個檔" not in why)
        return out
    check("fix7 later: only what was there goes", not (left := wrong(k.consent)), left)
    session = {"cwd": str(k.repo), "session": "chat", "transcript": k.transcript}
    try:
        k.consent.grant(said[0]["uuid"], shlex.split(drop), **session)
        again = "recorded"
    except k.consent.NoConsent as error:
        again = str(error)
    check("fix7 later: the same words recorded again are no yes to the new file", "other.txt" in again and "搬到別處" in again, again)
    (folder / "other.txt").rename(k.repo / "other.txt")
    ok, why = go(said, drop)
    check("fix7 later: moved out of the way, the first yes counts", ok, why)
    fresh()
    k.grant(said, drop)
    book = next(b for b in k.consent.books(k.consent.places(str(k.repo))))
    book["grants"][0].pop("holds")
    k.consent.save(book)
    ok, why = go(said, drop)
    check("fix7 later: a record its list was taken out of is refused, and the Director records it again, not the user", not ok and "重新記錄" in why and "不用再問使用者" in why, why)
    one = book["grants"][0]  # recorded without a list from the start: the run that recorded it says the same
    k.consent.left_run(k.transcript, k.repo, f"python tools/consent.py grant --message {said[0]['uuid']} -- {drop}",
                       f"CONSENT: GRANTED {one['id']} {drop}\n  {k.consent.MARKED} {k.consent.seal_of(book['session'], one)}", said[0]["uuid"])
    ok, why = go(said, drop)
    check("fix7 later: a record without a list says so and asks the Director, not the user", not ok and "沒有記下資料夾" in why and "不用再問使用者" in why, why)
    k.consent.grant(said[0]["uuid"], shlex.split(drop), **session)
    check("fix7 later: recorded again, it runs", go(said, drop)[0])
    module = mutant(TOOLS / "consent.py", [("                if more:\n                    raise", "                if False:\n                    raise")], "fix7later")
    if module:
        killed("fix7 the folder is not compared", wrong(module))


def test_fix7_a_scratch_folder_of_another_name(tmp):
    """named_in_papers: `scratchpad` as before; a name made up here is nobody's (a platform may well use `scratch`); the name a platform writes into its VARIANT.json counts as well, and then a report there is evidence too."""
    guard, mine = load_tool_240("hook_guard"), "pad-" + os.urandom(6).hex()
    pad = lambda name: guard.arg_path(str(tmp / "s-1" / name / "work"), None)  # noqa: E731
    papers = {"named": "結果在 s-1/{0}/work/a.png", "a folder above": "整個 {0}/work", "named with back slashes": "x\\\\{0}\\\\work\\\\a.png", "another thing": "{0}/other/a.png", "nothing": "做完了"}

    def look(module, name):
        out = {}
        for what, text in papers.items():
            folder = tmp / "papers" / name / what.replace(" ", "_")
            f502_write(folder, {"REPORT_1.md": text.format(name)})
            out[what] = module.named_in_papers([pad(name)], [str(folder)]) is not None
        return out
    want = {"named": True, "a folder above": True, "named with back slashes": True, "another thing": False, "nothing": False}
    check("fix7 scratch: scratchpad, as before", (got := look(guard, "scratchpad")) == want, got)
    pad = lambda name: guard.arg_path(str(tmp / name / "home" / name / "work"), None)  # noqa: E731 - a home inside a folder of that name
    check("fix7 scratch: the last folder of that name counts too", (got := look(guard, "scratchpad")) == want, got)
    pad = lambda name: guard.arg_path(str(tmp / "s-1" / name / "work"), None)  # noqa: E731
    try:
        unknown = look(guard, mine)
    except (ValueError, IndexError):
        unknown = "not known"
    check("fix7 scratch: a name no variant gives is not taken for a scratch folder", unknown == "not known", unknown)
    pack = tmp / "pack"
    shutil.copytree(TOOLS, pack / "tools", ignore=shutil.ignore_patterns("selftest*", "samples", "__pycache__"))
    f502_write(pack, {"adapters/other/VARIANT.json": json.dumps({"scratch_folders": [mine]})})
    spec = importlib.util.spec_from_file_location("fix7_other_guard", pack / "tools" / "hook_guard.py")
    other = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(other)
    check("fix7 scratch: the name of the platform", (got := (look(other, mine), look(other, "scratchpad"))) == (want, want), got)


def test_fix7_what_a_worker_is_told_about_a_yes(tmp):
    """The text says where a yes counts, and check() does exactly that: one time only in the conversation he said it in, a lasting one also at a worker."""
    k, _ = p520_consent(tmp, "fix7text")
    guard, folder, push = load_tool_240("hook_guard"), k.home / "claude" / "projects" / "p", "git push origin main"
    line = "python tools/consent.py grant --message m-1 -- " + push
    for name, call, sessions in (("a worker", {}, {"director": "x"}), ("a subagent", {"agent_id": "a1"}, None)):
        said = guard.consent_writer(dict(call, tool_name="Bash", tool_input={"command": line}), line, sessions, "worker") or ""
        check(f"fix7 text: {name}", "counts for you too" not in said and "the Director, who records it and runs the command" in said and "only in the conversation the user said it in" in said, said)
    folder.mkdir(parents=True)
    k.transcript, before = folder / "chat.jsonl", os.environ.get("CLAUDE_CONFIG_DIR")
    try:
        os.environ["CLAUDE_CONFIG_DIR"] = str(k.home / "claude")
        got, lines = {}, [k.user("main 推上去，以後也不用問")]
        for name, more in (("one time", {}), ("lasting", {"always": True})):
            why = k.grant(lines, push, **more)
            f502_write(folder, {"worker.jsonl": json.dumps(k.user("WO-7：推 main", origin={"kind": "peer"}), ensure_ascii=False) + "\n"})
            guard.load_consent = lambda: k.consent
            call = {"tool_name": "Bash", "tool_input": {"command": push}, "cwd": str(k.repo), "session_id": "worker", "transcript_path": str(folder / "worker.jsonl")}
            got[name] = why or bool(guard.released(call, push, "bash")[1])
        check("fix7 text: and that is what happens", got == {"one time": False, "lasting": True}, got)
    finally:
        os.environ.pop("CLAUDE_CONFIG_DIR", None) if before is None else os.environ.update(CLAUDE_CONFIG_DIR=before)


FIX7_HOOKS = {  # name: (hook_files of the variant, its hook file, what dw.py finds connected)
    "one table": ({"files": [".other/hooks.json"]}, {"hooks": {"PreToolUse": [{"hooks": [{"command": "python DIRECTOR/tools/safe_hook_guard.py"}]}]}}, {"safe_hook_guard"}),
    "a table under each name": ({"files": [".other/hooks.json"]}, {"own-guard": {"PreToolUse": [{"hooks": [{"command": "python tools/inject_scan.py"}]}]}, "own-stop": {"Stop": [
        {"hooks": [{"command": "python tools/stop_gate.py hook"}]}]}}, {"inject_scan", "stop_gate"}),
    "a program that starts them": ({"files": ["~/.none.json", ".other/hooks.json"], "runs": {"other_hook.py": {"PreToolUse": ["hook_guard"], "Stop": ["stop_gate"]}}},
                                   {"hooks": {"PreToolUse": [{"hooks": [{"command": "python DIRECTOR/adapters/other/other_hook.py"}]}]}}, {"hook_guard"}),
    "nothing connected": ({"files": [".other/hooks.json"], "runs": {"other_hook.py": {"PreToolUse": ["hook_guard"]}}}, None, set())}


def test_fix7_the_hook_file_of_a_platform(tmp):
    """hook_files in VARIANT.json: dw.py, migrate_check.py and `install.py rollback` look into the platform's own hook file; without the field into Claude Code's."""
    code = ("import importlib.util,json,pathlib,sys\ndef load(n):\n    s=importlib.util.spec_from_file_location(n,pathlib.Path(sys.argv[1])/(n+'.py'));m=importlib.util.module_from_spec(s);"
            "s.loader.exec_module(m);return m\ndw,ins,repo=load('dw'),load('install'),pathlib.Path(sys.argv[2])\ntry:\n    have=sorted(dw.wiring(repo,None)[0])\nexcept ValueError as error:\n    have=str(error)\n"
            "print(json.dumps([have,ins.platform_hooks([repo]),[str(p) for p in ins.no_stop_check(repo/'DIRECTOR'/'tools',repo)]]))")

    def ask(name, field, own, claude=None):
        base = tmp / name.replace(" ", "_")
        shutil.copytree(TOOLS, base / "pack" / "tools", ignore=shutil.ignore_patterns("selftest*", "samples", "__pycache__"))
        f502_write(base, {"home/x": "", "repo/DIRECTOR/director_work.json": "{}", **({"pack/adapters/other/VARIANT.json": json.dumps({"hook_files": field})} if field else {}),
                          **({"repo/.other/hooks.json": json.dumps(own)} if own else {}), **({"repo/.claude/settings.json": json.dumps(claude)} if claude else {})})
        subprocess.run(["git", "init", "-q", str(base / "repo")], check=True, capture_output=True)
        done = subprocess.run([sys.executable, "-I", "-X", "utf8", "-c", code, str(base / "pack" / "tools"), str(base / "repo")], capture_output=True, encoding="utf-8",
                              env=dict(os.environ, HOME=str(base / "home"), USERPROFILE=str(base / "home")))
        return json.loads(done.stdout) if done.returncode == 0 else [done.stderr[-600:], None, None]
    claude = {"hooks": {"PreToolUse": [{"hooks": [{"command": "python DIRECTOR/tools/safe_hook_guard.py"}]}]}}
    for name, (field, own, want) in FIX7_HOOKS.items():
        have, back, stop = ask(name, field, own, claude if name == "nothing connected" else None)
        check(f"fix7 hook file: {name}", set(have) == want and isinstance(have, list) and stop == [] and len(back or []) == 1
              and ("connects the guards" in back[0] and "hooks.json" in back[0] if own else "no hook of this platform is connected" in back[0]), [have, back, stop])
    have, back, stop = ask("no field", None, None, claude)
    check("fix7 hook file: without the field Claude Code's settings, as before", have == ["safe_hook_guard"] and back is None and len(stop) == 1, [have, back, stop])
    have, back, stop = ask("wrong shape", [".other/hooks.json"], None, claude)
    check("fix7 hook file: a field nobody can read is said", "hook_files is written" in str(have) and "NOT_CHECKED" in str(back), [have, back, stop])


def test_fix13_a_name_with_a_dollar_sign(tmp):
    """KI-437: Word leaves '~$offer.docx' behind; its $ is a letter of the name. The user said yes to it by name, so it goes like any other file;
    a variable still names nothing he can agree to."""
    k, go = fix7_repo(tmp, "fix13dollar", ("keep",))
    f502_write(k.repo, {"~$報價單.docx": "x\n", "a.txt": "x\n", "$HOME.txt": "x\n"})
    said, wrong = [k.user("好，~$報價單.docx、a.txt、$HOME.txt 都刪掉")], []
    for line, tool, runs in (("Remove-Item -Force -LiteralPath '~$報價單.docx'", "PowerShell", True), ("Remove-Item 'a.txt','~$報價單.docx'", "PowerShell", True),
                             ('Remove-Item "~`$報價單.docx"', "PowerShell", True), ("rm '~$報價單.docx'", "Bash", True), ('rm "~\\$報價單.docx"', "Bash", True),
                             ("rm '$HOME.txt'", "Bash", True), ('Remove-Item "~$報價單.docx"', "PowerShell", False), ("rm ~$報價單.docx $X", "Bash", False),
                             ("Remove-Item '~$*'", "PowerShell", False), ('rm "$HOME"', "Bash", False), ("rm '$HOME.txt' $HOME", "Bash", False), ("rm 'keep'", "Bash", False)):
        found, note = load_tool_240("hook_guard").run_action(line, tool.lower(), str(k.repo), load_tool_240("hook_guard").load_rules(str(pathlib.Path(load_tool_240("hook_guard").__file__).with_name("guard_rules.json"))), "director")
        names = [os.path.basename(n) for n in found["names"]] if found else []
        words = ["Remove-Item" if tool == "PowerShell" else "rm", *(found["called"][n][0] for n in found["names"])] if found else [line]
        why = k.grant(said, shlex.join(words)) if found else note or "no action"
        if runs and not why:
            passed = go(said, shlex.join(words))
            why = "" if passed[0] else f"recorded, and still stopped: {passed[1]}"
        if runs != (not why):
            wrong.append((line, names, why))
    check("fix13 dollar: agreed by name, and only then", not wrong, wrong)

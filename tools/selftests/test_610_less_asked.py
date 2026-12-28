"""6.1.0 KI-541, KI-539, KI-540, KI-533: fewer questions about small things that can be had again, none less about the rest. What this conversation made itself in
a temporary folder may go; only a run that records a yes is stopped as one; a yes ends with the thing; a scope for test branches."""
import contextlib
import tempfile


class Own541:
    """A project, its registered temporary folder and the conversations of one host. A call is written down with the times it ran; the files are made between."""

    def __init__(self, top):
        self.repo, self.pad, self.kept = top / "repo", top / "pad", top / "host"
        self.talks = self.kept / "projects" / "p"
        for folder in (self.repo / "DIRECTOR", self.pad / "evidence", self.talks / "boss" / "subagents", self.repo / "out"):
            folder.mkdir(parents=True)
        subprocess.run(["git", "init", "-q", str(self.repo)], check=True, capture_output=True)
        _write_text(self.repo / "DIRECTOR" / "director_work.json", json.dumps({"runtime": {"temp": {"dirs": ["../../pad", "../out"], "evidence": ["../../pad/evidence"]}}}))
        self.rows, self.n = {}, 0

    def path(self, who):
        return self.talks / "boss.jsonl" if who == "boss" else self.talks / f"{who}.jsonl" if who.startswith("other") else self.talks / "boss" / "subagents" / f"agent-{who}.jsonl"

    def ran(self, who, command, make=None, tool="Bash", ended=True, cwd=None, **given):
        """WHO ran COMMAND; MAKE does what it did."""
        began = time.time()
        made = make() if make else None
        self.n += 1
        stamp = lambda at: datetime.datetime.fromtimestamp(at, datetime.timezone.utc).strftime("%Y-%m-%dT%H:%M:%S.%f")[:-3] + "Z"  # noqa: E731
        row = lambda kind, at, content, **more: {"type": kind, "timestamp": stamp(at), "cwd": str(cwd or self.repo), "isSidechain": who not in ("boss",) and not who.startswith("other"),  # noqa: E731
                                                 "message": {"role": kind, "content": content, **more}}
        rows = self.rows.setdefault(who, [row("user", began - 1, "go on")])
        rows += [row("assistant", began, [{"type": "tool_use", "id": f"c{self.n}", "name": tool, "input": {"command": command, **given} if command else given}]),
                 row("user", time.time(), [{"type": "tool_result", "tool_use_id": f"c{self.n}", "content": "ok"}])]
        end = [row("assistant", time.time(), "done", stop_reason="end_turn")] if ended else []
        _write_text(self.path(who), "".join(json.dumps(r, ensure_ascii=False) + "\n" for r in rows + end))
        return made

    def call(self, command, who="boss", tool="Bash", cwd=None):
        return {"tool_name": tool, "tool_input": {"command": command}, "cwd": str(cwd or self.repo), "session_id": "boss", "transcript_path": str(self.path("boss")),
                **({} if who == "boss" else {"agent_id": who})}


def put_541(folder, *names):
    folder.mkdir(parents=True, exist_ok=True)
    for name in names:
        (folder / name).parent.mkdir(parents=True, exist_ok=True)
        (folder / name).write_text("x", encoding="utf-8")


def junction_541(link, target):
    if os.name == "nt":
        subprocess.run(["cmd", "/c", "mklink", "/J", str(link), str(target)], check=True, capture_output=True)
    else:
        link.symlink_to(target, target_is_directory=True)


def room_541(top):
    """({name: (call, may it go)}, room): everything is made once, with pauses that keep the times apart."""
    k = Own541(top)
    k.path("boss").write_text("", encoding="utf-8")
    put_541(k.pad / "there_before", "a.txt")
    put_541(k.repo, "src/keep.txt")
    put_541(k.repo / "out", "old.txt")
    git = lambda *argv: subprocess.run(["git", "-C", str(k.repo), "-c", "user.name=t", "-c", "user.email=t@example.invalid", *argv], check=True, capture_output=True, encoding="utf-8").stdout.strip()  # noqa: E731
    git("add", "-A", "-f")  # out/once.txt is in the history alone: Windows gives a file made again under its old name the old creation time
    git("update-index", "--add", "--cacheinfo", f"100644,{git('hash-object', '-w', 'src/keep.txt')},out/once.txt")
    git("commit", "-q", "-m", "x")
    git("rm", "-q", "--cached", "out/once.txt")
    git("commit", "-q", "-m", "y")
    time.sleep(4.5)
    pad = k.pad.as_posix()
    for name in ("run1", "mixed", "links", "repo_in_it", "reported", "named", "running", "both", "for_agent", "moved_in"):
        k.ran("boss", f"mkdir -p {pad}/{name} && python tools/render.py --out {pad}/{name}", lambda name=name: put_541(k.pad / name, "a.txt", "deep/b.txt"))
    k.ran("boss", f"python render.py --out {pad}/shot_1.png {pad}/shot_2.png", lambda: put_541(k.pad, "shot_1.png", "shot_2.png"))
    k.ran("boss", "python render.py --out out/once.txt out/new", lambda: put_541(k.repo / "out", "once.txt", "new/a.txt"))
    k.ran("boss", f"mkdir -p {pad}/evidence/run9 src/work", lambda: (put_541(k.pad / "evidence" / "run9", "a.txt"), put_541(k.repo / "src" / "work", "a.txt")))
    k.ran("boss", "", lambda: put_541(k.pad / "with write", "a.md"), tool="Write", file_path=f"{pad}/with write/a.md", content="x")
    k.ran("boss", f"cd {pad}/links && ln -s ../../repo/src/work out", lambda: junction_541(k.pad / "links" / "out", k.repo / "src" / "work"))
    k.ran("boss", f"git init {pad}/repo_in_it", lambda: subprocess.run(["git", "init", "-q", str(k.pad / "repo_in_it")], check=True, capture_output=True))
    k.ran("boss", f"python report.py --to {pad}/reported", lambda: put_541(k.pad / "reported", "REPORT_1.md"))
    k.ran("boss", "", lambda: _write_text(k.repo / "DIRECTOR" / "RESUME_STATE.md", "see pad/named/a.txt\n"), tool="Write", file_path=str(k.repo / "DIRECTOR/RESUME_STATE.md"), content="x")
    k.ran("a1", f"mkdir {pad}/agents && python x.py {pad}/agents", lambda: put_541(k.pad / "agents", "a.txt"))
    k.ran("a2", f"mkdir {pad}/busy", lambda: put_541(k.pad / "busy", "a.txt"), ended=False)
    k.ran("other1", f"mkdir {pad}/other_talk && echo x > {pad}/both/c.txt", lambda: put_541(k.pad / "other_talk", "a.txt"))
    k.ran("boss", "sleep 1")
    time.sleep(4.5)
    put_541(k.pad / "mixed", "his.txt")  # nobody's call ran: somebody else put it there
    put_541(k.pad / "nobody", "a.txt")
    os.replace(k.pad / "there_before" / "a.txt", k.pad / "moved_in" / "old.txt")
    go, stop = True, False
    cases = {
        "its own folder": (f"rm -rf {pad}/run1", go), "with quotes and a redirect": (f'rm -rf "{pad}/run1" 2>/dev/null', go), "after a cd": (f"cd {pad} && rm -rf run1", go),
        "a cd after a name is set": (f"S=x; cd {pad} && rm -rf run1", go), "a cd that does not stay": (f"(cd {pad}); rm -rf run1", stop), "a cd in a pipe": (f"cd {pad} | cat; rm -rf run1", stop),
        "a name given on the line": (f"S={pad}; rm -rf $S/run1", go), "files a wildcard takes": (f"rm -f {pad}/shot_*.png", go), "in a folder with a blank": (f'rm -r "{pad}/with write"', go),
        "test output of the project": ("rm -rf out/new", go), "made by a subagent that has ended": (f"rm -rf {pad}/agents", go), "two at once": (f"rm -rf {pad}/run1 {pad}/agents", go),
        "one of another in it": (f"rm -rf {pad}/mixed", stop), "one of two is another's": (f"rm -rf {pad}/run1 {pad}/nobody", stop), "made while nobody's call ran": (f"rm -rf {pad}/nobody", stop),
        "there before the conversation": (f"rm -rf {pad}/there_before", stop), "an old file moved into it": (f"rm -rf {pad}/moved_in", stop),
        "the whole folder": (f"rm -rf {pad}", stop), "all in it": (f"rm -rf {pad}/*", stop), "a wildcard that takes another's too": (f"rm -rf {pad}/n*", stop),
        "a link in it leads outside": (f"rm -rf {pad}/links", stop), "a repository in it": (f"rm -rf {pad}/repo_in_it", stop), "through a link": (f"rm -rf {pad}/links/out/a.txt", stop),
        "evidence": (f"rm -rf {pad}/evidence/run9", stop), "a report in it": (f"rm -rf {pad}/reported", stop), "a report names it": (f"rm -rf {pad}/named", stop),
        "was in git once": ("rm -f out/once.txt", stop), "no temporary folder": ("rm -rf src/work", stop), "another conversation made it": (f"rm -rf {pad}/other_talk", stop),
        "another conversation wrote into it": (f"rm -rf {pad}/both", stop), "of a subagent at work": (f"rm -rf {pad}/busy", stop),
        "not there": (f"rm -rf {pad}/run1 {pad}/gone", stop), "a wildcard that takes nothing": (f"rm -rf {pad}/run1 {pad}/gone*", stop),
        "a list nobody sees": (f"ls -d {pad}/run1 | xargs rm -rf", stop), "a name from a command": (f"rm -rf $(echo {pad}/run1)", stop), "filled just before": (f"mv src/keep.txt {pad}/run1/ && rm -rf {pad}/run1", stop),
    }
    return {name: (k.call(line), may) for name, (line, may) in cases.items()} | {
        "a subagent, its own": (k.call(f"rm -rf {pad}/agents", "a1"), go), "a subagent, of the one who sent it": (k.call(f"rm -rf {pad}/for_agent", "a1"), stop),
        "PowerShell": (k.call(f"Remove-Item -Recurse -Force '{pad}/run1'", tool="PowerShell"), go), "no conversation to look at": ({**k.call(f"rm -rf {pad}/run1"), "transcript_path": "gone.jsonl"}, stop),
        "in Python": (k.call(f"python - <<'E'\nimport shutil\nshutil.rmtree('{pad}/run1')\nE"), go), "another's, in Python": (k.call(f"python - <<'E'\nimport shutil\nshutil.rmtree('{pad}/nobody')\nE"), stop)}, k


@contextlib.contextmanager
def far_temp_541(top):
    """The temporary folder of the system is another one: only what the project registered counts. The 8 seconds the hook looks at most stand still."""
    kept, tempfile.tempdir = tempfile.tempdir, str(top)
    try:
        with own_clock():
            yield
    finally:
        tempfile.tempdir = kept


def test_610_574_its_own_files_outside_every_project(tmp):
    """KI-574: what this conversation made itself outside every project still stops, and is given the way to a recycle folder on the same disk. Another's, a
    person's folder, the top of a disk, a link, a report and the like: stopped, nothing offered, and the line by hand does not go either."""
    cases, k = room_541(tmp)
    settings, pad = k.repo / "DIRECTOR" / "director_work.json", k.pad.as_posix()
    _write_text(settings, json.dumps({"runtime": {"temp": {"dirs": [], "evidence": ["../../pad/evidence"]}}}))
    (tmp / "far").mkdir()

    def given_610(text):
        found = re.search(r"照抄：\n  ([^\n]+)", text)
        return found and found[1]

    def looked(module):
        """{case: (stops, the line it is given)}, the recycle folder being the one of the pad."""
        module.DELETE_CHECK["skip"], module.spare_root = [], lambda real, roots, home: (module.rule_path(str(k.pad), None), "")
        with far_temp_541(tmp / "far"):
            said = {name: module.asks_first(call) for name, (call, _) in cases.items() if name != "no conversation to look at"}
        return {name: (one is not None, one and given_610(one[2])) for name, one in said.items()}
    guard = load_tool_240("hook_guard")
    root = guard.spare_root
    seen = looked(guard)
    inside = {"test output of the project", "was in git once", "no temporary folder", "through a link"}  # files of the project: KI-544
    own = [n for n, (_, may) in cases.items() if may and n not in inside and n in seen]
    check("610 574 all of them stop", all(stops for n, (stops, _) in seen.items()), [n for n, s in seen.items() if not s[0]])
    check(f"610 574 its own ({len(own)}): given the line", all(seen[n][1] and "--made-here" in seen[n][1] for n in own), [n for n in own if not seen[n][1]])
    fine = {"not there", "filled just before"}  # what is there is its own
    wrong = [n for n, (_, may) in cases.items() if not may and n in seen and n not in inside | fine and seen[n][1]]
    check("610 574 not its own, or not known: nothing offered", not wrong, {n: seen[n] for n in wrong})
    move = f'python -I -X utf8 "{(TOOLS / "delete_guard.py").as_posix()}" --trash --made-here --root "{pad}" '
    with far_temp_541(tmp / "far"):
        for name in ("nobody", "mixed", "there_before", "other_talk", "both", "busy", "links", "repo_in_it", "reported"):
            check(f"610 574 the line by hand for {name}: stopped", guard.asks_first(k.call(f'{move}"{pad}/{name}"')) is not None)
        check("610 574 the line that was given: goes", guard.asks_first(k.call(seen["its own folder"][1])) is None, seen["its own folder"][1])
        check("610 574 and in another conversation it does not", guard.asks_first({**k.call(seen["its own folder"][1]), "transcript_path": "gone.jsonl"}) is not None)
    env = dict(os.environ, TEMP=pad, TMP=pad, TMPDIR=pad)

    def do(line):
        with own_clock():
            return subprocess.run([sys.executable, *shlex.split(line)[1:]], cwd=k.repo, env=env, capture_output=True, encoding="utf-8", timeout=120)
    was = {p.relative_to(k.pad).as_posix(): p.read_bytes() for p in (k.pad / "run1").rglob("*") if p.is_file()}
    moved = do(seen["its own folder"][1])
    back = do(next(iter(re.findall(r"找回：(.+)", moved.stdout)), "python -c 1"))
    check("610 574 it is moved, and comes back as it was", moved.returncode == 0 and (k.pad / ".dw_trash").is_dir() and back.returncode == 0
          and was and {p.relative_to(k.pad).as_posix(): p.read_bytes() for p in (k.pad / "run1").rglob("*") if p.is_file()} == was, (moved.stdout, moved.stderr, back.stdout))
    plain = do(f'python -I "{TOOLS / "delete_guard.py"}" --trash "{pad}/run1"')
    check("610 574 without --made-here the program moves nothing from outside", plain.returncode == 1 and (k.pad / "run1").is_dir(), plain.stdout)
    join, ann = "/".join, ("C:", "users", "ann")  # put together here: a whole path in a public file is taken for a real one
    his, temp = join(ann), join((*ann, "appdata", "local", "temp"))
    for parts, want in ((("D:", "tmp", "a", "b.txt"), ("D:", "tmp")), (("D:", "b.txt"), None), ((*ann, "x", "b.txt"), None), (("D:", "documents", "b.txt"), None), (("", "home", "ann", "b.txt"), None),
                        (("", "srv", "a", "b.txt"), ("", "srv")), (("", "b.txt"), None), ((temp, "a.txt"), (temp,)), (("E:", "me", "a.txt"), None)):
        got = root(join(parts), [temp], his if parts[0] != "E:" else join(("E:", "me")))
        check(f"610 574 the recycle folder of {parts}: {want}", got[0] == (want and join(want)), got)
    for name, case, old, new in (("whose it is", "made while nobody's call ran", "if not alone and not made_alone(call, real, found, end):", "if False:"),
                                 ("a report", "a report in it", "if any(HANDED.search(os.path.basename(p)) for p, _ in found) or config and named", "if config and named")):
        module = mutant(TOOLS / "hook_guard.py", [(old, new)], "f610_spare")
        if module is not None:
            killed(f"610 574 {name}", looked(module)[case][1])


def test_610_541_its_own_temporary_files(tmp):
    """KI-541 A: all of it made by this conversation, in a temporary folder, never in git, no link, no evidence, nobody else's file: no question. One of them
    missing, or not known: the question as before."""
    cases, k = room_541(tmp)
    (tmp / "far").mkdir()

    def wrong(module, *only):
        module.DELETE_CHECK["skip"] = []  # the test lies in a folder called Temp or tmp, where a name on the line is enough, as in 6.0.1
        with far_temp_541(tmp / "far"):
            return [f"{name}: {'asked' if may else 'let through'}" for name, (call, may) in cases.items() if (not only or name in only) and (module.asks_first(call) is None) != may]
    left = wrong(load_tool_240("hook_guard"))
    check(f"610 541 its own, and all others ({len(cases)})", not left, left)
    with own_clock():
        code = subprocess.run([sys.executable, "-I", "-X", "utf8", str(TOOLS / "hook_guard.py"), "--rules", str(TOOLS / "guard_rules.json"), "--mode", "block"], capture_output=True, encoding="utf-8",
                              input=json.dumps(cases["its own folder"][0]), env=dict(os.environ, TEMP=str(tmp / "far"), TMP=str(tmp / "far"), TMPDIR=str(tmp / "far")), timeout=120)
    check("610 541 the hook lets it go in every mode", code.returncode == 0 and "G10" not in code.stdout + code.stderr, code.stdout + code.stderr)
    settings = k.repo / "DIRECTOR" / "director_work.json"
    kept, guard = settings.read_text(encoding="utf-8"), load_tool_240("hook_guard")
    guard.DELETE_CHECK["skip"] = []
    for name, dirs in (("nothing registered", []), ("a whole disk", [pathlib.Path(tmp).anchor]), ("the folder the project stands in", [str(tmp)]), ("the project itself", [".."])):
        _write_text(settings, json.dumps({"runtime": {"temp": {"dirs": dirs}}}))
        with far_temp_541(tmp / "far"):
            check(f"610 541 {name}: asked", guard.asks_first(cases["its own folder"][0]) is not None)
    _write_text(settings, kept)
    with far_temp_541(k.pad):
        check("610 541 the folder of the system counts without being registered, but not the whole of it", guard.asks_first(cases["its own folder"][0]) is None and guard.asks_first(cases["the whole folder"][0]) is not None)
    for name, seen, old, new in (
            ("a file nobody's call made", "made while nobody's call ran", "        if not during(latest if real is None else real) or", "        if False and"),
            ("where it lies", "no temporary folder", "            if root is None or full", "            root = root or os.path.dirname(full)\n            if full"),
            ("evidence", "evidence", " or any((full + \"/\").startswith(e + \"/\") or (e + \"/\").startswith(full + \"/\") for e in evidence):\n                return False", ":\n                return False"),
            ("a link in it", "a link in it leads outside", "            if is_link(info) or one.name", "            if one.name"), ("a repository in it", "a repository in it", ' or one.name.lower() == ".git"', ""),
            ("history", "was in git once", ' or git_text(base, "log", "--all", "-1", "--format=%h", "--", path) != ""', ""), ("a report in it", "a report in it", "if any(HANDED.search(os.path.basename(p)) for p, _ in found) or not made_alone", "if not made_alone"),
            ("a report names it", "a report names it", "            if named_in_papers([full], papers", "            if False and named_in_papers([full], papers"), ("other conversations", "another conversation wrote into it", "    for talk in others:\n", "    for talk in ():\n"),
            ("a subagent at work", "of a subagent at work", "        if time.time() - os.path.getmtime(path) > AT_REST or re", "        if True or re"), ("what is not there", "a wildcard that takes nothing", "                return False  # nothing is there now", "                pass  # nothing is there now"), ("filled just before", "filled just before", "                return False  # what this line puts", "                pass  # what this line puts")):
        module = mutant(TOOLS / "hook_guard.py", [(old, new)], "f610_541_own")
        if module is not None:
            killed(f"610 541 {name}", wrong(module, seen))


def test_610_515_a_status_is_one_word(tmp):
    """KI-515: a status cell was closed when one of the words stood anywhere in it: 不做會出事，要先修 counted as 不做."""
    issues = load_tool_240("known_issues_check")
    want = {"不做": "closed", "延後（下一版，DD-5）": "closed", "waiting (data)": "closed", "`done`": "done", "open": "open",
            "不做會出事，要先修": None, "還沒延後，照做": None, "不能不做": None, "wontfix is wrong here": None, "不做：不做會出事": None}
    left = {cell: issues.status_kind(cell) for cell in want}
    check("610 515 one of the fixed words, or unknown", left == want, left)
    module = mutant(TOOLS / "known_issues_check.py", [("    if word in CLOSE_WORDS:", "    if any(w in word for w in CLOSE_WORDS):")], "f610_515")
    if module is not None:
        killed("610 515 a word in a sentence", {c: module.status_kind(c) for c in want} != want)


def test_610_q26_no_model_is_written_down(tmp):
    """The second look of hook_guard.py --review names no model: the rules file may, else the one claude is set to."""
    guard = load_tool_240("hook_guard")
    data = guard.load_rules(str(TOOLS / "guard_rules.json"))
    check("610 q26 the rules file names none", data["review"]["model"] is None and not guard.review_problems(data["review"]), data["review"])
    kept = os.environ.get("CLAUDE_CODE_EXECPATH")
    os.environ["CLAUDE_CODE_EXECPATH"] = "claude"
    try:
        check("610 q26 no --model then, and the one that is set else", "--model" not in guard.review_command(None, "x")[0] and guard.review_command("m-1", "x")[0][2:4] == ["--model", "m-1"])
    finally:
        os.environ.pop("CLAUDE_CODE_EXECPATH") if kept is None else os.environ.update(CLAUDE_CODE_EXECPATH=kept)
    names = {p.name: re.findall(r'"(?:claude-)?(?:haiku|sonnet|opus|fable)[\w.-]*"', p.read_text(encoding="utf-8")) for p in (TOOLS / "guard_rules.json", TOOLS / "hook_guard.py", TOOLS / "consent.py")}
    check("610 q26 no name of a model in the guard", not any(names.values()), names)


def test_610_deploys_wait_for_a_yes(tmp):
    """A production deploy to a public site ran without a question: it is publishing. A file that git rm takes away comes back from git."""
    repo = tmp / "f610_deploy"
    f502_write(repo, {"a.txt": "x\n", "b/c.txt": "x\n"})
    for argv in (["init", "-q"], ["add", "-A"], ["-c", "user.name=t", "-c", "user.email=t@example.invalid", "commit", "-q", "-m", "x"]):
        subprocess.run(["git", "-C", str(repo), *argv], check=True, capture_output=True)
    guard = load_tool_240("hook_guard")
    asks = lambda line, tool="Bash": (guard.asks_first({"tool_name": tool, "tool_input": {"command": line}, "cwd": str(repo), "session_id": "s"}) or (None,))[0]  # noqa: E731
    stop = ("vercel --prod", "vercel deploy --prod --yes", "npx vercel@latest --prod", "firebase deploy", "firebase deploy --only hosting", "npx -y firebase-tools deploy", "netlify deploy --prod --dir=dist",
            "pnpm dlx netlify-cli deploy --prod", "fly deploy", "flyctl deploy --remote-only", "wrangler deploy", "npx wrangler pages deploy dist", "railway up", "cd b && vercel --prod", "npm run build && firebase deploy")
    go = ("vercel dev", "vercel ls", "vercel logs x", "firebase emulators:start", "firebase deploy --dry-run", "netlify status", "netlify dev", "fly logs", "fly status", "wrangler dev", "npx vite build",
          "npm run build", "git rm a.txt", "git rm -r b", "git rm --cached a.txt", "echo vercel --prod")
    check("610 deploy: each is asked about", {x: asks(x) for x in stop} == dict.fromkeys(stop, "G20"), {x: asks(x) for x in stop})
    check("610 deploy: PowerShell too", asks("vercel deploy --prod", "PowerShell") == "G20")
    check("610 deploy: looking, building, trying and git rm are not", not any(asks(x) for x in go), [x for x in go if asks(x)])
    piece = guard.run_action("npx vercel@latest deploy --prod", "bash", str(repo), guard.load_rules(str(TOOLS / "guard_rules.json")))[0]
    check("610 deploy: a yes names the program, not npx", piece["head"] == "npx vercel@latest", piece)

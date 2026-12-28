"""6.1.0 KI-598, the guard: a delete is judged by where the thing really lies, not only by how the line spells it. A link in a scratch folder led into a
project and the delete of its files was not asked about (6.0.1 too); a project opened through a link on another disk had every delete end in an error."""
import tempfile


@contextlib.contextmanager
def g598_system_temp(top):
    kept, tempfile.tempdir = tempfile.tempdir, str(top)
    try:
        yield
    finally:
        tempfile.tempdir = kept


def g598_file(path):
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text("x = 1\n", encoding="utf-8")
    return path


def test_610_598_guard_a_link_in_a_scratch_folder(tmp):
    """The test itself lies in a folder called Temp or tmp, where every name would do: here my_pad and other_pad are the scratch folders by name."""
    top = pathlib.Path(os.path.realpath(tmp)) / "g598"
    pad, other, repo, disk, links = top / "my_pad", top / "other_pad", top / "repo", top / "disk", []
    for path in (pad / "a.txt", pad / "dir/b.txt", other / "c.txt", repo / "src/app.py", repo / "src/__pycache__/app.pyc", repo / "DIRECTOR/DIRECTOR_LOG.md", disk / "d.txt", top / "far/f.txt"):
        g598_file(path)
    git225(repo, "init", "-q")

    def link(at, to):
        why = ki329_link(at, to)
        links.append(at)
        return skip("598 guard link", why) if why else True
    (pad / "many" / "one").mkdir(parents=True)
    try:
        if not all([link(pad / "in", repo), link(pad / "many/one/in", repo), link(pad / "over", other), link(top / "temp_link", disk), link(repo / "my_pad", repo / "src")]):
            return
        gone = g598_file(top / "gone/x.txt").parent
        link(pad / "broken", gone)
        shutil.rmtree(gone)
        try:
            os.symlink(repo / "src/app.py", pad / "file.py")
            links.append(pad / "file.py")
        except OSError as error:  # Windows without the right to make one
            skip("598 guard link to a file", str(error))
        guard, p, r = load_tool_240("hook_guard"), pad.as_posix(), repo.as_posix()
        guard.DELETE_CHECK["skip"] = ["**/my_pad/**", "**/other_pad/**", "**/__pycache__/**"]
        guard.DELETE_CHECK["shared"] = []

        def asked(command, tool="Bash", cwd=repo):
            return guard.asks_first({"session_id": "s-598-guard", "cwd": str(cwd), "tool_name": tool, "tool_input": {"command": command}}) is not None
        stops = [f'rm "{p}/in/src/app.py"', f'rm -rf "{p}/in/src"', f'rm -rf "{p}/in"', f'rm -rf "{p}/in/"', f'rm {p}/in/src/*.py', f'rm {p}/*/src/app.py', f'rm {p}/many/*/in/src/app.py', f'rm {p}/in/$DW_NO_SUCH_NAME',
                 f'rm "{p}/a.txt" "{p}/in/src/app.py"', f'rm "{p}/over/../repo/src/app.py"', f'L={p}/in; rm "$L/src/app.py"', "rm my_pad/app.py", f'cd "{p}" && rm in/src/app.py', f'rm "{r}/src/app.py"',
                 f'find "{p}/in/src" -name "*.py" -delete']
        goes = [f'rm "{p}/a.txt"', f'rm -rf "{p}/dir"', f'rm {p}/*.txt', f'rm {p}/dir/*', f'rm "{p}/over/c.txt"', f'rm "{p}/broken"', f'rm "{p}/not_there.txt"', "rm -rf */__pycache__", f'rm {p}/*/b.txt', f'rm -rf {p}/*/no_such_name',
                "rm -rf src/__pycache__", 'rm -rf "$SOMEWHERE/my_pad/x"', f'rm {p}/$DW_NO_SUCH_NAME', f'rm "{p}/over/../in/src/app.py"']
        if (pad / "file.py").is_symlink():
            goes.append(f'rm "{p}/file.py"')
            stops.append(f'shred "{p}/file.py"')
        with g598_system_temp(top / "far"):
            left = [c for c in stops if not asked(c)]
            check(f"598 guard: a link leads out of the scratch folder: asked ({len(stops)})", not left, left)
            left = [c for c in goes if asked(c)]
            check(f"598 guard: what lies in a scratch folder: not asked ({len(goes)})", not left, left)
            check("598 guard: PowerShell the same", asked(f"Remove-Item -Recurse -Force '{p}/in/src'", "PowerShell") and not asked(f"Remove-Item -Force '{p}/a.txt'", "PowerShell"))
            if os.name == "nt":  # a .. behind a link: Git Bash goes up from where it leads (the two of the lists above), PowerShell from where it stands
                check("598 guard: PowerShell reads .. by the name", asked(f"Remove-Item '{p}/over/../in/src/app.py'", "PowerShell"))
        guard.DELETE_CHECK["skip"] = ["**/temp_link/**"]
        with g598_system_temp(top / "temp_link"):
            check("598 guard: the temporary folder of the system is a link itself", not asked(f'rm "{(top / "temp_link/d.txt").as_posix()}"'))
        with g598_system_temp(top / "far"):
            check("598 guard: another link of such a name is not", asked(f'rm "{(top / "temp_link/d.txt").as_posix()}"'))
    finally:
        for at in links:
            if os.path.lexists(at):
                os.unlink(at) if at.is_symlink() else ki329_unlink(at)
    check("598 guard: nothing of the project went", (repo / "src/app.py").is_file() and (disk / "d.txt").is_file())


def test_610_598_guard_the_names_of_git_bash(tmp):
    """Git Bash on Windows: /tmp is the temporary folder of the user and /c/x lies on drive c. Read as folders of the disk nothing was there, so nothing was asked about."""
    top = pathlib.Path(os.path.realpath(tmp)) / "g598"
    pad, repo, rt, guard = top / "my_pad", top / "repo", load_tool_240("_runtime"), load_tool_240("hook_guard")
    for path in (pad / "a.txt", pad / "dir/b.txt", repo / "src/app.py", repo / "DIRECTOR/DIRECTOR_LOG.md"):
        g598_file(path)
    git225(repo, "init", "-q")
    if os.name != "nt":
        check("598 guard: anywhere else a name is what it says", [rt.git_bash(n) for n in ("/tmp/x", "/c/x", "x")] == ["/tmp/x", "/c/x", "x"], "")
        return
    why = ki329_link(pad / "in", repo)
    if why:
        return skip("598 guard names of Git Bash", why)
    kept = {k: os.environ.get(k) for k in ("TEMP", "TMP")}
    p, r = pad.as_posix(), repo.as_posix()
    drive = "/" + r[0].lower() + r[2:]

    def left(guard, commands, want, tool="Bash"):
        guard.DELETE_CHECK.update(skip=["**/my_pad/**", "**/tmp/**"] if "/tmp/" not in p.lower() + "/" else ["**/my_pad/**"], shared=[])
        ask = lambda c: guard.asks_first({"session_id": "s-598-guard", "cwd": str(repo), "tool_name": tool, "tool_input": {"command": c}}) is not None  # noqa: E731
        return [c for c in commands if ask(c) != want]
    ways = ["rm /tmp/in/src/app.py", 'rm "/tmp/in/src/app.py"', "rm -rf /tmp/in", "rm -rf /tmp/in/src", "rm /tmp/in/src/*.py", 'D=/tmp/in; rm "$D/src/app.py"', "rm /usr/../tmp/in/src/app.py", "cd /tmp && rm in/src/app.py",
            "cd /tmp/in && rm src/app.py", 'find /tmp/in/src -name "*.py" -delete', "rm /tmp/a.txt /tmp/in/src/app.py", f"rm {drive}/src/app.py", f"rm -rf {drive}/src", f"rm /cygdrive{drive}/src/app.py"]
    try:
        os.environ.update(TEMP=str(pad), TMP=str(pad))
        with g598_system_temp(pad):
            wrong = left(guard, [f'rm "{p}/in/src/app.py"', 'rm "$TEMP/in/src/app.py"', f'rm -rf "{p}/in"', *ways], True)
            check(f"598 guard: a link in the temporary folder, by each name Git Bash has for it: asked ({len(ways) + 3})", not wrong, wrong)
            wrong = left(guard, ['Remove-Item "$env:TEMP/in/src/app.py"', 'Remove-Item "$env:TMP/in/src/app.py"'], True, "PowerShell")
            check("598 guard: PowerShell by its names: asked", not wrong, wrong)
            free = ["rm /tmp/a.txt", "rm -f /tmp/*.txt", "rm -rf /tmp/dir", "rm /tmp/not_there.txt", 'rm "$TEMP/a.txt"', f'rm "{p}/a.txt"', f"rm {drive}/not_there.txt"]
            wrong = left(guard, free, False)
            check(f"598 guard: an ordinary file in /tmp: not asked ({len(free)})", not wrong, wrong)
            check("598 guard: in PowerShell /tmp is a folder of the disk", guard.lies_in("/tmp/in/x", r, lambda _: True, bash=False)[0].endswith(":/tmp/in/x") and guard.lies_in("/tmp/in/x", r, lambda _: True)[0].endswith("/repo/x"),
                  guard.lies_in("/tmp/in/x", r, lambda _: True, bash=False))
            for name, old, new in (("/tmp as a folder of the disk", 'text = git_bash()(text) if text[:1] == "/" else text', 'text = re.sub(r"^/([A-Za-z])(?=/|$)", r"\\1:", text)'),
                                   ("the names of the delete as they are written", "    return arg_path(word if named == written else named, cwd)", "    return arg_path(word, cwd)")):
                broken = mutant(TOOLS / "hook_guard.py", [(old, new.replace("\\\\", "\\"))], "g598_bash")
                if broken is not None:
                    killed(f"598 guard, Git Bash: {name}", bool(left(broken, [ways[0], ways[-3]], True)))
        check("598 guard: the other folders of Git Bash are no temporary ones", [rt.git_bash(n) for n in ("/usr/x", "/etc/x", "/tmpx", "//tmp/x", "tmp/x")] == ["/usr/x", "/etc/x", "/tmpx", "//tmp/x", "tmp/x"], "")
        check("598 guard: the drives", [rt.git_bash(n) for n in ("/c/x", "/c", "/c/../tmp/x")] == ["c" ":/x", "c:", p + "/x"], [rt.git_bash(n) for n in ("/c/x", "/c", "/c/../tmp/x")])
    finally:
        for key, value in kept.items():
            os.environ.pop(key, None) if value is None else os.environ.__setitem__(key, value)
        ki329_unlink(pad / "in")
    check("598 guard: nothing went", (repo / "src/app.py").is_file() and (pad / "a.txt").is_file())


def test_610_598_guard_the_line_it_prints(tmp):
    """The way to the recycle folder names the file from where the line runs, and works there."""
    top = pathlib.Path(os.path.realpath(tmp)) / "g598"
    repo, guard = top / "away/repo", load_tool_240("hook_guard")
    g598_file(repo / "DIRECTOR/DIRECTOR_LOG.md")
    git225(repo, "init", "-q")
    guard.DELETE_CHECK["skip"] = []
    ways = {"whole": repo, "link": top / "link", "link to src": top / "link_to_src"}
    (repo / "src").mkdir()
    talk = g598_file(top / "host/projects/p/s-598-guard.jsonl")  # with it the program knows that no other conversation uses the file
    talk.write_text(json.dumps({"type": "user", "timestamp": "2026-12-27T01:00:00.000Z", "cwd": str(repo), "message": {"role": "user", "content": "go on"}}) + "\n", encoding="utf-8")
    for how, leads in (("link", repo), ("link to src", repo / "src")):
        why = ki329_link(ways[how], leads)
        if why:
            skip(f"598 guard {how}", why)
            del ways[how]
    try:
        for how, cwd in ways.items():
            for said in ("a relative name", "a whole name"):
                file = g598_file(repo / "src/new.py")
                near = "new.py" if how == "link to src" else "src/new.py"
                name = near if said == "a relative name" else (cwd / near).as_posix()
                found = guard.asks_first({"session_id": "s-598-guard", "cwd": str(cwd), "transcript_path": str(talk), "tool_name": "Bash", "tool_input": {"command": f'rm "{name}"'}})
                line = re.search(r'"([^"\n]*delete_guard\.py)" --trash (\S+)$', found[2] if found else "", re.M)
                check(f"598 guard {how}, {said}: named from where it runs", line is not None and line[2] == near, found and found[2][:600])
                done = subprocess.run([sys.executable, "-I", "-X", "utf8", line[1], "--trash", line[2]], cwd=cwd, capture_output=True, encoding="utf-8", errors="replace", timeout=120) if line else None
                check(f"598 guard {how}, {said}: and it moves the file", done is not None and done.returncode == 0 and not file.exists() and (repo / ".dw_trash").is_dir(), done and done.stdout + done.stderr)
    finally:
        for how in ("link", "link to src"):
            if how in ways:
                ki329_unlink(ways[how])
    if os.name == "nt":
        there, here = "Q" ":/p/src/new.py", "R" ":/open"  # two made-up disks
        check("598 guard: on another disk the whole name, no error", guard.near_name(there, here) == there, guard.near_name(there, here))

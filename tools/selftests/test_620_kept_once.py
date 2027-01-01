"""6.2.0: two checks look at the same action at the same second. One kept the old version, the other found its copy gone and stopped the action:
"no git, and the old version could not be kept"."""


def no_git_620(tmp, name):
    """A project without git (DIRECTOR/ beside a repository), a note of its own, and a repository below it with one committed file."""
    top = (tmp / name / "work").resolve()
    f502_write(top, {"DIRECTOR/DIRECTOR_LOG.md": "x\n", "DIRECTOR/.dw_state/x.json": "{}", "note.md": "old\n", "repo/app.js": "old\n", "repo/new.js": "old\n"})
    for args in (("init", "-q"), ("add", "app.js"), ("-c", "user.name=t", "-c", "user.email=t@example.invalid", "commit", "-q", "-m", "x")):
        subprocess.run(["git", "-C", str(top / "repo"), *args], check=True, capture_output=True)
    return top


def kept_620(common, top):
    return sorted(pathlib.PurePath(e["original"]).name.split(".old-")[0] for e in common.trash_entries(top))


def twice_620(hints, top, session):
    """What both of two checks say: the second starts while the first has made its copy and has not yet moved it."""
    state, common, said, load = top / "DIRECTOR/.dw_state", hints._load("_common"), [], hints._load
    real, calls = common.trash, []

    def keep():
        return hints.keep_old("Write", {"file_path": str(top / "note.md")}, "", str(top), state, session)

    def trash(*args, **more):
        calls.append(1)
        if len(calls) == 1:
            said.append(keep())
        return real(*args, **more)
    common.trash, hints._load = trash, lambda name: common if name == "_common" else load(name)
    try:
        first = keep()
        return [first, *said]
    finally:
        common.trash, hints._load = real, load


def test_620_two_checks_keep_it_once(tmp):
    """Both let the action go on, and there is one old version with the old text."""
    top, hints = no_git_620(tmp, "k620k"), load_tool_240("rule_hints")
    common = hints._load("_common")
    said = twice_620(hints, top, "s1")
    check("ki620 both checks let it go on", said == ["", ""], said)
    kept = [e for e in common.trash_entries(top) if pathlib.PurePath(e["original"]).name.startswith("note.md.old-")]
    check("ki620 kept once, as it was", len(kept) == 1 and pathlib.Path(kept[0]["stored"]).read_text(encoding="utf-8") == "old\n", kept)
    module = mutant(TOOLS / "rule_hints.py", [("            except FileExistsError:\n                continue\n", "            except FileExistsError:\n                pass\n")], "ki620_keep")
    if module is not None:
        again = no_git_620(tmp, "k620m")
        said = twice_620(module, again, "s1")
        killed("ki620 the second one makes its own", [x for x in said if x])


def test_620_what_git_has_is_not_kept_again(tmp):
    """A committed file as it is: git has it. A changed one, one git does not know and one marked as not looked at are kept."""
    top, hints = no_git_620(tmp, "k620g"), load_tool_240("rule_hints")
    common, state, repo = hints._load("_common"), top / "DIRECTOR/.dw_state", top / "repo"

    def write(name, session):
        return hints.keep_old("Write", {"file_path": str(repo / name)}, "", str(top), state, session)
    check("ki620 committed: nothing to keep", write("app.js", "a") == "" and kept_620(common, top) == [], kept_620(common, top))
    check("ki620 not in git yet: kept", write("new.js", "a") == "" and kept_620(common, top) == ["new.js"], kept_620(common, top))
    subprocess.run(["git", "-C", str(repo), "update-index", "--skip-worktree", "app.js"], check=True, capture_output=True)
    (repo / "app.js").write_text("changed\n", encoding="utf-8")
    check("ki620 changed, though git was told not to look: kept", write("app.js", "b") == "" and kept_620(common, top) == ["app.js", "new.js"], kept_620(common, top))


def test_620_a_number_in_the_trash_is_taken_once(tmp):
    """Ten programs put a file away at the same second: ten folders, and none of them fails."""
    import concurrent.futures
    import datetime
    top, common, now = tmp / "k620t", load_tool_240("_common"), datetime.datetime(2027, 1, 1, tzinfo=datetime.timezone.utc)
    f502_write(top, {f"f{i}.txt": f"{i}\n" for i in range(10)})
    with concurrent.futures.ThreadPoolExecutor(10) as pool:
        made = list(pool.map(lambda i: common.trash(top / f"f{i}.txt", top, use_system=False, now=now)["stored"], range(10)))
    check("ki620 each has its own folder", len({pathlib.Path(p).parent for p in made}) == 10 and all(pathlib.Path(p).is_file() for p in made), made)

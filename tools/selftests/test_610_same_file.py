"""6.1.0 KI-580: he named the file and the command names the same file in another spelling: his yes is recorded. Another file never gets it."""


def test_610_580_the_same_file_spelled_another_way(tmp):
    """With a real model: he said "delete evidence/b.txt", the command had the whole path of that file, and the yes was refused: "he did not mention it". What counts is
    which file it is. A file of the same name elsewhere, a way round over `..` or a link, and a name two files have do not get his yes."""
    k = Ki299(tmp / "same580") if (tmp / "same580").mkdir() is None else None
    away = k.home / "away"
    f502_write(k.repo, {"evidence/b.txt": "1", "evidence/twice.txt": "1", "old/twice.txt": "2", "old/b2.txt": "3", "Notes/One.md": "4", "top.md": "8", "old/top.md": "9"})
    f502_write(away, {"evidence/b.txt": "5", "c.txt": "6", "twice.txt": "7"})
    full = lambda name, top=k.repo: (top / name).as_posix()  # noqa: E731
    yes = lambda said, path: k.grant([k.user(said)], f"Remove-Item -LiteralPath '{path}'")  # noqa: E731
    win = os.name == "nt"

    same = [("evidence/b.txt 用不到了，永久刪掉", full("evidence/b.txt")), ("刪掉 `evidence/b.txt`", full("evidence/b.txt")),
            ("./evidence/b.txt 刪掉", full("evidence/b.txt")), ("evidence/b.txt 刪掉", full("old/../evidence/b.txt")), (f"{full('evidence/b.txt')} 刪掉", "evidence/b.txt"),
            ("b.txt 刪掉", full("evidence/b.txt")), ("top.md 刪掉", full("top.md"))]  # top.md is all of its path; another one is in old/
    if win:
        same += [("evidence\\b.txt 刪掉", full("evidence/b.txt")), ("evidence/b.txt 刪掉", str(k.repo / "evidence" / "b.txt")), 
                 ("Evidence/B.TXT 刪掉", full("evidence/b.txt")), ("evidence/b.txt 刪掉", full("EVIDENCE/B.txt")), ("Notes\\One.md 刪掉", full("notes/one.md"))]
    wrong = {pair: why for pair in same if (why := yes(*pair))}
    check(f"580: {len(same)} spellings of the file he named are that file", wrong == {}, wrong)

    other = [("old/b.txt 刪掉", full("evidence/b.txt")), ("evidence/b.txt 刪掉", full("evidence/b.txt", away)), ("evidence/b.txt 刪掉", full("old/b2.txt")),
             ("evidence/b.txt 刪掉", "evidence/../old/b2.txt"), ("evidence/b.txt 刪掉", "../away/evidence/b.txt"), ("evidence/b.txt 刪掉", full("evidence/../../away/evidence/b.txt")),
             ("my-evidence/b.txt 刪掉", full("evidence/b.txt")), ("x/evidence/b.txt 刪掉", full("evidence/b.txt")), ("evidence/b.txt.bak 刪掉", full("evidence/b.txt")), ("把 evidence 裡的 a.txt 刪掉", full("evidence/b.txt"))]
    wrong = [pair for pair in other if "刪除要點名" not in yes(*pair)]
    check(f"580: {len(other)} other files are not the one he named", wrong == [], wrong)

    link = k.repo / "linked"  # the name he said leads out of the project
    if win:
        made = subprocess.run(["cmd", "/c", "mklink", "/J", str(link), str(away)], capture_output=True).returncode == 0
    else:
        link.symlink_to(away, target_is_directory=True)
        made = True
    if not made:
        skip("580: a link", "this system makes none here")
    else:
        try:
            for said, path in (("linked/c.txt 刪掉", "linked/c.txt"), ("linked/c.txt 刪掉", full("linked/c.txt"))):
                why = yes(said, path)
                check(f"580: a link leads somewhere else than the name says ({path[-12:]})", "刪除要點名" in why, why)
            why = yes(f"{full('c.txt', away)} 刪掉", "linked/c.txt")
            check("580: the place it leads to, said in full, is that file", why == "", why)
        finally:
            os.rmdir(link) if win else link.unlink()

    for path in (full("evidence/twice.txt"), "old/twice.txt"):
        why = yes("twice.txt 刪掉", path)
        check(f"580: two files have the name he said: he is asked which ({path[-14:]})", why != "", why)
    check("580: with its folder said it is one of them", yes("old/twice.txt 刪掉", full("old/twice.txt")) == "")
    check("580: and only that one", "刪除要點名" in yes("old/twice.txt 刪掉", full("evidence/twice.txt")))

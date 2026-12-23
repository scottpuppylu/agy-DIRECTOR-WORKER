"""6.0.0 KI-379: a test that is right one time and wrong another is written down."""


def test_b1_unstable_groups_are_written_down(tmp):
    """selftest --jobs and repeat_groups on a small suite with a group that only passes the second time it runs."""
    repo = f502_tier_repo(tmp / "b1_379")
    suite, marks = repo / "tools" / "selftest.py", repo / "began"
    marks.mkdir()
    for name in ("repeat_groups", "audit_log", "_common", "_runtime", "secret_mask"):  # what writes the register (KI-379)
        shutil.copy(TOOLS / f"{name}.py", repo / "tools" / f"{name}.py")
    text = suite.read_text(encoding="utf-8")
    slow = f'mark = pathlib.Path("{marks.as_posix()}") / "x"\n    if not mark.exists():\n        mark.write_text("x")\n        raise subprocess.TimeoutExpired("x", 1)\n    check("zz beta", True)'
    suite.write_text(text.replace('\n    check("zz beta", "beta.py" and True)', "\n    " + slow), encoding="utf-8")

    def again():
        (marks / "x").unlink(missing_ok=True)
        return f502_tier_run(repo, "--jobs", "2", "--first", "test_zz_other")

    def tool(*args):
        return run("repeat_groups.py", "--repo", repo, *args)
    code, out = again()
    check("b1 379: the first time: written down, the run passes", code == 0 and "FLAKY test_zz_beta 第 1 次" in out, out[-500:])
    code, out = tool("--flaky")
    check("b1 379: only the unstable one is listed", code == 0 and "test_zz_beta" in out and "test_zz_alpha" not in out and "1 open" in out, out)
    code, out = again()
    check("b1 379: the second time without a cause fails", code == 1 and "第 2 次" in out and "--why test_zz_beta" in out, out[-500:])
    check("b1 379: an empty cause is none", tool("--why", "test_zz_beta", "—")[0] == 2 and tool("--why", "test_zz_alpha", "x")[0] == 2)
    tool("--why", "test_zz_beta", "等不到另一個程序")
    code, out = again()
    check("b1 379: the third time needs a work order", code == 1 and "第 3 次" in out and "工單編號" in out, out[-500:])
    tool("--why", "test_zz_beta", "等不到另一個程序", "--order", "KI-379")
    code, out = again()
    check("b1 379: with cause and order it goes on", code == 0 and "工單：KI-379" in out, out[-500:])
    tool("--fixed", "test_zz_beta", "改成等到有回應")
    code, out = again()
    check("b1 379: repaired: counted anew", code == 0 and "第 1 次" in out, out[-500:])
    suite.write_text(text, encoding="utf-8")
    code, out = tool("--count", "2", "test_zz_alpha")
    check("b1 379: a stable group is not written down", code == 0 and "test_zz_alpha" not in tool("--flaky")[1], out)
    check("b1 379: nothing of it is part of a commit", "flaky" not in rel_git(repo, "status", "--porcelain", "--ignored"))

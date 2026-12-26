"""6.0.0 KI-417: a line that only names a command (a report, a search word, a commit message) is not that command, and a command that is
really run is found in every form, code in a here-document included. Real case: a report that named the approve command was stopped."""

RUN_417 = "python DIRECTOR/tools/consent.py grant"
TEXT_417 = [("Bash", "python - <<'EOF'\nfrom pathlib import Path\np = Path('KNOWN_ISSUES.md')\np.write_text(p.read_text() + 'KI-9: run consent.py grant after his yes\\n')\nEOF"),
            ("Bash", "cat > r.md <<'EOF'\nrun consent.py grant --message x, it isn't run here\nEOF"), ("Bash", "echo \"consent.py grant\""),
            ("Bash", "git commit -m 'consent.py read: show how many are left'"), ("Bash", "LC_ALL=C grep -rn 'consent.py grant' docs"),
            ("Bash", "X=1 git commit -m \"$(cat <<'EOF'\nKI-417: it isn't run\n\nsay \"consent.py grant\" # 3\nEOF\n)\""),
            ("Bash", "python -I tools/consent.py messages && python tools/x.py read"), ("Bash", "python -I -X utf8 tools/consent.py show 5 | grep read"),
            ("Bash", "for f in a b; do python tools/consent.py status; done"), ("Bash", "ls # consent.py grant"),
            ("Bash", "python tools/selftest.py --only test_consent_read"), ("PowerShell", "Select-String 'consent.py grant' README.md"),
            ("PowerShell", "Write-Output 'consent.py done'")]
RUNS_417 = [("Bash", line) for line in (
    RUN_417, "X=1 " + RUN_417, f"X=1 bash -c \"bash -c '{RUN_417}'\"", f"echo '{RUN_417}' | bash", f"bash <<'EOF'\n{RUN_417}\nEOF", f"cat > r.md <<'EOF'\nnotes\nEOF\n{RUN_417}",
    "python - <<'EOF'\nimport subprocess\nsubprocess.run(['python', 'DIRECTOR/tools/consent.py', 'grant', '--message', 'x'])\nEOF",
    f"python - <<'EOF'\nimport os\nos.system('{RUN_417}')\nEOF", "python - <<'EOF'\nimport sys; sys.path.insert(0, 'tools')\nimport consent\nconsent.grant('x', [])\nEOF",
    "python -c \"import subprocess as s; c = ['python', 'tools/consent.py']; s.run(c + ['read'])\"", f"X='{RUN_417}'; $X", f"echo '{RUN_417}' > z.txt; bash z.txt",
    f"git -c core.pager='{RUN_417}' log", f"ls # it's text\n{RUN_417}", f"ls # <<EOF\n{RUN_417}\nEOF", f"echo() {{ \"$@\"; }}; echo {RUN_417}", f"cat <<EOF\n$({RUN_417})\nEOF",
    f"python - <<'EOF'\nfrom os import system as write\nwrite('{RUN_417}')\nEOF", "cp tools/consent.py a.py; python a.py grant", "python tools/consent.py $VERB", "python tools/con''sent.py ready 3",
    "find tools -name consent.py -exec python {} grant \\;", f"python - <<'EOF'\nfrom pathlib import Path\nPath('.git/hooks/pre-commit').write_text('{RUN_417}')\nEOF\ngit commit -m x",
    f"python - <<'EOF'\ndef go(c):\n    print(c)\ngo('{RUN_417}')\nEOF")] + [
    ("PowerShell", "Start-Process python -ArgumentList 'tools/consent.py','grant'"), ("PowerShell", f"$x = '{RUN_417}'; iex $x")]


def test_b1_a_name_in_text_is_not_run(tmp):
    """Only a line that is proved to be text goes on; what is run, or cannot be told, is stopped and the text says which piece. In the hook of
    a beginner's install (--hook pre-tool) too, which never asked who records the yes."""
    tmp = tmp / "own_text"  # its own folder: it leaves a state folder behind
    tmp.mkdir(exist_ok=True)
    import base64
    guard = load_tool_240("hook_guard")
    worker = lambda tool, line: {"agent_id": "a1", "tool_name": tool, "tool_input": {"command": line}}  # noqa: E731
    said = lambda tool, line, module=guard: module.consent_writer(worker(tool, line), None, None, "worker")  # noqa: E731
    bad = [("stopped", line, said(tool, line)) for tool, line in TEXT_417 if said(tool, line)] + [("let through", line) for tool, line in RUNS_417 if not said(tool, line)]
    check("b1 417: text goes on, what runs is stopped", not bad, bad)
    coded = base64.b64encode(RUN_417.encode("utf-16-le")).decode()
    check("b1 417: an encoded one", said("Bash", f"pwsh -e {coded}") and said("PowerShell", f"pwsh -e {coded}"))
    unsure = said(*RUNS_417[-3])
    check("b1 417: it names the piece, and what to do when it is only text", "go('python DIRECTOR/tools/consent.py grant')" in unsure and "Write、Edit" in unsure and "<" not in unsure, unsure)
    check("b1 417: the Director records", all(guard.consent_writer({"tool_name": tool, "tool_input": {"command": line}}, None, {}, "director") is None for tool, line in RUNS_417))
    module = mutant(TOOLS / "hook_guard.py", [("                if not fine:\n                    return command", "                if False:\n                    return command")], "b1_417_python")
    if module is not None:
        killed("b1 417: the code in a here-document is not read", [line for tool, line in RUNS_417 if not said(tool, line, module)])
    module = mutant(TOOLS / "hook_guard.py", [], "b1_417_broken")
    module.line_segments = None  # the reader fails: nothing is proved to be text
    check("b1 417: a line that cannot be read is searched whole", all(said(tool, line, module) for tool, line in RUNS_417), [line for tool, line in RUNS_417 if not said(tool, line, module)])
    config = tmp / "b1_417.json"
    config.write_text(json.dumps({"runtime": {"roles": {"director_sessions": ["boss"]}}}), encoding="utf-8")
    him, peer = tmp / "b1_him.jsonl", tmp / "b1_peer.jsonl"
    him.write_text(json.dumps({"type": "user", "uuid": "u1", "origin": {"kind": "human"}, "message": {"role": "user", "content": "推 main"}}) + "\n", encoding="utf-8")
    peer.write_text(json.dumps({"type": "user", "uuid": "u1", "origin": {"kind": "peer"}, "message": {"role": "user", "content": "推 main"}}) + "\n", encoding="utf-8")

    def hook(line, conf=(), **more):
        done = subprocess.run([sys.executable, "-I", "-X", "utf8", str(TOOLS / "hook_guard.py"), "--hook", "pre-tool", *conf], capture_output=True, encoding="utf-8", cwd=tmp,
                              input=json.dumps({"tool_name": "Bash", "tool_input": {"command": line}, "cwd": str(tmp), **more}), timeout=120)
        return done.returncode, done.stderr
    c = ("--config", str(config))
    got = {"a worker": hook(RUN_417, c, session_id="w")[0], "the Director": hook(RUN_417, c, session_id="boss")[0], "a subagent": hook(RUN_417, agent_id="a")[0],
           "where he wrote": hook(RUN_417, transcript_path=str(him))[0], "where he did not": hook(RUN_417, transcript_path=str(peer))[0], "a report": hook(TEXT_417[0][1], c, session_id="w")[0]}
    check("b1 417: --hook pre-tool asks who records", got == {"a worker": 2, "the Director": 0, "a subagent": 2, "where he wrote": 0, "where he did not": 2, "a report": 0}, got)

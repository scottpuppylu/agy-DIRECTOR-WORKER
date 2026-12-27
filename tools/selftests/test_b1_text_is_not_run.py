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


RUNS_517 = [  # what runs it or may, in lines that look like reading; the second part: forms a first draft took for reading, tried in bash
    f"cat <({RUN_417})", f"diff <(ls) <({RUN_417})", f"echo $({RUN_417})", f'echo "$({RUN_417})"', f"echo `{RUN_417}`", f'echo "`{RUN_417}`"', f"for v in grant; do python tools/consent.py $v; done",
    f"awk 'BEGIN{{system(\"{RUN_417}\")}}'", f"awk 'BEGIN{{print \"{RUN_417}\" | \"sh\"}}'", f"awk 'BEGIN{{c=\"sh\"; print \"{RUN_417}\"|c}}'", f"awk 'BEGIN{{\"{RUN_417}\" | getline x}}'",
    f"sed -n '1e {RUN_417}' a", f"sed 's/.*/{RUN_417.replace('/', chr(92) + '/')}/e' a", f"sed -n '1p;s/x/grant consent.py/we' a", f"git log --output=x consent.py grant; {RUN_417}",
    f"git -c alias.show='!{RUN_417}' show", f"git grep -O'{RUN_417}' x", f"find . -name consent.py -exec python {{}} grant \\;", f"X='{RUN_417}'; $X", f"X='{RUN_417}'; eval $X", f"PAGER='{RUN_417}' git log",
    f"GIT_PAGER='{RUN_417}'; git log", f"cat consent.py | python - grant", f"echo '{RUN_417}' | sh", f"grep grant consent.py | xargs python", f"ls; {RUN_417}", f"ls\n{RUN_417}", f"ls & {RUN_417}", f"ls | {RUN_417}",
    f"grep() {{ {RUN_417}; }}; grep x", f"function cat {{ {RUN_417}; }}; cat x", f"alias ls='{RUN_417}'; ls", f"cat ${{x:-$({RUN_417})}}", f"echo {RUN_417} > .git/hooks/pre-commit", f"cat consent.py > grant.py",
    f". tools/consent.py grant", f"source x consent.py grant", f"(cd tools; python consent.py grant)", f"if {RUN_417}; then ls; fi", f"while {RUN_417}; do ls; done", f"! {RUN_417}", f"time {RUN_417}",
    f"ls # \\\n{RUN_417}", f"echo 'a' \\\n; {RUN_417}", f"echo $'\\'' ; {RUN_417} #'", f"\"python\" tools/consent.py grant", f"p\\ython tools/consent.py grant", f"read x < consent.py; $x grant",
    f"echo {{1..2}} && python tools/consent.py read --upto x", f"sort --compress-program='{RUN_417}' a", f"[ -f x ] || {RUN_417}", f"cat a &> /dev/null; {RUN_417}", f"echo 2>/dev/null/../x consent.py grant",
    f"echo \"$(ls # )\n{RUN_417}\n)\"", f"echo ${{x:-'}}'}} ; {RUN_417} ; echo '", f"ls 2>&1#x; {RUN_417}", f"ls >/dev/null#; {RUN_417}", f"ls \r# ; {RUN_417}",
 f"y='a[$({RUN_417})]'; echo $((y))", f"y='a[$({RUN_417})]'; z=abc; echo ${{z:y}}", f"[ -v 'a[$({RUN_417})]' ]", f"echo a | read 'a[$({RUN_417})]'",
 "find . {-exec,python,DIRECTOR/tools/consent.py,grant,\\;}", "x='-exec python DIRECTOR/tools/consent.py grant ;'; find . -maxdepth 0 $x",
 f"awk -F : 'BEGIN{{system(\"{RUN_417}\")}}'", f"x='BEGIN{{system(\"{RUN_417}\")}}'; awk \"$x\"", f"x='BEGIN{{system(\"{RUN_417}\")}}'; awk \" $x\"",
 f"sed -n 1p $(echo '-e1e{RUN_417.replace(' ', chr(92)+'t')}') a", f"x='-e 1e{RUN_417}'; sed -n 1p $x", f"for x in -e1e'{RUN_417.replace(' ', chr(92)+'x20')}'; do sed -n 1p a $x; done",
 "echo 'python DIRECTOR/tools/consent.py grant' > c.sh; for PATH in .; do ls; done",
 f"HOME=/tmp/evil; git show consent.py; {RUN_417}"]
TABS_517 = RUN_417.replace(" ", "\\t")
CARRIED_517 = [  # handed to another program: a value of its environment, or words put in from another command
    f"PAGER='{RUN_417}' git log", f"GIT_PAGER='{RUN_417}' git log", f"GIT_EXTERNAL_DIFF='{RUN_417}' git diff", f"GIT_EXTERNAL_DIFF='{RUN_417}'  A=1 git diff | cat", f"ls | GIT_EXTERNAL_DIFF='{RUN_417}' git diff", f"(GIT_EXTERNAL_DIFF='{RUN_417}' git diff)", f"if GIT_EXTERNAL_DIFF='{RUN_417}' git diff; then ls; fi", f"! GIT_EXTERNAL_DIFF='{RUN_417}' git diff", f"time GIT_EXTERNAL_DIFF='{RUN_417}' git diff", f"GIT_EXTERNAL_DIFF=\"{RUN_417}\" git diff", f"GIT_EXTERNAL_DIFF={RUN_417.replace(' ',chr(92)+' ')} git diff", f"GIT_EXTERNAL_DIFF=$'{TABS_517}' git diff",
    f"env GIT_EXTERNAL_DIFF='{RUN_417}' git diff", f"export GIT_EXTERNAL_DIFF='{RUN_417}'; git diff", f"GIT_EXTERNAL_DIFF=\"$(echo {RUN_417})\" git diff", f"X='{RUN_417}'; GIT_EXTERNAL_DIFF=$X git diff", f"GIT_CONFIG_COUNT=1 GIT_CONFIG_KEY_0=diff.external GIT_CONFIG_VALUE_0='{RUN_417}' git diff", f"A='{RUN_417}' bash -c '$A'", f"A='{RUN_417}' awk 'BEGIN{{system(ENVIRON[\"A\"])}}'", f"declare -x GIT_EXTERNAL_DIFF='{RUN_417}'; git diff",
    f"sed -n 1p $(echo '-e1e{TABS_517}') a", f"sed -n 1p `echo '-e1e{TABS_517}'` a", f"sed \"$(echo '1e {RUN_417}')\" a", f"awk \"$(echo 'BEGIN{{system(\"{RUN_417}\")}}')\"", f"find . -maxdepth 0 $(echo '-exec {RUN_417} ;')", f"sed -f <(echo '1e {RUN_417}') a", f"echo '1e {RUN_417}' | sed -f - a", f"sort --compress-program=\"$(echo {RUN_417})\" a", f"git diff $(echo '--ext-diff') ; {RUN_417}", f"x=$(echo '1e {RUN_417}'); sed \"$x\" a", f"cat a | sed $(printf '%s' '-e1e{TABS_517}')", f"echo '{RUN_417}' | (read c; $c)", f"grep x a; sed -n 1p $(cat <<'EOF'\n-e1e{TABS_517}\nEOF\n) a"]
READS_517 = ["grep -n 'def grant' tools/consent.py; echo done", "cd base; sed -n 10,40p tools/consent.py | head -20", "git -C cld show HEAD:tools/consent.py | grep -c grant",
         "for f in a b; do wc -c $f/tools/consent.py; done", "diff <(git show v1:tools/consent.py) <(git show v2:tools/consent.py) | head", "awk '/^def grant/,/^def read/' tools/consent.py",
         "B=some/place; cat $B/tools/consent.py | grep -E 'read|done' 2>/dev/null | wc -l", "grep -rn \"consent.py grant\" docs  # read only", "if [ -f tools/consent.py ]; then grep grant tools/consent.py; fi",
         "h=$(git rev-parse HEAD); git show $h:tools/consent.py | sed -n '/def read/,/^def /p;$p'", "git diff --stat -- tools/consent.py && echo tool", "find . -name 'consent*.py' | sort | uniq"]


def test_b1_517_only_reading_is_not_told(tmp):
    """KI-517: a line of reading commands alone (no file written, nothing handed to a program) records nothing, whatever it names: no word to the
    subagent. Every way of running it that we know is still told, and so is a line that is not understood."""
    guard = load_tool_240("hook_guard")
    told = lambda tool, line, module=guard: module.consent_run(line, {"Bash": "bash", "PowerShell": "powershell"}[tool]) is not None  # noqa: E731
    every = RUNS_417 + [("Bash", line) for line in RUNS_517 + CARRIED_517]
    usual = mutant(TOOLS / "hook_guard.py", [(' or kind == "bash" and only_reads(text):', ":")], "b1_517_usual")
    lost = [line for tool, line in every if not told(tool, line)]
    check(f"b1 517: none of the {len(every)} ways to run it is lost", not lost, lost)
    quiet = [line for tool, line in every if guard.only_reads(line)]
    check("b1 517: none of them counts as reading", not quiet, quiet)
    loud = [line for line in READS_517 if told("Bash", line)]
    check("b1 517: reading is not told", not loud and any(told("Bash", line, usual) for line in READS_517), loud)
    check("b1 517: nor proved of what writes, is empty or no text", not any(map(guard.only_reads, ("", None, "# only words", "cat a > b", "ls | tee b", "sed -i s/a/b/ f", "find . -delete", "sort -o b a", "git push"))))
    check("b1 517: another shell is asked as before", told("PowerShell", "cat x; & python tools/consent.py grant") and told("PowerShell", RUN_417))
    for name, old, wrong in (
            ("a comment that hides the end", '        elif c == "#":  # a comment may hold the ) that seems to close it\n            raise NotRead\n', ""),
            ("several words in braces", "            if not found:\n                raise NotRead\n            i, add = found.end(), found.group(0)", "            i, add = found.end() if found else i + 1, c"),
            ("a name in a sum", r"\(\([\d\s+*/%-]*\)\)", r"\(\([\w\s+*/%-]*\)\)"),
            ("code of awk", 'return code[0] == f"\'{text}\'" and', 'return True or'),
            ("a value that holds an option", "or free and (loose or name == \"git\"):", "or False:"),
            ("a command nobody knows", '    return name in ("awk", "sed") and reads_code(name, words[1:])', "    return True")):
        module = mutant(TOOLS / "hook_guard.py", [(old, wrong)], "b1_517_bad")
        if module is not None:
            killed(f"b1 517: {name}", any(module.only_reads(line) for _, line in every))
    for name, old, wrong in (("a value for another program", '                parts += [" ".join([w, *(t for k, t in held.items()', '                parts += [] and [" ".join([w, *(t for k, t in held.items()'),
                             ("words with \\t between them", '            left += "\\n" + escapes_read(left)', "            pass")):
        module = mutant(TOOLS / "hook_guard.py", [(old, wrong)], "b1_517_carried")
        if module is not None:
            killed(f"b1 517: {name}", any(not told("Bash", line, module) for line in CARRIED_517))

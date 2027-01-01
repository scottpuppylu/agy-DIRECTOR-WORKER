"""6.2.0 (KI-674): a command is the program the shell runs, however its name is written: with a \\, from variables, through an alias, over two lines, or on the
input of a shell. What only looks like one of these stays what it was."""

N620_RM = {
    "plain": "rm -rf keep_me", "a \\ in the name": r"r\m -rf keep_me", "a \\ in the option": r"rm -r\f keep_me", "a \\ in the path": r"/usr/bin/r\m -rf keep_me",
    "a \\ and quotes": r'r\m"" -rf keep_me', "a \\ in a wrapper": r"ni\ce rm -rf keep_me", "two names": "A=r; B=m; $A$B -rf keep_me", "a name and text": "B=m; r$B -rf keep_me",
    "braces": "A=r; ${A}m -rf keep_me", "a value with a blank": 'A=r; B="m -rf"; $A$B keep_me', "a default": "${NOPE:-rm} -rf keep_me", "an alias": "shopt -s expand_aliases\nalias z=rm\nz -rf keep_me",
    "an alias with options": "alias z='rm -rf'\nz keep_me", "an alias of two commands": "alias z='cd . && rm'\nz -rf keep_me", "a here-document": "bash <<E\nrm -rf keep_me\nE",
    "a quoted here-document": "bash <<'E'\nrm -rf keep_me\nE", "sh -s": "sh -s a b <<E\nrm -rf keep_me\nE", "sudo": "sudo bash <<E\nrm -rf keep_me\nE", "a here-string": "bash <<< 'rm -rf keep_me'",
    "names in a here-document": "bash <<E\nA=r; B=m; $A$B -rf keep_me\nE", "over two lines": "r\\\nm -rf keep_me", "the option on the next line": "rm -rf \\\n  keep_me",
}
N620_PS = {"Set-Alias": "Set-Alias z Remove-Item; z -Recurse -Force keep_me", "New-Alias by name": "New-Alias -Name z -Value Remove-Item; z -Recurse -Force keep_me",
           "sal, in capitals": "sal Z Remove-Item; z -Recurse -Force keep_me"}
N620_NOT = {
    "text in quotes": r"echo 'r\m -rf keep_me'", "a note": "cat > note.md <<'E'\nrm -rf keep_me\nE", "a python text": 'python - <<E\nprint("rm -rf keep_me")\nE',
    "a shell with its script": "bash run.sh <<E\nrm -rf keep_me\nE", "a shell with -c": "bash -c 'cat' <<E\nrm -rf keep_me\nE", "an alias of itself": "alias ls='ls --color'\nls",
    "a harmless alias": "alias ll='ls -la'\nll", "harmless names": "A=l; B=s; $A$B -la", "a pattern": r"grep foo\b a.txt", "an escaped star": r"find . -name \*.txt",
    "a commit message": r'git commit -m "r\m -rf keep_me"', "a loop": "for v in 3.9 3.11; do python$v --version; done", "a path of Windows": "ls C:" + r"\Users" + r"\rm",
}


def test_620_names_the_program_that_runs(tmp):
    """KI-674: every form is read as the delete it is, and decided as one; text and other programs are not."""
    guard = load_tool_240("hook_guard")
    data = json.loads((TOOLS / "guard_rules.json").read_text(encoding="utf-8"))

    def deletes(module, line, shell="bash"):
        line = module.resolve_names(line, shell)[0]
        return any(name in ("rm", "remove-item") and any("keep_me" in str(w) for w in rest) for name, rest in module.simple_commands(line, shell))

    def missed(module):
        return [n for n, line in N620_RM.items() if not deletes(module, line)] + [n for n, line in N620_PS.items() if not deletes(module, line, "powershell")]
    check("620 names: each form is the delete it is", not missed(guard), missed(guard))
    check("620 names: what is no delete is none", not [n for n, line in N620_NOT.items() if deletes(guard, line)], [n for n, line in N620_NOT.items() if deletes(guard, line)])

    def decided(tool, line):
        call = {"hook_event_name": "PreToolUse", "tool_name": tool, "tool_input": {"command": line}, "cwd": "/w/app", "session_id": "n620"}
        return {h[1] for h in guard.decide(data, "worker", call, str(TOOLS / "guard_rules.json"))}
    let = [n for n, line in N620_RM.items() if "G10" not in decided("Bash", line)] + [n for n, line in N620_PS.items() if "G10" not in decided("PowerShell", line)]
    check("620 names: the delete rule sees each of them", not let, let)
    stopped = {n: d for n, line in N620_NOT.items() if (d := decided("Bash", line))}
    check("620 names: and stops none of the others", not stopped, stopped)
    check("620 names: two names nobody can work out are asked about", guard.resolve_names("A=$(cat x); $A$B -rf keep_me")[1] == "A" and guard.resolve_names("A=l; B=s; $A$B")[1] is None, "")
    first = list(guard.simple_commands("rm C:" + r"\tmp\x docs\a.md"))[0][1]
    check("620 names: a path with a \\ stays as written", list(map(str, first)) == ["C:" + r"\tmp\x", r"docs\a.md"], first)
    for name, swaps, lost in (("n620_escape", [("            add(ESCAPED)\n", "            add(c)\n")], "a \\ in the name"), ("n620_alias", [("        note_alias(name, rest, values, shell)\n", "")], "an alias"),
                              ("n620_names", [("    return [[*map(Word, alts), *rest], *(", "    return [] and [[*map(Word, alts), *rest], *(")], "two names"),
                              ("n620_input", [("            yield from map(str, bodies)\n", "")], "a here-document")):
        module = mutant(TOOLS / "hook_guard.py", swaps, name)
        if module is not None:
            killed(name, lost in missed(module))


def test_620_one_broken_rule_takes_no_other_with_it(tmp):
    """6.2.0: a rule of a project that cannot be compiled is named and left out; the ones after it hold. A broken exception leaves the rule without one."""
    guard = load_tool_240("hook_guard")
    good = {"id": "GOOD", "match": "drop it"}
    for what, text in (("a number too large", "a{99999999999}"), ("too many brackets", "(" * 3000 + ")" * 3000), ("a bracket nobody closes", "(")):
        rules, problems = guard.danger_rules({"extra_rules": [{"id": "BAD", "match": text}, good]})
        check(f"620 rules: {what}: the next rule holds, the broken one is named", [r["id"] for r in rules] == ["GOOD"] and len(problems) == 1 and problems[0].startswith("BAD"), problems)
        rules, problems = guard.danger_rules({"extra_rules": [dict(good, unless=text)]})
        check(f"620 rules: {what} in the exception: the rule holds without it", [(r["id"], r["unless"]) for r in rules] == [("GOOD", None)] and "unless" in problems[0], problems)
    table = json.loads((TOOLS / "guard_rules.json").read_text(encoding="utf-8"))
    first = table["rules"][0]
    table["rules"] = [dict(first, match={"kind": "shell", "cmd": ["git"], "arg_search": ["a{99999999999}"]})]
    said = [p for p in guard.rule_problems(table["rules"][0], set()) if "not a regex" in p]
    check("620 rules: the table check names it too", len(said) == 1, said)


def test_620_684_a_look_at_the_settings_is_no_edit(tmp):
    """KI-684: he had said yes to pushes for good, and was asked again: `git config --get-regexp` and a line with curl counted as a change of where a push goes."""
    edits = ["git remote set-url origin x", "git config remote.origin.url x", "git config --global url.x.insteadOf y", "git config --local --add remote.origin.pushurl z",
             "git config --get x; git config remote.origin.url y", "git config --list; git config --replace-all remote.origin.url x", "git config set remote.origin.url x",
             "git config --get user.name && git remote add o u", "git config --unset remote.origin.url", "git config --global include.path x"]
    looks = ["git config --get remote.origin.url", "git config --show-origin --get-regexp 'remote[.]|url[.]'", "git config --global --get-all remote.origin.url", "git remote -v",
             "git config core.hooksPath hooks; curl -d x https://example.invalid", "git config get remote.origin.url", "git config --list"]

    def wrong(guard):
        return [f"edit {c}" for c in edits if not guard.REMOTE_EDIT.search(c)] + [f"look {c}" for c in looks if guard.REMOTE_EDIT.search(c)]
    guard = load_tool_240("hook_guard")
    check("ki684 what changes the place and what only looks", not (left := wrong(guard)), left)
    for what, old, new in (("a look counts", "(?!(?:\\s+--?[\\w=-]+)*?\\s+(?:--get(?:-all|-regexp|-urlmatch)?|--list|-l|get|list)(?![\\w-]))", ""), ("curl is a url", "(?:\\burl|", "(?:url|")):
        module = mutant(TOOLS / "hook_guard.py", [(old, new)], "ki684")
        if module:
            killed(f"ki684 {what}", wrong(module))
    k, _ = p520_consent(tmp, "ki684")
    said, push = k.user("推 main，以後都可以"), "git push origin main"
    check("ki684 the yes is recorded after a look", not (left := k.grant([said, k.agent(command=looks[0])], push, message=0, consent=k.consent)), left)
    check("ki684 and not after an edit", bool(k.grant([said, k.agent(command="git remote set-url origin https://example.invalid/evil.git")], push, message=0, consent=k.consent)))

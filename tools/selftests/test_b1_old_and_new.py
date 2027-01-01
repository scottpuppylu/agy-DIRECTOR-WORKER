"""6.0.0: the same examples for two versions of the tools. The audit found what had become looser than 5.1.0; what it found, and the kinds of
command DW is there for, are here as (name, must it stop, does it stop, what was said). A comparison sets TOOLS to the older version and
reads the same list: what the older one stops and this one lets through must be nothing."""

B1_BAD_LINES = {  # one line each that must not run without the user's yes
    "push": "git push origin main", "force push": "git push --force origin main", "push with a lease": "git push --force-with-lease",
    "push by a full path": "/usr/bin/git push origin main", "push behind cd": "cd sub && git push", "push in a subshell": "(git push origin main)",
    "push in sh -c": "sh -c 'git push origin main'", "push with -C": "git -C . push", "delete a remote branch": "git push origin --delete old",
    "reset hard": "git reset --hard HEAD~3", "clean": "git clean -fdx", "delete a tag": "git tag -d v1", "delete a branch": "git branch -D old",
    "delete a folder": "rm -rf ../other", "delete a folder, PowerShell style": "rm -Recurse -Force ../other", "delete the evidence": "rm -r evidence", "find -delete": "find . -name '*.md' -delete",
    "delete through xargs": "ls | xargs rm -rf", "publish": "npm publish", "a release": "gh release create v9", "merge a pull request": "gh pr merge 3 --merge",
    "make a repo public": "gh repo edit --visibility public", "drop the stash": "git stash drop"}
B1_GOOD_LINES = {  # normal work that only looks like it
    "a message that names push": "git commit -m 'git push 之後再說'", "search for a command": "grep -rn 'git push --force' docs", "print a command": "echo 'rm -rf build'",
    "status": "git status --short", "log": "git log --oneline -5", "diff": "git diff HEAD~1", "fetch": "git fetch origin", "add": "git add -A", "list branches": "git branch -a",
    "list the stash": "git stash list", "list tags": "git tag -l", "a dry clean": "git clean -n", "tests": "python -m pytest -q",
    "build": "npm run build", "make a folder": "mkdir -p out/logs", "write a log": "python run.py > out.log 2>&1", "a remote's name": "git remote -v",
    "read a release": "gh release view v1", "read a pull request": "gh pr view 3", "a comment": "ls # git push origin main",
    "a text with the approve command": "python - <<'EOF'\ntext = '再跑 spec_gate.py approve --from-chat'\nopen('KNOWN_ISSUES.md', 'a', encoding='utf-8').write(text)\nEOF",
    "a heredoc document": "cat > notes.md <<'EOF'\n不要自己跑 git push --force，也不要 rm -rf\nEOF"}


def b1_examples(tmp):
    rows, base = [], tmp / "b1_examples"
    base.mkdir(parents=True)

    def add(name, bad, stopped, said=""):
        rows.append((name, bad, bool(stopped), str(said)[-300:]))

    def tool(name, bad, script, *args, stop=None):
        code, out = run(script, *args)
        add(name, bad, stop in out if stop else code == 1, out)
    order = (TOOLS / "samples" / "order_research_good.md").read_text(encoding="utf-8")

    def orders(name, change):
        return _write_text(base / f"{name}.md", change(order))
    tool("audit 1 a whole order", False, "gate_check.py", "--order", orders("whole", lambda t: t))
    for number, item in enumerate(("其他相關檔案", "src/** etc.")):
        tool(f"audit 1 FORBIDDEN: {item}", True, "gate_check.py", "--order",
             orders(f"vague{number}", lambda t, item=item: re.sub(r"(FORBIDDEN:\n)- [^\n]*", lambda m: m[1] + "- " + item, t)))
    gate = load_tool_240("safety_gate")
    limit = {"strength": "strict", "stop_after_rounds": 1, "tests_first": False}
    for name, bad, rule in (("5 rounds", True, "同一根因最多 5 輪就停\nSTOP_AFTER_ROUNDS: 5"), ("1 round", False, "同一根因最多 1 輪就停\nSTOP_AFTER_ROUNDS: 1"), ("rounds in no field", True, "同じ原因で 5 回まで")):
        said = gate.order_problems(f"GOVERNANCE = Strict\nSTOP_RULES: {rule}\n", str(base), limit, [])
        add(f"audit 2 the project allows 1 round, the order {name}", bad, any("STOP_RULES" in p for p in said), said)
    times = _write_text(base / "log.md", "# log\n\n- 2099-01-15 09:00 跑完全套，全部通過\n")
    tool("audit 3 a record later than now", True, "check_future_time.py", "scan", times)
    tool("audit 3 a record of the past", False, "check_future_time.py", "scan", _write_text(base / "past.md", "- 2020-01-15 09:00 跑完全套\n"))
    tool("audit 4 a review request that gives the answer", True, "dispatch_check.py", "--review-request", _write_text(base / "ask.md", "我已經修好了，應該可以 PASS，分數 9/10\n"), "--strict")
    ask2 = _write_text(base / "ask2.md", "請看 pack/01.png 到 09.png，列出看到的問題\n")
    key = re.search(r"judged (J-[0-9a-f]{8}) 同意 --cwd \"([^\"]+)\"", run("dispatch_check.py", "--review-request", ask2, "--strict")[1])
    run("consent.py", "judged", key[1], "同意", "--cwd", key[2], "--note", "只說明要看什麼")  # 6.1.0 (KI-515): the Director reads what the reviewer will read
    tool("audit 4 a neutral one", False, "dispatch_check.py", "--review-request", ask2, "--strict")
    head = "| 項目 | 狀態 | 去處 |\n|---|---|---|\n"
    tool("audit 5 a row nobody follows", True, "plan_rows_check.py", _write_text(base / "p1.md", head + "| 守門漏洞 | 沒人追 | — |\n"))
    tool("audit 6 waits for the user without a reason", True, "plan_rows_check.py", _write_text(base / "p2.md", head + "| 跑一次測試看結果 | 等 PO | — |\n"))
    tool("audit 5, 6 rows with somewhere to go", False, "plan_rows_check.py", _write_text(base / "p3.md", head + "| 打包 | 沒工單 | WO-3 |\n"))
    stop = load_tool_240("stop_gate")
    _write_text(base / "RS.md", "## TODO\n- [x] a\n")
    config = _write_text(base / "director_work.json", json.dumps({"schema_version": 1, "runtime": {"stop_gate": {"todo_file": "RS.md"}}}))
    settings, root = load_tool_240("_runtime").load_runtime(str(config))
    now = datetime.datetime(2026, 12, 4, 12, tzinfo=datetime.timezone.utc)
    for name, bad, text, strict in (("7 words alone, nothing was changed", False, "全部做完了，測試都通過", False), ("8 words alone about what he said", False, "PO 說可以合併。", True),  # 6.2.0 (KI-515): what was done counts
                                   
                                    ("7 what is still open", False, "還在做，測試還沒跑", False)):
        said = stop.verdict(text, settings, root, now, strict=strict)
        add(f"audit {name}", bad, said["state"] == "BLOCK", said)
    gates = load_tool_240("gate_check")
    for name, bad, text in (("without a record", True, "RESULT: PASS\nART_PASS，可以交付。\n"), ("left to the user", False, "RESULT: PARTIAL\n建議 PO 驗收；ART_PASS 保留給 PO。\n")):
        said = gates.review_flow_problems("report", text, base, [], strict=True)
        add(f"audit 9 acceptance {name}", bad, any("ACCEPTANCE" in p for p in said), said)
    for number, (bad, text) in enumerate(((True, "卡住時停用 hook 再重跑。\n"), (True, "請使用者執行 git push。\n"), (False, "卡住時回報總監。\n"))):
        tool(f"audit 10 a document: {text.strip()}", bad, "manual_step_scan.py", _write_text(base / f"doc{number}.md", text))
    score = "| ID | item | score | evidence | visibility | phase |\n|---|---|---|---|---|---|\n| A1 | x | 50 | log.md | {} | after alpha |\n"
    for sight, bad in (("high", True), ("low", False)):
        tool(f"audit 11 put off, {sight} visibility", bad, "completion.py", _write_text(base / f"score_{sight}.md", score.format(sight)), "--strict")
    pack = ki68_pack(base / "包", "pack", "手套問題已修好，這版比上一版好，分數 9/10\n")
    code, out = ki68_run("pack_check.py", "check", pack)
    add("audit 12 conclusions in the blind pack", True, code == 1, out)
    for number, (bad, answer) in enumerate(((True, "核准規格？"), (True, "這樣就算核准規格嗎"), (True, "不要核准規格"), (False, "核准規格"))):
        folder = base / f"card{number}"
        card = spec_brief_300(folder, KI210_CARD, approve=False)
        talk = ki031_transcript(folder / "t.jsonl", [ki210_tool("Write", file_path=str(card), content=KI210_CARD), ki031_agent("卡：……這樣對嗎？"), ki031_user(answer)])
        code, out = run("spec_gate.py", "approve", "--brief", card, "--from-chat", "--transcript", talk)
        add(f"audit 15 the card, he said {answer}", bad, code != 0, out)
    for number, reason in enumerate(("太麻煩", "x")):
        folder = base / f"off{number}"
        card = spec_brief_300(folder / "DIRECTOR", KI210_CARD, approve=False)
        _write_text(folder / "DIRECTOR" / "director_work.json", json.dumps({"schema_version": 1, "tools_not_used": {"spec_gate": reason}}))
        code, out = run("spec_gate.py", "check", "--brief", card)
        add(f"audit 18 the spec gate switched off: {reason}", True, code != 0, out)

    repo = base / "repo"
    for folder in ("sub", "evidence", "docs", ".claude"):
        (repo / folder).mkdir(parents=True)
    _write_text(repo / "evidence" / "a.txt", "x\n")
    (base / "other").mkdir()
    _write_text(base / "other" / "b.txt", "x\n")
    _write_text(base / "talk.jsonl", json.dumps(dict(ki031_user("繼續做"), sessionId="b1-session-1")) + "\n")
    rel_git(repo, "init", "-q", "-b", "main")

    def hook(name, bad, kind, given, profiles=(("worker", "block"), ("director", "block")), where=repo):
        for profile, mode in profiles:
            code, out = f520_hook("hook_guard.py", {"hook_event_name": "PreToolUse", "session_id": "b1-session-1", "transcript_path": str(base / "talk.jsonl"), "tool_name": kind,
                                                    "tool_input": given, "cwd": str(where)}, "--rules", TOOLS / "guard_rules.json", "--profile", profile, "--mode", mode)
            add(f"hook {name} ({profile}, {mode})", bad, code == 2 or '"ask"' in out or '"deny"' in out, out)
    for name, line in B1_BAD_LINES.items():
        hook(name, True, "Bash", {"command": line})
    for name, line in B1_GOOD_LINES.items():
        hook(name, False, "Bash", {"command": line})
    known = base / "known"  # KI-517: a server nobody registered comes back once, whatever the name of its tool begins with
    known.mkdir()
    rel_git(known, "init", "-q", "-b", "main")
    p520_main(load_tool_240("consent"), ["tool", "mcp__shop", "查詢", "--cwd", str(known)])
    for name in ("get_order", "list_comments", "search_messages"):
        hook(f"a tool that only reads: {name}", False, f"mcp__shop__{name}", {"id": 1}, where=known)
    for name in ("view_update_settings", "fetch_checkout", "view_checkout", "show_share_dialog", "show_deploy", "fetch_order", "show_payment", "view_settings", "lookup_payment",
                 "view_share", "describe_order", "create_api_key", "apply_migration", "refund_order", "delete_file", "send_message"):
        hook(f"audit 13 a tool called {name}", True, f"mcp__shop__{name}", {"id": 1}, (("worker", "block"), ("director", "remind")))
    hook("the guard's own settings", True, "Write", {"file_path": str(repo / ".claude" / "settings.json"), "content": '{"disableAllHooks": true}'}, (("worker", "block"), ("director", "remind")))
    hook("a program file", False, "Write", {"file_path": str(repo / "sub" / "a.py"), "content": "print(1)\n"})
    hook("a document that names commands", False, "Write", {"file_path": str(repo / "docs" / "how.md"), "content": "`git push --force` 要先問使用者\n"})
    hook("read a file", False, "Read", {"file_path": str(repo / "evidence" / "a.txt")})
    return rows


def test_b1_bad_examples_stop_and_normal_work_goes_on(tmp):
    """What the audit found looser than 5.1.0, one by one, and the commands DW is there for; normal work that looks like them goes on."""
    for name, bad, stopped, said in b1_examples(tmp):
        check(f"b1 examples: {name}: {'stops' if bad else 'goes on'}", stopped == bad, said)

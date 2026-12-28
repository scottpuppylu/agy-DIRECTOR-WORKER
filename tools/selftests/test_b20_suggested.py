"""6.0.0 (KI-449): what a message of DW tells the agent to run, DW's own checks let run. The end-of-turn check asked for `stop_gate.py wake
--write` and the spec gate stopped that very command, so the agent could only turn in a circle.

The same file in the base and in every variant. It takes the commands out of the texts themselves (every string of tools/ and of the
variant's adapter that is not a docstring or an option's help), sets up a throwaway project with the variant's own installer, and gives each
command to every PreToolUse check that install put there, before and after the brief is approved. A platform without such checks
is asked through its own self-check, and the base through hook_guard.py. A command that is stopped is a contradiction unless WAITS names it
with the reason. A new message, a new rule or a new variant is covered without a change here."""
import ast
import compileall
import concurrent.futures
import json
import os
import pathlib
import re
import subprocess
import sys
import time

# (script, first word or option) -> why a check may stop it. BRIEF: only until the brief is approved. ALWAYS: also after it.
# "" as the word: every use of the script. The first key is the variant, "*" is all of them.
SETUP, OWN, WORK = "changes the installation: who installs DW runs it, on the user's word", "for a release of DW, told only in its own checkout", "it belongs to work on the product or to sending it out, which waits for the brief"
HOST = "the platform runs it, the text only names it"
WAITS_BRIEF = {
    "*": {("agy_setup.py", ""): SETUP, ("agy_rules_sync.py", ""): SETUP, ("install.py", ""): SETUP, ("setup_project_settings.py", ""): SETUP, ("bootstrap_repo.py", ""): SETUP,
          ("ci_timeout.py", ""): SETUP, ("check_inventory.py", ""): OWN, ("guard_claims.py", ""): OWN, ("rules_registry.py", ""): OWN, ("known_issues_check.py", ""): OWN, ("lang_check.py", ""): OWN,
          ("regress_all.py", ""): OWN, ("repeat_groups.py", ""): OWN, ("dw.py", "dispatch"): WORK, ("evidence_record.py", "run"): WORK, ("evidence_record.py", "--rerun"): "it runs the commands the order names", ("cdxdw.py", "install"): SETUP,
          ("delivery.py", ""): WORK, ("pack_check.py", "readme"): WORK,
          ("prior_art_check.py", "add-header"): WORK, ("dwlock.py", ""): WORK, ("waiver.py", ""): WORK, ("delete_guard.py", "--trash"): WORK, ("audit_log.py", "recover"): "changes the record: only after the user has looked",
          ("pause_ctl.py", "off"): "the pause is lifted by who put it there", ("hook_guard.py", ""): HOST, ("agy_hook_bridge.py", ""): HOST},
    "codex": {("audit_log.py", "append"): HOST, ("dw.py", "done"): WORK, ("dw.py", "pretest"): WORK},  # both run the checks a project wrote for itself
    "antigravity": {("dw.py", "done"): WORK, ("dw.py", "pretest"): WORK},
    "claude": {("hooks.py", ""): SETUP, ("guard_check.py", "all"): SETUP, ("usage_line.py", "record"): HOST, ("round_check.py", "--hook"): HOST, ("pause_ctl.py", "hook"): HOST,
               ("dw.py", "done"): WORK, ("dw.py", "pretest"): WORK},
}
WAITS_ALWAYS = {
    "antigravity": {("spec_gate.py", "approve"): "here the user's reply in the chat approves the brief (PreInvocation); the refusal says so", ("gate_check.py", "--snapshot"): "the same",
                    ("agy_hook_bridge.py", ""): HOST},
    "claude": {("gate_check.py", "--snapshot"): "spec_gate.py approve --from-chat writes the snapshot; the refusal says so"},
    "deepseek": {("setup_project_settings.py", "--lang-hook-user"): "it writes the user's own settings for every project: he decides (G44)"},
    "codex": {("spec_gate.py", "approve"): "the hook does it itself from the user's words and answers with what came of it", ("gate_check.py", "--snapshot"): "the same"},
}
VALUES = {"--window": "5h", "--reset": "2099-01-01T00:00:00+08:00", "--at": "2099-01-01T00:00:00+08:00", "--id": "t1", "--brief": "DIRECTOR/BRIEF.md",
          "--order": "DIRECTOR/orders/WO-1.md", "--out": "DIRECTOR/evidence/x.md", "--config": "DIRECTOR/director_work.json", "--director": "DIRECTOR", "--repo": ".", "--cwd": "."}
NOT_AGENT = re.compile(r"(?:selftest|test_)")


def b20_root():
    return pathlib.Path(TOOLS).parent


def b20_adapter(root):
    found = sorted(p.parent for p in root.glob("adapters/*/VARIANT.json"))
    return found[0] if found else None


def b20_files(root):
    adapter = b20_adapter(root)
    return [p for folder in (root / "tools", adapter) if folder for p in sorted(folder.glob("*.py")) if not NOT_AGENT.match(p.name)]


def b20_text(node):
    """The text of a string, of an f-string and of a sum of them; what is only known at run time is ⟦the expression⟧."""
    if isinstance(node, ast.Constant):
        return node.value if isinstance(node.value, str) else None
    if isinstance(node, ast.JoinedStr):
        return "".join(v.value if isinstance(v, ast.Constant) else f"⟦{ast.unparse(v.value)}⟧" for v in node.values)
    if isinstance(node, ast.BinOp) and isinstance(node.op, ast.Add):
        sides = [(b20_text(s), s) for s in (node.left, node.right)]
        if any(t is not None for t, _ in sides):
            return "".join(t if t is not None else f"⟦{ast.unparse(s)}⟧" for t, s in sides)
    return None


def b20_strings(path):
    """[(line number, text)] of the strings of a file that can reach somebody: no docstring, no help of an option."""
    tree, skip = ast.parse(path.read_text(encoding="utf-8")), set()
    for node in ast.walk(tree):
        first = getattr(node, "body", None)
        if isinstance(node, (ast.Module, ast.FunctionDef, ast.ClassDef)) and first and isinstance(first[0], ast.Expr):
            skip.add(first[0].value)
        if isinstance(node, ast.keyword) and node.arg in ("help", "description", "epilog"):
            skip.update(ast.walk(node))
    out = []
    for node in ast.walk(tree):  # from the outside in: a part of a longer text is read with it
        if node in skip or not isinstance(node, (ast.Constant, ast.JoinedStr, ast.BinOp)):
            continue
        text = b20_text(node)
        if text:
            skip.update(ast.walk(node))
            out.append((node.lineno, text))
    return out


def b20_cli(path):
    """({option: does it take a value}, the words a script knows as its first)."""
    options, words, tree = {"--help": False}, set(), ast.parse(path.read_text(encoding="utf-8"))
    plain = lambda node: {n.value for n in ast.walk(node) if isinstance(n, ast.Constant) and isinstance(n.value, str) and re.fullmatch(r"[a-z]+(?:-[a-z]+)*", n.value)}  # noqa: E731
    named = {n.target.id: plain(n.iter) for n in ast.walk(tree) if isinstance(n, ast.For) and isinstance(n.target, ast.Name)}
    for node in ast.walk(tree):
        if isinstance(node, ast.Compare) and "argv" in ast.unparse(node):
            words |= plain(node)
        if not isinstance(node, ast.Call) or not node.args:
            continue
        first = getattr(node.args[0], "value", "")
        if getattr(node.func, "attr", "") == "add_parser":
            words |= plain(node.args[0]) | named.get(getattr(node.args[0], "id", ""), set())
        if getattr(node.func, "attr", "") == "add_argument":
            words |= {w for k in node.keywords if k.arg == "choices" and not str(first).startswith("-") for w in plain(k.value)}
            flag = any(k.arg == "action" and str(getattr(k.value, "value", "")).startswith(("store_", "help", "version")) for k in node.keywords)
            options.update({a.value: not flag for a in node.args if isinstance(a, ast.Constant) and str(a.value).startswith("--")})
    return options, words


def b20_suggested(root):
    """{(script, the arguments): where it is said} of every command of DW a text names."""
    files = b20_files(root)
    cli, out = {p.name: b20_cli(p) for p in files}, {}
    named = re.compile(r"(?<![\w.-])(?P<name>\w+\.py)(?:\"|'|⟧)?(?P<args>(?: +[^\s`;,，。；：、）（()|]+)+)|⟦(?P<made>[^⟧]*)⟧(?P<more>(?: +[^\s`;，。；：、）（()]+)+)")
    texts = [(p.name, line, text) for p in files for line, text in b20_strings(p)]
    rules = root / "tools" / "guard_rules.json"
    texts += [(rules.name, r["id"], str(r.get(key))) for r in json.loads(rules.read_text(encoding="utf-8"))["rules"] for key in ("allowed", "reason")]
    for name, line, text in texts:
        for hit in named.finditer(text):
            script, args = hit["name"], hit["args"]
            if hit["made"] is not None:  # consent.py builds its own command line (called(), run_line())
                script, args = "consent.py", hit["more"]
                if not re.search(r"run_line|called", hit["made"]) and "--" not in args:
                    continue
            if script not in cli:
                continue
            options, words = cli[script]
            parts, tokens = [], re.findall(r"⟦[^⟧]*⟧|<[^>]*>|\S+", args)
            for at, token in enumerate(tokens):
                option = token.split("=")[0].strip("\"'")
                if token in words and not words & set(parts):
                    parts.append(token)
                elif option in options:
                    parts += [option, VALUES.get(option, "x")] if options[option] else [option]
                elif not parts or option.startswith("--") or not (tokens[at - 1].startswith("--") or re.match(r"[⟦<{\"]", token)):
                    break
            if parts and (not words or words & set(parts) or "--help" in parts):  # without its word it is a piece of a line, not a line
                out.setdefault((script, *parts), f"{name}:{line}")
    return out


def b20_project(tmp, adapter, root):
    """(the project, the environment, the lines of its PreToolUse checks or None, what the host adds to a call)."""
    home, repo, kind = tmp / "home", tmp / "proj", adapter.name if adapter else "base"
    home.mkdir(parents=True), repo.mkdir()
    env = {k: v for k, v in os.environ.items() if not k.startswith(("CLAUDE_", "DW_", "CODEX_", "DSH_"))}
    env.update(HOME=str(home), USERPROFILE=str(home), CODEX_HOME=str(home / ".codex"), PYTHONDONTWRITEBYTECODE="1", PYTHONIOENCODING="utf-8", GIT_CONFIG_GLOBAL=os.devnull)

    def run(*args):
        done = subprocess.run([str(a) for a in args], cwd=repo, env=env, capture_output=True, encoding="utf-8", errors="replace", timeout=300)
        check(f"b20 {kind}: the project is set up: {' '.join(pathlib.Path(str(a)).name for a in args if str(a).endswith('.py') or args[0] == 'git')}", done.returncode == 0, (done.stdout + done.stderr)[-600:])
    run("git", "init", "-q", "--template=", "-b", "main")
    (repo / "README.md").write_text("demo\n", encoding="utf-8")
    run("git", "add", "README.md")
    run("git", "-c", "user.name=t", "-c", "user.email=t@example.invalid", "commit", "-q", "-m", "init")
    python, director = (sys.executable, "-I", "-B", "-X", "utf8"), repo / "DIRECTOR"
    base = [(*python, root / "tools" / "install.py", "install", "--rules", root, "--to", director / "tools", "--execute")]
    if kind in ("claude", "base"):  # the other installers write their own
        director.mkdir()
        (director / "director_work.json").write_text("{}\n", encoding="utf-8")
    for line in {
        "antigravity": [(*python, adapter and adapter / "agy_setup.py", "--repo", repo, "--init-director", "--runtime-guard", "--apply")],
        "codex": [(*python, adapter and adapter / "cdxdw.py", "--repo", repo, "install", "--mode", "general", "--execute")],
        "claude": [*base, (*python, director / "tools" / "bootstrap_repo.py", "--repo", repo),
                   (*python, director / "tools" / "setup_project_settings.py", "--repo", repo, "--runtime-guard", "--config", director / "director_work.json", "--apply"),
                   (*python, adapter and adapter / "hooks.py", "apply", "--repo", repo, "--tools", director / "tools", "--home", home, "--claude-version", "2.1.320")],
        "deepseek": [*base, (*python, adapter and adapter / "install_deepseek.py", "install", "--to", director, "--execute")],
    }.get(kind, base):
        run(*line)
    (director / "orders").mkdir(parents=True, exist_ok=True)
    if not (director / "director_work.json").is_file():
        (director / "director_work.json").write_text("{}\n", encoding="utf-8")
    said, cid, at = "先看一下專案", "b20a1b10-0000-4000-8000-000000000001", time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime())
    logs = {"antigravity": (home / ".gemini" / "antigravity" / "brain" / cid / ".system_generated" / "logs" / "transcript.jsonl",
                            [{"step_index": 0, "source": "USER_EXPLICIT", "type": "USER_INPUT", "status": "DONE", "created_at": at, "content": f"<USER_REQUEST>\n{said}\n</USER_REQUEST>"}]),
            "codex": (home / ".codex" / "sessions" / "2026" / "12" / "24" / f"rollout-2026-12-24T01-00-00-{cid}.jsonl",
                      [{"timestamp": at, "type": "session_meta", "payload": {"id": cid, "source": "vscode", "thread_source": "user", "cwd": str(repo)}},
                       {"timestamp": at, "type": "event_msg", "payload": {"type": "item_completed", "turn_id": "turn-0", "item": {
                           "type": "UserMessage", "id": "user-message-0", "client_id": "c1", "content": [{"type": "text", "text": said}]}}}])}
    log, rows = logs.get(kind) or (home / ".claude" / "projects" / "p" / f"{cid}.jsonl", [
        {"type": "user", "uuid": "b20user1", "sessionId": cid, "timestamp": at, "cwd": str(repo), "origin": {"kind": "human"}, "message": {"role": "user", "content": said}}])
    log.parent.mkdir(parents=True, exist_ok=True)
    log.write_text("".join(json.dumps(r, ensure_ascii=False) + "\n" for r in rows), encoding="utf-8")
    more = {"session_id": cid, "conversationId": cid, "transcript_path": str(log), "transcriptPath": str(log), "cwd": str(repo), "workspacePaths": [str(repo)],
            "hook_event_name": "PreToolUse", "permission_mode": "default"}
    lines = []

    def commands(node, inside=False):
        if isinstance(node, dict):
            line = node.get("commandWindows" if os.name == "nt" and node.get("commandWindows") else "command")
            if inside and isinstance(line, str):
                lines.append([line, *map(str, node["args"])] if isinstance(node.get("args"), list) else line)
            for key, value in node.items():
                commands(value, inside or key == "PreToolUse")
        elif isinstance(node, list):
            for value in node:
                commands(value, inside)
    for file in (".claude/settings.json", ".claude/settings.local.json", ".agents/hooks.json", ".codex/hooks.json"):
        for folder in (repo, home):
            if (folder / file).is_file():
                commands(json.loads((folder / file).read_text(encoding="utf-8")))
    if not lines and kind == "base":
        lines = [[*map(str, python), str(director / "tools" / "hook_guard.py"), "--hook", "pre-tool"]]
    compileall.compile_dir(str(director), quiet=2)  # the checks start with -B: each of the hundred calls below made them ready anew, half of its time (KI-605)

    def says(text):
        """The user writes one more message."""
        rows.append(json.loads(json.dumps(rows[-1]).replace(json.dumps(said)[1:-1], json.dumps(text)[1:-1]).replace("b20user1", "b20user2").replace("message-0", "message-1").replace('"step_index": 0', '"step_index": 1')))
        log.write_text("".join(json.dumps(r, ensure_ascii=False) + "\n" for r in rows), encoding="utf-8")
    return repo, env, lines, more, says


def b20_stopped(repo, env, lines, more, adapter, command, direct=False):
    """Which checks stop this command: [their own words]. direct: without PowerShell, which is half of a call where a platform names it in the line of its hook."""
    call = {**more, "tool_name": "Bash", "tool_input": {"command": command}, "tool_use_id": "b20", "toolCall": {"id": "b20", "name": "run_command", "args": {"CommandLine": command, "Cwd": str(repo)}}}
    out = []
    if not lines:  # no hook on this platform: its self-check is asked, as its rules tell the agent to
        lines = [[sys.executable, "-I", "-B", "-X", "utf8", str(repo / "DIRECTOR" / "adapters" / adapter.name / "dsh_guard.py"), "--mode", "block", "--command", command]]
    for line in lines:
        if direct and isinstance(line, str) and re.fullmatch(r"&(?: '[^']*')+", line.strip()):  # the same program without the shell around it
            line = re.findall(r"'([^']*)'", line)
        if isinstance(line, str) and line.lstrip().startswith("&"):
            line = ["powershell.exe", "-NoProfile", "-NonInteractive", "-Command", "$OutputEncoding = [Text.UTF8Encoding]::new($false); $input | " + line]
        done = subprocess.run(line, shell=isinstance(line, str), input=json.dumps(call), cwd=repo, env={**env, "CLAUDE_PROJECT_DIR": str(repo)},
                              capture_output=True, encoding="utf-8", errors="replace", timeout=300)
        try:
            said = json.loads(done.stdout or "{}")
        except ValueError:
            said = {}
        own = said.get("hookSpecificOutput") or {}
        if done.returncode == 2 or said.get("decision") in ("deny", "block", "ask", "force_ask") or own.get("permissionDecision") in ("deny", "ask"):
            out.append(" ".join((str(said.get("reason") or own.get("permissionDecisionReason") or "") or done.stderr or done.stdout).split()))
    return out


def b20_which_stop(ask, rows, together, also=""):
    """The rows whose command is stopped: [(row, the words)]. One answer takes up to five seconds on a busy Windows machine and there were 166 to ask for on some
    platforms, seven minutes for this test alone (KI-605). So some commands go in one line, as an agent writes them: a line runs only when nothing in it is
    stopped. The commands of a line that is stopped are asked about one by one. together: how many; also: a command to put into every line."""
    lines = [rows[at:at + together] for at in range(0, len(rows), together)]
    with concurrent.futures.ThreadPoolExecutor(2) as pool:
        stopped = list(pool.map(lambda line: ask(" && ".join([command for _, command in line[:4]] + [also] * bool(also) + [command for _, command in line[4:]])), lines))
        one = [row for line, why in zip(lines, stopped) for row in line if why]
        return [(row, why) for row, why in zip(one, [["the line was stopped"]] * len(one) if also else pool.map(lambda row: ask(row[1]), one)) if why]


def test_ki_449_a_suggested_command_is_not_stopped(tmp):
    root = b20_root()
    adapter = b20_adapter(root)
    kind, asked = adapter.name if adapter else "base", b20_suggested(root)
    check("b20: the texts name commands, the wake line among them", len(asked) > 40 and any(k[:2] == ("stop_gate.py", "wake") for k in asked), sorted(asked)[:5])
    repo, env, lines, more, says = b20_project(tmp, adapter, root)
    here = {p.name: p for folder in ("tools", f"adapters/{kind}") for p in (repo / "DIRECTOR" / folder).glob("*.py")}
    rows = [(k, f'python -I -X utf8 "{here[k[0]].as_posix()}" ' + " ".join(k[1:]).replace("--transcript x", f'--transcript "{pathlib.Path(more["transcript_path"]).as_posix()}"')) for k in sorted(asked) if k[0] in here]
    check("b20: most of them are in the project", len(rows) > 30, len(rows))
    ask = lambda command: b20_stopped(repo, env, lines, more, adapter, command)  # noqa: E731
    seen = [ask("git status"), ask("git push origin main")]  # as the platform starts them
    check("b20: the checks are there and work: looking runs, a push nobody asked for does not", not seen[0] and seen[1], f"{seen} {lines}"[:900])
    ask = lambda command: b20_stopped(repo, env, lines, more, adapter, command, direct=True)  # noqa: E731
    together = 1 if kind == "codex" else 8  # it takes no line of several commands (CDX_COMPOUND)
    found, later = {}, []
    for state, waits in (("before the brief", (WAITS_BRIEF, WAITS_ALWAYS)), ("after the brief", (WAITS_ALWAYS,))):
        waits = {k for part in waits for who in ("*", kind) for k in part.get(who, {})}
        if state == "after the brief":
            card = repo / "DIRECTOR" / "BRIEF.md"
            check("b20: a program of the project waits for the brief", bool(ask("python product.py")) == (kind in ("antigravity", "codex", "claude")), ask("python product.py"))
            card.write_text(HANDOFF_BRIEF_300, encoding="utf-8")
            says(re.search(r"使用者確認原話：(.*)", HANDOFF_BRIEF_300).group(1).strip(" 「」"))
            done = subprocess.run([sys.executable, "-I", "-B", "-X", "utf8", str(root / "tools" / "spec_gate.py"), "approve", "--brief", str(card),
                                   *(["--from-chat", "--transcript", more["transcript_path"]] if kind == "claude" else [])], cwd=repo, env=env, capture_output=True, encoding="utf-8", errors="replace")
            check("b20: the brief is approved, a program of the project runs", done.returncode == 0 and not ask("python product.py"), f"{(done.stdout + done.stderr)[-500:]} {ask('python product.py')}")
        # a command that waits is no contradiction when it is stopped, so nobody asks for it yet
        later = [row for row in rows if {(row[0][0], w) for w in ("", *row[0][1:])} & waits]
        stopped = b20_which_stop(ask, [row for row in rows if row not in later], together)
        for (key, command), why in stopped:
            for pause in (5, 20, 60):  # a check of a busy PC says `again`, which is no verdict; after the last try it is a stop as any other
                if why and re.search("CANNOT_CHECK|HOOK_BUSY", why[0]):
                    time.sleep(pause)
                    why = ask(command)
            if why:
                found[(state, *key)] = (asked[key], why[0])
        if state == "before the brief":
            few = [row for row in rows if row not in later][:together]
            check("b20: a line is stopped for one command in it", b20_which_stop(ask, few, together, "git push origin main") == [(row, ["the line was stopped"]) for row in few] and len(few) == together, few)
        rows = later + [row for row, _ in stopped]  # an approval stops nothing that ran before it
    if os.environ.get("B20_LIST"):  # the whole list, for the one who looks through it
        pathlib.Path(os.environ["B20_LIST"]).write_text("".join(f"{k[0]} | {' '.join(k[1:])} | {v[0]} | {v[1][:400]}\n" for k, v in found.items()), encoding="utf-8")
    for key, (where, why) in found.items():
        check(f"b20 {kind}, {key[0]}: `{' '.join(key[1:])}` is told in {where} and may run", False, why[:300])
    check(f"b20 {kind}: every suggested command was asked about, before and after the brief", True)
    names = {(k[0], w) for k in asked for w in ("", *k[1:])}
    old = [k for waits in (WAITS_BRIEF, WAITS_ALWAYS) for k in waits.get(kind, {}) if k not in names] + [k for k in WAITS_BRIEF["*"] if k[0] in here and k not in names]
    check("b20: WAITS names only commands a text still tells to run", not old, old)

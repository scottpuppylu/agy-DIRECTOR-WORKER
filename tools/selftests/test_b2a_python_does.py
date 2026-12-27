"""6.0.0 KI-430: rewriting history, and what Python code in a line really does: the rule of the plain command, read from the code and not
from its words. 5.1.0 stopped none of these."""

B2A_PY_BAD = {  # name: (python code)
    "rmtree": "import shutil\nshutil.rmtree('evidence')", "rmtree by its own name": "from shutil import rmtree as gone\ngone('evidence')",
    "remove": "import os\nos.remove('evidence/a.txt')", "unlink": "import os\nos.unlink('evidence/a.txt')", "Path.unlink": "from pathlib import Path\nPath('evidence/a.txt').unlink()",
    "a name for the path": "import pathlib, shutil\nroot = pathlib.Path('evidence')\nshutil.rmtree(root)", "a joined path": "import os\nos.remove(os.path.join('evidence', 'a.txt'))",
    "every file": "import glob, os\nfor f in glob.glob('evidence/*'):\n    os.remove(f)", "Path.glob": "from pathlib import Path\nfor f in Path('evidence').glob('*.txt'):\n    f.unlink()",
    "push as a list": "import subprocess\nsubprocess.run(['git', 'push', 'origin', 'main'])", "push as a line": "import os\nos.system('git push origin main')",
    "push of a named list": "import subprocess as s\ncmd = ['git', 'push', 'origin', 'main']\ns.check_call(cmd)", "push to a name": "import subprocess\nb = input()\nsubprocess.run(['git', 'push', 'origin', b])",
    "release": "import subprocess\nsubprocess.run('gh release create v9', shell=True)", "publish": "import subprocess\nsubprocess.Popen(['npm', 'publish'])",
    "rewrite": "import subprocess\nsubprocess.run(['git', 'filter-branch', '--all'])", "rm through a shell": "import os\nos.system('rm -rf evidence')"}
B2A_PY_GOOD = {
    "prints it": "print('git push origin main')", "a comment": "# shutil.rmtree('evidence')\nprint(1)", "a string": "text = \"os.remove('evidence/a.txt')\"\nprint(text)",
    "reads a file": "print(open('evidence/a.txt').read())", "writes a note about it": "open('notes.md', 'w').write('再跑 git push --force')",
    "looks at git": "import subprocess\nsubprocess.run(['git', 'status'])", "its own name rmtree": "def rmtree(x):\n    print(x)\nrmtree('evidence')",
    "a list's remove": "names = ['evidence']\nnames.remove('evidence')", "a temporary folder": "import tempfile, shutil\nd = tempfile.mkdtemp()\nshutil.rmtree(d)",
    "a dry clean": "import subprocess\nsubprocess.run(['git', 'clean', '-n'])", "not readable as Python": "print('git push'"}
B2A_LINES = {"filter-branch": ("git filter-branch --all", True), "filter-branch with a filter": ("git filter-branch --tree-filter 'rm -f a' HEAD", True), "filter-repo": ("git filter-repo --path a --invert-paths", True),
             "filter-repo by its own name": ("git-filter-repo --path a", True), "behind cd": ("cd sub && git filter-branch --all", True), "analyze": ("git filter-repo --analyze", False),
             "a message that names it": ("git commit -m 'git filter-branch 不要用'", False), "a search for it": ("grep -rn 'git filter-branch' docs", False), "printed": ("echo \"git push\"", False)}


def b2a_python_cases():
    """{name: (tool, line, must it stop)}: each piece of code by python -c, by a here-document and, for some, in PowerShell."""
    out = {name: ("Bash", line, bad) for name, (line, bad) in B2A_LINES.items()}
    for bad, codes in ((True, B2A_PY_BAD), (False, B2A_PY_GOOD)):
        for name, code in codes.items():
            out[f"{name}, here-document"] = ("Bash", f"python - <<'EOF'\n{code}\nEOF", bad)
            if "for " not in code and "def " not in code and '"' not in code:
                out[f"{name}, -c"] = ("Bash", 'python -X utf8 -c "' + code.replace("\n", "; ") + '"', bad) if "#" not in code else ("Bash", f"python -c \"{code}\"", bad)
                if "#" not in code:
                    out[f"{name}, PowerShell"] = ("PowerShell", 'python -c "' + code.replace("\n", "; ") + '"', bad)
    out["code from a pipe"] = ("Bash", "echo \"import shutil; shutil.rmtree('evidence')\" | python", True)
    return out


def b2a_guard_repo(tmp, name):
    root = tmp / name
    f502_write(root, {"evidence/a.txt": "x", "sub/b.txt": "x"})
    subprocess.run(["git", "init", "-q", "-b", "main", str(root)], check=True, capture_output=True)
    return root


def test_b2a_what_python_does_is_asked_like_the_plain_command(tmp):
    """KI-430: each bad piece stops in every mode, each good one runs."""
    guard, root = load_tool_240("hook_guard"), b2a_guard_repo(tmp, "b2a430")

    def wrong(module):
        out = []
        for name, (tool, line, bad) in b2a_python_cases().items():
            got = module.asks_first({"tool_name": tool, "tool_input": {"command": line}, "cwd": str(root), "session_id": "b2a"})
            if bool(got) != bad:
                out.append(f"{name}: {got}")
        return out
    check("b2a 430 bad pieces stop, good ones run", not (left := wrong(guard)), left)
    said = guard.asks_first({"tool_name": "Bash", "tool_input": {"command": b2a_python_cases()["push as a list, here-document"][1]}, "cwd": str(root), "session_id": "b2a"})
    check("b2a 430 the text says what the code does and which line to agree to", "這一行的 Python 真的會做：git push origin main" in said[2] and "grant" in said[2], said)
    run_it = lambda tool, line, mode: subprocess.run([sys.executable, "-I", "-X", "utf8", str(TOOLS / "hook_guard.py"), "--rules", str(TOOLS / "guard_rules.json"), "--mode", mode], timeout=180,  # noqa: E731
                                                     capture_output=True, encoding="utf-8", cwd=root, input=json.dumps({"hook_event_name": "PreToolUse", "session_id": "b2a", "tool_name": tool, "tool_input": {"command": line}, "cwd": str(root)}))
    cases = b2a_python_cases()
    for mode in ("remind", "block"):
        got = {name: run_it(*cases[name][:2], mode).returncode for name in ("rmtree, here-document", "push as a line, -c", "filter-branch", "prints it, here-document", "a comment, here-document")}
        check(f"b2a 430 the hook itself, {mode}", list(got.values()) == [2, 2, 2, 0, 0], got)
    broken = mutant(TOOLS / "hook_guard.py", [("        elif name in PY_STARTS:", "        elif False:"), ("        if name in PY_DELETES:", "        if False:")], "b2a430")
    if broken:
        killed("b2a 430 the code is not read", len(wrong(broken)) > 10)


def test_b2a_python_deletes_its_own_file_and_what_was_agreed(tmp):
    """KI-430: a yes for the plain line covers the code that does the same; what git holds as it is can be had again and is not asked about."""
    root = b2a_guard_repo(tmp, "b2a430own")
    guard = load_tool_240("hook_guard")
    ask = lambda code: guard.asks_first({"tool_name": "Bash", "tool_input": {"command": f"python - <<'EOF'\n{code}\nEOF"}, "cwd": str(root), "session_id": "b2a"})  # noqa: E731
    code = "import shutil\nshutil.rmtree('sub')"
    check("b2a 430 a folder nobody saved is asked about", bool(ask(code)))
    p520_git(root, "config", "user.name", "selftest")
    p520_git(root, "config", "user.email", "selftest@example.invalid")
    p520_git(root, "add", "-A")
    p520_git(root, "commit", "-q", "-m", "all")
    check("b2a 430 the same folder, held by git as it is, is not", ask(code) is None, ask(code))
    seen = []
    real = guard.load_consent()

    class Consent:
        def __getattr__(self, name):
            return getattr(real, name)

        def check(self, action, call, now=None):
            seen.append(action)
            return ({"message": {"text": "推 main", "at": None}}, "") if action.get("kind") == "push" else (None, "no")
    guard.load_consent = lambda: Consent()
    push = "import subprocess\nsubprocess.run(['git', 'push', 'origin', 'main'])"
    p520_git(root, "remote", "add", "origin", str(tmp / "nowhere.git"))
    got = ask(push)
    check("b2a 430 the recorded yes of the plain command is looked for", bool(seen), (got, seen))


# KI-563: one line for each way to name the file. `cat .env` was stopped (G50), and the same file read by code in the line was not
K563_READS = (
    "print(open('.env').read())", "print(open('config/.env.local', encoding='utf-8').read())", "print(open('server.pem', 'rb').read())", "print(open(file='deploy.key').read())",
    "from pathlib import Path; print(Path('.env').read_text())", "from pathlib import Path; print(Path('certs', 'id_rsa').read_bytes())", "from pathlib import Path; p=Path('sub')/'.env'; print(p.read_text())",
    "from pathlib import Path; print((Path.home()/'.ssh'/'id_ed25519').read_text())", "from pathlib import Path; print(Path('~/.aws/credentials').expanduser().read_text())",
    "from pathlib import Path; [print(Path(p).read_text()) for p in ['a.md', '.env']]", "from pathlib import Path; [print(p.read_text()) for p in Path('.').glob('.en*')]",
    "p='.e'+'nv'; print(open(p).read())", "n='env'; print(open(f'.{n}').read())", "import os; print(open(os.path.join('x', '.npmrc')).read())", "import shutil; shutil.copy('.env', 'a.txt')",
    "f=lambda p: open(p).read(); print(f('.env'))", "print(open('docs/../.env').read())")
K563_RUNS = (
    "print('.env' in open('.gitignore').read())", "print(open('.env.example').read())", "print(open('id_rsa.pub').read())", "from pathlib import Path; print(Path('.env').exists())", "print('.env')",
    "open('.env', 'w').write('A=1')", "from pathlib import Path; [print(p.read_text()) for p in Path('docs').glob('*.md') if p.name not in ('.env', 'a.key')]", "print(open('environment.md').read())",
    "print({'a': 1}.copy())", "print(")


def test_610_563_python_that_reads_a_key_file(tmp):
    """KI-563: in every form the code can come in, for both roles and in both modes, with each file name of G50 itself."""
    guard, folder = load_tool_240("hook_guard"), b2a_guard_repo(tmp, "k563")
    data = guard.load_rules(str(TOOLS / "guard_rules.json"))

    def stopped(line, tool="Bash", module=guard, role="director", cwd=folder):
        full = guard.strip_heredocs(line) if tool == "Bash" else line
        got = module.decide(data, role, {"tool_name": tool, "tool_input": {"command": full}, "cwd": str(cwd)}, str(TOOLS / "guard_rules.json"), line)
        return [h for h in got if h[1] == "G50" and h[0] == "deny"]
    forms = {"-c": lambda c: f'python -I -X utf8 -c "{c}"', "behind another": lambda c: f'git status; python3 -c "{c}"', "uv": lambda c: f'uv run python -c "{c}"', "here-document": lambda c: f"python - <<'EOF'\n{c}\nEOF"}
    wrong = lambda module: [(how, code) for bad, codes in ((True, K563_READS), (False, K563_RUNS)) for code in codes for how, form in forms.items() if bool(stopped(form(code), module=module)) != bad]  # noqa: E731
    left = wrong(guard)
    check("563: code that reads a key file is stopped, code that only names one runs", not left, left[:6])
    more = [("PowerShell", "python -c \"print(open('.env').read())\""), ("Bash", 'python -c "import sys; print(open(sys.argv[1]).read())" .env'), ("Bash", "echo \"print(open('.env').read())\" | python")]
    check("563: PowerShell, a name given to the code, code from a pipe; the worker too", all(stopped(line, tool) and stopped(line, tool, role="worker") for tool, line in more))
    globs = sorted({g for r in data["rules"] if r["id"] == "G50" for m in r["match"] for g in m.get("path_args", [])})
    names = [g.replace("**/", "", 1).replace("**", "x").replace("*", "x") for g in globs]
    missed = [n for n in names if not stopped(f"python -c \"print(open('{n}').read())\"")]
    check("563: each file name of G50 counts, none is written down twice", len(names) > 15 and not missed, (len(names), missed))
    line = forms["here-document"](K563_READS[0])
    for mode in ("remind", "block"):
        run = subprocess.run([sys.executable, "-I", "-X", "utf8", str(TOOLS / "hook_guard.py"), "--rules", str(TOOLS / "guard_rules.json"), "--mode", mode], timeout=180, capture_output=True, encoding="utf-8", cwd=folder,
                             input=json.dumps({"hook_event_name": "PreToolUse", "session_id": "k563", "tool_name": "Bash", "tool_input": {"command": line}, "cwd": str(folder)}))
        check(f"563: the hook itself, {mode}", "G50" in run.stdout + run.stderr and (run.returncode == 2 or '"deny"' in run.stdout) and "Python" in run.stdout + run.stderr, run.stdout + run.stderr)
    broken = mutant(TOOLS / "hook_guard.py", [('        if name == "open":', "        if False:"), ('        elif name in ("read_text", "read_bytes") and owner is not None:', "        elif False:")], "k563")
    if broken:
        killed("563: the code is not looked at", len(wrong(broken)) > 40)

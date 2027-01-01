"""Inventories: what a handover needs, the switches in the code, and what the project has (map). Reports; never blocks, moves or deletes.

  python -I -X utf8 tools/check_inventory.py handoff [--director DIR] [--record FILE ...] [--strict]
  python -I -X utf8 tools/check_inventory.py code --plan FILE ... [--repo DIR] [--config FILE ...] [--strict]
  python -I -X utf8 tools/check_inventory.py map [--repo DIR] [--director DIR] [--all | --look | --json]     (dw.py health; --look: dw.py done)
  python -I -X utf8 tools/check_inventory.py decided ID 合併|保留|封存 "WHY" [--repo DIR] [--director DIR]

map      6.0.0 (KI-390): every rule, order, template, list, test, tool, document and branch of the project: its kind, what it is for (read from
         the file itself: first words, title, "about"), and its state: 使用中; 轉接 (a line `轉接：X` near the top: an old name kept for X);
         已被取代 (`已被取代：X`; X has the line `取代：this`); 封存 (`封存：why`, or an archive folder). Nobody keeps a list by hand.
         The first look only remembers what is there; later ones say what came and went since, `~ WARN UNCLASSIFIED` (a new thing whose
         purpose cannot be read) and `~ WARN CANDIDATE <ID>`: the same lines in two files, an old one still used, replaced on one side only,
         a tool nothing names, a link to nothing. Each is said once. They are facts for the Director, not a verdict: guards, old names kept,
         yearly tools and evidence may stay as they are; `decided` keeps the answer in <director>/INVENTORY_DECIDED.jsonl.
         --all: the whole map; --look: what came and went, nothing remembered. Other files (source, pictures) are only counted.
handoff  Taking over a repository starts with four checks (lesson 146). Each needs a record line in the director
         records (default: INDEX.md, RESUME_STATE.md, HANDOFF_MANIFEST.md, DECISION_REGISTER.md, DIRECTOR_LOG.md of
         --director, default DIRECTOR/; --record replaces them), written as a field: the name, then what was looked at
         (a file, address or command) and its result (PASS, CLEAN, OK, DONE, exit 0) or date:
           secrets: / 秘密：          `secrets: privacy_scan CLEAN`
           visibility: / 可見性：     `visibility: example.com/a/b private 2026-12-01`
           deploy_cache: / 部署快取： `deploy_cache: https://example.com 2026-12-01`
           frozen: / 凍結清單：       `frozen: frozen_check PASS`
         Written in another way: the Director reads it and says so (6.1.0, KI-515). Per item one line
         `INVENTORY <item> recorded <file>:<line>` or `~ WARN INVENTORY_MISSING <item>: no record (<how to check>)`,
         last line `INVENTORY: OK|WARN items=4 recorded=n missing=n`.
code     A decision that lives in the code but not in the plan is lost on a change of plan (lesson 154). Lists the
         feature switches of the code and of --config files and reports those the plan files never name:
           - a boolean value, or a key named enabled / enable / *_enabled / use_* / feature*, of a --config JSON file
             (dotted path; the plan must name its last part);
           - an environment switch read in code: os.environ.get("X") / os.getenv("X") / os.environ["X"] /
             process.env.X / Environment.GetEnvironmentVariable("X");
           - a constant FEATURE_* / ENABLE_* / USE_* / FLAG_* / *_ENABLED assigned at the start of a line.
         A switch is named by the plan when its name, or its name without FEATURE_ / ENABLE_ / USE_ / FLAG_ /
         _ENABLED (any case; _ also read as - or a space), is in a --plan file.
         Per switch not named `~ CODE_ONLY <switch> <file>:<line>`, last line
         `CODE_INVENTORY: OK|WARN switches=n in_plan=n code_only=n`. Whether a code-only switch needs a plan line
         is a judgment; the list is the input for it.
Exit 0 (warnings included; 1 with --strict when anything is missing / code-only), 2 when no record / plan file can
be read or a --config is not JSON.
Library: handoff_inventory(paths) -> [(item, where or None, how)]; code_switches(repo, configs) -> [(name, where)];
         code_only(switches, plan_text) -> [(name, where)]; kind_of(path) -> its kind or None; the_map(repo) -> (rows, candidates, others).
"""
import argparse
import ast
import datetime
import hashlib
import json
import os
import pathlib
import re
import subprocess
import sys

ITEMS = (  # the item, the names its field has, how to check
    ("secrets", "secrets?|秘密", "tools/privacy_scan.py; write `secrets: privacy_scan CLEAN`"),
    ("visibility", "visibility|可見性", "the repository's visibility setting; write `visibility: <host>/<owner>/<repo> private <date>`"),
    ("deploy_cache", "deploy[_ ]cache|部署快取", "the deployed site and its cache; write `deploy_cache: <address> <date>`"),
    ("frozen", "frozen(?: list)?|凍結清單", "tools/frozen_check.py; write `frozen: frozen_check PASS`"),
)
# a command, file or address that was looked at, then its result or date
# and nothing else but a second result or date: a sentence beside it may say that it was not done, and that is read
RESULT = r"(?:(?:PASS|CLEAN|OK|DONE)\b|exit[ =:]?0\b|\d{4}-\d{2}-\d{2}\b)"
LOOKED = re.compile(rf"(?=[^\n]*(?:`[^`\n]+`|(?<![\w-])[A-Za-z][A-Za-z0-9]*[_./:-][\w./:-]*\w))(?:[!-~]+[ \t]+){{1,9}}?{RESULT}(?:[ \t,;，；（(]*{RESULT})*[\s*`.。)）]*$", re.A)
OPEN = re.compile(r"\b(?:TODO|TBD)\b")
RECORDS = ("INDEX.md", "RESUME_STATE.md", "HANDOFF_MANIFEST.md", "DECISION_REGISTER.md", "DIRECTOR_LOG.md")
ENV = re.compile(r"os\.environ\.get\(\s*['\"]([A-Za-z_][A-Za-z0-9_]*)|os\.getenv\(\s*['\"]([A-Za-z_][A-Za-z0-9_]*)|"
                 r"os\.environ\[\s*['\"]([A-Za-z_][A-Za-z0-9_]*)|process\.env\.([A-Za-z_][A-Za-z0-9_]*)|"
                 r"GetEnvironmentVariable\(\s*\"([A-Za-z_][A-Za-z0-9_]*)")
CONST = re.compile(r"^\s*(?:(?:public|private|internal|static|const|readonly|final|var|let)\s+)*(?:bool\s+)?"
                   r"((?:FEATURE|ENABLE|USE|FLAG)_[A-Z0-9_]+|[A-Z][A-Z0-9_]*_ENABLED)\s*[:=]")
SWITCH_KEY = re.compile(r"^(?:enabled?|.*_enabled|use_.+|feature.*)$", re.I)
CODE_EXT = {".py", ".cs", ".js", ".ts", ".mjs", ".cjs", ".gd", ".sh", ".ps1"}
SKIP_DIRS = {".git", "node_modules", "__pycache__", ".venv", "venv", "Library", "Temp", "obj", "bin", "dist"}
MAX_FILES, MAX_BYTES = 5000, 1_000_000
BLOCK_RULES = []  # reports only


def handoff_inventory(paths):
    """[(item, 'file:line' or None, how to check)] for the four handover checks."""
    texts = []
    for path in paths:
        try:
            texts.append((pathlib.Path(path), pathlib.Path(path).read_text(encoding="utf-8", errors="replace")))
        except OSError:
            continue
    out = []
    for item, names, how in ITEMS:
        field = re.compile(rf"\s*(?:[-*+]\s+)?(?:\[[xX]\]\s+)?[*`]*(?:{names})[*`]*\s*[:：]\s*(.*)", re.I)
        where = None
        for path, text in texts:
            for n, line in enumerate(text.splitlines(), 1):
                got = field.match(line)
                if got and LOOKED.match(got[1]) and not OPEN.search(line):
                    where = f"{path.as_posix()}:{n}"
                    break
            if where:
                break
        out.append((item, where, how))
    return out, len(texts)


def _config_switches(path):
    data = json.loads(pathlib.Path(path).read_text(encoding="utf-8"))
    found = []

    def walk(node, trail):
        if isinstance(node, dict):
            for key, value in node.items():
                here = trail + [str(key)]
                if isinstance(value, bool) or (SWITCH_KEY.match(str(key)) and not isinstance(value, (dict, list))):
                    found.append((".".join(here), f"{pathlib.Path(path).as_posix()}#{'.'.join(here)}"))
                else:
                    walk(value, here)
        elif isinstance(node, list):
            for value in node:
                walk(value, trail)

    walk(data, [])
    return found


def code_switches(repo=None, configs=()):
    """[(switch name, where)] from the code under REPO and the CONFIGS files, one per name (first place)."""
    seen, out = set(), []
    for config in configs:
        for name, where in _config_switches(config):
            if name not in seen:
                seen.add(name)
                out.append((name, where))
    if repo:
        root, count = pathlib.Path(repo), 0
        for folder, dirs, files in os.walk(root):
            dirs[:] = sorted(d for d in dirs if d not in SKIP_DIRS)
            for name in sorted(files):
                path = pathlib.Path(folder) / name
                if path.suffix.lower() not in CODE_EXT:
                    continue
                count += 1
                if count > MAX_FILES:
                    return out
                try:
                    if path.stat().st_size > MAX_BYTES:
                        continue
                    text = path.read_text(encoding="utf-8", errors="replace")
                except OSError:
                    continue
                rel = path.relative_to(root).as_posix()
                for n, line in enumerate(text.splitlines(), 1):
                    names = [g for m in ENV.finditer(line) for g in m.groups() if g]
                    m = CONST.match(line)
                    if m:
                        names.append(m.group(1))
                    for switch in names:
                        if switch not in seen:
                            seen.add(switch)
                            out.append((switch, f"{rel}:{n}"))
    return out


AFFIX = re.compile(r"^(?:feature|enable|use|flag)_|_enabled?$")


def named_in(name, plan_lower):
    """The plan names the switch: its last part, or that part without FEATURE_ / ENABLE_ / USE_ / FLAG_ / _ENABLED,
    with _ also read as - or a space."""
    last = name.rsplit(".", 1)[-1].lower()
    cores = {last, AFFIX.sub("", last)} - {""}
    return any(form in plan_lower for core in cores for form in {core, core.replace("_", "-"), core.replace("_", " ")})


def code_only(switches, plan_text):
    plan_lower = plan_text.lower()
    return [(name, where) for name, where in switches if not named_in(name, plan_lower)]


# ---- 6.0.0 (KI-390): what the project has ----
KINDS = ("規則", "工單", "範本", "清單", "測試", "工具", "文件", "分支")
RULES = {"claude.md", "claude.local.md", "agents.md", "gemini.md", "skill.md", ".cursorrules", "copilot-instructions.md"}
TEST_FILE = re.compile(r"(?i)(?:^|/)(?:test_[^/]*|[^/]*(?:_test|\.test|\.spec|_spec|tests?))\.(?:py|cs|js|ts|mjs|cjs|gd|sh|ps1|jsx|tsx)$|(?:^|/)selftest\.py$")
TOOL_DIR = {"tools", "scripts", "bin", "ci", "hooks", "workflows"}
MARK = r"^[\s#/*>;\"'|-]*(?:%s)\s*[:：]\s*`?([\w./-]+)"  # a line of its own near the top, not a word in a sentence
STATE = tuple((word, re.compile(MARK % f"{word}|{other}", re.M)) for word, other in (("已被取代", "SUPERSEDED_BY"), ("轉接", "ALIAS_OF"), ("封存", "ARCHIVED")))
REPLACES = re.compile(MARK % "取代|REPLACES|SUPERSEDES", re.M)
ARCHIVE = {"archive", "_archive", "archived", "封存"}
SAME_LINES = 10  # this many lines in a row, comments and imports aside, are the same in two files


def kind_of(path):
    """The kind of one file by where it is and what it is called, or None: source code, a picture, data."""
    pure = pathlib.PurePosixPath(str(path).replace("\\", "/"))
    parts, name, end = {p.lower() for p in pure.parts[:-1]}, pure.name.lower(), pure.suffix.lower()
    if name in RULES or "rules" in parts and parts & {".claude", ".cursor", ".agents"}:
        return "規則"
    if end == ".md" and ("orders" in parts or name.startswith("wo-")):
        return "工單"
    if parts & {"template", "templates"}:
        return "範本"
    if TEST_FILE.search(pure.as_posix()):
        return "測試"
    if end in CODE_EXT | {".bat", ".cmd"} and parts & TOOL_DIR or "workflows" in parts and end in (".yml", ".yaml"):
        return "工具"
    if "director" in parts and end in (".md", ".json", ".jsonl", ".csv") and not any(p.startswith(".") for p in parts):
        return "清單"
    return "文件" if end in (".md", ".rst", ".adoc") else None


def purpose_of(path, text):
    """What the file says it is for, in its own first words, or None."""
    end, top = pathlib.PurePosixPath(path).suffix.lower(), text[:6000]
    if end in (".json", ".jsonl"):
        said = re.search(r'"(?:about|description|title|\$comment|_comment|comment|purpose|_about)"\s*:\s*"([^"]{4,})', top)
        return said and said[1]
    if end in (".md", ".rst", ".adoc"):
        said = re.search(r"^#{1,3}\s+(.{2,})$", top, re.M) or re.search(r"^(?!---|<!--|[|>`-]).{4,}$", top, re.M)
        return said and said[said.re.groups].strip()
    if end == ".py":
        said = re.match(r"(?:\s*#.*\n|\s*\n)*\s*[rRuU]?(?:\"\"\"|\'\'\')\s*(\S.*)", top)
        if said:
            return said[1].rstrip("\"'")
    if end in (".yml", ".yaml"):
        said = re.search(r"^name:\s*(\S.*)$", top, re.M)
        if said:
            return said[1]
    if end in (".html", ".htm"):
        said = re.search(r"<title>\s*([^<]{2,})", top)
        return said and said[1]
    for line in top.splitlines()[:40]:
        said = re.match(r"\s*(?:#(?!!)|//+|/\*+|\*|--|;+|::|REM\b|<!--)\s*(?:<summary>)?\s*(.*)", line)
        if said and len(re.findall(r"[^\W\d_]", said[1])) >= 4 and not re.match(r"-\*-|coding[:=]|</?summary>|using |import |endregion|region", said[1]):
            return said[1].strip()
    return None


def tests_in(path, text):
    """[(name, purpose)] of the test functions of a Python file; its name says what it is for when nothing else does."""
    try:
        tree = ast.parse(text)
    except (SyntaxError, ValueError):
        return []
    out = []
    for node in [n for top in tree.body for n in ([top] if not isinstance(top, ast.ClassDef) else top.body)]:
        if isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef)) and node.name.startswith("test_"):
            words = node.name.split("_")[1:]
            out.append((node.name, next(iter((ast.get_docstring(node) or "").splitlines()), "") or (" ".join(words) if len(words) > 1 else None)))
    return out


def same_parts(texts):
    """[(files, lines, where)]: code that is the same, SAME_LINES lines or more in a row, in several files."""
    seen = {}
    for path, text in texts.items():
        rows = [(n, line.strip()) for n, line in enumerate(text.splitlines(), 1)]
        rows = [(n, line) for n, line in rows if len(line) > 3 and not line.startswith(("#", "//", "*", "/*", "import ", "from ", "using "))]
        for at in range(len(rows) - SAME_LINES + 1):
            key = hash("\n".join(line for _, line in rows[at:at + SAME_LINES]))
            seen.setdefault(key, {}).setdefault(path, rows[at][0])
    groups = {}
    for places in seen.values():
        if len(places) > 1:
            row = groups.setdefault(tuple(sorted(places)), [0, places])
            row[0] += 1
    out = []
    for row in sorted(((files, n + SAME_LINES - 1, where) for files, (n, where) in groups.items()), key=lambda x: (-len(x[0]), -x[1], x[0])):
        if not any(set(row[0]) <= set(more[0]) for more in out):  # some of a family that is named already
            out.append(row)
    return sorted(out, key=lambda x: (-x[1] * len(x[0]), x[0]))


def git_lines(repo, *args):
    try:
        done = subprocess.run(["git", "-C", str(repo), "-c", "core.quotepath=off", *args], capture_output=True, encoding="utf-8", errors="replace", timeout=60)
    except (OSError, subprocess.TimeoutExpired):
        return []
    return done.stdout.splitlines() if done.returncode == 0 else []


def the_map(repo):
    """([{kind, name, purpose, state, by}], [(id, line)], number of other files) of the project at REPO."""
    import importlib.util  # noqa: PLC0415
    spec = importlib.util.spec_from_file_location("dw_check_scope", pathlib.Path(__file__).with_name("check_scope.py"))
    scope = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(scope)
    repo, rows, texts, others = pathlib.Path(repo), [], {}, 0
    files = [f for f in scope.repo_files(repo) if not {p.lower() for p in pathlib.PurePosixPath(f).parts} & SKIP_DIRS
             and not re.search(r"\.bak-[^/]*/", f)]  # nor the folders an upgrade kept as a backup
    for path in files:
        kind, end = kind_of(path), pathlib.PurePosixPath(path).suffix.lower()
        others += kind is None
        if kind is None and end not in CODE_EXT:
            continue
        try:
            if (repo / path).stat().st_size > 4 * MAX_BYTES:
                raise OSError("too large")
            text = (repo / path).read_text(encoding="utf-8-sig", errors="replace")
        except OSError:
            text = ""
        texts[path] = text
        if kind:
            top = "\n".join(text.splitlines()[:40]) if kind != "工單" else ""
            state, by = next(((word, m[1]) for word, rule in STATE for m in [rule.search(top)] if m), ("使用中", None))
            if state == "使用中" and {p.lower() for p in pathlib.PurePosixPath(path).parts[:-1]} & ARCHIVE:
                state = "封存"
            rows.append({"kind": kind, "name": path, "purpose": (purpose_of(path, text) or "")[:160] or None, "state": state, "by": by})
            rows += [{"kind": "測試", "name": f"{path}::{name}", "purpose": why and why[:160], "state": state, "by": None}
                     for name, why in (tests_in(path, text) if kind == "測試" and end == ".py" else [])]
    for r in (r for r in rows if not r["purpose"] and r["kind"] != "測試"):  # another file may say what it is for
        name = re.compile(r"(?<![\w-])" + re.escape(pathlib.PurePosixPath(r["name"]).name) + r"(?![\w-])")
        line = next((x for p, t in texts.items() if p.endswith(".md") and name.search(t) for x in t.splitlines() if name.search(x) and len(x) > len(r["name"]) + 8), "")
        at = name.search(line)
        r["purpose"] = line[max(0, at.start() - 40):][:160].strip(" |-*") if at else None
    merged = set(git_lines(repo, "branch", "--format=%(refname:short)", "--merged", "HEAD"))
    here = set(git_lines(repo, "branch", "--show-current"))
    for line in git_lines(repo, "for-each-ref", "refs/heads", "--format=%(refname:short)%09%(contents:subject)"):
        name, _, why = line.partition("\t")
        rows.append({"kind": "分支", "name": name, "purpose": why or None, "state": "已併入" if name in merged - here else "使用中", "by": None})
    return rows, candidates(repo, rows, texts), others


def candidates(repo, rows, texts):
    """[(id, line)]: what is worth a look, as facts. The id stays the same while the fact does."""
    out, words = [], {}

    def add(line, *key):
        out.append((hashlib.sha256("\n".join(key).encode("utf-8")).hexdigest()[:6], line))
    for path, text in texts.items():
        for word in set(re.findall(r"[\w-]{2,}", text)):
            words.setdefault(word, set()).add(path)
    named = {r["name"]: r for r in rows}
    for r in (r for r in rows if r["name"] in texts):
        pure = pathlib.PurePosixPath(r["name"])
        users = sorted(words.get(pure.stem, set()) - {r["name"]})
        if r["state"] == "已被取代":
            heir = next((n for n in named if n == r["by"] or pathlib.PurePosixPath(n).name == r["by"] or pathlib.PurePosixPath(n).stem == r["by"]), None)
            back = [pathlib.PurePosixPath(x).stem for x in REPLACES.findall("\n".join(texts.get(heir, "").splitlines()[:40]))] if heir else []
            if heir is None:
                add(f"{r['name']} 寫了已被 {r['by']} 取代，但沒有這個檔", "heir", r["name"], r["by"])
            elif pure.stem not in back:
                add(f"{r['name']} 寫了已被 {heir} 取代，{heir} 沒寫「取代：{pure.name}」", "one side", r["name"], heir)
            if [u for u in users if u != heir and named.get(u, {}).get("kind") != "工單"]:
                add(f"{r['name']} 已被取代，還有 {len(users)} 個檔提到它（{'、'.join(users[:3])}）", "still used", r["name"])
        elif r["kind"] == "工具" and r["state"] == "使用中" and not users and "workflows" not in pure.parts:
            add(f"{r['name']} 沒有別的檔提到它", "alone", r["name"])
        if r["kind"] in ("文件", "規則", "清單") and r["state"] == "使用中":
            plain = re.sub(r"```.*?```|`[^`\n]*`", "", texts[r["name"]], flags=re.S)
            gone = sorted({x for x in re.findall(r"\]\(<?([^)<>#\s]+)", plain) if not re.match(r"[a-zA-Z][\w+.-]*:|/|\$|\{", x)
                           and not (pathlib.Path(repo) / r["name"]).parent.joinpath(re.sub(r"%20", " ", x)).exists()})
            if gone:
                add(f"{r['name']} 的連結指到沒有的檔：{'、'.join(gone[:3])}" + (f" 等 {len(gone)} 個" if len(gone) > 3 else ""), "link", r["name"], *gone)
    code = {p: t for p, t in texts.items() if pathlib.PurePosixPath(p).suffix.lower() in CODE_EXT and named.get(p, {}).get("state", "使用中") == "使用中"}
    for same, lines, where in same_parts(code) if len(code) <= MAX_FILES else []:
        add(f"{len(same)} 個檔有相同的 {lines} 行：{'、'.join(f'{p}:{where[p]}' for p in same[:4])}" + (f" 等 {len(same)} 個" if len(same) > 4 else ""), "same", *same)
    return out


def decided_file(repo, director):
    home = pathlib.Path(director) if director else pathlib.Path(repo) / "DIRECTOR"
    return (home if home.is_dir() else pathlib.Path(repo)) / "INVENTORY_DECIDED.jsonl"


def answers(path):
    out = {}
    try:
        for line in pathlib.Path(path).read_text(encoding="utf-8-sig").splitlines():
            row = json.loads(line) if line.strip() else {}
            out[row.get("id")] = row
    except (OSError, ValueError, AttributeError):
        pass
    return out


def show_map(a):
    rows, found, others = the_map(a.repo)
    if a.json:
        print(json.dumps({"rows": rows, "candidates": found, "others": others}, ensure_ascii=False, indent=1))
        return 0
    if not rows:
        return nothing_checked("INVENTORY_MAP", "項目 0：這裡還沒有規則、工具、測試或文件", a.repo)
    rt, known, said = runtime(), answers(decided_file(a.repo, a.director)), []
    state = rt.state_home(a.director or a.repo) / "inventory.json"
    try:
        before = json.loads(state.read_text(encoding="utf-8"))
        old, told = set(before["items"]), set(before["told"])
    except (OSError, ValueError, KeyError, TypeError):
        old, told = None, set()
    now = {f"{r['kind']} {r['name']}": r for r in rows}
    odd = {k for k, r in now.items() if not r["purpose"]}
    waiting = [(i, line) for i, line in found if i not in known]
    count = lambda keys: "、".join(f"{k} {n}" for k in KINDS for n in [sum(x.startswith(k + " ") for x in keys)] if n)  # noqa: E731
    if a.all:
        said = [f"{r['kind']} | {r['name']} | {r['purpose'] or '未分類'} | {r['state']}{' ' + r['by'] if r['by'] else ''}" for r in rows]
        said += [f"~ WARN CANDIDATE {i} {line}" for i, line in waiting]
    elif old is None:
        said = [f"第一次看：{'還沒記' if a.look else '記下現在有的'}，以後只說多了、少了什麼" + (f"；現在就想看可以整理的：check_inventory.py map --all（{len(waiting)} 件）" if waiting else "")]
    else:
        came, went = sorted(set(now) - old), sorted(old - set(now))
        said = [f"多了 {len(came)} 項（{count(came) or '無'}），少了 {len(went)} 項（{count(went) or '無'}）"] if came or went else []
        if not a.look:
            said += [f"~ WARN UNCLASSIFIED {k}：看不出做什麼用；在檔案最前面寫一句" for k in came if k in odd]
            said += [f"~ WARN CANDIDATE {i} {line}" for i, line in waiting if i not in told]
    print("\n".join(said + [f"INVENTORY_MAP: {'FIRST' if old is None else 'OK'} items={len(rows)}（{count(now)}）unclassified={len(odd)} candidates={len(waiting)} "
                             f"decided={len(found) - len(waiting)} other_files={others}"]))
    if not a.look and not a.all or old is None and a.all:
        try:
            state.parent.mkdir(parents=True, exist_ok=True)
            rt.whole_file(state, json.dumps({"items": sorted(now), "told": sorted(i for i, _ in found)}, ensure_ascii=False, indent=0))
        except OSError as error:
            print(f"~ NOTE INVENTORY_MAP 記不下來（{type(error).__name__}），下次會再說一次")
    return 0


def decide(a):
    found = dict(the_map(a.repo)[1])
    if a.id not in found:
        print(f"INVENTORY_DECIDED: FAIL 沒有這一件：{a.id}（map --all 看有哪些）")
        return 1
    row = {"id": a.id, "what": found[a.id], "answer": a.answer, "why": a.why, "at": datetime.datetime.now().astimezone().isoformat(timespec="seconds")}
    path = decided_file(a.repo, a.director)
    import importlib.util  # noqa: PLC0415
    spec = importlib.util.spec_from_file_location("dw_common", pathlib.Path(__file__).with_name("_common.py"))
    common = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(common)
    common.add_line(path, json.dumps(row, ensure_ascii=False))
    print(f"INVENTORY_DECIDED: OK {a.id} {a.answer} -> {path.as_posix()}")
    return 0


def runtime():
    import importlib.util  # noqa: PLC0415
    spec = importlib.util.spec_from_file_location("dw_runtime", pathlib.Path(__file__).with_name("_runtime.py"))
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def nothing_checked(name, why, folder=None):
    """6.0.0 (KI-411): the last line and exit code 3 when nothing was looked at (_runtime.py): never a pass."""
    return runtime().nothing_checked(name, why, folder)


def main(argv=None):
    sys.stdout.reconfigure(encoding="utf-8", errors="backslashreplace")
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    sub = ap.add_subparsers(dest="cmd", required=True)
    h = sub.add_parser("handoff", help="the four handover checks have a record")
    h.add_argument("--director", default="DIRECTOR")
    h.add_argument("--record", nargs="+")
    h.add_argument("--strict", action="store_true")
    c = sub.add_parser("code", help="feature switches in the code that the plan never names")
    c.add_argument("--plan", nargs="+", required=True)
    c.add_argument("--repo")
    c.add_argument("--config", nargs="*", default=[])
    c.add_argument("--strict", action="store_true")
    m = sub.add_parser("map", help="what the project has: kind, purpose, state; what came and went")
    how = m.add_mutually_exclusive_group()
    how.add_argument("--all", action="store_true")
    how.add_argument("--look", action="store_true", help="what came and went; nothing is remembered")
    how.add_argument("--json", action="store_true")
    d = sub.add_parser("decided", help="what the Director decided about one CANDIDATE")
    d.add_argument("id")
    d.add_argument("answer", choices=["合併", "保留", "封存"])
    d.add_argument("why")
    for p in (m, d):
        p.add_argument("--repo")
        p.add_argument("--director", default="DIRECTOR")
    a = ap.parse_args(argv)
    if a.cmd in ("map", "decided"):
        a.repo = a.repo or "."
        home = pathlib.Path(a.repo, "DIRECTOR") if a.director == "DIRECTOR" else pathlib.Path(a.director)
        a.director = str(home) if home.is_dir() else None
        return show_map(a) if a.cmd == "map" else decide(a)
    if a.cmd == "handoff":
        paths = a.record or [pathlib.Path(a.director) / name for name in RECORDS]
        rows, read = handoff_inventory(paths)
        if not read:
            print(f"INVENTORY: NOT_RUN no record could be read ({len(paths)} tried)")
            return 2
        missing = 0
        for item, where, how in rows:
            if where:
                print(f"INVENTORY {item} recorded {where}")
        lost = [f"~ WARN INVENTORY_MISSING {item}: no record ({how})" for item, where, how in rows if not where]
        if lost:  # KI-404: written in other words, or this project has no such thing
            home = pathlib.Path(paths[0]).resolve().parent
            left, said = runtime().director_read("handover_checks", home, lost)
            missing = len(left)
            print("\n".join(left + [line if line.startswith("~") else f"~ {line}" for line in said]))
        print(f"INVENTORY: {'WARN' if missing else 'OK'} items={len(rows)} recorded={len(rows) - missing} "
              f"missing={missing}")
        return 1 if missing and a.strict else 0
    plan_parts = []
    for path in a.plan:
        try:
            plan_parts.append(pathlib.Path(path).read_text(encoding="utf-8", errors="replace"))
        except OSError:
            print(f"~ SKIP {pathlib.Path(path).as_posix()}: not found")
    if not plan_parts:
        print("CODE_INVENTORY: NOT_RUN no plan file could be read")
        return 2
    try:
        switches = code_switches(a.repo, a.config)
    except (OSError, ValueError) as error:
        print(f"CODE_INVENTORY: NOT_RUN config: {error}")
        return 2
    only = code_only(switches, "\n".join(plan_parts))
    for name, where in only:
        print(f"~ CODE_ONLY {name} {where}")
    if not switches:
        return nothing_checked("CODE_INVENTORY", "switches=0: no switch found in the code", a.repo)
    print(f"CODE_INVENTORY: {'WARN' if only else 'OK'} switches={len(switches)} in_plan={len(switches) - len(only)} "
          f"code_only={len(only)}")
    return 1 if only and a.strict else 0


if __name__ == "__main__":
    sys.exit(main())

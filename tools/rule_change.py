"""Which rules and settings changed (5.0.0 S6), and the two early principles that were only text (KI-161).

  python -I -X utf8 rule_change.py diff [--repo DIR] --since REV [--until REV] [--json]
      One line per added / changed / removed normative sentence of a rule file (`RULE <status> <file>#<anchor>: ...`),
      per changed rule of guard_rules.json (`GUARD <status> <file>#<id>`) and per changed result-affecting setting
      file (`SETTING <status> <file>`). Without --until the working tree (untracked files too) is compared. Exit 0
      (also when nothing changed: a report, not a check), 2 cannot run.
  python -I -X utf8 rule_change.py changelog [--repo DIR] --since REV [--version X.Y.Z]
      KI-161 ③: when DW's own rules changed since REV (guard_rules.json, docs/, PURPOSE.md, the rule-file templates,
      adapters/*/*.md), the CHANGELOG.md section of the version (default: the top `## ` section) must name each changed
      file (path, file name or `docs/NN`) or the rule id, and hold the 對齊初衷 line (the PURPOSE five questions).
      `CHANGELOG_MISSING <file>#<anchor>` / `CHANGELOG_NO_PURPOSE <version>`, exit 1; exit 0 when it is in order.
      release.py runs it as one step (hook #2, B3W).
  python -I -X utf8 rule_change.py project-rule --project DIR --topic REGEX [--dw-rule ID --audit LOG]
      KI-161 ①②: the project's own rule for a topic (a heading or a line of CLAUDE.md / AGENTS.md / GEMINI.md /
      TESTING.md ... matching REGEX): `PROJECT_RULE <file>:<line> <text>`, exit 0; none: exit 1 (DW's default holds).
      With --dw-rule and --audit a found rule is also written as one kind=rule_override line.
  python -I -X utf8 rule_change.py overrides --log LOG
      KI-161 ②: one line per kind=rule_override line of the audit log, `RULE_OVERRIDE <rule> source=... scope=...`,
      a safety rule (delete, secret, push, publish, pay) with ` SAFETY` at the end; for doctor. Exit 0 (a list).

Library (other tools call these):
  changes(repo, since, until=None) -> [{"kind": rule|guard|setting, "status": added|changed|removed, "file", "anchor",
                                        "sentence"}]
  normative(text) -> [(anchor, sentence)]           the rule sentences of a Markdown text
  changelog_problems(repo, since, version=None) -> [str]
  project_rule(project, topic) -> (file, line, text) | None
  prefer_project(project, topic, dw_rule, audit=None, session_id=None, scope=None) -> ("project", hit) | ("dw", None)
                                          the project's rule wins and the override is logged
  overrides(log) -> [{"rule", "source", "scope", "safety", "seq"}]                         for doctor
  log_change(audit, file, status, summary, rule="-", anchor="-", session_id=None)        audit kind=rule_change
  log_override(audit, rule, source, scope, session_id=None, safety=None)                 audit kind=rule_override
  user_rule_edit(call) -> fields | None   PostToolUse: the rule_change line for an edit of the project's rule file
  is_setting(path, extra=()) -> bool      a result-affecting setting file (KI-176)
  is_project_rule_file(path) -> bool      a project rule file: a PROJECT_RULE_NAMES name, or (5.0.0 C4B B9) a path
                                          a variant names in adapters/<x>/VARIANT.json `rule_files`
  rule_files(problems=None) -> [pattern]  those VARIANT.json patterns (a bad entry is left out, named in problems)

5.0.0 C4B B9 (agy ask 3): `rule_files` patterns are matched by path parts, case ignored: `*` / `?` / `[..]` stay in
one part, `**` is any number of parts (none too: `.claude/rules/**/*.md` also covers `.claude/rules/a.md`). A pattern
is read from the project root, and since a tool call names an absolute path, a path matches when its last parts match
the whole pattern (`.agent/rules/*.md` covers `/work/p/.agent/rules/x.md`). A pattern starting with `~/` is the
user's home folder: the whole path must match it.

A normative sentence holds 必須 / 不准 / 不得 / 不能 / 不可 / 禁止 / 一律 / 永遠 / 務必 / 只能 / 只准 / 一定要 /
must / never / shall / always / do not / required. Code blocks are skipped, and a sentence ending in 「（說明）」
is an explanation, not a rule (the legal exit of rules_registry.py RULE_UNREGISTERED). Its anchor is the Markdown
heading above it. A new sentence with an old one under the same anchor that is at least 60 % alike is "changed".
Only records and reports: nothing here blocks a tool call.
"""
import argparse
import difflib
import fnmatch
import importlib.util
import json
import pathlib
import re
import subprocess
import sys

TOOLS = pathlib.Path(__file__).resolve().parent
NORMATIVE = re.compile(r"必須|必需|不准|不得|不能|不可|禁止|一律|永遠|務必|只能|只准|一定要|"
                       r"\b(must|never|shall|always|required)\b|\bdo not\b|\bdon't\b", re.I)
EXPLAINED = re.compile(r"（說明）\s*$|\(note\)\s*$", re.I)
SPLIT = re.compile(r"(?<=[。！？；!?])|(?<=\.)\s+(?=[A-Z`*(])")
HEADING = re.compile(r"^\s{0,3}#{1,6}\s+(.*?)\s*#*\s*$")
# DW's own rule files (KI-161 ③: a change here needs a CHANGELOG entry with 對齊初衷)
DW_RULE_GLOBS = ("tools/guard_rules.json", "docs/*.md", "PURPOSE.md", "templates/AGENTS.md",
                 "templates/CLAUDE_PROJECT_SECTION.md", "adapters/*/*.md", "adapters/*/guard_rules*.json")
GUARD_GLOBS = ("tools/guard_rules.json", "adapters/*/guard_rules*.json")
# a user project's rule files (KI-161 ④: an edit is logged as rule_change, never blocked)
PROJECT_RULE_NAMES = ("CLAUDE.md", "CLAUDE.local.md", "AGENTS.md", "AGENTS.override.md", "GEMINI.md", "TESTING.md",
                      ".cursorrules", "copilot-instructions.md", ".clinerules", "CONVENTIONS.md")
# result-affecting settings (KI-176: a change counts as a release; review it after 24 hours and 7 days)
SETTING_GLOBS = ("director_work.json", "*/director_work.json", ".claude/settings.json", ".claude/settings.local.json",
                 "tools/guard_rules.json", "adapters/*/VARIANT.json", ".codex/config.toml", ".gemini/settings.json",
                 "ProjectSettings/*.asset", "*.runsettings", "pytest.ini", "pyproject.toml", "setup.cfg", "tox.ini")
WRITE_TOOLS = ("Write", "Edit", "MultiEdit", "NotebookEdit", "apply_patch")
SAFETY = re.compile(r"刪|delete|remove|rm\b|秘密|secret|token|credential|推送|push|公開|publish|付費|pay", re.I)
ALIKE = 0.6


class CannotRun(Exception):
    """exit 2"""


def _load(name):
    spec = importlib.util.spec_from_file_location(f"dw_rc_{name}", TOOLS / f"{name}.py")
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def _match(path, globs):
    path = re.sub(r"^(\./)+", "", str(path).replace("\\", "/"))
    return any(fnmatch.fnmatchcase(path, g) for g in globs)


def is_setting(path, extra=()):
    return _match(path, tuple(SETTING_GLOBS) + tuple(extra))


def is_dw_rule_file(path):
    return _match(path, DW_RULE_GLOBS)


_RULE_FILES = {}  # tools folder -> the VARIANT.json rule_files patterns, read once a process


def rule_files(problems=None, tools_dir=None):
    """5.0.0 C4B B9: the `rule_files` patterns of every adapters/<x>/VARIANT.json beside the tools folder (read with
    variant_info.variant_values), in file order, each once. An entry that is not a non-empty string (or a value that
    is not a list) is left out and, with problems (a list), named there."""
    folder = pathlib.Path(tools_dir) if tools_dir else TOOLS
    key = str(folder)
    if key in _RULE_FILES and problems is None:
        return _RULE_FILES[key]
    patterns, notes = [], []
    try:
        spec = importlib.util.spec_from_file_location("dw_rc_variant_info", folder / "variant_info.py")
        module = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(module)
        values, notes = module.variant_values("rule_files", folder)
    except (OSError, ImportError, SyntaxError) as error:
        values, notes = {}, [f"variant_info.py cannot be read ({type(error).__name__})"]
    for name, value in sorted(values.items()):
        for entry in value if isinstance(value, list) else [value]:
            if isinstance(entry, str) and entry.strip() and entry.strip() not in patterns:
                patterns.append(entry.strip())
            elif not (isinstance(entry, str) and entry.strip()):
                notes.append(f"{name}: rule_files entry {entry!r} is not a path pattern (a non-empty string)")
    _RULE_FILES[key] = patterns
    if problems is not None:
        problems.extend(notes)
    return patterns


def _parts_match(parts, pattern):
    """True when the path parts match the pattern parts (fnmatch per part, `**` any number of parts)."""
    if not pattern:
        return not parts
    if pattern[0] == "**":
        return any(_parts_match(parts[i:], pattern[1:]) for i in range(len(parts) + 1))
    return bool(parts) and fnmatch.fnmatchcase(parts[0], pattern[0]) and _parts_match(parts[1:], pattern[1:])


def rule_file_match(path, pattern, home=None):
    """5.0.0 C4B B9: True when PATH is a file the rule_files PATTERN names (see the module text), case ignored."""
    parts = [x for x in str(path).replace("\\", "/").lower().split("/") if x not in ("", ".")]
    text = str(pattern).replace("\\", "/").strip().lower()
    if text.startswith("~/"):
        root = str(home if home is not None else pathlib.Path.home()).replace("\\", "/").lower()
        want = [x for x in root.split("/") if x] + [x for x in text[2:].split("/") if x not in ("", ".")]
        return _parts_match(parts, want)
    want = [x for x in text.split("/") if x not in ("", ".")]
    return bool(want) and any(_parts_match(parts[i:], want) for i in range(len(parts)))


def is_project_rule_file(path):
    """A project rule file by name (CLAUDE.md, AGENTS.md ...); case ignored, as Windows and macOS find claude.md too.
    5.0.0 C4B B9: also a path one of the variants' VARIANT.json rule_files patterns names (.agent/rules/*.md ...)."""
    name = pathlib.PurePath(str(path).replace("\\", "/")).name.lower()
    if name in {n.lower() for n in PROJECT_RULE_NAMES}:
        return True
    return any(rule_file_match(path, pattern) for pattern in rule_files())


# ---- normative sentences ----

def normative(text):
    """[(anchor, sentence)] of every rule sentence in a Markdown text (code blocks skipped)."""
    out, anchor, fence = [], "", None
    for raw in str(text).splitlines():
        stripped = raw.strip()
        marker = re.match(r"^(```+|~~~+)", stripped)
        if marker:
            fence = None if fence and stripped.startswith(fence) else (fence or marker.group(1))
            continue
        if fence:
            continue
        head = HEADING.match(raw)
        if head:
            anchor = head.group(1).strip()
            continue
        if re.match(r"^\|?\s*:?-{3,}", stripped):
            continue
        body = re.sub(r"^\s*([-*+]|\d+[.)])\s+", "", raw).strip()
        cells = [c for c in body.strip("|").split("|")] if stripped.startswith("|") else [body]
        for sentence in (piece for cell in cells for piece in SPLIT.split(cell)):
            sentence = sentence.strip().strip("|").strip()
            if not sentence or EXPLAINED.search(sentence):
                continue
            if NORMATIVE.search(re.sub(r"`[^`]*`", "", sentence)):
                out.append((anchor, sentence))
    return out


def _pair(old, new):
    """[(status, anchor, sentence)] comparing two lists of (anchor, sentence)."""
    old_set, new_set = set(old), set(new)
    gone = [x for x in old if x not in new_set]
    out = []
    for anchor, sentence in new:
        if (anchor, sentence) in old_set:
            continue
        best, score = None, 0.0
        for item in gone:
            if item[0] != anchor:
                continue
            ratio = difflib.SequenceMatcher(None, item[1], sentence).ratio()
            if ratio > score:
                best, score = item, ratio
        if best is not None and score >= ALIKE:
            gone.remove(best)
            out.append(("changed", anchor, sentence))
        else:
            out.append(("added", anchor, sentence))
    out += [("removed", a, s) for a, s in gone]
    return out


def _guard_rules(text):
    try:
        data = json.loads(text) if text else {}
    except ValueError:
        return {}
    rules = data.get("rules") if isinstance(data, dict) else None
    return {str(r.get("id")): r for r in rules or [] if isinstance(r, dict)}


# ---- git ----

def _git(repo, *args):
    done = subprocess.run(["git", "-C", str(repo), *args], capture_output=True, encoding="utf-8", errors="replace")
    return done.returncode, done.stdout


def _rev(repo, rev):
    if str(rev).startswith("-"):
        raise CannotRun(f"{rev}: not a revision")
    code, out = _git(repo, "rev-parse", "--verify", "--quiet", f"{rev}^{{commit}}")
    if code != 0:
        raise CannotRun(f"{rev}: no such commit in {repo}")
    return out.strip()


def _show(repo, rev, path):
    if rev is None:
        try:
            return (pathlib.Path(repo) / path).read_text(encoding="utf-8", errors="replace")
        except OSError:
            return None
    code, out = _git(repo, "show", f"{rev}:{path}")
    return out if code == 0 else None


def changed_files(repo, since, until=None):
    """[(status letter, path)] between SINCE and UNTIL (None = the working tree, untracked files too)."""
    base = _rev(repo, since)
    args = ["diff", "--name-status", "--no-renames", base] + ([_rev(repo, until)] if until else [])
    code, out = _git(repo, *args)
    if code != 0:
        raise CannotRun(f"git diff failed in {repo}")
    files = []
    for line in out.splitlines():
        parts = line.split("\t")
        if len(parts) >= 2:
            files.append((parts[0][:1], parts[-1]))
    if until is None:
        code, out = _git(repo, "ls-files", "--others", "--exclude-standard")
        files += [("A", p) for p in out.splitlines() if p.strip()]
    return files


def changes(repo, since, until=None, settings_extra=()):
    """Every added / changed / removed rule sentence, guard rule and setting file between SINCE and UNTIL."""
    repo = pathlib.Path(repo)
    old_rev, new_rev = _rev(repo, since), (_rev(repo, until) if until else None)
    out = []
    for letter, path in changed_files(repo, since, until):
        old = None if letter == "A" else _show(repo, old_rev, path)
        new = None if letter == "D" else _show(repo, new_rev, path)
        status = {"A": "added", "D": "removed"}.get(letter, "changed")
        if is_setting(path, settings_extra):
            out.append({"kind": "setting", "status": status, "file": path, "anchor": "-", "sentence": f"{path} {status}"})
        if _match(path, GUARD_GLOBS):
            before, after = _guard_rules(old), _guard_rules(new)
            for rid in sorted(set(before) | set(after)):
                a, b = before.get(rid), after.get(rid)
                if a == b:
                    continue
                what = "added" if a is None else "removed" if b is None else "changed"
                rule = b or a
                out.append({"kind": "guard", "status": what, "file": path, "anchor": rid,
                            "sentence": str(rule.get("message") or rule.get("purpose") or rid)})
        elif path.lower().endswith(".md") and (is_dw_rule_file(path) or is_project_rule_file(path)):
            for what, anchor, sentence in _pair(normative(old or ""), normative(new or "")):
                out.append({"kind": "rule", "status": what, "file": path, "anchor": anchor, "sentence": sentence})
    return out


# ---- KI-161 ③: CHANGELOG 對齊初衷 ----

def changelog_section(text, version=None):
    """(version, body) of the CHANGELOG section for VERSION, or the top `## ` section."""
    # 5.0.0 C3W: the version stops at the first character that is not part of one, so `## 1.1.0（2026-12-12）`
    # (a full-width bracket, no space) is still the 1.1.0 section
    heads = list(re.finditer(r"^##\s+\[?v?(\d+\.\d+\.\d+(?:[-+][0-9A-Za-z.]+)?)\]?.*$", text, re.M))
    for n, head in enumerate(heads):
        if version is None or head.group(1) == version:
            end = heads[n + 1].start() if n + 1 < len(heads) else len(text)
            return head.group(1), text[head.end():end]
    return version, None


def other_text(repo, since, most=8):
    """6.0.0 (KI-404): changed lines of the rule files without one of the words of NORMATIVE: a rule can be written without them (「請先給總監
    看過再送」), so they are listed for the Director to read; never a problem."""
    out = []
    for letter, path in changed_files(repo, since):
        if not (path.lower().endswith(".md") and is_dw_rule_file(path)) or letter == "D":
            continue
        old = {" ".join(x.split()) for x in (_show(repo, _rev(repo, since), path) or "").splitlines()} if letter != "A" else set()
        fresh = [n for n, x in enumerate((_show(repo, None, path) or "").splitlines(), 1)
                 if re.search(r"\w", x) and " ".join(x.split()) not in old and not NORMATIVE.search(x) and not HEADING.match(x)]
        if fresh:
            out.append(f"RULE_TEXT_UNREAD {path}: 改了 {len(fresh)} 行沒有「必須、不得」這類字的句子（第 {'、'.join(map(str, fresh[:6]))} 行{'…' if len(fresh) > 6 else ''}）；"
                       "程式認不出是不是規則，總監讀一遍，是規則就寫進 CHANGELOG")
    return out[:most] + ([f"RULE_TEXT_UNREAD 還有 {len(out) - most} 個檔"] if len(out) > most else [])


def _named(body, path, anchor):
    path = str(path)
    name = pathlib.PurePath(path).name
    stem = pathlib.PurePath(path).stem
    short = re.match(r"^(docs/\d+)", path)
    words = {path, name, stem} | ({short.group(1)} if short else set())
    if anchor and anchor != "-" and re.match(r"^[A-Z]+-?\d+[a-z]?$", str(anchor)):
        words.add(str(anchor))
    return any(w and w in body for w in words)


def changelog_problems(repo, since, version=None):
    repo = pathlib.Path(repo)
    found = [c for c in changes(repo, since) if c["kind"] in ("rule", "guard") and is_dw_rule_file(c["file"])]
    if not found:
        return []
    try:
        text = (repo / "CHANGELOG.md").read_text(encoding="utf-8")
    except OSError:
        return ["CHANGELOG_MISSING CHANGELOG.md: no CHANGELOG.md, but DW rules changed"]
    ver, body = changelog_section(text, version)
    if body is None:
        return [f"CHANGELOG_MISSING {version}: no CHANGELOG section for this version, but DW rules changed"]
    problems = []
    if "對齊初衷" not in body:
        problems.append(f"CHANGELOG_NO_PURPOSE {ver}: DW rules changed, but the section has no 對齊初衷 line "
                        "(the PURPOSE five questions)")
    for item in found:
        if not _named(body, item["file"], item["anchor"]):
            problems.append(f"CHANGELOG_MISSING {item['file']}#{item['anchor'] or '-'}: {item['status']} "
                            f"\"{item['sentence'][:60]}\" is not named in the {ver} section")
    return list(dict.fromkeys(problems))


# ---- KI-161 ①②: the project's own rule wins; the override is on the audit chain ----

def project_rule(project, topic):
    """(file, line, text) of the first heading or line of the project's rule files matching TOPIC, or None."""
    pattern = re.compile(topic) if isinstance(topic, str) else topic
    project = pathlib.Path(project)
    for name in PROJECT_RULE_NAMES:
        for path in (project / name, project / ".github" / name, project / ".claude" / name):
            if not path.is_file():
                continue
            try:
                lines = path.read_text(encoding="utf-8", errors="replace").splitlines()
            except OSError:
                continue
            for n, line in enumerate(lines, 1):
                if pattern.search(line):
                    return path.relative_to(project).as_posix(), n, line.strip()
    return None


def prefer_project(project, topic, dw_rule, audit=None, session_id=None, scope=None):
    """KI-161 ①②: whose rule holds for TOPIC. The project's own rule file wins ("project", (file, line, text)); then,
    with AUDIT, one kind=rule_override line says DW_RULE gave way to it. No project rule: ("dw", None), nothing
    written. Writing the audit line never changes the answer (a full disk does not bring DW's default back)."""
    hit = project_rule(project, topic)
    if not hit:
        return "dw", None
    if audit:
        try:
            log_override(audit, dw_rule, f"{hit[0]}:{hit[1]}", scope or str(topic), session_id)
        except Exception:  # noqa: BLE001 - the record is best effort; the project's rule still holds
            pass
    return "project", hit


def overrides(log):
    """KI-161 ②: the kind=rule_override lines of an audit log, for doctor; unreadable lines are skipped."""
    found = []
    try:
        lines = pathlib.Path(log).read_text(encoding="utf-8", errors="replace").splitlines()
    except OSError:
        return found
    for line in lines:
        try:
            entry = json.loads(line)
        except ValueError:
            continue
        if not isinstance(entry, dict) or entry.get("kind") != "rule_override":
            continue
        result = entry.get("result") if isinstance(entry.get("result"), dict) else {}
        found.append({"rule": entry.get("rule"), "source": entry.get("reason"), "scope": result.get("scope"),
                      "safety": bool(result.get("safety")), "seq": entry.get("seq")})
    return found


def _event(audit, kind, rule, reason, result, session_id):
    return _load("audit_log").append_event(audit, kind, rule, reason, result, session_id)


def log_change(audit, file, status, summary, rule="-", anchor="-", session_id=None):
    """One kind=rule_change line (DISPATCH_BATCH3 3.3)."""
    return _event(audit, "rule_change", rule or "-", summary,
                  {"status": status, "file": str(file), "anchor": anchor or "-"}, session_id)


def log_override(audit, rule, source, scope, session_id=None, safety=None):
    """One kind=rule_override line: DW's rule RULE gave way to the project's (SOURCE: file:line or the time of the
    user's words), for SCOPE only. A safety rule (delete, secret, push, publish, pay) is marked safety: true for doctor
    to point out; it is still not blocked (AR-083)."""
    if safety is None:
        safety = bool(SAFETY.search(f"{rule} {scope}"))
    result = {"status": "override", "scope": str(scope)}
    if safety:
        result["safety"] = True
    return _event(audit, "rule_override", rule, source, result, session_id)


def _edited_path(call):
    data = call.get("tool_input") if isinstance(call.get("tool_input"), dict) else {}
    for key in ("file_path", "notebook_path", "path"):
        if isinstance(data.get(key), str) and data[key].strip():
            return data[key]
    return None


def user_rule_edit(call):
    """KI-161 ④: the kind=rule_change fields for a PostToolUse call that wrote one of the project's rule files, or
    None (any other call, any other file). The summary is the tool and the sha256 of the masked input; the content is
    not kept."""
    if not isinstance(call, dict) or call.get("tool_name") not in WRITE_TOOLS:
        return None
    if call.get("hook_event_name") not in (None, "PostToolUse"):
        return None
    path = _edited_path(call)
    if not path or not is_project_rule_file(path):
        return None
    log = _load("audit_log")
    digest = log.input_digest(call.get("tool_input"))
    status = "added" if call.get("tool_name") == "Write" and isinstance(call.get("tool_response"), dict) and \
        call["tool_response"].get("type") == "create" else "changed"
    sid = call.get("session_id") if isinstance(call.get("session_id"), str) else None
    return {"kind": "rule_change", "rule": "-", "reason": f"{call['tool_name']} {pathlib.PurePath(path).name} "
            f"input_sha256={digest[:16]}", "result": {"status": status, "file": path.replace("\\", "/"), "anchor": "-"},
            "session_id": sid}


def main(argv=None):
    sys.stdout.reconfigure(encoding="utf-8", errors="backslashreplace")
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    sub = ap.add_subparsers(dest="cmd", required=True)
    p = sub.add_parser("diff", help="list the changed rule sentences, guard rules and settings")
    p.add_argument("--repo", default=".")
    p.add_argument("--since", required=True)
    p.add_argument("--until")
    p.add_argument("--json", action="store_true")
    p = sub.add_parser("changelog", help="DW rules changed: the CHANGELOG section names them and has 對齊初衷")
    p.add_argument("--repo", default=".")
    p.add_argument("--since", required=True)
    p.add_argument("--version")
    p = sub.add_parser("project-rule", help="the project's own rule for a topic")
    p.add_argument("--project", default=".")
    p.add_argument("--topic", required=True)
    p.add_argument("--dw-rule", help="the DW rule that gives way (with --audit: write a rule_override line)")
    p.add_argument("--audit", help="audit log for the rule_override line")
    p = sub.add_parser("overrides", help="list the rule_override lines of an audit log (for doctor)")
    p.add_argument("--log", required=True)
    a = ap.parse_args(argv)
    try:
        if a.cmd == "diff":
            found = changes(a.repo, a.since, a.until)
            if a.json:
                print(json.dumps(found, ensure_ascii=False, indent=1))
            for item in [] if a.json else found:
                tag = {"rule": "RULE", "guard": "GUARD", "setting": "SETTING"}[item["kind"]]
                where = item["file"] if item["kind"] == "setting" else f"{item['file']}#{item['anchor'] or '-'}"
                print(f"{tag} {item['status']} {where}" + ("" if item["kind"] == "setting" else f": {item['sentence'][:120]}"))
            return 0
        if a.cmd == "changelog":
            problems, said = _load("_runtime").director_read("rule_text", pathlib.Path(a.repo).resolve(), changelog_problems(a.repo, a.since, a.version),
                                                             r"^CHANGELOG_MISSING [^#]*#")  # KI-404: the sentence holds such a word and is no rule
            for line in problems + [f"~ {x}" for x in said + other_text(a.repo, a.since)]:
                print(line)
            return 1 if problems else 0
        if a.cmd == "overrides":
            for item in overrides(a.log):
                print(f"RULE_OVERRIDE {item['rule']} source={item['source']} scope={item['scope']}"
                      + (" SAFETY" if item["safety"] else ""))
            return 0
        if a.dw_rule and a.audit:
            _, found = prefer_project(a.project, a.topic, a.dw_rule, a.audit)
        else:
            found = project_rule(a.project, a.topic)
        if found:
            print(f"PROJECT_RULE {found[0]}:{found[1]} {found[2][:160]}")
            return 0
        return 1
    except CannotRun as error:
        print(f"NOT_RUN {error}")
        return 2
    except re.error as error:
        print(f"NOT_RUN --topic: {error}")
        return 2


if __name__ == "__main__":
    sys.exit(main())

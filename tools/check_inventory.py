"""Handover inventory in one place (5.0.0 KI-184; lessons 146, 154). Only reads; reports, never blocks.

  python -I -X utf8 tools/check_inventory.py handoff [--director DIR] [--record FILE ...] [--strict]
  python -I -X utf8 tools/check_inventory.py code --plan FILE ... [--repo DIR] [--config FILE ...] [--strict]

handoff  Taking over a repository starts with four checks (lesson 146). Each needs a record line in the director
         records (default: INDEX.md, RESUME_STATE.md, HANDOFF_MANIFEST.md, DECISION_REGISTER.md, DIRECTOR_LOG.md of
         --director, default DIRECTOR/; --record replaces them):
           secrets      秘密 / secret / privacy_scan / 金鑰              check with tools/privacy_scan.py
           visibility   可見性 / visibility / 公開 / 私人 / private / public  check the repository settings
           deploy_cache 部署快取 / deploy cache / CDN / gh-pages / 快取     check the deployed site and its cache
           frozen       凍結 / frozen / frozen_check                      check with tools/frozen_check.py
         A line that says it is not done yet (未查 待查 TODO TBD 還沒) is not a record. Per item one line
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
         code_only(switches, plan_text) -> [(name, where)].
"""
import argparse
import json
import os
import pathlib
import re
import sys

ITEMS = (
    ("secrets", r"秘密|機密|\bsecrets?\b|privacy_scan|金鑰|\bAPI key", "tools/privacy_scan.py"),
    ("visibility", r"可見性|\bvisibility\b|公開|私人|\bprivate\b|\bpublic\b", "the repository's visibility setting"),
    ("deploy_cache", r"部署快取|deploy(?:ment)? cache|\bCDN\b|gh-pages|快取", "the deployed site and its cache"),
    ("frozen", r"凍結|\bfrozen\b|frozen_check", "tools/frozen_check.py"),
)
NOT_YET = re.compile(r"未查|待查|還沒|尚未|\bTODO\b|\bTBD\b", re.I)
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
    for item, pattern, how in ITEMS:
        where = None
        for path, text in texts:
            for n, line in enumerate(text.splitlines(), 1):
                if re.search(pattern, line, re.I) and not NOT_YET.search(line):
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
    a = ap.parse_args(argv)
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
            else:
                missing += 1
                print(f"~ WARN INVENTORY_MISSING {item}: no record ({how})")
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
    print(f"CODE_INVENTORY: {'WARN' if only else 'OK'} switches={len(switches)} in_plan={len(switches) - len(only)} "
          f"code_only={len(only)}")
    return 1 if only and a.strict else 0


if __name__ == "__main__":
    sys.exit(main())

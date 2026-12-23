"""Known traps (templates/KNOWN_TRAPS.md, 4.0.0 R-12): turn each trap's check into a pre-commit pygrep hook, or
scan files with the same rules here.

A trap is registered only when it has a check that runs. The 檢查指令 (check) cell holds code spans:

  `pygrep: REGEX`        a Python regular expression; a match is the trap (exported as a pygrep hook)
  `files: REGEX`         optional: only file paths this regex finds (re.search), default every text file
  `args: -i`             optional: -i (ignore case), --multiline (whole file, . matches newlines), --negate (the trap
                         is a file that does NOT match)
  `run: COMMAND`         a check that is a script, not a pattern: listed in the export as a comment (run it in the
                         project's guard_check), never exported as a hook

pygrep (pre-commit's built-in language, nothing downloaded) compiles the pattern as bytes and searches each line of
the file opened in binary, unless --multiline; the regex is checked the same way here (checked against the
pre-commit documentation and source, 2026-12-04).

  trap_export.py KNOWN_TRAPS.md                  print the hooks (a `repos:` block of .pre-commit-config.yaml)
  trap_export.py KNOWN_TRAPS.md --out FILE       write them to FILE (a new file; --force to replace)
  trap_export.py KNOWN_TRAPS.md --order ORDER [--repo REPO] [--candidate SHA]
                                                 6.0.0 (KI-405): search the files the order changed; `dw.py done` and
                                                 `gate_check.py --match` do it at every hand-in
  trap_export.py KNOWN_TRAPS.md --scan PATH...   search these files / folders with the pygrep rules, without
                                                 pre-commit: each hit prints `TRAP <ID> <file>:<line>`

Problems (exit 1): a trap without a check (TRAP_NO_CHECK: a ban in words only is not registered), a regex that does
not compile, an unknown arg, a repeated ID, a missing column. --scan also exits 1 on any hit. Exit 2: the list
cannot be read or has no trap table. Only --out writes, and only the file it names. Standard library only; it does
not install or run pre-commit.
"""
import argparse
import pathlib
import re
import sys

COLUMNS = {"id": ("id",), "trap": ("陷阱", "trap"), "check": ("檢查指令", "check")}
ARGS = {"-i": re.IGNORECASE, "--multiline": re.MULTILINE | re.DOTALL, "--negate": 0}
SPAN = re.compile(r"`([^`]*)`")
DOC_URL = "https://pre-commit.com/#pygrep"


def split_row(line):
    r"""The cells of a table row: `|` splits outside code spans; `\|` is a literal bar (in code spans too, as GFM)."""
    line = line.strip()
    line = line[1:] if line.startswith("|") else line
    line = line[:-1] if line.endswith("|") and not line.endswith("\\|") else line
    out, cell, code, i = [], [], False, 0
    while i < len(line):
        ch = line[i]
        if ch == "\\" and line[i + 1:i + 2] == "|":  # GFM: `\|` is a bar in code spans too
            cell.append("|")
            i += 2
            continue
        if ch == "`":
            code = not code
        if ch == "|" and not code:
            out.append("".join(cell).strip())
            cell = []
        else:
            cell.append(ch)
        i += 1
    out.append("".join(cell).strip())
    return out


def trap_table(text):
    """(header, rows) of the first table whose header names 檢查指令 (or check); ([], []) when none."""
    lines = text.splitlines()
    for n, line in enumerate(lines):
        if line.lstrip().startswith("|") and re.search(r"檢查指令|\bcheck\b", line, re.I):
            rows = []
            for row in lines[n + 1:]:
                if not row.lstrip().startswith("|"):
                    break
                got = split_row(row)
                if not all(re.fullmatch(r"[\s:\-]*", c) for c in got):
                    rows.append(got)
            return split_row(line), rows
    return [], []


def parse_check(cell):
    """{"pygrep": str|None, "files": str|None, "args": [..], "run": [..]} from a check cell's code spans."""
    found = {"pygrep": None, "files": None, "args": [], "run": []}
    for span in SPAN.findall(cell):
        key, sep, value = span.partition(":")
        key, value = key.strip().lower(), value.strip()
        if not sep or not value:
            continue
        if key in ("pygrep", "files"):
            found[key] = value
        elif key == "args":
            found["args"] += value.split()
        elif key == "run":
            found["run"].append(value)
    return found


def load(path):
    """(traps, problems): traps are dicts id / name / pygrep / files / args / run / flags. Raises ValueError when the
    file has no trap table, OSError / UnicodeDecodeError when it cannot be read."""
    head, rows = trap_table(pathlib.Path(path).read_text(encoding="utf-8-sig"))
    if not head:
        raise ValueError("no trap table (a header naming 檢查指令 or check)")
    low = [h.casefold() for h in head]
    where = {f: next((i for i, h in enumerate(low) if any(h == n or h.startswith(n) for n in names)), None)
             for f, names in COLUMNS.items()}
    problems = [f"TRAP_FORMAT: the table has no column for {f}" for f, i in where.items() if i is None]
    if problems:
        return [], problems
    traps, seen = [], set()
    for row in rows:
        cell = lambda f: row[where[f]].strip() if where[f] < len(row) else ""  # noqa: E731
        ident = cell("id") or "(no ID)"
        if ident in seen:
            problems.append(f"TRAP_FORMAT {ident}: listed twice")
        seen.add(ident)
        check = parse_check(cell("check"))
        check["run"] = [r for r in check["run"] if not re.fullmatch(r"<[^<>]*>", r)]  # `run: <...>` is a blank
        trap = dict(id=ident, name=cell("trap") or ident, flags=0, **check)
        if not check["pygrep"] and not check["run"]:
            problems.append(f"TRAP_NO_CHECK {ident}: no `pygrep: REGEX` or `run: COMMAND` in 檢查指令; a ban in words "
                            "only is not registered yet")
        for arg in check["args"]:
            if arg not in ARGS:
                problems.append(f"TRAP_ARGS {ident}: unknown arg {arg} (use -i, --multiline or --negate)")
            else:
                trap["flags"] |= ARGS[arg]
        for key in ("pygrep", "files"):
            if check[key]:
                try:  # pygrep compiles its pattern as bytes; files / exclude are str patterns
                    re.compile(check[key].encode("utf-8"), trap["flags"]) if key == "pygrep" else re.compile(check[key])
                except re.error as error:
                    problems.append(f"TRAP_REGEX {ident}: {key} does not compile: {error}")
        traps.append(trap)
    return traps, problems


def quote(text):
    """A YAML single-quoted scalar ('' stands for ')."""
    return "'" + text.replace("'", "''") + "'"


def hook_id(ident):
    return "known-trap-" + (re.sub(r"[^a-z0-9]+", "-", ident.lower()).strip("-") or "x")


def export(traps, source):
    """The text of the pygrep hooks: a `repos:` block with one local repo."""
    out = [f"# Known traps exported by trap_export.py from {source} (DIRECTOR-WORK 4.0.0, R-12).",
           "# Copy into .pre-commit-config.yaml (or keep as one); pygrep is built into pre-commit, nothing downloaded.",
           f"# Format: {DOC_URL}",
           "repos:", "  - repo: local", "    hooks:"]
    scripts = []
    for trap in traps:
        if trap["run"]:
            scripts += [f"#   {trap['id']}: {command}" for command in trap["run"]]
        if not trap["pygrep"]:
            continue
        out += [f"      - id: {hook_id(trap['id'])}", f"        name: {quote(trap['id'] + ' ' + trap['name'])}",
                f"        entry: {quote(trap['pygrep'])}", "        language: pygrep"]
        out.append(f"        files: {quote(trap['files'])}" if trap["files"] else "        types: [text]")
        if trap["args"]:
            out.append("        args: [" + ", ".join(trap["args"]) + "]")
    if scripts:
        out += ["# Checks that are scripts, not patterns: run them in the project's guard_check:"] + scripts
    return "\n".join(out) + "\n"


def scan(traps, paths):
    """Hits of the pygrep traps in paths (files, or folders searched recursively): [(id, file, line)]; line 0 is a
    whole-file hit (--multiline) or a --negate miss."""
    files = []
    for p in map(pathlib.Path, paths):
        files += sorted(f for f in p.rglob("*") if f.is_file()) if p.is_dir() else [p]
    hits = []
    for trap in (t for t in traps if t["pygrep"]):
        pattern = re.compile(trap["pygrep"].encode("utf-8"), trap["flags"])
        chosen = [f for f in files if not trap["files"] or re.search(trap["files"], f.as_posix())]
        for f in chosen:
            data = f.read_bytes()
            if "--negate" in trap["args"]:
                if not pattern.search(data):
                    hits.append((trap["id"], f, 0))
            elif "--multiline" in trap["args"]:
                if pattern.search(data):
                    hits.append((trap["id"], f, 0))
            else:
                hits += [(trap["id"], f, n) for n, line in enumerate(data.splitlines(keepends=True), 1)
                         if pattern.search(line)]
    return hits


def of_order(order, repo=".", candidate=None):
    """The files an order changed that are still there (scope_check.py order_files). RuntimeError when git cannot tell."""
    import importlib.util  # noqa: PLC0415
    spec = importlib.util.spec_from_file_location("dw_scope_check", pathlib.Path(__file__).with_name("scope_check.py"))
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    root, _, _, paths = module.order_files(repo, pathlib.Path(order).read_text(encoding="utf-8-sig"), order, candidate)
    return [p for p in (pathlib.Path(root) / name for name in sorted(paths)) if p.is_file()]


def nothing_checked(name, why, folder=None):
    """6.0.0 (KI-411): the last line and exit code 3 when nothing was looked at (_runtime.py): never a pass."""
    import importlib.util  # noqa: PLC0415
    spec = importlib.util.spec_from_file_location("dw_runtime", pathlib.Path(__file__).with_name("_runtime.py"))
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module.nothing_checked(name, why, folder)


def main(argv=None):
    sys.stdout.reconfigure(encoding="utf-8")  # before parse_args: --help prints during parsing
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("traps", help="the known-traps list (KNOWN_TRAPS.md)")
    ap.add_argument("--out", help="write the hooks to this new file instead of printing them")
    ap.add_argument("--force", action="store_true", help="with --out: replace an existing file")
    ap.add_argument("--scan", nargs="+", metavar="PATH", help="search these files or folders with the pygrep rules")
    ap.add_argument("--order", help="search the files this work order changed")
    ap.add_argument("--repo", default=".", help="with --order: its checkout")
    ap.add_argument("--candidate", help="with --order: the commit handed in (default: the working files)")
    a = ap.parse_args(argv)
    if a.order:
        try:
            a.scan = [str(p) for p in of_order(a.order, a.repo, a.candidate)]
        except (OSError, UnicodeDecodeError, RuntimeError) as error:
            print(f"TRAPS: NOT_RUN cannot tell which files the order changed ({error})")
            return 2
        if not a.scan:
            return nothing_checked("TRAPS", "the order changed no file", pathlib.Path(a.traps).resolve().parent)
    if a.out and a.scan:
        ap.error("--out and --scan do not go together")
    path = pathlib.Path(a.traps)
    try:
        traps, problems = load(path)
    except (OSError, UnicodeDecodeError, ValueError) as error:
        print(f"FAIL {path.name}: {error if type(error) is ValueError else 'cannot be read as UTF-8 text'}")
        return 2
    for p in problems:
        print(f"  - ✗ {p}")
    if a.scan:
        hits = scan(traps, a.scan)
        for ident, f, n in hits:
            print(f"TRAP {ident} {f.as_posix()}:{n}" if n else f"TRAP {ident} {f.as_posix()}")
        searched = sum(1 for t in traps if t["pygrep"])
        files = sum(1 for p in map(pathlib.Path, a.scan) for f in (p.rglob("*") if p.is_dir() else [p]) if f.is_file())
        left = [t["id"] for t in traps if t["run"]]
        if left:
            print(f"~ NOT_RUN {', '.join(left)}: their check is a script (`run:`), not a pattern; run it in the project's guard_check")
        if not problems and not hits and not (searched and files):
            return nothing_checked("TRAPS", f"patterns={searched} files={files}: nothing was searched", path.resolve().parent)
        print(f"TRAPS: {'FAIL' if problems or hits else 'PASS'} traps={len(traps)} hits={len(hits)}" + (f" not_run={len(left)}" if left else ""))
        return 1 if problems or hits else 0
    text = export(traps, path.name)
    if a.out:
        out = pathlib.Path(a.out)
        if out.exists() and not a.force:
            print(f"FAIL {out.name} exists; --force to replace it")
            return 2
        out.write_text(text, encoding="utf-8")
    else:
        print(text, end="")
    hooks = sum(1 for t in traps if t["pygrep"])
    print(f"TRAPS: {'FAIL' if problems else 'PASS'} traps={len(traps)} hooks={hooks}"
          + (f" written={pathlib.Path(a.out).name}" if a.out else ""))
    return 1 if problems else 0


if __name__ == "__main__":
    try:
        sys.exit(main())
    except KeyboardInterrupt:
        sys.exit(130)
    except Exception as error:  # the top level hides tracebacks; the problem is still reported
        print(f"FAIL trap_export: internal error ({type(error).__name__})")
        sys.exit(2)

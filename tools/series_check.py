"""One change, five repos (6.0.0, KI-345, KI-350, KI-368): who else calls what changed, does each repo pass its own tests, and
does a change that is out have its own version.

  python -I -X utf8 tools/series_check.py callers --since REF [--repo NAME=DIR ...] [--name FUNC ...]
  python -I -X utf8 tools/series_check.py tests   [--repo NAME=DIR ...] [--max SECONDS]
  python -I -X utf8 tools/series_check.py version [--repo NAME=DIR ...]

The repo of this file is always `base`; --repo adds the others (cld, dsh, cdx, agy; a worktree does). It reads, and `tests`
runs what the repos have; it never edits, commits or pushes.

callers   the functions and constants of tools/*.py whose answer changed since REF: RETURN (what it gives back), ARGS (how it
          is called), VALUE (a constant), REMOVED; and every line of the other files, in every repo, that names one of them.
          Look at each before the change goes out: a variant that reads the old form breaks without a word.
tests     each repo's own tests: the base's tools/selftest.py --quick, a variant's adapters/*/selftest*.py. Run it before a fix
          is put into several repos, not after. Exit 1 when one fails, runs too long or a repo has none.
version   PATCH_WITHOUT_VERSION: tools, docs, templates or adapters changed after the tag of the VERSION the repo still says.
          Installed projects compare versions, so they never hear of it: give the patch a version of its own.
Exit 0 / 1 (tests: something failed; version: a patch without a version) / 2 (cannot read). Standard library only.
"""
import argparse
import ast
import importlib.util
import pathlib
import re
import shutil
import subprocess
import sys
import time

HERE = pathlib.Path(__file__).resolve().parent
LAYERS = ("base", "cld", "dsh", "cdx", "agy")
SHIPPED = ("tools", "docs", "templates", "adapters", "BOOTSTRAP.md", ":(exclude,glob)**/BASE_SYNC.json")  # what a project gets
COMMON = {"main", "load", "run", "read", "git", "log", "now", "check", "render", "_load", "home"}  # names too many things have


def git(repo, *args):
    done = subprocess.run(["git", "-C", str(repo), *args], capture_output=True, text=True, encoding="utf-8", errors="replace")
    return done.returncode, done.stdout


def repos_of(values):
    """{layer: folder}: base is this repo, the others from NAME=DIR."""
    out = {"base": HERE.parent}
    for value in values or []:
        name, sep, folder = value.partition("=")
        if not sep or not name.strip():
            sys.exit(f"series_check: --repo wants NAME=DIR, not {value}")
        if not pathlib.Path(folder).is_dir():
            sys.exit(f"series_check: no such folder: {folder}")
        out[name.strip().lower()] = pathlib.Path(folder)
    return out


def shape(node):
    """What a caller sees of a function: (its arguments, what it returns or yields)."""
    given = [ast.dump(n.value) if n.value is not None else "None" for n in ast.walk(node)
             if isinstance(n, (ast.Return, ast.Yield, ast.YieldFrom))]
    return ast.dump(node.args), sorted(given)


def parts(source):
    """{name: ("def", args, returns) / ("value", text)} of a module's top level and its classes."""
    out = {}

    def walk(body, before=""):
        for node in body:
            if isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef)):
                out[before + node.name] = ("def", *shape(node))
            elif isinstance(node, ast.ClassDef):
                walk(node.body, f"{before}{node.name}.")
            elif isinstance(node, ast.Assign) and not before:
                for target in node.targets:
                    if isinstance(target, ast.Name):
                        out[target.id] = ("value", ast.dump(node.value))
    walk(ast.parse(source).body)
    return out


def changed(repo, since):
    """({module: {name: what changed}}, files looked at, files that cannot be read) of tools/*.py since a commit."""
    code, out = git(repo, "diff", "--name-only", since, "--", "tools")
    if code != 0:
        sys.exit(f"series_check: {since} is no commit of {repo}")
    files = [f for f in out.splitlines() if re.fullmatch(r"tools/[\w.-]+\.py", f) and f != "tools/selftest.py"]
    found, broken = {}, []
    for file in files:
        code, before = git(repo, "show", f"{since}:{file}")
        path = pathlib.Path(repo) / file
        try:
            old = parts(before) if code == 0 else {}
            new = parts(path.read_text(encoding="utf-8")) if path.is_file() else {}
        except (SyntaxError, ValueError):
            broken.append(file)
            continue
        rows = {}
        for name, was in old.items():
            is_now = new.get(name)
            if is_now is None or is_now[0] != was[0]:
                rows[name] = "REMOVED"
            elif was[0] == "value" and is_now != was:
                rows[name] = "VALUE"
            elif was[0] == "def" and is_now != was:
                rows[name] = "+".join(word for word, a, b in (("ARGS", was[1], is_now[1]), ("RETURN", was[2], is_now[2])) if a != b)
        if rows:
            found[pathlib.PurePosixPath(file).stem] = rows
    return found, files, broken


def callers(repo, found, base=None, since=None):
    """[(module, name, file, line)] in a repo, how many files were read, how many left out. A file counts when it names the
    module too. In another repo (base given) a file that is the base's own at `since` comes over with the next sync: left out."""
    out, read, same = [], 0, 0
    for path in sorted(pathlib.Path(repo).rglob("*.py")):
        file = path.relative_to(repo).as_posix()
        if ".git/" in file or "/samples/" in file or file.startswith("tools/samples/") or file.startswith("tools/selftests/") or file == "tools/selftest.py":
            continue
        text = path.read_text(encoding="utf-8", errors="replace")
        if base is not None and file.startswith("tools/") and any(re.search(rf"(?<!\w){re.escape(m)}(?!\w)", text) for m in found):
            code, was = git(base, "show", f"{since}:{file}")
            if code == 0 and was.replace("\r", "") == text.replace("\r", ""):
                same += 1
                continue
        read += 1
        for module, rows in found.items():
            if path.stem == module or not re.search(rf"(?<![\w]){re.escape(module)}(?!\w)", text):
                continue
            names = {name.rsplit(".", 1)[-1]: name for name in rows}
            for number, line in enumerate(text.splitlines(), 1):
                for short in set(re.findall(r"(?<=\.)\w+|(?<=[\"'])\w+(?=[\"'])|(?<=import )\w+", line)) & set(names):
                    if short not in COMMON:
                        out.append((module, names[short], file, number))
    return out, read, same


def cmd_callers(a):
    repos = repos_of(a.repo)
    found, files, broken = changed(repos["base"], a.since)
    if a.name:
        found = {m: {n: w for n, w in rows.items() if n in a.name or n.rsplit(".", 1)[-1] in a.name} for m, rows in found.items()}
        found = {m: rows for m, rows in found.items() if rows}
    total, looked, hit = 0, [], set()
    for layer, folder in repos.items():
        rows, read, same = callers(folder, found, *((repos["base"], a.since) if layer != "base" else ()))
        looked.append(f"{layer} {read}" + (f" (and {same} the same as the base's)" if same else ""))
        total += len(rows)
        own = [m for m in found if layer != "base" and (folder / "tools" / f"{m}.py").is_file()
               and (folder / "tools" / f"{m}.py").read_bytes().replace(b"\r", b"") != (repos["base"] / "tools" / f"{m}.py").read_bytes().replace(b"\r", b"")
               ] if a.own else []
        for module, name, file, line in rows:
            hit.add((module, name))
            print(f"CALLER {module}.{name} ({found[module][name]}) <- {layer}:{file}:{line}")
        for module in own:
            print(f"OWN_COPY {layer}: tools/{module}.py differs from the base's")
    count = sum(len(rows) for rows in found.values())
    for module, rows in sorted(found.items()):
        for name in sorted(rows):
            if (module, name) not in hit and not name.startswith("_") and name not in COMMON:
                print(f"NO_CALLER {module}.{name} ({rows[name]})")
    print(f"CHECKED callers: {len(files)} changed tools, {count} changed answers, {total} calls; files read: {', '.join(looked)}")
    left = [layer for layer in LAYERS if layer not in repos]
    print("NOT_CHECKED callers: " + "；".join(([f"the repos {', '.join(left)} (--repo NAME=DIR)"] if left else [])
          + ([f"files that are no Python: {', '.join(broken)}"] if broken else [])
          + ["what a tool prints or writes, names in settings and documents", f"names many things have ({', '.join(sorted(COMMON))})"]))
    return 0


def own_tests(layer, folder):
    """[(name, arguments)] of a repo's own tests."""
    if layer == "base":
        return [("tools/selftest.py --quick", ["tools/selftest.py", "--quick"])] if (folder / "tools" / "selftest.py").is_file() else []
    return [(p.relative_to(folder).as_posix(), [p.relative_to(folder).as_posix()]) for p in sorted(folder.glob("adapters/*/selftest*.py"))]


def tree_tool():
    spec = importlib.util.spec_from_file_location("dw_series_tree", HERE / "proc_tree.py")
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def cmd_tests(a):
    failed = 0
    for layer, folder in repos_of(a.repo).items():
        tests = own_tests(layer, folder)
        if not tests:
            print(f"NO_TESTS {layer}: no test of its own in {folder.as_posix()}")
            failed += 1
        for name, args in tests:
            begun = time.monotonic()
            work = tree_tool().spawn_in_job([sys.executable, "-I", "-X", "utf8", *args], cwd=str(folder), stdin=subprocess.DEVNULL,
                                            stdout=subprocess.PIPE, stderr=subprocess.STDOUT)
            try:
                out, _ = work.process.communicate(timeout=a.max)
                code = work.process.returncode
            except subprocess.TimeoutExpired:
                work.end()
                out, code = b"", None
            lines = [line for line in out.decode("utf-8", "replace").splitlines() if line.strip()]
            print(f"{'PASS' if code == 0 else 'FAIL'} {layer} {name}: "
                  + (f"longer than {a.max:.0f} s" if code is None else f"exit {code}") + f", {time.monotonic() - begun:.0f} s; "
                  + (lines[-1][:200] if lines else "no output"), flush=True)
            if code != 0:
                failed += 1
                print("\n".join("  " + line[:200] for line in lines if re.match(r"\s*(?:FAIL|ERROR|not ok)", line))[:2000])
    print(f"SERIES_TESTS: {'FAIL' if failed else 'PASS'} problems={failed}; before a release every repo still needs its full run")
    return 1 if failed else 0


def unversioned(folder):
    """(version, [files]) changed after the tag of the VERSION the repo says; files None: no such tag."""
    path = pathlib.Path(folder) / "VERSION"
    version = path.read_text(encoding="utf-8-sig").strip() if path.is_file() else ""
    if not version or git(folder, "rev-parse", "--verify", "--quiet", f"v{version}^{{commit}}")[0] != 0:
        return version, None
    return version, git(folder, "diff", "--name-only", f"v{version}", "--", *SHIPPED)[1].splitlines()


def cmd_version(a):
    bad = compared = 0
    for layer, folder in repos_of(a.repo).items():
        version, files = unversioned(folder)
        if files is None:
            print(f"NOT_CHECKED {layer} {version or '(no VERSION)'}: not tagged yet, nothing to compare with")
            continue
        compared += 1
        if files:
            bad += 1
            print(f"WARN PATCH_WITHOUT_VERSION {layer}: {len(files)} file(s) changed after v{version} ({', '.join(files[:5])}"
                  f"{' ...' if len(files) > 5 else ''}); projects that installed v{version} never hear of it: give the patch a version")
        else:
            print(f"OK {layer} {version}: as tagged")
    if not compared:
        return nothing_checked("SERIES_VERSION", "compared=0: no repo has a tag for its VERSION")
    return 1 if bad else 0


def nothing_checked(name, why, folder=None):
    """6.0.0 (KI-411): the last line and exit code 3 when nothing was looked at (_runtime.py): never a pass."""
    import importlib.util  # noqa: PLC0415
    spec = importlib.util.spec_from_file_location("dw_runtime", pathlib.Path(__file__).with_name("_runtime.py"))
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module.nothing_checked(name, why, folder)


def main():
    if hasattr(sys.stdout, "reconfigure"):
        sys.stdout.reconfigure(encoding="utf-8", errors="replace")
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    sub = ap.add_subparsers(dest="action", required=True)
    for name in ("callers", "tests", "version"):
        p = sub.add_parser(name)
        p.add_argument("--repo", action="append", help="another repo of the series, NAME=DIR (repeatable)")
        if name == "callers":
            p.add_argument("--since", required=True, help="the commit or tag the change is measured from")
            p.add_argument("--name", action="append", help="only this function or constant (repeatable)")
            p.add_argument("--own", action="store_true", help="also name the tools a variant has its own copy of")
        if name == "tests":
            p.add_argument("--max", type=float, default=900.0, help="longest run of one test file in seconds (default 900)")
    a = ap.parse_args()
    try:
        return {"callers": cmd_callers, "tests": cmd_tests, "version": cmd_version}[a.action](a)
    except FileNotFoundError as error:
        if shutil.which("git"):
            raise
        return nothing_checked(f"SERIES_{a.action.upper()}", f"there is no git on this PC ({type(error).__name__})")


if __name__ == "__main__":
    sys.exit(main())

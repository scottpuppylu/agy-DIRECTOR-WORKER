"""Before deleting: is any candidate still referenced? (2.5.0; lesson: a cleanup deleted inputs two other work lines
still needed.) Never deletes. Without --trash it only reads.

  delete_guard.py [PATH ...] [--list FILE] [--repo DIR ...] [--refs GLOB ...] [--no-basename]
  delete_guard.py ... --trash [--root DIR] [--project-trash]      4.0.0 B7 (N7): check, then move to the trash
  delete_guard.py --restore PATH [--root DIR]                      put the newest trashed copy of PATH back
  delete_guard.py --trash-list [--root DIR]                        list the project trash

4.0.0 B7 (N7): --trash moves the candidates out of the way only when every one is CLEAN (one referenced candidate:
nothing moves). The move is tools/_common.py trash(): the system recycle bin through send2trash when it is installed
(not with --project-trash), else DIR/.dw_trash/<UTC time>-<n>/<name> with a line {at, how, original, stored} in
DIR/.dw_trash/INDEX.jsonl (DIR: --root, default the current folder). Each move prints `TRASHED <path> -> <where>`,
then `TRASH: moved n`. --restore puts the newest copy back and refuses when something is at the path now
(`RESTORE: REFUSED`, exit 1); `RESTORE: NOT_FOUND` exit 1 when the trash has no copy. A candidate that is not there
moves nothing either (`TRASH: NOT_RUN`, exit 1). Copies in the system recycle bin
are restored from the system's own recycle bin. Emptying .dw_trash is a person's decision, never a tool's.

Candidates come from the arguments and from --list (one path per line; blank lines and `#` lines skipped). Each
candidate is looked for as its full text (with / and \\ both tried) and, unless --no-basename, as its file name:

  --repo DIR    tracked files of that git repository, via `git grep -F -i -I` (repeatable)
  --refs GLOB   any other file that declares inputs: RESUME_STATE*.md, plans, work orders (repeatable; ** works)

A candidate file's own content does not count as a reference to itself. Prints `REFERENCED <candidate>` with up to
5 `file:line` places (never the line's text), or `CLEAN <candidate>`, and a last line
`DELETE_GUARD: REFERENCED|CLEAN candidates=n referenced=n`.
Exit 1 when any candidate is referenced, 0 when all are clean, 2 on an input error (no candidate, a missing or
non-UTF-8 --list file, a --repo that is not a git repository, no git program, a --refs that matches no file or a
file it cannot read). 3.0.0 (G2): with nothing to search (no --repo, no --refs) the last line is
`DELETE_GUARD: NOT_RUN`, exit 2, never CLEAN.

Safe deletion order (docs/06b): list first -> this guard -> quarantine or back up with a checksum -> delete -> reconcile.
"""
import argparse
import glob
import importlib.util
import os
import pathlib
import shutil
import subprocess
import sys

SHOW = 5


def candidates_from(args, list_file):
    out = [a for a in args if a.strip()]
    if list_file:
        for line in pathlib.Path(list_file).read_text(encoding="utf-8-sig").splitlines():
            if line.strip() and not line.lstrip().startswith("#"):
                out.append(line.strip())
    return list(dict.fromkeys(out))


def terms_of(candidate, basename=True):
    text = candidate.rstrip("/\\")
    terms = {text, text.replace("\\", "/"), text.replace("/", "\\")}
    name = os.path.basename(text.replace("\\", "/"))
    if basename and name:
        terms.add(name)
    return sorted(t for t in terms if t)


def same_file(a, b):
    try:
        return os.path.samefile(a, b)
    except OSError:
        return False


def repo_hits(git, repo, terms, candidate):
    args = [git, "-C", str(repo), "grep", "-n", "-F", "-i", "-I", "--no-color"]
    for t in terms:
        args += ["-e", t]
    done = subprocess.run(args, capture_output=True, encoding="utf-8", errors="replace")
    if done.returncode not in (0, 1):
        raise RuntimeError(f"git grep in {repo}: {done.stderr.strip()[:200]}")
    hits = []
    for line in done.stdout.splitlines():
        path, _, rest = line.partition(":")
        number = rest.partition(":")[0]
        if not same_file(pathlib.Path(repo) / path, candidate):
            hits.append(f"{repo}/{path}:{number}")
    return hits


def ref_hits(files, terms, candidate):
    low = [t.lower() for t in terms]
    hits = []
    for f in files:
        if same_file(f, candidate):
            continue
        try:
            text = pathlib.Path(f).read_text(encoding="utf-8-sig", errors="replace")
        except OSError as error:  # 3.0.0 (G2): a file not read is not a file without references
            raise RuntimeError(f"--refs {f}: cannot read ({error})")
        for n, line in enumerate(text.splitlines(), 1):
            if any(t in line.lower() for t in low):
                hits.append(f"{f}:{n}")
    return hits


def dw_common():
    """tools/_common.py loaded by path: trash and restore (4.0.0 N7)."""
    spec = importlib.util.spec_from_file_location("dw_common", pathlib.Path(__file__).with_name("_common.py"))
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def trash_only(a):
    """--restore / --trash-list: no reference check; the exit code."""
    common = dw_common()
    if a.trash_list:
        entries = common.trash_entries(a.root)
        for e in entries:
            print(f"  {e.get('at')} {e.get('original')} -> {e.get('stored')}")
        print(f"TRASH: {len(entries)} entries in {pathlib.Path(a.root).resolve() / common.TRASH_DIR}")
        return 0
    try:
        entry = common.restore(a.root, original=a.restore)
    except FileExistsError as error:
        print(f"RESTORE: REFUSED {error}")
        return 1
    except FileNotFoundError as error:
        print(f"RESTORE: NOT_FOUND {error}")
        return 1
    print(f"RESTORE: DONE {entry['stored']} -> {entry['original']}")
    return 0


def main(argv=None):
    if hasattr(sys.stdout, "reconfigure"):
        sys.stdout.reconfigure(encoding="utf-8", errors="replace")
    ap = argparse.ArgumentParser(description="Report delete candidates that are still referenced; never deletes.",
                                 formatter_class=argparse.RawDescriptionHelpFormatter, epilog=__doc__)
    ap.add_argument("paths", nargs="*", help="candidate paths")
    ap.add_argument("--list", metavar="FILE", help="file with one candidate path per line")
    ap.add_argument("--repo", action="append", default=[], metavar="DIR", help="git repository to search (repeatable)")
    ap.add_argument("--refs", action="append", default=[], metavar="GLOB", help="other files to search (repeatable)")
    ap.add_argument("--no-basename", action="store_true", help="match the full path only, not the file name")
    ap.add_argument("--trash", action="store_true", help="4.0.0: when every candidate is CLEAN, move them to the trash")
    ap.add_argument("--restore", metavar="PATH", help="4.0.0: put the newest trashed copy of PATH back")
    ap.add_argument("--trash-list", action="store_true", help="4.0.0: list the project trash")
    ap.add_argument("--root", default=".", help="folder that holds .dw_trash (default: the current folder)")
    ap.add_argument("--project-trash", action="store_true", help="always .dw_trash, never the system recycle bin")
    a = ap.parse_args(argv)
    if a.restore or a.trash_list:
        return trash_only(a)
    try:
        cands = candidates_from(a.paths, a.list)
    except (OSError, UnicodeDecodeError) as error:
        print(f"FAIL input: --list: {type(error).__name__}: {error}")
        return 2
    if not cands:
        print("FAIL input: no candidate (give paths or --list FILE)")
        return 2
    git = shutil.which("git") if a.repo else None
    if a.repo and not git:
        print("FAIL input: --repo needs git on PATH")
        return 2
    for repo in a.repo:
        done = subprocess.run([git, "-C", repo, "rev-parse", "--git-dir"], capture_output=True, encoding="utf-8")
        if done.returncode != 0:
            print(f"FAIL input: --repo {repo}: not a git repository")
            return 2
    ref_files = sorted({f for g in a.refs for f in glob.glob(g, recursive=True) if os.path.isfile(f)})
    for pattern in a.refs:  # 3.0.0 (G2): a --refs that matches nothing searched nothing; CLEAN would be a guess
        if not any(os.path.isfile(f) for f in glob.glob(pattern, recursive=True)):
            print(f"FAIL input: --refs {pattern}: no file matches")
            return 2
    if not a.repo and not ref_files:
        print("DELETE_GUARD: NOT_RUN nothing searched: give --repo and/or --refs that match files")
        return 2
    referenced = 0
    for cand in cands:
        terms = terms_of(cand, not a.no_basename)
        try:
            hits = [h for repo in a.repo for h in repo_hits(git, repo, terms, cand)] + ref_hits(ref_files, terms, cand)
        except RuntimeError as error:
            print(f"FAIL input: {error}")
            return 2
        if hits:
            referenced += 1
            print(f"REFERENCED {cand} ({len(hits)} places)")
            for h in hits[:SHOW]:
                print(f"  - {h}")
        else:
            print(f"CLEAN {cand}")
    print(f"DELETE_GUARD: {'REFERENCED' if referenced else 'CLEAN'} candidates={len(cands)} referenced={referenced}")
    gone = [c for c in cands if not os.path.lexists(c)] if a.trash else []
    if a.trash and referenced:
        print("TRASH: NOT_RUN a candidate is still referenced; nothing moved")
    elif gone:  # all or nothing: a batch never stops half way on a name that is not there
        print(f"TRASH: NOT_RUN {gone[0]} is not there; nothing moved")
        return 1
    elif a.trash:
        common, moved = dw_common(), 0
        for cand in cands:
            try:
                entry = common.trash(cand, a.root, use_system=False if a.project_trash else None)
            except (OSError, ValueError) as error:
                print(f"TRASH: FAILED {cand}: {type(error).__name__}: {error} (moved {moved})")
                return 2
            moved += 1
            print(f"TRASHED {cand} -> {entry['stored'] if entry['how'] == 'dw_trash' else 'system recycle bin'}")
        print(f"TRASH: moved {moved}")
    return 1 if referenced else 0


if __name__ == "__main__":
    sys.exit(main())

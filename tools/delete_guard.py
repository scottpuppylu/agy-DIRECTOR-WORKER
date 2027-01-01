"""Before deleting: is any candidate still referenced? (2.5.0; lesson: a cleanup deleted inputs two other work lines
still needed.) Never deletes. Without --trash it only reads.

  delete_guard.py [PATH ...] [--list FILE] [--repo DIR ...] [--refs GLOB ...] [--no-basename]
  delete_guard.py ... --trash [--root DIR] [--project-trash]      4.0.0 B7 (N7): check, then move to the trash
  delete_guard.py --trash PATH ...                                 6.1.0 (KI-544): the way hook_guard gives instead of rm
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

6.1.0 (KI-544): --trash with no --repo and no --refs moves files of THIS project into its own .dw_trash and asks nobody, for they can be had
again. It moves nothing (`TRASH: ASK_FIRST`, exit 1) when one lies outside the project, is a link, is on another disk, is a record of the project,
belongs to another repository, lies in an evidence folder or is named by a work order, a report or a resume file (hook_guard.must_stay; whether
another conversation uses it is looked at by the hook, which knows whose call it is). The last line says how much the folder holds now.
KI-573, KI-574: --root names the project when it is not the one of the current folder; --made-here is for what lies outside every project: only what this
conversation made itself (the hook looks) goes to the .dw_trash of its temporary folder, else of the first folder on its disk.
6.2.0 (KI-655): --noted: the progress file (RESUME*) of the very conversation that made the thing names it, and it has read those lines (the hook looks whose both are
and prints them first). Each line is printed again and kept in INDEX.jsonl (`named_by`); --trash-list shows it, and how long the oldest has lain there.
--restore and --trash-list find the nearest .dw_trash above the current folder when --root is not given.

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

5.0.0 (KI-165): --keep FILE and --reclaim FILE compare three lists (candidates, keep, reclaim; one path per line):
a path in both lists, or inside a folder of the other list, is `KEEP_RECLAIM_OVERLAP <path>`; a candidate on the
keep list is `IN_KEEP`; with --reclaim a candidate missing from it is `NOT_IN_RECLAIM`. Any of these: exit 1 and no
record. --record (with every candidate CLEAN and the lists in order) appends {at, at_epoch, result, paths} to
DIR/.dw_delete_guard.jsonl (DIR: --root); hook_guard G10 lets a delete through to its usual question only for paths
in a record of the last 12 hours (scratch, temp and cache folders need none). 5.0.0 C2A (C1A ruling 19): a
candidate `mcp__<server>__<tool>:<ids>` (the name hook_guard G11 prints for an MCP delete) is recorded as written,
not as a path, and is looked for by the whole name and by each id.

Safe deletion order (docs/06b): list first -> this guard -> quarantine or back up with a checksum -> delete -> reconcile.
"""
import argparse
import datetime
import glob
import json
import importlib.util
import os
import pathlib
import re
import shutil
import subprocess
import sys
import time

SHOW = 5


BOUNDARY_BEFORE = re.compile(r"[\w.\-]")
BOUNDARY_AFTER = re.compile(r"[\w\-]|\.\w")


def candidates_from(args, list_file):
    out = [a for a in args if a.strip()]
    if list_file:
        for line in pathlib.Path(list_file).read_text(encoding="utf-8-sig").splitlines():
            if line.strip() and not line.lstrip().startswith("#"):
                out.append(line.strip())
    return list(dict.fromkeys(out))


MCP_TARGET = re.compile(r"mcp__[\w-]+:(.*)", re.S)  # 5.0.0 C2A (C1A ruling 19): <MCP tool>:<ids> from hook_guard G11


def terms_of(candidate, basename=True):
    mcp = MCP_TARGET.fullmatch(candidate)
    if mcp:  # an MCP delete target: look for the whole name and each id, not for a file name
        return sorted({candidate, *(v for v in mcp.group(1).split(",") if len(v) >= 3)})
    text = candidate.rstrip("/\\")
    terms = {text, text.replace("\\", "/"), text.replace("/", "\\")}
    name = os.path.basename(text.replace("\\", "/"))
    if basename and name:
        terms.add(name)
    return sorted(t for t in terms if t)


def only_basename(git, repos, ref_files, cand):
    """5.1.0 (KI-321): True when the candidate was found by its last name only (a folder called `red` is found in every
    text with `red` in it)."""
    full = terms_of(cand, False)
    return full != terms_of(cand) and not any(repo_hits(git, repo, full, cand) for repo in repos) \
        and not ref_hits(ref_files, full, cand)


def same_file(a, b):
    try:
        return os.path.samefile(a, b)
    except OSError:
        return False


def named_in(line, terms):
    """5.0.0 (KI-156): a term counts only as a whole name: notes.md is not named by release_notes.md or notes.md.bak
    (a letter, digit, _ - or . right before it, or a letter, digit, _ - or .word right after it, makes another name)."""
    for term in terms:
        start = line.find(term)
        while start >= 0:
            end = start + len(term)
            before, after = line[start - 1:start], line[end:end + 2]
            if not (before and BOUNDARY_BEFORE.match(before)) and not (after and BOUNDARY_AFTER.match(after)):
                return True
            start = line.find(term, start + 1)
    return False


BLOCK_RULES = [
    {"id": "REFERENCED", "purpose": "a file that other files still name is not deleted",
     "why_not_remind": "a deleted file that something still reads breaks that work later, out of sight",
     "negatives": [["notes.md", "see release_notes.md"], ["notes.md", "backup notes.md.bak kept"],
                   ["build/out.log", "build/out.log2 and out.logs"], ["a.txt", "data.txt is the input"]]},
    {"id": "KEEP_RECLAIM_OVERLAP", "purpose": "nothing on the keep list is reclaimed (5.0.0 KI-165)",
     "why_not_remind": "a kept file that is also on the reclaim list is deleted by the next cleanup step",
     "negatives": [[["build"], ["build2"]], [["out/a.txt"], ["out/a.txt.bak"]], [["docs/x.md"], ["tmp/x.md"]]]},
]
RECORD = ".dw_delete_guard.jsonl"


def norm_path(text, follow=False):
    """The real place of a path (6.0.0 KI-380: named through a link it is still the same file). A link itself stays the link,
    since deleting it does not delete what it leads to; follow: that too."""
    path = os.path.abspath(text.strip())
    path = os.path.realpath(path) if follow else os.path.join(os.path.realpath(os.path.dirname(path)), os.path.basename(path))
    return os.path.normcase(path).replace("\\", "/").rstrip("/")


def inside(a, b):
    """True when path a is b or lies in folder b."""
    return a == b or a.startswith(b + "/")


def overlaps(keep, reclaim):
    """5.0.0 (KI-165): the reclaim paths that are a kept path, inside one, or hold one."""
    kept = {norm_path(k, follow) for k in keep for follow in (False, True)}
    return [r for r in reclaim if any(inside(norm_path(r), k) or inside(k, norm_path(r)) for k in kept)]


def list_problems(cands, keep, reclaim):
    out = [f"KEEP_RECLAIM_OVERLAP {r}" for r in overlaps(keep or [], reclaim or [])]
    out += [f"IN_KEEP {c}" for c in cands if keep and overlaps(keep, [c])]
    if reclaim is not None:
        listed = [norm_path(r) for r in reclaim]
        out += [f"NOT_IN_RECLAIM {c}" for c in cands if not any(inside(norm_path(c), r) for r in listed)]
    return out


def write_record(root, cands):
    now = datetime.datetime.now(datetime.timezone.utc)
    entry = {"at": now.isoformat(timespec="seconds"), "at_epoch": round(now.timestamp(), 3), "result": "CLEAN",
             "paths": [c if MCP_TARGET.fullmatch(c) else os.path.realpath(c).replace("\\", "/") for c in cands]}
    path = pathlib.Path(root) / RECORD
    dw_common().add_line(path, json.dumps(entry, ensure_ascii=False))
    return path


def false_block_probe(rule_id, negative):
    """True when the check RULE_ID would stop NEGATIVE ([candidate, a line of another file])."""
    if rule_id == "REFERENCED":
        candidate, line = negative
        return named_in(line.lower(), [t.lower() for t in terms_of(candidate)])
    if rule_id == "KEEP_RECLAIM_OVERLAP":
        keep, reclaim = negative
        return bool(overlaps(keep, reclaim))
    raise KeyError(rule_id)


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
        number, _, content = rest.partition(":")
        if not named_in(content.lower(), [t.lower() for t in terms]):
            continue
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
            if named_in(line.lower(), low):
                hits.append(f"{f}:{n}")
    return hits


def dw_common():
    """tools/_common.py loaded by path: trash and restore (4.0.0 N7)."""
    spec = importlib.util.spec_from_file_location("dw_common", pathlib.Path(__file__).with_name("_common.py"))
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def trash_size(root):
    """`回收處現在 12.3 MB，3 次` of the project trash of ROOT."""
    base, size, end = pathlib.Path(root).resolve() / dw_common().TRASH_DIR, 0, time.monotonic() + LOOK_SECONDS
    more = ""
    for folder, _, files in os.walk(base):
        size += sum(os.lstat(os.path.join(folder, f)).st_size for f in files)
        if time.monotonic() > end:
            more = "以上（太多，沒數完）"
            break
    entries = dw_common().trash_entries(root)
    days = oldest(entries)
    return f"回收處現在 {size / 1e6:.1f} MB{more}，丟過 {len(entries)} 件{'' if days is None else f'，最久的放了 {days} 天'}：{base.as_posix()}（清空要使用者同意）"


LOOK_SECONDS = 3  # a report at the start of the work does not wait longer for the size


def oldest(entries, now=None):
    """The days since the oldest of ENTRIES that is still there was moved, or None."""
    at = []
    for e in entries:
        try:
            at += [datetime.datetime.fromisoformat(str(e.get("at")))] if os.path.lexists(e["stored"]) else []
        except ValueError:
            pass
    now = now or datetime.datetime.now(datetime.timezone.utc)
    return max(0, (now - min(t if t.tzinfo else t.replace(tzinfo=datetime.timezone.utc) for t in at)).days) if at else None


def trash_places(cwd):
    """KI-655: [trash_size()] of each recycle folder this project can have moved something to and that holds something: its own, those of its temporary folders."""
    spec = importlib.util.spec_from_file_location("dw_hook_guard", pathlib.Path(__file__).with_name("hook_guard.py"))
    guard = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(guard)
    roots = [guard.project_folder(cwd)[0], *guard.temp_places({"cwd": str(cwd)})[0]]
    roots = list({os.path.normcase(os.path.realpath(r)): r for r in roots if r and (pathlib.Path(r) / dw_common().TRASH_DIR).is_dir()}.values())
    return [trash_size(r) for r in roots if oldest(dw_common().trash_entries(r)) is not None]


def move_away(cands, root=None, made_here=False, noted=False):
    """--trash alone: what hook_guard.must_stay() has nothing against goes to the recycle folder of its project (ROOT: another one than of this folder), and
    with MADE_HERE what spare_place() has nothing against to the one of its temporary folder or disk; the exit code. NOTED (KI-655): lines of a progress file that
    name one do not stop it; they are printed and kept."""
    spec = importlib.util.spec_from_file_location("dw_hook_guard", pathlib.Path(__file__).with_name("hook_guard.py"))
    guard = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(guard)
    notes = [] if noted else None
    top, stays = guard.spare_place({"cwd": os.getcwd()}, cands, alone=True, notes=notes) if made_here else guard.must_stay(
        {"cwd": os.path.abspath(root or ".")}, [os.path.abspath(c) for c in cands], alone=True, notes=notes)
    if stays:
        print(f"TRASH: ASK_FIRST {stays}；什麼都沒搬，先問使用者（工作線、子代理回報總監）")
        return 1
    common = dw_common()
    for note in notes or ():
        print(f"進度檔提到它：{note}")
    for cand in cands:
        entry = common.trash(cand, top, use_system=False, **({"named_by": notes} if notes else {}))
        print(f"TRASHED {cand} -> {entry['stored']}")
        print(f"  找回：python -I -X utf8 \"{pathlib.Path(__file__).as_posix()}\" --restore {common.shell_words([entry['original']])}"
              + (f" --root {common.shell_words([str(top)])}" if root or made_here else ""))
    print(f"TRASH: moved {len(cands)}。{trash_size(top)}")
    return 0


def trash_only(a):
    """--restore / --trash-list: no reference check; the exit code."""
    common = dw_common()
    if a.trash_list:
        entries = common.trash_entries(a.root)
        print(trash_size(a.root)) if entries else None
        for e in entries:
            print(f"  {e.get('at')} {e.get('original')} -> {e.get('stored')}")
            print("".join(f"    進度檔提到它：{note}\n" for note in e.get("named_by") or ()), end="")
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
    ap.add_argument("--root", help="folder that holds .dw_trash (default: the current folder)")
    ap.add_argument("--made-here", action="store_true", help="6.1.0: with --trash: outside every project, made by this conversation (hook_guard looks whether it was)")
    ap.add_argument("--noted", action="store_true", help="6.2.0: with --trash: its own progress file names it, and those lines were read (hook_guard looks whose it is)")
    ap.add_argument("--project-trash", action="store_true", help="always .dw_trash, never the system recycle bin")
    ap.add_argument("--keep", metavar="FILE", help="5.0.0: keep list; nothing on it may be a candidate or reclaimed")
    ap.add_argument("--reclaim", metavar="FILE", help="5.0.0: reclaim list; every candidate must be on it")
    ap.add_argument("--record", action="store_true", help="5.0.0: on CLEAN, write the pass record hook_guard G10 reads")
    ap.add_argument("--words64", metavar="TEXT", help="6.0.0: the paths as hook_guard.py prints them when no quoting keeps them whole")
    a = ap.parse_args(argv)
    try:
        a.paths += dw_common().unpacked(a.words64) if a.words64 else []
    except ValueError as error:
        print(f"FAIL input: --words64: {type(error).__name__}: {error}")
        return 2
    given_root = a.root
    if a.root is None:
        here, seen = pathlib.Path(os.path.realpath(os.getcwd())), pathlib.Path.cwd()  # KI-598: from a link to a folder of the project, that project's trash
        a.root = next((str(p) for p in (here, *here.parents, seen, *seen.parents) if (p / dw_common().TRASH_DIR).is_dir()), ".") if a.restore or a.trash_list else "."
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
    try:
        keep = candidates_from([], a.keep) if a.keep else None
        reclaim = candidates_from([], a.reclaim) if a.reclaim else None
    except (OSError, UnicodeDecodeError) as error:
        print(f"FAIL input: --keep/--reclaim: {type(error).__name__}: {error}")
        return 2
    lists = list_problems(cands, keep, reclaim)
    if a.trash and not (a.repo or a.refs or a.keep or a.reclaim or a.record):
        return move_away(cands, given_root, a.made_here, a.noted)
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
            if not a.no_basename and only_basename(git, a.repo, ref_files, cand):  # 5.1.0 (KI-321)
                print("  note: only the last name was found, not this path. If the lines above mean something else, "
                      "run again with --no-basename")
        else:
            print(f"CLEAN {cand}")
    for line in lists:
        print(line)
    print(f"DELETE_GUARD: {'REFERENCED' if referenced else 'LISTS' if lists else 'CLEAN'} candidates={len(cands)} "
          f"referenced={referenced}" + (f" list_problems={len(lists)}" if lists else ""))
    if lists:
        if a.record:
            print("RECORD: NOT_WRITTEN the keep / reclaim lists are not in order")
        return 1
    if a.record and not referenced:
        print(f"RECORD: {write_record(a.root, cands)}")
    elif a.record:
        print("RECORD: NOT_WRITTEN a candidate is still referenced")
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

"""One git worktree per worker, and the checks around it (DIRECTOR-WORK 3.0.0, items D3 and G6 of the series plan).

  python -I -X utf8 tools/worktree.py open REPO --order WO [--branch B] [--base REF] [--root DIR] [--brief BRIEF.md]
  python -I -X utf8 tools/worktree.py status DIR
  python -I -X utf8 tools/worktree.py cwd WS
  python -I -X utf8 tools/worktree.py temp WORK_DIR
  python -I -X utf8 tools/worktree.py same A B
  python -I -X utf8 tools/worktree.py merged REPO [--into REF]          (4.0.0 B7, L-400-20)
  python -I -X utf8 tools/worktree.py try REPO [BRANCH ...] [--into REF]     do these branches go together? (6.0.0, KI-401; dw.py done runs it)
  python -I -X utf8 tools/worktree.py unlisted REPO --register DECISION_REGISTER.md [--trunk B] [--config CFG]  (G-19)

open    `git worktree add -b <branch> <root>/<WO> <base>`: one worktree per worker, so two workers never write the
        same folder. root defaults to <REPO>/../<repo name>-wt, beside the project (5.0.0 KI-094: was <REPO>/../wt,
        which two projects in one folder shared; a <REPO>/../wt that already holds a worktree of this repo stays the
        default), and a relative --root is read from the project folder; a worktree inside the project folder is
        refused (the director's DIRECTOR/ folder lives there). An existing folder is refused and nothing is removed.
        The branch defaults to wt/<wo>; use the order's NEW_BRANCH and BASE_REF when it names them.
        R6 (review P1-3): open runs tools/spec_gate.py check first on --brief (default <REPO>/DIRECTOR/BRIEF.md, an
        old outside DIRECTOR/ names its brief); unless it passes, nothing is made and open exits 1. No hook needed,
        so beginner mode is gated too.
status  `WORKTREE: 隔離 worktree <root>` for a linked worktree, `WORKTREE: 共用 checkout（主 checkout） <root>` for a
        main checkout: the WORKTREE line of a report, so a worker never writes it by hand. Read from the git folders
        (a linked worktree's .git file names a git folder with a commondir file), so it also works where git is
        missing; a submodule is not taken for a worktree.
cwd     the first step of a run: `CWD: OK` when the current folder is WS, else BLOCKED (exit 1). Both sides go
        through realpath and normcase (case-insensitive on Windows); a subfolder is BLOCKED too. Writes nothing.
temp    makes <WORK_DIR>/tmp and prints the PowerShell and bash lines that point TEMP / TMP / TMPDIR at it, so
        scripts and temp output stay where the director can rerun them.
same    `SAME_REPO: YES` (exit 0) when A and B are checkouts of one repository: a worktree and its main checkout
        share the git common dir, two clones do not (G6: what a Stop event uses to tie a worktree to its project).
merged  4.0.0 B7 (N7, L-400-20): lists the linked worktrees whose commit is already in REF (default: the HEAD of the
        main checkout), so the dispatcher who opened them removes them: `MERGED_NOT_REMOVED <path> branch=<b>`, and
        `PRUNABLE <path>` for a worktree whose folder is gone. B9b: a worktree that never made a commit of its own
        (its HEAD reflog shows it is still at the commit it was opened at, or it only moved by checkout / reset /
        fast-forward) is not merged: `NOT_MERGED_NO_COMMITS <path>`, not counted. A merged worktree with files not
        committed is `DIRTY_MERGED <path> ... uncommitted: <files>` with no removal hint. Last line `WORKTREES: CLEAN`
        (exit 0) or `WORKTREES: LEFT n` (exit 1). Reads only: it never removes a worktree, a branch or a folder.
try     6.0.0 (KI-401): merges the branches (default: those the linked worktrees are on and that REF does not have yet) into REF one after the
        other, and says where they collide before anybody merges: `~ WARN MERGE_CONFLICT <branch> with <REF or branch>: <files>`; that branch is
        left out and the rest goes on. Last line `MERGE_TRY: OK|CONFLICT|NOT_CHECKED`. OK is about text only: whether the parts work together
        nobody has tested. Files not committed are named, not looked at. No branch, no worktree and no file changes: what git
        writes for the trial goes into a folder of its own that is gone afterwards. Needs git 2.38.
unlisted  4.0.0 G-19: half-done work is a TODO too. Lists the local branches not merged into the trunk
        (`git branch --no-merged <trunk>`) and the linked worktrees (`git worktree list`, the main checkout left out)
        whose name the register's text never mentions: `~ WARN UNMERGED_NOT_IN_TODO ...`, one line each (a worktree is
        named by its branch or its folder name). The trunk: --trunk, else "trunk" in --config (default
        director_work.json beside the register or one folder up), else the branch the main checkout is on; none, or
        not a branch: `~ WARN UNMERGED_UNKNOWN` and nothing compared. Not a git checkout (or no git program): the one
        line `UNLISTED: SKIP`. Last line `UNLISTED: CLEAN` or `UNLISTED: WARN n`; exit 0 either way (a reminder, never
        a block), 2 when the register cannot be read. Run it when the plan changes and at the weekly review
        (docs/04); gate_check.py --final prints the same notes. Reads only: git is never changed.

Exit 0 done / OK, 1 refused or BLOCKED or not the same repo, 2 cannot run (bad order id, not a checkout).
From the DeepSeek port's dsh_session.py (worker worktree, cwd check, TEMP lines); the git folder reading is
_common.find_repo / same_repo, one copy for every tool. Platforms that open worktrees themselves (Claude Code, Codex)
call open, or skip it and still use status and cwd. Standard library only.
"""
import argparse
import importlib.util
import json
import os
import pathlib
import re
import shutil
import subprocess
import sys
import tempfile

_spec = importlib.util.spec_from_file_location("dw_common", pathlib.Path(__file__).with_name("_common.py"))
common = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(common)

ORDER_ID = re.compile(r"[A-Za-z0-9][A-Za-z0-9._-]*")
TEMP_NAMES = ("TEMP", "TMP", "TMPDIR")


def _git(cwd, *args):
    proc = subprocess.run(["git", "-C", str(cwd), *args], capture_output=True, encoding="utf-8", errors="replace")
    return proc.returncode, (proc.stdout or proc.stderr).strip()


def _key(path):
    return os.path.normcase(os.path.realpath(str(path)))


def inside(path, folder):
    """True when path is folder or sits below it (realpath, case-insensitive on Windows)."""
    p, f = _key(path), _key(folder).rstrip("\\/")
    return p == f or p.startswith(f + os.sep)


worktree_line = common.worktree_line  # 5.0.0 (KI-099): the one copy, shared with scope_check.py


def default_root(project):
    """5.0.0 (KI-094, review phase 1 P2-9): <REPO>/../<repo name>-wt, so two projects beside each other that both have a
    WO-001 do not share <REPO>/../wt. Migration: when <REPO>/../wt already holds a worktree of this repo, that folder
    stays the default (the worktrees and notes already made there keep working)."""
    old = project.parent / "wt"
    mine = common.find_repo(project)
    if old.is_dir() and mine is not None:
        for child in old.iterdir():
            theirs = common.find_repo(child) if child.is_dir() else None
            if theirs is not None and theirs.linked and _key(theirs.common_dir) == _key(mine.common_dir):
                return old
    return project.parent / f"{project.name}-wt"


def move_lines(project):
    """5.0.0 C1B 1: when the old <REPO>/../wt is still the default, one ready-to-run `git worktree move` line per
    worktree of this repo there. The new <repo name>-wt folder is made (empty) so each line runs as it stands; once
    the old folder holds none of this repo's worktrees the new folder is the default. Nothing is moved here."""
    old, new = project.parent / "wt", project.parent / f"{project.name}-wt"
    if default_root(project) != old:
        return []
    mine = common.find_repo(project)
    lines = []
    for child in sorted(old.iterdir()):
        theirs = common.find_repo(child) if child.is_dir() else None
        if theirs is not None and theirs.linked and _key(theirs.common_dir) == _key(mine.common_dir):
            lines.append(f'MOVE: git -C "{project.as_posix()}" worktree move "{child.as_posix()}" "{new.as_posix()}"')
    if lines:
        new.mkdir(exist_ok=True)
        lines.insert(0, f"WORKTREE_ROOT: old {old.as_posix()} is still the default; to use {new.as_posix()} "
                        "run these lines (optional, the old folder keeps working):")
    return lines


def spec_gate_lines(brief):
    """(passed, lines) of tools/spec_gate.py check for brief (R6: no worktree before the spec passes)."""
    spec = importlib.util.spec_from_file_location("dw_spec_gate", pathlib.Path(__file__).with_name("spec_gate.py"))
    gate = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(gate)
    lines = []
    return gate.run(brief, out=lines.append) == 0, lines


def open_worktree(repo_path, order_id, branch=None, base="HEAD", root=None, brief=None):
    """(exit, text): one git worktree for one worker, only after the spec gate passes."""
    if not ORDER_ID.fullmatch(order_id or ""):
        return 2, f"WORKER_WORKTREE: FAIL order id {order_id!r}: letters, digits, . _ - only"
    repo = common.find_repo(repo_path)
    if repo is None:
        return 2, f"WORKER_WORKTREE: FAIL {repo_path} is not a git checkout"
    project = pathlib.Path(repo.root).resolve()
    passed, gate = spec_gate_lines(pathlib.Path(brief) if brief else project / "DIRECTOR" / "BRIEF.md")
    if not passed:
        return 1, "\n".join(gate + ["WORKER_WORKTREE: FAIL SPEC_GATE: no worker worktree until the spec passes; "
                                    "nothing made"])
    # 5.0.0 (KI-094): a relative --root is read from the project folder, not from wherever the command ran
    target = ((project / root) if root else default_root(project)).resolve() / order_id
    branch = branch or f"wt/{order_id.lower()}"
    if inside(target, repo.root):
        return 1, (f"WORKER_WORKTREE: FAIL {target} is inside the project folder {project}; open worker worktrees "
                   "beside it (default <REPO>/../<repo name>-wt)")
    if target.exists():
        return 1, f"WORKER_WORKTREE: FAIL {target} exists; one worktree per worker, nothing removed"
    code, out = _git(project, "worktree", "add", "-q", "-b", branch, str(target), base)
    if code != 0:
        return 1, f"WORKER_WORKTREE: FAIL git worktree add: {out}"
    line = worktree_line(target) or f"WORKTREE: NOT_A_CHECKOUT {target}"
    text = f"{gate[-1]}\nWORKER_WORKTREE: {target} branch={branch} base={base}\n{line}"
    if not root:
        text = "\n".join([text] + move_lines(project))
    return (0 if "隔離 worktree" in line else 1), text


def cwd_check(expected, actual=None):
    """(exit, lines): is the current folder the workspace the prompt or the config names? Reads only."""
    actual = os.getcwd() if actual is None else actual
    real_actual, real_expected = os.path.realpath(actual), os.path.realpath(expected)
    if _key(real_actual) == _key(real_expected):
        return 0, [f"CWD: OK {real_actual}"]
    where = "a subfolder of the workspace" if inside(real_actual, real_expected) else "not the workspace"
    return 1, [f"BLOCKED: cwd {real_actual} != {real_expected}",
               f"NEXT: {where}; stop, write nothing, and start again in {real_expected}"]


def temp_lines(work_dir):
    """Make <work_dir>/tmp; the lines that point TEMP / TMP / TMPDIR at it."""
    folder = pathlib.Path(work_dir).expanduser().resolve() / "tmp"
    folder.mkdir(parents=True, exist_ok=True)
    value = str(folder)
    quoted = value.replace("'", "''")
    posix = folder.as_posix().replace("'", "'\\''")
    return [f"TEMP_ENV: {value}",
            "POWERSHELL: " + "; ".join(f"$env:{name}='{quoted}'" for name in TEMP_NAMES),
            "BASH: export " + " ".join(f"{name}='{posix}'" for name in TEMP_NAMES)]


def worktree_entries(repo_root):
    """The `git worktree list --porcelain` entries: dicts with worktree, HEAD, branch, prunable, bare."""
    code, out = _git(repo_root, "worktree", "list", "--porcelain")
    if code != 0:
        raise RuntimeError(out)
    entries, item = [], {}
    for line in out.splitlines() + [""]:
        if not line.strip():
            if item:
                entries.append(item)
            item = {}
            continue
        key, _, value = line.partition(" ")
        item[key] = value or True
    return entries


def merged_left(repo_path, into=None):
    """(exit, lines): linked worktrees already merged into `into` (default the main checkout's HEAD); reads only."""
    repo = common.find_repo(repo_path)
    if repo is None:
        return 2, [f"WORKTREES: FAIL {repo_path} is not a git checkout"]
    try:
        entries = worktree_entries(repo.root)
    except RuntimeError as error:
        return 2, [f"WORKTREES: FAIL git worktree list: {error}"]
    main_root = entries[0]["worktree"] if entries else str(repo.root)
    target = into or "HEAD"
    code, tip = _git(main_root, "rev-parse", "--verify", f"{target}^{{commit}}")
    if code != 0:
        return 2, [f"WORKTREES: FAIL {target} is not a commit: {tip}"]
    lines, infos = [], []
    for item in entries[1:]:
        path = item.get("worktree")
        if item.get("bare"):
            continue
        branch = str(item.get("branch", "(detached)")).replace("refs/heads/", "")
        if item.get("prunable"):
            lines.append(f"PRUNABLE {path} branch={branch} (its folder is gone; the dispatcher runs git worktree prune)")
            continue
        head = item.get("HEAD")
        if not head:
            continue
        code, said = _git(main_root, "merge-base", "--is-ancestor", head, tip)
        if code not in (0, 1):  # 4.0.0 B9e: 1 is "not merged"; any other exit code is a git that failed
            lines.append(f"GIT_ERROR {path} branch={branch} (git merge-base failed, exit {code}: "
                         f"{' '.join(said.split())[-300:] or 'no output'}; not judged, leave it and run again)")
            continue
        if code:
            continue
        dirty = uncommitted(path)
        listed = f" uncommitted: {', '.join(dirty[:10])}{' ...' if len(dirty) > 10 else ''}" if dirty else ""
        try:
            own = own_commits(path, head)
        except RuntimeError as error:  # 4.0.0 B9e: was None, read as "has its own commits": MERGED_NOT_REMOVED
            lines.append(f"GIT_ERROR {path} branch={branch} ({error}; not judged, leave it and run again){listed}")
            continue
        if own is False:
            infos.append(f"NOT_MERGED_NO_COMMITS {path} branch={branch} (no commit of its own yet: still in use, "
                         f"not merged; leave it){listed}")
        elif dirty:
            lines.append(f"DIRTY_MERGED {path} branch={branch} (in {target}, but {len(dirty)} file(s) are not "
                         f"committed; do not remove it, ask whoever works there){listed}")
        else:
            lines.append(f"MERGED_NOT_REMOVED {path} branch={branch} (in {target}; the dispatcher removes it)")
    return (1 if lines else 0), infos + lines + [f"WORKTREES: {'LEFT ' + str(len(lines)) if lines else 'CLEAN'}"]


def try_merge(repo_path, branches=(), into=None, most=20):
    """(exit, lines) of `try`."""
    repo = common.find_repo(repo_path)
    try:
        entries = worktree_entries(repo.root) if repo else []
    except (OSError, RuntimeError):
        entries = []
    if not entries:
        return 3, [f"MERGE_TRY: NOT_CHECKED {repo_path} is not a git checkout, or git gave no answer"]
    main, trunk, lines, left = entries[0]["worktree"], into or "HEAD", [], []
    folders = {str(e.get("branch", "")).replace("refs/heads/", ""): e["worktree"] for e in entries[1:] if e.get("branch") and not e.get("prunable")}
    with tempfile.TemporaryDirectory(prefix="dw_try_") as tmp:
        code, objects = _git(main, "rev-parse", "--path-format=absolute", "--git-path", "objects")
        old = os.environ.get("GIT_ALTERNATE_OBJECT_DIRECTORIES")
        env = dict(os.environ, GIT_OBJECT_DIRECTORY=tmp, GIT_ALTERNATE_OBJECT_DIRECTORIES=os.pathsep.join([objects] + ([old] if old else [])),
                   **{f"GIT_{who}_{what}": "dw-try" for who in ("AUTHOR", "COMMITTER") for what in ("NAME", "EMAIL")})

        def git(*args):
            done = subprocess.run(["git", "-C", main, "-c", "core.quotepath=off", *args], capture_output=True, encoding="utf-8", errors="replace", env=env)
            return done.returncode, done.stdout.strip(), done.stderr.strip()

        def merged(one, other):
            """(tree or None, files that collide); a git that cannot do it raises."""
            code, out, error = git("merge-tree", "--write-tree", "--name-only", "--no-messages", one, other)
            rows = out.splitlines()
            if code not in (0, 1) or not rows:
                raise RuntimeError((error or f"exit {code}").splitlines()[0][:200])
            return (rows[0], []) if code == 0 else (None, sorted(set(rows[1:])))
        code, tip, _ = git("rev-parse", "--verify", f"{trunk}^{{commit}}")
        if code:
            return 3, [f"MERGE_TRY: NOT_CHECKED {trunk} is not a commit"]
        start, wanted = tip, list(dict.fromkeys(branches))
        if not wanted:
            wanted = sorted(b for b in folders if git("merge-base", "--is-ancestor", b, tip)[0] == 1)
        wanted, left = wanted[:most], [f"{b}（一次最多 {most} 條）" for b in wanted[most:]]
        went, stuck = [], []
        for branch in wanted:
            if git("rev-parse", "--verify", f"{branch}^{{commit}}")[0]:
                left.append(f"{branch}（沒有這條分支）")
                continue
            try:
                tree, files = merged(tip, branch)
                if tree is None:
                    who = [trunk] if merged(start, branch)[1] else [b for b in went if merged(b, branch)[1]] or ["、".join([trunk, *went])]
                    stuck.append(branch)
                    lines.append(f"~ WARN MERGE_CONFLICT {branch} with {'、'.join(who)}: {'、'.join(files[:8])}" + (f" 等 {len(files)} 個檔" if len(files) > 8 else ""))
                    continue
                code, made, error = git("commit-tree", tree, "-p", tip, "-p", branch, "-m", "try")
                if code:
                    raise RuntimeError(error[:200])
            except RuntimeError as error:
                left.append(f"{branch}（{error}）")
                continue
            tip = made
            went.append(branch)
    for branch in went + stuck:
        dirty = uncommitted(folders[branch]) if branch in folders else []
        left += [f"{branch} 有 {len(dirty)} 個檔還沒存檔"] if dirty else []
    lines += [f"NOT_LOOKED_AT {'；'.join(left)}"] if left else []
    if not went and not stuck:
        return 3, lines + [f"MERGE_TRY: NOT_CHECKED 沒有還沒合併的分支可試（{trunk}）"]
    return (1 if stuck else 0), lines + [f"MERGE_TRY: {'CONFLICT' if stuck else 'OK'} into={trunk} fits={len(went)}（{'、'.join(went) or '無'}）conflicts={len(stuck)}；"
                                         "只看文字有沒有撞在一起，合起來能不能用還沒測"]


def uncommitted(path):
    """The files `git status --porcelain` lists in a worktree (changed, staged or untracked), [] when clean."""
    code, out = _git(path, "status", "--porcelain", "--untracked-files=all")
    if code != 0:
        return [f"(git status failed: {out})"]
    return [line[3:].strip() for line in out.splitlines() if line.strip()]


OWN_COMMIT = re.compile(r"^(commit|cherry-pick|revert|rebase|am\b|merge\b(?!.*fast-forward))", re.I)


def own_commits(path, head):
    """B9b (review P2-10): did this worktree make a commit of its own? Read from its HEAD reflog. False when HEAD is
    still the commit the worktree was opened at, or it only moved by checkout / reset / fast-forward (a branch just
    opened from the trunk is an ancestor of the trunk, but it is not "merged"); None when there is no reflog."""
    code, out = _git(path, "reflog", "show", "--format=%H %gs", "HEAD")
    if code != 0:  # 4.0.0 B9e: a reflog git could not read is not "no reflog"
        raise RuntimeError(f"git reflog failed, exit {code}: {' '.join(out.split())[-300:] or 'no output'}")
    entries = [line.split(" ", 1) + [""] for line in out.splitlines() if line.strip()]
    if not entries:
        return None
    if entries[-1][0] == head:
        return False
    return any(OWN_COMMIT.match(subject.strip()) for _, subject, *_ in entries)


def trunk_from(config_path):
    """The "trunk" of a director_work.json, or None (no file, not JSON, not set)."""
    try:
        value = json.loads(pathlib.Path(config_path).read_text(encoding="utf-8-sig")).get("trunk")
    except (OSError, ValueError, AttributeError):
        return None
    return value.strip() if isinstance(value, str) and value.strip() else None


def unlisted_notes(repo_path, register_text, trunk=None, register_name="DECISION_REGISTER.md"):
    """4.0.0 G-19: WARN notes for unmerged local branches and linked worktrees the register never names (reads only).
    None when repo_path is not in a git checkout or git is missing: the caller skips quietly."""
    repo = common.find_repo(repo_path)
    if repo is None or shutil.which("git") is None:
        return None
    try:
        entries = worktree_entries(repo.root)
    except (RuntimeError, OSError):
        return None
    main_root = entries[0]["worktree"] if entries else str(repo.root)
    if not trunk:
        code, out = _git(main_root, "symbolic-ref", "--quiet", "--short", "HEAD")
        trunk = out if code == 0 and out else None
    if not trunk or _git(main_root, "rev-parse", "--verify", "--quiet", f"{trunk}^{{commit}}")[0] != 0:
        return [f"WARN UNMERGED_UNKNOWN: no trunk branch ({trunk or 'the main checkout is not on a branch'}); set "
                "\"trunk\" in director_work.json; unmerged branches were not compared with " + register_name]
    code, out = _git(main_root, "branch", "--no-merged", trunk, "--format=%(refname:short)")
    if code != 0:
        return [f"WARN UNMERGED_UNKNOWN: git branch --no-merged {trunk} failed: {out}"]
    unmerged = [line.strip() for line in out.splitlines() if line.strip()]

    def named(*names):
        return any(re.search(r"(?<![A-Za-z0-9._/-])" + re.escape(n) + r"(?![A-Za-z0-9_/-])", register_text)
                   for n in names if n)
    linked = {}
    for item in entries[1:]:
        if not item.get("bare"):
            linked[str(item.get("worktree"))] = str(item.get("branch", "")).replace("refs/heads/", "")
    notes, ask = [], "add a TODO row: who takes it over, when it is merged or dropped (G-19)"
    for branch in unmerged:
        if not named(branch):
            where = [path for path, b in linked.items() if b == branch]
            notes.append(f"WARN UNMERGED_NOT_IN_TODO: branch {branch}" + (f" (worktree {where[0]})" if where else "")
                         + f" is not merged into {trunk} and {register_name} does not name it; {ask}")
    for path, branch in linked.items():
        if branch == trunk or branch in unmerged or named(branch, pathlib.Path(path).name):
            continue
        notes.append(f"WARN UNMERGED_NOT_IN_TODO: worktree {path} (branch {branch or 'detached'}) is not named in "
                     f"{register_name}; {ask}")
    return notes


def main(argv=None):
    sys.stdout.reconfigure(encoding="utf-8")
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    sub = ap.add_subparsers(dest="cmd", required=True)
    o = sub.add_parser("open", help="one git worktree per worker, beside the project")
    o.add_argument("repo")
    o.add_argument("--order", required=True, metavar="WO", help="the order id, the worktree folder's name")
    o.add_argument("--branch", help="the new branch (default wt/<wo>; use the order's NEW_BRANCH)")
    o.add_argument("--base", default="HEAD", help="the start commit (the order's BASE_REF)")
    o.add_argument("--root", help="the folder that holds the worktrees (default <REPO>/../<repo name>-wt; relative: from the project folder)")
    o.add_argument("--brief", help="the brief the spec gate checks (default <REPO>/DIRECTOR/BRIEF.md)")
    sub.add_parser("status", help="the WORKTREE line for a folder").add_argument("dir")
    sub.add_parser("cwd", help="BLOCKED unless the current folder is WS").add_argument("ws")
    sub.add_parser("temp", help="point TEMP / TMP / TMPDIR at <WORK_DIR>/tmp").add_argument("work_dir")
    s = sub.add_parser("same", help="are A and B checkouts of one repository (git common dir)?")
    s.add_argument("a")
    s.add_argument("b")
    m = sub.add_parser("merged", help="4.0.0: linked worktrees already merged but not removed (reads only)")
    m.add_argument("repo")
    m.add_argument("--into", help="the commit they are checked against (default: HEAD of the main checkout)")
    t = sub.add_parser("try", help="6.0.0: do the branches go together? changes nothing")
    t.add_argument("repo")
    t.add_argument("branches", nargs="*", help="in the order they would be merged (default: the unmerged ones of the linked worktrees)")
    t.add_argument("--into", help="what they go into (default: HEAD of the main checkout)")
    u = sub.add_parser("unlisted", help="4.0.0 G-19: unmerged branches and worktrees the register never names")
    u.add_argument("repo")
    u.add_argument("--register", required=True, metavar="FILE", help="the DECISION_REGISTER.md searched for the names")
    u.add_argument("--trunk", help="the trunk branch (default: \"trunk\" in --config, else the main checkout's branch)")
    u.add_argument("--config", metavar="director_work.json", help="default: beside the register, else one folder up")
    a = ap.parse_args(argv)
    if a.cmd == "unlisted":
        register = pathlib.Path(a.register)
        try:
            text = register.read_text(encoding="utf-8-sig")
        except (OSError, UnicodeDecodeError) as error:
            print(f"UNLISTED: FAIL {register} cannot be read: {error}")
            return 2
        found = [pathlib.Path(a.config)] if a.config else [register.parent / "director_work.json",
                                                            register.parent.parent / "director_work.json"]
        config = next((f for f in found if f.is_file()), None)
        notes = unlisted_notes(a.repo, text, a.trunk or (trunk_from(config) if config else None), register.name)
        if notes is None:
            print(f"UNLISTED: SKIP {a.repo} is not a git checkout (or git is missing)")
            return 0
        print("\n".join([f"~ {n}" for n in notes] + [f"UNLISTED: {'WARN ' + str(len(notes)) if notes else 'CLEAN'}"]))
        return 0
    if a.cmd == "try":
        code, lines = try_merge(a.repo, a.branches, a.into)
        print("\n".join(lines))
        return code
    if a.cmd == "merged":
        code, lines = merged_left(a.repo, a.into)
        print("\n".join(lines))
        return code
    if a.cmd == "open":
        code, text = open_worktree(a.repo, a.order, a.branch, a.base, a.root, a.brief)
        print(text)
        return code
    if a.cmd == "status":
        line = worktree_line(a.dir)
        print(line or f"WORKTREE: NOT_A_CHECKOUT {a.dir}")
        return 0 if line else 2
    if a.cmd == "cwd":
        code, lines = cwd_check(a.ws)
        print("\n".join(lines))
        return code
    if a.cmd == "temp":
        print("\n".join(temp_lines(a.work_dir)))
        return 0
    same = common.same_repo(a.a, a.b)
    print(f"SAME_REPO: {'YES' if same else 'NO'} {a.a} {a.b}")
    return 0 if same else 1


if __name__ == "__main__":
    sys.exit(main())

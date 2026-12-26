"""What a check looked at, and what it left out (6.0.0, KI-348). A library: other tools load it, nobody runs it.

A check that says "all passed" says nothing about what it never opened. A project's check passed for weeks while a whole
folder of the same kind of files was outside its list. So a check prints both sides:

  lines(name, checked, outside=(), empty_ok=False)
      `CHECKED <name>: <n> <what>, ...` and, when something is left out, `NOT_CHECKED <name>: ...`; nothing looked at at
      all gives `WARN COVERAGE_EMPTY <name>: ...` (a check that finds 0 things is a broken check, not a pass) unless
      empty_ok (a project that has only just started: fresh()).
  same_kind(files, covered, excluded=())
      the folders that hold the same kind of file as the covered ones and that nothing covers: same suffix, and beside a
      covered folder or below the same top folder (a new top folder counts only for a suffix that is not EVERYWHERE). Third-party folders (THIRD_PARTY) are never named.
  declared(repo, scope)
      the same for a project's own check, tools/local_checks/<name>.py, that says what it covers:
          SCOPE = {"covers": ["assets/anim/**/*.fbx"], "exclude": {"assets/anim/old/**": "kept for reference"}}
      -> [(level, text)]; _runtime.local_checks adds these to what the check itself says.
  repo_files(repo)     the paths of the project, with /: what git tracks plus new files it does not ignore; without git a walk
  ignored_folders(repo)     what git ignores: never listed by repo_files, so a tool names it as not looked at
  matcher(globs)       a function: does a path match one of the globs (** crosses folders)
  ignored_left(folder)     what git ignores in a checkout and nothing builds again (KI-376): it goes with the folder
  repo_note(folder)        before a folder with a .git folder in it is deleted: worktrees elsewhere, commits no remote has (KI-376)
  fresh(director)      True for a project that has not handed out any work yet

It only reads; every answer is a reminder and never stops anything. Standard library only.
"""
import os
import pathlib
import re
import subprocess
import time

THIRD_PARTY = {"node_modules", "vendor", "vendors", "third_party", "thirdparty", "third-party", "external", "site-packages",
               ".venv", "venv", "env", ".git", "__pycache__", "packages", "library", "temp", "obj", "bin", "build", "dist",
               ".dw_state"}
REBUILT = {"__pycache__", "node_modules", ".venv", "venv", ".pytest_cache", ".mypy_cache", ".ruff_cache", ".cache", ".gradle", ".tox",
           ".next", ".vs", ".idea", "library", "temp", "obj", "bin", "build", "dist", ".dw_state"}  # made again by a tool
EVERYWHERE = {".md", ".txt", ".json", ".yml", ".yaml", ".py", ".js", ".ts", ".tsx", ".cs", ".html", ".css"}  # in every folder
WALK_LIMIT = 200_000
DISPATCHED = re.compile(r"(?m)^(?:[^|`\n]*\|[ \t]*)?DISPATCH[ \t]+\S")


def git(repo, *args, timeout=60):
    """(exit code, stdout); (-1, "") when git is not there or takes too long."""
    try:
        done = subprocess.run(["git", "-C", str(repo), "-c", "core.quotepath=off", *args], capture_output=True, encoding="utf-8",
                              errors="replace", timeout=timeout)
    except (OSError, subprocess.SubprocessError):
        return -1, ""
    return done.returncode, done.stdout


def walk(folder, limit=WALK_LIMIT):
    """Paths below a folder that is no git checkout, third-party folders left out."""
    folder, out = pathlib.Path(folder), []
    for here, dirs, names in os.walk(folder):
        dirs[:] = sorted(d for d in dirs if d.lower() not in THIRD_PARTY)
        out += [(pathlib.Path(here) / name).relative_to(folder).as_posix() for name in sorted(names)]
        if len(out) >= limit:
            break
    return out[:limit]


def repo_files(repo):
    code, out = git(repo, "ls-files", "-z", "--cached", "--others", "--exclude-standard")
    if code != 0:
        return walk(repo)
    return sorted({p for p in out.split("\0") if p})


def ignored_folders(repo):
    code, out = git(repo, "ls-files", "-z", "--others", "--ignored", "--exclude-standard", "--directory")
    names = [p.rstrip("/") for p in out.split("\0") if p.endswith("/")] if code == 0 else []
    return sorted(n for n in names if n.rsplit("/", 1)[-1].lower() not in THIRD_PARTY)


def ignored_left(folder):
    """6.0.0 (KI-376): the ignored files and folders of a checkout that nothing makes again (local data, records): `git worktree
    remove` deletes them with it and does not say so. None: git gave no answer."""
    code, out = git(folder, "--no-optional-locks", "status", "--porcelain", "--ignored", "-z", timeout=30)
    if code != 0:
        return None
    names = [part[3:] for part in out.split("\0") if part.startswith("!! ")]
    return [n for n in names if not n.endswith((".pyc", ".pyo")) and not any(p.lower() in REBUILT for p in n.rstrip("/").split("/"))]


def ignored_note(folder):
    """The reminder before a worktree goes, or None when it holds nothing of the kind."""
    left = ignored_left(folder)
    if left is None:
        return f"看不到 {folder} 裡有沒有被 git 忽略的檔：先自己跑 git status --ignored，有要留的先備份"
    if not left:
        return None
    return (f"這個工作樹有 {len(left)} 項被 git 忽略的檔，會跟著刪掉，git 不會說：{'、'.join(left[:5])}{' …' if len(left) > 5 else ''}；"
            "先看要不要留，要留的先備份（git status --ignored 看全部）")


def repos_in(folder, levels=3, until=None):
    """The checkouts whose own .git folder lies in FOLDER, down to LEVELS folders below it (a linked worktree has a .git file: not one).
    UNTIL (6.0.0 KI-491): the time.monotonic() at which it stops looking; the last item is None when it did not get through."""
    found, here = [], [pathlib.Path(folder)]
    for _ in range(levels + 1):
        below = []
        for path in here:
            if until is not None and time.monotonic() > until:
                return [*found, None]
            try:
                if (path / ".git").is_dir():
                    found.append(path)
                below += [p for p in path.iterdir() if p.is_dir() and not p.is_symlink() and p.name.lower() not in THIRD_PARTY][:500]
            except OSError:
                continue
        here = below
    return found


NOTE_SECONDS = 2  # 6.0.0 (KI-475, 491): how long repo_note may look for repos and ask git in all: the call waits for it, and a hook has a time limit


def repo_note(folder, seconds=NOTE_SECONDS):
    """6.0.0 (KI-376): what is lost with the .git folders in FOLDER, before it is deleted: the worktrees elsewhere that stop working, the
    commits no remote has, stashes and changes nobody committed. None: no repo in it, or nothing of the kind. After SECONDS it says how many repos
    it looked at, and of how many: what was not looked at is not safe."""
    until = time.monotonic() + seconds
    out, repos = [], repos_in(folder, until=time.monotonic() + seconds / 2)
    if repos[-1:] == [None]:  # a whole home or drive took 9 to 24 seconds
        repos.pop()
        out.append(f"{folder} 太大，{seconds:g} 秒內沒有看完裡面有哪些 git 專案，不代表沒有東西會丟：一次點名一個子資料夾")

    def ask(repo, *args):
        left = until - time.monotonic()
        return git(repo, *args, timeout=max(left, 0.1)) if left > 0 else (-1, "")
    for n, repo in enumerate(repos):
        if time.monotonic() > until:
            out.append(f"裡面共有 {len(repos)} 個 git 專案，{seconds:g} 秒內只查了前 {n} 個；其餘 {len(repos) - n} 個沒有查，不代表沒有東西會丟"
                       f"（例如 {repo.as_posix()}）。要刪之前一次點名一個子資料夾，就查得完")
            break
        code, trees = ask(repo, "worktree", "list", "--porcelain")
        if code != 0:
            out.append(f"{repo.as_posix()} 是 git 專案，但讀不出它的工作樹和提交：先自己跑 git worktree list 和 git log --branches --not --remotes")
            continue
        root = os.path.normcase(os.path.realpath(folder))
        away = [t[9:] for t in trees.splitlines() if t.startswith("worktree ")]
        away = [t for t in away if not (os.path.normcase(os.path.realpath(t)) + os.sep).startswith(root + os.sep)]
        answers = [ask(repo, *q) for q in (("log", "--branches", "--tags", "--not", "--remotes", "--format=%h %s"), ("stash", "list"),
                                           ("--no-optional-locks", "status", "--porcelain"))]
        lost, stashed, changed = (text.splitlines() for _, text in answers)
        silent = [name for name, (ended, _) in zip(("沒推的提交", "暫存（stash）", "沒提交的修改"), answers) if ended != 0]
        said = ([f"別處有 {len(away)} 個工作夾靠這裡的 .git，刪掉就都不能用：{'、'.join(away[:5])}"] if away else []) \
            + ([f"{len(lost)} 個提交沒推上任何遠端：{'、'.join(lost[:3])}"] if lost else []) \
            + ([f"{len(stashed)} 份暫存（stash）"] if stashed else []) + ([f"{len(changed)} 個檔有沒提交的修改"] if changed else []) \
            + ([f"{'、'.join(silent)}沒有查完，先自己看一次"] if silent else [])
        if said:
            out.append(f"{repo.as_posix()} 刪掉救不回來的：" + "；".join(said))
    return "\n".join(out) or None


def matcher(globs):
    parts = []
    for glob in [globs] if isinstance(globs, str) else globs:
        glob, out, i = str(glob).replace("\\", "/").strip().lstrip("/"), "", 0
        while i < len(glob):
            if glob.startswith("**/", i):
                out, i = out + "(?:[^/]+/)*", i + 3
            elif glob.startswith("**", i):
                out, i = out + ".*", i + 2
            else:
                out, i = out + {"*": "[^/]*", "?": "[^/]"}.get(glob[i], re.escape(glob[i])), i + 1
        parts.append(out)
    found = re.compile("|".join(f"(?:{p})" for p in parts) or r"(?!)", re.I)
    return lambda path: bool(found.fullmatch(path))


def fresh(director):
    """No work handed out yet: no DISPATCH line in the log and no order file."""
    director = pathlib.Path(director)
    try:
        log = (director / "DIRECTOR_LOG.md").read_text(encoding="utf-8-sig", errors="replace")
    except OSError:
        log = ""
    return not DISPATCHED.search(log) and not any((director / "orders").glob("*.md"))


def lines(name, checked, outside=(), empty_ok=False):
    """checked: [(number, what)]; outside: [text]."""
    out = [f"CHECKED {name}: " + "、".join(f"{number} {what}" for number, what in checked)]
    if outside:
        out.append(f"NOT_CHECKED {name}: " + "；".join(outside))
    if not empty_ok and not any(number for number, _ in checked):
        out.append(f"WARN COVERAGE_EMPTY {name}: 一筆都沒有查到，當作檢查壞掉，不是通過；先看路徑、格式和設定對不對")
    return out


def same_kind(files, covered, excluded=()):
    """{folder: number of files} not covered, holding files of a covered suffix, near a covered folder."""
    covered, skip = set(covered), matcher(excluded)
    suffixes = {pathlib.PurePosixPath(p).suffix.lower() for p in covered} - {""}
    homes = {pathlib.PurePosixPath(p).parent for p in covered}
    beside = {h.parent for h in homes if len(h.parts) > 1 or (len(h.parts) == 1 and not suffixes & EVERYWHERE)}
    tops = {h.parts[0] for h in homes if h.parts}
    out = {}
    for path in files:
        pure = pathlib.PurePosixPath(path)
        if path in covered or pure.suffix.lower() not in suffixes or skip(path) \
                or any(part.lower() in THIRD_PARTY for part in pure.parts[:-1]):
            continue
        parts = pure.parent.parts
        if pure.parent in homes or (parts and (parts[0] in tops or pure.parent.parent in beside)):
            out[pure.parent.as_posix()] = out.get(pure.parent.as_posix(), 0) + 1
    return out


def declared(repo, scope, new_project=False):
    """[(level, text)] of a check that says SCOPE = {"covers": [globs], "exclude": {glob: reason}}."""
    if not isinstance(scope, dict) or not scope.get("covers"):
        return [("WARN", 'COVERAGE_UNREADABLE SCOPE 要寫成 {"covers": [樣式], "exclude": {樣式: 理由}}')]
    exclude = scope.get("exclude") or {}
    exclude = exclude if isinstance(exclude, dict) else {glob: "" for glob in exclude}
    files = repo_files(repo)
    covers = matcher(scope["covers"])
    covered = [p for p in files if covers(p) and not matcher(list(exclude))(p)]
    if not covered:
        return [] if new_project else [("WARN", "COVERAGE_EMPTY 照 SCOPE 一個檔都沒查到，當作檢查壞掉，不是通過：樣式 "
                                                + "、".join(map(str, scope["covers"])) + " 對不到任何檔")]
    rows = [("WARN", f"COVERAGE_NO_REASON 排除 {glob} 沒寫理由") for glob, why in exclude.items() if not str(why or "").strip()]
    left = same_kind(files, covered, list(exclude))
    if left:
        shown = "、".join(f"{folder}（{n} 個）" for folder, n in sorted(left.items(), key=lambda x: -x[1])[:5])
        rows.append(("WARN", f"COVERAGE_OUTSIDE 查了 {len(covered)} 個檔，但 {len(left)} 個資料夾有同類的檔不在範圍內：{shown}；"
                             "加進 covers，或寫進 exclude 並附理由"))
    return rows

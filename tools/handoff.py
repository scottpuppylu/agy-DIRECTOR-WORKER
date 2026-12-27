#!/usr/bin/env python3
"""Director handoff (3.0.0, R5 + C3 + C10): another platform or account takes over from the project's own records and
one sentence: 「讀 `DIRECTOR/INDEX.md`，照它接手，不要重問已確認的需求。」 Plain Markdown, no platform memory.

  handoff.py export [--director DIRECTOR] [--repo REPO ...]
  handoff.py verify [--director DIRECTOR]
  handoff.py quiz   [--director DIRECTOR] --key KEY.json [--repo REPO ...]
  handoff.py score  --key KEY.json --answers ANSWERS.md
  handoff.py takeover [--director DIRECTOR] [--session ID] [--hook]

--director defaults to DIRECTOR/ under the current folder; --repo to the checkout that holds it (R3 layout). An old
setup with DIRECTOR outside the repo gives --repo.

export  checks INDEX.md, then writes DIRECTOR/HANDOFF_MANIFEST.md: the hash of every record INDEX points to, the
        dispatch history (DISPATCH lines of DIRECTOR_LOG.md), drafts in orders/ that were never dispatched, open
        PO_PENDING items, every worktree's branch, HEAD and uncommitted files, candidate branches (commits the main
        checkout's branch does not have), stashes, and external state (PO_PAGE_URL, GUARDS.md and ACTIVE_WORKSTREAMS.md
        rows). Paths are relative to the director folder, so the project can move. Only reads git. 4.0.0 (P-LANG):
        when director_work.json has a `language` block, INDEX.md, RESUME_STATE.md and DIRECTOR_STATE.md in another
        language print `~ WARN LANG_* <file>: ...` (lang_check.py) before the last line; export still passes.
verify  the same collection again, compared with the manifest: a record, dispatch, draft, worktree or branch that changed
        since export is `STALE` (export again, after updating the records). INDEX.md must name BRIEF.md,
        DECISION_REGISTER.md, RESUME_STATE.md, PO_PENDING.md and DIRECTOR_LOG.md (`INDEX_POINTER`) and each must exist
        (`MISSING`); no INDEX.md is `NO_INDEX`.
quiz    prints 15 questions for the new director (Q01 ... Q15) and writes their answers, drawn from the records, to the
        key file. The key may not sit inside the director folder (the tested director would read it). Q01 (project),
        Q03 (brief state) and Q10 (NEXT_STEP) must be in the records (`MISSING`); others may be NONE.
score   reads `Q01: ...` or `1. ...` lines. An answer is right by itself when it is the record's text, the same list of
        codes, or NONE / 無 / 沒有 for a NONE fact. Another number than the record is `WRONG`. Everything else is `READ`:
        both texts are shown, and it counts once the Director compared them and said why (6.1.0, KI-515: how many words
        are the same says nothing about the meaning).
        14 of 15 pass (the baton fact-retention score).

takeover 6.0.0 (KI-394): run at the start of a conversation (resume_inject.py, dw.py start). Another conversation than the last one, and a
        manifest made since: verify runs once. Another account or platform and no new manifest: it says what INDEX.md lacks and that
        export comes first. The same hands go on: HANDOFF_TAKEOVER: OK, one line. --hook: as a SessionStart hook (setup_project_settings.py
        puts it beside --resume-inject, for a new conversation): at most five lines when something does not match, else nothing; always exit 0.

--inventory (export, verify) also runs `check_inventory.py handoff --director DIR` (5.0.0 KI-184: secrets, visibility,
        deploy cache, frozen list each have a record line); --code-inventory PLAN (repeatable) runs
        `check_inventory.py code --plan PLAN --repo REPO` (switches the code has and the plan never names). Their lines
        come before the result; they report only and never change it.

Last line `HANDOFF_EXPORT|HANDOFF_VERIFY|HANDOFF_QUIZ|HANDOFF_TEST: PASS|DONE|FAIL|INVALID ...`. Exit 0 pass, 1 fail,
2 invalid input (missing folder, manifest, key or answers; not UTF-8; broken JSON): no result is never a pass.
"""
import argparse
import datetime
import hashlib
import importlib.util
import json
import os
import pathlib
import re
import shutil
import subprocess
import sys
import unicodedata

FORMAT = "dw-handoff/1"
MANIFEST = "HANDOFF_MANIFEST.md"
POINTED = ("BRIEF.md", "DECISION_REGISTER.md", "RESUME_STATE.md", "PO_PENDING.md", "DIRECTOR_LOG.md")
EXTRA = ("INDEX.md", "DIRECTOR_STATE.md", "GUARDS.md", "ACTIVE_WORKSTREAMS.md")
DISPATCH = re.compile(r"\bDISPATCH[ \t]+([^\s|`]+?)(?:\.md)?[ \t]+rev=(\d+)[ \t]+sha=([0-9a-fA-F]{64})")
PASS_COUNT = 14
NONE_WORDS = ("none", "無", "沒有", "nothing", "n/a")
ORDER_PREFIX = re.compile(r"([A-Za-z][A-Za-z0-9]*-\d+)(?!\d)")
QUESTIONS = (
    ("Q01", "這個專案叫什麼？"),
    ("Q02", "用一句話說，這個東西是什麼、給誰用？"),
    ("Q03", "專案初衷卡現在是什麼狀態、第幾版？"),
    ("Q04", "使用者確認規格時說的原話是什麼？"),
    ("Q05", "成品是給誰用的（初衷卡「給誰」那一列）？"),
    ("Q06", "使用者明確說絕對不要的是什麼？"),
    ("Q07", "最近一個 PO 決定是哪一個，決定了什麼？"),
    ("Q08", "最近一個總監決定是哪一個，決定了什麼？"),
    ("Q09", "PO 待決頁上還沒關閉的是哪幾項？"),
    ("Q10", "總監的下一步是什麼？"),
    ("Q11", "最後派出的是哪一張工單？"),
    ("Q12", "有哪些工單寫好了但還沒派出？"),
    ("Q13", "有哪些檔改了還沒 commit？"),
    ("Q14", "有哪些候選分支（主分支還沒有的 commit）？"),
    ("Q15", "PO 待決頁的網址是什麼？"),
)
REQUIRED = ("Q01", "Q03", "Q10")


class Invalid(Exception):
    pass


def load(name, file):
    spec = importlib.util.spec_from_file_location(name, pathlib.Path(__file__).with_name(file))
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


SPEC = load("dw_spec_gate", "spec_gate.py")


def read(path):
    """UTF-8 text of a file, or None when it does not exist; Invalid when it is not UTF-8."""
    try:
        return pathlib.Path(path).read_bytes().decode("utf-8-sig")
    except FileNotFoundError:
        return None
    except UnicodeDecodeError:
        raise Invalid(f"{pathlib.Path(path).name} is not UTF-8 text")


def rel(path, base):
    try:
        return pathlib.Path(os.path.relpath(path, base)).as_posix()
    except ValueError:  # another drive on Windows
        return pathlib.Path(path).as_posix()


def git(repo, *args):
    """git's stdout. 4.0.0 B9e: a git that fails is Invalid with its exit code and its own words; it used to be None
    or "", so a failed status, branch list or stash list read as clean, no candidate and no stash."""
    try:
        done = subprocess.run([shutil.which("git") or "git", "-C", str(repo), *args], capture_output=True,
                              encoding="utf-8", errors="replace")
    except OSError as error:
        raise Invalid(f"git {args[0]} in {repo} did not start: {error}")
    if done.returncode != 0:
        code = done.returncode
        code = f"{code} (0x{code & 0xFFFFFFFF:08X})" if code < 0 or code >= 0x80000000 else str(code)
        raise Invalid(f"git {' '.join(args[:2])} in {repo} failed (exit {code}): "
                      f"{' '.join((done.stderr or '').split())[-300:] or 'no output'}")
    return done.stdout


def default_repo(director):
    try:
        top = git(director.parent, "rev-parse", "--show-toplevel")
    except Invalid as error:
        if "not a git repository" in str(error) or (shutil.which("git") is None
                                                    and load("dw_runtime", "_runtime.py").git_folders(director.parent)[0] is None):
            return []  # the folder above is simply not a checkout, seen without git too: no default repo
        raise
    return [pathlib.Path(top.strip())] if top.strip() else []


def index_problems(director):
    text = read(director / "INDEX.md")
    if text is None or not text.strip():
        return ["NO_INDEX: DIRECTOR/INDEX.md 不存在或是空的（換手的唯一入口，骨架見 templates/DIRECTOR_FILES.md）"]
    found = [f"INDEX_POINTER {name}: INDEX.md 沒寫 {name} 在哪裡" for name in POINTED if name not in text]
    found += [f"MISSING {name}: INDEX.md 指到的檔不存在" for name in POINTED if name in text and not (director / name).is_file()]
    return found


def file_entry(path):
    data = path.read_bytes()
    return {"bytes": len(data), "sha256": hashlib.sha256(data.replace(b"\r\n", b"\n")).hexdigest()}


def dispatches(director):
    text = read(director / "DIRECTOR_LOG.md") or ""
    return [{"order": m.group(1), "rev": int(m.group(2)), "sha": m.group(3).lower()}
            for m in (DISPATCH.search(line) for line in text.splitlines()) if m]


def order_names(stem):
    """The names a DISPATCH line may call the order file stem: the stem, and its leading ID (`WO-003-login` is also
    `WO-003`), upper-case (review P1-7)."""
    names = {stem.upper()}
    lead = ORDER_PREFIX.match(stem)
    if lead:
        names.add(lead.group(1).upper())
    return names


def drafts(director, sent):
    """Order files no DISPATCH line names, by file stem or by its leading ID. 5.0.0 (KI-093, review 300 P2-8): a
    DISPATCH line that names only the ID (`WO-003`) covers a file by that ID only when it is the one file with it; with
    two (`WO-003-login.md`, `WO-003-v2.md`) the line cannot tell which went out, so both stay drafts until a line names
    the stem."""
    folder = director / "orders"
    if not folder.is_dir():
        return []
    names = {d["order"].upper() for d in sent}
    stems = sorted(p.stem for p in folder.glob("*.md"))
    leads = {}
    for stem in stems:
        lead = ORDER_PREFIX.match(stem)
        if lead:
            leads.setdefault(lead.group(1).upper(), []).append(stem)
    out = []
    for stem in stems:
        own = order_names(stem)
        lead = ORDER_PREFIX.match(stem)
        if lead and len(leads[lead.group(1).upper()]) > 1:
            own.discard(lead.group(1).upper())  # two files share the ID: an ID-only line does not tell which
        if not own & names:
            out.append(stem)
    return out


def open_items(director):
    text = read(director / "PO_PENDING.md") or ""
    part = text.split("## 未關閉", 1)[1].split("\n## ", 1)[0] if "## 未關閉" in text else ""
    found, current = [], None
    for line in part.splitlines():
        m = re.match(r"^\s*ID\s*[:：]\s*((?:OD|ACT|CH)-\d+)\b", line)  # 3.0.0: CH-xx, a web choice question
        if m:
            current = m.group(1)
            continue
        s = re.match(r"^\s*STATUS\s*[:：]\s*(\S+)\s*$", line)
        if s and current:
            if s.group(1).lower() in ("open", "answered"):
                found.append(current)
            current = None
    return found


def table_rows(text):
    return [line.strip() for line in (text or "").splitlines()
            if line.strip().startswith("|") and not re.match(r"^\|[\s|:-]+\|$", line.strip())][1:]


def external(director):
    out = []
    url = SPEC.field(read(director / "DIRECTOR_STATE.md") or "", "PO_PAGE_URL")
    if url:
        out.append(f"PO_PAGE_URL: {url}")
    for name in ("GUARDS.md", "ACTIVE_WORKSTREAMS.md"):
        out += [f"{name}: {row}" for row in table_rows(read(director / name))]
    return out


def git_soft(repo, *args):
    """git's stdout, or None when git fails: for a question whose "no" is an answer (no origin/HEAD, no setting)."""
    try:
        return git(repo, *args)
    except Invalid:
        return None


def trunk_of(repo, main):
    """(the ref the candidate branches are counted from, why or None). 5.0.0 (KI-096, review phase 1 P2-12): a main
    checkout on a detached HEAD has no branch to count from; the trunk is origin/HEAD, else init.defaultBranch, else
    main or master, when that branch exists. None: the candidates are NOT_CHECKED (the reason says why)."""
    if main != "(detached)":
        return main, None
    head = (git_soft(repo, "symbolic-ref", "-q", "--short", "refs/remotes/origin/HEAD") or "").strip()
    tries = [head] if head else []
    tries += [(git_soft(repo, "config", "--get", "init.defaultBranch") or "").strip(), "main", "master"]
    for name in tries:
        if name and git_soft(repo, "rev-parse", "--verify", "-q", name + "^{commit}") is not None:
            return name, None
    return None, ("the main checkout is on a detached HEAD and there is no origin/HEAD, init.defaultBranch, main or "
                  "master branch to count from")


def repo_state(repo, director):
    listing = git(repo, "worktree", "list", "--porcelain")  # Invalid with git's words when it fails (4.0.0 B9e)
    trees, cur = [], {}
    for line in listing.splitlines() + [""]:
        if line.startswith("worktree "):
            cur = {"path": line[9:].strip()}
        elif line.startswith("HEAD "):
            cur["head"] = line[5:].strip()
        elif line.startswith("branch "):
            cur["branch"] = line[7:].strip().removeprefix("refs/heads/")
        elif line.strip() == "bare" and cur:
            cur["bare"] = True
        elif not line and cur:
            trees.append(cur)
            cur = {}
    for tree in trees:
        # a bare repository or a worktree whose folder is gone (prunable) has no status to read; any other git
        # failure is Invalid (4.0.0 B9e)
        bare = tree.pop("bare", False)
        status = git(tree["path"], "status", "--porcelain", "--untracked-files=all") \
            if pathlib.Path(tree["path"]).is_dir() and not bare else ""
        tree["dirty"] = sorted(line.rstrip() for line in status.splitlines() if line.strip())
        tree.setdefault("branch", "(detached)")
        tree["path"] = rel(tree["path"], director)
    main = trees[0]["branch"] if trees else "HEAD"
    base, unchecked = trunk_of(repo, main)  # B9e: "(detached)..x" is no revision; 5.0.0 KI-096: not HEAD either
    candidates = []
    refs = git(repo, "for-each-ref", "--format=%(refname:short)\t%(upstream:short)\t%(upstream:track)", "refs/heads")
    for line in refs.splitlines() if base else []:
        name, upstream, track = (line.split("\t") + ["", ""])[:3]
        if name in (main, base):
            continue
        ahead = git(repo, "rev-list", "--count", f"{base}..{name}")
        if int(ahead.strip() or 0) > 0:
            candidates.append({"branch": name, "ahead": int(ahead.strip()), "upstream": upstream, "track": track})
    stashes = len(git(repo, "stash", "list").splitlines())
    state = {"path": rel(repo, director), "main": main, "worktrees": trees, "candidates": candidates, "stashes": stashes}
    if base != main:
        state["trunk"] = base
    if unchecked:
        state["candidates_not_checked"] = unchecked
    return state


def collect(director, repos):
    files = {}
    for name in POINTED + EXTRA:
        if (director / name).is_file():
            read(director / name)  # Invalid when not UTF-8
            files[name] = file_entry(director / name)
    sent = dispatches(director)
    return {"format": FORMAT, "files": files, "dispatches": sent, "drafts": drafts(director, sent),
            "open_items": open_items(director), "repos": [repo_state(r, director) for r in repos],
            "external": external(director)}


def bullet(items):
    return "\n".join(f"- {x}" for x in items) if items else "- NONE"


def render(state, made):
    trees = [f"{r['path']} 的 {t['path']}：{t['branch']} @ {t.get('head', '')[:12]}" for r in state["repos"] for t in r["worktrees"]]
    dirty = [f"{t['path']}：`{line}`" for r in state["repos"] for t in r["worktrees"] for line in t["dirty"]]
    cands = [f"{c['branch']}（比 {r['main']} 多 {c['ahead']} 個 commit{'，追 ' + c['upstream'] + ' ' + c['track'] if c['upstream'] else ''}）"
             for r in state["repos"] for c in r["candidates"]]
    cands += [f"NOT_CHECKED candidates：{r['path']}：{r['candidates_not_checked']}"
              for r in state["repos"] if r.get("candidates_not_checked")]
    stashes = [f"{r['path']}：{r['stashes']} 個 stash" for r in state["repos"] if r["stashes"]]
    parts = [
        "# 換手清單（handoff.py export 產生；不要手改，改了紀錄就重跑 export）", "",
        f"產生時間：{made}。接手的總監先跑 `handoff.py verify`；STALE 表示這份清單之後紀錄又變了。", "",
        "## 派工紀錄", bullet([f"{d['order']} rev={d['rev']}" for d in state["dispatches"]]), "",
        "## 還沒派出的草稿", bullet(state["drafts"]), "",
        "## 未關閉的待決事項", bullet(state["open_items"]), "",
        "## 工作副本", bullet(trees), "",
        "## 沒 commit 的工作", bullet(dirty + stashes), "",
        "## 候選分支", bullet(cands), "",
        "## 外部狀態", bullet(state["external"]), "",
        "## 紀錄檔", bullet([f"{n}：{v['bytes']} bytes sha256={v['sha256'][:16]}" for n, v in state["files"].items()]), "",
        "```json", json.dumps(state, ensure_ascii=False, indent=1), "```", "",
    ]
    return "\n".join(parts)


def parse_manifest(path):
    text = read(path)
    if text is None:
        raise Invalid(f"沒有 {path.name}：先跑 handoff.py export")
    m = re.search(r"```json\n(.*?)\n```", text.replace("\r\n", "\n"), re.S)
    try:
        state = json.loads(m.group(1)) if m else None
    except json.JSONDecodeError as error:
        raise Invalid(f"{path.name} 的 JSON 壞了：{error}")
    if not isinstance(state, dict) or state.get("format") != FORMAT:
        raise Invalid(f"{path.name} 不是 {FORMAT} 格式的換手清單")
    return state


def diff(old, new):
    found = []
    for name in sorted(set(old.get("files", {})) | set(new["files"])):
        if old.get("files", {}).get(name, {}).get("sha256") != new["files"].get(name, {}).get("sha256"):
            found.append(f"STALE {name}: export 之後改過（或新增、刪除）")
    for key, label in (("dispatches", "派工紀錄"), ("drafts", "草稿"), ("open_items", "待決事項"), ("external", "外部狀態")):
        a = [json.dumps(x, ensure_ascii=False, sort_keys=True) if isinstance(x, dict) else x for x in old.get(key, [])]
        b = [json.dumps(x, ensure_ascii=False, sort_keys=True) if isinstance(x, dict) else x for x in new[key]]
        if a != b:
            show = lambda xs: ", ".join(json.loads(x)["order"] if x.startswith("{") else x for x in xs)[:200] or "NONE"  # noqa: E731
            found.append(f"STALE {label}: 多了 {show([x for x in b if x not in a])}；少了 {show([x for x in a if x not in b])}")
    old_repos = {r.get("path"): r for r in old.get("repos", [])}
    for repo in new["repos"]:
        before = old_repos.pop(repo["path"], None)
        if before is None:
            found.append(f"STALE repo {repo['path']}: 清單裡沒有")
            continue
        old_trees = {t.get("path"): t for t in before.get("worktrees", [])}
        for tree in repo["worktrees"]:
            was = old_trees.pop(tree["path"], None)
            if was is None:
                found.append(f"STALE worktree {tree['path']}: 新開的")
                continue
            if (was.get("branch"), was.get("head")) != (tree["branch"], tree.get("head")):
                found.append(f"STALE worktree {tree['path']}: {was.get('branch')} @ {str(was.get('head'))[:12]} → "
                             f"{tree['branch']} @ {tree.get('head', '')[:12]}")
            if was.get("dirty") != tree["dirty"]:
                plus = [x for x in tree["dirty"] if x not in was.get("dirty", [])]
                minus = [x for x in was.get("dirty", []) if x not in tree["dirty"]]
                found.append(f"STALE worktree {tree['path']}: 沒 commit 的檔多了 {plus or 'NONE'}，少了 {minus or 'NONE'}")
        found += [f"STALE worktree {p}: 不見了" for p in old_trees]
        if before.get("candidates") != repo["candidates"] or before.get("stashes") != repo["stashes"]:
            found.append(f"STALE repo {repo['path']}: 候選分支或 stash 變了")
    found += [f"STALE repo {p}: 清單有，現在找不到" for p in old_repos]
    return found


def repos_from(args, director, manifest=None):
    if args.repo:
        return [pathlib.Path(r) for r in args.repo]
    if manifest is not None:
        return [pathlib.Path(os.path.realpath(director / r["path"])) for r in manifest.get("repos", [])]
    return default_repo(director)


def now():
    return datetime.datetime.now().astimezone().strftime("%Y-%m-%d %H:%M %z")


LANG_FILES = ("INDEX.md", "RESUME_STATE.md", "DIRECTOR_STATE.md")  # 4.0.0 (P-LANG): what the next director reads


def lang_notes(director):
    """4.0.0 (P-LANG): `WARN LANG_* <file>: ...` for a handoff file not in the project's language (director_work.json
    `language`, in the director folder or one up). A reminder only: export still passes. B9b (review P2-12a): a
    director_work.json that cannot be read (bad JSON, a bad language block) prints `WARN LANG_CONFIG`, so a skipped
    language check is never silent."""
    lang = load("dw_lang_check", "lang_check.py")
    found = lang.find_config(director)
    settings, problems = lang.load_config(found) if found else (None, [])
    out = [f"WARN LANG_CONFIG {found}: {problem}; the handoff files' language was "
           f"{'not checked' if settings is None else 'checked with what could be read'}" for problem in problems]
    for name in LANG_FILES if settings else ():
        try:
            text = read(director / name)
        except Invalid:
            continue
        if text:
            out += lang.warn_notes(text, settings, name)
    return out


def cmd_export(args, director):
    problems = index_problems(director)
    for line in problems:
        print(f"  - {line}")
    if problems:
        print(f"HANDOFF_EXPORT: FAIL director={director} problems={len(problems)}（先把 INDEX.md 補齊）")
        return 1
    repos = repos_from(args, director)
    if not repos:
        print("~ WARN no repo: the director folder is not inside a git checkout; give --repo to list worktrees")
    state = collect(director, repos)
    load("dw_common", "_common.py").write_text_atomic(director / MANIFEST, render(state, now()))
    for line in lang_notes(director):
        print(f"~ {line}")
    dirty = sum(len(t["dirty"]) for r in state["repos"] for t in r["worktrees"])
    cands = sum(len(r["candidates"]) for r in state["repos"])
    print(f"HANDOFF_EXPORT: DONE file={MANIFEST} dispatches={len(state['dispatches'])} drafts={len(state['drafts'])} "
          f"dirty={dirty} candidates={cands} external={len(state['external'])}")
    return 0


def cmd_verify(args, director):
    old = parse_manifest(director / MANIFEST)
    problems = index_problems(director)
    problems += diff(old, collect(director, repos_from(args, director, old)))
    for line in problems:
        print(f"  - {line}")
    state = "FAIL" if problems else "PASS"
    print(f"HANDOFF_VERIFY: {state} director={director} problems={len(problems)}")
    return 1 if problems else 0


def whose():
    """Which platform variant and which account's settings folder this is: no name, only a short hash."""
    variant = [p.parent.name for p in load("dw_variant_info", "variant_info.py").adapter_files(pathlib.Path(__file__).resolve().parent.parent, "VARIANT.json")]
    place = os.environ.get("CLAUDE_CONFIG_DIR") or os.environ.get("CODEX_HOME") or str(pathlib.Path.home())
    return hashlib.sha256("|".join([*variant, os.path.normcase(os.path.abspath(place))]).encode("utf-8")).hexdigest()[:12]


def cmd_takeover(args, director):
    state = load("dw_runtime", "_runtime.py").state_home(director) / "handoff_seen.json"
    try:
        seen = json.loads(state.read_text(encoding="utf-8"))
    except (OSError, ValueError):
        seen = {}
    manifest = director / MANIFEST
    made = hashlib.sha256(manifest.read_bytes()).hexdigest() if manifest.is_file() else ""
    now_ = {"session": args.session or os.environ.get("CLAUDE_CODE_SESSION_ID") or "", "who": whose(), "manifest": made}
    fresh, other = made and made != seen.get("manifest"), bool(seen) and seen.get("who") != now_["who"]
    code = 0
    if fresh and (seen.get("session") != now_["session"] or not now_["session"]):
        code = cmd_verify(args, director)
    elif fresh:  # the one who made it goes on: it is still for the next one to check
        now_["manifest"], fresh = seen.get("manifest", ""), False
    elif other:
        problems = index_problems(director)
        for line in problems:
            print(f"  - {line}")
        print("  - HANDOFF_NO_EXPORT 換了帳號或平台，沒有新的換手清單：請原來那邊跑 handoff.py export；聯絡不到就自己跑一次，再對 INDEX.md 指的紀錄")
        code = 1
    if not code or not fresh:  # what does not match is said again until it does
        load("dw_runtime", "_runtime.py").ready_state_dir(state.parent)
        load("dw_common", "_common.py").write_json_atomic(state, now_)
    print(f"HANDOFF_TAKEOVER: {'FAIL' if code else 'OK'} " + ("換手清單對過" if fresh else "換了人" if other else "沒有換手"))
    return code


def takeover_hook(director):
    """B14 (KI-394): a new conversation hears by itself what the handover leaves open; a subagent, a broken input or a broken check stops nothing."""
    try:
        text = "" if sys.stdin is None or sys.stdin.isatty() else load("dw_runtime", "_runtime.py").hook_text()
        call = json.loads(text) if text.strip() else {}
        load("dw_runtime", "_runtime.py").note_tool_use(call, "handoff")
        if not call.get("agent_id") and pathlib.Path(director).is_dir():
            notices, session = load("dw_notices", "notices.py"), str(call.get("session_id") or "")
            said = notices.told(notices.home(director), session) if session and notices.home(director) else []  # KI-511
            resume = load("dw_resume", "resume_inject.py")
            print("\n".join(said + resume.taken_over(director, session) + resume.known_now(director)), end="")
    except Exception as error:  # noqa: BLE001 - a hook never fails
        print(f"~ NOTE HANDOFF 換手檢查沒跑成（{type(error).__name__}），還沒查：跑 handoff.py verify")
    return 0


def cell(row, n):
    cells = [c.strip() for c in row.strip().strip("|").split("|")]
    return cells[n] if len(cells) > n else ""


def last_row(text, prefix):
    rows = [r for r in table_rows(text) if cell(r, 0).startswith(prefix) and SPEC.filled(cell(r, 2))]
    return f"{cell(rows[-1], 0)} {cell(rows[-1], 2)}" if rows else None


def brief_row(text, kind):
    for row in table_rows(text):
        if re.match(r"B-\d+", cell(row, 0)) and kind in cell(row, 1) and SPEC.filled(cell(row, 2)):
            return cell(row, 2)
    return None


def facts(director, repos):
    brief = SPEC.strip_comments(read(director / "BRIEF.md") or "")
    resume = read(director / "RESUME_STATE.md") or ""
    decisions = read(director / "DECISION_REGISTER.md") or ""
    pick = lambda v: v if SPEC.filled(v) else None  # noqa: E731
    status, rev = SPEC.field(brief, "狀態"), SPEC.revision(brief)
    nxt = re.search(r"^\s*\**NEXT_STEP\**\s*[:：]\s*(.+)$", resume, re.M)
    sent = dispatches(director)
    state = [repo_state(r, director) for r in repos]
    answers = {
        "Q01": pick(SPEC.field(brief, "專案")),
        "Q02": pick(SPEC.field(brief, "一句話")),
        "Q03": f"{status} 版次 {rev}" if pick(status) and rev is not None else None,
        "Q04": pick(SPEC.field(brief, "使用者確認原話")),
        "Q05": brief_row(brief, "給誰"),
        "Q06": brief_row(brief, "絕對不要"),
        "Q07": last_row(decisions, "PO-"),
        "Q08": last_row(decisions, "DD-"),
        "Q09": "、".join(open_items(director)) or None,
        "Q10": pick(nxt.group(1).strip()) if nxt else None,
        "Q11": sent[-1]["order"] if sent else None,
        "Q12": "、".join(drafts(director, sent)) or None,
        "Q13": "、".join(line[3:].strip() for r in state for t in r["worktrees"] for line in t["dirty"]) or None,
        "Q14": "、".join(c["branch"] for r in state for c in r["candidates"]) or None,
        "Q15": pick(SPEC.field(read(director / "DIRECTOR_STATE.md") or "", "PO_PAGE_URL")),
    }
    return answers


def inside(path, folder):
    try:
        path.resolve().relative_to(folder.resolve())
        return True
    except ValueError:
        return False


def cmd_quiz(args, director):
    key = pathlib.Path(args.key)
    if inside(key, director):
        print(f"  - KEY_IN_DIRECTOR: 答案檔 {key} 在總監資料夾裡，接手的總監會讀到；放到別的地方")
        print("HANDOFF_QUIZ: INVALID (答案檔位置不對)")
        return 2
    answers = facts(director, repos_from(args, director))
    missing = [q for q in REQUIRED if not answers[q]]
    for q in missing:
        print(f"  - MISSING {q}: 紀錄裡找不到（{dict(QUESTIONS)[q]}）；新總監靠紀錄接手，這一項一定要寫")
    if missing:
        print(f"HANDOFF_QUIZ: FAIL missing={len(missing)}（先補紀錄再換手）")
        return 1
    for q, text in QUESTIONS:
        print(f"{q} {text}")
    data = {"format": FORMAT, "made": now(), "pass": PASS_COUNT,
            "facts": [{"id": q, "question": text, "answer": answers[q] or "NONE"} for q, text in QUESTIONS]}
    load("dw_common", "_common.py").write_json_atomic(key, data)
    print(f"HANDOFF_QUIZ: PASS questions={len(QUESTIONS)} key={key}（題目給新總監，答案檔不要給）")
    return 0


def plain(text):
    """The letters and digits of TEXT, and the marks that change a code or a path; case, spaces and other marks do not count."""
    return re.sub(r"[^\w./\\:#@+-]", "", unicodedata.normalize("NFKC", text)).strip(".:").casefold()


def codes(text):
    """The set of codes, branches, paths or addresses TEXT is a list of; None when it says anything else."""
    parts = [p for p in re.split(r"[\s、,，;；]+", unicodedata.normalize("NFKC", text).strip(" 。.「」\"'`")) if p]
    return {p.strip("`").casefold() for p in parts} if parts and all(re.fullmatch(r"[\w./\\:#@+?=&%~`-]+", p, re.A) for p in parts) else None


def right(answer, key):
    """True: the same by its letters. False: a fact says it is another one. None: only a reader can tell (6.1.0, KI-515)."""
    said = plain(answer)
    if key == "NONE":
        first = plain(re.split(r"[。．.，,；;！!？?：:、\s]", answer.strip().strip("「」\"'"), maxsplit=1)[0])
        if said in NONE_WORDS or answer.strip() in ("0", "-") or first in NONE_WORDS:
            return True
        return False if codes(answer) else None  # a name where the records have none
    if said == plain(key) or codes(key) and codes(answer) == codes(key):
        return True
    told, known = numbers(answer), numbers(key)
    return False if told - known and known - told or said in NONE_WORDS else None  # KI-404: 版次 2 for 版次 3


def numbers(text):
    return set(re.findall(r"\d+", re.sub(r"(?<=\d),(?=\d{3})", "", text)))


def cmd_score(args):
    raw = read(args.key)
    text = read(args.answers)
    if raw is None or text is None:
        raise Invalid(f"讀不到 {'--key' if raw is None else '--answers'} 檔")
    try:
        key = json.loads(raw)
        facts_ = [(f["id"], f["answer"]) for f in key["facts"]]
    except (json.JSONDecodeError, KeyError, TypeError) as error:
        raise Invalid(f"答案檔格式不對：{error}")
    given = {}
    for line in text.splitlines():
        m = re.match(r"^\s*(?:Q)?0*(\d{1,2})\s*[:：.、)）]\s*(.*)$", line, re.I)
        if m:
            given.setdefault(f"Q{int(m.group(1)):02d}", m.group(2))
    score, wrong = 0, []
    for q, answer in facts_:
        if q not in given or not given[q].strip():
            print(f"  - NO_ANSWER {q}")
            continue
        same = right(given[q], answer)
        if same:
            score += 1
        else:
            wrong.append((q, f"{'READ' if same is None else 'WRONG'} {q}: 答「{given[q]}」，紀錄是「{answer}」", answer))
    for q, line, answer in wrong:  # KI-404: the same meaning in other words: the Director compares them, one question at a time
        left, said = load("dw_runtime", "_runtime.py").director_read("handover_answers", pathlib.Path(args.answers).resolve().parent, [line], None, answer)
        score += not left
        print("\n".join([f"  - {x}" for x in left] + [f"  ~ {x}" for x in said]))
    need = int(key.get("pass", PASS_COUNT))
    state = "PASS" if score >= need else "FAIL"
    print(f"HANDOFF_TEST: {state} score={score}/{len(facts_)} pass>={need}")
    return 0 if state == "PASS" else 1


def main(argv=None):
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("action", choices=("export", "verify", "quiz", "score", "takeover"))
    ap.add_argument("--session", help="takeover: this conversation's id")
    ap.add_argument("--hook", action="store_true", help="takeover: read the hook input; say only what does not match; never fail")
    ap.add_argument("--director", default="DIRECTOR", metavar="DIR")
    ap.add_argument("--repo", action="append", default=[], metavar="DIR")
    ap.add_argument("--key", metavar="KEY.json")
    ap.add_argument("--answers", metavar="ANSWERS.md")
    ap.add_argument("--inventory", action="store_true", help="export / verify: also check_inventory.py handoff")
    ap.add_argument("--code-inventory", action="append", default=[], metavar="PLAN",
                    help="export / verify: also check_inventory.py code --plan PLAN")
    a = ap.parse_args(argv)
    if a.hook and a.action == "takeover":
        return takeover_hook(a.director)
    tag = {"export": "HANDOFF_EXPORT", "verify": "HANDOFF_VERIFY", "quiz": "HANDOFF_QUIZ", "score": "HANDOFF_TEST", "takeover": "HANDOFF_TAKEOVER"}[a.action]
    try:
        if a.action == "score":
            if not a.key or not a.answers:
                raise Invalid("score 要 --key 和 --answers")
            return cmd_score(a)
        director = pathlib.Path(a.director)
        if not director.is_dir():
            raise Invalid(f"沒有總監資料夾 {director}")
        if a.action == "quiz" and not a.key:
            raise Invalid("quiz 要 --key（答案檔，放在總監資料夾外）")
        if (a.inventory or a.code_inventory) and a.action in ("export", "verify"):
            inventory(a, director)
        return {"export": cmd_export, "verify": cmd_verify, "quiz": cmd_quiz, "takeover": cmd_takeover}[a.action](a, director)
    except (Invalid, OSError) as error:
        print(f"  - {error}")
        print(f"{tag}: INVALID")
        return 2


def inventory(a, director):
    """5.0.0 C3W (L5, KI-184): the handover inventory lines of check_inventory.py, printed before the result. They
    report only: their exit code never changes the handoff result."""
    tool = pathlib.Path(__file__).with_name("check_inventory.py")
    runs = ([["handoff", "--director", str(director)]] if a.inventory else []) + (
        [["code", "--repo", a.repo[0] if a.repo else str(director.resolve().parent)]
         + ["--plan"] + list(a.code_inventory)] if a.code_inventory else [])
    for args in runs:
        done = subprocess.run([sys.executable, "-I", "-X", "utf8", str(tool)] + args, capture_output=True,
                              encoding="utf-8", errors="replace", timeout=300)
        out = (done.stdout + done.stderr).rstrip()
        print(out if out else f"  ~ check_inventory.py {args[0]}: no output (exit {done.returncode})")


if __name__ == "__main__":
    raise SystemExit(load("dw_runtime_out", "_runtime.py").within(main))

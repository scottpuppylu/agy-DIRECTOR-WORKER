"""Do we have it already, and did the user stop it? (6.0.0, KI-340, KI-341)

Work gets done twice when nobody looks: the thing sits in a folder, on a branch nobody merged, or in a record, under a
name in another language. This looks in all of them before new work is handed out. It reminds; it never blocks.

  python -I -X utf8 tools/have_it.py find 手套 [more words ...] [--director DIRECTOR] [--repo DIR] [--max 8]
  python -I -X utf8 tools/have_it.py order ORDER.md [--director DIRECTOR]     look for what an order wants to make
  python -I -X utf8 tools/have_it.py stopped [ORDER.md ...] [--director DIRECTOR]     work the user stopped that is back

Nobody has to start it: dispatch_check.py --order runs `order` and writes the result into the order (attach);
gate_check.py --order says when it is missing; request_ledger.py looks for stopped work.

find looks in: the files git tracks and the new ones it does not ignore; files that are only on a branch not merged;
branch names; the project's records (register, lessons, requests, logs, orders, *.md of DIRECTOR). A word also finds its
synonyms: a small table is built in, "have_it": {"synonyms": {"手套": ["glove"]}} in director_work.json adds more; further
folders to search: "have_it": {"roots": ["../assets"]}. The CHECKED and NOT_CHECKED lines say what was looked at and
what was not. A project with no file and no record to look in is a broken look, said so, unless it is brand new.

An order is new work when its SCOPE or REQUIRED_CHANGES names something the project does not have yet; its words are not
read for that. Looking things up, fixing or changing what is there therefore needs no look. When the user wants a thing
made again, or there is another reason, one line is enough: `已有的東西: N/A <reason>`.

Stopped work: a register row that holds `停做：keyword` (more than one: 停做：a、b), not SUPERSEDED, and with no later
`重啟：keyword`. Compared with the title, goal, SCOPE and REQUIRED_CHANGES of an order, the open TODO rows, the 未生效
requests and NEXT_STEP. A line that removes the stopped thing, or says it is not done, does not count; neither do the
background of an order and records that only name it.

  python -I -X utf8 tools/have_it.py siblings ORDER.md     the three files most like the ones an order changes (KI-392)
  python -I -X utf8 tools/have_it.py lessons [ORDER.md ...] [--files PATH ...] [--about WORDS] [--foundation]     what was found out before (KI-420)
  python -I -X utf8 tools/have_it.py decisions FILE ...     each decision a file names, with what was said then
  python -I -X utf8 tools/have_it.py told [--director DIRECTOR]     all the user decided or corrected, whole (6.1.0, KI-511)
  python -I -X utf8 tools/dw.py have "what you want to do"     everything at once (6.1.0, KI-529): have() here

have looks in what DW itself brings (its documents, registered rules, tools and templates, of the version in use: RULES_TEXT.jsonl), in the
project's own files where ways of working are kept (practice_places), in what the user said, and with find in the rest. The words only sort. Nobody has to
start it: first_look() is asked with the user's message, before work goes out and before a rule, a tool or an order is written (rule_hints.py).
Words find only words. What is there under another name is chosen by its meaning from ways() (KI-559): one line for each tool with the need it answers ("for" in
TOOL_WHEN.json), the project's own scripts (the first line of each), the tables of commands in its documents and its lists. A conversation gets it with the user's first message;
before a new tool or table, and before work goes to somebody, one line reminds of it. `dw.py have` without words prints all of it.

lessons reads ANTI_REPEAT_INDEX.md of the DIRECTOR folder ("have_it": {"lessons": "path"} in director_work.json names another file). With files: the
entries that name one of them or its folder; else, and also, those that share a word with the work. An entry that happened twice comes
first; the entries of the foundation are always counted, --foundation shows them all. Nothing found says how many there are and what was
looked for. decisions puts the line that names a decision and the user's words side by side: whether they agree is for the reader.
told sorts by who said it, never by what a sentence is about: the rows of the table with his words, the conclusions marked 【使用者】, and in
DECISION_REGISTER.md the rows of kind 原則 and the rules DECIDED_BY him. Nobody has to run it: a conversation gets the list when it starts and
after a compaction, later only what is new (notices.told). What does not fit is counted, with the command that shows it.
A register with other columns: "have_it": {"decided": [{"file", "id", "what", "his", "who", "state", "ended"}]}, the names of its columns; his: how
the cells of `who` (without it: the ids) of his rows begin; ended: how the state of one that is over begins.

Last line HAVE_IT: FOUND|NONE|BROKEN or STOPPED_WORK: WARN|OK. Exit 0; 1 for BROKEN; 2 when it cannot run.
"""
import argparse
import collections
import contextlib
import datetime
import fnmatch
import difflib
import heapq
import importlib.util
import json
import math
import os
import pathlib
import re
import subprocess
import sys
import time

HERE = pathlib.Path(__file__).resolve().parent
HEADING = "## 專案裡已經有的（派工前自動查"
HAS_LOOK = re.compile(r"(?m)^#{1,6}[ \t]*專案裡已經有的|^[ \t]*(?:[-*][ \t]+)?(?:已有的東西|HAVE_IT)[ \t]*[:：=][ \t]*N/?A\b[ \t—–:：-]*\S")
SYNONYMS = {
    "登入": ["login", "signin", "auth"], "註冊": ["signup", "register"], "按鈕": ["button"], "圖示": ["icon"],
    "音樂": ["music", "bgm"], "音效": ["sfx", "sound"], "報表": ["report"], "匯出": ["export"], "匯入": ["import"],
    "搜尋": ["search"], "設定": ["settings", "config", "preferences"], "通知": ["notification", "notify"],
    "頭像": ["avatar"], "動畫": ["animation", "anim"], "模型": ["model", "mesh"], "字型": ["font"], "地圖": ["map"],
    "圖表": ["chart", "graph"], "付款": ["payment", "checkout"], "翻譯": ["i18n", "locale", "translation"],
    "備份": ["backup"], "排程": ["schedule", "cron"], "上傳": ["upload"], "下載": ["download"], "選單": ["menu"],
    "首頁": ["home", "landing"], "照片": ["photo"], "圖片": ["image", "picture"], "影片": ["video"], "手套": ["glove"],
    "頭盔": ["helmet"], "鞋": ["shoe"], "教學": ["tutorial"], "行事曆": ["calendar"], "發票": ["invoice"],
    "購物車": ["cart"], "留言": ["comment"], "分享": ["share"], "密碼": ["password"], "儀表板": ["dashboard"],
}
VERBS = re.compile(r"新增|製作|建立|建置|產生|生成|設計|開發|撰寫|購買|採購|下載|取得|加上|加入|修正|修復|改善|改成|調整|優化|更新|升級|重構|整理|搬移|合併|"
                   r"替換|驗證|測試|查詢|盤點|調查|研究|確認|回報|移除|刪除|拿掉|重做|支援|做|寫|買|"
                   r"\b(?:create|build|generate|make|add|buy|purchase|download|design|implement|develop|write|produce|fix|repair|change|"
                   r"update|upgrade|refactor|adjust|improve|check|review|audit|research|remove|delete|support)\b", re.I)  # no name of a thing
NOISE = re.compile(r"使用者|專案|目前|現有|我們|需要|可以|讓|把|將|給|用|的|了|和|與|及|或|在|到|是|有|要|這|那|一個|一套|一組|一份|一張|"
                   r"全部|所有|每個|哪些|什麼|新|版|第|個|並|後|前|為|從|以|不|能|會|都|再|先|請|幫|功能|頁面|畫面|檔案|工具|系統")
STOP_EN = {"the", "and", "for", "with", "from", "into", "that", "this", "new", "our", "all", "use", "can", "wo", "file", "files", "tool",
           "please", "should", "will", "page", "app", "code", "feature", "project", "user", "users", "system", "src", "test", "tests", "docs", "tools", "goal", "one"}
STOP_ROW = re.compile(r"停做[ \t]*[:：][ \t]*([^|。；;（(\n]+)")
START_ROW = re.compile(r"(?:重啟|恢復做)[ \t]*[:：][ \t]*([^|。；;（(\n]+)")
CLOSED = re.compile(r"[\s*`✅]*已?(?:取消|被取代|done\b|完成|SUPERSEDED|closed)", re.I)  # KI-404: how a cell begins; 未完成 is not closed
RECORD_LIMIT = 4_000_000
SELF = "DW 自己的規則、工具、範本（一次全查：dw.py have \"想做的事\"）"


def _load(name):
    spec = importlib.util.spec_from_file_location(f"dw_have_{name}", HERE / f"{name}.py")
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


scope = _load("check_scope")
git = scope.git


def read(path):
    try:
        return pathlib.Path(path).read_text(encoding="utf-8-sig", errors="replace")
    except OSError:
        return ""


def settings(director):
    try:
        data = json.loads(read(pathlib.Path(director) / "director_work.json") or "{}")
    except ValueError:
        return {}, {}
    data = data if isinstance(data, dict) else {}
    own = data.get("have_it")
    return (own if isinstance(own, dict) else {}), data


def flat(text):
    """Lower case, and one space for each run of - _ . and blanks, so that `Story_Mode` is `story mode`."""
    return re.sub(r"[\s_.-]+", " ", re.sub(r"(?<=[a-z0-9])(?=[A-Z])", " ", text)).lower()


def holds(text, word):
    """Does the flattened text hold the word? Latin words count from their start (glove: gloves, batglove no)."""
    word = flat(word).strip()
    if not word:
        return False
    if re.search(r"[^\x00-\x7f]", word):
        return word in text
    return bool(re.search(r"(?<![a-z0-9])" + re.escape(word), text))


# ---- what does an order want to make ----

def head(text):
    """(title, goal) of an order: the first heading and the bold line under it, without the order's number."""
    title = re.search(r"(?m)^#[ \t]+(.+)$", text)
    goal = re.search(r"(?m)^\*\*(.+?)\*\*[ \t]*$", text)
    name = re.sub(r"^\s*(?:WO|T|ORDER)[-_\w.]*\s*[—–:：-]*\s*", "", title.group(1)) if title else ""
    return name.strip(), goal.group(1).strip() if goal else ""


def new_paths(text, repo):
    """The paths of SCOPE and REQUIRED_CHANGES that the project does not have yet: a name that is not there, or a pattern
    that fits no file. That is what makes an order new work, whatever words its title uses."""
    paths = [p for p in _load("dispatch_check").scope_paths(text) if p and p.upper() != "NONE" and not p.startswith("<")]
    if not paths:
        return []
    files, out = scope.repo_files(repo), []
    for path in paths:
        plain = re.sub(r"\s*[（(].*$", "", path).strip().replace("\\", "/").lstrip("/")
        while plain.startswith("./"):
            plain = plain[2:]
        if not plain or (pathlib.Path(repo) / plain).exists() if not re.search(r"[*?\[]", plain) else False:
            continue
        fits = scope.matcher([plain, plain.rstrip("/") + "/**"] + ([] if "/" in plain else ["**/" + plain, "**/" + plain + "/**"]))
        if not any(fits(f) for f in files):
            out.append(plain)
    return out


def words(text):
    """The words worth looking for in a title: names in Latin letters, and the Chinese between the common words."""
    out = [w for w in re.findall(r"[A-Za-z][A-Za-z0-9]{2,}", re.sub(r"\b(?:WO|DD|PO|TODO|REQ)-[\w-]+", " ", text))
           if w.lower() not in STOP_EN and not VERBS.fullmatch(w)]
    chinese = NOISE.sub(" ", VERBS.sub(" ", text))
    for run in re.findall(r"[\u3400-\u9fff]{2,}", chinese):
        known = [k for k in SYNONYMS if k in run]
        out += known or ([run] if len(run) <= 6 else [run[-4:]])
    return list(dict.fromkeys(out))[:8]


# ---- the look itself ----

def concepts(asked, extra=None):
    """{word: [the word and its synonyms]}."""
    table = {**SYNONYMS, **{str(k): v if isinstance(v, list) else [v] for k, v in (extra or {}).items()}}
    out = {}
    for word in asked:
        same = [word]
        for key, values in table.items():
            group = [key] + [str(v) for v in values]
            if any(flat(word) == flat(g) for g in group) or (re.search(r"[^\x00-\x7f]", key) and key in word):
                same += group
        out[word] = list(dict.fromkeys(same))
    return out


def branch_files(repo, trunk):
    """[(path, branch)] of files added on branches that are not merged, and that the checkout does not have."""
    if not trunk:
        return []
    code, out = git(repo, "log", "--branches", "--remotes", "--not", trunk, "--source", "--diff-filter=A", "--name-only",
                    "--format=%x01%S", timeout=120)
    found, branch = {}, ""
    for line in out.splitlines() if code == 0 else []:
        if line.startswith("\x01"):
            branch = re.sub(r"^refs/(?:heads|remotes)/", "", line[1:])
        elif line.strip():
            found.setdefault(line.strip(), branch)
    return list(found.items())


def rank(items, asked, name=lambda x: x):
    """The items that hold at least one concept, the ones with most concepts first."""
    found = []
    for at, item in enumerate(items):
        text = flat(name(item))
        score = sum(any(holds(text, w) for w in same) for same in asked.values())
        if score:
            found.append((-score, at, item))
    return [item for _, _, item in sorted(found, key=lambda x: x[:2])]


def look(asked, director=None, repo=None, most=8, fresh=None, skip=()):
    """{"lines": [...], "found": n, "scope": [...], "broken": bool}. skip: record files not to search (the order itself)."""
    director = pathlib.Path(director).resolve() if director else None
    conf, _ = settings(director) if director else ({}, {})
    repo = pathlib.Path(repo) if repo else (director.parent if director else pathlib.Path.cwd())
    table = conf.get("synonyms") if isinstance(conf.get("synonyms"), dict) else {}
    want = concepts(asked, table)
    is_git = git(repo, "rev-parse", "--git-dir")[0] == 0
    whole = scope.repo_files(repo)
    outside, extra = [SELF], []
    if not is_git and len(whole) >= scope.WALK_LIMIT:  # KI-532
        outside.append(f"第 {scope.WALK_LIMIT} 個以後的檔案（到上限就停了，後面還有沒有不知道；把要查的資料夾寫進 have_it.roots，或用 --repo 指小一點）")
    files = not_ours(whole, repo)
    for root in conf.get("roots") if isinstance(conf.get("roots"), list) else []:
        place = pathlib.Path(root) if pathlib.Path(root).is_absolute() else (director or repo) / root
        if place.is_dir():
            more = scope.walk(place)
            outside += [f"{root} 第 {scope.WALK_LIMIT} 個以後的檔案（到上限就停了）"] if len(more) >= scope.WALK_LIMIT else []
            extra += [f"{root}/{p}" for p in not_ours(more, place)]
        else:
            outside.append(f"{root}（have_it.roots 寫了，但沒有這個資料夾）")
    trunk = _load("request_ledger").Repo(repo).trunk if is_git else None
    ours = f"{director.name}/" if director and director.parent.resolve() == repo.resolve() else None
    plain = [p for p in files if not (ours and p.startswith(ours) and p.endswith(".md"))] + extra
    have = set(files)
    only = [pair for pair in branch_files(repo, trunk) if pair[0] not in have]
    names = []
    if is_git:
        _, out = git(repo, "for-each-ref", "--format=%(refname:short)\t%(committerdate:short)\t%(subject)", "refs/heads", "refs/remotes")
        names = [l.split("\t") for l in out.splitlines() if l.count("\t") >= 2 and not l.split("\t")[0].endswith("/HEAD")]
    notes, kept = [], {pathlib.Path(p).resolve() for p in skip}
    records = [p for p in sorted(director.rglob("*.md")) if p.resolve() not in kept
               and not {"tools", "_trash_pending", "worktrees"} & {x.lower() for x in p.relative_to(director).parts[:-1]}] if director else []
    if director:  # neither the installed tools nor an older rule pack that was left lying (KI-532)
        old = {p.relative_to(director).as_posix() for p in records} | {p.relative_to(director).as_posix() for p in director.glob("**/_runtime.py")} \
            | {p.relative_to(director).as_posix() for p in director.glob("**/gate_check.py")}
        kept_names = set(not_ours(sorted(old), director))
        records = not_dw([p for p in records if p.relative_to(director).as_posix() in kept_names], director)
    for path in records:
        if path.stat().st_size <= RECORD_LIMIT:
            notes += [(path.relative_to(director).as_posix(), n, line.strip()) for n, line in enumerate(read(path).splitlines(), 1)
                      if line.strip()]
    if plain:  # a word that names a third of the project says nothing
        common = max(40, len(plain) // 3)
        want = {w: s for w, s in want.items() if sum(1 for p in plain if any(holds(flat(p), x) for x in s)) <= common} or want
    groups = [
        ("檔案", rank(plain, want), lambda p: p),
        ("只在未併入分支上的檔案", rank(only, want, lambda x: x[0]), lambda x: f"{x[0]}（分支 {x[1]}）"),
        ("分支", rank(names, want, lambda x: f"{x[0]} {x[2]}"), lambda x: f"{x[0]}（{x[1]}）{x[2][:60]}"),
        ("紀錄", rank(notes, want, lambda x: x[2]), lambda x: f"{x[0]}:{x[1]} {x[2][:100]}"),
    ]
    out = [f"查的字：{'；'.join('／'.join(s) for s in want.values())}"]
    for title, found, show in groups:
        if found:
            out.append(f"{title} {len(found)} 個" + (f"（列前 {most} 個）" if len(found) > most else "") + "：")
            out += [f"- `{show(x)}`".replace("\n", " ") for x in found[:most]]
    total = sum(len(found) for _, found, _ in groups)
    ignored = scope.ignored_folders(repo) if is_git else []
    if ignored:
        outside.append(f"git 忽略的資料夾 {'、'.join(ignored[:4])}{' 等 ' + str(len(ignored)) + ' 個' if len(ignored) > 4 else ''}"
                       "（要查就寫進 have_it.roots）")
    outside += [] if is_git else ["分支（這裡不是 git repo）"]
    outside += [] if not is_git or trunk else ["未併入分支（找不到主幹）"]
    outside.append("雲端、別台電腦、名字看不出內容的檔")
    new = scope.fresh(director) if fresh is None and director else bool(fresh)
    broken = not plain and not notes and not new
    counted = [(len(plain), "個檔案"), (len(only), "個未併入分支上的檔案"), (len(names), "條分支"), (len(records), "份紀錄")]
    return {"lines": out, "found": total, "broken": broken, "words": list(want), "counted": counted, "outside": outside,
            "scope": scope.lines("HAVE_IT", counted, outside, empty_ok=new)}


# ---- 6.1.0 (KI-529, KI-532): what DW itself has, and the project's own ways of working ----

TEXTS = HERE / "RULES_TEXT.jsonl"
RULE_FILES = ("CLAUDE.md", "CLAUDE.local.md", "AGENTS.md", "AGENTS.override.md", "GEMINI.md", ".claude/rules/*.md", ".agents/rules/*.md")
WATCHED = ("PLAN*.md", "DECISION_REGISTER*.md", "ANTI_REPEAT*.md", "*LESSON*.md", "*RULES*.md")
# files of the DIRECTOR folder that say how things stand, not how they are done: they grow all day
STATE_FILES = re.compile(r"(?:^|_)(?:LOG|STATE|PENDING|REQUESTS|KNOWN_ISSUES|HANDOFF|COMPLETION|STATUS|BOARD|GUARDS|BASELINE\w*)(?:_|\.|\d|$)", re.I)


def dw_rows():
    """[[where, heading, rule id, words]] of this version of DW, or [] when its text is not beside the tools."""
    rows = []
    for line in read(TEXTS).splitlines():
        with contextlib.suppress(ValueError):
            rows.append(json.loads(line)[:4])
    return rows


def version():
    try:
        return json.loads(read(HERE / "INSTALL_MANIFEST.json"))["version"]
    except (ValueError, KeyError, TypeError):
        return read(HERE.parent / "VERSION").strip()


def pairs(text):
    """The pieces a text is compared by: every two characters of Chinese or Japanese that stand together, and every other word."""
    out = {}
    for run in re.findall(r"[\u3040-\u30ff\u3400-\u9fff]+|[a-z0-9][a-z0-9_]+", text.lower()):
        for piece in [run[n:n + 2] for n in range(len(run) - 1)] if run[0] > "\u3000" else [run]:
            out[piece] = None
    return list(out)


def closest(text, rows, most=5, words=lambda r: r[3]):
    """The rows whose words share most with TEXT, the rare ones counting more: [(score, row)]. It only sorts."""
    held = [words(r).lower() for r in rows]
    weigh = []
    for piece in pairs(text)[:400]:
        found = [n for n, body in enumerate(held) if piece in body]
        if found and len(found) <= max(3, len(held) // 8):  # a word of every eighth row says nothing; 500: among a few rows a word is no less rare
            weigh.append((math.log(1 + max(len(held), 500) / len(found)), found))
    score = collections.Counter()
    for weight, found in weigh:
        for n in found:
            score[n] += weight
    best = sorted(((s / math.sqrt(40 + min(len(held[n]), 160)), -n) for n, s in score.items()), reverse=True)
    return [(s, rows[-n]) for s, n in best[:most]]


def dw_folders(paths):
    """The folders among PATHS (with /) that are a copy of DW: an installation, an older rule pack left lying. -> a function: is this path DW's?
    A file the project put among installed tools is the project's, by the list of the installation."""
    folders = []
    beside = {p for p in paths if p.endswith(("/_runtime.py", "/gate_check.py"))}
    for path in beside:
        folder = path.rpartition("/")[0]
        if path.endswith("/_runtime.py") and f"{folder}/gate_check.py" in beside:
            folders.append(folder)
    return folders


def not_ours(paths, root):
    """PATHS (relative to ROOT, with /) without those of a copy of DW."""
    out, root = list(paths), pathlib.Path(root)
    for folder in dw_folders(out):
        above = folder.rpartition("/")[0]
        pack = above and (root / above / "PURPOSE.md").is_file() and (root / above / "docs").is_dir()
        try:
            listed = {f"{folder}/{f['path']}" for f in json.loads(read(root / folder / "INSTALL_MANIFEST.json"))["files"]}
        except (ValueError, KeyError, TypeError):
            listed = None
        begin = f"{above if pack else folder}/"
        out = [p for p in out if not (p in listed if listed and not pack else p.startswith(begin))]
    return out


def memory_folders(repo, transcript=None):
    """Where Claude Code keeps what a model noted about this project: beside the conversation, and that of the main checkout; there or not yet there."""
    base = pathlib.Path(os.environ.get("CLAUDE_CONFIG_DIR") or pathlib.Path.home() / ".claude") / "projects"
    out = [pathlib.Path(transcript).parent / "memory"] if transcript else []
    checkout = _load("_common").find_repo(repo)  # read from the files: this runs before each write, and a git takes its time
    for home in (pathlib.Path(repo), checkout and pathlib.Path(checkout.common_dir).parent):
        if home:
            out.append(base / re.sub(r"[^A-Za-z0-9]", "-", str(home.resolve())) / "memory")
    return list(dict.fromkeys(out))


def practice_places(director, repo, transcript=None, watch=False, memory=None):
    """[(kind, folder, pattern)] of the files where this project writes down how it works: its rules, plan, decisions, lessons and memory.
    WATCH: only the ones in which something new is asked about (WATCHED), not every note of the DIRECTOR folder.
    runtime.hints.practice_files of director_work.json adds more (["docs/HOW_WE_WORK.md", ...], from the project folder or the DIRECTOR folder)."""
    director, repo = pathlib.Path(director), pathlib.Path(repo)
    out = [("專案規則", repo, name) for name in RULE_FILES] + [("總監的檔", director, name) for name in (WATCHED if watch else ("*.md",))]
    conf = settings(director)[1]
    named = [v.get("file") if isinstance(v, dict) else None for v in (conf.get("project_rules") or {}).values()] if isinstance(conf.get("project_rules"), dict) else []
    hints = ((conf.get("runtime") or {}).get("hints") or {}) if isinstance(conf.get("runtime"), dict) else {}
    named += hints.get("practice_files") if isinstance(hints.get("practice_files"), list) else []
    named += [spec["file"] for spec in described(director)]
    for name in (n for n in named if isinstance(n, str) and n.lower().endswith(".md")):
        path = pathlib.Path(name)
        out += [("專案指定的檔", path.parent, path.name)] if path.is_absolute() else [("專案指定的檔", home, name) for home in dict.fromkeys((director, repo))]
    return out + [("記憶", folder, "*.md") for folder in (memory_folders(repo, transcript) if memory is None else memory)]


def practice_files(places):
    """{path: kind} of the files that are there now; a name that begins with _ or ~ is a copy put aside."""
    out = {}
    for kind, folder, pattern in places:
        try:
            for path in [pathlib.Path(folder) / pattern] if "*" not in pattern else sorted(pathlib.Path(folder).glob(pattern)):
                if path.is_file() and path.name[0] not in "_~" and not (kind == "總監的檔" and STATE_FILES.search(path.name)):
                    out.setdefault(str(path), kind)
        except (OSError, ValueError):
            continue
    return out


def practice_rows(files, director=None):
    """[[where, kind, "", words]] of the lines of these files, and the names of those too big to read."""
    rows, left = [], []
    for name, kind in files.items():
        path = pathlib.Path(name)
        try:
            if path.stat().st_size > RECORD_LIMIT:
                left.append(path.name)
                continue
        except OSError:
            continue
        for n, line in enumerate(read(path).splitlines(), 1):
            words = re.sub(r"\s+", " ", line.strip(" |#>*-\t")).strip()
            if len(words) >= 10:
                rows.append([f"{path.name}:{n}", kind, "", words])
    return rows, left


def short(text, most):
    return text if len(text) <= most else text[:most - 1] + "…"


def part_like(text, other, most):
    """The piece of TEXT, at most MOST characters, that shares most with OTHER: a long clause is not shown by its beginning alone."""
    if len(text) <= most:
        return text
    mine = pairs(other)
    begin = max(range(0, len(text) - most + 1, 4), key=lambda n: (sum(p in text[n:n + most].lower() for p in mine), -n))
    return ("…" if begin else "") + text[begin:begin + most] + ("…" if begin + most < len(text) else "")


def spoken(row, most=200):
    return f"- {row[0]}{f'（{row[2]}）' if row[2] and row[2] not in row[0] else ''} {short(row[3], most)}"


# ---- 6.1.0 (KI-559): what is there, one line each, for the reader to choose from by its meaning ----
# Three times in one day the thing was there and the words of the request were not its words. So nothing is matched here: the need each tool answers is
# written once beside the tool ("for" of TOOL_WHEN.json; the first line of a project's own script; the table of commands a project keeps), and this puts them under each other.

LIST_HEAD = "現成的：照意思挑，有就用或改它，沒有才做新的（tools/名稱.py，用法加 --help；全部：dw.py have）"
LIST_AGAIN = "先對一下前面那份「現成的」：有就用或改它，交給別人做也一樣；沒有才做新的"
LIST_ASK = "先看「現成的」清單：dw.py have \"要做的事\"；有就用或改它，交給別人做也一樣"
LINE_WAYS = "dw.py done 報告 工單：交件前一次查完｜dw.py pretest：送測前；做法：驗收 docs/07"
LIST_WAYS = ("做法（已裝好、每天在用，接著用，只補缺的）：主動發想 docs/01、談需求 docs/12、派工 docs/02、檢查和驗收 docs/07（done 逐條對、先 pretest、打開成品看）、"
             "記住他說的 docs/02、省額度 docs/04、教訓 docs/10")
# What somebody gets who asks by himself (dw.py have): each way with what it does and the call for it, in place of the index above. 2026-12-27, trials with a real model: with
# these lines it built on the checks that are installed, with the index alone it had read the same list and wrote its own from nothing.
WAYS = (
    "都裝好了，接著用，只補缺的；回他寫「原有：…；這次補：…」：",
    "- 發想：每一步先想有沒有更好的做法，大事先查別人怎麼做再提案（PURPOSE.md、docs/01、docs/06b）",
    "- 談需求：BRIEF.md 每項寫「怎麼算做到」，使用者確認才開工（docs/12）",
    "- 派工：工單寫範圍和驗收條件，`dw.py dispatch 工單`（docs/02）",
    "- 檢查、驗收：`dw.py done 報告 工單` 逐條對；測試前 `dw.py pretest`；成品要真的打開看（docs/07）",
    "- 記住他說的：要求在 REQUESTS.md、決定在 DECISION_REGISTER.md，`dw.py list` 列出還沒做的（docs/02）",
    "- 續接、額度、教訓：docs/06、docs/04、docs/10",
)
LIST_MOMENTS = "dw.py dispatch 工單｜done 報告 工單｜list｜usage｜pretest｜health：派工前、交件、還沒做的、額度、送測前、設定，各一次查完"
LIST_DW, LIST_OWN, LIST_ORDERS = 720, 780, 700  # token_size() of DW's part, of the project's and of its past orders; ten times as many make none of them longer
COMMAND_HEAD = re.compile(r"指令|命令|怎麼跑|執行|用法|commands?\b|usage\b|how to run", re.I)
NAME_HEAD, FOR_HEAD = re.compile(r"名稱|工具|腳本|name\b|tools?\b|scripts?\b", re.I), re.compile(r"用途|做什麼|說明|purpose|what\b|description", re.I)
KEPT_LIST = re.compile(r"inventory|leftover|unused|catalog|asset_index|installed|盤點|清單|清冊", re.I)
TOOL_LIST = re.compile(r"tools?|scripts?|readme|commands?|checks?|工具|指令", re.I)
NOT_IN_USE = re.compile(r"^(?:[._~]|test_|conftest|changelog)|(?:report|resume|review|history|handoff|plan|log)[^/]*\.md$|\.bak|[._-]bak[._-]|\.old-", re.I)
WALK_NO = {"node_modules", "library", "temp", "tmp", "obj", "bin", "out", "dist", "build", "target", "logs", "backup", "venv", "site-packages", "samples", "tests", "fixtures", "orders", "reports", "templates"}
WALK_SECONDS, WALK_DEEP, LIST_FILES = 0.7, 3, 300
ALWAYS = 40  # the documents and folders changed last are read however busy the computer is; the clock is for the rest


def token_size(text):
    """No fewer tokens than a model counts, by the characters: 1.4 for one of Chinese, a third for another."""
    wide = sum("\u3000" <= c <= "\uffef" for c in text)
    return wide * 1.4 + (len(text) - wide) / 3


def clause(text, most=24):
    """What something says of itself, cut after the first clause that tells enough, at most MOST tokens."""
    plain = re.sub(r"\s*（[^（）]*）|\s*\([^()]*\)", "", re.sub(r"[*`]|\[([^\]]*)\]\([^)]*\)", r"\1", text)).strip()
    parts = re.split(r"([：，；。？！（(;:]|\.\s|,\s|\s[-—–]\s)", plain)
    words = parts[0].strip()
    for mark, more in zip(parts[1::2], parts[2::2]):
        if token_size(words) >= 9 or mark[0] in "。.；;" and words:
            break
        words = f"{words}{mark}{more.strip()}" if words else more.strip()
    return cut_to(words.strip(" ：，（(:,."), most)


def cut_to(words, most):
    """WORDS in at most MOST tokens."""
    if token_size(words) <= most:
        return words
    while token_size(words) > most - 1:
        words = words[:-1]
    return words.rstrip() + "…"


def md_files(repo, director):
    """[(when it was last changed, document)] in which a project may keep a table of its commands, the one changed last first: of a checkout what git knows; else a
    walk of WALK_SECONDS that takes the folder changed last first, for that is where the work is. Of a checkout below it only what lies at its top."""
    names = {}
    if (repo / ".git").exists():
        for name in scope.repo_files(repo):
            if name.lower().endswith(".md") and name.count("/") <= WALK_DEEP and not WALK_NO & {x.lower() for x in name.split("/")[:-1]}:
                with contextlib.suppress(OSError):
                    names[repo / name] = (repo / name).stat().st_mtime
    else:
        rest, end, seen = [(0, 0, str(repo))], time.monotonic() + WALK_SECONDS, 0
        while rest and (seen < ALWAYS or time.monotonic() < end):
            seen += 1
            _, deep, at = heapq.heappop(rest)
            with contextlib.suppress(OSError):
                inside = list(os.scandir(at))
                other = deep and any(e.name == ".git" for e in inside)
                for e in inside:
                    if e.is_dir(follow_symlinks=False):
                        if not other and deep < WALK_DEEP and e.name.lower() not in WALK_NO and e.name[0] not in "._~":
                            heapq.heappush(rest, (-e.stat(follow_symlinks=False).st_mtime, deep + 1, e.path))
                    elif e.name.lower().endswith(".md"):
                        names[pathlib.Path(e.path)] = e.stat().st_mtime
    for path in director.glob("*.md") if director else ():
        with contextlib.suppress(OSError):
            names.setdefault(path, path.stat().st_mtime)
    return sorted(((at, p) for p, at in names.items() if not NOT_IN_USE.search(p.name)), key=lambda r: -r[0])[:LIST_FILES]


def command_rows(text, names=False):
    """[what a command is for] of the tables that have a column of commands, most of its cells written as `code`. NAMES: also of those with a column of names and one of
    what each is for (a list of tools; in other documents such a table is about something else)."""
    if "|--" not in text and "| --" not in text and "|:-" not in text:
        return []
    out = []
    for head, rows in _load("completion").tables(text):
        find = lambda what, *no: next((n for n, c in enumerate(head) if n not in no and what.search(c)), None)  # noqa: B023, E731
        runs = find(COMMAND_HEAD)
        if runs is not None and sum(len(c) > runs and "`" in c[runs] for _, c in rows) * 2 < len(rows):
            runs = None
        name = find(NAME_HEAD, runs)
        why = find(FOR_HEAD, runs, name)
        if why is None and runs is not None:
            why = next((n for n in range(len(head)) if n not in (runs, name)), name)
        if why is None or runs is None and (name is None or not names):
            continue
        for _, cells in rows:
            said = clause(cells[why]) if len(cells) > why else ""
            if said and (runs is None or len(cells) > runs and cells[runs].strip(" `—-")):
                out.append(f"{clause(cells[name], 12)} {said}" if name not in (None, why) and len(cells) > name else said)
    return list(dict.fromkeys(out))


def own_sources(director, repo):
    """[(where, when it was last changed, [one thing it can do])] of the project itself, the one changed last first: that is where the work is."""
    found, mine = [], set(_load("tool_use").table())
    tops = [t for t in dict.fromkeys(p.resolve() for p in (repo, director) if p)]
    where = lambda p: next((p.resolve().relative_to(t).as_posix() for t in tops if t in p.resolve().parents), p.name)  # noqa: E731
    for folder in dict.fromkeys(f for top in tops for f in (top / n for n in sorted(TOOL_FOLDERS)) if f.is_dir()):
        listed = set()
        with contextlib.suppress(OSError, ValueError, KeyError, TypeError):
            listed = {pathlib.PurePath(f["path"]).name for f in json.loads(read(folder / "INSTALL_MANIFEST.json"))["files"]}
        try:
            files = sorted(p for p in folder.iterdir() if p.is_file() and SCRIPT.search(p.name) and not NOT_IN_USE.search(p.name) and p.name not in listed
                           and not (folder.resolve() == HERE and p.stem in mine) and p.stat().st_size < 1 << 20)[:LIST_FILES]
            rows = [(p.stat().st_mtime, f"{p.name} {clause(said_first(read(p)[:4000], p.name)[len(p.stem):].strip(' :：-—').removeprefix(p.name))}".strip()) for p in files]
        except OSError:
            continue
        if rows:
            found.append((where(folder) + "/", max(at for at, _ in rows), [r for _, r in rows]))
    documents = md_files(repo, director)  # before the clock starts: git alone may take that long on a busy computer
    end = time.monotonic() + WALK_SECONDS
    for n, (at, path) in enumerate(documents):
        if n >= ALWAYS and time.monotonic() > end:
            break
        with contextlib.suppress(OSError):
            rows = command_rows(read(path), bool(TOOL_LIST.search(path.name))) if path.stat().st_size < 200_000 else []
            if len(rows) >= 2:
                found.append((where(path), at, rows))
    out = []
    for place, at, rows in sorted(found, key=lambda s: -s[1]):
        if not any(len(set(rows) & set(other)) * 2 >= min(len(rows), len(other)) for _, _, other in out):  # an older copy of the same table
            out.append((place, at, rows))
    return out


def past_orders(director, whole=False):
    """One line with what was made here before: each order by its number and its title, or by its file's name when the title is only a code; those that differ in a number
    at the end are one. All of them shorter before some are left out, the one changed last first. WHOLE: a line for each."""
    folder = director / "orders" if director else None
    files = sorted((p for p in folder.glob("*.md") if not NOT_IN_USE.search(p.name)), key=lambda p: -p.stat().st_mtime) if folder and folder.is_dir() else []
    begin = re.sub(r"[^-_]*$", "", os.path.commonprefix([p.stem for p in files])) if len(files) > 1 else ""
    rows = {}
    for path in files:
        stem, top = path.stem, [x.strip() for x in read(path)[:4000].splitlines() if x.strip()][:4]
        title, said = next((x for x in top if x.startswith("#")), ""), ""
        for line in top[:next((n for n, x in enumerate(top) if x.startswith("```")), 4)]:  # a title that is only a code: the line under it says what it is
            said = said or clause(re.sub(r"\b[A-Z]+(?:[-_][A-Z0-9]+)+\b", " ", line.replace(stem, " ")).strip("# \t:：—–-"), 40)
            said = said if sum(c > "\u3000" for c in said) >= 4 else ""
        if whole:
            rows[stem] = f"{stem} {said or cut_to(' '.join(title.lstrip('#').replace(stem, '').split()), 40)}"
            continue
        name = stem.removeprefix(begin)
        number = re.match(r"\d+\w*(?=[-_]|$)", name)
        same = re.sub(r"[-_]?\d+$", "", name) or name
        words = f"{number[0] if number else same} {said}" if said else re.sub(r"[-_]+", " ", name if number else same)
        rows.setdefault(name if number else same, " ".join(words.split()))
    if not rows or whole:
        return "\n".join(["做過的工單：", *rows.values()]) if rows else ""
    rows, head = list(rows.values()), f"做過的工單 {folder.name}/（{len(files)}）："
    room = LIST_ORDERS - token_size(head) - 12
    most = next((m for m in range(24, 7, -1) if sum(min(m, token_size(row)) + 1.4 for row in rows) <= room), 8)
    said = []
    for row in rows:
        row = cut_to(row, most)
        room -= token_size(row) + 1.4
        if room < 0:
            break
        said.append(row)
    return head + "；".join(said) + (f"；還有 {len(rows) - len(said)} 件：dw.py have" if len(said) < len(rows) else "")


def ways(director=None, repo=None, whole=False, line=None):
    """The list: DW's tools with the need each answers, the calls that run several, the ways of working, and what the project itself can do. WHOLE: with no limit.
    LINE: the folder a line of work is in: without what only the Director needs, with what its own checkout can do; of the rest of the project the places."""
    table = _load("tool_use").table()
    rows = [f"{name} {row['for']}" for name, row in table.items() if row.get("for") and (whole or not row.get("in")) and not (line and row.get("by") == "director")
            and (HERE / f"{name}.py").is_file()]
    out, left = [LIST_HEAD], LIST_DW - token_size(LIST_MOMENTS + LIST_WAYS)
    for n, row in enumerate(rows):
        left -= token_size(row) + 1
        if left < 0 and not whole:
            out.append(f"還有 {len(rows) - n} 支：dw.py have")
            break
        out.append(row)
    out += [LINE_WAYS] if line else [LIST_MOMENTS, LIST_WAYS]
    if not (director or repo):
        return "\n".join(out)
    director = pathlib.Path(director) if director else None
    repo = pathlib.Path(repo) if repo else repo_of(director)
    sources, places = own_sources(director, repo), ""
    if line:
        top = _load("_runtime").git_folders(pathlib.Path(line))[0] or pathlib.Path(line)
        own = own_sources(None, top)
        rest = [f"{place}（{len(rows)}）" for place, _, rows in sources if not any(set(rows) & set(mine) for _, _, mine in own)]
        sources, places = own, f"專案別處還有：{'、'.join(rest[:6])}：dw.py have" if rest else ""
    lists = sorted((p for p in (director.iterdir() if director and director.is_dir() else ()) if p.suffix.lower() in (".md", ".tsv", ".csv") and KEPT_LIST.search(p.stem)
                    and not NOT_IN_USE.search(p.name)), key=lambda p: -p.stat().st_mtime)
    last = places if line else f"專案的清單：{'、'.join(p.name for p in lists[:4])}{f' 等 {len(lists)} 份' if len(lists) > 4 else ''}" if lists else ""
    left = LIST_OWN - token_size(last)
    for n, (place, _, rows) in enumerate(sources):
        rest = len(sources) - n
        if left < 40 and not whole:
            out.append(f"還有 {rest} 處：{'、'.join(p for p, _, _ in sources[n:n + 2])}")
            break
        head, said = f"專案 {place}（{len(rows)}）：", []
        need = [token_size("；".join(r)) + 30 for _, _, r in sources[n:]]
        room = (left if sum(need) <= left else max(left / min(rest, 3), left - sum(need[1:3]))) - token_size(head) - 10
        most = next((m for m in range(30, 9, -1) if sum(min(m, token_size(row)) + 1.4 for row in rows) <= room), 10)  # all of them shorter before some of them not at all
        for row in rows:
            row = row if whole else cut_to(row, most)
            room -= token_size(row) + 1.4
            if room < 0 and not whole:
                break
            said.append(row)
        out.append(head + "；".join(said) + (f"；還有 {len(rows) - len(said)} 個在檔裡" if len(said) < len(rows) else ""))
        left -= token_size(out[-1])
    return "\n".join(filter(None, [*out, last, "" if line else past_orders(director, whole)]))


def with_ways(text):
    """The answer to somebody who asks: TEXT (the list, or the line that reminds of it) with WAYS in place of the index."""
    full = "\n".join(WAYS)
    return text.replace(LIST_WAYS, full) if LIST_WAYS in text else f"{text}\n{full}"


LIST_MARK, LIST_EVER = "559", "559 ever"  # in said_lines.json: a compaction clears the first (rule_hints.said_anew), not the second


def list_given(state, session, ever=False):
    """Has SESSION the list before it now? EVER: was it given in this conversation at all, before a compaction too?"""
    return (LIST_EVER in (_seen(state, SAID_LINES) or {}).get(f"{session} list", [])) if ever else LIST_MARK in ((_seen(state, SAID_LINES) or {}).get(session) or [])


def give_list(state, session, director, repo, line=None, also=()):
    """The list, noted as given to SESSION, with the marks ALSO."""
    text, book = ways(director, repo, line=line), _seen(state, SAID_LINES) or {}
    base = dict(book)
    book[session] = [*(book.get(session) or []), LIST_MARK, *also]
    book[f"{session} list"] = [LIST_EVER]
    _load("_runtime").ready_state_dir(pathlib.Path(state))
    _load("_common").write_kept(pathlib.Path(state) / SAID_LINES, dict(list(book.items())[-60:]), base)
    return text


SAID_LINES = "said_lines.json"  # what a conversation was told: rule_hints.SAID_FILE


PASSING = {"temp", "tmp", "scratchpad", "$recycle.bin"}  # folders of what is thrown away again


def new_things(tool_input, command, cwd, inside=(), bash=False):
    """The scripts and tables this call is about to make: files that are not there yet, by where it writes, not by the names its text speaks of. What goes into a temporary
    folder that is not in the project (INSIDE), and a report or notes with a table in it, is no new tool."""
    at, names, text = pathlib.Path(cwd or "."), [], command
    if command:
        if not MADE.search(command):
            return []
        for m in MADE.finditer(_load("hook_guard").strip_heredocs(command) if "<<" in command else command):
            if m["cd"]:
                at = at / here(m["cd"], bash)
            else:
                names.append(at / here(m["to"] or m["put"], bash))
    else:
        name, _, text = named_in(tool_input, "", cwd)
        names = [at / here(n) for n in name]
    out = []
    for path in dict.fromkeys(pathlib.Path(os.path.normpath(n)) for n in names if not re.search(r"[*?$%]", str(n))):
        table = path.suffix.lower() in (".tsv", ".csv", ".xlsx") or path.suffix.lower() == ".md" and re.search(r"(?m)^\s*\|[\s:|-]*--[\s:|-]*$", text)
        if not (SCRIPT.search(path.name) or table and not NOT_IN_USE.search(path.name)) or path.exists():
            continue
        if PASSING & {x.lower() for x in path.parts} or bash and pathlib.Path(here("/tmp", True)) in path.parents:
            below = _load("_runtime").below  # KI-598: the project may be open through a link
            if not any(below(top, path) for top in inside if top):
                continue
        out.append(path)
    return out


LIKE = 2.0  # closest(): with less than this in common the words are not alike, and a line shown as like it only misleads


def words_alike(text, score):
    """Whether SCORE of closest() says anything for TEXT; a few words have less to share."""
    return score >= min(LIKE, 0.3 * len(pairs(text)))


def have(asked, director=None, repo=None, most=3, transcript=None):
    """{"lines", "found"}: everything that may already be what ASKED wants: the list to choose from by its meaning, then what is like it in its words."""
    out, outside, looked, rows = [], [], [], dw_rows()
    near = [r for s, r in closest(asked, rows, most) if words_alike(asked, s)]
    if rows:
        looked.append((len(rows), f"條 DW {version()} 自己的規則、文件、工具、範本"))
    else:
        outside.append("DW 自己的規則和文件（工具旁邊沒有 RULES_TEXT.jsonl：重跑 install.py）")
    out += ["DW 自己的（字面最像的在前；細節打開那一行）："] + [spoken(r, 120) for r in near] if near else []
    if rows and not (HERE.parent / "docs").is_dir():
        out.append("docs 沒有裝在這裡：內文在 tools/RULES_TEXT.jsonl，搜檔名")
    found = len(near)
    if director or repo:
        director = pathlib.Path(director) if director else None
        repo = pathlib.Path(repo) if repo else repo_of(director)
        if director:
            files = practice_files(practice_places(director, repo, transcript))
            own, left = practice_rows({f: k for f, k in files.items() if not_dw([f], director)})
            looked.append((len(files), "份專案寫做法的檔（規則、計劃、決定、教訓、記憶）"))
            outside += [f"太大沒讀：{'、'.join(left)}"] if left else []
            mine = [r for s, r in closest(asked, own, most) if s > 0.5]
            out += ["專案自己的（和 DW 不同時照專案的）："] + [spoken(r, 120) for r in mine] if mine else []
            said = [r for s, r in closest(asked, [[f"{r[3]}", "", r[0], r[1]] for r in told_rows(director)[0]], 3) if s > 0.5]
            out += ["使用者定過、糾正過的："] + [spoken(r) for r in said if spoken(r) not in out] if said else []
            stopped = stopped_words(read(director / "DECISION_REGISTER.md"))
            again = [f"- 「{word}」（{row}）" for word, (row, _) in stopped.items() if holds(flat(asked), word)]
            out += ["使用者叫停過的："] + again if again else []
            found += len(mine) + len(said) + len(again)
        if words(asked):
            result = look(words(asked), director, repo, 4)
            out += [line for line in result["lines"][1:]] if result["found"] else []
            found += result["found"]
            looked += result["counted"]
            outside += [o for o in result["outside"] if o != SELF]
        else:
            outside.append("專案的檔名、分支和紀錄（這句話拿不出能比對檔名的詞，換個說法再查）")
    else:
        outside.append("專案的檔案和紀錄（這裡沒有 DIRECTOR 資料夾：用 --repo 指到專案）")
    return {"lines": out + scope.lines("DW_HAVE", looked, outside), "found": found}



SAME = 0.7


def _seen(state, name):
    try:
        data = json.loads((pathlib.Path(state) / name).read_text(encoding="utf-8"))
        return data if isinstance(data, dict) else None
    except (OSError, ValueError):
        return None


def much_the_same(text, other):
    mine, held = set(pairs(text)), set(pairs(other))
    return len(mine & held) >= SAME * len(mine)


# ---- 6.1.0 (KI-529): before the writing: a rule, a tool, a check that is there already ----

SCRIPT = re.compile(r"\.(?:py|sh|bash|ps1|bat|cmd|m?js|ts|rb|pl)$", re.I)
TOOL_FOLDERS = {"tools", "scripts", "bin", "hooks", "checks"}  # where a project keeps its own tools; the code of the product is not asked about
REDIRECT = re.compile(r"(?<![0-9&>=<-])>{1,2}\s*[\"']?([^\s\"'<>|;&()]+)")
WRITES = re.compile(r"\btee\b|write_text|write_bytes|\.write(?:lines)?\(|open\([^)\n]*,\s*[\"'][wax]|\bsed\s+(?:-\w+\s+)*-i|(?:Set|Add)-Content|Out-File|"
                    r"WriteAllText|AppendAllText|(?:write|append)File(?:Sync)?\(", re.I)
NAMED = re.compile(r"[^\s\"'<>|;&()=,`]+\.\w{1,5}(?![\w.])")
MADE = re.compile(r"(?:^|[;&|(\n])\s*(?:cd|pushd|Set-Location)\s+[\"']?(?P<cd>[^\s\"';&]+)|" + REDIRECT.pattern.replace("([^", "(?P<to>[^", 1) +
                  r"|\b(?:tee|(?:Set|Add)-Content|Out-File)\s+(?:-a\s+|-\w*Path\s+)?[\"']?(?P<put>[^\s\"'<>|;&()-][^\s\"'<>|;&()]*)")


def said_first(text, name):
    """What a program says of itself: its name and the first words of its description or first comment."""
    found = re.search(r'"""(.+?)(?:\n\s*\n|""")', text, re.S) or re.search(r"(?m)((?:^\s*(?:#(?!!)|//|/?\*+)\s?.*\n?)+)", text)
    return re.sub(r"\s+", " ", f"{pathlib.PurePath(name).stem.replace('_', ' ').replace('-', ' ')} {re.sub(r'(?m)^[ ]*(?:#|//|/?[*]+)', '', found[1]) if found else ''}")[:300].strip()


def here(name, bash=False):
    """A path as this system has it: Git Bash writes the letter of a drive as the first folder, and (BASH: it is on a line of it) /tmp is the user's temporary one."""
    if bash and name[:1] == "/":  # KI-598
        return _load("_runtime").git_bash(name)
    return re.sub(r"^/([A-Za-z])(?=/)", r"\1:", name) if os.name == "nt" else name


def very_like(score, mine, other):
    """The same thing in other words, not only the same matter: SCORE of closest() and how many of the pieces MINE stand in OTHER."""
    cover = sum(p in other.lower() for p in mine) / max(1, len(mine))
    return score >= 3 and cover >= 0.2 or score >= 2.3 and cover >= 0.35


def share(text, other):
    """How much of the one stands in the other, the larger side of the two: a long message may hold a short decision whole."""
    part = lambda a, b: (sum(p in b.lower() for p in a) / len(a)) if len(a) >= 6 else 0  # noqa: E731
    return max(part(pairs(text), other), part(pairs(other), text)) if len(pairs(text)) >= 6 else (sum(p in other.lower() for p in pairs(text)) / max(1, len(pairs(text))))


def first_look(text, director, repo, path="", there=False, transcript=None):
    """6.1.0 (KI-540, KI-542): what the user said about it before work begins, work goes out or something is put to him: [(reminder id, sentence, key)], each with its
    place. [] when nothing is near. The words only sort; the reader decides. THERE (work that goes out, a rule or an order that is written): also the line of the project's own
    plan, rules or notes that says in very like words that it is there. Not with his message, nor from DW's text and the decisions (KI-559: in nine replayed
    conversations those lines were about something else); what goes by another name is chosen from ways()."""
    his = {r[0]: r for r in [*(his_about_file(director, repo, path, 1) if path else []), *(his_near(text, director) if text else [])]}
    out = [("H-544", f"他說過「{short(words, 56)}」（{key}{'，' + date if date else ''}{f'，講過 {times} 次' if times > 1 else ''}）", key) for key, words, times, _, date in list(his.values())[:2]]
    if there and len(pairs(text)) >= 6:
        own, _ = practice_rows({f: k for f, k in practice_files(practice_places(director, repo, transcript)).items() if not_dw([f], director)})
        told, at = {r[3] for r in told_rows(director)[0]}, re.sub(r".*/", "", path.replace("\\", "/"))
        rows = [r for r in own if r[0] not in told and r[3] not in told and r[3] not in text and not r[0].startswith("DECISION_REGISTER") and not (at and r[0].startswith(at + ":"))]
        for score, r in closest(text[:600], rows, 1):
            if score >= 3 and share(text[:600], r[3]) >= 0.29 or score >= 2.5 and share(text[:600], r[3]) >= 0.35:  # measured on 285 real messages: below it, most lines were about something else
                out.append(("H-529", f"已經有：{r[0]}「{part_like(r[3], text, 40)}」", r[0]))
    return out


def in_both(one, other, most=3):
    """The passages that stand in both texts, the longest first: why they are taken for alike."""
    found = [one[m.a:m.a + m.size].strip(" ，。、：；（）()\"'`.,:;-_") for m in difflib.SequenceMatcher(None, one.lower(), other.lower(), autojunk=False).get_matching_blocks()]
    return sorted({w for w in found if len(w) >= (2 if re.search(r"[\u3400-\u9fff]", w) else 4)}, key=lambda w: (-len(w), one.find(w)))[:most]


def named_in(tool_input, command, cwd):
    """(the files a call writes, the folder it starts from, what it writes)."""
    cwd = pathlib.Path(cwd or ".")
    if command:
        names = [m[1] for m in REDIRECT.finditer(command)] + (NAMED.findall(command) if WRITES.search(command) else [])
        moved = re.match(r"\s*cd\s+[\"']?([^\s\"';&]+)", command)
        cwd = cwd / here(moved[1]) if moved else cwd
        text = "\n".join(command.splitlines()[1:] if "\n" in command.strip() else [a or b for a, b in re.findall(r"\"([^\"]{16,})\"|'([^']{16,})'", command)])
    else:
        names = [next((tool_input[k] for k in ("file_path", "path", "notebook_path", "filename") if isinstance(tool_input.get(k), str)), "")]
        edits = [e for e in [tool_input, *(tool_input.get("edits") or [])] if isinstance(e, dict)]
        text = "\n".join(e[k] for e in edits for k in ("content", "new_string", "text") if isinstance(e.get(k), str))
    return list(dict.fromkeys(n for n in names if n and not re.search(r"[*?]|://", n))), cwd, text


def about_to(tool_input, command, cwd, director, repo, transcript=None):
    """[(path, "rule" | "tool", [text], [what goes])]: what this call is about to put into a file that says how the project works, or the new tool it is about
    to make. By where the file is and what stands in it, never by what the words may mean. A line that is only changed is no new one, and what the
    user decided (the decision register) is written down unasked."""
    names, cwd, text = named_in(tool_input, command, cwd or repo)
    gone = [] if command else [line for e in [tool_input, *(tool_input.get("edits") or [])] if isinstance(e, dict) and isinstance(e.get("old_string"), str) for line in e["old_string"].splitlines()]
    out, whole = [], _load("_runtime").whole if names else None  # KI-598: the project may be open through a link
    places = practice_places(director, repo, transcript, watch=True) if names else []  # most calls write nothing: nothing is looked up for them
    for name in names:
        path = pathlib.Path(os.path.normpath(cwd / here(re.sub(r"^\$\{?\w+\}?/", "", name))))
        there = path.is_file()
        held = read(path) if there and path.stat().st_size <= RECORD_LIMIT else ""
        if path.suffix.lower() == ".md":
            rule = any(fnmatch.fnmatch(path.name.lower(), pathlib.PurePath(pattern).name.lower()) and whole(path.parent) == whole((pathlib.Path(folder) / pattern).parent)
                       and not (kind == "總監的檔" and STATE_FILES.search(path.name)) for kind, folder, pattern in places)
            if not rule or path.name.upper().startswith("DECISION_REGISTER"):
                continue
            was = {re.sub(r"\s+", " ", line).strip() for line in held.splitlines()}
            lost = gone + ([line for line in was if line and line not in text] if not command and "content" in tool_input else [])
            changed = [set(pairs(line)) for line in lost if len(line) >= 10]
            if command:  # a program that puts one text for another holds both; the old one is still in the file
                changed += [set(pairs(piece)) for piece in re.findall(r"[^\n\"']{10,}", text) if held and piece in held]
            new = []
            for line in text.splitlines():
                words, held_by = re.sub(r"\s+", " ", line.strip(" |#>*-\t")).strip(), set(pairs(line))
                if len(words) >= 16 and re.sub(r"\s+", " ", line).strip() not in was and not any(len(held_by & old) >= 0.5 * min(len(held_by), len(old)) for old in changed):
                    new.append(line.strip())
            if new:
                out.append((str(path), "rule", new, lost))
        elif SCRIPT.search(path.name) and not there and path.parent.name.lower() in TOOL_FOLDERS and pathlib.Path(repo).resolve() in path.resolve().parents:
            out.append((str(path), "tool", [said_first(text, path.name)], []))
    return out


def tool_rows(repo, folder):
    """The project's own tools in FOLDER: [where, "工具", "", what each says of itself, []]."""
    try:
        files = sorted(p for p in pathlib.Path(folder).iterdir() if p.is_file() and SCRIPT.search(p.name) and p.stat().st_size < 1 << 20)[:400]
    except OSError:
        return []
    return [[pathlib.Path(os.path.relpath(p, repo)).as_posix(), "工具", "", said_first(read(p)[:4000], p.name)] for p in files]


def there_already(found, director, repo, transcript=None):
    """(the words that are about to be written, [row], sure) when something very like it is there, else None. SURE: enough to hold the work back; what two tools say of
    themselves in one line is alike sooner than they are, so there half of it has to stand in the other. A row that the new text points to is no find, nor is the line
    that this one takes the place of, nor what he said himself (against() asks about that)."""
    own, _ = practice_rows({f: k for f, k in practice_files(practice_places(director, repo, transcript)).items() if not_dw([f], director)})
    whole = "\n".join(line for _, _, lines, _ in found for line in lines).lower()
    bare = lambda line: re.sub(r"[*`_\s]+", "", line).strip("|#>-")  # noqa: E731
    goes, his = {bare(line) for _, _, _, lost in found for line in lost}, {r[3] for r in told_rows(director)[0]}
    pointed = lambda r: pathlib.PurePath(r[0].rpartition(":")[0] or r[0]).stem.lower() in whole or r[2] and r[2].lower() in whole  # noqa: E731
    dw, own, best = dw_rows(), [r for r in own if r[0] not in his and "SUPERSEDED" not in r[3]], None
    for path, kind, lines, _ in found:
        rows = [r for r in dw + (own if kind == "rule" else tool_rows(repo, pathlib.Path(path).parent)) if not pointed(r) and bare(r[3]) not in goes]
        for line in sorted(lines, key=len, reverse=True)[:12]:
            words = re.sub(r"\s+", " ", line.strip(" |#>*-\t")).strip()
            mine, near = pairs(words), closest(words, rows, 2)
            if len(mine) < 8 or any(r[0].startswith("templates/") and words.lower() in r[3].lower() for _, r in near):
                continue  # too little to tell, or the template itself is being used
            like = [(score, r) for score, r in near if very_like(score, mine, r[3]) and not any(sum(p in line.lower() for p in pairs(r[3])) >= SAME * len(pairs(r[3])) for line in goes)]
            if like and (best is None or like[0][0] > best[0]):
                best = like[0][0], words, [r for _, r in like], kind == "rule" or like[0][0] >= 3 and sum(p in like[0][1][3].lower() for p in mine) >= 0.5 * len(mine)
    return best[1:] if best else None


def against(tool, given, command, cwd, director, repo, handed="", recent=()):
    """(what is about to be written or handed over, where, the user's own words) when both are about the same thing, or a line of his is about to be changed; None. Whether
    they are opposed is read by the agent, not guessed here. His newest word counts: a decision that another replaced is not looked at, of two about one thing
    the later one, and what he says in this conversation (RECENT) is no change of his mind behind his back."""
    his = told_rows(director)[0]
    stopped = stopped_words(read(pathlib.Path(director) / "DECISION_REGISTER.md"))
    if not his and not stopped:
        return None
    bare = lambda text: re.sub(r"[\s*`_「」]+", "", text)  # noqa: E731
    share = lambda one, two: sum(p in two.lower() for p in one) / max(1, len(one))  # noqa: E731
    edits = [e for e in [given, *(given.get("edits") or [])] if isinstance(e, dict)] if not command else []
    path = str(given.get("file_path") or given.get("path") or "")
    new = "\n".join(e[k] for e in edits for k in ("content", "new_string") if isinstance(e.get(k), str))
    old = "\n".join(e["old_string"] for e in edits if isinstance(e.get("old_string"), str))
    if path.lower().endswith(".md"):
        place = pathlib.Path(os.path.normpath(pathlib.Path(cwd or ".") / here(path)))
        if "content" in given and place.is_file() and place.stat().st_size <= RECORD_LIMIT:
            old = read(place)
        for key, what, _, where, *_ in his:  # a line of his that is there now and not afterwards
            if place.name == where.rpartition(":")[0] and bare(what) in bare(old) and bare(what) not in bare(new) and not re.search(rf"\b{re.escape(key)}\b.*SUPERSEDED_BY", new):
                instead = next((line for line in new.splitlines() if key in line), new.strip() or "拿掉這一條")
                if not any(share(pairs(instead), text) >= 0.4 for text in recent):
                    return instead.strip(" |"), f"{key}，{where}", what
    found = about_to(given, command, cwd, director, repo) if not handed else []
    lines = [line for _, kind, lines, _ in found if kind == "rule" for line in lines] or re.split(r"[。\n]", handed)
    if handed or re.search(r"(?:^|/)orders/[^/]+\.md$", path.replace("\\", "/")):
        subject = "。".join(lines)[:600] if handed else "。".join(head(new))
        word = next((w for w in stopped if holds(flat(subject), w)), None)
        if word and not any(holds(flat(text), word) for text in recent):
            return subject, stopped[word][0], f"停做：{word}"
    rows = [[where, "使用者", key, what, []] for key, what, _, where, *_ in his]
    for line in sorted((re.sub(r"\s+", " ", x.strip(" |#>*-\t")).strip() for x in lines), key=len, reverse=True)[:12]:
        mine = pairs(line)
        if len(mine) < 8 or any(r[2] in line for r in rows) or any(share(mine, text) >= 0.4 for text in recent):
            continue
        for score, row in closest(line, rows, 1):
            cover = share(mine, row[3])
            if not (score >= 3 and cover >= 0.35):  # only about the same matter: his_near() shows it, and nothing is held back
                continue
            later = [r for r in rows[rows.index(row) + 1:] if share(pairs(r[3]), row[3]) >= 0.35]
            row = later[-1] if later else row
            if share(mine, row[3]) < SAME and share(pairs(row[3]), line) < SAME:
                return line, f"{row[2]}，{row[0]}", row[3]
    return None


def his_near(text, director, most=2):
    """[(id, his own words, times, where, date)] of what the user decided or asked for that is about what TEXT is about, at most MOST; [] when nothing is. A request that
    is done stays among them (6.1.0, KI-542): it holds until his later words take its place. The text only sorts, the reader decides."""
    his = told_rows(director)[0] + asked_for(director)
    rows = [[r[3], "", r[0], r[1] if r[1] == r[6] else f"{r[6]} {r[1]}", [], r] for r in his]
    near = [row[5] for score, row in closest(text[:600], rows, most) if score >= LIKE and max(share(text[:600], row[5][1]), share(text[:600], row[5][6])) >= 0.27 and row[2] not in text]
    return [(r[0], r[6], r[2], r[3], r[5]) for r in near]


def asked_for(director):
    """The rows of REQUESTS.md as told_rows() gives his decisions, without the ones his later words took the place of."""
    ledger = _load("request_ledger")
    path = ledger.listed(director)
    lines, out = read(path).splitlines() if path.is_file() else [], []
    for cells in ledger.request_rows("\n".join(lines)):
        if len(cells) == 7 and cells[0] and not ledger.blank(cells[1]) and "SUPERSEDED_BY" not in cells[4] and cells[3] != "不做":
            at = next((n for n, line in enumerate(lines, 1) if line.lstrip().startswith("|") and cells[0] in line.split("|")[1]), 0)
            date = re.search(r"\d{4}-\d{2}-\d{2}", cells[1])
            what = " ".join(cells[1].split())
            out.append((cells[0], what, 1, f"{path.name}:{at}", (True, 0), date[0] if date else "", what))
    return out


def his_about_file(director, repo, path, most=2):
    """The same of the rows that are about this FILE: a cell of the request names it, or a commit that the row gives as its proof changed it."""
    ledger = _load("request_ledger")
    listed = ledger.listed(director)
    if not listed.is_file():
        return []
    try:
        name = pathlib.Path(path).resolve().relative_to(pathlib.Path(repo).resolve()).as_posix()
    except ValueError:
        return []
    state, out, known = pathlib.Path(director) / ".dw_state", [], {r[0]: r for r in asked_for(director)}
    book, looks = _seen(state, "request_files.json") or {}, 0
    base = dict(book)
    for cells in ledger.request_rows(read(listed)):
        if len(cells) != 7 or cells[3] != "已生效" or cells[0] not in known:
            continue
        named = name in f"{cells[2]} {cells[4]}".replace("\\", "/")
        for word, sha in ledger.SHA.findall(cells[4]):
            if named or not (word or re.search(r"[a-f]", sha, re.I) and re.search(r"\d", sha)):
                continue
            if sha not in book and looks < 5:
                looks += 1
                done = subprocess.run(["git", "show", "--name-only", "--format=", sha], cwd=str(repo), capture_output=True, encoding="utf-8", errors="replace", timeout=5)
                book[sha] = done.stdout.split("\n")[:60] if done.returncode == 0 else []
            named = name in book.get(sha, [])
        out += [known[cells[0]]] if named else []
    if looks:
        _load("_runtime").ready_state_dir(state)
        _load("_common").write_kept(state / "request_files.json", book, base)
    return [(r[0], r[6], r[2], r[3], r[5]) for r in out[:most]]


def said_again(director, key):
    """He had to say KEY once more: its count goes up by one, in its table when that has the column 再犯次數, else beside the state. -> the count, or None: no such row."""
    row = next((r for r in told_rows(director)[0] if r[0] == key), None)
    if row is None:
        return None
    name, _, line = row[3].rpartition(":")
    path = next((p for p in [lessons_file(director), pathlib.Path(director) / name] if p and p.name == name and p.is_file()), None)
    lines = path.read_bytes().decode("utf-8-sig").splitlines(keepends=True) if path else []
    at = int(line) - 1
    head = next((lines[n] for n in range(at, -1, -1) if n + 1 < len(lines) and re.match(r"\s*\|[\s:|-]+$", lines[n + 1])), "") if lines else ""
    column = next((n for n, cell_ in enumerate(head.split("|")) if cell_.strip().startswith("再犯次數")), None)
    state = pathlib.Path(director) / ".dw_state"
    book = _seen(state, AGAIN) or {}
    base = json.loads(json.dumps(book))
    book["log"] = [*(book.get("log") or []), [datetime.datetime.now().astimezone().isoformat(timespec="seconds"), key, row[3]]]
    if column is None:
        book.setdefault("times", {})[key] = row[2] + 1
    _load("_runtime").ready_state_dir(state)
    _load("_common").write_kept(state / AGAIN, book, base)
    if column is None:
        return row[2] + 1
    cells = lines[at].split("|")
    cells[column] = f" {row[2] + 1} "
    lines[at] = "|".join(cells)
    mark = b"\xef\xbb\xbf" if path.read_bytes().startswith(b"\xef\xbb\xbf") else b""
    path.write_bytes(mark + "".join(lines).encode("utf-8"))
    return row[2] + 1


def not_dw(paths, director):
    return _load("_runtime").not_dw(paths, director)


# ---- an order ----

def director_of(order):
    """The DIRECTOR folder of an order in <DIRECTOR>/orders/ (or below it), else None."""
    path = pathlib.Path(order).resolve()
    for folder in path.parents:
        if folder.name.lower() == "orders":
            return folder.parent if any((folder.parent / n).exists() for n in
                                        ("DIRECTOR_LOG.md", "DIRECTOR_STATE.md", "DECISION_REGISTER.md", "director_work.json")) else None
    return None


def dispatched(director, order):
    """Did this order go out? The log names it by its file name, or by its number alone when no other file here has that number."""
    order, names = pathlib.Path(order), [pathlib.Path(order).stem]
    number = re.match(r"[A-Za-z]+-\d+(?![\w])", order.stem)
    if number and number[0] != order.stem:
        same = [p for p in order.resolve().parent.glob("*.md") if re.match(re.escape(number[0]) + r"(?![\w])", p.stem, re.I)]
        names += [number[0]] if len(same) < 2 else []
    return bool(re.search(rf"(?m)^(?:[^|`\n]*\|[ \t]*)?DISPATCH[ \t]+(?:{'|'.join(map(re.escape, names))})(?:\.md)?(?=[\s|]|$)",
                          read(pathlib.Path(director) / "DIRECTOR_LOG.md")))


def repo_of(director):
    """The checkout of the project: requests.repo of director_work.json, else the folder above DIRECTOR."""
    conf = settings(director)[1].get("requests")
    named = conf.get("repo") if isinstance(conf, dict) else None
    return pathlib.Path(director).parent / named if isinstance(named, str) else pathlib.Path(director).parent


def missing(text, repo):
    """Why the order lacks the look, or None: it holds one, says why it needs none, or names nothing new."""
    if HAS_LOOK.search(text):
        return None
    new = new_paths(text, repo)
    if not new:
        return None
    return (f"工單的範圍有專案裡還沒有的東西（{'、'.join(new[:3])}），沒有附「專案裡已經有的」查詢結果；跑 dispatch_check.py --order <工單>"
            "（自動查、自動附上），或寫一行「已有的東西: N/A <理由>」")


def pin_base(order):
    """`BASE_REF = HEAD` compares the work with itself once it is committed: before the order goes out it gets the number of the commit that is
    there now. -> the line to print, or None. An order that went out already is not changed."""
    path = pathlib.Path(order)
    data = path.read_bytes()
    found = re.search(rb"(?m)^([ \t]*BASE_REF[ \t]*=[ \t]*(?:[^\r\n#@]*@[ \t]*)?)(?:HEAD|@)(?=[ \t\r\n(#]|\xef\xbc\x88|$)", data)
    director = director_of(path)
    if not found or director is None:
        return None
    if dispatched(director, path):
        return f"~ WARN BASE_IS_HEAD {path.name}: 基準寫 HEAD，這張單已經派出，檔案不改；收件時 scope_check.py 用 --base 給派工那時的提交編號"
    done = subprocess.run(["git", "-C", str(repo_of(director)), "rev-parse", "--verify", "-q", "HEAD^{commit}"], capture_output=True, encoding="utf-8", errors="replace")
    commit = done.stdout.strip()
    if done.returncode or not commit:
        return f"~ WARN BASE_IS_HEAD {path.name}: 基準寫 HEAD，專案還沒有任何提交：先提交一次再派，不然收件查不出改了什麼"
    path.write_bytes(data[:found.end(1)] + commit.encode("ascii") + data[found.end():])
    return f"~ BASE_PINNED {path.name}: 基準 HEAD 換成現在的提交 {commit[:12]}；檔案內容變了，雜湊請重算"


def attach(order, now=None):
    """Look for what the order wants to make and write the result at its end. -> the line to print, or None: no new
    work, there already, not in a DIRECTOR/orders folder, or handed out already (its text must not change any more)."""
    path = pathlib.Path(order)
    text = read(path)
    director = director_of(path)
    if director is None or dispatched(director, path) or not missing(text, repo_of(director)):
        return None
    asked = words("。".join(head(text)))
    if not asked:
        return f"~ NOTE HAVE_IT {path.name}: 標題和目標裡沒有可以查的字；用 have_it.py find <字> 查，或寫「已有的東西: N/A <理由>」"
    result = look(asked, director, repo_of(director), skip=[path])
    stamp = (now or datetime.datetime.now().astimezone()).isoformat(timespec="minutes")
    body = [f"{HEADING}，{stamp}）", ""] + result["lines"]
    body += [] if result["found"] else ["沒有找到。"]
    body += [""] + result["scope"] + ["", "做之前先打開看：能用就接著用，不能用就寫一行為什麼。"]
    data = path.read_bytes()
    end = "\r\n" if b"\r\n" in data else "\n"
    with open(path, "ab") as fh:
        fh.write((("" if data.endswith(b"\n") else end) + end + end.join(body) + end).encode("utf-8"))
    return (f"~ HAVE_IT {path.name}: 找到 {result['found']} 個相關的東西，已附在工單最後；"
            + ("先看能不能接著用，" if result["found"] else "") + "檔案內容變了，雜湊請重算"
            + ("（一個檔案和紀錄都沒查到：當作查詢壞掉）" if result["broken"] else ""))


# ---- work the user stopped ----

def split_words(cell):
    return [w.strip(" `「」『』\"'*") for w in re.split(r"[、,，/／]", cell) if len(w.strip(" `「」『』\"'*")) >= 2]


def stopped_words(register):
    """{keyword: (the register row that stopped it, the words named together with it)}; a later 重啟 of one of them takes
    the whole group away: they are names of one thing."""
    out = {}
    for line in register.splitlines():
        if not line.lstrip().startswith("|") or "SUPERSEDED" in line:
            continue
        shown = next((c.strip() for c in line.strip().strip("|").split("|") if c.strip()), "")
        for found in STOP_ROW.finditer(line):
            group = tuple(split_words(found.group(1)))
            out.update({w: (shown, group) for w in group})
        for found in START_ROW.finditer(line):
            for word in split_words(found.group(1)):
                out = {k: v for k, v in out.items() if not any(flat(w) == flat(word) for w in v[1])}
    return out


def order_lines(text):
    """[(where, line)] of an order that say what will be done."""
    title, goal = head(text)
    return [("標題", title), ("目標", goal)] + [("範圍", p) for p in _load("dispatch_check").scope_paths(text)]


def project_lines(director):
    """[(where, line)] of the project's lists of work still to do."""
    director, out = pathlib.Path(director), []
    part = re.search(r"(?ms)^##[^\n]*總待辦.*?(?=^## |\Z)", read(director / "DECISION_REGISTER.md"))
    for line in part.group(0).splitlines() if part else []:
        if re.match(r"\s*\|\s*TODO-\d+", line) and not any(CLOSED.match(cell) for cell in line.split("|")[6:]):
            out.append((re.search(r"TODO-\d+", line).group(0), line.split("|")[3] if line.count("|") > 3 else line))
    ledger = _load("request_ledger")
    out += [(cells[0], cells[1]) for cells in ledger.request_rows(read(director / "REQUESTS.md")) if len(cells) == 7 and cells[3] == "未生效"]
    for line in read(director / "RESUME_STATE.md").splitlines()[:40]:
        found = re.match(r"\s*(?:[-*]\s*)?NEXT_STEP\s*[:：]\s*(.+)", line)
        if found:
            out.append(("NEXT_STEP", found.group(1)))
    return out


def stopped_work(director, rows, order=False):
    """WARN lines: rows [(where, line)] that name something the user stopped. Whether the line makes it or takes it out is read, not guessed
    from its words (6.1.0, KI-515): the line itself is shown."""
    stopped, out = stopped_words(read(pathlib.Path(director) / "DECISION_REGISTER.md")), []
    lines, told = [(where, line, flat(line)) for where, line in rows] if stopped else [], []
    for where, line, text in lines:
        for word, (row, group) in stopped.items():
            if group not in told and holds(text, word):
                told += [group] if order else []
                out.append(f"WARN STOPPED_WORK {where}「{line.strip()[:120]}」對到使用者停做的「{word}」（{row}）：要做它就停下；是拿掉它、或說的是別的事就不用理；"
                           f"使用者改主意了就在 DECISION_REGISTER.md 加一列「重啟：{word}」")
                break
    return out


def join_or_new(text, repo, most=3):
    """KI-390: an order that adds a tool, a test, a rule, a template or a list hears which ones of the same kind are most like it; one line of the
    order answers. Nothing alike, or a line that says it: nothing to say."""
    if re.search(r"^[\s>*-]*(?:併入|另開)\s*[:：]\s*\S", text, re.M):
        return []
    kind, files, out = _load("check_inventory").kind_of, scope.repo_files(repo), []
    for path in new_paths(text, repo):
        ours = None if re.search(r"[*?\[]", path) else kind(path)
        if ours in ("工具", "測試", "規則", "範本", "清單"):
            near = sorted(((-alike(f, path), f) for f in files if kind(f) == ours))[:most]
            out += [f"{path}（{ours}）最像 {'、'.join(f for score, f in near if score <= -1.2)}"] if near and near[0][0] <= -1.2 else []
    return [f"WARN JOIN_OR_NEW: 要新增 {'；'.join(out[:most])}。能放進現有的就不另開：工單寫一行「併入：<哪個>」或「另開：<理由>」"] if out else []


def order_notes(path, text=None):
    """What gate_check.py --order and dispatch_check.py --order say about one order file: [WARN ...]. Never raises."""
    try:
        text = read(path) if text is None else text
        director = director_of(path)
        if director is None:
            return []
        out = dispatched(director, path)
        why = None if out else missing(text, repo_of(director))
        return ([f"WARN HAVE_IT_MISSING: {why}"] if why else []) + ([] if out else join_or_new(text, repo_of(director))) \
            + stopped_work(director, order_lines(text), order=True)
    except Exception:  # noqa: BLE001 - a reminder that cannot be made never stops an order
        return []


# ---- before the work starts: what is like it, what was found out, what was decided ----

def changed_files(text, repo, most=60):
    """The files of the project the SCOPE and REQUIRED_CHANGES of an order name (a pattern: those it covers now)."""
    gate, files, out = _load("gate_check"), scope.repo_files(repo), []
    for key in ("SCOPE", "REQUIRED_CHANGES"):
        for word in gate.parse_list(text, key) or []:
            word = str(word).split("  #")[0].strip().strip("`").replace("\\", "/").removeprefix("./")
            if word and word.upper() != "NONE":
                body = re.compile(_load("scope_check").glob_body(word), re.I)
                out += [f for f in files if f == word or body.fullmatch(f)]
    return list(dict.fromkeys(out))[:most]


def alike(one, other):
    """How much two files of a project look like the same kind of thing, 0 to 3: the same name in another folder, or nearly the same name."""
    a, b = pathlib.PurePosixPath(one), pathlib.PurePosixPath(other)
    if a.suffix.lower() != b.suffix.lower():
        return 0
    name = 1.0 if a.name.lower() == b.name.lower() else difflib.SequenceMatcher(None, a.stem.lower(), b.stem.lower()).ratio()
    same = sum(x == y for x, y in zip(a.parts[:-1], b.parts[:-1])) / max(len(a.parts) - 1, len(b.parts) - 1, 1)
    near = a.parts[:-1] == b.parts[:-1] or a.parts[:-2] == b.parts[:-2] or len(a.parts) == len(b.parts) and same >= 0.5
    return name * 2 + same if name >= 0.99 or name >= 0.6 and near else 0


def siblings(order, most=3):
    """KI-392: ["~ SIBLINGS ..."]: the three files most like those this order changes, so one of a kind is not mended alone."""
    director = director_of(order)
    if director is None:
        return []
    repo = repo_of(director)
    ours = changed_files(read(order), repo)
    if not ours:
        return []
    best = {}
    for other in scope.repo_files(repo):
        if other not in ours and not other.lower().endswith((".meta", ".md", ".txt", ".lock")):
            score, mine = max((alike(f, other), f) for f in ours[:30])
            folder = str(pathlib.PurePosixPath(other).parent)
            if score >= 1.2 and score > best.get(folder, (0,))[0]:
                best[folder] = (score, other, mine)
    top = sorted(best.values(), key=lambda x: (-x[0], x[1]))[:most]
    if not top:
        return []
    return [f"~ SIBLINGS {pathlib.Path(order).name}: 和這次要改的檔最像的：{'、'.join(f'{o}（像 {m}）' for _, o, m in top)}。「想過」寫一起修還是分開、為什麼；交件寫同類查了哪些"]


def lessons_file(director):
    named = settings(director)[0].get("lessons")
    place = pathlib.Path(director) / (named if isinstance(named, str) else "ANTI_REPEAT_INDEX.md")
    return place if place.is_file() else None


def lessons(path, files=(), about=""):
    """{"rows": [(id, conclusion, foundation, times, why it was picked)], "total", "foundation": [(id, conclusion)], "by": what was looked for}."""
    plan, text = _load("plan_check"), read(path)
    base, times, rows = plan.foundation_ars(text), {}, []
    for head, body in plan.KI.tables(text):
        again = next((n for n, c in enumerate(head) if "再犯" in c), None)
        for _, got in body:
            cells = [plan.plain(c) for c in got]
            if cells and re.fullmatch(r"(?:AR|US)-\d+", cells[0]):
                named = next((n for n, c in enumerate(head) if plan.plain(c) in ("結論", "規則")), 1)
                rows.append((cells[0], cells[min(named, len(cells) - 1)], " ".join(cells[1:])))
                count = cells[again] if again is not None and len(cells) > again else ""
                times[cells[0]] = int(count) if count.isdigit() else 1
    names = {w for f in files for w in (pathlib.PurePosixPath(f).name.lower(), *(p.lower() for p in pathlib.PurePosixPath(f).parts[:-1] if len(p) > 3))}
    want, wholes = concepts(words(about)) if about else {}, [flat(whole) for _, _, whole in rows]
    pairs = {run[n:n + 2] for run in re.findall(r"[\u3400-\u9fff]{2,}", NOISE.sub(" ", about)) for n in range(len(run) - 1)}
    rare = [p for p in sorted(pairs) if 0 < sum(p in w for w in wholes) <= max(1, len(rows) // 25)]  # two characters few entries have say what it is about
    picked = []
    for key, conclusion, whole in rows:
        low, flat_row = whole.lower(), flat(whole)
        hit = next((n for n in sorted(names, key=lambda n: "." not in n) if re.search(rf"(?<![\w-]){re.escape(n)}(?![\w-])", low)), None)
        hit = hit or next((w for w, same in want.items() if any(holds(flat_row, x) for x in same)), None) or next((p for p in rare if p in flat_row), None)
        if hit:
            picked.append((key, conclusion, key in base, times[key], hit))
    picked.sort(key=lambda r: (-(r[3] >= 2), not r[2]))
    return {"rows": picked, "total": len(rows), "foundation": [(k, c) for k, c, _ in rows if k in base], "by": sorted(names)[:8] + list(want)[:8]}


def lesson_lines(found, name="", most=8, foundation=False):
    out = [f"~ LESSONS {name}: 以前的結論對到 {len(found['rows'])} 條（共 {found['total']} 條，用這些找的：{'、'.join(found['by']) or '沒有可以找的字'}）；每條寫「照做」或「這次不照，因為…」"]
    out += [f"  - {k}{'（地基）' if base else ''}{f'（犯過 {n} 次）' if n >= 2 else ''} {said[:160]}（對到：{hit}）" for k, said, base, n, hit in found["rows"][:most]]
    if len(found["rows"]) > most:
        out.append(f"  - 還有 {len(found['rows']) - most} 條：have_it.py lessons")
    if foundation:
        out += [f"  地基 {k} {said}" for k, said in found["foundation"]]
    elif found["foundation"]:
        out.append(f"  地基的共 {len(found['foundation'])} 條，動到派工檢查、先問的六件事、驗收證據、使用者的決定、接續檔、回歸測試時全部看一次：have_it.py lessons --foundation")
    return out


TOLD_MARK, TOLD_CHARS, TOLD_ROW = "【使用者】", 400, 44  # who said it, as the index marks it; characters of the whole text, its last lines too; of one row


AGAIN = "said_again.json"  # {"times": {id: how often he said it}, for a table without the column 再犯次數; "log": [[when, id, where it stood]]}
OFTEN = 8  # rows of a start


def told_rows(director):
    """([(id, what he decided, times, "file:line", (from a file the settings describe, how many rows its table has after it))], [ids of the rest of the index], the index).
    One a newer decision replaced (SUPERSEDED_BY <id>) is not among them. A file the settings describe (have_it.decided) is read by the columns named there."""
    plan, his, rest, seen, index = _load("plan_check"), [], [], set(), lessons_file(director)
    counted = (_seen(pathlib.Path(director) / ".dw_state", AGAIN) or {}).get("times") or {}
    own = [(place_of(director, spec), spec) for spec in described(director)]
    files = [(path, None) for path in (index, pathlib.Path(director) / "DECISION_REGISTER.md") if path and not any(same_place(path, p) for p, _ in own)]
    for path, spec in [*files, *own]:
        for head, body in whole_tables(read(path)):
            names = [plan.plain(c) for c in head]
            for after, (line, got) in zip(range(len(body) - 1, -1, -1), body):
                cells = [plan.plain(c) for c in got]
                cell = lambda *words: next((cells[n] for w in words for n, name in enumerate(names) if name.startswith(w) and n < len(cells) and not cells[n].startswith("<")), "")  # noqa: B023, E731
                exact = lambda word: next((cells[n] for w in several(spec.get(word)) for n, name in enumerate(names) if name == w and n < len(cells) and not cells[n].startswith("<")), "")  # noqa: B023, E731
                key = exact("id") if spec else cells[0] if cells else ""
                if not (key and " " not in key and len(key) <= 24 if spec else re.fullmatch(r"[A-Z]+-\d+", key)) or key in seen or re.search(r"SUPERSEDED_BY\s+[A-Z]+-\d", " ".join(cells)):
                    continue
                if spec:
                    mine = (exact("who") if spec.get("who") else key).startswith(tuple(several(spec.get("his")) or ["\0"]))
                    mine = mine and not exact("state").startswith(tuple(several(spec.get("ended")) or ["\0"]))
                    what = exact("what")
                elif path == index:
                    said, words = cell("規則", "結論"), cell("使用者原話")
                    if not (said or words):
                        continue
                    mine = words or TOLD_MARK in said
                    what = said if words and said else words or "；".join(part.split("【")[0].strip() for part in said.split(TOLD_MARK)[1:])
                    if not mine:
                        rest.append(key)
                else:
                    mine = cell("種類") == "原則" or re.match(r"PO|使用者", cell("DECIDED_BY")) or key.startswith("PO-") and not any(n.startswith(("種類", "DECIDED_BY")) for n in names)
                    what = cell("規則", "PO 原話", "使用者原話", "總監解讀", "決定")
                orig = exact("words") if spec else cell("使用者原話", "PO 原話")
                seen.add(key)
                if mine and what:
                    again = cell("再犯次數")
                    his.append((key, " ".join(what.split()), int(again) if again.isdigit() else int(counted.get(key) or 1), f"{path.name}:{line}", (spec is not None, after),
                                next((found[0] for c in got if (found := re.search(r"\d{4}-\d{2}-\d{2}", c))), ""), " ".join(orig.split()) or " ".join(what.split())))
    return his, rest, index


def whole_tables(text):
    """The tables of a file, each with the rows that stand below it after a blank line or a remark: somebody went on without a new header. As many cells as
    its header has, or they are not taken."""
    ki = _load("plan_check").KI
    tables, lines = [(head, list(rows)) for head, rows in ki.tables(text)], text.splitlines()
    used = {n + 1 for n, line in enumerate(lines) if n + 1 < len(lines) and lines[n + 1].lstrip().startswith("|") and ki.is_rule(ki.cells(lines[n + 1]))}
    used |= {n for _, rows in tables for n, _ in rows}
    for n, line in enumerate(lines, 1):
        if line.lstrip().startswith("|") and n not in used and not ki.is_rule(got := ki.cells(line)):
            above = next((t for t in reversed(tables) if t[1] and t[1][0][0] < n), None)
            if above and len(got) == len(above[0]):
                above[1].append((n, got))
    return tables


def several(value):
    return [value] if isinstance(value, str) else [v for v in value or [] if isinstance(v, str)]


def described(director):
    """The files with his decisions that the settings describe by their columns: have_it.decided."""
    return [spec for spec in settings(director)[0].get("decided") or [] if isinstance(spec, dict) and isinstance(spec.get("file"), str)]


def place_of(director, spec):
    return next((p for p in (pathlib.Path(director) / spec["file"], pathlib.Path(director).parent / spec["file"]) if p.is_file()), pathlib.Path(director) / spec["file"])


def same_place(a, b):
    return os.path.normcase(os.path.abspath(a)) == os.path.normcase(os.path.abspath(b))


def told_unread(director, his):
    """Why nothing comes out of a register that has rows, with the settings that would change it; None when it is read. Columns are looked at, no word."""
    plan, path = _load("plan_check"), pathlib.Path(director) / "DECISION_REGISTER.md"
    named = [place_of(director, spec) for spec in described(director)]
    dead = [p.name for p in named if not any(where.rpartition(":")[0] == p.name for _, _, _, where, *_ in his)]
    if dead:
        return f"~ NOTE director_work.json 的 have_it.decided 寫了 {'、'.join(dead)}，但一條使用者的決定都沒讀到：檔在不在、欄名和表頭一不一樣、his 是不是使用者那幾列的開頭"
    tables = [([plan.plain(c) for c in head], [[plan.plain(c) for c in got] for _, got in body]) for head, body in whole_tables(read(path))] if not named else []
    tables = [(head, rows) for head, body in tables if (rows := [got for got in body if re.fullmatch(r"[A-Z]+-\d+", got[0] if got else "")])]
    read_now = {r[0] for r in his}
    if not tables or any(name.startswith(("種類", "DECIDED_BY")) for head, _ in tables for name in head) or any(got[0] in read_now for _, rows in tables for got in rows):
        return None  # read by its columns, or by the PO- numbers this pack gives his decisions
    longest = [max(range(1, len(head)), key=lambda n: sum(len(r[n]) for r in rows if n < len(r))) for head, rows in tables if len(head) > 1]
    what = list(dict.fromkeys(head[n] for (head, _), n in zip([t for t in tables if len(t[0]) > 1], longest)))
    kinds = list(dict.fromkeys(r[0].split("-")[0] for _, rows in tables for r in rows))
    text = json.dumps({"have_it": {"decided": [{"file": path.name, "id": tables[0][0][0], "what": what[:4], "his": ["<使用者決定的編號開頭>"]}]}}, ensure_ascii=False)
    return (f"~ NOTE {path.name} 有 {sum(len(rows) for _, rows in tables)} 條，看不出哪些是使用者定的（沒有「種類」或 DECIDED_BY 欄），開場不會給。把這段併進 director_work.json："
            f"{text}　what 是寫他決定了什麼的欄，這裡挑的是字最多的，不對就換（欄名：{'、'.join(dict.fromkeys(n for head, _ in tables for n in head))[:120]}）；his 改成使用者那幾列的編號開頭（這份有 {'、'.join(kinds[:6])}）；有「誰說的」欄就加 \"who\": 欄名，his 改寫那一欄的開頭；有狀態欄就加 \"state\": 欄名、\"ended\": [作廢的寫法]")


def told_pick(his, rest, index, only=None, chars=TOLD_CHARS, row=TOLD_ROW):
    """(the list as the model gets it or None, [the rows that did not fit]). ONLY: the ids that are new or changed since. All of the text is within CHARS (6.1.0, KI-542:
    400, and OFTEN rows: the ones about the work at hand are shown when it is at hand, so a start holds the principles only). What he said twice goes first,
    then what stands last in its table. The rows of a file the settings describe come after: nobody marked there what holds for good. REST, INDEX: found out, not said by him."""
    rows = [r for r in his if only is None or r[0] in only]
    if not rows:
        return None, []
    head = ("使用者的常用原則" if only is None else "使用者剛定或剛改的") + "（要改就引他後來的話）："
    room, kept = chars - len(head) - 1, []
    for r in sorted(rows, key=lambda r: (-r[2] if r[2] >= 2 else 0, r[4])):
        line = told_line(r, row)
        if len(kept) == OFTEN and row == TOLD_ROW or len(line) + 1 > room - (62 if len(kept) + 1 < len(rows) else 0):
            break
        kept.append((r[0], line))
        room -= len(line) + 1
    over = [r for r in rows if r[0] not in [k for k, _ in kept]]
    end = [f"另有 {len(over)} 條：dw.py have \"要做的事\""] if over else []
    return "\n".join([head, *(line for _, line in kept), *end]), over


def told_line(r, row=TOLD_ROW):
    key, what, times = r[:3]
    return f"{key}{f'（講過 {times} 次）' if times >= 2 else ''} {what if len(what) <= row else what[:row] + '…'}"


def about_of(text):
    """What an order is about: its title, the bold line under it and what its first part says."""
    why = re.search(r"(?ms)^\*\*1\.[^\n]*\n(.*?)(?=^\*\*\d\.|^---|^#|\Z)", text)
    return "。".join([*head(text), why.group(1) if why else ""])


def order_lessons(order):
    """KI-420: what was found out before about the files and the subject of this order. A project with no index is told once per order."""
    director = director_of(order)
    if director is None:
        return []
    path = lessons_file(director)
    if path is None:
        return ["~ NOTE NOT_CHECKED 以前的結論：這個專案沒有 ANTI_REPEAT_INDEX.md（templates/ 有範本），沒有東西可以對"]
    text = read(order)
    found = lessons(path, changed_files(text, repo_of(director)), about_of(text))
    if not found["total"]:  # an empty table is no clean result: new, or the old one is somewhere else
        return [f"~ NOTE NOT_CHECKED 以前的結論：{path.name} 還是空的，沒有東西可以對；這個專案以前有記過的話，先把那一份找回來"]
    return lesson_lines(found, pathlib.Path(order).name)


DECIDED = re.compile(r"(?<![\w-])(?:DD|PO|OD|CH|RULE)-\d+(?![\w-])")


def decided_words(director):
    """{decision id: the row of the register, without its id}: the first table row that begins with the id."""
    out = {}
    for path in [pathlib.Path(director) / "DECISION_REGISTER.md", *sorted(pathlib.Path(director).glob("*DECISION*.md"))]:
        for line in read(path).splitlines() if path.is_file() else []:
            cells = [c.strip(" *`") for c in line.strip().strip("|").split("|")]
            if line.lstrip().startswith("|") and len(cells) > 1 and DECIDED.fullmatch(cells[0]):
                out.setdefault(cells[0], "｜".join(c for c in cells[1:] if c and c not in "-—"))
    return out


def decisions(files, director, most=12):
    """["~ DECISION file:line ..."]: each line that names a decision beside what the register has of it, so whoever reads sees when they differ."""
    said, out, seen = decided_words(director), [], set()
    for path in files:
        path = pathlib.Path(path)
        try:
            text = path.read_text(encoding="utf-8-sig") if path.stat().st_size <= RECORD_LIMIT else ""
        except (OSError, UnicodeError):
            continue
        for n, line in enumerate(text.splitlines(), 1):
            for key in dict.fromkeys(DECIDED.findall(re.sub(r"<[^<>]*>", "", line) if path.suffix.lower() == ".md" else line)):  # not a blank of a template
                if (key, line.strip()) in seen:
                    continue
                seen.add((key, line.strip()))
                out.append(f"~ DECISION {path.name}:{n} 寫「{line.strip()[:120]}」；{key} 當時的紀錄：" + (f"「{said[key][:240]}」" if key in said else "決策登記表裡沒有這一條"))
    return out[:most] + ([f"~ DECISION 還有 {len(out) - most} 處：have_it.py decisions <檔案>"] if len(out) > most else [])


def order_decisions(order):
    director = director_of(order)
    if director is None:
        return []
    repo = repo_of(director)
    lines = decisions([order, *(pathlib.Path(repo) / f for f in changed_files(read(order), repo))], director)
    return lines + (["  引用的內容和當時的紀錄不合，先改對再派；看不懂就問使用者"] if lines else [])


def main(argv=None):
    sys.stdout.reconfigure(encoding="utf-8")
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("action", choices=("find", "order", "stopped", "siblings", "lessons", "decisions", "told", "again"))
    ap.add_argument("what", nargs="*", help="words (find) or order files (order, stopped)")
    ap.add_argument("--director", help="the DIRECTOR folder (default: DIRECTOR/ here, when there is one)")
    ap.add_argument("--repo", help="the project folder (default: the folder above DIRECTOR, else the current one)")
    ap.add_argument("--max", type=int, default=8, help="results shown per group (default 8)")
    ap.add_argument("--files", nargs="+", default=[], help="lessons: the files that will change")
    ap.add_argument("--about", default="", help="lessons: what the work is about (a plan with no files yet: its kind, and what part of the foundation it touches)")
    ap.add_argument("--foundation", action="store_true", help="lessons: every entry of the foundation too")
    a = ap.parse_args(argv)
    director = pathlib.Path(a.director) if a.director else pathlib.Path("DIRECTOR") if pathlib.Path("DIRECTOR").is_dir() else None
    if a.director and not director.is_dir():
        print(f"HAVE_IT: NOT_RUN no folder {director}")
        return 2
    if a.action == "again":  # 6.1.0 (KI-542)
        times = said_again(director, a.what[0]) if director and a.what else None
        print(f"SAID_AGAIN {a.what[0]} times={times}" + ("：以後每次開場排最前面" if times >= 2 else "") if times else "SAID_AGAIN: NOT_RUN 要寫他那一條的編號（have_it.py told 列得出來）")
        return 0 if times else 2
    if a.action == "told":
        his, rest, index = told_rows(director) if director else ([], [], None)
        print(told_pick(his, rest, index, chars=10 ** 9, row=10 ** 9)[0] or f"沒有標明使用者定過的事：索引裡 {len(rest)} 條都沒標是誰說的，他定的在結論前面寫 {TOLD_MARK}")
        return 0
    if a.action in ("siblings", "decisions", "lessons"):
        home = director or next((d for d in map(director_of, a.what) if d), None)
        index = lessons_file(home) if home and a.action == "lessons" else None
        if a.action == "siblings":
            lines = [line for order in a.what for line in siblings(order)] or ["沒有找到像的檔（或工單沒有寫到現有的檔）"]
        elif home is None or a.action == "lessons" and index is None:
            print("HAVE_IT: NOT_RUN " + ("no DIRECTOR folder" if home is None else "這個專案沒有 ANTI_REPEAT_INDEX.md"))
            return 2
        elif a.action == "decisions":
            lines = decisions(a.what, home, 200) or ["這些檔沒有引用決定編號"]
        else:
            files = a.files + [f for order in a.what for f in changed_files(read(order), repo_of(home))]
            lines = lesson_lines(lessons(index, files, "。".join([a.about, *(about_of(read(o)) for o in a.what)])), index.name, 200, a.foundation)
        print("\n".join(lines))
        return 0
    if a.action == "stopped":
        rows = project_lines(director) if director else []
        said = stopped_work(director, rows) if director else []
        for path in a.what:
            home = director or director_of(path)
            said += stopped_work(home, [(f"{pathlib.Path(path).name} {w}", l) for w, l in order_lines(read(path))], order=True) if home else []
        print("\n".join(said + [f"STOPPED_WORK: {'WARN' if said else 'OK'} rows={len(rows)} orders={len(a.what)} warnings={len(said)}"]))
        return 0
    asked = a.what if a.action == "find" else words("。".join("。".join(head(read(p))) for p in a.what))
    if not asked:
        print("HAVE_IT: NOT_RUN no word to look for")
        return 2
    result = look(asked, director or (director_of(a.what[0]) if a.action == "order" else None), a.repo, a.max,
                  skip=a.what if a.action == "order" else ())
    print("\n".join(result["lines"] + result["scope"]))
    if not result["found"]:  # KI-404: another word for the same thing is not found; whether it is the same thing the Director reads
        print(f"~ 只找了這些字：{'、'.join(asked[:12])}。同一件事可能用別的說法，換個字再用 find 找一次")
    print(f"HAVE_IT: {'BROKEN' if result['broken'] else 'FOUND' if result['found'] else 'NONE'} found={result['found']}")
    return 1 if result["broken"] else 0


if __name__ == "__main__":
    sys.exit(_load("_runtime").within(main))

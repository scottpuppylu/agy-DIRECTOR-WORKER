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
import datetime
import difflib
import importlib.util
import json
import os
import pathlib
import re
import subprocess
import sys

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
REMOVES = re.compile(r"移除|刪除|刪掉|拿掉|清掉|清除|下架|關閉|停用|停做|不做|不含|不包含|排除|禁止|不用|不要|已停|\b(?:remov\w+|delet\w+|drop\w*|disabl\w+|retir\w+|exclud\w+|without|not? longer|forbidden|stopped)\b", re.I)
CLOSED = re.compile(r"[\s*`✅]*已?(?:取消|被取代|done\b|完成|SUPERSEDED|closed)", re.I)  # KI-404: how a cell begins; 未完成 is not closed
RECORD_LIMIT = 4_000_000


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
    files = scope.repo_files(repo)
    outside, extra = [], []
    for root in conf.get("roots") if isinstance(conf.get("roots"), list) else []:
        place = pathlib.Path(root) if pathlib.Path(root).is_absolute() else (director or repo) / root
        if place.is_dir():
            extra += [f"{root}/{p}" for p in scope.walk(place)]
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
    records = _load("_runtime").not_dw(records, director) if director else []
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
    return {"lines": out, "found": total, "broken": broken, "words": list(want),
            "scope": scope.lines("HAVE_IT", [(len(plain), "個檔案"), (len(only), "個未併入分支上的檔案"), (len(names), "條分支"),
                                             (len(records), "份紀錄")], outside, empty_ok=new)}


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
    """WARN lines: rows [(where, line)] that name something the user stopped."""
    stopped, out = stopped_words(read(pathlib.Path(director) / "DECISION_REGISTER.md")), []
    lines, told = [(where, line, flat(line)) for where, line in rows] if stopped else [], []
    if order:  # an order that takes the stopped thing out names it in its title, and its files in SCOPE
        gone = [text for _, line, text in lines if REMOVES.search(line)]
        stopped = {word: v for word, v in stopped.items() if not any(holds(text, w) for text in gone for w in v[1])}
    for where, line, text in lines:
        if REMOVES.search(line):
            continue
        for word, (row, group) in stopped.items():
            if group not in told and holds(text, word):
                told += [group] if order else []
                out.append(f"WARN STOPPED_WORK {where}「{line.strip()[:50]}」對到使用者停做的「{word}」（{row}）：不要做；"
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


TOLD_MARK, TOLD_CHARS, TOLD_ROW = "【使用者】", 2400, 200  # who said it, as the index marks it; characters of the whole text, its last lines too; of one row


def told_rows(director):
    """([(id, what he decided, times, "file:line", (from a file the settings describe, how many rows its table has after it))], [ids of the rest of the index], the index).
    One a newer decision replaced (SUPERSEDED_BY <id>) is not among them. A file the settings describe (have_it.decided) is read by the columns named there."""
    plan, his, rest, seen, index = _load("plan_check"), [], [], set(), lessons_file(director)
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
                    mine = cell("種類") == "原則" or re.match(r"PO|使用者", cell("DECIDED_BY"))
                    what = cell("規則", "PO 原話", "使用者原話", "總監解讀")
                seen.add(key)
                if mine and what:
                    again = cell("再犯次數")
                    his.append((key, " ".join(what.split()), int(again) if again.isdigit() else 1, f"{path.name}:{line}", (spec is not None, after)))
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
    if not tables or any(name.startswith(("種類", "DECIDED_BY")) for head, _ in tables for name in head):
        return None
    longest = [max(range(1, len(head)), key=lambda n: sum(len(r[n]) for r in rows if n < len(r))) for head, rows in tables if len(head) > 1]
    what = list(dict.fromkeys(head[n] for (head, _), n in zip([t for t in tables if len(t[0]) > 1], longest)))
    kinds = list(dict.fromkeys(r[0].split("-")[0] for _, rows in tables for r in rows))
    text = json.dumps({"have_it": {"decided": [{"file": path.name, "id": tables[0][0][0], "what": what[:4], "his": ["<使用者決定的編號開頭>"]}]}}, ensure_ascii=False)
    return (f"~ NOTE {path.name} 有 {sum(len(rows) for _, rows in tables)} 條，看不出哪些是使用者定的（沒有「種類」或 DECIDED_BY 欄），開場不會給。把這段併進 director_work.json："
            f"{text}　what 是寫他決定了什麼的欄，這裡挑的是字最多的，不對就換（欄名：{'、'.join(dict.fromkeys(n for head, _ in tables for n in head))[:120]}）；his 改成使用者那幾列的編號開頭（這份有 {'、'.join(kinds[:6])}）；有「誰說的」欄就加 \"who\": 欄名，his 改寫那一欄的開頭；有狀態欄就加 \"state\": 欄名、\"ended\": [作廢的寫法]")


def told_pick(his, rest, index, only=None, chars=TOLD_CHARS, row=TOLD_ROW):
    """(the list as the model gets it or None, [the rows that did not fit]). ONLY: the ids that are new or changed since. All of the text is within CHARS.
    What he said twice goes first, then what stands last in its table: a register grows at its end. The rows of a file the settings describe come after: nobody
    marked there what holds for good and what was for once. The wording is the one that was measured (KI-511)."""
    rows = [r for r in his if only is None or r[0] in only]
    if not rows:
        return None, []
    head = "使用者定過、糾正過的事" + ("" if only is None else "（這幾條剛加或剛改）") + "，動手前對一次；有關就照做，要改就引他後來說的哪一句："
    end = [f"另有 {len(rest)} 條查明過的（不是使用者說的），動到哪一塊就先看 {index.name} 的「範圍」欄"] if rest and only is None else []

    def fit(room):
        kept = set()
        for r in sorted(rows, key=lambda r: (r[2] < 2, r[4])):
            room -= len(told_line(r, row)) + 1
            if room < 0:  # a short one further down does not go before it
                break
            kept.add(r[0])
        return kept
    room = chars - len(head) - sum(len(line) + 1 for line in end)
    kept = fit(room)
    over = [r for r in rows if r[0] not in kept]
    if over:
        run = f'python -I -X utf8 "{pathlib.Path(__file__).resolve().as_posix()}" told'
        kept = fit(room - 80 - len(run))  # the line that says so
        over = [r for r in rows if r[0] not in kept]
        end.insert(0, f"~ 還有 {len(over)} 條放不下，一樣算數：動手前跑 {run}")
    return "\n".join([head, *(told_line(r, row) for r in sorted(rows, key=lambda r: r[2] < 2) if r[0] in kept), *end]), over


def told_line(r, row=TOLD_ROW):
    key, what, times, where = r[:4]
    return f"{key}{f'（犯過 {times} 次）' if times >= 2 else ''} {what if len(what) <= row else what[:row] + f'…（沒寫完，全文在 {where}）'}"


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
    ap.add_argument("action", choices=("find", "order", "stopped", "siblings", "lessons", "decisions", "told"))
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
    sys.exit(main())

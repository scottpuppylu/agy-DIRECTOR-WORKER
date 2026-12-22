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

Last line HAVE_IT: FOUND|NONE|BROKEN or STOPPED_WORK: WARN|OK. Exit 0; 1 for BROKEN; 2 when it cannot run.
"""
import argparse
import datetime
import importlib.util
import json
import pathlib
import re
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
CLOSED = re.compile(r"取消|被取代|\bdone\b|完成|SUPERSEDED|closed", re.I)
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
    return bool(re.search(rf"(?m)^(?:[^|`\n]*\|[ \t]*)?DISPATCH[ \t]+{re.escape(pathlib.Path(order).stem)}(?:\.md)?(?=[\s|]|$)",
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
        if re.match(r"\s*\|\s*TODO-\d+", line) and not CLOSED.search("|".join(line.split("|")[6:])):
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


def order_notes(path, text=None):
    """What gate_check.py --order and dispatch_check.py --order say about one order file: [WARN ...]. Never raises."""
    try:
        text = read(path) if text is None else text
        director = director_of(path)
        if director is None:
            return []
        why = None if dispatched(director, path) else missing(text, repo_of(director))
        return ([f"WARN HAVE_IT_MISSING: {why}"] if why else []) \
            + stopped_work(director, order_lines(text), order=True)
    except Exception:  # noqa: BLE001 - a reminder that cannot be made never stops an order
        return []


def main(argv=None):
    sys.stdout.reconfigure(encoding="utf-8")
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("action", choices=("find", "order", "stopped"))
    ap.add_argument("what", nargs="*", help="words (find) or order files (order, stopped)")
    ap.add_argument("--director", help="the DIRECTOR folder (default: DIRECTOR/ here, when there is one)")
    ap.add_argument("--repo", help="the project folder (default: the folder above DIRECTOR, else the current one)")
    ap.add_argument("--max", type=int, default=8, help="results shown per group (default 8)")
    a = ap.parse_args(argv)
    director = pathlib.Path(a.director) if a.director else pathlib.Path("DIRECTOR") if pathlib.Path("DIRECTOR").is_dir() else None
    if a.director and not director.is_dir():
        print(f"HAVE_IT: NOT_RUN no folder {director}")
        return 2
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
    print(f"HAVE_IT: {'BROKEN' if result['broken'] else 'FOUND' if result['found'] else 'NONE'} found={result['found']}")
    return 1 if result["broken"] else 0


if __name__ == "__main__":
    sys.exit(main())

#!/usr/bin/env python3
"""migrate_check.py - 5.1.0 (KI-332): what an older project still writes in a form the installed tools read differently.

  python -I -X utf8 tools/migrate_check.py --project <folder>            # reads only: every item and how to change it
  python -I -X utf8 tools/migrate_check.py --project <folder> --write    # backs up, then changes the `auto` items
  python -I -X utf8 tools/migrate_check.py --project <folder> --answer window=change --answer danger:D03=keep --words "HIS SENTENCE"

Read: the project's director folder (the folder of director_work.json, else <project>/DIRECTOR), its rule files and
orders/. One line per item, `~ <KIND> [auto|manual] <file>:<line> <what>` and `  -> <how to change it>`:

  SCOPE_BARE     an entry of an order's SCOPE / FORBIDDEN / REQUIRED_CHANGES with no slash. Before 5.1.0 it meant the top
                 folder only, now any folder, as in gitignore (KI-314). 6.0.0: listed only in a project that had an
                 older version than 5.1.0 (the backups of tools/ and the rule files say so); a finished order, and one
                 written since DW 6 came, is left alone. auto: `x.py` becomes `/x.py`, the old meaning;
                 write `**/x.py` yourself where any folder is right. manual: an order that was dispatched (a change is a new
                 REVISION) or has a line in DIRECTOR_LOG.md or a review; every order when it is not known which
                 version the project had; protected_tests in director_work.json
  OLD_VERSION    a rule file that still names another version of the rule pack (the lines install.py lists, KI-308).
                 auto: the one version on an undated line becomes the installed one. manual: a line with a date or with
                 several versions (it may be history). At most 20 lines a run: run again after --write
  STATE_MISSING  a line or section the templates have and the file lacks: DIRECTOR_STATE.md (UPDATED, PO_PAGE_URL,
                 PO_PAGE_PINNED, three sections), RESUME_STATE.md (PROGRESS, DOING, NEXT_STEP, COMMS on top, UPDATED).
                 auto: added with the mark `<待填：migrate_check>`; what belongs there is never made up
  TODO_FORMAT    the todo list stop_gate.py reads (runtime.stop_gate.todo_file, todo_heading). auto: no such section:
                 a section headed 待辦 / to-do gets the heading's word, else an empty section is added; a section of
                 plain `- x` lines becomes `- [ ] x` (`- [x] x` for ✅, ~~x~~). manual: a plain line beside `- [ ]`
                 lines (a note or an item?), a second `- [ ]` in one line
  TO_FILL        a mark of an earlier --write nobody filled in yet (manual)
  CONFIG         what setup_check.py says about director_work.json (manual)
  SPEC_GATE      6.0.0 (KI-461): tools_not_used says this project does without the spec gate. The gate hook of a platform does not read
                 that and goes on stopping (manual; not said where there is no platform part, or one without hooks)
  ASK_USER       6.0.0 (KI-360, KI-422): what only the user decides, all in one question: the 250000 an older DW wrote as
                 the compaction threshold, every check his director_work.json has switched off, and whether the check
                 before a stop is to be wired (stop_gate; asked once). Nothing of it is
                 changed by --write. No answer: it stays as he has it. install.py prints the same list once, at the
                 upgrade, and keeps it in UPGRADES.md of the director folder; --answer KEY=keep|change writes his answer
                 there with his words, and `change` also changes director_work.json (backup first)

--write first copies every file it changes to <director folder>/migrate_backup/<time>/ and compares the copy; a copy that
is not identical stops the run before anything is changed. Line endings and everything else in a file stay. A second
--write finds nothing to change, writes nothing and makes no backup. A file that is not UTF-8 is named and left alone.
Only a report: exit 0 also when items are left; 2 = the project or its config cannot be read, or the backup failed.
Last line: `MIGRATE: OK|LISTED|WRITTEN items=<n> auto=<n> manual=<n> changed_files=<n>`.
"""
import argparse
import difflib
import importlib.util
import json
import pathlib
import re
import sys
import time

HERE = pathlib.Path(__file__).resolve().parent
MARK = "<待填：migrate_check>"
BACKUP = "migrate_backup"
HEADER = ("PROGRESS", "DOING", "NEXT_STEP", "COMMS")
STATE_LINES = ("UPDATED", "PO_PAGE_URL", "PO_PAGE_PINNED")
STATE_SECTIONS = ("專案概況", "各工作線狀態", "下一步")
LISTS = ("SCOPE", "FORBIDDEN", "REQUIRED_CHANGES")
TODO_WORDS = re.compile(r"待辦|待办|to-?do", re.I)
DATE = re.compile(r"\d{4}-\d{2}-\d{2}")
STOP_KEY, STOP_CONFIG = "stop_gate", "stop_gate_hook"  # 6.0.0 (KI-405)
PLAIN = re.compile(r"^[-*] +(?!\[[^\]]?\])(?P<text>\S.*?)\s*$")
DONE = re.compile(r"^(?:✅|✔️?|☑️?|\[?done\]?[:：]?\s)\s*|^~~(?P<struck>.+)~~$", re.I)


def tool(name):
    spec = importlib.util.spec_from_file_location(f"dw_migrate_{name}", HERE / f"{name}.py")
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


class Files:
    """The texts as they will be after the auto items; nothing is written before save()."""

    def __init__(self, root):
        self.root, self.texts, self.was, self.items = root, {}, {}, []

    def read(self, path):
        """The text with LF line ends, None when it is not there or not UTF-8."""
        path = pathlib.Path(path).resolve()
        if path not in self.texts:
            try:
                raw = path.read_bytes() if path.is_file() else None
                text = None if raw is None else raw.decode("utf-8")
            except (OSError, UnicodeDecodeError) as error:
                raw, text = None, None
                print(f"~ NOTE {self.name(path)}: not read ({type(error).__name__}), left alone")
            self.was[path] = raw
            self.texts[path] = None if text is None else text.lstrip("\ufeff").replace("\r\n", "\n")
        return self.texts[path]

    def change(self, path, lines):
        self.texts[pathlib.Path(path).resolve()] = "\n".join(lines)

    def name(self, path):
        path = pathlib.Path(path).resolve()
        return path.relative_to(self.root).as_posix() if self.root in path.parents else path.as_posix()

    def item(self, kind, auto, path, line, what, how):
        where = self.name(path) + (f":{line}" if line else "")
        self.items.append((kind, auto, where, what, how))

    def changed(self):
        """{path: new bytes} of the files whose text differs; an untouched line keeps its own line end."""
        out = {}
        for path, text in self.texts.items():
            raw = self.was[path]
            if text is None or raw is None:
                continue
            old = raw.decode("utf-8")
            before, after = old.lstrip("\ufeff").split("\n"), text.split("\n")
            bare = [line[:-1] if line.endswith("\r") else line for line in before]
            if bare == after:
                continue
            end, lines = "\r" if old.count("\r\n") * 2 > old.count("\n") else "", []
            for kind, i, j, k, m in difflib.SequenceMatcher(None, bare, after, False).get_opcodes():
                lines += before[i:j] if kind == "equal" else [
                    line + (before[i + n][len(bare[i + n]):] if j - i == m - k and i + n < len(before) - 1 else end)
                    for n, line in enumerate(after[k:m])]
                if kind == "equal" and j == len(before) and m < len(after):
                    lines[-1] += end  # was the last one, without a line end
            if lines[-1].endswith("\r"):  # the last one has no line end
                lines[-1] = lines[-1][:-1]
            out[path] = ("\ufeff" * old.startswith("\ufeff") + "\n".join(lines)).encode("utf-8")
        return out


ANY_FOLDER = (5, 1, 0)  # since this version an entry with no slash means any folder (KI-314)


def meant_top(director, install):
    """Did an entry with no slash mean the top folder when this project's orders were written? True: only versions before ANY_FOLDER
    are known here; False: only later ones; None: both, or none is known. Read: the backups of tools/ and what the rule files say."""
    key, said = tool("_common").version_key, [version for version, _ in install.backups_of(director / "tools")]
    for found in install.old_versions(director / "tools", "0.0.0"):
        hit = re.match(r"~ OLD_VERSION .+:\d+ says (.+), the tools are ", found)
        said += hit[1].split(", ") if hit and install.NOT_SURE not in found else []
    old = {k[:3] < ANY_FOLDER for k in map(key, said) if k and k[:3] < (6, 0, 0)}
    return old.pop() if len(old) == 1 else None


def told_of(names, log, director):
    """"done" / "sent" / "" for an order: a line of the log or a review says so."""
    word = "|".join(map(re.escape, sorted(names, key=len, reverse=True)))
    if not word:
        return ""
    if re.search(rf"(?mi)(?:\b(?:DONE|CLOSED)[ \t]+(?:{word})|(?<![\w-])(?:{word})[ \t]+(?:PASS|DONE|CLOSED|完成|已完成|結案|已結案))(?![\w-])", log):
        return "done"
    reviews = (p.name for p in (director / "reviews").rglob("*") if p.is_file()) if (director / "reviews").is_dir() else ()
    return "sent" if any(re.search(rf"(?i)(?<![\w-])(?:{word})(?!\d)", text) for text in (log, *reviews)) else ""


def scope_items(files, director, dispatched, gate, install):
    """KI-314: list entries with no slash in the orders."""
    top, log = meant_top(director, install), files.read(director / "DIRECTOR_LOG.md") or ""
    if top is False:
        return
    about_files = tool("scope_check").names_files
    for path in sorted((director / "orders").rglob("*.md")):
        text = files.read(path)
        if text is None:
            continue
        names = {name.upper() for name in gate.order_ids(text, path)}
        told = told_of(names, log, director)
        if told == "done" or tool("_runtime").order_age(path, director / "tools") == "new":
            continue
        sent = names & dispatched or told
        lines, inside = text.split("\n"), False
        for n, line in enumerate(lines):
            if re.fullmatch(rf"\s*(?:{'|'.join(LISTS)})\s*[:：]\s*", line):
                inside = True
                continue
            entry = re.match(r"(\s*-\s+`?)([^`#\s][^`#]*?)(`?(?:\s+#.*|\s*（[^（）]*）)?\s*)$", line) if inside else None
            inside = inside and bool(re.match(r"\s*-\s+", line))
            if not entry or re.search(r"[/\\<>]", entry[2]) or entry[2] in ("NONE", "無", "*", "**", ".") or not about_files(entry[2]):
                continue
            how = f"write `/{entry[2]}` (the top folder only, what it meant before) or `**/{entry[2]}` (any folder)"
            if sent:
                files.item("SCOPE_BARE", False, path, n + 1, f"{entry[2]} now matches in any folder",
                           f"{how}; the order was dispatched, so change it only with a new REVISION")
            elif top is None:
                files.item("SCOPE_BARE", False, path, n + 1, f"{entry[2]} now matches in any folder",
                           f"{how}, only if the order was written with DW before 5.1.0: which version this project had then is not known, so nothing is changed")
            else:
                files.item("SCOPE_BARE", True, path, n + 1, f"{entry[2]} now matches in any folder", how)
                lines[n] = f"{entry[1]}/{entry[2]}{entry[3]}"
        files.change(path, lines)


def version_items(files, director, install):
    """KI-308: rule files that name another version of the pack than the tools'."""
    record = install.read_record(HERE) if (HERE / "INSTALL_MANIFEST.json").is_file() else None
    own = (record or {}).get("version")
    if not own and (HERE.parent / "VERSION").is_file():
        own = (HERE.parent / "VERSION").read_text(encoding="utf-8-sig").strip()
    if not own:
        print("~ NOTE the version of these tools is not known (no INSTALL_MANIFEST.json or VERSION): OLD_VERSION not checked")
        return
    for found in install.old_versions(director / "tools", own):
        hit = re.match(r"~ OLD_VERSION (.+):(\d+) says (.+), the tools are ", found)
        if not hit:
            print(found)
            continue
        path, n, says = hit[1], int(hit[2]), hit[3].split(", ")
        text = files.read(path)
        if text is None:
            continue
        lines = text.split("\n")
        auto = install.NOT_SURE not in found and len(says) == 1 and not DATE.search(lines[n - 1]) and len(install.VERSION_WORD.findall(lines[n - 1])) == 1
        files.item("OLD_VERSION", auto, path, n, f"says {', '.join(says)}, the tools are {own}", f"write {own}"
                   + ("" if auto else f", unless it is not the pack's version {install.NOT_SURE}" if install.NOT_SURE in found
                      else ", unless the line is history (it has a date or several versions)"))
        if auto:
            lines[n - 1] = install.VERSION_WORD.sub(lambda m: m[0][:1].strip("0123456789") + own, lines[n - 1])  # `v` stays
            files.change(path, lines)


def state_items(files, director):
    """Lines and sections of templates/DIRECTOR_FILES.md and templates/RESUME_STATE.md that a state file lacks."""
    path = director / "DIRECTOR_STATE.md"
    text = files.read(path)
    if text is not None:
        lines = text.split("\n")
        at = 1 + next((n for n, line in enumerate(lines) if line.startswith("# ")), -1)
        no_page = any(re.match(r"\s*PO_PAGE_URL\s*[:：]\s*NONE\b", line) for line in lines)  # no page: nothing to pin (setup_check.py)
        for key in STATE_LINES[:2] if no_page else STATE_LINES:
            here = next((n for n, line in enumerate(lines) if re.match(rf"\s*{key}\s*[:：]", line)), None)
            if here is None:
                files.item("STATE_MISSING", True, path, None, f"no `{key}:` line", f"add `{key}: {MARK}` under the title")
                lines.insert(at, f"{key}: {MARK}")
            at = (at if here is None else max(at - 1, here)) + 1
        for head in STATE_SECTIONS:
            if not any(re.match(r"#+\s", line) and head in line for line in lines):
                files.item("STATE_MISSING", True, path, None, f"no `## {head}` section", f"add `## {head}` at the end")
                lines = [*("\n".join(lines).rstrip("\n").split("\n")), "", f"## {head}", MARK, ""]
        files.change(path, lines)
    for path in sorted(p for p in director.rglob("RESUME_STATE.md") if BACKUP not in p.parts):
        text = files.read(path)
        if text is None:
            continue
        lines, at = text.split("\n"), 0  # at: where the next header line belongs
        for n, key in enumerate(HEADER):
            here = next((i for i, line in enumerate(lines) if re.match(rf"{key}\s*:", line)), None)
            if here is None:
                files.item("STATE_MISSING", True, path, None, f"no `{key}:` line on top", f"add `{key}: {MARK}` as line {n + 1}")
                lines.insert(at, f"{key}: {MARK}")
            elif any(line.strip() for line in lines[at:here]) or here < at:
                alone = here > at and not (lines[here + 1:here + 2] and lines[here + 1].strip()
                                           and not re.match(r"#|[A-Z][A-Z_ /]*\s*:", lines[here + 1]))
                files.item("STATE_MISSING", alone, path, here + 1, f"`{key}:` is not line {n + 1}", f"move it to line {n + 1}"
                           + ("" if alone else " with the lines that belong to it"))
                if not alone:
                    continue
                lines.insert(at, lines.pop(here))
            else:
                at = here
            at += 1
        if not any(re.match(r"UPDATED\s*:", line) for line in lines):
            files.item("STATE_MISSING", True, path, None, "no `UPDATED:` line", f"add `UPDATED: {MARK}` under the four lines")
            lines.insert(at, f"UPDATED: {MARK}")
        files.change(path, lines)


def todo_items(files, config, gate):
    """The section stop_gate.py reads at the end of a turn."""
    settings, base = gate.rt.load_runtime(str(config) if config else None)
    todo = settings["stop_gate"]
    if todo.get("todo_json"):
        return
    path, heading = gate.rt.at(base if config else files.root, todo["todo_file"]), todo["todo_heading"]
    text = files.read(path) if path else None
    if text is None:
        return
    lines = text.split("\n")
    heads = [n for n, line in enumerate(lines) if line.startswith("#")]
    if not any(heading.lower() in lines[n].lower() for n in heads):
        near = next((n for n in heads if TODO_WORDS.search(lines[n])), None)
        what = f"no `{heading}` heading: stop_gate.py cannot read the todo list"
        if near is not None:
            files.item("TODO_FORMAT", True, path, near + 1, what, f"write `{heading}` into the heading `{lines[near]}`")
            lines[near] = re.sub(r"^(#+)\s*", lambda m: f"{m[1]} {heading} ", lines[near])
        else:
            there = "、".join(lines[n].lstrip("# ").strip()[:24] for n in heads[:12])  # KI-404: whatever the project calls its list
            files.item("TODO_FORMAT", True, path, None, what, f"add `## {heading}`, one `- [ ] item owner=<order> due=<date>` a line"
                       + (f"；檔裡有這些段落，待辦在哪一段請自己看：{there}" if there else ""))
            lines = [*("\n".join(lines).rstrip("\n").split("\n")), "", f"## {heading}",
                     f"- [ ] {MARK} 把還沒做完的事逐件寫成一行 `- [ ] <待辦> owner=<工單> due=<日期>`，再刪掉這一行", ""]
    inside, fence, section = False, False, []
    for n, line in enumerate(lines):
        fence ^= line.lstrip().startswith("```")
        if line.startswith("#") and not fence:
            inside = heading.lower() in line.lower()
        elif inside and not fence:
            section.append(n)
    boxes = [n for n in section if gate.CHECKBOX.match(lines[n])]
    for n in section:
        hit = PLAIN.match(lines[n])
        if hit and boxes:
            files.item("TODO_FORMAT", False, path, n + 1, f"a plain line beside `- [ ]` lines is not read: {hit['text'][:60]}",
                       "an item: write `- [ ] ...`; a note: leave it")
        elif hit:
            done = DONE.match(hit["text"])
            said = hit["text"] if not done else done["struck"] or hit["text"][done.end():]
            files.item("TODO_FORMAT", True, path, n + 1, f"not a `- [ ]` line, so not read: {hit['text'][:60]}",
                       f"write `- [{'x' if done else ' '}] {said[:60]}`")
            lines[n] = f"- [{'x' if done else ' '}] {said}"
    for line in gate.inline_boxes("\n".join(lines), heading):
        files.item("TODO_FORMAT", False, path, None, f"a second `- [ ]` in one line is not read: {line[:80]}",
                   "give each item its own line")
    files.change(path, lines)


def spec_gate_item(files, config, text):
    """KI-461: a project that decided against the spec gate is stopped by it again after an upgrade, down to writing an order."""
    info = tool("variant_info")
    try:
        said = json.loads(text or "").get("tools_not_used")
    except (ValueError, AttributeError):
        return
    if not isinstance(said, dict) or "spec_gate" not in said or not info.adapter_folders(HERE.parent) or info.no_hook_file(HERE):
        return
    why = " ".join(str(said["spec_gate"] or "").split())
    files.item("SPEC_GATE", False, config, None,
               f"tools_not_used 寫了不用規格閘門（{f'理由：{why[:160]}' if why else '沒有寫理由，所以不算數'}），但平台的規格閘門 Hook 不看這個設定，規格沒核准時照樣會擋（連寫工單也擋）",
               "使用者以前說過不用的，照這個平台 README 的「使用者不要這道閘門時」用他的原話記一次關閉（KI-286）；找不到他那句話就先問他。已經記過的不用再做；決定改成要用，就把這一行拿掉")


def config_items(files, config, director, install):
    if config:
        top = meant_top(director, install)
        text = files.read(config)
        for problem in tool("setup_check").check_config(text or "", []):
            files.item("CONFIG", False, config, None, problem.split(": ", 1)[-1], "fix the key (director_work.example.json shows each)")
        try:
            entries = json.loads(text or "").get("protected_tests")
        except (ValueError, AttributeError):
            entries = None
        spec_gate_item(files, config, text)
        for entry in entries if isinstance(entries, list) else []:
            if isinstance(entry, str) and "/" not in entry and top is not False:
                files.item("SCOPE_BARE", False, config, None, f"protected_tests {entry} now matches in any folder",
                           f"write /{entry} (the top folder only) or leave it")
    for path in sorted(files.texts):
        for n, line in enumerate((files.was[path] or b"").decode("utf-8", "replace").splitlines(), 1):
            if MARK in line:
                files.item("TO_FILL", False, path, n, "an earlier --write left this for you", "write what belongs there")


RECORD = "UPGRADES.md"
RECORD_HEAD = """# 升級紀錄

程式寫的：升級、退回各做了什麼，升級時問了使用者什麼、他怎麼回答。沒有回答的，照他原本的設定。

| 時間 | 版本 | 項目 | 現在 | 結果 | 使用者原話 |
|---|---|---|---|---|---|
"""
NO_ANSWER = "還沒回答，照他原本的"
OLD_WINDOW, NEW_WINDOW = 250000, 400000
DANGER = {"D01": "強制推送、刪遠端分支", "D02": "git reset --hard（丟掉還沒提交的修改）", "D03": "git clean（刪掉沒進版控的檔）",
          "D04": "刪除整個資料夾", "D05": "格式化磁碟", "D06": "改使用者層或系統的設定"}
# what 6.0.0 (KI-418) still does with the rule off: some wait for his yes, some are not done by the AI even then
STILL_ASKED = {
    "D01": "關著也一樣，6.0.0 推送和刪遠端分支會先問你（一般推送想以後不用問，說一聲就登記長期同意）；強制推送你同意了也不由 AI 做，要你自己執行。",
    "D02": "關著也一樣，還有沒提交的修改會不見時，你同意了也不由 AI 做，要你自己執行；沒有東西會不見就直接放行。",
    "D03": "關著也一樣，有沒提交過的檔會被刪時，你同意了也不由 AI 做，要你自己執行；沒有東西會被刪就直接放行。",
    "D04": "關著也一樣，會刪掉拿不回來的東西時每次先問你，不能登記長期同意。",
    "D05": "關著也一樣，格式化磁碟你同意了也不由 AI 做，要你自己執行。",
    "D06": "關著時一般設定直接改；會放寬 AI 安全設定的，仍然先問你。"}
SWITCHES = {"inject_scan": (True, "讀到的內容裡有沒有藏指令"), "language.check": ("warn", "回覆整段換成別種文字時提醒一行")}


def value_at(data, path):
    for key in path.split("."):
        data = data.get(key) if isinstance(data, dict) else None
    return data


def reminder(ident):
    """What a reminder is about, in the words of the list of rules: its number alone tells the user nothing."""
    try:
        rows = json.loads((HERE / "RULES_REGISTRY.json").read_text(encoding="utf-8"))["rules"]
        return "提醒：" + next(str(r["sentence"]) for r in rows if r.get("id") == ident).strip("。")
    except (OSError, ValueError, KeyError, StopIteration, TypeError):
        return "提醒"


def closed(data, defaults):
    """[(key, path, what stands there, what it is)] of the checks director_work.json has switched off: an id in a list named
    `off`, and a value that is false or "off" where DW's own is not."""
    out = []

    def walk(node, own, path):
        for key, value in node.items() if isinstance(node, dict) else ():
            here, mine = f"{path}.{key}", own.get(key) if isinstance(own, dict) else None
            if key == "off" and isinstance(value, list):
                kind = path.split(".")[-1]
                out.extend((f"{kind}:{item}", here, item, DANGER.get(item, "") if kind == "danger" else reminder(item)) for item in value if isinstance(item, str))
            elif value is False and mine is True or isinstance(value, str) and value.lower() == "off" and mine not in (None, value):
                out.append((here.split(".", 1)[1], here, value, "檢查"))
            elif isinstance(value, dict):
                walk(value, mine, here)
    walk(data.get("runtime"), defaults, "runtime")
    for path, (_, what) in SWITCHES.items():
        value = value_at(data, path)
        if value is False or isinstance(value, str) and value.lower() == "off":
            out.append((path, path, value, what))
    known = tool("_runtime").PROJECT_DEFAULTS
    for row in data.get("project_rules") if isinstance(data.get("project_rules"), list) else []:
        if isinstance(row, dict) and str(row.get("use", "")).strip().lower() == "off" and row.get("rule") in known:
            out.append((f"rule:{row['rule']}", "project_rules", row["rule"], known[row["rule"]][0]))
    return out


def questions(director, config, windows=(), no_stop=False):
    """What only the user decides: [{key, now, ask}]. windows: the thresholds in the settings files of the worktrees;
    no_stop: the project runs hooks, but not the check at the end of a turn (asked once: see open_questions)."""
    try:
        data = json.loads(pathlib.Path(config).read_text(encoding="utf-8-sig")) if config else {}
    except (OSError, ValueError):
        data = {}
    data, out = data if isinstance(data, dict) else {}, []
    if (data["window"] == OLD_WINDOW if "window" in data else OLD_WINDOW in windows) and not tool("variant_info").without("compact_window"):
        out.append({"key": "window", "now": str(OLD_WINDOW), "ask": "對話壓縮門檻是 25 萬，這是 DW 以前寫的。建議改成 40 萬：同一批紀錄試算，25 萬比 40 萬多花兩到四成，"
                    "50 萬以上又變貴（試算，不是實測）。要改嗎？"})
    for key, _, value, what in closed(data, tool("_runtime").DEFAULTS):
        more = STILL_ASKED.get(value, "") if key.startswith("danger:") else ""
        named = key.split(":", 1)[-1]
        out.append({"key": key, "now": value if isinstance(value, str) and value.lower() == "off" else "關著",
                    "ask": f"你把這個檢查關掉了：{what or '專案自己的規則'}（{named}）。{more}要繼續關著嗎？"})
    if no_stop:
        out.append({"key": STOP_KEY, "now": "沒接", "ask": "「停下前先檢查」還沒接上。接上後，AI 要停下來時程式先看：待辦還有沒有能做的、改過的東西有沒有跑過，有漏就擋一次。"
                    "不接也照常能用，之後不再問。要接上嗎？"})
    return out


def read_record(director):
    """[(key, now, result)] of the rows about a question, oldest first."""
    try:
        text = (pathlib.Path(director) / RECORD).read_text(encoding="utf-8-sig")
    except (OSError, UnicodeDecodeError):
        return []
    rows = [[c.strip() for c in line.strip().strip("|").split("|")] for line in text.splitlines() if line.startswith("| 2")]
    return [(r[2], r[3], r[4]) for r in rows if len(r) >= 6]


def note_rows(director, version, rows, write=None):
    """Add rows (item, now, result, words) to UPGRADES.md; what is in the file stays."""
    path = pathlib.Path(director) / RECORD
    text = path.read_text(encoding="utf-8-sig") if path.is_file() else RECORD_HEAD
    clean = lambda v: " ".join(str(v).split()).replace("|", "／") or "—"  # noqa: E731
    at = time.strftime("%Y-%m-%d %H:%M")
    text = text.rstrip("\n") + "\n" + "".join(f"| {at} | {clean(version)} | " + " | ".join(map(clean, row)) + " |\n" for row in rows)
    (write or tool("_common").write_bytes_atomic)(path, text.encode("utf-8"))
    return path


def open_questions(director, asks):
    """The ones without an answer of the user for what stands there now."""
    said = {(key, now): result for key, now, result in read_record(director)}
    return [q for q in asks if (said.get((q["key"], q["now"]), NO_ANSWER) == NO_ANSWER if q["key"] != STOP_KEY else (STOP_KEY, q["now"]) not in said)]


def ask_lines(asks, command):
    """The one question, ready to be sent, and how the answer is kept."""
    return ([f"ASK_USER 升級有 {len(asks)} 件事要使用者決定，一次問完（一則訊息，照抄下面幾行）；他沒回答就照原本的設定，不用等："]
            + [f"  {n}. {q['ask']}  [{q['key']}]" for n, q in enumerate(asks, 1)]
            + [f"  -> 他回答後記一次：{command} --answer {asks[0]['key']}=keep（照舊）或 =change（門檻改 40 萬／把檢查打開／接上） --words \"他的原話\"；可以寫好幾個 --answer"])


def edited(text, before, after, tries):
    """The JSON text with one thing changed, the rest as it was written; written anew only when none of the tries gives `after`."""
    for old, new in tries:
        for hit in re.finditer(old, text):
            new_text = text[:hit.start()] + hit.expand(new) + text[hit.end():]
            try:
                if json.loads(new_text) == after:
                    return new_text
            except ValueError:
                pass
    return json.dumps(after, ensure_ascii=False, indent=2) + "\n"


def change_config(text, key):
    """The config text after the user said `change` about one question."""
    data = json.loads(text)
    before = json.loads(text)
    if key == "window":
        data["window"] = NEW_WINDOW
        return edited(text, before, data, [(r'("window"\s*:\s*)\d+', rf"\g<1>{NEW_WINDOW}"), (r"^(\s*\{)", rf'\1\n  "window": {NEW_WINDOW},')])
    if key == STOP_KEY:
        data[STOP_CONFIG] = True
        return edited(text, before, data, [(rf'("{STOP_CONFIG}"\s*:\s*)false', r"\g<1>true"), (r"^(\s*\{)", rf'\1\n  "{STOP_CONFIG}": true,')])
    found = next((row for row in closed(data, tool("_runtime").DEFAULTS) if row[0] == key), None)
    if found is None:
        return None
    _, path, value, _ = found
    if path == "project_rules":
        data["project_rules"] = [r for r in data["project_rules"] if not (isinstance(r, dict) and r.get("rule") == value
                                                                         and str(r.get("use", "")).strip().lower() == "off")]
        return edited(text, before, data, [])
    *above, last = path.split(".")
    node, own = data, {"runtime": tool("_runtime").DEFAULTS}
    for part in above:
        node, own = node[part], own.get(part, {}) if isinstance(own, dict) else {}
    word = re.escape(json.dumps(value, ensure_ascii=False))
    if isinstance(node[last], list):
        node[last] = [v for v in node[last] if v != value]
        return edited(text, before, data, [(rf"\s*{word}\s*,", ""), (rf",\s*{word}", ""), (word, "")])
    node[last] = SWITCHES[path][0] if path in SWITCHES else own[last]
    return edited(text, before, data, [(rf'("{re.escape(last)}"\s*:\s*){word}', json_word(node[last]))])


def json_word(value):
    return r"\g<1>" + json.dumps(value, ensure_ascii=False).replace("\\", "\\\\")


def answer(files, director, config, windows, given, words, no_stop=()):
    """Keep the user's answers; (exit code, lines)."""
    asks = {q["key"]: q for q in questions(director, config, windows, bool(no_stop))}
    said = [pair.rpartition("=")[::2] for pair in given]
    wrong = [f"{key}={what}" for key, what in said if key not in asks or what not in ("keep", "change")]
    if wrong:
        return 2, [f"FAIL --answer {', '.join(wrong)}: write KEY=keep or KEY=change; the keys: {', '.join(asks) or 'none, nothing is open'}"]
    if not (words or "").strip():
        return 2, ["FAIL --words is missing: the user's own sentence goes into the record (他沒回答就不用記，本來就照舊)"]
    rows, lines = [], []
    for key, what in said:
        if what == "change" and config:
            text = change_config(files.read(config), key)
            if text is not None:
                files.texts[pathlib.Path(config).resolve()] = text.replace("\r\n", "\n")
        rows.append((key, asks[key]["now"], {"keep": "照舊", "change": "改了"}[what], words))
    changed = files.changed()
    if changed:
        folder = backup(files, changed, director)
        if folder is None:
            return 2, ["FAIL a backup copy is not identical (was the file being written?); nothing was changed, run again"]
        lines.append(f"BACKUP {folder.as_posix()} ({len(changed)} file(s))")
        for path, data in changed.items():
            tool("_common").write_bytes_atomic(path, data)
            lines.append(f"CHANGED {files.name(path)}")
    lines.append(f"RECORDED {len(rows)} answer(s) in {note_rows(director, own_version() or '?', rows).as_posix()}")
    if ("window", "change") in said:
        install = tool("install")
        trees = install.wired(director / "tools")
        lines += ["NEXT 設定換成 40 萬，新開的對話開始算：" + " ".join(install.setup_command(director / "tools", tree, True, NEW_WINDOW)) for tree in trees] or [
            f"NEXT 重跑一次專案原本的 setup_project_settings.py --apply，加 --window {NEW_WINDOW}，新開的對話開始算"]
    if (STOP_KEY, "change") in said:
        lines += ["NEXT 接上「停下前先檢查」，只加這一個掛鉤，新開的對話開始算：" + tool("install").stop_command(director / "tools", tree, config) for tree in no_stop]
    return 0, lines


def own_version():
    install = tool("install")
    found = (install.read_record(HERE) or {}).get("version")
    if not found and (HERE.parent / "VERSION").is_file():
        found = (HERE.parent / "VERSION").read_text(encoding="utf-8-sig").strip()
    return found


def backup(files, changed, director):
    """Copy every file before it changes; the folder, or None when a copy is not what it should be."""
    folder = director / BACKUP / time.strftime("%Y%m%d-%H%M%S")
    count = 1
    while folder.exists():
        count += 1
        folder = folder.with_name(f"{time.strftime('%Y%m%d-%H%M%S')}-{count}")
    for path in changed:
        inside = files.root in path.parents
        copy = folder / (path.relative_to(files.root) if inside else pathlib.Path("_outside") / path.name)
        copy.parent.mkdir(parents=True, exist_ok=True)
        copy.write_bytes(files.was[path])
        if copy.read_bytes() != path.read_bytes():
            return None
    return folder


def main(argv=None):
    sys.stdout.reconfigure(encoding="utf-8")
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--project", required=True, help="the project's folder")
    ap.add_argument("--config", help="its director_work.json (default: found as setup and doctor find it)")
    ap.add_argument("--write", action="store_true", help="back up, then change the `auto` items")
    ap.add_argument("--answer", action="append", default=[], metavar="KEY=keep|change", help="what the user answered to an ASK_USER item (repeatable)")
    ap.add_argument("--words", help="with --answer: his own sentence")
    a = ap.parse_args(argv)
    root = pathlib.Path(a.project).resolve()
    try:
        if not root.is_dir():
            raise ValueError(f"{a.project}: no such folder")
        config = tool("_runtime").config_for(root, a.config)
        config = pathlib.Path(config).resolve() if config else None
        director = config.parent if config else root / "DIRECTOR" if (root / "DIRECTOR").is_dir() else root
        files, gate, stop = Files(root), tool("gate_check"), tool("stop_gate")
        windows, no_stop = tool("install").thresholds(director / "tools", root), tool("install").no_stop_check(director / "tools", root)
        if a.answer:
            code, lines = answer(files, director, config, windows, a.answer, a.words, no_stop)
            print("\n".join(lines))
            return code
        log = files.read(director / "DIRECTOR_LOG.md") or ""
        dispatched = {hit[1].upper() for hit in map(gate.DISPATCH.fullmatch, log.split("\n")) if hit}
        scope_items(files, director, dispatched, gate, tool("install"))
        version_items(files, director, tool("install"))
        state_items(files, director)
        todo_items(files, config, stop)
        config_items(files, config, director, tool("install"))
    except (OSError, ValueError) as error:
        print(f"FAIL {error}")
        print("MIGRATE: INVALID items=0 auto=0 manual=0 changed_files=0")
        return 2
    print(f"project {root.as_posix()}, director folder {director.as_posix()}" + ("" if config else " (no director_work.json)"))
    for kind, auto, where, what, how in files.items:
        print(f"~ {kind} [{'auto' if auto else 'manual'}] {where} {what}\n  -> {how}")
    asks = open_questions(director, questions(director, config, windows, bool(no_stop)))
    if asks:
        print("\n".join(ask_lines(asks, f'python -I -X utf8 "{pathlib.Path(__file__).resolve().as_posix()}" --project "{root.as_posix()}"')))
    auto = sum(1 for item in files.items if item[1])
    changed = files.changed()
    state = "LISTED" if files.items else "OK"
    if a.write and changed:
        folder = backup(files, changed, director)
        if folder is None:
            print("FAIL a backup copy is not identical (was the file being written?); nothing was changed, run again")
            print(f"MIGRATE: INVALID items={len(files.items)} auto={auto} manual={len(files.items) - auto} changed_files=0")
            return 2
        print(f"BACKUP {folder.as_posix()} ({len(changed)} file(s))")
        common = tool("_common")
        for path, data in changed.items():
            common.write_bytes_atomic(path, data)
            print(f"CHANGED {files.name(path)}")
        state = "WRITTEN"
    elif auto:
        print("nothing was written; --write changes the auto items (backup first), the manual ones are yours")
    if not files.items and not any(text is not None for text in files.texts.values()):
        print("MIGRATE: OK items=0 auto=0 manual=0 changed_files=0 (none of the rules' files is in this folder: there is nothing of this kind here)")
        return 0
    print(f"MIGRATE: {state} items={len(files.items)} auto={auto} manual={len(files.items) - auto} "
          f"changed_files={len(changed) if state == 'WRITTEN' else 0}")
    return 0


if __name__ == "__main__":
    sys.exit(main())

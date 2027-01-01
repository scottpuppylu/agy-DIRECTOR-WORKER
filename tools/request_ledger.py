"""Did what the user asked for reach the version the user really gets? (6.0.0, KI-347, KI-342, KI-343, KI-348)

A correction was written, tested and accepted, and the user's version still did not have it, or had it with its switch
off. This reads the project's own records, asks git, and says what is missing. It reminds; only a version for the user with a
request, a result or a put-off item that has no end does not go out (release.py, gate_check.py --final; NO_RESULT). Nobody has to start it: dispatch_check.py --log, the end of a turn (stop_gate.py), resume_inject.py, gate_check.py --final and
release.py run it; install.py makes the empty table.

  python -I -X utf8 tools/request_ledger.py check [--director DIRECTOR] [--repo DIR] [--rev REF] [--today YYYY-MM-DD] [--run]
  python -I -X utf8 tools/request_ledger.py init --director DIRECTOR       make REQUESTS.md when there is none
  python -I -X utf8 tools/request_ledger.py later --director DIRECTOR      the put-off items with no end, as rows to fill in
  python -I -X utf8 tools/request_ledger.py waits --on DD-12 --director DIRECTOR   what waits for a decision, an order, a version or a word:
                                                                          ask before you cancel it; afterwards `check` says it by itself
  python -I -X utf8 tools/request_ledger.py waits --director DIRECTOR              without --on: every `WAITING_ON:` of the project, the ones that wait
                                                                          for the same thing together, most blocked and longest first (KI-396)
  python -I -X utf8 tools/request_ledger.py mentions --director DIRECTOR           decisions that name something others wait for, with a key each;
                                                                          --key M-1a2b3c4d --answer 算數|不算 [--note WHY]: read once, not asked again
  python -I -X utf8 tools/request_ledger.py handover --director DIRECTOR   the draft of what the user reads when work is handed in (KI-399):
                                                                          what he asked for, what was decided for him, what is not done;
                                                                          his sentences that were put aside as no request; and
                                                                          beside it, for the director, the ones that have no place yet
  python -I -X utf8 tools/request_ledger.py placed --mark "7f3a 1=R-3 2,4=-"   where they are written; - is no request (heard.py, KI-511)
  python -I -X utf8 tools/request_ledger.py left --order WO-20 [--report FILE] --director DIRECTOR   the requests and decisions that go to that order;
                                                                          the ones its report does not name are marked (KI-458)
  python -I -X utf8 tools/request_ledger.py seen --upto ID [--note 無新要求]      the director has read what the user said up to ID

DIRECTOR/REQUESTS.md, one row per request of the user (the format of the 5.1.0 interim patch; old tables stay valid):
  | 編號 | 要求 | 在成品裡怎麼看到 | 狀態 | 證據 | 負責人 | 期限 |      狀態: 未生效, 已生效 or 不做
What the cells may hold besides words, so that a program can look:
  a commit (`a1b2c3d`)                  已生效: what it changed is in the delivered version, under any number or title
  看過 k1a2b3c4d 改寫成新版選單           the director read what became of that commit; holds until those lines change again
  開關 config/flags.json:newMenu=true   已生效: the delivered version of that file says so
  檢查 `python tools/x.py`              run with --run, and by release.py for a version for the user: exit 0 = seen; only where the folder is the
                                        delivered commit with nothing uncommitted
  不做 with 開關, 檢查, `ABSENT: 舊按鈕 in src/` or 沒有 `舊按鈕` 在 src/   in 證據: it is looked for in the delivered version, and must not be there (KI-466)

The delivered version: --rev, else "requests": {"delivered": REF} in director_work.json, else the commit of
evidence/DELIVERY.json, else the newest version tag, else the trunk. The CHECKED line says which one it was.

  REQUESTS_NONE           work was handed out, and the table is missing or has no row: nothing was checked
  REQUEST_INCOMPLETE      a row without its 7 cells, or 未生效 without a way to see it, an owner or a date
  REQUEST_OVERDUE         未生效 and the date is past
  REQUEST_NO_EVIDENCE     已生效 or 不做 with an empty 證據
  REQUEST_NOT_DELIVERED   已生效, and what its commit did is not in the delivered version: never merged, reverted, or all of it gone
  REQUEST_CHANGED_LATER   已生效, and only a part of it is there, or a part was turned back: the director looks once (看過 k...)
  REQUEST_UNSEEN          已生效, and git could not say, or not in time (at a hook the rest comes the next time: NOTE COMMITS_UNFINISHED)
  REQUEST_SWITCH_OFF      已生效, and the switch it names has another value there, or is not there
  REQUEST_CHECK_FAILED    --run: its check ran and did not pass
  REQUEST_CHECK_UNKNOWN   --run: it could not run (no such program or module, too long): neither passed nor failed
  REQUEST_CHECK_UNSEEN    release.py, a version for the user: it could not run or was not run, and the row has no other proof that holds; stops like REQUEST_UNSEEN
  REQUEST_CHECK_NOT_RUN   --run: this folder is not the delivered version, so it was not run
  REQUEST_CHECK_PROVES_NOTHING   release.py: it passes also without the change (tried in a temporary folder)
  REQUEST_STILL_THERE     不做, and the delivered version still has it
  REQUEST_ROW_GONE, REQUEST_PUT_BACK, REQUEST_NOBODY, REQUEST_ORDER_DONE, REQUEST_ID_UNKNOWN   KI-458: a row not done that left the table, put
                          back twice, with no order for 7 days, whose orders are all closed; an order that names a row nobody has
  DECISION_ORDER_DONE     KI-458: decisions that go to a closed order (去處：WO-20) and that no report or verdict of it names
  HANDOVER_NOT_EMPTY      KI-458: the last message to the user says nothing is left, and the records say otherwise
  BETTER_WAY_OPEN         KI-469: a better way in a report (BETTER_WAY: - BW-1 ...) without 採用, 不採用 + why, 之後做 + when
                          (these are reminders only; each k-number is answered once, 看過 k... 一句原因, in REQUESTS.md or the register)
  USER_SAID_MORE          KI-375: the user said something after the table was last written, and nobody recorded that it holds
                          no new request (heard.py: two times are compared, no wording is judged)
  SWITCH_UNDECIDED        a switch that is off in a flags / features / switches file of the delivered version, or one the
                          project's own switch_patterns find in its code (KI-374), and no row of REQUESTS.md or
                          DECISION_REGISTER.md names it (a row there says who decides and until when)
  SWITCH_PATTERN_BROKEN   a switch_patterns row that cannot be read or finds nothing
  WORK_UNCOMMITTED        KI-373: files changed or added in a worktree, not committed and not touched for results_days
  RESULT_UNDECIDED        KI-342: a branch nobody merged, or a row of the register's 成果 table, more than 7 days old
                          with no decision (狀態欄寫 不用, 保留, 不做 or 已放進), or whose date is past
  REQUEST_NOT_PROVED      release.py, a version for the user (6.1.0, KI-542): 已生效 with words only: nothing that can be looked at again, no paper of somebody who looked
  REQUEST_NOT_AGREED      the same: 未生效 or 不做, and nothing of his says that it may wait or that he changed his mind (the number of his row, his message, his words)
  REQUEST_TURNED_BACK     the same: REQUEST_CHANGED_LATER stops that version until somebody looked
  LATER_NOT_READ          KI-342: a registered list of what is put off is not there or has no item, or a file with open `- [ ]` boxes is not registered
  LATER_NO_END            an item of such a list with no end. Ends, in the table LATER.md (`later` prints the rows to fill in):
                          已修 (what shows it), 不做 (why), 有主 (who, and a wake moment somebody can see: a version, an order or decision ID,
                          a day), 不是項目 (a line that explains)
  LATER_WAKE_PASSED       its day is past, that version is out or that order is closed, and it has no end
  LATER_WAKE_GONE         a decision is cancelled or replaced, or its subject stopped (停做：試玩), and these rows wait for it
  DECISION_MENTIONS       a line of the register, new or changed, names an ID (any prefix) that such rows wait for: does it still hold? Nothing
                          is judged from the words; the director reads the line and answers once (`mentions`). 不算 lists the rows as
                          LATER_WAKE_GONE until they wait for something else
  CORRECTION_NO_CHECK     KI-343: the user said it twice or more (ANTI_REPEAT_INDEX.md, 使用者糾正過的事) and no
                          automatic check is named; one more line of text did not help the first time

Always printed: CHECKED (what was looked at) and NOT_CHECKED (what was not). Whether a sentence is a request is for the
director to read. At a hook the worktrees are looked at for HOOK_SECONDS at most, the rest the next time (NOTE
WORKTREES_UNFINISHED); `check` typed by hand looks at all of them.
Settings, all optional: "requests": {"repo", "delivered", "switch_files": [..], "switches_ok": {name or pattern: reason},
"check_seconds": 900 (all checks together), "later_lists": [files], "later_outcomes": file, "later_ok": {file name: reason},
"switch_patterns": [{"match": "OptIn\\(\"([^\"]+)\"\\)", "files": ["src/**/*.cs"]}], "results_days": 7, "results_ok":
{branch, worktree folder or path pattern: reason}}. A switch the user chooses himself, a parameter or a switch for
developers goes in switches_ok. switch_patterns: group 1 of match is the name; [] says the code holds no switches.
Last line REQUESTS: OK|WARN rows=n warnings=n; exit 0, 1 only with --strict, 2 when it cannot run.
"""
import argparse
import collections
import concurrent.futures
import contextlib
import datetime
import difflib
import fnmatch
import hashlib
import importlib.util
import json
import os
import pathlib
import re
import shlex
import shutil
import subprocess
import sys
import tempfile
import threading
import time

HERE = pathlib.Path(__file__).resolve().parent
LEDGER, REGISTER, LESSONS = "REQUESTS.md", "DECISION_REGISTER.md", "ANTI_REPEAT_INDEX.md"
HEADER = "| 編號 | 要求 | 在成品裡怎麼看到 | 狀態 | 證據 | 負責人 | 期限 |\n|---|---|---|---|---|---|---|\n"
STATES = ("未生效", "已生效", "不做")
SHOWN = 5  # ids named on one line; the rest is a number
QUIET_SECONDS = 1800  # at the end of a turn: not looked at again within this time unless a record changed
EMPTY = re.compile(r"[\s\-—–?？]*|TODO|TBD|待補|待確認|未定|無|x|n/?a", re.I)
SHA = re.compile(r"(?<![\w./#-])(?:(commit|提交|@)\s*[:：]?\s*)?`?([0-9a-f]{7,40})`?(?![\w-])", re.I | re.A)
SWITCH = re.compile(r"(?:開關|switch|flag)\s*[:：]?\s*`?([^\s`|:]+\.\w+):([\w.-]+)\s*=\s*([\w.+-]+)`?", re.I | re.A)
COMMAND = re.compile(r"(?:檢查|check)\s*[:：]?\s*`([^`]+)`", re.I)
DATE = re.compile(r"(?<!\d)(\d{4}-\d{2}-\d{2})(?!\d)")
# 6.0.0 (KI-404): a decision is a cell of a table that says it, not a sentence that holds the word (「不用急，之後再看」). 6.1.0 (KI-515): the
# values of the 狀態 field and nothing that may mean the same; a project adds its own (project_rules decided_state)
DECIDED = r"保留|不用|不做|已放進"
SETTLED = re.compile(rf"[\s*`]*(?:{DECIDED})[\s*`]*(?:[（(:：].*)?", re.I | re.S)
KEPT = re.compile(r"(?:backups?|archived?|archives|keep|attic)[/_-]", re.I)  # a branch whose name says it stays on purpose
CHERRY_LIMIT = 8
IN_TRUNK = "in_trunk.json"  # what git said about a branch: the same answer as long as both commits are the same
SWITCH_WORDS = {"flag", "flags", "feature", "features", "switch", "switches", "toggle", "toggles"}
SWITCH_TYPES = {".json", ".yaml", ".yml", ".toml", ".ini", ".cfg"}
OFF_LINE = re.compile(r"^\s*[\"']?([A-Za-z][\w.-]*)[\"']?\s*[:=]\s*[\"']?(?:false|off|disabled)[\"']?\s*,?\s*(?:[#;/].*)?$", re.I)
# KI-342: what has no result in the version for the user stops that release (release.py, gate_check.py --final)
NO_RESULT = ("REQUESTS_NONE", "REQUEST_INCOMPLETE", "REQUEST_OVERDUE", "REQUEST_NO_EVIDENCE", "REQUEST_NOT_DELIVERED", "REQUEST_UNSEEN", "REQUEST_SWITCH_OFF",
             "REQUEST_CHECK_FAILED", "REQUEST_CHECK_UNSEEN", "REQUEST_NOT_PROVED", "REQUEST_NOT_AGREED", "REQUEST_TURNED_BACK", "RESULT_UNDECIDED", "LATER_NOT_READ", "LATER_NO_END", "LATER_WAKE_PASSED", "LATER_WAKE_GONE")
OLD_COPY = "local_checks/request_ledger.py"
HOOK_SECONDS, ALL_SECONDS, TREE_SECONDS = 4, 120, 30  # KI-373: the time for all worktrees at a hook, by hand, and for one
TREES_FRESH = 6 * 3600  # at a hook a worktree looked at within this time is not looked at again
TREES, WALK_FILES = "worktree_files.json", 2000
CODE_FILES, CODE_BYTES = 5000, 64 * 1024 * 1024
SAYS = {
    "REQUEST_INCOMPLETE": "缺欄位：要有 7 欄，狀態只能寫 未生效／已生效／不做；未生效要寫在成品裡怎麼看到、負責人和期限",
    "REQUEST_OVERDUE": "過期了還沒生效：今天處理，或告訴使用者原因並改期限",
    "REQUEST_NO_EVIDENCE": "沒有證據：已生效要寫在哪一版看到什麼，不做要寫原因",
    "REQUEST_NOT_DELIVERED": "寫已生效，但內容不在使用者拿到的版本裡：合進去再改狀態，或改回未生效；換了做法就把證據改成版本裡的那個提交；有 k 編號的，總監看過確定沒少，就在證據欄加「看過 k… 一句原因」",
    "REQUEST_CHANGED_LATER": "進了版本，後來又改過，請看一眼還在不在：還在就在證據欄加「看過 k… 一句話」（那一段沒再動就不再問），或把證據改成取代它的提交；不在就改回未生效",
    "REQUEST_NOT_PROVED": "說做到了，只有一句話：證據加可重跑的檢查（檢查 `指令`）、提交或開關；程式查不了的，給沒參與的人看成品，寫出他的紀錄在哪個檔",
    "REQUEST_NOT_AGREED": "還沒做或不做，看不到他同意延後、或後來改了主意：證據寫那一條的編號、訊息編號或他的原話「…」；沒有就先問他",
    "REQUEST_TURNED_BACK": "做到了，後來又被改掉一部分：看還在不在，還在就在證據欄加「看過 k… 一句話」，不在就修好",
    "REQUEST_UNSEEN": "查不出來在不在使用者拿到的版本裡，不能當成在：再跑一次 request_ledger.py check；還是查不出來就自己看成品，在證據欄加「看過 k… 看到什麼」",
    "REQUEST_SWITCH_OFF": "寫已生效，但使用者拿到的版本裡開關沒打開：打開，或改寫不做和原因",
    "REQUEST_CHECK_FAILED": "檢查指令沒過：成品裡看不到這個要求",
    "REQUEST_CHECK_UNKNOWN": "檢查跑不起來，查不出來，不算過也不算沒過：裝好缺的程式、改對指令或縮短時間再跑，不行就自己看成品",
    "REQUEST_CHECK_UNSEEN": "這一列只有檢查這一個證據，檢查又跑不起來或沒跑，不能當成在：讓它跑得起來，或補提交、開關；都不行就自己看成品，在證據欄加「看過 k… 看到什麼」",
    "REQUEST_CHECK_NOT_RUN": "檢查沒有跑，沒有對到交付版：這個資料夾不是要交付的那個提交，或有檔沒提交；切到那個提交、把檔提交掉再跑（check --run）",
    "REQUEST_CHECK_PROVES_NOTHING": "這個檢查看不出這次修改：把那次修改拿掉再跑一次，還是會過。改成真的去看那個功能的檢查；確定沒問題就在證據欄加「看過 k… 一句原因」",
    "REQUEST_STILL_THERE": "寫不做，但使用者拿到的版本裡還有：拿掉，或改寫實際的狀態",
    "REQUEST_ROW_GONE": "還沒做的要求從表裡不見了：放回去；真的不要了，就在 REQUESTS.md 或 DECISION_REGISTER.md 寫「看過 k… 一句原因」（搬到別的檔、換編號不會列）",
    "REQUEST_PUT_BACK": "還沒做，期限已經往後改了兩次以上：今天決定做、不做，或告訴使用者原因；說明過就寫「看過 k… 一句原因」",
    "REQUEST_NOBODY": "登記一個多星期了，沒有任何工單提到它，像是沒有人在做：派出去，或寫不做；不用開單就寫「看過 k… 一句原因」",
    "REQUEST_ORDER_DONE": "負責它的工單都結案了，要求還寫未生效：看成品，做到了就改狀態，漏做了就再派；另有原因寫「看過 k… 一句原因」",
    "REQUEST_ID_UNKNOWN": "工單的 TRACES_TO 寫了要求表沒有的編號：打錯字就改，列被刪掉就放回去；沒關係就寫「看過 k… 一句原因」",
    "DECISION_ORDER_DONE": "這些決定指派給已經結案的工單，回報和裁決都沒提到：看成品做到沒，漏做就再派；看過就寫「看過 k… 一句原因」",
    "HANDOVER_NOT_EMPTY": "給使用者的交件寫「還有什麼沒做：沒有」，但紀錄裡還有：照 `request_ledger.py handover` 印的補上，或把紀錄改對",
    "BETTER_WAY_OPEN": "做的人提了更好的做法，總監還沒回：在這張單的裁決「D. 取捨」寫一行「BW-1：採用」、「BW-1：不採用，因為…」或「BW-1：之後做，等 <哪一版／哪張單／哪一天>」",
    "SWITCH_UNDECIDED": "這些開關關著，沒有人決定要不要開：在 REQUESTS.md 記一列（負責人、期限），或寫不做和原因",
    "SWITCH_PATTERN_BROKEN": "requests.switch_patterns 讀不懂或一個開關都沒找到，當作檢查壞掉：對一下樣式和檔案範圍",
    "WORK_UNCOMMITTED": "改了沒提交，而且放著沒動：提交、寫明不用，或在成果表寫負責人和期限（資料夾名稱要寫進那一列）",
    "RESULT_UNDECIDED": "做出來超過期限沒有決定：放進版本，或在成果表的狀態欄只寫 不用／保留／已放進，或寫負責人和新期限（DECISION_REGISTER.md）",
    "LATER_NOT_READ": "這些「之後再做」的清單沒有查：登記在 requests.later_lists，或在 requests.later_ok 寫為什麼不是清單",
    "LATER_NO_END": "之後再做的項目沒有結果：寫進 LATER.md（已修＋依據、不做＋原因、有主＋負責人＋哪一版／哪張單／哪一天；說明文字寫不是項目）；`request_ledger.py later` 印出可以貼的列",
    "LATER_WAKE_PASSED": "叫醒它的時機已經過了，還沒有結果：做、改時機，或寫不做和原因",
    "LATER_WAKE_GONE": "等的事已經取消：這些項目不會再有人叫醒，改時機、找人做，或寫不做和原因",
    "DECISION_MENTIONS": "決策登記提到有人在等的編號，還算數嗎：總監讀那一列，用 `request_ledger.py mentions` 看完整清單並回答一次，之後不再問",
    "WAITS_SAME": "這幾件在等同一個原因，先處理它（擋最多、等最久的排前面）：看它還在不在、是不是被閒著的程式占住；已經空出來、或其實不搶的，直接開始",
    "COPY_DIFFERS": "和正本不同，照正本改，或換成一個連結（每種事實只有一份正本，docs/02）",
    "CORRECTION_NO_CHECK": "使用者講過兩次以上，還只是文字：改成自動檢查（DIRECTOR/tools/local_checks/），再把檔名寫進表裡",
}


def _load(name):
    spec = importlib.util.spec_from_file_location(f"dw_request_{name}", HERE / f"{name}.py")
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


scope = _load("check_scope")
git = scope.git


def blank(cell):
    return bool(EMPTY.fullmatch(cell or ""))


def table_rows(text):
    """The cells of each table row, header and rule lines left in place of nothing; `\\|` is a bar inside a cell."""
    out = []
    for line in (text or "").splitlines():
        line = line.strip()
        if not line.startswith("|"):
            continue
        body = line[1:-1] if line.endswith("|") and not line.endswith("\\|") and len(line) > 1 else line[1:]
        cells = [c.strip().replace("\\|", "|") for c in re.split(r"(?<!\\)\|", body)]
        if cells and not all(re.fullmatch(r":?-+:?", c) for c in cells):
            out.append(cells)
    return out


def request_rows(text):
    return [cells for cells in table_rows(text) if cells[0] != "編號"]


def section(text, word):
    """[(header cells, row cells)] of the first table under a heading that holds `word`."""
    found, header, out = False, None, []
    for line in (text or "").splitlines():
        if line.startswith("#"):
            if found and header:
                break
            found, header = word in line, None
        elif found and line.strip().startswith("|"):
            for cells in table_rows(line):
                if header is None:
                    header = cells
                else:
                    out.append((header, cells))
    return out


def cell(header, cells, *words):
    """The cell of the first column whose title holds one of the words; "" when there is none."""
    for word in words:
        for title, value in zip(header, cells):
            if word in title:
                return value
    return ""


def as_date(text):
    found = DATE.search(text or "")
    try:
        return datetime.date.fromisoformat(found.group(1)) if found else None
    except ValueError:
        return None


def read(path):
    try:
        return pathlib.Path(path).read_text(encoding="utf-8-sig", errors="replace")
    except OSError:
        return ""


def settings(director, config=None):
    """The "requests" object of director_work.json and the whole file; {} when there is none or it cannot be read."""
    try:
        data = json.loads(pathlib.Path(config or pathlib.Path(director) / "director_work.json").read_text(encoding="utf-8-sig"))
    except (OSError, ValueError):
        return {}, {}
    data = data if isinstance(data, dict) else {}
    own = data.get("requests")
    return (own if isinstance(own, dict) else {}), data


def listed(director):
    """The user's requests: the file the project registered (project_rules requests_file), else REQUESTS.md; where it says `off`, a file that
    is not there."""
    return _load("_runtime").registered("requests_file", director) or pathlib.Path(director) / "-"


def home_of(folder):
    """The DIRECTOR folder of a config folder or a repo, or None: this is no project of these rules."""
    folder = pathlib.Path(folder)
    for place in (folder, folder / "DIRECTOR"):
        if any((place / name).is_file() for name in (LEDGER, "DIRECTOR_LOG.md", "DIRECTOR_STATE.md")):
            return place.resolve()
    return None


# ---- git: the version the user gets ----

class Repo:
    """One checkout and the version the user gets out of it. version is None when git cannot say."""

    def __init__(self, folder, rev=None, conf=None, director=None, trunk=None, quick=False):
        self.folder, self.version, self.name, self.trunk = pathlib.Path(folder), None, "", None
        self.director, self.quick, self._records, self.delivered = director, quick, None, Delivery(self)
        if shutil.which("git") is None or git(folder, "rev-parse", "--git-dir")[0] != 0:
            return
        self.trunk = self.trunk_of(trunk)
        named = rev or (conf or {}).get("delivered")
        for ref, why in [(named, "指定的版本")] if named else self.guesses(director):
            sha = self.commit(ref)
            if sha:
                self.version, self.name = sha, f"{ref[:12] if re.fullmatch(r'[0-9a-f]{40}', ref) else ref}（{why}）"
                return
        self.name = f"{named}（找不到這個版本）" if named else ""

    def commit(self, ref):
        code, out = git(self.folder, "rev-parse", "--verify", "--quiet", f"{ref}^{{commit}}")
        return out.strip() if code == 0 else None

    def trunk_of(self, named):
        """The trunk: the name given, else origin's default branch, else main / master, else the branch checked out."""
        code, out = git(self.folder, "symbolic-ref", "--quiet", "--short", "refs/remotes/origin/HEAD")
        default = out.strip().split("/", 1)[-1] if code == 0 else None
        code, here = git(self.folder, "symbolic-ref", "--quiet", "--short", "HEAD")
        return next((b for b in (named, default, "main", "master", here.strip() if code == 0 else None)
                     if b and self.commit(f"refs/heads/{b}")), None)

    def guesses(self, director):
        try:
            record = json.loads(read(pathlib.Path(director) / "evidence" / "DELIVERY.json"))
            if isinstance(record, dict) and record.get("delivered"):
                yield str(record["delivered"]), "交付紀錄"
        except (ValueError, TypeError):
            pass
        _, out = git(self.folder, "for-each-ref", "--sort=-creatordate", "--format=%(refname:short)", "refs/tags")
        tag = next((t for t in out.splitlines() if re.fullmatch(r"\D{0,12}\d+(?:\.\d+)+\S*", t)), None)
        if tag:
            yield tag, "最新的版本標籤"
        yield self.trunk or "HEAD", "主幹，沒有交付紀錄也沒有版本標籤"

    @property
    def records(self):
        """The DIRECTOR folder as git names it, or "": its files are written all day and say nothing about what a commit was for."""
        if self._records is None:
            code, top = git(self.folder, "rev-parse", "--show-toplevel")
            try:
                here = pathlib.Path(self.director).resolve().relative_to(pathlib.Path(top.strip()).resolve()).as_posix() if self.director and code == 0 else ""
            except ValueError:
                here = ""
            self._records = "" if here == "." else here
        return self._records

    def delivery(self, sha):
        """What is left of a commit in the delivered version (Delivery.look); None: not a commit here."""
        return self.delivered.ask([sha])[sha]

    def text(self, path):
        code, out = git(self.folder, "show", f"{self.version}:{path}")
        return out if code == 0 else None


# ---- KI-445, KI-446, KI-447: is what a commit did still in the delivered version ----
# What counts is the content, never the title: the lines the commit put in (and took out) against the same files of the delivered version.
# A repeated line counts by its number, so a revert is seen although the line stands elsewhere in the file too.

DELIVERED = "delivered_commits.json"
RULES = 2  # raise it when the comparison changes: what was kept of the older one is not used
COMMIT_QUICK, COMMIT_SECONDS, ONE_COMMIT = 3, 60, 15  # seconds for all commits at a hook, by hand, and for one commit
LOOK_FILES, LOOK_BYTES, LANDINGS = 300, 1024 * 1024, 100  # files looked at in one commit; a larger file is compared as a whole; versions looked through
FILE_WEIGHT = 40  # a file counts for no more lines than this, so a big data file does not hide a small one
KEPT_ENOUGH, HALF, GONE_BELOW = 0.8, 0.5, 0.1  # from HALF on it is later work when less than CUT of it was taken out with nothing in its place
CUT = 0.2
TUNED = 0.8  # of the lost lines: each still stands where it stood, with another value or name
PIECE = re.compile(r"\"[^\"]*\"|'[^']*'|`[^`]*`|[-+]?\d+(?:\.\d+)*\w*|\w+|[^\w\s]")
OFF_WORDS = {"false", "off", "no", "none", "null", "nil", "never", "disable", "disabled", "hide", "hidden", "remove", "removed", "skip", "stub"}
LOOKED_AT = re.compile(r"看過[\s*`]*k([0-9a-f]{8})[`*]*([^；;]*)", re.I)
STATES_OF = {"whole": "內容都在", "minor": "後來小改過", "part": "只剩一部分", "back": "有一部分被改回原樣", "gone": "整段不見", "reverted": "被撤回",
             "tuned": "同一個位置的數值或名稱又改過", "missing": "沒有（全部）進到版本裡", "empty": "沒有內容可對", "unseen": "查不出來"}


class Unseen(Exception):
    """Git gave no answer, or not in time: nothing is said about the commit, and that is no pass."""


def words_of(line):
    return re.findall(r"\w+|[^\w\s]", line)


def file_lines(data):
    """The lines of one file for the comparison (spaces and line ends do not count), or None: it is compared as a whole (binary, LFS pointer)."""
    if b"\0" in data[:8000] or data.startswith(b"version https://git-lfs"):
        return None
    return [" ".join(line.split()) for line in data.decode("utf-8-sig", "replace").splitlines() if line.strip()]


def alike(a, b):
    """Is one line the other one with a value or a word changed?"""
    match = difflib.SequenceMatcher(None, a, b, False)
    return match.real_quick_ratio() >= 0.6 and match.quick_ratio() >= 0.6 and match.ratio() >= 0.6


def only_tuned(old, new):
    """Is NEW the line OLD with another value or another name in it: the same shape, a word in common, and nothing turned off, emptied or set to 0?"""
    a, b = PIECE.findall(old), PIECE.findall(new)
    is_word = lambda piece: len(piece) > 1 and piece[0] in "\"'`" or bool(re.search(r"\w$", piece))  # noqa: E731
    if [x if not is_word(x) else "" for x in a] != [x if not is_word(x) else "" for x in b]:
        return False
    small = lambda piece: {w.lower() for w in re.findall(r"[A-Z]?[a-z]+|[A-Z]+", piece)}  # noqa: E731
    for x, y in zip(a, b):
        if x != y and ((small(y) - small(x)) & OFF_WORDS or re.fullmatch(r"[-+]?0+(?:\.0+)?|([\"'`])\s*\1", y)):
            return False
    return any(x == y and is_word(x) for x, y in zip(a, b)) or alike(old, new)


def still_said(before, line, now):
    """Does NOW still hold every piece the commit put into this line (BEFORE: the lines it replaced), with nothing turned off beside it? Settings that
    stand in one long line get new neighbours, and are there all the same."""
    a, b, c = PIECE.findall(max(before, key=lambda l: difflib.SequenceMatcher(None, l, line, False).quick_ratio(), default="")), PIECE.findall(line), PIECE.findall(now)
    changes = [(i, j) for tag, _, _, i, j in difflib.SequenceMatcher(None, a, b, False).get_opcodes() if tag in ("insert", "replace")]
    if not a or not changes or 2 * sum(j - i for i, j in changes) > len(b) or OFF_WORDS & ({w.lower() for w in c} - {w.lower() for w in b}):
        return False
    held = "\0" + "\0".join(c) + "\0"
    return all("\0" + "\0".join(b[max(0, i - 2):j]) + "\0" in held for i, j in changes)


def pairs_of(lines):
    return list(zip([None, *lines], [*lines, None]))


class Text:
    """One version of one file: its lines, how often each stands there, and which stand beside each other. No file: no lines."""

    def __init__(self, data):
        self.lines = file_lines(data) if data is not None else []
        self.whole = self.lines is None
        self.lines = self.lines or []
        self.count = collections.Counter(self.lines)
        self.pairs = set(pairs_of(self.lines))
        self.packed = self.index = None

    def squeezed(self):
        if self.packed is None:
            self.packed = re.sub(r"\s", "", "".join(self.lines))
        return self.packed

    def holds_inside(self, line, before):
        """Is LINE part of this text, only not as a line of its own: broken over lines, or in a longer one (the older version's lines left out)?"""
        packed, want = re.sub(r"\s", "", line), words_of(line)
        if len(packed) >= 8 and packed in self.squeezed() and packed not in before.squeezed():
            return True
        if self.index is None:
            self.index = {}
            for new in [words_of(l) for l in self.count if l not in before.count and len(l) < 2000][:5000]:
                for word in set(new):
                    self.index.setdefault(word, []).append(new)
        for have in min((self.index.get(w, []) for w in want if re.match(r"\w", w)), key=len, default=[])[:200]:
            rest = iter(have)
            if len(have) > len(want) and all(w in rest for w in want):
                return True
        return False


def of_file(old, new, now, fork=None):
    """What is left of one file's change, or None when nothing can be compared line by line. old, new, now, fork: Text of the version before the
    commit, the commit, the delivered version, and where a commit that is no part of it branched off."""
    real = [line for line in {**old.count, **new.count} if re.search(r"\w", line)]
    counts = [{l: t.count[l] for l in real if t.count[l]} for t in (old, new, now, fork or old)]
    if not any(counts[1].get(l, 0) != counts[0].get(l, 0) for l in real):  # only moved about, or only brackets: which line follows which
        counts = [collections.Counter(pairs_of(t.lines)) for t in (old, new, now, fork or old)]
    o, n, v, f = counts
    out = {"added": 0, "kept": 0, "inside": 0, "lost": [], "removed": 0, "back": 0, "undone": False}
    near = {line for pair in new.pairs & now.pairs for line in pair}
    returned = []
    for line in {**o, **n}:
        change = n.get(line, 0) - o.get(line, 0)
        if change > 0:
            there = max(v.get(line, 0) - o.get(line, 0), v.get(line, 0) - f.get(line, 0) if fork else 0)
            there = min(change, max(0, there))
            beside = there if not isinstance(line, str) or len(line) >= 20 or line in near else 0  # a short line with other neighbours may be another one
            out["added"] += change
            out["kept"] += beside
            if beside < change:
                out["lost"].append(line)
                if there or isinstance(line, str) and now.holds_inside(line, old):
                    out["inside"] += change - beside
        elif change < 0:
            back = min(-change, max(0, v.get(line, 0) - n.get(line, 0)))
            out["removed"] -= change
            out["back"] += back
            if back:
                returned.append(line)
    if returned and out["lost"] and isinstance(returned[0], str):  # the old line is back and the new one is gone: a switch turned back
        out["undone"] = any(alike(a, b) for a in out["lost"][:60] for b in returned[:60] if a not in now.count and len(a) < 500 and len(b) < 500)
    return out


class Delivery:
    """Asks git, within a time, what is left of a commit in one delivered version."""

    def __init__(self, repo):
        self.repo, self.tree, self.env = repo, None, {**os.environ, "GIT_NO_LAZY_FETCH": "1", "GIT_OPTIONAL_LOCKS": "0"}
        self.clock, self.end, self.kept, self.new, self.found = threading.local(), None, {}, {}, {}

    @property
    def until(self):
        return min(self.end, getattr(self.clock, "until", self.end))

    def git(self, *args, ask=None, ok=(0,), most=None):
        left = self.until - time.monotonic()
        if left <= 0:
            raise Unseen("時間到")
        try:
            done = subprocess.run(["git", "-C", str(self.repo.folder), "-c", "core.quotepath=off", *args], input=ask, capture_output=True,
                                  timeout=min(left, most or left), env=self.env)
        except subprocess.TimeoutExpired:
            raise Unseen("時間到")
        except (OSError, subprocess.SubprocessError) as error:
            raise Unseen(type(error).__name__)
        if done.returncode not in ok:
            raise Unseen(f"git {args[0]} 失敗")
        return done.stdout

    def blobs(self, names):
        """{name: (blob number, size)} of the names (blob numbers or REV:PATH) that are files."""
        names = [n for n in dict.fromkeys(names) if n and "\n" not in n]
        rows = self.git("cat-file", "--batch-check", ask="".join(f"{n}\n" for n in names).encode("utf-8")).splitlines() if names else []
        return {n: (row.split()[0].decode(), int(row.split()[2])) for n, row in zip(names, rows) if re.fullmatch(rb"[0-9a-f]+ blob \d+", row)}

    def texts(self, names):
        """{name: bytes} of those of them that are no larger than LOOK_BYTES."""
        want, out = [n for n, (_, size) in self.blobs(names).items() if size <= LOOK_BYTES], {}
        data, at = self.git("cat-file", "--batch", ask="".join(f"{n}\n" for n in want).encode("utf-8")) if want else b"", 0
        for name in want:
            end = data.index(b"\n", at)
            size = int(data[at:end].split()[-1])
            out[name] = data[end + 1:end + 1 + size]
            at = end + 1 + size + 1
        return out

    def files(self, rev):
        """{path: (mode, blob number)} of the whole tree."""
        rows = (row.partition(b"\t") for row in self.git("ls-tree", "-r", "-z", rev).split(b"\0") if row)
        return {path.decode("utf-8", "replace"): (head.split()[0].decode(), head.split()[2].decode()) for head, _, path in rows}

    def change(self, sha):
        """(the commit before, [(path, old mode, new mode, old blob, new blob)]); None for no blob. A merge is compared with its first parent."""
        parent = self.git("rev-list", "--parents", "-n", "1", sha).decode().split()[1:2]
        args = ["-r", "-z", "--raw", "--no-renames", "--abbrev=64", "--no-commit-id"]
        out = self.git("diff-tree", *args, parent[0], sha) if parent else self.git("diff-tree", *args, "--root", sha)
        parts = out.decode("utf-8", "replace").split("\0")
        rows = []
        for head, path in zip(parts[::2], parts[1::2]):
            old_mode, new_mode, old, new, _ = head.lstrip(":").split()
            rows.append((path, old_mode, new_mode, old if old.strip("0") else None, new if new.strip("0") else None))
        return (parent[0] if parent else None), rows

    def score(self, rows, now_ids, texts, forks=None):
        """[(path, result of of_file, or of the file as a whole)] against the blobs in now_ids {path: (mode, blob)}."""
        out = []
        for path, old_mode, new_mode, old, new in rows:
            now = now_ids.get(path)
            sides = [Text(texts[x]) if x in texts else Text(None) if not x else None for x in (old, new, now and now[1])]
            if old == new or None in sides or any(s.whole for s in sides):  # mode only, too large, binary, submodule
                side = 0 if old == new else 1
                same, was = (now or (None, None))[side] == (new_mode, new)[side], (now or (None, None))[side] == (old_mode, old)[side]
                if new:
                    out.append((path, {"added": FILE_WEIGHT, "kept": FILE_WEIGHT * same, "inside": FILE_WEIGHT * (not same and not was and now is not None),
                                       "lost": [] if same else [None], "removed": 0, "back": 0, "undone": was and old is not None}))
                else:
                    out.append((path, {"added": 0, "kept": 0, "inside": 0, "lost": [], "removed": FILE_WEIGHT, "back": FILE_WEIGHT * (not same), "undone": False}))
                continue
            fork = forks.get(path) if forks else None
            out.append((path, of_file(*sides, Text(fork) if fork is not None else None)))
        return out

    def elsewhere(self, rows, scored, texts, parent):
        """Lost lines that stand in another file now, one that did not have them before the commit: a renamed file still has them, lines taken
        out of a file that is still there are only `inside`. Adds to the results; the new places."""
        ids, places, missing = {r[0]: r for r in rows}, {}, [(p, r) for p, r in scored if r["lost"]]
        by_blob, by_name = {}, {}
        for path, (_, blob) in self.tree.items() if missing else ():
            by_blob.setdefault(blob, []).append(path)
            by_name.setdefault(path.rsplit("/", 1)[-1], []).append(path)
        ask, asked = {}, 0
        for path, result in missing:
            ask[path] = [] if path in self.tree else [*by_blob.get(ids[path][4], [])[:5], *by_name.get(path.rsplit("/", 1)[-1], [])[:5]]
            lines = sorted((l for l in result["lost"] if isinstance(l, str) and 8 <= len(l) < 500), key=len, reverse=True)[:4]
            if lines and asked < 5 and not any(self.tree[p][1] == ids[path][4] for p in ask[path]):
                asked += 1
                suffix = pathlib.PurePosixPath(path).suffix
                say = [re.sub(r" ", "[[:space:]]+", re.sub(r"([][().*+?^${}|\\])", r"\\\1", l)) for l in lines]
                try:
                    found = self.git("grep", "-I", "-l", "-z", "-E", *(x for l in say for x in ("-e", l)), self.repo.version,
                                     *(["--", f"*{suffix}"] if re.fullmatch(r"\.\w+", suffix) else []), ok=(0, 1), most=5)
                    ask[path] += [f.decode("utf-8", "replace").split(":", 1)[1] for f in found.split(b"\0") if f][:20]
                except Unseen:
                    if self.until - time.monotonic() <= 0:
                        raise
        names = {p for path in ask for p in ask[path] if p != path}
        before = [f"{parent}:{p}" for p in names] if parent else []
        more, was_there = self.texts([self.tree[p][1] for p in names] + before), self.blobs(before)
        new = {p: Text(more.get(self.tree[p][1])).count - Text(more.get(f"{parent}:{p}")).count for p in names}
        stands = collections.Counter(line for lines in new.values() for line in lines)
        for path, result in missing:
            lost, moved = result["lost"], path not in self.tree
            for place in [p for p in dict.fromkeys(ask[path]) if p != path]:
                blob = self.tree[place][1]
                if lost == [None]:  # as a whole
                    if blob == ids[path][4] and was_there.get(f"{parent}:{place}", (None,))[0] != blob:
                        result.update(kept=result["added"], inside=0, lost=[])
                        places[path] = place
                        break
                    continue
                found = [l for l in lost if isinstance(l, str) and new[place][l]]
                if len([l for l in found if stands[l] <= 2]) * 2 >= len(lost):  # lines every file of that kind has say nothing about where it went
                    if moved:
                        result["kept"] = min(result["added"], result["kept"] + len(found))
                    else:
                        result["inside"] = min(result["added"] - result["kept"], result["inside"] + len(found))
                    lost = result["lost"] = [l for l in lost if l not in found]
                    places[path] = place
        return places

    def verdict(self, scored):
        """(state, share that is there as it was)."""
        total = lambda key, base: sum(min(r[base], FILE_WEIGHT) * r[key] / r[base] for _, r in scored if r[base])  # noqa: E731
        added = sum(min(r["added"], FILE_WEIGHT) for _, r in scored)
        removed = sum(min(r["removed"], FILE_WEIGHT) for _, r in scored)
        back = total("back", "removed") / removed if removed else 0
        if not added:
            kept = 1 - back
            return ("empty" if not removed else "whole" if not back else "reverted" if kept < GONE_BELOW else "minor" if kept >= KEPT_ENOUGH else "back"), kept
        kept, inside = total("kept", "added") / added, total("inside", "added") / added
        undone = any(r["undone"] for _, r in scored) or back >= 0.5
        if kept + inside < GONE_BELOW:
            return "reverted" if undone else "gone", kept
        if undone:
            return "back", kept
        if kept > 0.9999:
            return "whole", 1
        return ("minor" if kept >= KEPT_ENOUGH else "part"), kept

    def around(self, rows, scored, places):
        """(what stands now where the lost lines stood, the share of the change that is gone with nothing in its place, the share that only has
        another value or name there now). The answer of the director holds as long as the first is the same; lines rewritten where they stood are
        later work, lines taken out are a loss."""
        ids, parts, cut, tuned, added = {r[0]: r for r in rows}, [], 0, 0, sum(min(r["added"], FILE_WEIGHT) for _, r in scored)
        for path, result in sorted(scored, key=lambda s: s[0]):
            if not result["lost"] and not result["back"]:
                continue
            new, now = ids[path][4], self.tree.get(places.get(path, path), (None, None))[1]
            text, out, again, was = now or "-", 0 if now else len(result["lost"]), 0, None
            if new and now and None not in result["lost"]:
                hunks, lost = [], {l for l in result["lost"] if isinstance(l, str)}
                diff = self.git("diff", "--no-ext-diff", "--no-textconv", "--no-color", "-U0", new, now).decode("utf-8", "replace")
                for hunk in re.split(r"(?m)^@@.*$", diff)[1:]:
                    sides = {s: [" ".join(l[1:].split()) for l in hunk.split("\n") if l.startswith(s) and l[1:].strip()] for s in "-+"}
                    here = [l for l in sides["-"] if l in lost]
                    if here or not lost:
                        hunks += sides["+"]
                        out += len(here) if len(sides["+"]) * 4 < len(sides["-"]) else 0
                        left = sides["+"][:200]
                        for line in here[:200]:
                            other = next((l for l in left if only_tuned(line, l)), None)
                            if other is None and left and len(line) >= 60 and ids[path][3]:
                                if was is None:
                                    was = self.git("diff", "--no-ext-diff", "--no-textconv", "--no-color", "-U0", ids[path][3], new).decode("utf-8", "replace")
                                    was = [[[" ".join(l[1:].split()) for l in h.split("\n") if l.startswith(s)] for s in "-+"] for h in re.split(r"(?m)^@@.*$", was)[1:]]
                                before = next((b[:50] for b, a in was if line in a), [])
                                other = next((l for l in left if still_said(before, line, l)), None)
                            if other is not None:
                                left.remove(other)
                                again += 1
                text = "\n".join(hunks)
            if result["added"]:
                cut += min(result["added"], FILE_WEIGHT) * min(1, out / result["added"])
                tuned += min(result["added"], FILE_WEIGHT) * min(1, again / result["added"])
            parts.append(f"{path}\0{sorted(map(str, result['lost']))}\0{result['back']}\0{text}")
        return "\1".join(parts), cut / added if added else 0, tuned / added if added else 0

    def look(self, full):
        """{"state": one of STATES_OF, "in": is the commit itself in the version, "kept": share, "files": the files that lost something, ...}."""
        version = self.repo.version
        code, _ = git(self.repo.folder, "merge-base", "--is-ancestor", full, version, timeout=max(0.1, self.until - time.monotonic()))
        inside = {0: True, 1: False}.get(code)
        parent, rows = self.change(full)
        home = self.repo.records
        rows = [r for r in rows if not (home and r[0].startswith(home + "/"))] or rows  # the records are written all day: not what was asked for
        sampled = len(rows) > LOOK_FILES
        if sampled:
            rows = [rows[n * len(rows) // LOOK_FILES] for n in range(LOOK_FILES)]
        if self.tree is None:
            raise Unseen("讀不到版本的檔案清單")
        out = {"in": inside, "sampled": sampled, "files": [], "moved": [], "paths": [r[0] for r in rows]}
        if not rows:
            return {**out, "state": "empty" if inside else "missing", "kept": 0}
        if all(r[3] != r[4] and self.tree.get(r[0], (None, None))[1] == r[4] for r in rows):
            return {**out, "state": "whole", "kept": 1}
        fork = None
        if not inside:
            fork = self.git("merge-base", full, version, ok=(0, 1)).decode().strip() or None
        texts = self.texts([x for r in rows for x in (r[3], r[4], self.tree.get(r[0], (None, None))[1])] + ([f"{fork}:{r[0]}" for r in rows] if fork else []))
        forks = {r[0]: texts.get(f"{fork}:{r[0]}") or b"" for r in rows} if fork else None
        scored = self.score(rows, self.tree, texts, forks)
        places = self.elsewhere(rows, scored, texts, parent)
        state, kept = self.verdict(scored)
        if not inside and state != "whole":
            landed = None if state == "empty" else self.landed(rows, texts, forks, fork, {p for p, r in scored if r["lost"] or r["back"]})
            if landed:
                out["landed"] = landed
            elif inside is None:
                raise Unseen("看不出在不在歷史裡")
            else:
                state, title = "missing", self.git("log", "-1", "--format=%s", full).decode("utf-8", "replace").strip()
                with contextlib.suppress(Unseen):  # a title proves nothing, but it helps to find the commit that is meant
                    out["same_title"] = self.git("log", "-F", f"--grep={title}", "-1", "--format=%h", *([f"{fork}..{version}"] if fork else [version]),
                                                 most=5).decode().strip() if len(title) >= 12 else ""
        out.update(state=state, kept=round(kept, 3), moved=[f"{a.rsplit('/', 1)[-1]} 搬到 {b}" for a, b in places.items()][:3],
                   files=[p for p, r in sorted(scored, key=lambda s: -(len(s[1]["lost"]) + s[1]["back"])) if r["lost"] or r["back"]][:3])
        if state in ("part", "back", "gone", "reverted"):
            text, cut, tuned = self.around(rows, scored, places)
            if state == "part" and kept >= HALF and cut < CUT:
                out["state"] = "minor"
            else:
                if state == "gone" and tuned >= TUNED:
                    out["state"] = "tuned"
                out["key"] = hashlib.sha1(f"{full}\0{text}".encode("utf-8")).hexdigest()[:8]
        return out

    def landed(self, rows, texts, forks, fork, lost):
        """The commit of the delivered history that had all of it once (squashed or picked, and changed later), or None."""
        paths = [r[0] for r in rows][:50]
        old = self.git("log", f"--max-count={LANDINGS}", "--format=%H", *([f"{fork}..{self.repo.version}"] if fork else [self.repo.version]),
                       "--", *(f":(literal){p}" for p in paths)).decode().split()
        ids = self.blobs([f"{c}:{r[0]}" for c in old for r in rows])
        for row in sorted(rows, key=lambda r: r[0] not in lost):  # the files that lost most first: they soon leave no version to look at
            here = {c: ids.get(f"{c}:{row[0]}", (None,))[0] for c in old}
            more = {b for b in here.values() if b and b != row[4]}
            texts.update(self.texts([b for b in more if b not in texts]))
            fits = {row[4]}
            for blob in [*more, None]:
                (_, r), = self.score([row], {row[0]: (row[2], blob)} if blob else {}, texts, forks)
                if r["kept"] == r["added"] and not r["back"]:
                    fits.add(blob)
                if self.until - time.monotonic() <= 0:
                    raise Unseen("時間到")
            old = [c for c in old if here[c] in fits]
            if not old:
                return None
        return old[0]

    # what was found is kept: a commit against a version never changes

    def recall(self):
        if self.repo.director is None:
            return
        try:
            data = json.loads((_load("_runtime").state_home(self.repo.director) / DELIVERED).read_text(encoding="utf-8"))
            rows, before = dict(data["commits"]), data["version"]
            if data["rules"] != RULES:
                return
            if before != self.repo.version:  # another version: what is whole stays so while nobody touched its files
                touched = set(self.git("diff", "--name-only", "--no-renames", "-z", before, self.repo.version, most=5).decode("utf-8", "replace").split("\0"))
                rows = {k: r for k, r in rows.items() if r["state"] == "whole" and not r["moved"] and not touched & set(r["paths"])}
            self.kept = rows
        except (OSError, ValueError, KeyError, TypeError, AttributeError, Unseen):
            pass

    def keep(self):
        if not self.new or self.repo.director is None:
            return
        try:
            path = _load("_runtime").state_home(self.repo.director) / DELIVERED
            _load("_runtime").ready_state_dir(path.parent)
            _load("_common").write_json_atomic(path, {"rules": RULES, "version": self.repo.version, "commits": {**self.kept, **self.new}})
        except OSError:
            pass
        self.new = {}

    def of(self, full):
        """What `look` says of one commit, or state "unseen" with the reason; `late`: the time for all of them was over."""
        self.clock.until = time.monotonic() + ONE_COMMIT
        try:
            found = self.kept.get(full) or self.look(full)
            self.new[full] = found
            return found
        except (Unseen, ValueError, IndexError, KeyError, OSError) as error:
            return self.unseen(full, error)

    def unseen(self, sha, error):
        return {"state": "unseen", "in": None, "why": str(error), "late": time.monotonic() >= self.end, "kept": 0, "files": [], "moved": [], "paths": [],
                "key": hashlib.sha1(f"{sha}\0{self.repo.version}".encode()).hexdigest()[:8]}

    def ask(self, shas):
        """{number as written: what is left of it, or None: no commit here} for all of them, some at a time, within the time there is."""
        shas = [s for s in dict.fromkeys(shas) if s not in self.found]
        if not shas:
            return self.found
        self.end = time.monotonic() + (COMMIT_QUICK if self.repo.quick else COMMIT_SECONDS)
        self.clock.until = self.end
        try:
            rows = self.git("cat-file", "--batch-check", ask="".join(f"{s}^{{commit}}\n" for s in shas).encode()).splitlines()
        except Unseen as error:  # not even which of the numbers are commits here
            self.found.update({s: self.unseen(s, error) for s in shas})
            return self.found
        full = {s: row.split()[0].decode() for s, row in zip(shas, rows) if re.fullmatch(rb"[0-9a-f]+ commit \d+", row)}
        self.found.update({s: None for s in shas if s not in full})
        if full:
            self.recall()
            with contextlib.suppress(Unseen):
                if set(full.values()) - set(self.kept):
                    self.tree = self.files(self.repo.version)
            with concurrent.futures.ThreadPoolExecutor(max_workers=6) as pool:
                self.found.update(zip(full, pool.map(self.of, full.values())))
        return self.found


def switch_value(text, path, name):
    """The value a switch has in a file's text (lower case), or None."""
    if path.lower().endswith(".json"):
        try:
            value = json.loads(text.lstrip("\ufeff"))
            for part in name.split("."):
                value = value[part]
            return json.dumps(value).strip('"').lower()
        except (ValueError, KeyError, TypeError):
            pass
    found = re.search(r"(?m)^\s*[\"']?" + re.escape(name.split(".")[-1]) + r"[\"']?\s*[:=]\s*[\"']?([\w.+-]+)", text)
    return found.group(1).lower() if found else None


def off_switches(text, path):
    """Names of the switches that are off in one flags file."""
    if path.lower().endswith(".json"):
        try:
            data = json.loads(text.lstrip("\ufeff"))
        except ValueError:
            return []
        out = []

        def look(value, trail):
            if isinstance(value, dict):
                for key, inner in value.items():
                    look(inner, trail + [str(key)])
            elif value is False or (isinstance(value, str) and value.lower() in ("off", "disabled")):
                out.append(".".join(trail[:-1] if len(trail) > 1 and trail[-1].lower() in
                                    ("enabled", "on", "active", "default", "value", "state") else trail))
        look(data, [])
        return out
    return [m.group(1) for m in map(OFF_LINE.match, text.splitlines()) if m]


def switch_files(paths):
    """The files whose name says they hold switches (feature-flags.json, switches.yaml), third-party folders left out."""
    out = []
    for path in paths:
        pure = pathlib.PurePosixPath(path)
        words = {w.lower() for w in re.findall(r"[A-Z]?[a-z]+|[A-Z]+", pure.stem)}
        if pure.suffix.lower() in SWITCH_TYPES and words & SWITCH_WORDS \
                and not any(p.lower() in scope.THIRD_PARTY | {"test", "tests", "samples", "fixtures"} for p in pure.parts[:-1]):
            out.append(path)
    return out


def names(text, word):
    """Is the word in the text as a name of its own?"""
    return bool(re.search(r"(?<![\w./-])" + re.escape(word) + r"(?![\w/-])", text, re.A))


# ---- the four looks ----

def delivered_code(left, proof):
    """(the code, how it holds: "whole", "minor", "empty", "read" or None) of one commit. What the director wrote behind 看過 k... holds for this
    very state of the lines, and only for a commit that is, or once was, in the version: what never got there needs no reading but a merge."""
    state = left["state"]
    if state in ("whole", "minor", "empty"):
        return None, state
    if left.get("key") and any(key.lower() == left["key"] and len(re.findall(r"\w", why)) >= 2 for key, why in LOOKED_AT.findall(proof)):
        return None, "read"
    return {"part": "REQUEST_CHANGED_LATER", "tuned": "REQUEST_CHANGED_LATER", "back": "REQUEST_CHANGED_LATER", "unseen": "REQUEST_UNSEEN"}.get(state, "REQUEST_NOT_DELIVERED"), None


def delivered_words(sha, left):
    """`a1b2c3d4e5 只剩一部分 40%，menu.py，k1a2b3c4d`: no line of the file is shown, it may be a secret."""
    share = f" {min(99, int(left['kept'] * 100))}%" if left["state"] in ("minor", "part", "back") or left["state"] == "missing" and left["kept"] >= 0.1 else ""
    return "，".join([f"{sha[:10]} {STATES_OF[left['state']]}{share}", *([left["why"]] if left.get("why") else []), *left["moved"][:1],
                     *([f.rsplit("/", 1)[-1] for f in left["files"][:2]] if not left["moved"] else []), *([f"版本裡同標題的是 {left['same_title']}"] if left.get("same_title") else []), *([f"k{left['key']}"] if left.get("key") else [])])


# ---- KI-465, KI-466: the checks the project wrote behind 檢查, on the delivered version ----
# Three answers: ok, no (it ran and did not pass), unknown (it could not run, and that is neither). Ideas: GSD Core docs/adr/1606 and
# verify-command-path-grounding (MIT, Copyright (c) 2026 Open GSD), Spec Kitty acceptance/matrix.py (MIT, Copyright GitHub, Inc., (c) 2026 Open
# Kitty Community), SpecGuard "change red" (MIT, Copyright (c) 2024 SpecGuard), govctl verification runner (MIT, Copyright (c) 2026 govctl-org).

CHECK_SECONDS, CHECKS_SECONDS = 300, 900  # one check, and all of them with the second runs
PROVE_BYTES = 300 * 1024 * 1024  # a larger version is not written to a temporary folder
IN_SHELL = {"cd", "echo", "type", "dir", "set", "if", "for", "exit", "ver", "call", "copy", "del", "test", "true", "false", "[", "export", ".", "source"}
RUNNERS = re.compile(r"(?:python[\d.]*|py|node|bash|sh|pwsh|powershell|ruby|perl)(?:\.exe)?", re.I)
NO_PROGRAM = re.compile(r"is not recognized as an internal or external command|不是內部或外部命令|不是内部或外部命令|can't open file '|: command not found", re.I)
NO_MODULE = re.compile(r"No module named ['\"]?([\w.]+)|Cannot find (?:module|package) ['\"]([^'\"]+)['\"]")
TEST_PATH = re.compile(r"(?:^|/)(?:tests?|specs?|__tests__|e2e|selftests?)/|(?:^|/)test_[^/]*$|[._-](?:test|spec)\.[^/]+$", re.I)
ABSENT = re.compile(r"沒有\s*`([^`]+)`\s*(?:在|於)\s*`?([^\s`|，。；]+)`?")
ABSENT_FIELD = re.compile(r"\bABSENT\s*[:：]\s*(?:`([^`]+)`|(\S(?:[^`|]*?\S)?))\s+in\s+`?([^\s`|，。；]+)`?")  # 6.1.0 (KI-515): the same as a field, in any language


def words_in(command):
    try:
        return [w.strip("\"'") for w in shlex.split(command, posix=False)]
    except ValueError:
        return []


def scripts_in(command):
    """[(a file a runner such as python is to run, is it a module after -m)] of a command."""
    out, rest = [], iter(words_in(command))
    for word in rest:
        if RUNNERS.fullmatch(word.replace("\\", "/").rsplit("/", 1)[-1]):
            for word in rest:
                if word in ("-X", "-W"):
                    next(rest, None)
                elif word == "-m":
                    out.append((next(rest, "").replace(".", "/") + ".py", True))
                    break
                elif not word.startswith("-"):
                    out.append((word, False))
                    break
                elif word in ("-c", "-e", "-p", "-", "-Command", "--eval"):
                    break
    return out


def cannot_start(command, root):
    """Why this command cannot even start, or None. The Windows shell answers 1 for a program that is not there, as a check that fails does, so it is
    looked at before. Only the first command; what cannot be read for sure is just run."""
    first = re.match(r"\s*(?:\"([^\"]+)\"|'([^']+)'|([^\s;&|<>()]+))", command)
    first = next(filter(None, first.groups())) if first else ""
    if not first or first[0] in "$%@!" or "=" in first or first.lower() in IN_SHELL:
        return None
    if not shutil.which(first) and not shutil.which(str(pathlib.Path(root, first))) and not pathlib.Path(root, first).exists():
        return f"找不到程式 {first}"
    if RUNNERS.fullmatch(first.replace("\\", "/").rsplit("/", 1)[-1]):
        for word, module in scripts_in(command)[:1]:
            if not module and re.search(r"\.\w{1,4}$", word) and not re.search(r"[$%*]", word) and not pathlib.Path(root, word).exists():
                return f"找不到檔案 {word}"
    return None


def end_tree(proc):
    """End a check that took too long, with what it started: ending only the shell leaves the real program running."""
    tree = _load("proc_tree")  # each member is ended only while it still is the process that was written down (KI-104)
    with contextlib.suppress(OSError, ValueError, subprocess.SubprocessError):
        tree.end_tree(tree.snapshot(proc.pid))
    with contextlib.suppress(OSError):
        proc.kill()
    with contextlib.suppress(subprocess.TimeoutExpired):
        proc.wait(10)


def files_below(folder):
    """Every file below FOLDER; a link or a junction counts as a file and is never gone into: it may lead to somebody's own files."""
    for entry in os.scandir(folder):
        linked = entry.is_symlink() or getattr(entry.stat(follow_symlinks=False), "st_file_attributes", 0) & 0x400
        if linked or not entry.is_dir(follow_symlinks=False):
            yield pathlib.Path(entry.path)
        else:
            yield from files_below(entry.path)


class Checks:
    """The checks of the request table, each once, within one time for all of them, and only where the folder is the delivered version."""

    def __init__(self, repo, prove=False, seconds=None):
        self.repo, self.prove, self.did, self.end = repo, prove, {}, time.monotonic() + (seconds or CHECKS_SECONDS)
        self.home = self.tree = self.no_tree = None
        self.begun = False
        self.files, self.base = set(), {}

    def off_version(self):
        """Why this folder is not the delivered version, or "". The records of the director are written all day and do not count."""
        head = self.repo.commit("HEAD") if self.repo.version else None
        if not head:
            return "這裡找不到交付版"
        if head != self.repo.version:
            return f"資料夾現在是 {head[:10]}，交付版是 {self.repo.version[:10]}"
        code, out = git(self.repo.folder, "--no-optional-locks", "status", "--porcelain", "-z",
                        "--untracked-files=" + ("no" if self.begun else "normal"))  # what the checks themselves leave behind is not somebody's work
        home = self.repo.records
        left = [p[3:] for p in out.split("\0") if p[2:3] == " " and not (home and (p[3:] + "/").startswith(home + "/"))]
        return "看不出有沒有未提交的檔" if code else f"有 {len(left)} 個檔沒提交，例如 {left[0]}" if left else ""

    def start(self, command, root, env=None):
        """(ok | no | unknown, why) of one run in ROOT."""
        why, left = cannot_start(command, root), min(CHECK_SECONDS, self.end - time.monotonic())
        if why or left < 1:
            return "unknown", why or "總時間用完了，還沒跑"
        with tempfile.TemporaryFile() as said:
            try:
                proc = subprocess.Popen(command, shell=True, cwd=root, stdin=subprocess.DEVNULL, stdout=said, stderr=subprocess.STDOUT, env=env,
                                        start_new_session=os.name != "nt")
            except (OSError, ValueError) as error:
                return "unknown", f"跑不起來（{type(error).__name__}）"
            try:
                code = proc.wait(left)
            except subprocess.TimeoutExpired:
                end_tree(proc)
                return "unknown", f"{left:.0f} 秒沒跑完"
            said.seek(max(0, said.seek(0, os.SEEK_END) - 65536))
            data = said.read()
        try:
            text = data.decode("utf-8")
        except UnicodeDecodeError:
            text = data.decode("oem" if os.name == "nt" else "utf-8", "replace")
        if code == 0:
            return "ok", "exit 0"
        missing = [a or b for a, b in NO_MODULE.findall(text)][-1:]
        if code in (126, 127, 9009) or NO_PROGRAM.search(text[-3000:]):
            return "unknown", f"有程式不存在或跑不起來（exit {code}）"
        if missing and not missing[0].startswith(".") and (pathlib.PurePath(missing[0]).is_absolute() or not self.own(missing[0])):
            return "unknown", f"沒有裝或找不到 {pathlib.PurePath(missing[0]).name}"
        return "no", f"exit {code}"

    def own(self, name):
        """Is this module one the project has, or had: then it is not a program somebody forgot to install."""
        top = re.split(r"[./]", name)[0]
        code, out = git(self.repo.folder, "log", "-1", "--format=%h", self.repo.version, "--", f":(top,glob)**/{top}.*", f":(top,glob)**/{top}/**")
        return bool(code or out.strip())

    def run(self, command):
        """(ok | no | unknown | off, why): `off` is not run, because this folder is not the delivered version."""
        if command not in self.did:
            why = self.off_version()
            self.begun = self.begun or not why
            self.did[command] = ("off", why) if why else self.start(command, self.repo.folder, {**os.environ, "PYTHONDONTWRITEBYTECODE": "1"})
        return self.did[command]

    # does the check see the change at all: the same check without it, in a folder of its own

    def place(self):
        """The delivered version in a temporary folder and the environment for it, once; raises Unseen with the reason."""
        if self.no_tree:
            raise Unseen(self.no_tree)
        if self.tree is None:
            try:
                code, out = git(self.repo.folder, "ls-tree", "-r", "-l", "--full-tree", self.repo.version)
                size = sum(int(row.split()[3]) for row in out.splitlines() if row.split()[3].isdigit()) if code == 0 else None
                if size is None or size > PROVE_BYTES or shutil.disk_usage(tempfile.gettempdir()).free < size * 2 + 2 ** 28:
                    raise Unseen("版本太大或暫存空間不夠")
                if self.repo.folder.resolve() in [pathlib.Path(tempfile.gettempdir()).resolve(), *pathlib.Path(tempfile.gettempdir()).resolve().parents]:
                    raise Unseen("暫存資料夾在專案裡面")
                self.home = pathlib.Path(tempfile.mkdtemp(prefix="dw_check_")).resolve()
                tree = self.home / "version"
                tree.mkdir()
                _load("evidence_record").materialize(self.repo.folder, self.repo.version, tree)
            except Exception as error:  # noqa: BLE001 - said; it is no answer
                self.no_tree = str(error)[:80] if isinstance(error, Unseen) else f"暫存的一份寫不出來（{type(error).__name__}）"
                raise Unseen(self.no_tree)
            self.tree, self.files = tree, set(files_below(tree))
        return self.tree

    def surroundings(self):
        """The environment without what leads back to the user's own folder."""
        own = self.spelled()
        leads = lambda text: any(o in text.replace("\\", "/").lower() for o in own)  # noqa: E731
        env = {k: v for k, v in os.environ.items() if k.upper() == "PATH" or not leads(v) and k.upper() not in ("GIT_DIR", "GIT_WORK_TREE", "GIT_INDEX_FILE", "GIT_COMMON_DIR")}
        env.update({k: os.pathsep.join(p for p in v.split(os.pathsep) if not leads(p)) for k, v in env.items() if k.upper() == "PATH"})
        return {**env, "GIT_CEILING_DIRECTORIES": str(self.home), "PYTHONDONTWRITEBYTECODE": "1"}

    def spelled(self):
        """The user's folder as a command may write it."""
        out = set()
        for folder in (self.repo.folder.absolute(), self.repo.folder.resolve()):
            text = folder.as_posix().lower()
            out |= {text, re.sub(r"^([a-z]):", r"/\1", text)}
        return out

    def clean(self):
        for path in [p for p in files_below(self.tree) if p not in self.files]:
            with contextlib.suppress(OSError):
                path.unlink()

    def sees(self, command, commits):
        """(yes | no | unknown, why): does the check, which passes, fail when what these commits changed is taken out? The files they changed are put
        back to what they were before; tests and the files the command names stay. Nothing of the user's folder is touched."""
        text = command.replace("\\", "/").lower()
        if any(own in text for own in self.spelled()) or re.search(r"\.\.(?:/|\s|$)|\bcd\s+(?:/d\s+)?[\"']?(?:[a-z]:|[/~%$])", text):
            return "unknown", "指令寫了固定的路徑，會跑到別的資料夾"
        try:
            place = self.place()
            code, prefix = git(self.repo.folder, "rev-parse", "--show-prefix")
            root, env = place / prefix.strip(), self.surroundings()
            if command not in self.base:
                self.base[command] = self.start(command, root, env)
            if self.base[command][0] != "ok":
                return "unknown", f"在另外寫出來的一份裡本來就跑不過（{self.base[command][1]}）"
            before = self.before(command, commits)
            if not before:
                return "unknown", "只改了測試、紀錄或檢查本身"
            kept = {place / p: (place / p).read_bytes() if (place / p).is_file() else None for p in before}
            if all(kept[place / p] == data for p, data in before.items()):
                return "unknown", "交付版和修改前一樣"
            self.clean()
            try:
                self.write({place / p: data for p, data in before.items()})
                state, why = self.start(command, root, env)
            finally:
                self.write(kept)
                self.clean()
        except Unseen as error:
            return "unknown", str(error)
        except (OSError, subprocess.SubprocessError) as error:  # the folder may be half changed now: nothing more is tried in it
            self.no_tree = f"暫存的一份改不了（{type(error).__name__}）"
            return "unknown", self.no_tree
        return {"ok": "no", "no": "yes"}.get(state, "unknown"), why

    def before(self, command, commits):
        """{path: what the file held before the first of these commits, None: it was not there}."""
        named = {re.sub(r"^(?:\./)+", "", w.replace("\\", "/").split("::")[0]) for w in [*words_in(command)[:1], *(w for w, _ in scripts_in(command))]}
        home, out = self.repo.records, {}
        code, order = git(self.repo.folder, "log", "--no-walk=sorted", "--format=%H", *commits)
        for sha in reversed(order.split()) if code == 0 else []:
            code, paths = git(self.repo.folder, "diff-tree", "-r", "-m", "--first-parent", "--root", "--no-renames", "--no-commit-id", "--name-only", "-z", sha)
            for path in paths.split("\0") if code == 0 else []:
                if not path or path in out or path in named or any(path.endswith("/" + n) for n in named if "/" in n) or TEST_PATH.search(path) or home and path.startswith(home + "/"):
                    continue
                done = subprocess.run(["git", "-C", str(self.repo.folder), "cat-file", "blob", f"{sha}^:{path}"], capture_output=True, timeout=60)
                out[path] = done.stdout if done.returncode == 0 else None
        return out

    @staticmethod
    def write(files):
        for path, data in files.items():
            if data is None:
                path.unlink() if path.is_file() else None
            else:
                path.parent.mkdir(parents=True, exist_ok=True)
                path.write_bytes(data)

    def close(self):
        if self.home:
            shutil.rmtree(self.home, ignore_errors=True)
            self.home = self.tree = None


def still_there(repo, text, where):
    """(present | absent | unknown, why): is TEXT, letter for letter, in WHERE of the delivered version? A place that is not there and a word that never
    was in the project are unknown: both look like "gone" and mostly are a slip of the pen. Binary files and the records are not looked at."""
    where = where.replace("\\", "/").rstrip("/")
    where = where[2:] if where.startswith("./") else where
    place = [] if where in ("", ".") else [where]
    if repo.version is None:
        return "unknown", "這裡找不到交付版"
    if place:
        code, out = git(repo.folder, "ls-tree", "--name-only", repo.version, "--", where)
        if code or not out.strip():
            return "unknown", f"交付版沒有 {where}；整個拿掉的，改寫上一層資料夾"
    skip = [":(exclude,glob)**/REQUESTS.md", *([f":(exclude,top){repo.records}"] if repo.records else [])]
    code, out = git(repo.folder, "grep", "-I", "-l", "-F", "-e", text, repo.version, "--", *(place or ["."]), *skip)
    if code == 0:
        files = [line.split(":", 1)[-1] for line in out.splitlines()]
        return "present", f"還在 {files[0]}" + (f" 等 {len(files)} 個檔" if len(files) > 1 else "")
    if code != 1:
        return "unknown", "git 查詢失敗"
    code, out = git(repo.folder, "log", "-1", "--format=%h", "-S", text, repo.version, "--", *(place or ["."]), *skip)
    return ("unknown", "查詢失敗") if code else ("absent", "不在了") if out.strip() else ("unknown", "這個字從來沒有出現過，可能打錯")


def looked_keys(text):
    """The k-numbers the director wrote a reason behind (看過 k1a2b3c4d 一句原因), anywhere in TEXT: these things are not listed again."""
    return {key.lower() for line in text.splitlines() for key, why in re.findall(r"看過[\s*`]*k([0-9a-f]{8})[`*]*([^；;|]*)", line, re.I) if len(re.findall(r"\w", why)) >= 2}


def mark_of(*parts):
    return hashlib.sha1("\0".join(map(str, parts)).encode("utf-8")).hexdigest()[:8]


def check_requests(rows, repo, today, run=False):
    """({code: [ids]}, {what: number}) of the request table. run: False, True, or the Checks to run the commands with."""
    found, seen = {}, {"commits": 0, "switches": 0, "commands": 0, "not_run": 0, "words_only": 0, "later": 0, "read": 0, "minor": [], "empty": [], "other": [], "sampled": [],
                       "gone": 0, "unknown": [], "untried": [], "held": set()}
    checks = run if isinstance(run, Checks) or not run else Checks(repo)

    def say(code, name):
        found.setdefault(code, []).append(name)

    def numbers(proof):  # a number with letters and digits, or one behind the word 提交 / commit
        return [(word, sha) for word, sha in dict.fromkeys(SHA.findall(proof)) if word or re.search(r"[a-f]", sha, re.I) and re.search(r"\d", sha)]
    named = [sha for cells in rows if len(cells) == 7 and cells[3] == "已生效" for _, sha in numbers(cells[4])]
    if repo.version is not None and named:
        repo.delivered.ask(named)
    for cells in rows:
        name = cells[0] or "（沒有編號）"
        if len(cells) != 7 or cells[3] not in STATES or blank(cells[1]):
            say("REQUEST_INCOMPLETE", name)
            continue
        _, _, how, state, proof, owner, due = cells
        if state == "未生效":
            date = as_date(due)
            if date is None or blank(how) or blank(owner):
                say("REQUEST_INCOMPLETE", name)
            elif date < today:
                say("REQUEST_OVERDUE", name)
            continue
        if blank(proof):
            say("REQUEST_NO_EVIDENCE", name)
            continue
        commands = list(dict.fromkeys(COMMAND.findall(how) + COMMAND.findall(proof)))
        if state == "不做":  # KI-466: only what the row itself offers as proof is looked at
            for path, key, want in dict.fromkeys(SWITCH.findall(proof)):
                text = repo.text(path.replace("\\", "/")) if repo.version else None
                got = switch_value(text, path, key) if text is not None else None
                seen["gone"] += got == want.lower()
                if got is None:
                    seen["unknown"].append(f"{name}（{'開關' if text is not None else '檔案'} {key if text is not None else path} 不在交付版裡）")
                elif got != want.lower():
                    say("REQUEST_STILL_THERE", f"{name}（{key}={got}，寫的是 {want}）")
            for text, where in dict.fromkeys([*ABSENT.findall(proof), *((a or b, c) for a, b, c in ABSENT_FIELD.findall(proof))]):
                got, why = still_there(repo, text, where)
                seen["gone"] += got == "absent"
                if got == "unknown":
                    seen["unknown"].append(f"{name}（{why}）")
                elif got == "present":
                    say("REQUEST_STILL_THERE", f"{name}（{why}）")
            for command in dict.fromkeys(COMMAND.findall(proof)):
                got, why = checks.run(command) if checks else ("", "")
                seen["not_run" if not checks else "commands"] += 1
                if got in ("unknown", "off"):
                    say("REQUEST_CHECK_UNKNOWN" if got == "unknown" else "REQUEST_CHECK_NOT_RUN", f"{name}（{why}）")
                elif got == "no":
                    say("REQUEST_STILL_THERE", f"{name}（檢查 {why}）")
            continue
        looked, commits, holds, dark = False, [], False, []
        # 6.0.0 (KI-382): the same thing written in two cells is one thing to look at
        switches = list(dict.fromkeys((path.strip().replace("\\", "/"), key, want.lower()) for path, key, want in SWITCH.findall(how) + SWITCH.findall(proof)))
        for word, sha in numbers(proof) if repo.version else []:
            left = repo.delivery(sha)
            if left is None:  # a commit of another repo, or a number that is none
                seen["other"] += [f"{name}（{sha[:10]}）"] if word else []
                continue
            looked = True
            if left["state"] == "unseen" and left["late"] and repo.quick:
                seen["later"] += 1
                continue
            seen["commits"] += 1
            seen["sampled"] += [f"{name}（{sha[:10]}）"] if left.get("sampled") else []
            commits += [sha]
            code, held = delivered_code(left, proof)
            holds = holds or held in ("whole", "minor", "read")
            if held in seen:
                seen[held] = seen[held] + 1 if held == "read" else seen[held] + [f"{name}（{delivered_words(sha, left)}）"]
            if not held:
                say(code, f"{name}（{delivered_words(sha, left)}）")
        for path, key, want in switches if repo.version else []:
            seen["switches"] += 1
            looked = True
            text = repo.text(path)
            got = switch_value(text, path, key) if text is not None else None
            holds = holds or got == want
            if got != want:
                say("REQUEST_SWITCH_OFF", f"{name}（{key}={got if got is not None else '找不到'}，要 {want}）")
        for command in commands:
            looked = True
            if not checks:
                seen["not_run"] += 1
                continue
            seen["commands"] += 1
            got, why = checks.run(command)
            holds = holds or got == "ok"
            if got in ("unknown", "off") and checks.prove:  # for a version for the user: whether it stops depends on the other proofs of the row
                dark.append((mark_of("unseen", name, command), got, why))
            elif got != "ok":
                say({"no": "REQUEST_CHECK_FAILED", "off": "REQUEST_CHECK_NOT_RUN"}.get(got, "REQUEST_CHECK_UNKNOWN"), f"{name}（{why}）")
            elif checks.prove:
                key = mark_of("proves", name, command, *commits)
                got, why = checks.sees(command, commits) if commits else ("unknown", "這一列沒有寫提交編號")
                if got == "unknown":
                    seen["untried"].append(f"{name}（{why}）")
                elif got == "no" and key not in looked_keys(proof):
                    say("REQUEST_CHECK_PROVES_NOTHING", f"{name}（k{key}）")
        for key, got, why in dark:
            if holds:
                say("REQUEST_CHECK_UNKNOWN" if got == "unknown" else "REQUEST_CHECK_NOT_RUN", f"{name}（{why}）")
            elif key not in looked_keys(proof):
                say("REQUEST_CHECK_UNSEEN", f"{name}（{why}{'；切到要發的提交、把檔提交掉再跑' if got == 'off' else ''}，k{key}）")
        if holds or any(key in looked_keys(proof) for key, _, _ in dark):
            seen["held"].add(name)
        if not looked:
            seen["words_only"] += 1
    return found, seen


def his_say(proof, director, his=None):
    """Does this cell point to words of the user: a decision of his on record, a message of his, or words he really said in a conversation of this project?"""
    his = _load("have_it").told_rows(director)[0] if his is None else his
    if any(re.search(rf"(?<![\w-]){re.escape(r[0])}(?![\w-])", proof) for r in his):
        return True
    heard, consent = _load("heard"), _load("consent")
    talks = [entry.get("transcript") for entry in heard.load_state(director)["sessions"].values() if isinstance(entry, dict)]
    words = [w for w in re.findall(r"「([^」]{2,})」", proof)]
    ids = re.findall(r"\b[0-9a-f]{8}-[0-9a-f-]{27}\b", proof)
    for path in [t for t in talks if t and pathlib.Path(t).is_file()]:
        with contextlib.suppress(Exception):
            if any(consent.find_words(path, w) for w in words):
                return True
        for ident in ids:
            with contextlib.suppress(Exception):
                said = consent.spoken(consent.place(path, ident)[0])
                if said and said.get("sure"):
                    return True
    return False


def no_end(rows, found, seen, director, repo):
    """6.1.0 (KI-542): {code: [row and his words]} of what has none of the three ends when a version for the user goes out: done, with something that is looked at again
    each time or the record of somebody who looked; replaced by his later words; put off with his yes. His words stand in it, so the reader sees what is missing."""
    out, his = {}, _load("have_it").told_rows(director)[0]
    named = lambda cells: f"{cells[0]}「{cells[1][:60]}」"  # noqa: E731
    for cells in rows:
        if len(cells) != 7 or cells[3] not in STATES or blank(cells[1]):
            continue
        if cells[3] != "已生效":
            if not his_say(f"{cells[4]} {cells[6]}", director, his):
                out.setdefault("REQUEST_NOT_AGREED", []).append(named(cells))
        elif cells[0] not in seen["held"] and not blank(cells[4]):
            papers = re.findall(r"[\w./\\~-]+\.(?:md|txt|json|png|jpe?g|webp|mp4|html)\b", COMMAND.sub("", cells[4]))
            if not any((pathlib.Path(base) / p.replace("\\", "/")).is_file() for p in papers for base in (director, repo)):
                out.setdefault("REQUEST_NOT_PROVED", []).append(named(cells))
    if found.get("REQUEST_CHANGED_LATER"):
        words = {cells[0]: cells[1][:60] for cells in rows if len(cells) == 7}
        out["REQUEST_TURNED_BACK"] = [f"{x}「{words.get(re.split('（', x)[0], '')}」" for x in found["REQUEST_CHANGED_LATER"]]
    return out


def check_switches(repo, conf, records):
    """(names of undecided switches that are off, the files read)."""
    if repo.version is None:
        return [], []
    code, out = git(repo.folder, "ls-tree", "-r", "-z", "--name-only", repo.version)
    paths = [p for p in out.split("\0") if p] if code == 0 else []
    files = [str(p).replace("\\", "/") for p in conf["switch_files"]] if isinstance(conf.get("switch_files"), list) \
        else switch_files(paths)[:20]
    fine = SwitchesOk(conf)
    left, read_files = [], []
    for path in files:
        text = repo.text(path)
        if text is None:
            continue
        read_files.append(path)
        left += [n for n in off_switches(text, path) if n not in fine and n.split(".")[-1] not in fine
                 and not names(records, n) and not names(records, n.split(".")[-1])]
    return list(dict.fromkeys(left)), read_files


class SwitchesOk:
    """requests.switches_ok: names, or patterns like `dev-*`, each with its reason."""

    def __init__(self, conf):
        self.rows = list(conf["switches_ok"]) if isinstance(conf.get("switches_ok"), dict) else []

    def __contains__(self, name):
        return any(fnmatch.fnmatchcase(name, str(row)) for row in self.rows)


def blobs(repo, paths):
    """({path: text} of files of the delivered version, number left out because it is too much)."""
    ask = "".join(f"{repo.version}:{p}\n" for p in paths[:CODE_FILES]).encode("utf-8")
    try:
        data = subprocess.run(["git", "-C", str(repo.folder), "cat-file", "--batch"], input=ask, capture_output=True, timeout=60).stdout
    except (OSError, subprocess.SubprocessError):
        return {}, len(paths)
    out, at = {}, 0
    for path in paths[:CODE_FILES]:
        end = data.find(b"\n", at)
        head = data[at:end].split() if end >= 0 else []
        if len(head) != 3 or not head[2].isdigit():
            at = end + 1 if end >= 0 else len(data)
            continue
        size = int(head[2])
        if end + 1 + size <= CODE_BYTES:
            out[path] = data[end + 1:end + 1 + size].decode("utf-8-sig", "replace")
        at = end + 1 + size + 1
    return out, len(paths) - len(out)


def code_switches(repo, conf, records):
    """KI-374: (undecided names, names found, broken rows, files left out) of the switches in the project's code. Where they
    are is what the project says (switch_patterns); nothing is guessed."""
    rows, found, broken, missed = conf.get("switch_patterns"), [], [], 0
    rows = [rows] if isinstance(rows, dict) else rows if isinstance(rows, list) else []
    if repo.version is None or not rows:
        return [], [], [], 0
    code, out = git(repo.folder, "ls-tree", "-r", "-z", "--name-only", repo.version)
    paths = [p for p in out.split("\0") if p] if code == 0 else []
    for n, row in enumerate(rows, 1):
        try:
            match = re.compile(row["match"], re.M)
            covers = scope.matcher(row.get("files") or ["**"])
            if not match.groups:
                raise ValueError
        except (KeyError, TypeError, ValueError, AttributeError, re.error):
            broken.append(f"第 {n} 條（要有 match，裡面用括號圈出開關名）")
            continue
        texts, left = blobs(repo, [p for p in paths if covers(p)])
        missed += left
        here = [name for text in texts.values() for name in (next((g for g in m.groups() if g), None) for m in match.finditer(text)) if name]
        if not here:
            broken.append(f"第 {n} 條（{len(texts)} 個檔，0 個開關）")
        found += here
    found, fine = list(dict.fromkeys(found)), SwitchesOk(conf)
    return [n for n in found if n not in fine and not names(records, n)], found, broken, missed


# ---- KI-373: work that is in no commit ----

def touched(tree, path):
    """[(path, date)] of one line of git status: a new folder is opened (a checkout inside it is another project); a deleted
    file has the date of its folder."""
    full = pathlib.Path(tree, path)
    try:
        if not path.endswith("/"):
            return [(path, (full if os.path.lexists(full) else full.parent).lstat().st_mtime)]
        out = []
        for here, dirs, files in os.walk(full):
            if ".git" in dirs or ".git" in files:
                dirs[:] = []
                continue
            dirs[:] = [d for d in dirs if d.lower() not in scope.THIRD_PARTY]
            out += [(pathlib.Path(here, f).relative_to(tree).as_posix(), os.lstat(os.path.join(here, f)).st_mtime) for f in files]
            if len(out) >= WALK_FILES:
                break
        return out
    except OSError:
        return []


def tree_files(tree, seconds):
    """[(path, date)] of what is changed or new in a worktree and not committed; None: git gave no answer in time."""
    code, out = git(tree, "--no-optional-locks", "status", "--porcelain", "-z", "--untracked-files=normal", timeout=max(0.1, seconds))
    if code != 0:
        return None
    parts, files = iter(out.split("\0")), []
    for part in parts:
        if len(part) > 3:
            files += touched(tree, part[3:])
            if "R" in part[:2] or "C" in part[:2]:
                next(parts, None)  # the old name
    return files


def worktrees(repo):
    """[(folder, branch)] of every checkout of the repository that is there."""
    code, out = git(repo.folder, "worktree", "list", "--porcelain")
    found = []
    for block in out.replace("\r\n", "\n").split("\n\n") if code == 0 else []:
        lines = dict(line.partition(" ")[::2] for line in block.splitlines())
        if lines.get("worktree") and not {"prunable", "bare"} & set(lines) and pathlib.Path(lines["worktree"]).is_dir():
            found.append((lines["worktree"], lines.get("branch", "").replace("refs/heads/", "", 1)))
    return found


def check_worktrees(repo, conf, director, records, today, quick=False):
    """KI-373: (texts, worktrees looked at, not finished, not readable). quick: what was looked at lately is taken from the last
    time, and the time is short; the ones left come first the next time."""
    trees, state = worktrees(repo), _load("_runtime").state_home(director) / TREES
    try:
        kept = _load("_common").read_kept(state, {})
    except OSError:
        kept = {}
    now, new, failed = time.time(), {}, []
    ask = [t for t, _ in trees if not (quick and 0 <= now - (kept.get(t) or {}).get("at", 0) < TREES_FRESH)]
    ask.sort(key=lambda t: (kept.get(t) or {}).get("at", 0))
    end = time.monotonic() + (HOOK_SECONDS if quick else ALL_SECONDS)

    def one(tree):
        left = end - time.monotonic()
        if left <= 0:
            return tree, "late"
        files = tree_files(tree, min(left, TREE_SECONDS))
        return tree, files if files is not None else "late" if time.monotonic() >= end else "failed"
    with concurrent.futures.ThreadPoolExecutor(max_workers=8) as pool:
        for tree, files in pool.map(one, ask):
            if isinstance(files, list):
                new[tree] = {"at": now, "files": sorted(files, key=lambda f: f[1])[:WALK_FILES]}
            elif files == "failed":
                failed.append(tree)
    data = {t: new.get(t) or kept.get(t) for t, _ in trees if new.get(t) or kept.get(t)}
    if new:
        try:
            _load("_runtime").ready_state_dir(state.parent)
            _load("_common").write_kept(state, data, kept)
        except OSError:
            pass
    days = conf.get("results_days") if isinstance(conf.get("results_days"), int) else 7
    old = today - datetime.timedelta(days=days)
    fine = [str(g) for g in conf["results_ok"]] if isinstance(conf.get("results_ok"), dict) else []
    lines, texts = records.splitlines(), []
    home = pathlib.Path(director).resolve()
    for tree, branch in trees:
        name = pathlib.PurePath(tree).name
        if tree not in data or any(fnmatch.fnmatchcase(x, g) for g in fine for x in (name, branch) if x) \
                or decided_row([l for l in lines if names(l, name) or branch and names(l, branch)], today, director):
            continue
        here = scope.matcher([home.relative_to(pathlib.Path(tree).resolve()).as_posix() + "/**"]) \
            if pathlib.Path(tree).resolve() in home.parents else lambda path: False  # the records themselves are written all day
        skip = scope.matcher(fine) if fine else lambda path: False
        still = [(p, datetime.date.fromtimestamp(at)) for p, at in data[tree]["files"] if not here(p) and not skip(p)]
        still = [(p, at) for p, at in still if at <= old]
        if still:
            texts.append(f"{name}（{len(still)}{' 個以上' if len(still) >= WALK_FILES else ' 個'}檔，最後修改 {max(at for _, at in still)}，例如 {still[-1][0]}）")
    return texts, len(data), len([t for t, _ in trees if t not in data and t not in failed]), failed


def settled(cell_text, home=None):
    """Does this cell say that it is decided? The project's own words (project_rules decided_state) count too."""
    off, words = _load("_runtime").rule_words("decided_state", home)
    if off:
        return bool(re.search(DECIDED, cell_text, re.I))
    return bool(SETTLED.fullmatch(cell_text)) or cell_text.strip(" *`") in words


def decided_row(lines_of, today, home=None):
    """Does one of the record lines that name this result settle it: a cell that says the decision, or a date still to come?"""
    for line in lines_of:
        dates = [datetime.date.fromisoformat(d) for d in DATE.findall(line) if as_date(d)]
        cells = line.strip().strip("|").split("|") if line.lstrip().startswith("|") else []
        if any(d >= today for d in dates) or any(settled(c, home) for c in cells or [line]):
            return True
    return False


def in_trunk(repo, branches, home):
    """A question: is every commit of BRANCH in the trunk under another number? 6.2.0: asked once for the two commits; git worked it out again for eight branches
    at every start of a conversation, 1.4 to 2.1 seconds in one project. An answer git did not give is not kept."""
    common, path = _load("_common"), _load("_runtime").state_home(home) / IN_TRUNK if home else None
    _, trunk = git(repo.folder, "rev-parse", "--verify", "-q", f"refs/heads/{repo.trunk}")
    trunk = trunk.strip()
    try:
        book = common.read_kept(path, {}) if path else {}
    except OSError:
        book = {}
    known, answers = book.get(trunk) if isinstance(book.get(trunk), dict) else {}, {}

    def ask(branch):
        at = branches.get(branch)
        if trunk and at and isinstance(known.get(at), bool):
            answers[at] = known[at]
            return known[at]
        code, picked = git(repo.folder, "cherry", f"refs/heads/{repo.trunk}", f"refs/heads/{branch}", timeout=10)
        found = code == 0 and not any(l.startswith("+") for l in picked.splitlines())
        if trunk and at and code == 0:
            answers[at] = found
        return found

    def keep():
        if path and trunk and answers and answers != known:
            try:
                _load("_runtime").ready_state_dir(path.parent)
                common.write_json_atomic(path, {trunk: answers})  # only of this trunk, only what was asked now
            except OSError:
                pass  # asked again next time
    return ask, keep


def check_results(repo, conf, register, records, today, home=None):
    """KI-342: (undecided results, number looked at, number of branches kept on purpose)."""
    days = conf.get("results_days") if isinstance(conf.get("results_days"), int) else 7
    fine = conf.get("results_ok") if isinstance(conf.get("results_ok"), dict) else {}
    left, looked, kept, asked = [], 0, 0, 0
    old = today - datetime.timedelta(days=days)
    named = {}
    for line in records.splitlines():  # the record lines each branch name stands in, read once
        for word in {w.rstrip(".") for w in re.findall(r"[A-Za-z0-9_./-]+", line)}:
            named.setdefault(word, []).append(line)
    if repo.trunk:
        _, out = git(repo.folder, "for-each-ref", "--sort=-committerdate", "--no-merged", f"refs/heads/{repo.trunk}",
                     "--format=%(refname:short)\t%(committerdate:short)\t%(objectname)", "refs/heads")
        found = [line.split("\t") for line in out.splitlines() if line.count("\t") == 2]
        picked, keep = in_trunk(repo, {branch: at for branch, _, at in found}, home)
        for branch, stamp, _ in found:
            if KEPT.match(branch) or any(fnmatch.fnmatchcase(branch, str(g)) for g in fine):
                kept += 1
                continue
            looked += 1
            date = as_date(stamp)
            if date is None or date > old or decided_row(named.get(branch, []), today, home):
                continue
            if asked < CHERRY_LIMIT:  # a slow question: only for the newest ones, the ones that are shown
                asked += 1
                if picked(branch):
                    continue  # every commit is in the trunk under another number
            left.append(f"分支 {branch}（{stamp}）")
        keep()
    for header, cells in section(register, "成果"):
        what = cell(header, cells, "成果") or cells[0]
        if len([c for c in cells if not blank(c)]) < 2 or what.startswith("<"):
            continue
        looked += 1
        state, due = cell(header, cells, "狀態"), cell(header, cells, "期限")
        opened, until = as_date(cell(header, cells, "時間", "日期")), as_date(due)
        if settled(state, home) or (until and until >= today and not blank(cell(header, cells, "負責"))):
            continue
        if (opened and opened > old) and not (until and until < today):
            continue
        left.append(f"{cells[0]} {what[:20]}")
    return left, looked, kept


def correction_rows(text):
    """[(id, words, times, check)] of ANTI_REPEAT_INDEX.md's 使用者糾正過的事."""
    out = []
    for header, cells in section(text, "糾正"):
        words = cell(header, cells, "使用者")
        if blank(words) or words.startswith("<"):
            continue
        times = re.search(r"\d+", cell(header, cells, "次數"))
        out.append((cells[0], words, int(times.group(0)) if times else 1, cell(header, cells, "檢查")))
    return out


def said_before(director, prompt, least=0.5):
    """KI-343: (id, sentence) when the user's new message is much like a row of 使用者糾正過的事 or a decision of his, or None. Only the letters are
    compared (the share of the row's two-letter pieces the message has), no phrase like 講過 is looked for."""
    if not isinstance(prompt, str) or not prompt.strip() or prompt.lstrip().startswith("<"):
        return None
    def pieces(text):
        text = re.sub(r"[\W_]", "", text.lower())
        return {text[n:n + 2] for n in range(len(text) - 1)}
    words, best = pieces(prompt), None
    known = correction_rows(read(pathlib.Path(director) / LESSONS))
    try:
        known += [(r[0], r[6], r[2], "") for r in _load("have_it").told_rows(director)[0] if r[0] not in [k[0] for k in known]]
    except Exception:  # noqa: BLE001 - the corrections are looked at all the same
        pass
    for ident, said, times, how in known:
        row = pieces(said)
        share = len(row & words) / len(row) if len(row) >= 4 else 0
        if share >= least and (best is None or share > best[0]):
            best = (share, ident, said, times, how)
    if best is None:
        return None
    _, ident, said, times, how = best
    same, where = [], ident
    try:  # 6.1.0 (KI-542): where it stands, and what else of his is about the same
        have = _load("have_it")
        rows = have.told_rows(director)[0]
        mine = next((r for r in rows if r[0] == ident), None)
        where = f"{mine[3]}{'，' + mine[5] if mine[5] else ''}" if mine else f"{LESSONS} {ident}"
        same = [r[0] for r in have.his_near(said, director, 4) if r[0] != ident][:3]
    except Exception:  # noqa: BLE001 - the line itself is what counts
        pass
    return ident, (f"這句話和他講過的 {ident} 很像（「{said[:60]}」，已 {times} 次，記在 {where}）。是同一件事就說清楚：上次記了，這次為什麼沒用上"
            + (f"（檢查 {how} 沒抓到）" if not blank(how) else "") + f"；同類的一起改{'：' + '、'.join(same) if same else ''}；再跑 have_it.py again {ident} 記一次。不是就不用理")


def check_corrections(director, repo_folder, checks=None):
    """KI-343: (rows said twice or more with no check, number of rows). CHECKS, for a version for the user: a check written as `command` commit has to fail
    without that commit (Checks.sees), or the long words about the mistake must stay."""
    rows, left = correction_rows(read(director / LESSONS)), []
    for ident, _, times, how in rows:
        command, fix = re.search(r"`([^`]+)`", how), re.findall(r"\b[0-9a-f]{7,40}\b", re.sub(r"`[^`]*`", "", how))
        if checks and command and fix and (got := checks.sees(command[1], fix))[0] != "yes":
            left.append(f"{ident}（{'把修正拿掉，檢查照樣過，等於沒守住' if got[0] == 'no' else '試不出檢查有沒有用：' + got[1]}；長的說明先不要縮）")
            continue
        if times < 2:
            continue
        named = re.findall(r"[\w./\\-]+\.(?:py|sh|ps1|js|ts|cs|json|ya?ml)\b", how)
        there = [p for p in named if any((base / p.replace("\\", "/")).is_file() for base in
                                         (director, director.parent, pathlib.Path(repo_folder), director / "tools", director / "tools" / "local_checks"))]
        if blank(how):
            left.append(f"{ident}（{times} 次）")
        elif named and not there:
            left.append(f"{ident}（{times} 次，找不到 {named[0]}）")
    return left, len(rows)


# ---- KI-342: the lists of what is put off (「之後再做」) ----

LATER = "LATER.md"
OPEN_BOX = re.compile(r"(?m)^[ \t]*[-*+][ \t]+\[ \][ \t]+\S")
NO_LIST = re.compile(r"RESUME_(?:STATE|HISTORY)[^/]*$|(?:^|/)(?:orders|reports|reviews|templates|tools)/[^/]*$")  # files and folders of DW: read elsewhere
LATER_ENDS = ("已修", "不做", "有主", "不是項目")
LATER_COLUMNS = ("代號", "清單", "內容", "結果", "依據", "負責", "叫醒")
# a moment somebody can see: a work order, a decision or another numbered thing, a version, a day
WAKE = re.compile(r"(?<![A-Za-z0-9])(?:[A-Z][A-Z0-9]*(?:-[A-Z]+)*-\d+[\w.-]*|[vV]\d+[\w.+-]*|\d+\.\d+(?:\.\d+)*[\w.+-]*|\d{4}-\d{2}-\d{2})")
GONE = re.compile(r"[\s*`]*(?:取消|作廢|被取代|不做|撤回|cancelled|dropped|superseded(?:_by)?)[\s*`]*(?:[（(:：\s].*)?", re.I | re.S)


def later_key(line):
    """The code of one item: its first 120 letters without spaces, so a change of its progress is the same item and another matter is new."""
    return hashlib.sha1(re.sub(r"\s+", "", line)[:120].encode("utf-8")).hexdigest()[:12]


def later_items(text):
    """(line number, code, the line, its headings) of every table row and list line; code blocks and table headers left out. Two lines that
    are the same are two items."""
    lines, fence, seen, heads = text.split("\n"), False, {}, []
    rule = re.compile(r"^\|[\s:|-]+\|?\s*$")
    for n, line in enumerate(lines):
        if line.lstrip().startswith("```"):
            fence = not fence
        head = None if fence else re.match(r"(#+)\s+(.*)", line)
        if head:
            heads = [h for h in heads if h[0] < len(head.group(1))] + [(len(head.group(1)), head.group(2).strip())]
        if fence or rule.match(line) or line.startswith("|") and n + 1 < len(lines) and rule.match(lines[n + 1]):
            continue
        if line.startswith("|") or re.match(r"\s*(?:[-*]|\d+[.、)])\s+\S", line):
            key = later_key(line)
            seen[key] = seen.get(key, 0) + 1
            yield n + 1, key if seen[key] == 1 else f"{key}-{seen[key]}", line.strip(), " ".join(h for _, h in heads)


def later_table(path):
    """{code: {column: cell}} of the results (LATER.md, or the project's own .md / .tsv with the same first columns), None when it is not there."""
    if not path.is_file():
        return None
    text, header = read(path), None
    rows = [line.lstrip("# ").split("\t") for line in text.splitlines() if "\t" in line] if path.suffix.lower() == ".tsv" else table_rows(text)
    out = {}
    for cells in rows:
        cells = [c.strip().strip("`") for c in cells]
        if cells[0] == LATER_COLUMNS[0]:
            header = cells
        elif re.fullmatch(r"[0-9a-f]{12}(?:-\d+)?", cells[0]):
            head = header or LATER_COLUMNS
            out[cells[0]] = {name: cell(head, cells, name) for name in LATER_COLUMNS}
    return out


def later_paths(director, conf):
    """(registered lists, the table of results, files with open boxes nobody registered)."""
    named = conf.get("later_lists")
    named = [named] if isinstance(named, str) else [n for n in named or [] if isinstance(n, str)]
    at = lambda name: next((p for p in (director / name, director.parent / name) if p.is_file()), director / name)  # noqa: E731
    own = conf.get("later_outcomes")
    table = at(own) if isinstance(own, str) else director / LATER
    lists, fine = [at(n) for n in named], conf["later_ok"] if isinstance(conf.get("later_ok"), dict) else {}
    known = {p.resolve() for p in [*lists, table]}
    loose = [p for home, pattern in ((director.parent, "*.md"), (director.parent, "*/*.md"), (director, "*/*.md")) for p in sorted(home.glob(pattern))
             if not p.parent.name.startswith(("_", ".")) and p.resolve() not in known and not NO_LIST.search(p.as_posix())
             and not any(fnmatch.fnmatchcase(p.name, str(g)) for g in fine) and OPEN_BOX.search(read(p))]
    return lists, table, list(dict.fromkeys(loose))


def ended(ident, director, checkout):
    """Why this wake moment is over: the day is past, that version is out, that order is closed; None: it is still to come."""
    day = as_date(ident)
    if day:
        return "日期過了" if day < datetime.date.today() else None
    if re.fullmatch(r"[vV]?\d+(?:\.\d+)+\S*|[vV]\d+\S*", ident):
        name = "v" + ident.lstrip("vV")
        return "這一版出過了" if checkout.version and (checkout.commit(f"refs/tags/{name}") or checkout.commit(f"refs/tags/{name[1:]}")) else None
    log = read(director / "DIRECTOR_LOG.md")
    return "這張單結案了" if re.search(rf"(?m)^[\s*\-]*(?:DONE|CLOSED)\s+{re.escape(ident)}(?![\w-])", log) else None


def cancelled(register):
    """{ID or keyword: why} of what the register says is off: a row whose state cell is a cancel word or SUPERSEDED_BY, and 停做：keyword."""
    out = {}
    for cells in table_rows(register):
        if WAKE.fullmatch(cells[0]) and any(GONE.fullmatch(c) for c in cells[1:]):
            out[cells[0]] = f"{cells[0]} 已取消或被取代"
        for new in re.findall(r"取代\s*((?:DD|PO|OD|TODO|RULE|WO)-[\w.-]+)", " ".join(cells[1:])):
            if new != cells[0]:
                out[new] = f"{new} 被 {cells[0]} 取代"
    for word, (row, _) in _load("have_it").stopped_words(register).items():
        out[word] = f"{row} 停做「{word}」"
    return out


MENTIONS, HOLDS = "decision_mentions.json", ("算數", "不算")


def register_lines(register):
    """[(the decision a line belongs to, the line)] of the register; code blocks, table heads and empty lines left out."""
    out, ident, fence, lines = [], "", False, register.splitlines()
    for n, line in enumerate(lines):
        if line.lstrip().startswith("```"):
            fence = not fence
            continue
        if fence or not line.strip() or re.fullmatch(r"\|[\s:|-]+\|?\s*", line) or line.startswith("|") and re.fullmatch(r"\|[\s:|-]+\|?\s*", (lines + [""])[n + 1]):
            continue
        head = re.match(r"(?:#+\s*|[-*]\s+|\|\s*)?[*`~]*([A-Z][A-Z0-9]*(?:-[A-Z]+)*-\d+)(?![\w-])", line)
        ident = head[1] if head else "" if re.match(r"#", line) else ident
        out.append((ident, " ".join(line.split())))
    return out


def mentions_state(director):
    path = _load("_runtime").state_home(director) / MENTIONS
    data = _load("_common").read_kept(path, {})
    return path, {"own": dict(data.get("own") or {}), "read": dict(data.get("read") or {}), "seen": dict(data.get("seen") or {})}


def mentions(director, register, waiting, known=()):
    """[(key, the decision, the ID it names, the rows that wait for that, the line)] the director has not answered yet. A decision that others wait
    for is itself asked about once its text is another than when it was first seen. known: said by `cancelled` already."""
    wanted, lines = {}, register_lines(register)
    for where, what, text in waiting:
        for name in dict.fromkeys(WAKE.findall(text)):
            if not name[0].isdigit() and re.match(r"[A-Z][A-Z0-9]*(?:-[A-Z]+)*-\d", name) and name != where and not names(what.lstrip("|-*# `")[:len(name) + 1], name):
                wanted.setdefault(name, []).append(where)
    path, state = mentions_state(director)
    base = {k: dict(v) for k, v in state.items()}
    blocks, out, fresh = {}, [], False
    for ident, line in lines:
        blocks.setdefault(ident, []).append(line)
    mark = lambda *parts: hashlib.sha1("\0".join(parts).encode("utf-8")).hexdigest()[:8]  # noqa: E731
    for name, left in wanted.items():
        if name in known:
            continue
        if name in blocks:
            now = mark(*blocks[name])
            fresh = fresh or name not in state["own"]
            if state["own"].setdefault(name, now) != now:
                out.append((f"M-{mark(name, now)}", name, name, left, blocks[name][0]))
        out += [(f"M-{mark(name, line)}", ident or "登記", name, left, line) for ident, line in lines
                if ident != name and ident not in left and names(line, name)]
    rows, now = [row for row in dict((r[0], r) for r in out).values() if row[0] not in state["read"]], int(time.time())
    for row in rows:
        fresh = fresh or row[0] not in state["seen"]
        state["seen"].setdefault(row[0], now)
    if fresh:
        with contextlib.suppress(OSError):
            _load("_runtime").ready_state_dir(path.parent)
            _load("_common").write_kept(path, state, base)
    return sorted(rows, key=lambda row: -state["seen"][row[0]])  # what was written last comes first, before the old ones nobody answered


def answer_mentions(director, asked, keys, answer, note=""):
    """Write down what the director said of these mentions; the keys that are not on the list."""
    path, state = mentions_state(director)
    base = {k: dict(v) for k, v in state.items()}
    rows = {row[0]: row for row in asked}
    keys = list(rows) if keys == ["all"] else keys
    for key in keys:
        if key in rows:
            state["read"][key] = {"decision": rows[key][1], "name": rows[key][2], "answer": answer, "note": note,
                                  "at": datetime.datetime.now().astimezone().isoformat(timespec="seconds")}
    _load("_runtime").ready_state_dir(path.parent)
    _load("_common").write_kept(path, state, base)
    return [key for key in keys if key not in rows]


def off_by_answer(director, register):
    """{ID: why} the director said no longer holds (不算), as long as that decision is still there; the last answer counts."""
    out, there = {}, {ident or "登記" for ident, _ in register_lines(register)}
    for row in sorted(mentions_state(director)[1]["read"].values(), key=lambda r: str(r.get("at"))):
        out.pop(row.get("name"), None)
        if row.get("answer") == HOLDS[1] and row.get("decision") in there:
            out[row["name"]] = f"{row['name']} 依 {row['decision']} 不算數了"
    return out


def waits_for(row, name):
    """Does this row wait for NAME: an ID as a name of its own in it, a keyword anywhere in it."""
    return names(row, name) if WAKE.fullmatch(name) else name.lower() in row.lower()


def waiting_rows(director, conf, register, today_rows, items, table):
    """[(where, what it is, the text that says what it waits for)] of everything put off or not finished."""
    out = [(cells[0], cells[1], " ".join(cells[2:])) for cells in today_rows if len(cells) == 7 and cells[3] == STATES[0]]
    for header, cells in section(register, "成果"):
        if not settled(cell(header, cells, "狀態"), director):
            out.append((cells[0], cell(header, cells, "成果") or cells[0], " ".join(cells[1:])))
    out += [(cells[0], cells[2], " ".join(cells[2:])) for cells in table_rows(register)
            if re.fullmatch(r"TODO-\d+", cells[0]) and len(cells) > 5 and not GONE.fullmatch(cells[5]) and cells[5].lower() not in ("done", "已完成")]
    for where, key, line, heads in items:
        row = (table or {}).get(key)
        if row is None or row["結果"] == "有主":
            out.append((where, line[:60], f"{row['依據']} {row['叫醒']}" if row else f"{heads} {line}"))
    return out


def later_lack(row):
    """What the result of one put-off item lacks (its row of the table, or None), or ""."""
    end = row["結果"] if row else ""
    wake = (row["叫醒"] if not blank(row["叫醒"]) else row["依據"]) if row else ""
    return "沒有結果" if end not in LATER_ENDS else "沒寫依據" if end in LATER_ENDS[:2] and blank(row["依據"]) else \
        "沒寫負責人" if end == "有主" and blank(row["負責"]) else "沒寫看得到的叫醒時機" if end == "有主" and not WAKE.search(wake) else ""


def check_later(director, conf, register, rows, checkout):
    """KI-342: ({code: [texts]}, number of items, number of lists, the rows that wait). Only cells are read: a result, who, and a moment
    somebody can see. What the item means is not judged."""
    lists, path, loose = later_paths(director, conf)
    table, found, items = later_table(path), {}, []

    def say(code, text):
        found.setdefault(code, []).append(text)
    for file in lists:
        got = [(f"{file.name}:{n}", key, line, heads) for n, key, line, heads in later_items(read(file))] if file.is_file() else []
        items += got
        if not got:
            say("LATER_NOT_READ", f"{file.name}（{'一項都沒讀到' if file.is_file() else '檔案不在'}）")
    for file in loose:
        say("LATER_NOT_READ", f"{file.name}（有沒打勾的項目，沒有登記）")
    for where, key, line, _ in items:
        row = (table or {}).get(key)
        end = row["結果"] if row else ""
        wake = (row["叫醒"] if not blank(row["叫醒"]) else row["依據"]) if row else ""
        lack = later_lack(row)
        if lack:
            say("LATER_NO_END", f"{where} {lack} {key}")
        elif end == "有主":
            over = [f"{i} {why}" for i in WAKE.findall(wake) for why in [ended(i, director, checkout)] if why]
            if over and len(over) == len(WAKE.findall(wake)):
                say("LATER_WAKE_PASSED", f"{where} {over[0]} {key}")
    waiting = waiting_rows(director, conf, register, rows, items, table)
    gone = {**off_by_answer(director, register), **cancelled(register)}
    for name, why in gone.items():
        left = [where for where, _, text in waiting if waits_for(text, name) and where != name]
        if left:
            say("LATER_WAKE_GONE", f"{why}，還有 {len(left)} 件在等：{'、'.join(left[:SHOWN])}{'…' if len(left) > SHOWN else ''}")
    for key, ident, name, left, _ in mentions(director, register, waiting, gone):
        say("DECISION_MENTIONS", f"{ident} {'改過了' if ident == name else '提到 ' + name}，有 {len(left)} 件在等它（{key}）")
    return found, len(items), len(lists), waiting


def later_unfinished(director, config=None):
    """[(code, what it lacks, the row as it stands)] of the items that are in the table of results and still have no end."""
    conf, _ = settings(director, config)
    lists, path, _ = later_paths(director, conf)
    table = later_table(path) or {}
    keys = [key for file in lists for _, key, _, _ in later_items(read(file)) if key in table]
    return [(key, later_lack(table[key]), " | ".join([key, *(table[key][c] for c in LATER_COLUMNS[1:])])) for key in keys if later_lack(table[key])]


def later_open(director, config=None):
    """Every item with no end, one line each with its code, for `later`: ready to be pasted into the table of results."""
    conf, _ = settings(director, config)
    lists, path, _ = later_paths(director, conf)
    table, out = later_table(path) or {}, []
    for file in lists:
        out += [f"| {key} | {file.name} | {line.strip('|').replace('|', '/')[:80].strip()} | | | | |" for _, key, line, _ in later_items(read(file)) if key not in table]
    return out, path


# ---- KI-396: who waits for the same thing ----

WAITS = re.compile(r"(?:WAITING_ON\s*[:：]|(?<![\w])BLOCKED(?=[^\n]*UNBLOCK_AT))\s*(?P<who>[^\n]*?)(?=\s*(?:[,，;；|]|CHECK_BY\b|UNBLOCK_AT\b|SINCE\b|$))", re.M)
SINCE = re.compile(r"SINCE\s*[:：=]\s*(\d{4}-\d{2}-\d{2}(?:[T ]\d{2}:\d{2})?)")


def record_files(director, conf, key, names):
    """The files of the project that NAMES (globs below DIRECTOR) and requests.<key> (globs below DIRECTOR or the project) mean."""
    more = conf.get(key)
    more = [more] if isinstance(more, str) else [g for g in more or [] if isinstance(g, str)]
    found = [p for g in [*names, *more] for p in sorted(director.glob(g))] + [p for g in more for p in sorted(director.parent.glob(g))]
    return [p for p in dict.fromkeys(found) if p.is_file() and not p.name.endswith(".bak")]


def waits_together(director, conf):
    """[(what is waited for, [(where, since)])]: most waiting first, then the longest. Only the fields WAITING_ON and BLOCKED ... UNBLOCK_AT are read; two waits are the
    same when the name written behind it is the same (letters, digits, no spaces, any case)."""
    groups = {}
    for path in record_files(director, conf, "wait_files", ("RESUME*.md", "*/RESUME*.md", "orders/*.md", "TODO*.md")):
        for n, line in enumerate(read(path).splitlines(), 1):
            if re.match(r"\s*[-*]\s*\[[xX]\]", line) or line.lstrip().startswith("<!--") or "<工單" in line:
                continue
            for hit in WAITS.finditer(line):
                key = re.sub(r"[\W_]+", "", hit["who"]).lower()
                since = SINCE.search(line)
                if key:
                    groups.setdefault(key, (hit["who"].strip(), []))[1].append(
                        (f"{path.relative_to(director).as_posix()}:{n}", since[1].replace("T", " ") if since else
                         datetime.datetime.fromtimestamp(path.stat().st_mtime).isoformat(" ", "minutes")))
    return sorted(((who, sorted(rows, key=lambda r: r[1])) for who, rows in groups.values()), key=lambda g: (-len(g[1]), g[1][0][1]))


# ---- KI-394: a copy that says something else than the one true record ----

COPIES = ("RESUME_STATE.md", "DIRECTOR_STATE.md", "INDEX.md")
OPEN_WORD = re.compile(r"[\s*`]*(?:open|doing|in progress|todo|未完成|進行中|未生效|待辦)[\s*`]*(?:[（(].*)?", re.I | re.S)
CLOSED_WORD = re.compile(r"[\s*`]*(?:done|closed|已完成|完成|結案|已結案|已修|已生效|不做)[\s*`]*(?:[（(].*)?", re.I | re.S)


def true_states(director, register, rows):
    """{ID: (is it closed, the file that says so)}: the request table, the to-do table, the known issues, the log of the orders."""
    out = {cells[0]: (cells[3] != STATES[0], LEDGER) for cells in rows if len(cells) > 3 and cells[3] in STATES}
    for cells in table_rows(register):
        if re.fullmatch(r"TODO-\d+", cells[0]) and len(cells) > 5:
            out[cells[0]] = (bool(GONE.fullmatch(cells[5]) or CLOSED_WORD.fullmatch(cells[5])), REGISTER)
    issues = director / "KNOWN_ISSUES.md"
    if issues.is_file():
        check = _load("known_issues_check")
        try:
            known = check.check_ledger(issues)[3]
            left = {row["id"] for row in check.open_rows(known)}
            out.update({row["id"]: (row["id"] not in left, issues.name) for row in known})
        except (ValueError, OSError):
            pass  # the check of that ledger says it itself
    for ident in re.findall(r"(?m)^[\s*\-]*(?:[^|\n]*\|\s*)?(?:DONE|CLOSED)\s+(WO-[\w-]*\d)", read(director / "DIRECTOR_LOG.md")):
        out[ident] = (True, "DIRECTOR_LOG.md")
    return out


def says_nothing(words, still):
    """The section "what is not done yet" holds one short line and names none of what is still open (STILL): whatever language "nothing" is written in."""
    lines = [line.strip(" \t-*") for line in words.splitlines() if line.strip(" \t-*")]
    squeeze = lambda text: re.sub(r"[\W_]", "", text.lower())  # noqa: E731
    pieces = {squeeze(item)[n:n + 4] for item in still for n in range(max(1, len(squeeze(item)) - 3))}
    return len(lines) == 1 and len(lines[0]) <= 30 and not re.search(r"[A-Za-z]-\d", lines[0]) and not any(p and p in squeeze(lines[0]) for p in pieces)


def check_copies(director, conf, register, rows):
    """["WO-12（RESUME_STATE.md:14 還沒做完，DIRECTOR_LOG.md 已結案）"]: a to-do box or a state cell behind an ID that says another thing."""
    truth, out = true_states(director, register, rows), []
    for path in record_files(director, conf, "copies", COPIES) if truth else []:
        for n, line in enumerate(read(path).splitlines(), 1):
            box = re.match(r"\s*[-*]\s*\[([ xX])\]\s*[*`]*([A-Z]+-[\w-]*\d)", line)
            cells = [c.strip() for c in line.strip().strip("|").split("|")] if line.lstrip().startswith("|") else []
            ident = box[2] if box else cells[0].strip("*` ") if cells else None
            if ident not in truth:
                continue
            closed = box[1] != " " if box else next((bool(CLOSED_WORD.fullmatch(c)) for c in cells[1:] if CLOSED_WORD.fullmatch(c) or OPEN_WORD.fullmatch(c)), None)
            if closed is not None and closed != truth[ident][0]:
                out.append(f"{ident}（{path.name}:{n} {'寫做完了' if closed else '還沒做完'}，{truth[ident][1]} {'已結案' if truth[ident][0] else '還沒'}）")
    return out


# ---- KI-458, KI-469: what was asked for or decided and then lost, and the better way a worker offered ----
# Only fixed fields and tables are read, no wording. Ideas: Spec Kitty issue-matrix-verdicts.md (MIT, Copyright GitHub, Inc., (c) 2026 Open Kitty
# Community), GSD Core decision-coverage-gates.md (MIT, Copyright (c) 2026 Open GSD), gstack autoplan (MIT, garrytan/gstack), Symphony (Apache-2.0, openai/symphony).

ROWS_SEEN = "requests_rows.json"
NOBODY_DAYS, PUT_BACK = 7, 2
ORDER = re.compile(r"(?<![A-Za-z0-9-])WO-(?:[A-Z]+-)*\d+[A-Za-z0-9]*", re.I)
DECISION = re.compile(r"\**((?!(?:RULE|CARRY|WO|TODO|CH|AC)-)[A-Z][A-Z0-9]*(?:-[A-Z0-9]+)*-?\d+[a-z]?)\**")
GOES_TO = re.compile(r"去處|負責|工單|交給|落實|處理|狀態")
BETTER = re.compile(r"^[ \t]*(?:[-*][ \t]*)?BETTER_WAY[ \t]*[:：][ \t]*(.*)$", re.M)
BETTER_ROW = re.compile(r"[ \t]*(?:[-*][ \t]*|\|[ \t]*)?(BW-\d+)\b[ \t:：|｜]*(.*)")
BETTER_ANSWER = re.compile(r"(BW-\d+)\b[ \t*`]*[:：|｜][ \t*`]*(不採用|採用|之後做)[ \t*`]*(.*)")
NO_REASON = re.compile(r"[\s，,。:：;；|｜\-—…]*(?:因為|等|原因)?[\s，,。:：;；|｜\-—…]*(?:<.*>)?[\s|]*")


def papers_near(director, deep=2):
    """The .md files in DIRECTOR and at most DEEP folders below it (out/WO-20/REPORT.md). A real project has 45,000 folders of evidence under there,
    and this runs at a hook."""
    out, todo = [], [(director, deep)]
    for folder, left in todo:
        with contextlib.suppress(OSError):
            for entry in os.scandir(folder):
                if entry.name.lower().endswith(".md"):
                    out.append(pathlib.Path(entry.path))
                elif left and not entry.name.startswith((".", "_")) and entry.name not in ("templates", "samples") and "." not in entry.name[-6:] and entry.is_dir(follow_symlinks=False):
                    todo.append((entry.path, left - 1))
    return sorted(out)


def order_ids(text):
    return list(dict.fromkeys(i.upper() for i in ORDER.findall(text or "")))


class Papers:
    """The orders, reports and verdicts below DIRECTOR, read once: {order: {"text", "traces", "closed", "said"}} and the reports themselves."""

    def __init__(self, director):
        self.orders, self.reports, verdicts = {}, [], []
        found = [p for p in papers_near(director) if "orders" in p.relative_to(director).parts[:-1] or re.search(r"REPORT|VERDICT", p.name, re.I)]
        for path in _load("_runtime").not_dw(found, director):
            text, name = read(path), path.name
            if re.search(r"VERDICT", name, re.I):
                text = _load("_common").own_names(text, "verdict")
                line = re.search(r"^[ \t]*ORDER[ \t]*[:：](.*)$", text, re.M)
                turn = re.search(r"^[ \t]*VERDICT_ROUND[ \t]*[:：=][ \t]*(\d+)", text, re.M)
                verdicts.append((int(turn[1]) if turn else 0, (DATE.search(text) or [""])[0], name, order_ids(name) or order_ids(line[1] if line else ""), line[1] if line else "", text))
            elif re.search(r"REPORT", name, re.I):
                self.reports.append((name, (order_ids(name) or order_ids(text)[:1] or [""])[0], text))
            else:
                ident = (order_ids(name) or order_ids(text.lstrip().split("\n", 1)[0]) or [None])[0]
                if ident:
                    row = self.orders.setdefault(ident, {"text": "", "traces": set(), "closed": False, "said": ""})
                    row["text"] += text + "\n"
                    for line in re.findall(r"^[ \t]*TRACES_TO[ \t]*[=:：][ \t]*([^#\n]*)", text, re.M):
                        row["traces"] |= {i for i in re.split(r"[\s,，、`]+", line) if re.search(r"\d", i) and not i.startswith("<")}
        self.verdicts, last = [(ids, text) for *_, ids, _, text in sorted(verdicts)], {}
        for line in read(director / "DIRECTOR_LOG.md").splitlines():
            event = re.match(r"[\s*\-]*(?:[^|\n]*\|\s*)?(DONE|CLOSED|DISPATCH)\s+(\S+)(?:\s+rev=(\d+))?", line)
            for ident in order_ids(event[2])[:1] if event else []:
                last[ident] = (event[1] != "DISPATCH", int(event[3] or 0))
        by_log = {ident for ident, (closed, _) in last.items() if closed}
        for *_, ids, named, text in sorted(verdicts):  # the last one of an order counts, and only for the revision it read
            revision = re.search(r"(?:REVISION|\brev)\s*[=:]?\s*(\d+)", named, re.I)
            for ident in ids[:1]:
                sent = last.get(ident, (False, 0))[1]
                if ident not in by_log and not (revision and sent > int(revision[1])):
                    last[ident] = (bool(re.search(r"^\s*下一步\s*[:：]\s*`?ACCEPT_AND_CLOSE\b(?!\s*\|)", text, re.M)), sent)
        for ident, (closed, _) in last.items():
            self.orders.setdefault(ident, {"text": "", "traces": set(), "closed": False, "said": ""})["closed"] = closed
        for ids, text in [([i], t) for _, i, t in self.reports] + self.verdicts:
            for ident in ids[:1]:
                if ident in self.orders:
                    self.orders[ident]["said"] += text + "\n"


def fold_row(known, cells, day):
    """Adds one sight of a row of the request table to what is known of it: its words, the first day, and how often its date was put back."""
    if len(cells) != 7 or blank(cells[0]) or cells[0] == "編號" or blank(cells[1]):
        return
    row, due = known.setdefault(cells[0], {"since": str(day), "due": "", "late": 0}), as_date(cells[6])
    row.update(text=cells[1], open=cells[3] == STATES[0])
    if row["open"] and due:
        row["late"] += bool(row["due"]) and str(due) > row["due"]
        row["due"] = max(row["due"], str(due))


def rows_history(path, director, rows, today, quick=False):
    """({ID: what is known of the row}, IDs that were there before, why it could not be looked at). From git; where the table is not in git, from
    what this tool saw on an earlier day."""
    known = {}
    code, out = git(path.parent, "log", "--reverse", "-p", "-U0", "--no-color", "--no-ext-diff", "--no-textconv", "--format=%x01%cs", "--", path.name, timeout=5 if quick else 60)
    if code not in (0, 128) and shutil.which("git"):
        return {}, set(), "git 沒有在時間內回答"
    if out.strip():
        day = str(today)
        for line in out.splitlines():
            day = line[1:] if line.startswith("\x01") else day
            for cells in table_rows(line[1:]) if line.startswith("+|") else []:
                fold_row(known, cells, day)
        before = set(known)
        for cells in rows:
            fold_row(known, cells, today)
        return known, before, ""
    state = _load("_runtime").state_home(director) / ROWS_SEEN
    try:
        data = _load("_common").read_kept(state, {})
        old = json.dumps(data, sort_keys=True)
        known = data.setdefault(str(path.resolve()), {})
        before = {ident for ident, row in known.items() if row["since"] < str(today)}
        for cells in rows:
            fold_row(known, cells, today)
        if json.dumps(data, sort_keys=True) != old:
            _load("_runtime").ready_state_dir(state.parent)
            _load("_common").write_kept(state, data, json.loads(old))
    except (OSError, ValueError, KeyError, TypeError, AttributeError):
        return {}, set(), "紀錄讀寫不了"
    return known, before, ""


def assigned(register):
    """[(ID, words, the orders it goes to)] of the decisions still in force that name an order as the place where they are done: `去處：WO-20`, or a cell
    that begins with the order below such a title (the last cell where the title line does not fit). An order only mentioned is none."""
    out, header = [], []
    for cells in table_rows(register):
        ident = DECISION.fullmatch(cells[0])
        if not ident:
            header = cells if re.fullmatch(r"\**(?:ID|編號|#)\**", cells[0]) else header
            continue
        if len(cells) < 3 or any(GONE.fullmatch(c) or CLOSED_WORD.fullmatch(c) or "SUPERSEDED" in c for c in cells[1:]):
            continue
        places = [m for c in cells[1:] for m in re.findall(r"去處\s*[:：]\s*([^；;。]*)", c)]
        places += [c for t, c in zip(header, cells) if GOES_TO.search(t)] if len(header) == len(cells) else cells[-1:]
        orders = [i for c in places if ORDER.match(c.lstrip(" *`")) for i in order_ids(re.sub(r"（[^）]*）|\([^)]*\)", "", c))]
        if orders:
            words = next((c for t, c in zip(header, cells) if re.search(r"決定|原話|指示|規則", t)), "") if len(header) == len(cells) else ""
            out.append((ident[1], re.sub(r"\s+", " ", words or (cells[2] if len(cells) > 3 else cells[1])), list(dict.fromkeys(orders))))
    return out


def loose_ends(director, rows, register, today, quick=False, papers=None):
    """({code: texts}, what of it belongs into the hand-over, why something was not looked at). Everything has a k-number: what the director explained
    once (looked_keys) is not listed again."""
    ledger, found, left, unseen = listed(director), {}, [], []
    papers, told = papers or Papers(director), looked_keys(read(ledger) + "\n" + register)
    short = lambda text: text[:30].strip()  # noqa: E731

    def say(code, text, *parts):
        key = mark_of(code, *parts)
        if key not in told:
            found.setdefault(code, []).append(f"{text}（k{key}）")
        return key not in told
    known, before, why = rows_history(ledger, director, rows, today, quick) if ledger.is_file() else ({}, set(), "")
    if why:
        unseen.append(f"要求表以前有哪些列（{why}）")
    now, texts = {c[0] for c in rows}, {re.sub(r"\s+", "", c[1]) for c in rows if len(c) > 1}
    gone = [i for i in known if i in before and i not in now and known[i]["open"] and re.sub(r"\s+", "", known[i]["text"]) not in texts]
    if gone:  # moved to another table of the records is not gone
        moved = "\n".join(re.sub(r"\s+", "", line) for p in [*director.glob("*.md"), *director.glob("*/*.md")] if p.name != ledger.name
                          for line in read(p).splitlines() if line.lstrip().startswith("|"))
        for ident in [i for i in gone if re.sub(r"\s+", "", known[i]["text"]) not in moved]:
            if say("REQUEST_ROW_GONE", f"{ident} {short(known[ident]['text'])}", ident, known[ident]["text"]):
                left.append(f"- {known[ident]['text']}（{ident} 從要求表不見了，沒有說明；來源：{ledger.name}）")
    for cells in rows:
        if len(cells) != 7 or cells[3] != STATES[0]:
            continue
        ident, what = cells[0], f"{cells[0]} {short(cells[1])}"
        row = known.get(ident) or {"since": str(today), "late": 0}
        if row["late"] >= PUT_BACK:
            say("REQUEST_PUT_BACK", f"{what}（延 {row['late']} 次）", ident, row["late"])
        mine = {i for i, o in papers.orders.items() if ident in o["traces"]} | set(order_ids(cells[5]))
        days = (today - (as_date(row["since"]) or today)).days
        if mine and all(papers.orders.get(i, {}).get("closed") for i in mine):
            say("REQUEST_ORDER_DONE", f"{what}（{'、'.join(sorted(mine))}）", ident, *sorted(mine))
        elif not mine and days > NOBODY_DAYS and not order_ids(cells[4]) and not any(names(o["text"], ident) for o in papers.orders.values()):
            say("REQUEST_NOBODY", f"{what}（{days} 天）", ident)
    heads = {re.sub(r"\d+$", "", i) for i in now if re.search(r"-\d+$", i)}
    for ident, order in papers.orders.items():
        for wrong in sorted(i for i in order["traces"] - now - set(known) if re.sub(r"\d+$", "", i) in heads and not names(register, i)):
            say("REQUEST_ID_UNKNOWN", f"{ident} 寫的 {wrong}", ident, wrong)
    lost, waiting = {}, {}
    for ident, what, orders in assigned(register):
        states = [papers.orders.get(i, {}) for i in orders]
        if not all(o.get("closed") for o in states):
            waiting.setdefault(next(i for i, o in zip(orders, states) if not o.get("closed")), []).append(ident)
        elif not any(names(o["said"], ident) for o in states):
            lost.setdefault(orders[-1], []).append((ident, what))
    for order, several in lost.items():
        ids = [i for i, _ in several]
        if say("DECISION_ORDER_DONE", f"{order}：{' '.join(ids[:SHOWN])}{f' 等 {len(ids)} 條' if len(ids) > SHOWN else ''}", order, *ids):
            left += [f"- {what[:80]}（{i}；指派給 {order}，單子結案了但回報沒交代做到沒）" for i, what in several]
    if waiting:  # one line for all of them: a project that never wrote the word its orders close with has many
        orders = "；".join(f"{order}（{'、'.join(ids[:SHOWN])}{f' 等 {len(ids)} 條' if len(ids) > SHOWN else ''}）" for order, ids in list(waiting.items())[:SHOWN_LEFT])
        left.append(f"- 沒看到結案紀錄的工單 {len(waiting)} 張，指派給它們的決定 {sum(map(len, waiting.values()))} 條：{orders}{'…' if len(waiting) > SHOWN_LEFT else ''}。"
                    f"做完的在 DIRECTOR_LOG.md 各補一行「{today} | DONE {next(iter(waiting))} 結案」就不再列；沒補的當成還沒做（來源：{REGISTER}）")
    for order, code, lack, what in better_ways(papers, register):
        found.setdefault("BETTER_WAY_OPEN", []).append(f"{order} {code}（{lack}：{short(what)}）")
    return found, left, unseen


def better_ways(papers, register):
    """[(order, code, what is lacking, the words)] of the better ways (BETTER_WAY: BW-1 ... in a report) that no verdict of that order and no line of the
    register that names the order answered. Whether a reason is good is for people to read."""
    def answered(text):
        return {code: "沒寫原因" if end == "不採用" and NO_REASON.fullmatch(why) else "沒寫看得到的叫醒時機" if end == "之後做" and not WAKE.search(why) else ""
                for code, end, why in BETTER_ANSWER.findall(text)}
    out = []
    for name, order, text in papers.reports:
        field, said = BETTER.search(text), {}
        rows = [] if not field else [field[1]] if BETTER_ROW.match(field[1]) else []
        for line in text[field.end():].lstrip("\r\n").splitlines() if field else []:
            if not BETTER_ROW.match(line):
                break
            rows.append(line)
        ways = [(row[1], row[2].strip(" |")) for row in map(BETTER_ROW.match, rows) if row[2].strip(" |") and not row[2].strip().startswith("<")]
        if ways and order:
            for ids, verdict in papers.verdicts:
                said.update(answered(verdict) if order in ids else {})
            for line in register.splitlines():
                said.update(answered(line) if order in order_ids(line) else {})
        out += [(order or name, code, said.get(code, "還沒有人回"), what) for code, what in ways if said.get(code, "x")]
    return list(dict.fromkeys(out))


def left_of_order(director, order, report=None):
    """(the order, [(ID, words, state, is it named in the report)]) for the end of one order: every request and decision that goes to it."""
    rows, register, papers = request_rows(read(listed(director))), read(director / REGISTER), Papers(director)
    path = pathlib.Path(order)
    text = read(path) if path.is_file() else ""
    ident = next(iter(order_ids(path.name) or order_ids(text)), None)
    if ident is None:
        return None, []
    row = papers.orders.get(ident, {"traces": set(), "said": ""})
    said = row["said"] + (read(report) if report else "")
    mine = [(c[0], c[1], c[3]) for c in rows if len(c) == 7 and c[3] == STATES[0] and (c[0] in row["traces"] or ident in order_ids(c[5]))]
    mine += [(i, what, "決定") for i, what, orders in assigned(register) if ident in orders]
    mine += [(d[1], cells[2] if len(cells) > 3 else cells[-1], "決定") for cells in table_rows(register) for d in [DECISION.fullmatch(cells[0])]
             if d and d[1] in row["traces"] and d[1] not in {i for i, *_ in mine}]
    return ident, [(i, what, state, bool(names(said, i))) for i, what, state in mine]


# ---- KI-399: what the user reads when work is handed in ----

HANDOVER = ("你要的做到沒", "我替你決定了什麼", "還有什麼沒做")
HEADINGS = json.loads((HERE / "vocabulary.json").read_text(encoding="utf-8"))["own_names"]["handover"]  # their fixed keys, for a user who reads another language
IN_QUOTES = re.compile(r"「[^」]+」|『[^』]+』|“[^”]+”|«[^»]+»|„[^“”]+[“”]|\"[^\"]+\"")
PO_MARK = re.compile(r"\s*<!--\s*dw\s*:\s*po-message\s*-->", re.I)


def messages_to_po(director):
    """The files to the user (first line <!-- dw: po-message -->) below DIRECTOR, newest last. DW's own samples are none."""
    found = [p for p in director.rglob("*.md") if ".dw_state" not in p.parts and PO_MARK.match(read(p)[:200].lstrip("\ufeff"))]
    return sorted(_load("_runtime").not_dw(found, director), key=lambda p: p.stat().st_mtime)


def decided_for_him(register, since=None):
    """The decisions of the director still in force and dated SINCE or later: [(ID, decision, why, how to undo it)]."""
    out = []
    for header, cells in section(register, "總監決定"):
        day = as_date(cells[1]) if len(cells) > 1 else None
        if re.fullmatch(r"\**DD-[\w-]*\d\**", cells[0]) and len([c for c in cells[1:] if c]) > 1 and not any("SUPERSEDED" in c or GONE.fullmatch(c) for c in cells[1:]) \
                and not (since and day and day < since):
            out.append((cells[0].strip("*"), cell(header, cells, "決定"), cell(header, cells, "理由"), cell(header, cells, "回退", "撤回")))
    return out


def still_open(director, conf, register):
    """What is known to be left and has somebody or something it waits for: put-off work with an owner, the to-do table, open questions."""
    lists, path, _ = later_paths(director, conf)
    table, out = later_table(path) or {}, {}
    short = lambda text: re.sub(r"\s+", " ", (text or "").strip("|* ")).replace("|", "/")[:80].strip()  # noqa: E731
    own = [(row, line) for file in lists for _, key, line, _ in later_items(read(file)) for row in [table.get(key)] if row and row["結果"] == "有主"]
    out["延後"] = [f"{short(row['內容'] if not blank(row['內容']) else line)}（之後再做；負責：{row['負責'] or '？'}；等：{row['叫醒'] if not blank(row['叫醒']) else row['依據'] or '？'}；來源：{path.name}）"
                 for row, line in own]
    out["待辦"] = [f"{c[0]} {short(c[2])}（待辦；負責：{c[4] or '？'}；來源：{REGISTER}）" for c in table_rows(register)
                 if re.fullmatch(r"TODO-\d+", c[0]) and len(c) > 5 and not blank(c[2]) and not GONE.fullmatch(c[5]) and not CLOSED_WORD.fullmatch(c[5])]
    page = read(director / "PO_PENDING.md")
    asked = {i: short(m[1]) for i in _load("handoff").open_items(director) for m in [re.search(rf"(?m)^\s*ID\s*[:：]\s*{i}\b[^\n]*\n(?:(?!\s*ID\s*[:：]).*\n)*?\s*QUESTION\s*[:：]\s*(.*)", page) or [None, "？"]]}
    for header, c in section(register, "待 PO"):
        if len(c) > 4 and not blank(c[2]) and re.match(r"(?i)open|answered", c[4]) and not re.search(rf"(?m)^\s*ID\s*[:：]\s*{re.escape(c[0])}\b", page):  # the page wins where it has the question
            asked[c[0]] = short(c[2])
    out["待決"] = [f"{i} {what}（等你決定）" for i, what in asked.items()]
    return [f"- {row}" for rows in out.values() for row in rows[:SHOWN_LEFT]] + [f"- 另外還有 {len(rows) - SHOWN_LEFT} 件{kind}" for kind, rows in out.items() if len(rows) > SHOWN_LEFT]


SHOWN_LEFT = 12


def handover(director, config=None, since=None):
    """The draft: three parts from the project's own records; nothing in them is judged or left out."""
    conf, _ = settings(director, config)
    register, rows = read(director / REGISTER), request_rows(read(listed(director)))
    done, user = messages_to_po(director), (settings(director, config)[1].get("language") or {}).get("user")
    marks = [f" <!-- {key} -->" if isinstance(user, str) and not user.lower().startswith("zh") else "" for key in HEADINGS]  # stays when the heading is translated
    since = since or (datetime.date.fromtimestamp(done[-1].stat().st_mtime) if done else None)
    line = lambda *cells: "| " + " | ".join((c or "？").replace("|", "/") for c in cells) + " |"  # noqa: E731
    asked = [line(c[1], c[3], c[2] if c[3] != STATES[2] else c[4]) for c in rows if len(c) > 4]
    chosen = [line(f"{i} {what}", why, f"「{i} 改回去」（{back or '？'}）") for i, what, why, back in decided_for_him(register, since)]
    left = [f"- {c[1]}（{c[3]}；負責：{c[5] if len(c) > 5 else '？'}）" for c in rows if len(c) > 3 and c[3] == STATES[0]]
    left += still_open(director, conf, register)
    left += loose_ends(director, rows, register, datetime.date.today())[1]  # KI-458
    later = later_open(director, config)[0] + later_unfinished(director, config)
    left += [f"- 之後再做的事還有 {len(later)} 項沒有結果（request_ledger.py later）"] if later else []
    return "\n".join(["<!-- dw: po-message -->", "# 交件", "", f"## {HANDOVER[0]}{marks[0]}", "",
                      *(["| 你要的 | 做到沒 | 在哪裡看得到 |", "|---|---|---|", *asked] if asked else ["？（REQUESTS.md 沒有任何一列）"]), "", f"## {HANDOVER[1]}{marks[1]}", "",
                      *(["| 決定 | 為什麼 | 要改回去，跟我說 |", "|---|---|---|", *chosen] if chosen else ["沒有。"]), "", f"## {HANDOVER[2]}{marks[2]}", "", *(left or ["沒有。"]), ""])


def handover_problems(text, director=None, since=None):
    """What a message that hands work in lacks: one of the three parts (by their names or fixed keys), the sentence that undoes a decision, or a
    decision nobody told him, or a date with no source (KI-400): none beside it, no number of a decision, and not a day of his requests or the
    decision register either. Whether the words are right is for the director to read."""
    text, parts, name = _load("_common").own_names(text, "handover"), {}, None
    for line in text.splitlines():
        head = re.match(r"##\s+(.*?)\s*$", line)
        if head:
            name = next((h for h in HANDOVER if head[1].startswith(h)), None)
        elif name and line.strip():
            parts.setdefault(name, []).append(line.strip())
    out = []
    for name in HANDOVER:
        body = [row for row in parts.get(name, []) if not re.fullmatch(r"[|\s:-]+", row)]
        if not body or all(re.fullmatch(r"<.*>", row) for row in body):
            out.append(f"PO_HANDOVER 缺「{name}」這一段（別的語言：標題後面加 `<!-- {[k for k in HEADINGS if HEADINGS[k] == name][0]} -->`）：真的沒有就寫「沒有」（`request_ledger.py handover` 會從紀錄帶出草稿）")
        elif any("？" == cell_.strip() for row in body if row.startswith("|") for cell_ in row.strip("|").split("|")) or body == ["？（REQUESTS.md 沒有任何一列）"]:
            out.append(f"PO_HANDOVER 「{name}」還有「？」沒填")
    rows = [r for r in parts.get(HANDOVER[1], []) if r.startswith(("|", "-", "*")) and not re.fullmatch(r"[|\s:-]+", r)]
    rows = rows[1:] if rows and rows[0].startswith("|") else rows
    mute = [r[:40] for r in rows if not IN_QUOTES.search(re.sub(r"\|\s*$", "", r).rsplit("|", 1)[-1])]  # 6.1.0 (KI-515): the sentence is there, in any words
    if mute:
        out.append(f"PO_HANDOVER 替他決定的事沒寫怎麼改回去：{'、'.join(mute[:3])}（最後一格寫一句他可以說的話，放在引號裡）")
    if director is not None:
        told = "\n".join(parts.get(HANDOVER[1], []))
        lost = [i for i, *_ in decided_for_him(read(pathlib.Path(director) / REGISTER), since) if not names(told, i)]
        if since and lost:
            out.append(f"PO_HANDOVER 上次交件之後的決定沒有告訴他：{'、'.join(lost[:8])}{'…' if len(lost) > 8 else ''}")
    dates = _load("check_future_time")
    kept = "" if director is None else "\n".join([read(pathlib.Path(director) / REGISTER), *(c[1] for c in request_rows(read(listed(pathlib.Path(director)))) if len(c) > 1)])
    out += [f"DATE_NO_SOURCE 第 {n} 行 {stamp}：{dates.NO_SOURCE}（旁邊寫決定編號也算，或他的話、決定紀錄裡有這一天）" for n, stamp in dates.unsourced(text, datetime.datetime.now().astimezone(), kept)]
    return out


OLD_DAYS = 7


def ledger_age(path, rows, checkout):
    """6.0.0 (KI-357): a warning when rows are open, the version the user gets has moved on and nobody wrote in the table for
    OLD_DAYS days: a list that looks fine because nobody keeps it."""
    waiting = sum(1 for c in rows if len(c) > 3 and c[3] == STATES[0])
    if not waiting or not checkout.version:
        return None
    code, stamp = git(checkout.folder, "log", "-1", "--format=%ct", checkout.version)
    try:
        days = int((int(stamp.strip()) - pathlib.Path(path).stat().st_mtime) // 86400) if code == 0 else 0
    except (OSError, ValueError):
        return None
    return (f"WARN REQUESTS_OLD {waiting} 個要求還沒生效，但 {checkout.name} 之後的 {days} 天沒有人改過 {LEDGER}：對一次現況再更新"
            if days >= OLD_DAYS else None)


def said_again_times(director, repo=None, name=None):
    """6.1.0 (KI-542): (how often he had to say something again since the last version, in the version before): days and numbers only."""
    try:
        log = json.loads((pathlib.Path(director) / ".dw_state" / "said_again.json").read_text(encoding="utf-8")).get("log") or []
    except (OSError, ValueError, AttributeError):
        log = []
    done = subprocess.run(["git", "for-each-ref", "--sort=-creatordate", "--format=%(refname:short) %(creatordate:iso-strict)", "refs/tags/v*"], cwd=str(repo or director),
                          capture_output=True, encoding="utf-8", errors="replace", timeout=20)
    parse = _load("_runtime").parse_iso
    days = [parse(line.split(" ", 1)[1]) for line in done.stdout.splitlines() if " " in line and line.split(" ", 1)[0] != name and "-" not in line.split(" ", 1)[0]][:2]
    at = sorted(t for t in (parse(row[0]) for row in log if isinstance(row, list) and row) if t)
    last = days[0] if days else None
    return sum(last is None or t > last for t in at), sum(last is not None and t <= last and (len(days) < 2 or t > days[1]) for t in at), bool(log)


def look(director, config=None, repo=None, rev=None, today=None, run=False, quick=False, words=True, prove=False):
    """{"lines": [text], "warnings": n, "rows": n} of the whole check. quick: at a hook (check_worktrees). words: also what the
    user said since; a hook has that in a reminder of its own (heard.py). run: run the checks too; prove: and see whether each of them would
    notice that its change is missing (KI-465; release.py, for a version for the user)."""
    director = pathlib.Path(director).resolve()
    today = today or datetime.date.today()
    conf, whole = settings(director, config)
    folder = pathlib.Path(repo) if repo else director.parent / conf["repo"] if isinstance(conf.get("repo"), str) else director.parent
    trunk = whole.get("trunk") if isinstance(whole.get("trunk"), str) else None
    checkout = Repo(folder, rev, conf, director, trunk, quick)
    ledger, register = read(listed(director)), read(director / REGISTER)
    rows, new = request_rows(ledger), scope.fresh(director)
    limit = conf.get("check_seconds")
    checks = Checks(checkout, prove, limit if isinstance(limit, (int, float)) and limit > 0 else None) if run else None
    try:
        found, seen = check_requests(rows, checkout, today, checks)
        corrections, said = check_corrections(director, folder, checks if prove else None)
    finally:
        if checks:
            checks.close()
    checkout.delivered.keep()
    switches, files = check_switches(checkout, conf, ledger + "\n" + register)
    results, looked, kept = check_results(checkout, conf, register, ledger + "\n" + register, today, director)
    coded, code_names, broken, missed = code_switches(checkout, conf, ledger + "\n" + register)
    trees, seen_trees, waiting_trees, failed = check_worktrees(checkout, conf, director, ledger + "\n" + register, today, quick) \
        if checkout.version else ([], 0, 0, [])
    later, later_seen, later_lists, _ = check_later(director, conf, register, rows, checkout)
    found.update(later)
    ends, still, unseen = loose_ends(director, rows, register, today, quick)
    found.update(ends)
    still = [f"- {c[1]}（{c[0]} 未生效）" for c in rows if len(c) > 3 and c[3] == STATES[0]] + still
    if not quick and still:
        kept_at = max([p.stat().st_mtime for p in (listed(director), director / REGISTER) if p.is_file()] or [0])
        for path in messages_to_po(director)[-1:]:
            part = re.search(rf"(?ms)^##\s+{HANDOVER[2]}[^\n]*\n(.*?)(?=^##\s|\Z)", _load("_common").own_names(read(path), "handover"))
            if part and path.stat().st_mtime >= kept_at and says_nothing(part[1], still):  # what was written down later is not its fault
                found["HANDOVER_NOT_EMPTY"] = [f"{path.name}（還有 {len(still)} 件，例如 {still[0][2:42]}）"]
    if prove:
        found.update(no_end(rows, found, seen, director, folder))
    same = [(who, group) for who, group in waits_together(director, conf) if len(group) > 1]
    have = _load("have_it")
    stopped = have.stopped_work(director, have.project_lines(director))
    for code, left in (("SWITCH_UNDECIDED", list(dict.fromkeys(switches + coded))), ("SWITCH_PATTERN_BROKEN", broken), ("WORK_UNCOMMITTED", trees),
                       ("RESULT_UNDECIDED", results), ("CORRECTION_NO_CHECK", corrections), ("COPY_DIFFERS", check_copies(director, conf, register, rows)),
                       ("WAITS_SAME", [f"{who}（{len(group)} 件，最久 {group[0][1]} 起：{' '.join(w for w, _ in group[:4])}）" for who, group in same])):
        if left:
            found[code] = left
    out = []
    if not rows and not new:
        out.append(f"WARN REQUESTS_NONE DIRECTOR/{LEDGER} 沒有任何一列，等於沒檢查：把使用者提過的要求記進去，一個要求一列")
    old = ledger_age(listed(director), rows, checkout)
    if old:
        out.append(old)
    if checkout.version is None and checkout.name:
        out.append(f"WARN REQUEST_VERSION_UNKNOWN {checkout.name}：沒辦法對版本")
    for code in SAYS:
        if code in found:
            brief = quick and code == "CORRECTION_NO_CHECK"  # 6.1.0 (KI-559): at every start, and a third of all that was said there
            most = 1 if brief else SHOWN
            more = f" 等 {len(found[code])} 項" if len(found[code]) > most else ""
            out.append(f"WARN {code} {'、'.join(found[code][:most])}{more}：{'講過兩次以上還只是文字，改成自動檢查（dw.py list 看全部和做法）' if brief else SAYS[code]}")
    out += stopped
    heard = _load("heard")
    more, readable, whole, copies = heard.waiting(director) if words and listed(director).is_file() else ([], not words, True, [])
    if more:
        out.append("WARN " + heard.text_of(more, heard.kept_at(director, heard.load_state(director)), 20))
    warnings = len(out)
    if seen["later"]:
        out.append(f"NOTE COMMITS_UNFINISHED 還有 {seen['later']} 個寫已生效的提交沒對完，下次接著對；要現在看完就跑 request_ledger.py check")
    if waiting_trees:
        out.append("NOTE WORKTREES_UNFINISHED 還有工作樹沒查完有沒有未提交的檔，下次接著查；要現在看完就跑 request_ledger.py check")
    states = "、".join(f"{s} {sum(1 for c in rows if len(c) > 3 and c[3] == s)}" for s in STATES)
    checked = [(len(rows), f"個要求（{states}）")]
    if checkout.version:
        checked += [(seen["commits"] + seen["switches"], f"個提交和開關，對 {checkout.name}"), (len(files), "個開關檔"),
                    (len(code_names), "個程式碼裡的開關"), (looked, "項成果（未合併的分支、成果表）"), (seen_trees, "個工作樹的未提交檔案")]
    if seen["read"]:
        checked.append((seen["read"], "個後來改過、總監看過的提交"))
    checked += [(seen["commands"], "個檢查指令")] if seen["commands"] else []
    checked += [(seen["gone"], "個寫不做、確認過成品裡沒有的")] if seen["gone"] else []
    checked += [(later_seen, f"項之後再做的事（{later_lists} 份清單）"), (said, "條使用者糾正")]
    outside = ["使用者說過的話裡有沒有沒登記的要求（要總監讀；程式只列出表更新之後的話）"] if readable else \
        ["使用者說過、但沒登記的要求（讀不到對話紀錄）"]
    if not whole:
        outside.append("更早的對話（紀錄太大，只看了最後一段）")
    if copies:
        outside.append(f"{len(copies)} 個對話最近說的話（這次讀不到新的，看的是舊抄本，可能少了最近幾句）")
    outside += unseen
    for key, what in (("unknown", "個寫不做的查不出來還在不在"), ("untried", "個檢查試不出拿掉修改會不會變成沒過")):
        if seen[key]:
            outside.append(f"{len(seen[key])} {what}：{'、'.join(seen[key][:SHOWN])}")
    if not later_lists and "LATER_NOT_READ" not in found and conf.get("later_lists") != []:
        outside.append("之後再做的清單（沒有登記，也沒有檔名像清單的檔；放在別處就寫進 requests.later_lists，真的沒有就填 []）")
    if seen["words_only"]:
        outside.append(f"{seen['words_only']} 個已生效只有文字證據，程式沒辦法確認")
    for key, what in (("minor", "個提交後來小改過、大部分還在，沒有逐一看"), ("empty", "個提交是空的或只改了空白，看不出做了什麼"),
                      ("sampled", f"個提交改的檔太多，只抽看 {LOOK_FILES} 個檔"),
                      ("other", "個提交這個 repo 裡沒有（別的 repo，或已經清掉）")):
        if seen[key]:
            outside.append(f"{len(seen[key])} {what}：{'、'.join(seen[key][:SHOWN])}")
    if seen["later"]:
        outside.append(f"{seen['later']} 個提交在不在交付的版本（時間到，還沒對）")
    if seen["not_run"]:
        outside.append(f"{seen['not_run']} 個檢查指令沒有執行（加 --run）")
    if kept:
        outside.append(f"{kept} 條刻意保留的分支（名字是 backup／archive／keep，或寫在 requests.results_ok）")
    if checkout.version is None:
        outside.append("版本、開關、分支和未提交的檔（這裡不是 git repo，或找不到版本）")
    elif not files:
        outside.append("開關檔（沒有檔名像 flags／features／switches 的檔；有別的就寫進 requests.switch_files）")
    if not isinstance(conf.get("switch_patterns"), (list, dict)):
        outside.append("寫在程式碼裡的開關沒有查（總監看一次專案的開關寫在哪裡，填 requests.switch_patterns；真的沒有就填 []）")
    if missed:
        outside.append(f"{missed} 個程式碼檔的開關（太大、太多或讀不到）")
    if waiting_trees:
        outside.append(f"{waiting_trees} 個工作樹的未提交檔案（時間到，還沒查）")
    if failed:
        outside.append(f"{len(failed)} 個工作樹讀不到或逾時：{'、'.join(pathlib.PurePath(t).name for t in failed[:SHOWN])}")
    stops = [code for code in NO_RESULT if code in found or code == "REQUESTS_NONE" and not rows and not new]
    if prove and rows and len(more) > 1:  # 6.1.0 (KI-542): the last one asked for this very version; the ones before it may hold a request nobody wrote down
        stops.append("USER_SAID_MORE")
    return {"lines": out, "warnings": warnings, "stops": stops, "rows": len(rows), "looked": bool(rows or checkout.version or said or readable), "scope": scope.lines("REQUESTS", checked, outside, empty_ok=True)}


# ---- what the other tools call ----

def note(folder, step, config=None, once=True, now=None):
    """The lines a hook or a gate prints about the project of `folder`, or None: nothing wrong, no project, or said today
    already (once). Never raises, never blocks."""
    try:
        director = home_of(folder)
        if director is None or "request_ledger" in _load("tool_use").decided(config or director / "director_work.json"):
            return None
        now = now or datetime.datetime.now()
        said = None
        if once:
            state = _load("tool_use").state_folder(director).parent
            said = state / f"requests_{re.sub(r'[^a-z]', '', step.lower())}.txt"
            changed = max([(director / n).stat().st_mtime for n in (LEDGER, REGISTER, LESSONS) if (director / n).is_file()] or [0])
            if said.is_file() and changed < said.stat().st_mtime and 0 <= now.timestamp() - said.stat().st_mtime < QUIET_SECONDS:
                return None
        found = look(director, config, today=now.date(), quick=step.lower() != "final", words=step.lower() == "final")
        _load("tool_use").record(director, "request_ledger")
        text = "\n".join(f"~ {line}" for line in found["lines"])
        if said is not None and (text or said.is_file()):
            stamped = f"{now.date()}\n{text}"
            before = read(said)
            _load("_runtime").ready_state_dir(said.parent)
            said.write_text(stamped, encoding="utf-8")
            if before.strip() == stamped.strip():
                return None
        return text or None
    except Exception:  # noqa: BLE001 - a reminder that cannot be made never stops the work
        return None


def start_line(folder, config=None, now=None, limit=420):
    """KI-342: one line for the start of a session: how many results and requests wait for a decision, the first ones."""
    try:
        director = home_of(folder)
        found = look(director, config, today=(now or datetime.datetime.now()).date(), quick=True, words=False) if director else None
        if not found or not found["lines"]:
            return None
        text = "OPEN_RESULTS: " + "；".join(" ".join(l.split("：", 1)[0].split()[1:]) for l in found["lines"])
        return text if len(text.encode("utf-8")) <= limit else text.encode("utf-8")[:limit - 3].decode("utf-8", "ignore") + "…"
    except Exception:  # noqa: BLE001
        return None


def init(director):
    """Make REQUESTS.md when there is none; the line that says so, or None. A table that is there is never touched."""
    path = pathlib.Path(director) / LEDGER
    if path.exists() or not path.parent.is_dir() or listed(director) != path:  # a project with its own list, or none, gets no second one
        return None
    template = HERE.parent / "templates" / LEDGER
    text = read(template) if template.is_file() else "# 使用者的要求\n\n" + HEADER
    try:
        with open(path, "x", encoding="utf-8", newline="\n") as fh:
            fh.write(text)
    except OSError as error:
        return f"~ NOTE {LEDGER} not made ({type(error).__name__})"
    return f"~ REQUESTS_MADE {path.as_posix()}（空的表；總監把使用者提過的要求記進去，一個要求一列）"


def old_copy(tools_dir):
    """The line about a 5.1.0 interim copy still in the project's local_checks/, or None."""
    path = pathlib.Path(tools_dir) / OLD_COPY
    if path.is_file() and _load("_runtime").interim_ledger(path):
        return f"~ OLD_COPY {path.as_posix()} 是 5.1.0 的過渡補丁，已內建，不會再執行；留著沒有影響，要清就移到 _trash_pending/"
    return None


def main(argv=None):
    sys.stdout.reconfigure(encoding="utf-8")
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("action", choices=("check", "init", "seen", "later", "waits", "mentions", "handover", "left", "placed"), nargs="?", default="check")
    ap.add_argument("--order", metavar="FILE", help="left: the order (WO-20 or its file)")
    ap.add_argument("--report", metavar="FILE", help="left: the report of that order")
    ap.add_argument("--on", metavar="NAME", help="waits: a decision, an order, a version, or a word such as 試玩")
    ap.add_argument("--key", action="append", default=[], metavar="M-...", help="mentions: the one that is answered (repeatable; `all`: every one listed)")
    ap.add_argument("--answer", choices=HOLDS, help="mentions: does what the others wait for still hold")
    ap.add_argument("--director", default="DIRECTOR", help="the DIRECTOR folder (default: DIRECTOR/ here)")
    ap.add_argument("--config", help="director_work.json (default: in the DIRECTOR folder)")
    ap.add_argument("--repo", help="the checkout the delivered version is made from (default: the folder above DIRECTOR)")
    ap.add_argument("--rev", help="the version the user gets: a tag, a branch or a commit")
    ap.add_argument("--today", help="a date instead of the clock (tests)")
    ap.add_argument("--upto", metavar="ID", help="seen: the last message of the user that is read")
    ap.add_argument("--mark", action="append", default=[], metavar="WORDS", help="placed: where his sentences are written, \"7f3a 1=R-3 2,4=-\" (repeatable)")
    ap.add_argument("--note", default="", help="seen: what it came to, for example 無新要求")
    ap.add_argument("--run", action="store_true", help="also run the commands written after 檢查")
    ap.add_argument("--strict", action="store_true", help="exit 1 when there is a warning")
    a = ap.parse_args(argv)
    director = pathlib.Path(a.director)
    if not director.is_dir():
        print(f"REQUESTS: NOT_RUN no folder {director}")
        return 2
    if a.action == "init":
        print(init(director) or f"{LEDGER} is there already; left as it is")
        return 0
    if a.action == "seen":
        try:
            print(f"REQUESTS: {_load('heard').seen(director, a.upto, a.note)}")
            return 0
        except LookupError as error:
            print(f"REQUESTS: NOT_SEEN {error.args[0]}")
            return 1
    if a.action == "placed":
        said, wrong = _load("heard").place(director, a.mark)
        print("\n".join([*(f"NOT_PLACED {w}" for w in wrong), f"REQUESTS: {said}"]))
        return 1 if wrong else 0
    if a.action == "later":
        rows, path = later_open(director, a.config)
        print("\n".join([f"把下面的列貼進 {path.name}，後四欄填好：", "| " + " | ".join(LATER_COLUMNS) + " |", "|---" * len(LATER_COLUMNS) + "|", *rows] if rows else []))
        half = later_unfinished(director, a.config)
        print("".join([f"已經在 {path.name}、還缺一格的 {len(half)} 列，在原來那一列補：\n" if half else "", *(f"  {lack}：| {row} |\n" for _, lack, row in half)]), end="")
        print(f"REQUESTS: LATER_OPEN items={len(rows)}" + (f" unfinished={len(half)}" if half else ""))
        return 0
    if a.action == "handover":
        aside, left = _load("heard").at_handover(director)  # KI-511
        print("\n".join(filter(None, [handover(director.resolve(), a.config), aside])), flush=True)
        sys.stderr.reconfigure(encoding="utf-8")  # LEFT is for the director, so not in a draft that is written to a file
        print(left, end="", file=sys.stderr)
        return 0
    if a.action == "left":
        ident, mine = left_of_order(director.resolve(), a.order or "", a.report)
        if not a.order:
            ap.error("left needs --order WO-20 or the file of the order")
        if ident is None:
            print("NOT_CHECKED REQUESTS: 這張單沒有 WO-… 編號，看不出哪些要求和決定指派給它")
            return 0
        print("\n".join([f"~ {i} {what[:60]}（{state}）" if told else f"~ WARN ORDER_ITEM_OPEN {i} {what[:60]}（{state}；回報沒交代做到沒）" for i, what, state, told in mine]
                        + list(filter(None, [_load("heard").not_placed(director, brief=True)]))  # KI-511
                        + [f"REQUESTS: LEFT order={ident} items={len(mine)} not_named={sum(not told for *_, told in mine)}"]))
        return 0
    if a.action == "mentions":
        if bool(a.key) != bool(a.answer):
            ap.error("--key goes with --answer")
        conf, _ = settings(director, a.config)
        register, home = read(director / REGISTER), director.resolve()
        waiting = check_later(home, conf, register, request_rows(read(listed(director))), Repo(director.parent, None, conf, director))[3]
        asked = mentions(home, register, waiting, {**off_by_answer(home, register), **cancelled(register)})
        if a.key:
            wrong = answer_mentions(home, asked, a.key, a.answer, a.note)
            print(f"REQUESTS: MENTIONS answered={len(asked) if a.key == ['all'] else len(a.key) - len(wrong)}" + (f" not_found={' '.join(wrong)}" if wrong else ""))
            return 1 if wrong else 0
        for key, ident, name, left, line in asked:
            print(f"  {key} {ident} {'改過了' if ident == name else '提到 ' + name}，有 {len(left)} 件在等它（{'、'.join(left[:SHOWN])}{'…' if len(left) > SHOWN else ''}）\n    {line[:300]}")
        print(f"REQUESTS: MENTIONS items={len(asked)}" + ("（讀過就回答：request_ledger.py mentions --key M-… --answer 算數｜不算）" if asked else ""))
        return 0
    if a.action == "waits":
        conf, _ = settings(director, a.config)
        if blank(a.on or ""):
            groups = waits_together(director.resolve(), conf)
            for who, group in groups:
                print(f"  {who}：{len(group)} 件，最久 {group[0][1]} 起")
                print("\n".join(f"    {where}（{since} 起）" for where, since in group))
            print(f"REQUESTS: WAITS reasons={len(groups)} items={sum(len(g) for _, g in groups)} shared={sum(len(g) > 1 for _, g in groups)}")
            return 0
        rows = request_rows(read(listed(director)))
        waiting = check_later(director, conf, read(director / REGISTER), rows, Repo(director.parent, None, conf, director))[3]
        left = [(where, what) for where, what, text in waiting if waits_for(text, a.on.strip())]
        print("\n".join([f"  {where} {what}" for where, what in left] + [f"REQUESTS: WAITS on={a.on} items={len(left)} looked_at={len(waiting)}"]))
        return 0
    if a.today and as_date(a.today) is None:
        print(f"REQUESTS: NOT_RUN --today {a.today!r} is no date YYYY-MM-DD")
        return 2
    found = look(director, a.config, a.repo, a.rev, as_date(a.today) if a.today else None, a.run)
    print("\n".join([f"~ {line}" for line in found["lines"]] + found["scope"]))
    if not found["looked"] and not found["warnings"]:
        return _load("_runtime").nothing_checked("REQUESTS", "rows=0 warnings=0: no request, no version, no correction to look at", director)
    print(f"REQUESTS: {'WARN' if found['warnings'] else 'OK'} rows={found['rows']} warnings={found['warnings']}")
    return 1 if a.strict and found["warnings"] else 0


if __name__ == "__main__":
    sys.exit(_load("_runtime").within(main))

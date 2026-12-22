"""Did what the user asked for reach the version the user really gets? (6.0.0, KI-347, KI-342, KI-343, KI-348)

A correction was written, tested and accepted, and the user's version still did not have it, or had it with its switch
off. This reads the project's own records, asks git, and says what is missing. It reminds; it never blocks. Nobody has
to start it: dispatch_check.py --log, the end of a turn (stop_gate.py), resume_inject.py, gate_check.py --final and
release.py run it; install.py makes the empty table.

  python -I -X utf8 tools/request_ledger.py check [--director DIRECTOR] [--repo DIR] [--rev REF] [--today YYYY-MM-DD] [--run]
  python -I -X utf8 tools/request_ledger.py init --director DIRECTOR       make REQUESTS.md when there is none
  python -I -X utf8 tools/request_ledger.py seen --upto ID [--note 無新要求]      the director has read what the user said up to ID

DIRECTOR/REQUESTS.md, one row per request of the user (the format of the 5.1.0 interim patch; old tables stay valid):
  | 編號 | 要求 | 在成品裡怎麼看到 | 狀態 | 證據 | 負責人 | 期限 |      狀態: 未生效, 已生效 or 不做
What the cells may hold besides words, so that a program can look:
  a commit (`a1b2c3d`)                  已生效: it is in the delivered version, or its title is there (cherry-pick, squash)
  開關 config/flags.json:newMenu=true   已生效: the delivered version of that file says so
  檢查 `python tools/x.py`              only run with --run (exit 0 = seen); otherwise listed as not run

The delivered version: --rev, else "requests": {"delivered": REF} in director_work.json, else the commit of
evidence/DELIVERY.json, else the newest version tag, else the trunk. The CHECKED line says which one it was.

  REQUESTS_NONE           work was handed out, and the table is missing or has no row: nothing was checked
  REQUEST_INCOMPLETE      a row without its 7 cells, or 未生效 without a way to see it, an owner or a date
  REQUEST_OVERDUE         未生效 and the date is past
  REQUEST_NO_EVIDENCE     已生效 or 不做 with an empty 證據
  REQUEST_NOT_DELIVERED   已生效, and its commit is not in the delivered version
  REQUEST_SWITCH_OFF      已生效, and the switch it names has another value there, or is not there
  REQUEST_CHECK_FAILED    --run: its check did not pass
  USER_SAID_MORE          KI-375: the user said something after the table was last written, and nobody recorded that it holds
                          no new request (heard.py: two times are compared, no wording is judged)
  SWITCH_UNDECIDED        a switch that is off in a flags / features / switches file of the delivered version, or one the
                          project's own switch_patterns find in its code (KI-374), and no row of REQUESTS.md or
                          DECISION_REGISTER.md names it (a row there says who decides and until when)
  SWITCH_PATTERN_BROKEN   a switch_patterns row that cannot be read or finds nothing
  WORK_UNCOMMITTED        KI-373: files changed or added in a worktree, not committed and not touched for results_days
  RESULT_UNDECIDED        KI-342: a branch nobody merged, or a row of the register's 成果 table, more than 7 days old
                          with no decision (保留, 被取代, 不用 ...), or whose date is past
  CORRECTION_NO_CHECK     KI-343: the user said it twice or more (ANTI_REPEAT_INDEX.md, 使用者糾正過的事) and no
                          automatic check is named; one more line of text did not help the first time

Always printed: CHECKED (what was looked at) and NOT_CHECKED (what was not). Whether a sentence is a request is for the
director to read. At a hook the worktrees are looked at for HOOK_SECONDS at most, the rest the next time (NOTE
WORKTREES_UNFINISHED); `check` typed by hand looks at all of them.
Settings, all optional: "requests": {"repo", "delivered", "switch_files": [..], "switches_ok": {name or pattern: reason},
"switch_patterns": [{"match": "OptIn\\(\"([^\"]+)\"\\)", "files": ["src/**/*.cs"]}], "results_days": 7, "results_ok":
{branch, worktree folder or path pattern: reason}}. A switch the user chooses himself, a parameter or a switch for
developers goes in switches_ok. switch_patterns: group 1 of match is the name; [] says the code holds no switches.
Last line REQUESTS: OK|WARN rows=n warnings=n; exit 0, 1 only with --strict, 2 when it cannot run.
"""
import argparse
import concurrent.futures
import datetime
import fnmatch
import importlib.util
import json
import os
import pathlib
import re
import shutil
import subprocess
import sys
import time

HERE = pathlib.Path(__file__).resolve().parent
LEDGER, REGISTER, LESSONS = "REQUESTS.md", "DECISION_REGISTER.md", "ANTI_REPEAT_INDEX.md"
HEADER = "| 編號 | 要求 | 在成品裡怎麼看到 | 狀態 | 證據 | 負責人 | 期限 |\n|---|---|---|---|---|---|---|\n"
STATES = ("未生效", "已生效", "不做")
SHOWN = 5  # ids named on one line; the rest is a number
QUIET_SECONDS = 1800  # at the end of a turn: not looked at again within this time unless a record changed
EMPTY = re.compile(r"[\s\-—–?？]*|TODO|TBD|待補|無", re.I)
SHA = re.compile(r"(?<![\w./#-])(?:(commit|提交|@)\s*[:：]?\s*)?`?([0-9a-f]{7,40})`?(?![\w-])", re.I | re.A)
SWITCH = re.compile(r"(?:開關|switch|flag)\s*[:：]?\s*`?([^\s`|:]+\.\w+):([\w.-]+)\s*=\s*([\w.+-]+)`?", re.I | re.A)
COMMAND = re.compile(r"(?:檢查|check)\s*[:：]?\s*`([^`]+)`", re.I)
DATE = re.compile(r"(?<!\d)(\d{4}-\d{2}-\d{2})(?!\d)")
DECIDED = re.compile(r"保留|備援|被取代|不用|不做|不合|取消|作廢|封存|SUPERSEDED|\b(?:keep|kept|backup|archived?|dropped|superseded)\b", re.I)
KEPT = re.compile(r"(?:backups?|archived?|archives|keep|attic)[/_-]", re.I)  # a branch whose name says it stays on purpose
CHERRY_LIMIT = 8
SWITCH_WORDS = {"flag", "flags", "feature", "features", "switch", "switches", "toggle", "toggles"}
SWITCH_TYPES = {".json", ".yaml", ".yml", ".toml", ".ini", ".cfg"}
OFF_LINE = re.compile(r"^\s*[\"']?([A-Za-z][\w.-]*)[\"']?\s*[:=]\s*[\"']?(?:false|off|disabled)[\"']?\s*,?\s*(?:[#;/].*)?$", re.I)
OLD_COPY = "local_checks/request_ledger.py"
HOOK_SECONDS, ALL_SECONDS, TREE_SECONDS = 4, 120, 30  # KI-373: the time for all worktrees at a hook, by hand, and for one
TREES_FRESH = 6 * 3600  # at a hook a worktree looked at within this time is not looked at again
TREES, WALK_FILES = "worktree_files.json", 2000
CODE_FILES, CODE_BYTES = 5000, 64 * 1024 * 1024
SAYS = {
    "REQUEST_INCOMPLETE": "缺欄位：要有 7 欄，狀態只能寫 未生效／已生效／不做；未生效要寫在成品裡怎麼看到、負責人和期限",
    "REQUEST_OVERDUE": "過期了還沒生效：今天處理，或告訴使用者原因並改期限",
    "REQUEST_NO_EVIDENCE": "沒有證據：已生效要寫在哪一版看到什麼，不做要寫原因",
    "REQUEST_NOT_DELIVERED": "寫已生效，但提交不在使用者拿到的版本裡：合進去再改狀態，或改回未生效",
    "REQUEST_SWITCH_OFF": "寫已生效，但使用者拿到的版本裡開關沒打開：打開，或改寫不做和原因",
    "REQUEST_CHECK_FAILED": "檢查指令沒過：成品裡看不到這個要求",
    "SWITCH_UNDECIDED": "這些開關關著，沒有人決定要不要開：在 REQUESTS.md 記一列（負責人、期限），或寫不做和原因",
    "SWITCH_PATTERN_BROKEN": "requests.switch_patterns 讀不懂或一個開關都沒找到，當作檢查壞掉：對一下樣式和檔案範圍",
    "WORK_UNCOMMITTED": "改了沒提交，而且放著沒動：提交、寫明不用，或在成果表寫負責人和期限（資料夾名稱要寫進那一列）",
    "RESULT_UNDECIDED": "做出來超過期限沒有決定：放進版本、寫明不用，或寫負責人和新期限（DECISION_REGISTER.md）",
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

    def __init__(self, folder, rev=None, conf=None, director=None, trunk=None):
        self.folder, self.version, self.name, self.trunk = pathlib.Path(folder), None, "", None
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

    def holds(self, sha):
        """True / False: is the commit in the delivered version, by itself or by its title; None: not a commit here."""
        full = self.commit(sha)
        if full is None:
            return None
        code, _ = git(self.folder, "merge-base", "--is-ancestor", full, self.version)
        if code == 0:
            return True
        if code != 1:
            return None  # a shallow clone or a git that failed: not judged
        title = git(self.folder, "log", "-1", "--format=%s", full)[1].strip()
        if len(title) < 12:
            return False
        code, out = git(self.folder, "log", "-F", f"--grep={title}", "-1", "--format=%h", self.version)
        return bool(out.strip()) if code == 0 else None

    def text(self, path):
        code, out = git(self.folder, "show", f"{self.version}:{path}")
        return out if code == 0 else None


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

def check_requests(rows, repo, today, run=False):
    """({code: [ids]}, {what: number}) of the request table."""
    found, seen = {}, {"commits": 0, "switches": 0, "commands": 0, "not_run": 0, "words_only": 0}

    def say(code, name):
        found.setdefault(code, []).append(name)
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
        if state == "不做":
            continue
        looked = False
        # 6.0.0 (KI-382): the same thing written in two cells is one thing to look at
        switches = list(dict.fromkeys((path.strip().replace("\\", "/"), key, want.lower()) for path, key, want in SWITCH.findall(how) + SWITCH.findall(proof)))
        for word, sha in dict.fromkeys(SHA.findall(proof)):
            if repo.version is None or not (word or (re.search(r"[a-f]", sha, re.I) and re.search(r"\d", sha))):
                continue
            held = repo.holds(sha)
            if held is None:
                continue  # a commit of another repo, or a number that is none
            seen["commits"] += 1
            looked = True
            if not held:
                say("REQUEST_NOT_DELIVERED", f"{name}（{sha[:10]}）")
        for path, key, want in switches if repo.version else []:
            seen["switches"] += 1
            looked = True
            text = repo.text(path)
            got = switch_value(text, path, key) if text is not None else None
            if got != want:
                say("REQUEST_SWITCH_OFF", f"{name}（{key}={got if got is not None else '找不到'}，要 {want}）")
        for command in dict.fromkeys(COMMAND.findall(how) + COMMAND.findall(proof)):
            looked = True
            if not run:
                seen["not_run"] += 1
                continue
            seen["commands"] += 1
            try:
                code = subprocess.run(command, shell=True, cwd=repo.folder, capture_output=True, timeout=300).returncode
            except (OSError, subprocess.SubprocessError):
                code = -1
            if code != 0:
                say("REQUEST_CHECK_FAILED", f"{name}（exit {code}）")
        if not looked:
            seen["words_only"] += 1
    return found, seen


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
    trees, state = worktrees(repo), pathlib.Path(director) / ".dw_state" / TREES
    try:
        kept = json.loads(state.read_text(encoding="utf-8"))
        kept = kept if isinstance(kept, dict) else {}
    except (OSError, ValueError):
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
            _load("_common").write_json_atomic(state, data)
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
                or decided_row([l for l in lines if names(l, name) or branch and names(l, branch)], today):
            continue
        here = scope.matcher([home.relative_to(pathlib.Path(tree).resolve()).as_posix() + "/**"]) \
            if pathlib.Path(tree).resolve() in home.parents else lambda path: False  # the records themselves are written all day
        skip = scope.matcher(fine) if fine else lambda path: False
        still = [(p, datetime.date.fromtimestamp(at)) for p, at in data[tree]["files"] if not here(p) and not skip(p)]
        still = [(p, at) for p, at in still if at <= old]
        if still:
            texts.append(f"{name}（{len(still)}{' 個以上' if len(still) >= WALK_FILES else ' 個'}檔，最後修改 {max(at for _, at in still)}，例如 {still[-1][0]}）")
    return texts, len(data), len([t for t, _ in trees if t not in data and t not in failed]), failed


def decided_row(lines_of, today):
    """Does one of the record lines that name this result settle it: a decision word, or a date still to come?"""
    for line in lines_of:
        dates = [datetime.date.fromisoformat(d) for d in DATE.findall(line) if as_date(d)]
        if DECIDED.search(line) or any(d >= today for d in dates):
            return True
    return False


def check_results(repo, conf, register, records, today):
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
                     "--format=%(refname:short)\t%(committerdate:short)", "refs/heads")
        for line in out.splitlines():
            branch, _, stamp = line.partition("\t")
            if KEPT.match(branch) or any(fnmatch.fnmatchcase(branch, str(g)) for g in fine):
                kept += 1
                continue
            looked += 1
            date = as_date(stamp)
            if date is None or date > old or decided_row(named.get(branch, []), today):
                continue
            if asked < CHERRY_LIMIT:  # a slow question: only for the newest ones, the ones that are shown
                asked += 1
                code, picked = git(repo.folder, "cherry", f"refs/heads/{repo.trunk}", f"refs/heads/{branch}", timeout=10)
                if code == 0 and not any(l.startswith("+") for l in picked.splitlines()):
                    continue  # every commit is in the trunk under another number
            left.append(f"分支 {branch}（{stamp}）")
    for header, cells in section(register, "成果"):
        what = cell(header, cells, "成果") or cells[0]
        if len([c for c in cells if not blank(c)]) < 2 or what.startswith("<"):
            continue
        looked += 1
        state, due = cell(header, cells, "狀態"), cell(header, cells, "期限")
        opened, until = as_date(cell(header, cells, "時間", "日期")), as_date(due)
        settled = DECIDED.search(state) or re.search(r"已放進|已併入|已合併|已打開", state)
        if settled or (until and until >= today and not blank(cell(header, cells, "負責"))):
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
    """KI-343: one line when the user's new message is much like a row of 使用者糾正過的事, or None. Only the letters are
    compared (the share of the row's two-letter pieces the message has), no phrase like 講過 is looked for."""
    if not isinstance(prompt, str) or not prompt.strip() or prompt.lstrip().startswith("<"):
        return None
    def pieces(text):
        text = re.sub(r"[\W_]", "", text.lower())
        return {text[n:n + 2] for n in range(len(text) - 1)}
    words, best = pieces(prompt), None
    for ident, said, times, how in correction_rows(read(pathlib.Path(director) / LESSONS)):
        row = pieces(said)
        share = len(row & words) / len(row) if len(row) >= 4 else 0
        if share >= least and (best is None or share > best[0]):
            best = (share, ident, said, times, how)
    if best is None:
        return None
    _, ident, said, times, how = best
    return (f"HINT H-343: 這句話和使用者糾正過的 {ident} 很像（「{said[:40]}」，已 {times} 次）。是同一件事就把次數加 1，"
            + (f"並看檢查 {how} 為什麼沒抓到" if not blank(how) else "並改成自動檢查（tools/local_checks/）；只寫文字擋不住"))


def check_corrections(director, repo_folder):
    """KI-343: (rows said twice or more with no check, number of rows)."""
    rows, left = correction_rows(read(director / LESSONS)), []
    for ident, _, times, how in rows:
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


def look(director, config=None, repo=None, rev=None, today=None, run=False, quick=False, words=True):
    """{"lines": [text], "warnings": n, "rows": n} of the whole check. quick: at a hook (check_worktrees). words: also what the
    user said since; a hook has that in a reminder of its own (heard.py)."""
    director = pathlib.Path(director).resolve()
    today = today or datetime.date.today()
    conf, whole = settings(director, config)
    folder = pathlib.Path(repo) if repo else director.parent / conf["repo"] if isinstance(conf.get("repo"), str) else director.parent
    trunk = whole.get("trunk") if isinstance(whole.get("trunk"), str) else None
    checkout = Repo(folder, rev, conf, director, trunk)
    ledger, register = read(director / LEDGER), read(director / REGISTER)
    rows, new = request_rows(ledger), scope.fresh(director)
    found, seen = check_requests(rows, checkout, today, run)
    switches, files = check_switches(checkout, conf, ledger + "\n" + register)
    results, looked, kept = check_results(checkout, conf, register, ledger + "\n" + register, today)
    coded, code_names, broken, missed = code_switches(checkout, conf, ledger + "\n" + register)
    trees, seen_trees, waiting_trees, failed = check_worktrees(checkout, conf, director, ledger + "\n" + register, today, quick) \
        if checkout.version else ([], 0, 0, [])
    corrections, said = check_corrections(director, folder)
    have = _load("have_it")
    stopped = have.stopped_work(director, have.project_lines(director))
    for code, left in (("SWITCH_UNDECIDED", list(dict.fromkeys(switches + coded))), ("SWITCH_PATTERN_BROKEN", broken), ("WORK_UNCOMMITTED", trees),
                       ("RESULT_UNDECIDED", results), ("CORRECTION_NO_CHECK", corrections)):
        if left:
            found[code] = left
    out = []
    if not rows and not new:
        out.append(f"WARN REQUESTS_NONE DIRECTOR/{LEDGER} 沒有任何一列，等於沒檢查：把使用者提過的要求記進去，一個要求一列")
    old = ledger_age(director / LEDGER, rows, checkout)
    if old:
        out.append(old)
    if checkout.version is None and checkout.name:
        out.append(f"WARN REQUEST_VERSION_UNKNOWN {checkout.name}：沒辦法對版本")
    for code in SAYS:
        if code in found:
            more = f" 等 {len(found[code])} 項" if len(found[code]) > SHOWN else ""
            out.append(f"WARN {code} {'、'.join(found[code][:SHOWN])}{more}：{SAYS[code]}")
    out += stopped
    heard = _load("heard")
    more, readable, whole, copies = heard.waiting(director) if words and (director / LEDGER).is_file() else ([], not words, True, [])
    if more:
        out.append("WARN " + heard.text_of(more, heard.kept_at(director, heard.load_state(director)), 20))
    warnings = len(out)
    if waiting_trees:
        out.append("NOTE WORKTREES_UNFINISHED 還有工作樹沒查完有沒有未提交的檔，下次接著查；要現在看完就跑 request_ledger.py check")
    states = "、".join(f"{s} {sum(1 for c in rows if len(c) > 3 and c[3] == s)}" for s in STATES)
    checked = [(len(rows), f"個要求（{states}）")]
    if checkout.version:
        checked += [(seen["commits"] + seen["switches"], f"個提交和開關，對 {checkout.name}"), (len(files), "個開關檔"),
                    (len(code_names), "個程式碼裡的開關"), (looked, "項成果（未合併的分支、成果表）"), (seen_trees, "個工作樹的未提交檔案")]
    checked.append((said, "條使用者糾正"))
    outside = ["使用者說過的話裡有沒有沒登記的要求（要總監讀；程式只列出表更新之後的話）"] if readable else \
        ["使用者說過、但沒登記的要求（讀不到對話紀錄）"]
    if not whole:
        outside.append("更早的對話（紀錄太大，只看了最後一段）")
    if copies:
        outside.append(f"{len(copies)} 個對話最近說的話（這次讀不到新的，看的是舊抄本，可能少了最近幾句）")
    if seen["words_only"]:
        outside.append(f"{seen['words_only']} 個已生效只有文字證據，程式沒辦法確認")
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
    return {"lines": out, "warnings": warnings, "rows": len(rows), "scope": scope.lines("REQUESTS", checked, outside, empty_ok=True)}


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
    if path.exists() or not path.parent.is_dir():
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
    ap.add_argument("action", choices=("check", "init", "seen"), nargs="?", default="check")
    ap.add_argument("--director", default="DIRECTOR", help="the DIRECTOR folder (default: DIRECTOR/ here)")
    ap.add_argument("--config", help="director_work.json (default: in the DIRECTOR folder)")
    ap.add_argument("--repo", help="the checkout the delivered version is made from (default: the folder above DIRECTOR)")
    ap.add_argument("--rev", help="the version the user gets: a tag, a branch or a commit")
    ap.add_argument("--today", help="a date instead of the clock (tests)")
    ap.add_argument("--upto", metavar="ID", help="seen: the last message of the user that is read")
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
    if a.today and as_date(a.today) is None:
        print(f"REQUESTS: NOT_RUN --today {a.today!r} is no date YYYY-MM-DD")
        return 2
    found = look(director, a.config, a.repo, a.rev, as_date(a.today) if a.today else None, a.run)
    print("\n".join([f"~ {line}" for line in found["lines"]] + found["scope"]))
    print(f"REQUESTS: {'WARN' if found['warnings'] else 'OK'} rows={found['rows']} warnings={found['warnings']}")
    return 1 if a.strict and found["warnings"] else 0


if __name__ == "__main__":
    sys.exit(main())

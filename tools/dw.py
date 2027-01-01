"""One way in to the tools, by the moment (6.0.0, KI-386). It decides nothing: it runs the tools that belong to the moment, shows what each one
found, and says what was not looked at. The tools keep their names and options; hooks and projects go on calling them.

  python -I -X utf8 tools/dw.py start                      where the work stands, what the user said since, what waits
  python -I -X utf8 tools/dw.py dispatch ORDER ...         before work is handed out: the order, what is there already, open issues, the DISPATCH line
  python -I -X utf8 tools/dw.py list                       requests, decisions, issues, the plan, the completion table
  python -I -X utf8 tools/dw.py done REPORT ORDER          before work is called done: report against order, scope, evidence, language, rounds
  python -I -X utf8 tools/dw.py health                     the set-up: guards, settings, folders, which guards this project has wired and which not;
                                                           what the project has and what could be put together (--map: all of it, KI-390)
  python -I -X utf8 tools/dw.py usage [--days 7]           where the tokens went, looking again at logs, standing still
  python -I -X utf8 tools/dw.py have "what you want to do"  what is there, to choose from by its meaning (without words: all of it, KI-559), and what is like it in words (KI-529): DW's own rules, documents, tools and templates, the project's
                                                           ways of working, what the user said, files and branches
  python -I -X utf8 tools/dw.py pretest [CHANGED ...]      the checks the project set up, before a test on a shared machine

  --repo DIR (default: here)   --config director_work.json   --all: everything each tool prints   --dry-run: only name the calls

Every one of them first says what is due by the project's own records (tool_use.py due): work nobody answered for, a review, a wake time.
A report is checked by itself (KI-522): when a file with an `ORDER:` line that names an order and a `RESULT:` line is written, the hook after the tool
starts `done` for it in the background (what belongs to that order only, RUN_SECONDS at most, no process left behind) and the check at the end of a turn
reads what it found. That counts only for the very report, order and commit it looked at; still running or another version is never a pass.
A tool that breaks or takes longer than --timeout seconds does not stop the others: it is listed as not checked, with the reason. A project
without hooks gets the checks of the end of a turn in `dispatch` and `done` (KI-405). The last lines are always the same:

  CHECKED dw done: 6 項 ...        NOT_CHECKED dw done: evidence（...）        TODO dw done: 2 ...
  DW done: OK|TODO|NOT_CHECKED ran=n not_checked=n todo=n

Exit 0 nothing to do, 1 something to do, 2 nothing was checked or a tool that should run did not (never OK then). pretest: director_work.json "pretest": {"pre_tr": ["--config", "PRE_TR.json"],
"hash_check": [...], "own name": {"cmd": [...]}}: only what is named there runs; {python}, {repo} and {director} are filled in.
A check of the project's own with "reuse": {"files": [...], "env": [...]} (what it depends on besides what git sees) does not run again while
nothing changed (evidence_record.py run --reuse, KI-393); --fresh runs it. Not for one that measures speed or hunts a fault that comes and goes.
"""
import argparse
import concurrent.futures
import contextlib
import datetime
import hashlib
import importlib.util
import json
import os
import pathlib
import re
import subprocess
import sys
import threading
import time

HERE = pathlib.Path(__file__).resolve().parent
SAID = re.compile(r"^(?:~\s*)?(?:FAIL|WARN|MISSING|BLOCK|STOP|INVALID|NOT_|HINT|OVERDUE|DUE_|UNREADABLE|NOTE KNOWN|EMPTY|TODO|LATE|STALE)|\bFAIL\b")
BAD = re.compile(r"^(?:~\s*)?(?:FAIL|MISSING|BLOCK|STOP|INVALID|OVERDUE)\b|^~?\s*WARN DUE_")
MOST = 12  # lines of one tool without --all
RUN_SECONDS, SETTLE, TRIES, KEEP_DAYS = 90, 2, 3, 3  # one check in the background; how long the report must be left alone first; starts for one version; days
HAND_IN = re.compile(r"(?m)^[ \t]*(?:[-*][ \t]+)?ORDER[ \t]*:[ \t]*`?(?P<order>[^\s`]+)")
HAND_IN_RESULT = re.compile(r"(?m)^[ \t]*(?:[-*][ \t]+)?RESULT[ \t]*:")
WHOLE_PROJECT = ("check_inventory", "worktree")  # `done` by hand looks at these too; they say nothing about one order
RUNNING, FOUND, BEHIND = set(), {}, []  # the tools that run now; what the last main() found; is this the check in the background
PRETEST = ("pre_tr", "run_plan_check", "flag_check", "sim_check", "ruler_check", "hash_check", "measure_guard")


def _load(name):
    spec = importlib.util.spec_from_file_location(f"dw_entry_{name}", HERE / f"{name}.py")
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


class Skip(str):
    """Why a check does not run here."""


def first(*paths):
    return next((p for p in paths if p.is_file()), None)


def resume_of(repo, director):
    return first(repo / "RESUME_STATE.md", director / "RESUME_STATE.md")


def settings_of(repo):
    """The settings files of the platform that apply here: the user's, the project's, this machine's; or the ones the variant names (hook_files)."""
    named = _load("variant_info").hook_settings(repo)
    if named is not None:
        return [data for _, data in named]
    out = []
    for path in (pathlib.Path.home() / ".claude" / "settings.json", repo / ".claude" / "settings.json", repo / ".claude" / "settings.local.json"):
        try:
            data = json.loads(path.read_text(encoding="utf-8-sig"))
        except (OSError, ValueError):
            continue
        out += [data] if isinstance(data, dict) else []
    return out


def audit_of(repo, director):
    """The action log: where the hooks write it, else the usual places; None when there is none."""
    try:
        settings = settings_of(repo)
    except ValueError:  # what is wrong with the variant's field is said where the guards are listed
        settings = []
    named = re.findall(r"audit_log\.py[^\n]*?--log[ =]+(?:\\?\"([^\"\\]+)|(\S+))", "\n".join(
        str(h.get("command", "")) for data in settings for rows in (data.get("hooks") or {}).values() if isinstance(rows, list)
        for e in rows if isinstance(e, dict) for h in e.get("hooks") or [] if isinstance(h, dict)))
    try:
        named = [pathlib.Path(_load("audit_log").expand(a or b, repo)) for a, b in named]
    except Exception:  # noqa: BLE001 - the usual places then
        named = []
    return first(*named, director / ".dw_state" / "audit.jsonl", repo / ".dw_state" / "audit.jsonl")


def wiring(repo, config):
    """(which guards the hooks of this project run, which they do not), from the settings files that apply (KI-405)."""
    use = _load("tool_use")
    rows, have = use.table(), {}
    for data in settings_of(repo):
        for name, events in use.wired(data, rows).items():
            have.setdefault(name, []).extend(e for e in events if e not in have.get(name, []))
    hooks = sorted(name for name, row in rows.items() if row.get("when") == "hook")
    no_use = use.decided(config)
    return have, [name for name in hooks if name not in have and name not in no_use]


def evidence_of(report, order, director, repo):
    """The folder that holds the evidence files the report names, or Skip with the reason; None when it names none (KI-411)."""
    try:
        said = pathlib.Path(report).read_text(encoding="utf-8-sig", errors="replace")
        names = set(_load("gate_check").EVIDENCE_FILE.findall(said))
    except OSError:
        return None  # the check of the report says that it is not there
    if not names:
        return None
    tops = [pathlib.Path(report).parent, pathlib.Path(order).parent, director / "evidence", repo / "evidence"]
    held = {}
    for top in dict.fromkeys(t.resolve() for t in tops):
        for path in (p for n in names for p in ([top / n] if top.name != "evidence" else [top / n, *top.rglob(n)])):
            if path.is_file():
                held.setdefault(path.parent, set()).add(path.name)
    for word in set(re.findall(r"[\w./\\-]+[/\\][\w.-]+\.json\b", said)):  # evidence/AC-1.json: where the report says it is
        for path in (top.resolve() / word.replace("\\", "/") for top in (pathlib.Path(report).parent, repo, director)):
            if path.is_file():
                held.setdefault(path.resolve().parent, set()).add(path.name)
    if not held:
        return Skip(f"報告寫的證據一個都找不到：{'、'.join(sorted(names)[:4])}{'…' if len(names) > 4 else ''}")
    best = max(held, key=lambda folder: len(held[folder]))
    if set().union(*held.values()) - held[best]:
        return Skip(f"證據分在 {len(held)} 個資料夾，沒有一個放齊：用 gate_check.py --match 加 --evidence-dir 分開對")
    return best


def lacking(path):
    """Why a file the project may register under another name is not looked at (None: the project says it has none)."""
    return Skip(f"沒有 {path.name}" if path else "專案寫明不用")


def false_block(order, repo):
    """The examples that must go through when an order changes a file of blocking rules (6.1.0, KI-515): every rule's own, run with the changed copy of
    the tools, and those of the order."""
    gate = _load("dispatch_check")
    text = pathlib.Path(order).read_text(encoding="utf-8", errors="replace") if pathlib.Path(order).is_file() else ""
    named, rows = gate.block_rule_files(text), []
    for folder in sorted({(repo / p).parent for p in named}):
        tool = folder / "rules_purpose_check.py"
        rows.append(("每條規則一定要放行的例子", None, [sys.executable, "-I", "-X", "utf8", str(tool), "check"] if tool.is_file()
                     else Skip(f"{folder.as_posix()} 沒有 rules_purpose_check.py")))
    own = ["order", order] if gate.FB_HEADING.search(text) else Skip("這張單沒有另外寫例子" if named else "這張單不改會擋人的規則")
    return [*rows, ("不誤擋的例子", "rules_purpose_check", own)]


def plan(what, args, repo, director, config, days, fresh=False):
    """[(what it looks at, tool, its arguments or Skip)] of one moment."""
    log, resume = director / "DIRECTOR_LOG.md", resume_of(repo, director)
    own = _load("_runtime").registered  # KI-420: the files this project registered, not only DW's names
    named = own("known_issues_file", director)
    ledger, no_ledger = named or director / "-", lacking(named)
    conf = ["--config", str(config)] if config else []
    index = own("anti_repeat_file", director) or director / "-"
    issues = ("問題總表", "known_issues_check", [str(ledger), "--root", str(director)] if ledger.is_file() else no_ledger)
    if what == "have":
        return []  # one question, answered by have_it.have() itself
    if what == "start":
        return [("接續檔", "resume_inject", ["--file", str(resume), *conf] if resume else Skip("沒有 RESUME_STATE.md")),
                ("要求和到期的事", "request_ledger", ["waits", "--director", str(director), *conf]),
                ("換手", "handoff", ["takeover", "--director", str(director)]),
                ("沒收尾的工作", "stop_gate", ["leftovers", *conf])]
    if what == "dispatch":
        rows = [("工單", "dispatch_check", ["--order", *args, *(["--log", str(log)] if log.is_file() else []), "--repo", str(repo), *conf])]
        rows += [("以前做過、踩過、叫停過", "have_it", ["lessons", *args, "--director", str(director), "--repo", str(repo)]), issues]
        return rows + [("派工行", "gate_check", ["--hash", *args, *conf])]
    if what == "list":
        table = first(director / "COMPLETION.md", director / "COMPLETION_TABLE.md")
        planned = own("plan_file", director)
        plans = first(planned or director / "-", director / "MASTER_PLAN.md")
        return [("登記的檔讀不讀得懂", "gate_check", ["--papers", str(director)]), ("使用者的要求", "request_ledger", ["check", "--director", str(director), "--repo", str(repo), *conf]), issues,
                ("計劃", "plan_check", [str(plans), "--root", str(director), *(["--ledger", str(ledger)] if ledger.is_file() else []),
                                      *(["--index", str(index)] if index.is_file() else [])] if plans else lacking(planned)),
                ("完成表", "completion", [str(table), "--root", str(director)] if table else Skip("沒有 COMPLETION.md"))]
    if what == "done":
        report, order = args
        audit = audit_of(repo, director)
        proof = evidence_of(report, order, director, repo)
        traps = first(director / "KNOWN_TRAPS.md", repo / "KNOWN_TRAPS.md")
        return [("報告對工單", "gate_check", ["--match", report, order, *(["--dispatch-log", str(log)] if log.is_file() else []),
                                                 *(["--evidence-dir", str(proof)] if isinstance(proof, pathlib.Path) else []), *conf]),
                ("指派給這張單的要求和決定", "request_ledger", ["left", "--order", order, "--report", report, "--director", str(director)]),  # KI-458
                ("只動了該動的", "scope_check", ["--order", order, "--repo", str(repo), *conf]),
                ("報告對實際動作", "report_vs_audit", ["--report", report, "--order", order, "--log", str(audit), "--repo", str(repo)]
                 if audit else Skip("沒有動作紀錄（沒接稽核 hook）")),
                *([("證據", "gate_check", proof)] if isinstance(proof, Skip) else []),
                *false_block(order, repo),
                ("踩過的陷阱", "trap_export", [str(traps), "--order", order, "--repo", str(repo)] if traps else Skip("沒有 KNOWN_TRAPS.md")),
                ("語言", "lang_check", [report, *conf]),
                ("這次多了什麼、少了什麼", "check_inventory", ["map", "--look", "--repo", str(repo), "--director", str(director)]),
                ("各條線合得起來嗎", "worktree", ["try", str(repo)]),
                ("修了幾輪", "round_check", ["--resume", str(resume), *conf] if resume else Skip("沒有 RESUME_STATE.md")),
                ("沒收尾的工作", "stop_gate", ["leftovers", *conf]),
                ("交付紀錄", "delivery", ["check", "--director", str(director), "--repo", str(repo), *conf]
                 if (director / "evidence" / "DELIVERY.json").is_file() else Skip("還沒有交付紀錄"))]
    if what == "health":
        return [("環境和設定", "doctor", ["--repo", str(repo), "--director", str(director)]),
                ("專案自己的檢查", "doctor", ["--repo", str(repo), "--local-checks"]), ("建置", "setup_check", [str(director)]),
                ("防護", "guard_check", ["all", "--director", str(director), "--repo", str(repo), *conf]),
                ("分類和整理", "check_inventory", ["map", "--repo", str(repo), "--director", str(director)]),
                ("升級", "migrate_check", ["--project", str(repo), *conf]), ("工具有沒有用", "tool_use", ["--repo", str(repo), *conf])]
    if what == "usage":
        since = (datetime.date.today() - datetime.timedelta(days=days)).isoformat()
        audit = audit_of(repo, director)
        return [("額度花在哪", "quota_report", ["--since", since]), ("各對話用量", "usage_report", ["--since", since]),
                ("用在哪類工作", "usage_mix", ["--since", since, "--check"]),
                ("重看紀錄和乾等", "poll_hint", ["report", "--log", str(audit), "--days", str(days)] if audit else Skip("沒有動作紀錄（沒接稽核 hook）"))]
    return pretest(args, repo, director, config, fresh)


def pretest(changed, repo, director, config, fresh=False):
    """Only what the project set up."""
    try:
        conf = json.loads(pathlib.Path(config).read_text(encoding="utf-8-sig")).get("pretest") if config else None
    except (OSError, ValueError, AttributeError) as error:
        return [("設定", "pre_tr", Skip(f"讀不到 pretest 設定（{type(error).__name__}）"))]
    conf = dict(conf) if isinstance(conf, dict) else {}
    own = first(director / "PRE_TR.json", director / "pre_tr.json")
    if own and "pre_tr" not in conf:
        conf["pre_tr"] = ["--config", str(own)]
    fill = lambda words: [str(w).replace("{python}", sys.executable).replace("{repo}", str(repo)).replace("{director}", str(director)) for w in words]  # noqa: E731
    out = []
    for name in [*PRETEST, *(n for n in conf if n not in PRETEST)]:
        row = conf.get(name)
        reuse = row.get("reuse") if isinstance(row, dict) else None
        if isinstance(row, dict) and isinstance(row.get("cmd"), list) and isinstance(reuse, dict):  # KI-393
            uses = [x for key, flag in (("files", "--uses"), ("env", "--uses-env")) for word in fill(reuse.get(key) or []) for x in (flag, word)]
            out.append((name, "evidence_record", ["run", "--reuse", "--verbose", "--out-dir", str(_load("_runtime").state_home(director) / "reuse"), "--label", name,
                                                  "--cwd", str(repo), *uses, *(["--fresh"] if fresh else []), "--", *fill(row["cmd"])]))
        elif isinstance(row, dict) and isinstance(row.get("cmd"), list):
            out.append((name, None, fill(row["cmd"])))
        elif name in PRETEST and isinstance(row, list):
            row = fill(row)
            if name == "pre_tr":
                if "--config" in row and not pathlib.Path(row[row.index("--config") + 1]).is_absolute():
                    row[row.index("--config") + 1] = str(director / row[row.index("--config") + 1])
                row += [] if {"--changed", "--git-diff", "--classes"} & set(row) else ["--changed", *changed] if changed else ["--git-diff", "HEAD"]
                row += [] if "--repo" in row else ["--repo", str(repo)]
            out.append((name, name, row))
        else:
            out.append((name, name, Skip("專案沒有設定")) if row is None else (name, name, Skip("設定要是一串參數")))
    return out


def run_whole(call, seconds, repo):
    """subprocess.run for the check in the background: whatever happens, nothing it started is left behind (proc_tree)."""
    work = _load("proc_tree").spawn_in_job(call, cwd=repo, stdout=subprocess.PIPE, stderr=subprocess.PIPE, stdin=subprocess.DEVNULL, encoding="utf-8", errors="replace")
    RUNNING.add(work)
    try:
        out, err = work.process.communicate(timeout=seconds)
    finally:
        work.end(settle=2)
        RUNNING.discard(work)
    return subprocess.CompletedProcess(call, work.process.returncode, out, err)


def order_of(report, text, folders):
    """The order a report says it answers, as a file that is there; None: no hand-in (no ORDER: and RESULT: line, or no such order)."""
    named = HAND_IN.search(text) if HAND_IN_RESULT.search(text) else None
    if not named:
        return None
    word = named["order"].replace("\\", "/")
    names = [word] if word.endswith(".md") else [word, f"{word}.md"]
    paths = (top / part / name for top in (report.parent, *folders) for part in ("", "orders", "DIRECTOR/orders") for name in names)
    return next((p.resolve() for p in paths if p.is_file() and p.resolve() != report), None)


def version_of(report, order):
    """What a check was made of: the report, the order and the commit, as they are now."""
    out = [hashlib.sha256(pathlib.Path(p).read_bytes()).hexdigest() for p in (report, order)]
    top = _load("_runtime").git_folders(pathlib.Path(order).parent)[0]
    mark = top / ".git" if top else None
    if mark:
        own = mark if mark.is_dir() else (top / mark.read_text(encoding="utf-8").split(":", 1)[1].strip())
        log = own / "logs" / "HEAD"
        out.append(hashlib.sha256(log.read_bytes()).hexdigest() if log.is_file() else "")
    return out


def read_record(path):
    try:
        found = json.loads(path.read_text(encoding="utf-8"))
        return found if isinstance(found, dict) else {}
    except (OSError, ValueError):
        return {}


def hand_in(names, folder, state, session):
    """Start the check of each report among the files NAMES (as written in FOLDER). Costs one small read for any other file."""
    home = state.parent.parent if state.parent.name.upper() == "DIRECTOR" else state.parent  # never the folder above the project: that is somebody else's
    top = _load("_runtime").git_folders(folder)[0]
    for name in names:
        report = pathlib.Path(folder, name).resolve()
        if report.suffix.lower() != ".md" or not report.is_file() or report.stat().st_size > 1 << 20:
            continue
        text = report.read_text(encoding="utf-8-sig", errors="replace")
        order = order_of(report, text, [p for p in (top, home) if p])
        if order:
            start(report, order, state, session)


def start(report, order, state, session, repo=None):
    """`dw.py done` for it as a program of its own; nothing waits for it. False: this version was started TRIES times already."""
    path = state / "hand_in" / f"{hashlib.sha256(os.path.normcase(str(report)).encode('utf-8')).hexdigest()[:16]}.json"
    old, version = read_record(path), version_of(report, order)
    tries = old.get("tries", 0) if old.get("version") == version else 0
    if old.get("version") == version and (old.get("state") == "done" or time.time() < old.get("ends", 0)):
        return True
    if tries >= TRIES:
        return False
    common = _load("_common")
    _load("_runtime").ready_state_dir(state)
    path.parent.mkdir(parents=True, exist_ok=True)
    repo = str(repo or _load("_runtime").git_folders(order.parent)[0] or state.parent)
    run = f"{os.getpid()}-{time.time_ns()}"
    common.write_json_atomic(path, {"run": run, "state": "running", "report": str(report), "order": str(order), "repo": repo, "session": session, "version": version, "tries": tries + 1,
                                    "ends": time.time() + RUN_SECONDS + SETTLE + 5})
    import tempfile  # noqa: PLC0415 - only for this start
    how = {"creationflags": subprocess.CREATE_NO_WINDOW} if os.name == "nt" else {"start_new_session": True}
    subprocess.Popen([sys.executable, "-I", "-X", "utf8", str(HERE / "dw.py"), "done", str(report), str(order), "--repo", repo, "--record", str(path), "--run", run],
                     stdin=subprocess.DEVNULL, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, cwd=tempfile.gettempdir(), **how)  # in tools/ Windows would not let an update replace that folder while it runs
    return True


def behind(a):
    """The program start() began: wait until the report is left alone, run `done` for this order, keep what it found. It ends itself, with all it started."""
    path, begun = pathlib.Path(a.record), time.time()

    def stop():
        for work in list(RUNNING):
            with contextlib.suppress(Exception):
                work.end(settle=1)
        os._exit(3)
    BEHIND.append(True)
    last = threading.Timer(RUN_SECONDS + SETTLE, stop)
    last.daemon = True
    last.start()
    time.sleep(SETTLE)
    mine = read_record(path)
    if mine.get("run") != a.run:  # the report was written again: the next one looks at it
        return 0
    version = version_of(*a.files)
    try:  # what it prints goes nowhere: what it found is kept
        code = main(["done", *a.files, "--repo", a.repo, "--of-order", "--timeout", str(max(5, int(RUN_SECONDS - (time.time() - begun)) // 2))])
    except Exception as error:  # noqa: BLE001 - a check that broke is none
        code = 2
        FOUND.update(todo=[], failed=[f"檢查自己壞了（{type(error).__name__}）"])
    if read_record(path).get("run") == a.run:
        _load("_common").write_json_atomic(path, {**mine, "version": version, "state": "done", "code": code, "seconds": round(time.time() - begun, 1), **FOUND})
    return 0


TOLD_HAND_IN, FULL, STALE = "hand_in_told.json", 3, 86400


def hand_in_lines(state, session):
    """What to say at the end of a turn about the reports this conversation wrote: what the check found, or that this version is not checked. 6.2.0: again only when
    the report, its order or the result is another one. What was said was kept in a list of 50 for all reminders: with 69 reports each of them was said at every stop, and a
    commit made all of them new. Nothing said is no pass: only a check that found nothing is."""
    found, common, file = [], _load("_common"), state / TOLD_HAND_IN
    try:
        book = common.read_kept(file, {})
    except OSError:
        book = {}
    told = dict(book)
    for path in sorted((state / "hand_in").glob("*.json")):
        if time.time() - path.stat().st_mtime > KEEP_DAYS * 86400:
            path.unlink()  # its own record of an old check
            told.pop(path.stem, None)
            continue
        row = read_record(path)
        report, order = pathlib.Path(row.get("report") or "-"), pathlib.Path(row.get("order") or "-")
        if row.get("session") != session or not report.is_file() or not order.is_file():
            continue
        version, kept = version_of(report, order), row.get("version") or []
        same = version == kept
        commit_only = not same and version[:2] == kept[:2] and len(version) == len(kept)
        written = report.stat().st_mtime
        if commit_only and row.get("state") == "done" and row.get("code") != 0 and time.time() - written > STALE:
            same = True  # an old one that did not pass is not looked at again for every commit; it goes on being none
        again, before = f"dw.py done \"{report}\" \"{order}\"", str(told.get(path.stem) or "")
        if same and row.get("state") == "done":
            if row.get("code") == 0:
                continue
            said = f"交件檢查 {report.name}：" + (f"{len(row['todo'])} 項要處理：{'；'.join(row['todo'])}" + (f"；另有 {len(row['failed'])} 項沒查成" if row.get("failed") else "") if row.get("todo") else f"沒查成，不算通過：{'；'.join(row.get('failed') or [])}")
            what = said
        else:
            what = "".join(version[:2])  # said once for what was written, not for every commit
            if same and time.time() < row.get("ends", 0):
                said = f"交件檢查 {report.name}：還在背景跑，還不算通過；下次停下會再看，急著要就跑"
            elif start(report, order, state, session, row.get("repo")):
                said = f"交件檢查 {report.name}：還沒查到現在這一版，不算通過；已在背景重查，急著要就跑"
            else:
                said, what = f"交件檢查 {report.name}：背景試了 {TRIES} 次都沒查完，不算通過；自己跑", what + "tries"
            if commit_only and before.startswith(f"{session} "):
                continue
        mark = f"{session} {hashlib.sha256(what.encode('utf-8')).hexdigest()[:12]}"
        if mark != before:
            told[path.stem] = mark
            found.append((written, report.name, f"{said[:300]}（{again}）"))
    if told != book:
        try:
            _load("_runtime").ready_state_dir(state)
            common.write_kept(file, told, book)
        except OSError as error:
            common.not_written(file, error)
    hints, found = _load("hints") if found else None, sorted(found, reverse=True)
    out = [hints.hint("H-522", hints.Ask(line), state_dir=state) for _, _, line in found[:FULL]]
    if found[FULL:]:
        out.append(hints.hint("H-522", hints.Ask(f"另外 {len(found) - FULL} 份報告也還不算通過：{'、'.join(name for _, name, _ in found[FULL:])[:200]}（一份一份看：dw.py done <報告> <工單>）"), state_dir=state))
    return out


def ask(row, repo, seconds):
    """(what, tool, exit code or None, output or why it was not checked)."""
    what, tool, args = row
    if isinstance(args, Skip):
        return what, tool, None, str(args)
    if tool and not (HERE / f"{tool}.py").is_file():
        return what, tool, None, "這個專案沒裝這支工具"
    call = [sys.executable, "-I", "-X", "utf8", str(HERE / f"{tool}.py"), *args] if tool else args
    try:
        done = run_whole(call, seconds, repo) if BEHIND else subprocess.run(call, capture_output=True, encoding="utf-8", errors="replace", timeout=seconds, cwd=repo, stdin=subprocess.DEVNULL)
    except subprocess.TimeoutExpired:
        return what, tool, None, f"超過 {seconds} 秒"
    except OSError as error:
        return what, tool, None, f"跑不起來（{type(error).__name__}）"
    text = (done.stdout + ("\n" + done.stderr if done.returncode else "")).strip()
    empty = next((line for line in text.splitlines() if line.startswith("NO_DATA")), "")
    if done.returncode == 3 or done.returncode and empty:  # KI-411: the tool itself says that it found nothing to look at
        return what, tool, None, (empty or (text.splitlines() or ["沒有訊息"])[-1])[:200]
    broken = "Traceback (most recent call last)" in done.stderr
    if broken or done.returncode not in (0, 1):
        return what, tool, None, f"{'工具自己壞了' if broken else '沒查成'}（結束碼 {done.returncode}）：{(text.splitlines() or ['沒有訊息'])[-1][:200]}"
    return what, tool, done.returncode, text


def shown(text, everything=False, whole=False):
    """The lines of a tool that say something is wrong, and its last line; all of them with --all."""
    rows = [line for line in text.splitlines() if line.strip()]
    if everything or whole:
        return rows if everything else rows[:40]
    said, why = [], False
    for line in rows[:-1]:
        why = bool(SAID.search(line)) or why and line[:1].isspace()  # the lines set in below a FAIL are its reasons
        said += [line] if why else []
    more = [f"（另外 {len(said) - MOST} 行，加 --all 看）"] if len(said) > MOST else []
    return said[:MOST] + more + rows[-1:]


def main(argv=None):
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("what", choices=["start", "dispatch", "list", "done", "health", "usage", "pretest", "have"])
    ap.add_argument("files", nargs="*", help="dispatch: the orders; done: the report and its order; pretest: the changed files; have: what you want to do")
    ap.add_argument("--repo", default=".", help="a folder of the project (default: here)")
    ap.add_argument("--config", help="its director_work.json (default: found)")
    ap.add_argument("--days", type=int, default=7, help="usage: the last N days (default 7)")
    ap.add_argument("--timeout", type=int, default=120, help="seconds for one tool (default 120)")
    ap.add_argument("--all", action="store_true", help="everything each tool prints")
    ap.add_argument("--dry-run", action="store_true", help="only name the calls")
    ap.add_argument("--fresh", action="store_true", help="pretest: also run the checks that passed on the same content before")
    ap.add_argument("--map", action="store_true", help="health: every rule, tool, test, list and document with its kind, purpose and state")
    ap.add_argument("--of-order", action="store_true", help="done: only what belongs to this order, without what the hooks of this project look at anyway")
    ap.add_argument("--record", help=argparse.SUPPRESS)
    ap.add_argument("--run", help=argparse.SUPPRESS)
    a = ap.parse_args(argv)
    if a.record:
        return behind(a)
    if a.map and a.what != "health":
        ap.error("--map goes with health")
    if a.what == "dispatch" and not a.files or a.what == "done" and len(a.files) != 2:
        ap.error("dispatch needs the order file(s); done needs REPORT ORDER")
    if a.files and a.what not in ("dispatch", "done", "pretest", "have"):
        ap.error(f"{a.what} takes no file")
    runtime, repo = _load("_runtime"), pathlib.Path(a.repo).resolve()
    try:
        config = runtime.config_for(repo, a.config)
    except ValueError as error:
        print(f"DW {a.what}: NOT_CHECKED {error}")
        return 2
    director = runtime.tool_home(repo, config)
    if a.what == "have":
        state = None if director else runtime.project_state(repo)  # a DIRECTOR folder in a folder that is no checkout
        director = director or (state.parent if state else None)
        if a.dry_run:
            print(f"已經有的: have_it.py have() {' '.join(a.files)}".rstrip())
            return 0
        have = _load("have_it")
        if not " ".join(a.files).strip():  # KI-559: all there is, to choose from
            print(have.with_ways(have.ways(director, repo if director else None, whole=True)))
            return 0
        state, session = runtime.project_state(repo) if director else None, runtime.own_session()
        there = bool(state and session and have.list_given(state, session))
        print(have.with_ways(have.LIST_AGAIN if there else have.give_list(state, session, director, repo) if state and session else have.ways(director, repo if director else None)))
        result = have.have(" ".join(a.files), director, repo if director else None)
        print("\n".join([*result["lines"], f"DW have: {'FOUND' if result['found'] else 'NONE'} found={result['found']}{'' if result['found'] else '（字面上沒有；先照意思對「現成的」那份）'}"]))
        return 0
    if director is None:
        print(f"DW {a.what}: NOT_CHECKED " + (runtime.no_project(repo) or "這裡沒有 director_work.json，也沒有 DIRECTOR 資料夾：用 --repo 指到專案"))
        return 2
    director, todo, skipped, ran, failed = pathlib.Path(director).resolve(), [], [], [], 0
    files = [str(pathlib.Path(f).resolve()) if a.what != "pretest" else f for f in a.files]
    if a.map:
        return subprocess.run([sys.executable, "-I", "-X", "utf8", str(HERE / "check_inventory.py"), "map", "--all", "--repo", str(repo), "--director", str(director)]).returncode
    if a.what == "dispatch" and not a.dry_run:
        try:
            print("".join(f"{line}\n" for line in _load("install").first_papers(director)), end="")
            for order in (f for f in files if pathlib.Path(f).is_file()):  # what changes the order comes first: the line with its hash is made beside the checks
                for step in (_load("have_it").pin_base, _load("have_it").attach):
                    line = step(order)
                    print(line, end="\n") if line else None
        except Exception as error:  # noqa: BLE001 - the check of the order tries it again and says what it could not do
            skipped.append(f"派工前的準備（{type(error).__name__}）")
    rows = plan(a.what, files, repo, director, config, a.days, a.fresh)
    if a.of_order:
        with contextlib.suppress(Exception):  # not known which hooks are wired: everything of the order runs
            wired = wiring(repo, config)[0]
            rows = [row for row in rows if row[1] not in WHOLE_PROJECT and not (row[1] in ("lang_check", "round_check") and row[1] in wired)]
    if a.dry_run:
        for what, tool, args in rows:
            print(f"{what}: " + (f"NOT_CHECKED {args}" if isinstance(args, Skip) else " ".join([f"{tool}.py" if tool else "", *args]).strip()))
        return 0
    try:
        due = [] if a.of_order else _load("tool_use").due(director, config)
    except Exception as error:  # noqa: BLE001 - what is due is said to be unknown, the rest goes on
        due = []
        skipped.append(f"到期的事（{type(error).__name__}）")
    for line in due:
        print(line)
        (todo if "WARN" in line else skipped).append(line.split("：")[0].strip("~ "))
    try:
        have, missing = wiring(repo, config)
        none = _load("variant_info").no_hook_file()
        if a.what == "health" or not have:
            print("GUARDS 接了：" + ("、".join(f"{n}（{'、'.join(e)}）" for n, e in sorted(have.items())) or f"一個都沒有{f'（這個平台沒有掛鉤檔：{none}）' if none else ''}")
                  + ("；沒接：" + "、".join(missing) if missing else ""))
        if none:
            skipped.append("掛鉤檔：平台版寫明沒有，所以沒有去看哪些防護接上了")
        if not have:
            skipped.append("沒接自動檢查：工作途中不會有提醒，也擋不到動作；派工和交件的檢查在這裡跑")
    except Exception as error:  # noqa: BLE001
        skipped.append(f"接了哪些防護（{type(error).__name__}）")
    details, broken = [], []
    with concurrent.futures.ThreadPoolExecutor(max_workers=3) as pool:
        for what, tool, code, text in pool.map(lambda row: ask(row, repo, a.timeout), rows):
            name = f"{tool}.py" if tool else what
            if code is None:
                skipped.append(f"{what}（{text}）")
                lost = what == "證據" or text.startswith(("超過 ", "跑不起來", "工具自己壞了", "沒查成"))
                failed += lost
                broken += [skipped[-1]] if lost else []
                continue
            ran.append(what)
            unread = re.search(r"(?m)^\W*(?:NOTE\s+)?NOT_CHECKED EVIDENCE: (.*)", text)  # a PASS nobody read the evidence of is no OK
            if unread and "證據" not in [row[0] for row in rows]:
                skipped.append(f"證據（{unread[1]}）")
                broken.append(skipped[-1])
                failed += 1
            print(f"== {what}（{name}）")
            print("\n".join(shown(text, a.all, a.what == "start" and tool == "resume_inject" or a.what == "dispatch" and tool in ("have_it", "gate_check"))) or "（沒有要說的）")
            if a.what == "dispatch" and tool == "dispatch_check":  # KI-457: how many parts an order lacks is always said, also when it is not held
                lacks = [line for line in text.splitlines() if re.search(r"ORDER_FIELDS .*少 \d+ 項", line)]
                now = [line for line in text.splitlines() if line.startswith("READY_NOW ")]  # KI-559: what else can start is no fault, and is said
                print("".join(f"{line}\n" for line in [*lacks, *now] if a.all is False and line not in shown(text)), end="")
                skipped += [f"工單是不是升級前的（{line.split('ORDER_FIELDS ')[1].split('：')[0]}）" for line in lacks if "NOT_CHECKED ORDER_FIELDS" in line]
            if code or any(BAD.search(line) for line in text.splitlines()):
                todo.append(what)
                why = [line.strip(" -~") for line in shown(text) if not line.startswith(("FAIL match", "NOW:"))]
                details.append(f"{what}：{(why or [''])[0][:110]}" + (f"（共 {len(why) - 1} 行）" if len(why) > 2 else ""))
    FOUND.update(todo=details, failed=broken)
    if a.what == "dispatch" and director:  # 6.1.0 (KI-542): before it goes out
        try:
            hints, orders = _load("rule_hints"), "\n".join(pathlib.Path(p).read_text(encoding="utf-8-sig", errors="replace") for p in files if pathlib.Path(p).is_file())
            near = hints.first_look(repo, orders, files[0] if files else "")
            print("".join(f"{line}\n" for line in [hints.one_text(None, "dw", [*near, ("H-545", hints.BETTER_WORK, "545")] if near else [], orders)] if line), end="")
        except Exception as error:  # noqa: BLE001 - the checks above stand without it
            skipped.append(f"他說過的和已經有的（{type(error).__name__}）")
    for line in _load("check_scope").lines(f"dw {a.what}", [(len(ran), "項：" + "、".join(ran) if ran else "項")], skipped):
        print(line)
    if todo:
        print(f"TODO dw {a.what}: {len(todo)} " + "、".join(todo))
    print(f"DW {a.what}: {'TODO' if todo else 'OK' if ran and not failed else 'NOT_CHECKED'} ran={len(ran)} not_checked={len(skipped)} todo={len(todo)}")
    return 1 if todo else 0 if ran and not failed else 2


if __name__ == "__main__":
    os.environ.setdefault("PYTHONUTF8", "1")
    sys.exit(_load("_runtime").within(main, **({"most": 5000} if sys.argv[1:2] == ["have"] else {})))

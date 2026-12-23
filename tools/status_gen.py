"""Write one `status.py` for a work line: after a compaction or a restart the line runs it once instead of re-checking
each thing by hand (lesson L-042). The generated script only reads, uses only the standard library and prints at most
--max-lines lines (default 60), each at most --width characters (a longer line keeps both ends: the middle of its
longest path, or else of the line, becomes "…", so the status word at the end stays; 2.2.4):

  LOG      the last --log-lines lines of each log (read from the end of the file, so a large log costs nothing)
  HASH     the last lines of each hash file, and the SHA-256 of each --checksum file
  DISK     free space in GiB on the --disk drive against --disk-min-gib (GiB = 2^30 bytes, lesson L-031)
  GIT      branch, upstream ahead / behind, changed-file count and the last commits of the --git worktree
  OUT      the newest --output-count files under each output folder, with size and age

Director sections (any of them, all optional; "Director" status in docs/06b):
  PO       (5.0.0 KI-183: also `~ WARN PO_PENDING_SELF` lines of `rule_hints.py po-pending` over the PO_PENDING*.md
           beside the page: items the Director may decide alone; shown, the exit code does not change)
           counts on the PO page: per "counts" item a regex (lines that match) or, for a JSON page, a "list" (dotted
           key; "extract" = a regex whose group 1 is the JSON inside an HTML page) counted where "field" == "value";
           a text page also gets a "PO hint" line for items still STATUS open with an ANSWER filled in (2.1.0 shadow);
           `~ PO_PAGE_MISSING` when DIRECTOR_STATE.md (beside the page, or "state") has no PO_PAGE_URL line: the PO
           page was not published and pinned (BOOTSTRAP step 6). 2.2.0 shadow: the exit code does not change
  ORDERS   order files (glob, default WO-*.md) in "dir" without a "closed" match: the open ones, newest first
           6.0.0 (KI-424): sent is not received. With a book of sent messages ("sent", default .dw_state/sent_messages.json
           beside "dir"; {"schema": "dw-sent-messages/1", "rows": [...]}, kept by the platform's adapter) each open order also
           says what the book has about its PRIMARY_WORKER: the last message to that recipient (to, name, readers or agent of
           a row; a row with "dropped" is passed over) is 已送達; else 已寄，沒送達 or 已寄，沒查 with the row's id. No such
           recipient in the book, or a book that cannot be read, is 沒查, never arrived. A SENT line counts the recipients
           whose last message did not arrive. No book: this platform keeps none, and nothing is said about it
  SENDS    lines of the pending-sends file that match "unsent" (default an unticked "- [ ]"); a folder: its files
  AUDIT    per action log (audit_log.py) of "globs": lines, blocked (hook_guard deny / pause) and log reads (the
           poll_hint.py rules) in the last "hours" (default 1), and how many sessions
  PROC     per "processes" item: whether a process whose command line matches "match" runs (NOT RUNNING exits 1)
  LOOPS    (3.0.0 B10, from agy 2.3.0-ds.6) the JSON file of `loop_guard.py scan --out FILE` (or --json): one line with
           the file's age, findings=<n>, the count per category that has findings, the categories the input cannot
           check (bad_args=NOT_CHECKED, child_error_unhandled=NOT_VERIFIED), events and streams; NO_DATA when the scan
           read no tool call. agy_audit.py loops --out (findings_total / counts) is read too. A missing or unreadable
           file is MISSING; findings do not change the exit code. Refresh the file at a checkpoint

  {"po_page": {"path": "PO_PENDING.md", "counts": [{"label": "answered", "regex": "..."},
     {"label": "notes new", "list": "notes", "field": "status", "value": "new"}]},
   "orders": {"dir": "orders", "glob": "WO-*.md", "closed": "...", "show": 8},
   "pending_sends": {"path": "PENDING_SENDS.md", "unsent": "..."},
   "audit": {"globs": ["audit/*.jsonl"], "hours": 1}, "processes": [{"label": "idle_watch", "match": "idle_watch"}],
   "loops": {"path": "loops.json"}}

templates/status_director.json is a Director config to copy.

A missing path prints MISSING; a missing path, a disk below the threshold, an unreadable PO page or a process that does
not run makes status.py exit 1.

Settings come from --config FILE (JSON, below; 6.0.0: or the project's director_work.json, whose `status` block holds the same keys) and/or
the flags; a flag replaces the config's value.

  {"schema_version": 1, "name": "line-a", "logs": ["run/out.log"], "log_lines": 8, "hash_files": ["run/hashes.txt"],
   "checksum": ["build/app.zip"], "outputs": ["run/frames"], "output_count": 5, "disk": ".", "disk_min_gib": 20,
   "git": ".", "max_lines": 60, "width": 160}

Relative paths are resolved against the config file's folder (flags: the current folder) and written into status.py
as absolute paths. An existing --out file is not replaced without --force.
"""
import argparse
import json
import os
import pathlib
import re
import sys


def dw_common():
    """tools/_common.py loaded by path (the tools run under python -I): atomic writes (4.0.0 N6)."""
    import importlib.util  # noqa: PLC0415
    import pathlib as _pathlib  # noqa: PLC0415
    spec = importlib.util.spec_from_file_location("dw_common", _pathlib.Path(__file__).with_name("_common.py"))
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


KEYS = {"name": str, "logs": list, "log_lines": int, "hash_files": list, "checksum": list, "outputs": list,
        "output_count": int, "disk": str, "disk_min_gib": (int, float), "git": str, "max_lines": int, "width": int,
        "po_page": dict, "orders": dict, "pending_sends": dict, "audit": dict, "processes": list, "loops": dict,
        "lines": dict}  # 2.3.0: "lines" is read by line_brief.py; status.py ignores it
DEFAULTS = {"name": "status", "logs": [], "log_lines": 8, "hash_files": [], "checksum": [], "outputs": [],
            "output_count": 5, "disk": None, "disk_min_gib": None, "git": None, "max_lines": 60, "width": 160,
            "po_page": None, "orders": None, "pending_sends": None, "audit": None, "processes": [], "loops": None,
            "lines": None}
DIRECTOR_KEYS = ("po_page", "orders", "pending_sends", "audit", "processes", "loops")  # 3.0.0 B10: loops
CLOSED = r"(?im)^\s*(?:STATUS|狀態)\s*[:=：]\s*(?:CLOSED|DONE|ACCEPTED|結案)"
UNSENT = r"^\s*[-*] \[ \]"
PATH_KEYS = ("logs", "hash_files", "checksum", "outputs")

TEMPLATE = r'''"""status.py for {name}: generated by DIRECTOR-WORK tools/status_gen.py; only reads. Regenerate instead of editing."""
import datetime
import glob
import hashlib
import json
import os
import re
import shlex
import shutil
import subprocess
import sys

CONFIG = json.loads({config!r})
problems = 0
out = []


def fit(text, width):
    """At most width characters, both ends kept (2.2.4): a cut from the end lost the status word after a long path."""
    if len(text) <= width:
        return text
    over = len(text) - width + 1
    paths = list(re.finditer(r"[^\s'\"]*[\\/][^\s'\"]*", text))
    if paths:
        m = max(paths, key=lambda m: len(m.group()))
        keep = len(m.group()) - over
        if keep >= 12:
            head = keep // 3
            return text[:m.start()] + m.group()[:head] + "…" + m.group()[len(m.group()) - (keep - head):] + text[m.end():]
    head = (width - 1) // 3
    return text[:head] + "…" + text[len(text) - (width - 1 - head):]


def say(text=""):
    out.append(fit(str(text), CONFIG["width"]))


def age(path):
    s = max(0, int(datetime.datetime.now().timestamp() - os.path.getmtime(path)))
    return f"{{s}}s" if s < 120 else f"{{s // 60}}m" if s < 7200 else f"{{s // 3600}}h"


def size(n):
    for unit in ("B", "KiB", "MiB", "GiB"):
        if n < 1024 or unit == "GiB":
            return f"{{n:.0f}} {{unit}}" if unit == "B" else f"{{n:.1f}} {{unit}}"
        n /= 1024


def tail(path, n):
    with open(path, "rb") as fh:
        fh.seek(0, 2)
        end = fh.tell()
        fh.seek(max(0, end - 65536))
        data = fh.read().decode("utf-8", errors="replace")
    return data.splitlines()[-n:] if n else []


def missing(kind, path):
    global problems
    problems += 1
    say(f"{{kind}} MISSING {{path}}")


{director_code}

def main():
    global problems
    say(f"STATUS {{CONFIG['name']}} {{datetime.datetime.now().astimezone().isoformat(timespec='seconds')}}")
    director()
    for path in CONFIG["logs"]:
        if not os.path.isfile(path):
            missing("LOG", path)
            continue
        say(f"LOG {{path}} ({{size(os.path.getsize(path))}}, modified {{age(path)}} ago)")
        for line in tail(path, CONFIG["log_lines"]):
            say("  " + line)
    for path in CONFIG["hash_files"]:
        if not os.path.isfile(path):
            missing("HASH", path)
            continue
        say(f"HASH {{path}} (modified {{age(path)}} ago)")
        for line in tail(path, 3):
            say("  " + line)
    for path in CONFIG["checksum"]:
        if not os.path.isfile(path):
            missing("HASH", path)
            continue
        digest = hashlib.sha256()
        with open(path, "rb") as fh:
            for block in iter(lambda: fh.read(1 << 20), b""):
                digest.update(block)
        say(f"HASH sha256 {{digest.hexdigest()[:16]}} {{path}}")
    if CONFIG["disk"]:
        try:
            free = shutil.disk_usage(CONFIG["disk"]).free / 2 ** 30
        except OSError as e:
            missing("DISK", f"{{CONFIG['disk']}} ({{e}})")
        else:
            low = CONFIG["disk_min_gib"] is not None and free < CONFIG["disk_min_gib"]
            problems += low
            limit = f" (min {{CONFIG['disk_min_gib']}} GiB)" if CONFIG["disk_min_gib"] is not None else ""
            say(f"DISK {{CONFIG['disk']}} free {{free:.1f}} GiB{{limit}} {{'LOW' if low else 'OK'}}")
    if CONFIG["git"]:
        def git(*args):
            return subprocess.run(["git", "-C", CONFIG["git"], *args], capture_output=True, text=True,
                                  encoding="utf-8", errors="replace", timeout=20)
        try:
            st = git("status", "--porcelain=v1", "-b")
        except (OSError, subprocess.TimeoutExpired) as e:
            st = None
            missing("GIT", f"{{CONFIG['git']}} ({{e}})")
        if st is not None and st.returncode:
            missing("GIT", f"{{CONFIG['git']}} (not a git worktree)")
        elif st is not None:
            lines = st.stdout.splitlines()
            branch = lines[0][3:] if lines and lines[0].startswith("## ") else "?"
            say(f"GIT {{CONFIG['git']}} {{branch}}; changed files {{len(lines) - 1}}")
            for line in git("log", "-3", "--format=%h %ad %s", "--date=short").stdout.splitlines():
                say("  " + line)
    for folder in CONFIG["outputs"]:
        if not os.path.isdir(folder):
            missing("OUT", folder)
            continue
        files = []
        for root, _, names in os.walk(folder):
            for n in names:
                p = os.path.join(root, n)
                try:
                    files.append((os.path.getmtime(p), p))
                except OSError:
                    pass
        files.sort(reverse=True)
        say(f"OUT {{folder}}: {{len(files)}} files, newest {{min(len(files), CONFIG['output_count'])}}")
        for _, p in files[:CONFIG["output_count"]]:
            say(f"  {{size(os.path.getsize(p))}}  {{age(p)}} ago  {{os.path.relpath(p, folder)}}")
    limit = CONFIG["max_lines"]
    if len(out) > limit:
        cut = len(out) - (limit - 1)
        del out[limit - 1:]
        say(f"TRUNCATED {{cut}} more lines (max_lines {{limit}})")
    try:
        sys.stdout.reconfigure(encoding="utf-8")
    except AttributeError:
        pass
    print("\n".join(out))
    return 1 if problems else 0


if __name__ == "__main__":
    sys.exit(main())
'''


DIRECTOR_CODE = r"""
def read_text(path):
    with open(path, encoding="utf-8-sig", errors="replace") as fh:
        return fh.read()


def po_count(text, count, extract):
    if count.get("regex"):
        return len(re.findall(count["regex"], text, re.M))
    if extract:
        found = re.search(extract, text, re.S)
        if not found:
            raise ValueError("extract does not match")
        text = found.group(1)
    data = json.loads(text)
    for key in count["list"].split("."):
        data = data[int(key)] if isinstance(data, list) else data[key]
    if not isinstance(data, list):
        raise ValueError(f"{count['list']} is not a list")
    if count.get("value") is None:
        return len(data)
    field = count.get("field") or "status"
    return sum(1 for item in data if isinstance(item, dict) and str(item.get(field)) == count["value"])


def audit_command(entry):
    raw = entry.get("input") or ""
    try:
        value = json.loads(raw)
        return str(value.get("command", "")) if isinstance(value, dict) else ""
    except ValueError:
        found = re.match(r'\{"command":\s*"(.*)', raw, re.S)
        return found.group(1).rstrip("\u2026") if found else ""


def when(entry):
    try:
        return datetime.datetime.fromisoformat(str(entry.get("ts")).replace("Z", "+00:00")).timestamp()
    except ValueError:
        return None


def recent(path, cutoff):
    # the log's lines from cutoff on, read from the end in 1 MiB blocks
    size = os.path.getsize(path)
    data, start = b"", size
    with open(path, "rb") as fh:
        while start > 0:
            step = min(start, 1 << 20)
            start -= step
            fh.seek(start)
            data = fh.read(step) + data
            lines = data.split(b"\n")
            first = lines[1] if start > 0 and len(lines) > 1 else lines[0]
            try:
                t = when(json.loads(first))
            except ValueError:
                t = None
            if t is not None and t < cutoff:
                break
    lines = data.split(b"\n")[1 if start > 0 else 0:]
    out = []
    for line in lines:
        try:
            entry = json.loads(line)
        except ValueError:
            continue
        t = when(entry) if isinstance(entry, dict) else None
        if t is not None and t >= cutoff:
            out.append(entry)
    return out


def command_lines(proc=None if os.name == "nt" else "/proc"):
    # Every running command line, or None when they cannot be listed. Linux reads /proc directly (4.0.0 B8g): no
    # dependence on a `ps` program, which a slim image may lack and which a host may replace with something else.
    if proc is not None and os.path.isdir(proc):
        out = []
        for name in os.listdir(proc):
            if not name.isdigit() or int(name) == os.getpid():
                continue
            try:
                with open(os.path.join(proc, name, "cmdline"), "rb") as f:
                    line = f.read().replace(b"\0", b" ").decode("utf-8", "replace").strip()
            except OSError:  # ended meanwhile, or not ours to read
                continue
            if line:
                out.append(line)
        return out
    if os.name == "nt":
        args = ["powershell", "-NoProfile", "-NonInteractive", "-Command",
                "Get-CimInstance Win32_Process | ForEach-Object { $_.CommandLine }"]
    else:
        args = ["ps", "-eo", "args"]
    try:
        done = subprocess.run(args, capture_output=True, text=True, encoding="utf-8", errors="replace", timeout=60)
    except (OSError, subprocess.TimeoutExpired):
        return None
    if done.returncode:
        return None
    return [x for x in done.stdout.splitlines() if x.strip() and "Win32_Process" not in x and "ps -eo args" not in x]


ARRIVED, NOT_KNOWN = "已送達", "沒查"


def sent_rows(path):
    # The last message to each recipient, oldest first: [row]; None without a book. ValueError: one that cannot be read.
    if not os.path.exists(path):
        return None
    data = json.loads(read_text(path))
    rows = data.get("rows") if isinstance(data, dict) and str(data.get("schema") or "").startswith("dw-sent-messages/1") else None
    if not isinstance(rows, list) or not all(isinstance(r, dict) and isinstance(r.get("to"), str) and isinstance(r.get("state"), str) for r in rows):
        raise ValueError("not a dw-sent-messages/1 book")
    last = {}
    for row in rows:
        if not row.get("dropped"):
            who = str(row.get("agent") or row.get("name") or row["to"])
            last.pop(who, None)
            last[who] = row
    return list(last.values())


def bare(name):
    return re.sub(r"\s*\[[^\[\]]*\]$", "", str(name)).strip()


def sent_state(row):
    if row["state"] == ARRIVED:
        return ARRIVED
    ident = f" {row['id']}" if row.get("id") else ""
    if row["state"] == NOT_KNOWN:
        return f"已寄，沒查{ident}" + (f"（{row['why']}）" if row.get("why") else "")
    return f"已寄，沒送達{ident}" + ("（說好等對方整輪做完再讀）" if row.get("waits") else "")


def order_sent(text, rows):
    # What the book says about the worker an order names; arrived only when a row says so.
    m = re.search(r"(?m)^[ \t]*PRIMARY_WORKER[ \t]*=[ \t]*(.+?)[ \t]*$", text)
    if not m:
        return "送達沒查：工單沒寫 PRIMARY_WORKER"
    quoted = re.search(r"「([^」]+)」|\"([^\"]+)\"", m.group(1))
    name = bare(next(g for g in quoted.groups() if g) if quoted else m.group(1))
    mine = [r for r in rows if name in (bare(r["to"]), bare(r.get("name") or ""), r.get("agent")) or name in (r.get("readers") or [])]
    return sent_state(mine[-1]) if mine else f"送達沒查：帳上沒有寄給「{name}」的訊息"


def director():
    global problems
    page = CONFIG["po_page"]
    if page:
        if not os.path.isfile(page["path"]):
            missing("PO", page["path"])
        else:
            text, parts = read_text(page["path"]), []
            for count in page["counts"]:
                try:
                    parts.append(f"{count['label']}={po_count(text, count, page.get('extract'))}")
                except (ValueError, KeyError, IndexError, TypeError) as e:
                    problems += 1
                    parts.append(f"{count['label']}=? ({e})")
            say(f"PO {page['path']}: " + ", ".join(parts))
            if not page.get("extract"):  # 2.1.0 shadow (report 5 F-4): the PO may fill ANSWER and leave STATUS open
                filled = [m.group(1) for m in re.finditer(r"(?ms)^[ \t]*ID[ \t]*:[ \t]*([A-Za-z0-9_-]+)(.*?)(?=^[ \t]*ID[ \t]*:|\Z)", text)
                          if re.search(r"(?im)^[ \t]*STATUS[ \t]*:[ \t]*open\b", m.group(2))
                          and re.search(r"(?im)^[ \t]*ANSWER[ \t]*:[ \t]*[^\s<]", m.group(2))]
                if filled:
                    say(f"PO hint: {len(filled)} item(s) still STATUS open with an ANSWER filled in "
                        f"({', '.join(filled[:5])}); read them on the page, the counts above may miss them")
        # 2.2.0 shadow: a project set up before 2.2.0 has no PO page link in DIRECTOR_STATE.md; say so, never fail
        state = page.get("state") or os.path.join(os.path.dirname(page["path"]), "DIRECTOR_STATE.md")
        if not (os.path.isfile(state) and re.search(r"(?m)^PO_PAGE_URL[ \t]*:", read_text(state))):
            say(f"~ PO_PAGE_MISSING: {state} has no PO_PAGE_URL line; publish and pin the PO page (BOOTSTRAP step 6)")
        hints = CONFIG.get("rule_hints")  # 5.0.0 C3W (L5, KI-183): PO_PENDING items the Director may decide alone
        pages = sorted(glob.glob(os.path.join(os.path.dirname(page["path"]), "PO_PENDING*.md")))
        if hints and os.path.isfile(hints) and pages and not page.get("extract"):
            try:
                done = subprocess.run([sys.executable, "-I", "-X", "utf8", hints, "po-pending"] + pages,
                                      capture_output=True, encoding="utf-8", errors="replace", timeout=60)
                for line in done.stdout.splitlines():
                    if line.startswith("~ WARN PO_PENDING_SELF"):
                        say(line)
            except (OSError, subprocess.SubprocessError):
                pass
    orders = CONFIG["orders"]
    if orders:
        if not os.path.isdir(orders["dir"]):
            missing("ORDERS", orders["dir"])
        else:
            files = [f for f in glob.glob(os.path.join(orders["dir"], orders["glob"])) if os.path.isfile(f)]
            files.sort(key=os.path.getmtime, reverse=True)
            closed = re.compile(orders["closed"])
            still = [f for f in files if not closed.search(read_text(f))]
            say(f"ORDERS {orders['dir']}: {len(still)} open of {len(files)}")
            try:
                rows, broken = sent_rows(orders["sent"]), ""
            except (OSError, ValueError) as e:
                rows, broken = [], f"送達沒查：送件帳讀不懂（{type(e).__name__}）"
                problems += 1
            for f in still[:orders["show"]]:
                note = "" if rows is None else "; " + (broken or order_sent(read_text(f), rows))
                say(f"  {os.path.basename(f)} (modified {age(f)} ago){note}")
            if len(still) > orders["show"]:
                say(f"  ... {len(still) - orders['show']} more")
            waiting = [r for r in rows or [] if r["state"] != ARRIVED]
            if broken:
                say(f"SENT {orders['sent']}: {broken}")
            elif waiting:
                say(f"SENT {orders['sent']}: {len(waiting)} 個收件人的最後一則還沒有送達的證據，不能當成正在做")
                for r in waiting[-5:]:
                    say(f"  {r.get('name') or r['to']}: {sent_state(r)}")
    sends = CONFIG["pending_sends"]
    if sends:
        path = sends["path"]
        if os.path.isdir(path):
            names = sorted(n for n in os.listdir(path) if os.path.isfile(os.path.join(path, n)) and not n.startswith("."))
            say(f"SENDS {path}: {len(names)} not sent" + ("" if names else " (nothing waiting)"))
            for n in names[:3]:
                say("  " + n)
        elif os.path.isfile(path):
            lines = [x.strip() for x in read_text(path).splitlines() if re.search(sends["unsent"], x)]
            say(f"SENDS {path}: {len(lines)} not sent" + ("" if lines else " (nothing waiting)"))
            for x in lines[:3]:
                say("  " + x)
        else:
            missing("SENDS", path)
    audit = CONFIG["audit"]
    if audit:
        paths = sorted({p for g in audit["globs"] for p in glob.glob(g) if os.path.isfile(p)})
        if not paths:
            missing("AUDIT", ", ".join(audit["globs"]))
        cutoff = datetime.datetime.now().timestamp() - audit["hours"] * 3600
        for path in paths:
            entries = recent(path, cutoff)
            blocked = sum(1 for e in entries if e.get("kind") == "decision"
                          and (e.get("result") or {}).get("status") in ("deny", "pause"))
            reads = sum(1 for e in entries if e.get("kind") in ("result", "failure")
                        and e.get("tool") in ("Bash", "PowerShell") and read_targets(audit_command(e)))
            sessions = len({e.get("session_id") for e in entries})
            say(f"AUDIT {os.path.basename(path)} last {audit['hours']:g}h: lines={len(entries)} blocked={blocked} "
                f"log_reads={reads} sessions={sessions}")
    if CONFIG["processes"]:
        listing = command_lines()
        for proc in CONFIG["processes"]:
            if listing is None:
                problems += 1
                say(f"PROC {proc['label']}: cannot list processes")
                continue
            hits = [x for x in listing if re.search(proc["match"], x, re.I)]
            problems += not hits
            say(f"PROC {proc['label']}: " + (f"running ({len(hits)})" if hits else "NOT RUNNING"))
    loops = CONFIG.get("loops")
    if loops:  # 3.0.0 B10: loop_guard.py scan --out / --json (agy_audit.py loops --out too)
        try:
            data = json.loads(read_text(loops["path"]))
            if "findings_total" in data:  # agy_audit.py loops --out
                total, counts = int(data["findings_total"]), dict(data["counts"])
                flagged = [f"{k}=NOT_VERIFIED" for k in data.get("not_verified") or []]
                where = f"sessions={data.get('sessions')}"
            else:  # loop_guard.py scan
                counts = {}
                for hit in data["findings"]:
                    counts[hit["category"]] = counts.get(hit["category"], 0) + 1
                total = len(data["findings"])
                cover = data["coverage"]
                flagged = ([] if cover.get("error_text") else ["bad_args=NOT_CHECKED"]) \
                    + ([] if cover.get("child_results") else ["child_error_unhandled=NOT_VERIFIED"])
                where = f"events={int(data['events'])} streams={int(data['streams'])}"
        except (OSError, ValueError, KeyError, TypeError, AttributeError) as e:
            missing("LOOPS", f"{loops['path']} ({type(e).__name__})")
        else:
            head = f"LOOPS {os.path.basename(loops['path'])} (modified {age(loops['path'])} ago)"
            if data.get("no_data"):
                say(f"{head}: NO_DATA (the scan read no tool call; not a measured 0)")
            else:
                say(f"{head}: findings={total}" + "".join(f" {k}={v}" for k, v in counts.items() if v)
                    + "".join(" " + f for f in flagged) + f"; {where}"
                    + ("; details: loop_guard.py scan" if total else ""))
"""


def director_code():
    """The status.py functions of the Director sections, with poll_hint.py's log-read rules copied in as they are."""
    source = pathlib.Path(__file__).with_name("poll_hint.py").read_text(encoding="utf-8")
    # 5.1.0 (KI-301): all its constants, from READERS on, not a fixed list of names
    found = re.search(r"^READERS = .*?^def read_targets.*?(?=^\S)", source, re.M | re.S)
    if not found:
        raise ValueError("poll_hint.py has no READERS ... read_targets")
    return found.group().rstrip() + "\n\n" + DIRECTOR_CODE


def director_settings(conf, base):
    """Check the Director sections and make their paths absolute; raises ValueError."""
    def text(value, where, empty=False):
        if not isinstance(value, str) or (not value and not empty):
            raise ValueError(f"{where}: a string")
        return value

    def regex(value, where):
        try:
            re.compile(text(value, where))
        except re.error as e:
            raise ValueError(f"{where}: not a regex ({e})")
        return value

    def only(value, where, keys):
        unknown = sorted(set(value) - set(keys))
        if unknown:
            raise ValueError(f"{where}: unknown key(s) {', '.join(unknown)}")

    def absolute(value):
        # os.path.abspath, not Path.resolve(): audit.globs hold '*', and Python 3.9 on Windows raises
        # WinError 123 when resolve() meets a wildcard (seen on the GitHub runner, not on a newer 3.9 build).
        return os.path.abspath(os.path.join(str(base), value))

    page = conf["po_page"]
    if page is not None:
        only(page, "po_page", ("path", "counts", "extract", "state"))
        page["path"] = absolute(text(page.get("path"), "po_page.path"))
        if page.get("state") is not None:
            page["state"] = absolute(text(page["state"], "po_page.state"))
        if page.get("extract") is not None:
            regex(page["extract"], "po_page.extract")
        counts = page.get("counts")
        if not isinstance(counts, list) or not counts or not all(isinstance(c, dict) for c in counts):
            raise ValueError("po_page.counts: a list of {label, regex} or {label, list, field, value}")
        for c in counts:
            only(c, "po_page.counts", ("label", "regex", "list", "field", "value"))
            text(c.get("label"), "po_page.counts.label")
            if (c.get("regex") is None) == (c.get("list") is None):
                raise ValueError(f"po_page.counts {c.get('label')}: give regex or list, one of them")
            if c.get("regex") is not None:
                regex(c["regex"], "po_page.counts.regex")
            else:
                text(c["list"], "po_page.counts.list")
                for key in ("field", "value"):
                    if c.get(key) is not None:
                        text(c[key], f"po_page.counts.{key}", empty=True)
    orders = conf["orders"]
    if orders is not None:
        only(orders, "orders", ("dir", "glob", "closed", "show", "sent"))
        orders["dir"] = absolute(text(orders.get("dir"), "orders.dir"))
        orders["sent"] = absolute(text(orders["sent"], "orders.sent")) if orders.get("sent") is not None \
            else str(pathlib.Path(orders["dir"]).parent / ".dw_state" / "sent_messages.json")
        orders["glob"] = text(orders.get("glob", "WO-*.md"), "orders.glob")
        orders["closed"] = regex(orders.get("closed", CLOSED), "orders.closed")
        orders.setdefault("show", 8)
        if not isinstance(orders["show"], int) or isinstance(orders["show"], bool) or orders["show"] < 0:
            raise ValueError("orders.show: 0 or more")
    sends = conf["pending_sends"]
    if sends is not None:
        only(sends, "pending_sends", ("path", "unsent"))
        sends["path"] = absolute(text(sends.get("path"), "pending_sends.path"))
        sends["unsent"] = regex(sends.get("unsent", UNSENT), "pending_sends.unsent")
    audit = conf["audit"]
    if audit is not None:
        only(audit, "audit", ("globs", "hours"))
        globs = audit.get("globs")
        if isinstance(globs, str):
            globs = [globs]
        if not isinstance(globs, list) or not globs or not all(isinstance(g, str) and g for g in globs):
            raise ValueError("audit.globs: a list of globs")
        audit["globs"] = [absolute(g) for g in globs]
        audit.setdefault("hours", 1)
        if not isinstance(audit["hours"], (int, float)) or isinstance(audit["hours"], bool) or audit["hours"] <= 0:
            raise ValueError("audit.hours: more than 0")
    loops = conf["loops"]
    if loops is not None:  # 3.0.0 B10
        only(loops, "loops", ("path",))
        loops["path"] = absolute(text(loops.get("path"), "loops.path"))
    for proc in conf["processes"]:
        if not isinstance(proc, dict):
            raise ValueError("processes: a list of {label, match}")
        only(proc, "processes", ("label", "match"))
        text(proc.get("label"), "processes.label")
        regex(proc.get("match"), "processes.match")


def load_config(path):
    data = json.loads(pathlib.Path(path).read_text(encoding="utf-8-sig"))
    if not isinstance(data, dict) or data.get("schema_version") != 1:
        raise ValueError("schema_version must be 1")
    if pathlib.Path(path).name == "director_work.json":  # 6.0.0 (KI-371): the project's own settings file, its `status` block
        if not isinstance(data.get("status"), dict):
            raise ValueError("director_work.json has no `status` block: copy the keys of templates/status_director.json (without schema_version) into it")
        data = data["status"]
    unknown = sorted(set(data) - set(KEYS) - {"schema_version"})
    if unknown:
        raise ValueError(f"unknown key(s): {', '.join(unknown)}")
    return {k: v for k, v in data.items() if k != "schema_version"}


def settings(a):
    """The merged settings with absolute paths, or raises ValueError."""
    base = pathlib.Path.cwd()
    conf = dict(DEFAULTS)
    if a.config:
        conf.update(load_config(a.config))
        base = pathlib.Path(a.config).resolve().parent
    flags = {"name": a.name, "logs": a.log, "log_lines": a.log_lines, "hash_files": a.hash_file, "checksum": a.checksum,
             "outputs": a.outputs, "output_count": a.output_count, "disk": a.disk, "disk_min_gib": a.disk_min_gib,
             "git": a.git, "max_lines": a.max_lines, "width": a.width}
    for key, value in flags.items():
        if value is not None and value != []:
            conf[key] = value
            if key in PATH_KEYS or key == "git":  # a flag's relative path is the current folder's
                conf[key] = [str((pathlib.Path.cwd() / p).resolve()) for p in value] if isinstance(value, list) \
                    else str((pathlib.Path.cwd() / value).resolve())
    for key, kind in KEYS.items():
        value = conf[key]
        if value is None:
            continue
        if not isinstance(value, kind) or isinstance(value, bool):
            raise ValueError(f"{key}: wrong type")
        if kind is list and key != "processes" and not all(isinstance(x, str) and x for x in value):
            raise ValueError(f"{key}: a list of paths")
    for key in PATH_KEYS:
        conf[key] = [str((base / p).resolve()) for p in conf[key]]
    if conf["git"]:
        conf["git"] = str((base / conf["git"]).resolve())
    if conf["disk"]:  # 5.0.0 (KI-093, review 300 P2-8): a path on the drive to measure, never a placeholder
        if re.search(r"<[^<>]+>", conf["disk"]):
            raise ValueError(f"disk: {conf['disk']!r} is a placeholder; give a folder on the drive to measure "
                             "(\".\" = the drive this config is on)")
        conf["disk"] = str((base / conf["disk"]).resolve())
    director_settings(conf, base)
    if conf["disk_min_gib"] is not None and not conf["disk"]:
        raise ValueError("disk_min_gib needs disk")
    for key in ("log_lines", "output_count"):
        if conf[key] < 0:
            raise ValueError(f"{key}: 0 or more")
    if conf["max_lines"] < 5 or conf["width"] < 40:
        raise ValueError("max_lines is 5 or more and width 40 or more")
    if not any(conf[k] for k in PATH_KEYS + ("disk", "git") + DIRECTOR_KEYS):
        raise ValueError("nothing to report: give at least one log, hash file, checksum, output folder, disk, git or "
                         "Director section")
    return conf


def main(argv=None):
    sys.stdout.reconfigure(encoding="utf-8")  # before parse_args: --help prints CJK too
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--out", required=True, help="the status.py to write")
    ap.add_argument("--force", action="store_true", help="replace an existing --out file")
    ap.add_argument("--config", metavar="FILE")
    ap.add_argument("--name")
    ap.add_argument("--log", action="append", default=[], metavar="FILE")
    ap.add_argument("--log-lines", type=int)
    ap.add_argument("--hash-file", action="append", default=[], metavar="FILE")
    ap.add_argument("--checksum", action="append", default=[], metavar="FILE")
    ap.add_argument("--outputs", action="append", default=[], metavar="DIR")
    ap.add_argument("--output-count", type=int)
    ap.add_argument("--disk", metavar="PATH", help="a path on the drive to measure, e.g. . (5.0.0: not a <placeholder>)")
    ap.add_argument("--disk-min-gib", type=float)
    ap.add_argument("--git", metavar="DIR")
    ap.add_argument("--max-lines", type=int)
    ap.add_argument("--width", type=int)
    a = ap.parse_args(argv)
    try:
        conf = settings(a)
    except (OSError, ValueError) as e:
        print(f"FAIL config: {e}")
        return 2
    try:
        code = director_code()
    except (OSError, ValueError) as e:
        print(f"FAIL tools: {e}")
        return 2
    out = pathlib.Path(a.out)
    if out.exists() and not a.force:
        print(f"FAIL {out} exists; pass --force to replace it")
        return 2
    if conf["po_page"]:  # 5.0.0 C3W: status.py runs this install's rule_hints.py po-pending (shown, never a failure)
        conf["rule_hints"] = str(pathlib.Path(__file__).resolve().with_name("rule_hints.py"))
    dw_common().write_text_atomic(out, TEMPLATE.format(name=conf["name"], config=json.dumps(conf, ensure_ascii=False),
                                                       director_code=code), exclusive=not a.force)
    sections = sum(1 for k in DIRECTOR_KEYS if conf[k])
    print(f"WROTE {out} ({sum(len(conf[k]) for k in PATH_KEYS)} paths, {sections} Director sections, "
          f"max_lines {conf['max_lines']}); "
          f"run: {'python' if os.name == 'nt' else 'python3'} {out}")  # 4.0.0 B8g: no `python` on Ubuntu
    return 0


if __name__ == "__main__":
    sys.exit(main())

"""Record times later than now (5.0.0 KI-179 + WO-60 P-20; lessons 16, 93, 120: times are read from the clock).

  python -I -X utf8 tools/check_future_time.py scan FILE ... [--now ISO] [--tz +08:00] [--slack-min 10]

One line per record time later than now (plus the slack), `~ WARN FUTURE_TIMESTAMP <file>:<line> <time> is later than
now <now>`, then the last line `FUTURE_TIME: OK|WARN files=n stamps=n future=n`. Exit 1 when the time in a record field
(UPDATED: / 更新時間 / ts / timestamp / RAN / 寫於 / 記錄於) is later than now (gate_check --resume fails on it, P-20), else 0:
6.0.0 (KI-383), whether any other line is a record or a plan is read from its words, so it only warns. 2 when no file can
be read. A record field has one legal exit, （未來） / (future) on its line; plan words do not excuse it.
A missing file is skipped with `~ SKIP <file>: not found`.

What counts as a record time (only these, so a plan or a deadline is never reported):
  - a time at the start of a line, after list / table / quote / heading marks (`- 2026-12-12 15:20 done`,
    `| 2026-12-12 15:20 | ... |`, `## 2026-12-12`);
  - a time right after a record key: UPDATED / 更新 / 時間 / TIME / DATE / 日期 / ts / timestamp / RAN / 寫於 / 記錄於
    followed by `:` `=` or `：` (JSON `"ts": "..."` too).
A line with a plan word (預計 預定 截止 到期 期限 之前 以前 排程 喚醒 下次 計畫 until due deadline ETA wake schedule
resets next) or the mark （未來） / (future) is a plan, not a record (the legal exit for a deliberate future time).
Code blocks are skipped. A time without an offset is local time (--tz, default this machine's); a date without a time
is late only when the date is after today. The slack (default 10 minutes) covers a clock a little off.

Library: future_stamps(text, now, tz=None, slack_min=10, fields=False) -> [(line, stamp, datetime)]; fields: record fields only;
         scan(paths, now=None, tz=None, slack_min=10) -> (lines, future_count)
Only reads; changes nothing.
"""
import argparse
import datetime
import pathlib
import re
import sys

STAMP = re.compile(r"(?<![\d-])(\d{4})-(\d{2})-(\d{2})(?:[ T](\d{1,2}):(\d{2})(?::(\d{2}))?(?:\.\d+)?)?"
                   r"(?:\s*(Z|[+-]\d{2}:?\d{2})(?![\d]))?")
LEAD = re.compile(r"^[\s>#*|+-]*(?:\[[ xX]\]\s*)?")
KEY = re.compile(r"(?:\bUPDATED|更新(?:時間)?|時間|\bTIME|\bDATE|日期|\"?\bts\"?|\"?\btimestamp\"?|\bRAN|寫於|記錄於)"
                 r"\s*[:=：]\s*\"?\s*$", re.I)
PLAN = re.compile(r"預計|預定|截止|到期|期限|之前|以前|排程|喚醒|下次|計畫|（未來）|\(future\)|\buntil\b|\bdue\b|"
                  r"\bdeadline\b|\bETA\b|\bwake|\bschedul|\bresets?\b|\bresetsAt\b|\bnext\b", re.I)
# 6.0.0 (KI-383): the fields whose value is the time something was written; MEANT is their legal exit. PLAN above only
# decides what a reminder leaves out, and gets no more words.
FIELD = re.compile(r"(?:(?<![\w-])(?:UPDATED|ts|timestamp|RAN)|更新時間|寫於|記錄於)\"?\s*[:=：]\s*\"?\s*$", re.I)
MEANT = re.compile(r"（未來）|\(future\)", re.I)
FENCE = re.compile(r"^\s{0,3}(```|~~~)")
BLOCK_RULES = []  # reports only; nothing here blocks


def _tz(text):
    if not text:
        return datetime.datetime.now().astimezone().tzinfo
    if text.upper() == "Z":
        return datetime.timezone.utc
    m = re.fullmatch(r"([+-])(\d{2}):?(\d{2})", text.strip())
    if not m:
        raise ValueError(f"not an offset: {text}")
    sign = 1 if m.group(1) == "+" else -1
    return datetime.timezone(sign * datetime.timedelta(hours=int(m.group(2)), minutes=int(m.group(3))))


def _when(m, tz):
    """(datetime or None, date_only)"""
    y, mo, d, h, mi, s, off = m.groups()
    try:
        if h is None:
            return datetime.date(int(y), int(mo), int(d)), True
        zone = _tz(off) if off else tz
        return datetime.datetime(int(y), int(mo), int(d), int(h), int(mi), int(s or 0), tzinfo=zone), False
    except ValueError:
        return None, False


def _record(line, m):
    """Is the stamp at M a record time of LINE (line start or after a record key)?"""
    before = line[:m.start()]
    return LEAD.fullmatch(before) is not None or KEY.search(before) is not None


def future_stamps(text, now, tz=None, slack_min=10, fields=False):
    """[(line number, stamp text, datetime or date)] of the record times in TEXT later than NOW (aware) + slack."""
    tz = tz or datetime.datetime.now().astimezone().tzinfo
    limit = now + datetime.timedelta(minutes=slack_min)
    today = now.astimezone(tz).date()
    found, fenced = [], False
    for n, line in enumerate(text.splitlines(), 1):
        if FENCE.match(line):
            fenced = not fenced
            continue
        if fenced or (MEANT if fields else PLAN).search(line):
            continue
        for m in STAMP.finditer(line):
            if not (FIELD.search(line[:m.start()]) if fields else _record(line, m)):
                continue
            when, date_only = _when(m, tz)
            if when is None:
                continue
            if (date_only and when > today) or (not date_only and when > limit):
                found.append((n, m.group(0).strip(), when))
    return found


def stale_header(text, now, tz=None, slack_min=60):
    """6.0.0 (KI-357): (the UPDATED stamp, the newest record stamp under it) when the header of a RESUME_STATE is more than
    SLACK_MIN older than a record time below it, else None: the header is what a resume reads first. Plans, code and
    times later than NOW are not counted; an UPDATED without a time of day counts as the end of that day."""
    tz = tz or datetime.datetime.now().astimezone().tzinfo
    top, newest, fenced = None, None, False
    for line in text.splitlines():
        fenced = not fenced if FENCE.match(line) else fenced
        if fenced or FENCE.match(line) or PLAN.search(line):
            continue
        header = re.match(r"\s*UPDATED\s*[:：]", line)
        for m in STAMP.finditer(line):
            when, date_only = _when(m, tz) if header or _record(line, m) else (None, False)
            if when is None:
                continue
            if date_only:
                when = datetime.datetime.combine(when, datetime.time(23, 59) if header else datetime.time(0, 0), tz)
            if header:
                top = top or (when, m.group(0).strip())
            elif when <= now and (newest is None or when > newest[0]):
                newest = (when, m.group(0).strip())
    if top and newest and newest[0] - top[0] > datetime.timedelta(minutes=slack_min):
        return top[1], newest[1]
    return None


def count_stamps(text):
    return sum(1 for line in text.splitlines() for m in STAMP.finditer(line) if _record(line, m))


def scan(paths, now=None, tz=None, slack_min=10):
    """(output lines without the last one, number of future times, files read)."""
    now = now or datetime.datetime.now(datetime.timezone.utc)
    lines, future, read, stamps = [], 0, 0, 0
    for path in map(pathlib.Path, paths):
        try:
            text = path.read_text(encoding="utf-8", errors="replace")
        except OSError:
            lines.append(f"~ SKIP {path.as_posix()}: not found")
            continue
        read += 1
        stamps += count_stamps(text)
        for n, stamp, _ in future_stamps(text, now, tz, slack_min):
            future += 1
            lines.append(f"~ WARN FUTURE_TIMESTAMP {path.as_posix()}:{n} {stamp} is later than now "
                         f"{now.astimezone(tz).isoformat(timespec='minutes')}")
    return lines, future, read, stamps


def main(argv=None):
    sys.stdout.reconfigure(encoding="utf-8", errors="backslashreplace")
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    sub = ap.add_subparsers(dest="cmd", required=True)
    p = sub.add_parser("scan", help="list record times later than now")
    p.add_argument("files", nargs="+")
    p.add_argument("--now", help="ISO time with offset (default: the clock)")
    p.add_argument("--tz", help="offset for times written without one, e.g. +08:00 (default: this machine's)")
    p.add_argument("--slack-min", type=float, default=10.0)
    a = ap.parse_args(argv)
    try:
        tz = _tz(a.tz)
        now = datetime.datetime.fromisoformat(a.now) if a.now else datetime.datetime.now(datetime.timezone.utc)
        if now.tzinfo is None:
            now = now.replace(tzinfo=tz)
    except ValueError as error:
        print(f"NOT_RUN {error}")
        return 2
    lines, future, read, stamps = scan(a.files, now, tz, a.slack_min)
    for line in lines:
        print(line)
    if not read:
        print(f"FUTURE_TIME: NOT_RUN files=0 (none of {len(a.files)} could be read)")
        return 2
    fields = 0
    for path in map(pathlib.Path, a.files):
        if path.is_file():
            fields += len(future_stamps(path.read_text(encoding="utf-8", errors="replace"), now, tz, a.slack_min, fields=True))
    print(f"FUTURE_TIME: {'WARN' if future or fields else 'OK'} files={read} stamps={stamps} future={future} fields={fields}")
    return 1 if fields else 0


if __name__ == "__main__":
    sys.exit(main())

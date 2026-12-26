"""Record times later than now (5.0.0 KI-179 + WO-60 P-20; lessons 16, 93, 120: times are read from the clock).

  python -I -X utf8 tools/check_future_time.py scan FILE ... [--now ISO] [--tz +08:00] [--slack-min 10]

One line per record time later than now (plus the slack), `~ WARN FUTURE_TIMESTAMP <file>:<line> <time> is later than
now <now>`, then the last line `FUTURE_TIME: OK|WARN files=n stamps=n future=n fields=n`. Exit 0 when none, 1 when any (the
caller decides: doctor only shows it; gate_check --resume fails on it, FUTURE_TIMESTAMP, P-20), 2 when no file can be read.
A missing file is skipped with `~ SKIP <file>: not found`.

What is a record time is seen from where it stands:
  - at the start of a line, after list / table / quote / heading marks (`- 2026-12-12 15:20 done`, `| 2026-12-12 15:20 | ... |`, `## 2026-12-12`);
  - right after a record key: UPDATED / 更新 / 時間 / TIME / DATE / 日期 / ts / timestamp / RAN / 寫於 / 記錄於, with `:` `=` or `：` (JSON `"ts": "..."` too).
The mark （未來） / (future) on its line excuses it, in any language. A line that says it is a plan (PLAN: 預計 截止 until due ...) passes as before,
but never the time in a record field (6.0.0, KI-383: UPDATED: / 更新時間 / ts / timestamp / RAN / 寫於 / 記錄於) or first in a row of a log,
`<time> | <what happened>` (6.1.0, KI-515): what was done has a time that is over, whatever words follow.
Code blocks are skipped. A time without an offset is local time (--tz, default this machine's); a date without a time
is late only when the date is after today. The slack (default 10 minutes) covers a clock a little off.

Library: future_stamps(text, now, tz=None, slack_min=10, fields=False) -> [(line, stamp, datetime)]; fields: record fields and log rows only;
         unsourced(text, now, said="") -> [(line, date)]: 6.0.0 (KI-400) the dates still to come, in what the user reads, with nothing
         beside them that says where they come from. A source is `（來源：...）` or `source:`, a numbered record (DD-12, PO-3), a link,
         a quotation that holds the date, a field a tool reads (CHECK_BY:, WAKE_AT: ...), a quota reset, or the same day in SAID, what
         the user wrote. Dates in words (tomorrow, next week) are not seen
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
# 6.0.0 (KI-383): the fields whose value is the time something was written; MEANT is their legal exit.
FIELD = re.compile(r"(?:(?<![\w-])(?:UPDATED|ts|timestamp|RAN)|更新時間|寫於|記錄於)\"?\s*[:=：]\s*\"?\s*$", re.I)
PLAN = re.compile(r"預計|預定|截止|到期|期限|之前|以前|排程|喚醒|下次|計畫|（未來）|\(future\)|\buntil\b|\bdue\b|"
                  r"\bdeadline\b|\bETA\b|\bwake|\bschedul|\bresets?\b|\bresetsAt\b|\bnext\b", re.I)
LOG_ROW = re.compile(r"\s*(?:[-*]\s+)?")  # and ` |` right after the time: DIRECTOR_LOG's own form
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


def _field(line, m):
    """Is the stamp at M the time something was written: in a record field, or first in a row of a log?"""
    return FIELD.search(line[:m.start()]) is not None or LOG_ROW.fullmatch(line[:m.start()]) is not None and re.match(r"\s*\|", line[m.end():]) is not None


def _record(line, m):
    """Does the stamp at M stand where a record has its time (line start or after a record key)?"""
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
            if not (_field(line, m) if fields else _record(line, m)):
                continue
            when, date_only = _when(m, tz)
            if when is None:
                continue
            if (date_only and when > today) or (not date_only and when > limit):
                found.append((n, m.group(0).strip(), when))
    return found


DAY = re.compile(r"(?<![\d-])(\d{4})-(\d{2})-(\d{2})(?![\d-])|(?<!\d)(\d{1,2})\s*月\s*(\d{1,2})\s*[日號]")
SAID_DAY = re.compile(DAY.pattern + r"|(?<![\d/.])(\d{1,2})[/／-](\d{1,2})(?![\d/.])")
DATED = re.compile(r"\d{4}-")
SOURCE = re.compile(r"(?:來源|出處|source)\s*[:：]\s*[^\s）)]|(?<![A-Za-z0-9])[A-Z]{2,}-\d+|https?://|重置|\bresets?\b", re.I)
READ_FIELD = re.compile(r"\b[A-Z][A-Z_]*_(?:AT|BY|UNTIL)\s*[:=：]\s*$|\b(?:EXPIRES|SINCE|UPDATED)\s*[:=：]\s*$")
NO_SOURCE = "日期沒有來源；真的截止日、額度重置或使用者說的，同一行加（來源：…）；自己估的就拿掉，改寫正在做、卡在什麼或完成"


def days_in(pattern, text, today):
    """[(place, what is written, date)]; a day with no year is the next one that is not half a year back."""
    for m in pattern.finditer(text):
        year, month, day = (m[1], m[2], m[3]) if m[1] else (None, *([g for g in m.groups()[3:] if g] + ["", ""])[:2])
        try:
            when = datetime.date(int(year or today.year), int(month), int(day))
        except ValueError:
            continue
        if not year and (today - when).days > 183:
            when = when.replace(year=today.year + 1) if (month, day) != ("2", "29") else when
        yield m.start(), m[0], when


def unsourced(text, now, said=""):
    today, fenced, out = now.date(), False, []
    given = {(d.month, d.day, d.year if DATED.match(words) else None) for _, words, d in days_in(SAID_DAY, said or "", today)}
    for n, line in enumerate(text.splitlines(), 1):
        if FENCE.match(line):
            fenced = not fenced
            continue
        if fenced or SOURCE.search(line):
            continue
        quoted = [m.span() for m in re.finditer(r"「[^」]*」|\"[^\"]*\"|`[^`]*`", line)]
        for at, words, when in days_in(DAY, line, today):
            if when > today and not {(when.month, when.day, year) for year in (None, when.year)} & given and not any(a <= at < b for a, b in quoted) and not READ_FIELD.search(line[:at]):
                out.append((n, words))
    return out


def stale_header(text, now, tz=None, slack_min=60):
    """6.0.0 (KI-357): (the UPDATED stamp, the newest record stamp under it) when the header of a RESUME_STATE is more than
    SLACK_MIN older than a record time below it, else None: the header is what a resume reads first. Marked plans, code and
    times later than NOW are not counted; an UPDATED without a time of day counts as the end of that day."""
    tz = tz or datetime.datetime.now().astimezone().tzinfo
    top, newest, fenced = None, None, False
    for line in text.splitlines():
        fenced = not fenced if FENCE.match(line) else fenced
        if fenced or FENCE.match(line) or MEANT.search(line):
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
    """(output lines without the last one, times later than now, files read, times looked at, those of them in a field or a log row)."""
    now = now or datetime.datetime.now(datetime.timezone.utc)
    lines, future, read, stamps, fields = [], 0, 0, 0, 0
    for path in map(pathlib.Path, paths):
        try:
            text = path.read_text(encoding="utf-8", errors="replace")
        except OSError:
            lines.append(f"~ SKIP {path.as_posix()}: not found")
            continue
        read += 1
        stamps += count_stamps(text)
        at = now.astimezone(tz).isoformat(timespec="minutes")
        said = future_stamps(text, now, tz, slack_min)
        found = future_stamps(text, now, tz, slack_min, fields=True)
        future, fields = future + len(said), fields + len(found)
        written = {row[:2] for row in found}
        for n, stamp in sorted(written | {row[:2] for row in said}):
            how = "這一格是寫下的時間：照時鐘改；真的是以後的，同一行加（未來）" if (n, stamp) in written else \
                "是約定的日子就在同一行寫「預計」或「截止」，別的語言加（未來）；是記錄時間就照時鐘改"
            lines.append(f"~ WARN FUTURE_TIMESTAMP {path.as_posix()}:{n} {stamp} is later than now {at}（{how}）")
    return lines, future, read, stamps, fields


def nothing_checked(name, why, folder=None):
    """6.0.0 (KI-411): the last line and exit code 3 when nothing was looked at (_runtime.py): never a pass."""
    import importlib.util  # noqa: PLC0415
    spec = importlib.util.spec_from_file_location("dw_runtime", pathlib.Path(__file__).with_name("_runtime.py"))
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module.nothing_checked(name, why, folder)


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
    lines, future, read, stamps, fields = scan(a.files, now, tz, a.slack_min)
    for line in lines:
        print(line)
    if not read:
        print(f"FUTURE_TIME: NOT_RUN files=0 (none of {len(a.files)} could be read)")
        return 2
    if not (stamps or future or fields):
        return nothing_checked("FUTURE_TIME", f"files={read} stamps=0: no record time in what was read", pathlib.Path(a.files[0]).resolve().parent)
    print(f"FUTURE_TIME: {'WARN' if future or fields else 'OK'} files={read} stamps={stamps} future={future} fields={fields}")
    return 1 if future or fields else 0


if __name__ == "__main__":
    sys.exit(main())

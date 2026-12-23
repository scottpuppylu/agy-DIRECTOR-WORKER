"""When to wake after a quota limit (4.0.0 R-13): from the real reset time, never a guess presented as real.

  python -I -X utf8 tools/reset_time.py [--official V] [--message TEXT] [--estimate V] [--now ISO] [--json]
                                           [--margin 180s|3m] [--config director_work.json]

Sources, in this order (the first that gives a time still in the future wins):
  --official   the reset time the platform itself reports (a field such as resets_at): Unix seconds (milliseconds are
               recognised), or an ISO 8601 time; a time without a zone is read as this computer's local time
  --message    the text of the quota message; the first ISO-like time in it (2026-12-04 15:00, 2026-12-04T15:00:00Z,
               ...) or a 10-digit Unix time
  --estimate   a value a usage tool computed (for example ccusage): used, but marked 推算 (estimate) on every line
None of them gives a future time: RESET_AT: UNKNOWN, and the waker polls every 30 minutes instead (POLL_SECONDS).
A reset time already in the past is never reused (it is the previous window): that source is skipped.

Output, one line:
  RESET_AT: <ISO UTC> source=official|message wake_at=<ISO UTC> local=<ISO with offset>   (wake: reset + 3 minutes)
  RESET_AT: <ISO UTC> (推算) source=estimate wake_at=<ISO UTC> local=<ISO with offset>
  RESET_AT: UNKNOWN poll_every=1800s
5.1.0 (KI-291): local= is the same reset moment in this computer's time, so 10:00Z is not read as 10:00 local.
5.1.0 (KI-323): the margin after the reset is --margin, else runtime.stop_gate.wake_margin_min (minutes, 2-60) of the
project's director_work.json (--config, else the one found from this folder), else 3 minutes. A shorter one is the project's own
rule (6.0.0): "project_rules": [{"rule": "wake_margin", "use": "1", "source": "CLAUDE.md:12"}], where the user said so; it wins.
--json prints the plan as JSON instead. Always exit 0: an unreadable value is the same as no value.
Read the value again on every wake and set one one-shot timer; never carry the last value forward.

Other tools import it: wake_plan(official=None, message=None, estimate=None, now=None, margin=WAKE_MARGIN) returns
{"reset_at", "source", "estimated", "wake_at", "poll_seconds", "line"}; 5.0.0 (KI-046) reported_windows(data, fields)
returns ([windows the platform reports], [windows it does not]) for one usage record, so a plan without a 5-hour
window is not asked for a 5-hour wake. Standard library only.
"""
import argparse
import datetime
import importlib.util
import json
import os
import pathlib
import re
import sys

POLL_SECONDS = 1800  # RESET_AT: UNKNOWN -> poll every 30 minutes (docs/06b)
WAKE_MARGIN = 180  # seconds after the reset: the plan says 2-3 minutes
MARGIN_MAX = 60  # minutes; runtime.stop_gate.wake_margin_min (5.1.0, KI-323)
UTC = datetime.timezone.utc
ISO_IN_TEXT = re.compile(r"\d{4}-\d{2}-\d{2}[T ]\d{1,2}:\d{2}(?::\d{2}(?:\.\d+)?)?(?:\s?(?:Z|[+-]\d{2}:?\d{2}))?")
UNIX_IN_TEXT = re.compile(r"(?<!\d)\d{10}(?:\d{3})?(?!\d)")


def parse_reset(value):
    """An aware UTC datetime from Unix seconds / milliseconds or an ISO 8601 string; None when it cannot be read."""
    if value is None or isinstance(value, bool):
        return None
    if isinstance(value, (int, float)) or (isinstance(value, str) and re.fullmatch(r"\s*\d+(\.\d+)?\s*", value)):
        number = float(value)
        if number > 1e12:  # milliseconds
            number /= 1000
        try:
            return datetime.datetime.fromtimestamp(number, UTC)
        except (OverflowError, OSError, ValueError):
            return None
    if not isinstance(value, str):
        return None
    text = value.strip().replace(" Z", "Z")
    if text.endswith("Z"):
        text = text[:-1] + "+00:00"
    text = re.sub(r"([+-]\d{2})(\d{2})$", r"\1:\2", text)  # +0800 -> +08:00 (Python 3.9 needs the colon)
    text = re.sub(r"\s([+-]\d{2}:\d{2})$", r"\1", text)
    if re.match(r"\d{4}-\d{2}-\d{2} ", text):
        text = text.replace(" ", "T", 1)
    text = re.sub(r"T(\d):", r"T0\1:", text)
    try:
        moment = datetime.datetime.fromisoformat(text)
    except ValueError:
        return None
    if moment.tzinfo is None:
        moment = moment.astimezone()  # no zone: this computer's local time
    return moment.astimezone(UTC)


def from_message(text):
    """The first readable time in a quota message, or None."""
    for match in ISO_IN_TEXT.finditer(text or ""):
        found = parse_reset(match.group(0))
        if found:
            return found
    match = UNIX_IN_TEXT.search(text or "")
    return parse_reset(match.group(0)) if match else None


def iso(moment):
    return moment.astimezone(UTC).strftime("%Y-%m-%dT%H:%M:%SZ")


def local_iso(moment):
    """5.1.0 (KI-291): the moment in this computer's time, with its offset (2026-12-08T17:00+08:00)."""
    return moment.astimezone().isoformat(timespec="minutes")


# 5.0.0 (KI-046): the quota windows a usage record can hold, with the runtime.usage.fields keys that read them
WINDOWS = (("5h", "five_hour_pct", "five_hour_reset"), ("week", "week_pct", "week_reset"))


def _field(data, dotted):
    for part in str(dotted or "").split("."):
        if not isinstance(data, dict) or part not in data:
            return None
        data = data[part]
    return data


def reported_windows(data, fields):
    """5.0.0 (KI-046): ([windows the platform reports], [windows it does not]) in one usage record (the JSON the
    platform gives, read by usage_line). A window is reported when its used-percentage or its reset field
    (runtime.usage.fields, dotted paths) holds a value; a plan without a 5-hour window reports only week, and the
    platform may drop a window whose reset has passed. Only the reported windows get a wake time."""
    reported, absent = [], []
    for window, pct_key, reset_key in WINDOWS:
        found = any(_field(data, fields.get(key)) is not None for key in (pct_key, reset_key) if fields.get(key))
        (reported if found else absent).append(window)
    return reported, absent


def wake_plan(official=None, message=None, estimate=None, now=None, margin=WAKE_MARGIN):
    """4.0.0 R-13: when to wake. The first source that gives a future reset time wins (official, then the message,
    then an estimate marked 推算); none: RESET_AT UNKNOWN and poll every POLL_SECONDS."""
    now = parse_reset(now) if isinstance(now, (str, int, float)) else now
    now = (now or datetime.datetime.now(UTC)).astimezone(UTC)
    for source, moment in (("official", parse_reset(official)), ("message", from_message(message)),
                           ("estimate", parse_reset(estimate))):
        if moment is None or moment <= now:
            continue
        estimated = source == "estimate"
        wake = moment + datetime.timedelta(seconds=margin)
        line = (f"RESET_AT: {iso(moment)}" + (" (推算)" if estimated else "") + f" source={source} wake_at={iso(wake)}"
                f" local={local_iso(moment)}")
        return {"reset_at": iso(moment), "source": source, "estimated": estimated, "wake_at": iso(wake),
                "poll_seconds": None, "line": line}
    return {"reset_at": "UNKNOWN", "source": None, "estimated": False, "wake_at": None, "poll_seconds": POLL_SECONDS,
            "line": f"RESET_AT: UNKNOWN poll_every={POLL_SECONDS}s"}


def margin_seconds(text, unit=1):
    """6.0.0 (KI-371): seconds of a --margin: `90s`, `2m`; a number alone counts in UNIT (seconds here, minutes in stop_gate.py wake, as
    before)."""
    found = re.fullmatch(r"(-?\d+)\s*(s|sec|m|min)?", str(text).strip().lower())
    if not found:
        raise argparse.ArgumentTypeError(f"{text!r}: write 180s or 3m")
    return int(found.group(1)) * (unit if not found.group(2) else 1 if found.group(2)[0] == "s" else 60)


def config_margin(settings, own=None):
    """5.1.0 (KI-323): (minutes or None, problem or None) of runtime.stop_gate.wake_margin_min in loaded settings. OWN (6.0.0): the project's
    rule wake_margin (_runtime.project_rule); it comes first, and only it can go below 2 minutes."""
    if own:
        said = re.fullmatch(r"(\d{1,3})\s*(?:m|min|分|分鐘)?", own["use"].strip().lower())
        if said and 1 <= int(said.group(1)) <= MARGIN_MAX:
            return int(said.group(1)), None
        return None, f"project_rules wake_margin {own['use']!r} is not a whole number of minutes from 1 to {MARGIN_MAX}"
    value = ((settings or {}).get("stop_gate") or {}).get("wake_margin_min")
    if value is None:
        return None, None
    if isinstance(value, bool) or not isinstance(value, int) or not 2 <= value <= MARGIN_MAX:
        return None, f"runtime.stop_gate.wake_margin_min {value!r} is not a whole number of minutes from 2 to {MARGIN_MAX}"
    return value, None


def project_margin(config=None):
    """(seconds, note or None) for the command line: the project's margin, else WAKE_MARGIN. A config that cannot be
    read is a note on stderr, never a failure (this tool always answers)."""
    try:
        spec = importlib.util.spec_from_file_location("dw_reset_runtime", pathlib.Path(__file__).with_name("_runtime.py"))
        rt = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(rt)
        path = rt.config_for(os.getcwd(), config)
        minutes, problem = config_margin(rt.load_runtime(path)[0], rt.project_rule("wake_margin", os.getcwd(), path))
    except (OSError, ValueError) as error:
        minutes, problem = None, str(error)
    return (WAKE_MARGIN if minutes is None else minutes * 60), problem


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--official", help="the reset time the platform reports (Unix seconds / ms or ISO 8601)")
    ap.add_argument("--message", help="the text of the quota message")
    ap.add_argument("--estimate", help="a computed value (e.g. from a usage tool); marked 推算")
    ap.add_argument("--now", help="the time to compare with (ISO 8601; default: now)")
    ap.add_argument("--margin", type=margin_seconds, help="how long after the reset to wake: 180s or 3m; a number alone is seconds (default: the project's "
                    "runtime.stop_gate.wake_margin_min, else 180)")
    ap.add_argument("--config", help="director_work.json (default: the project's own, found from this folder)")
    ap.add_argument("--json", action="store_true", help="print the plan as JSON")
    sys.stdout.reconfigure(encoding="utf-8")  # before parse_args: --help has non-ASCII text
    a = ap.parse_args(argv)
    margin, note = (a.margin, None) if a.margin is not None else project_margin(a.config)
    if note:
        print(f"~ WARN WAKE_MARGIN {note}; {WAKE_MARGIN} s used", file=sys.stderr)
    plan = wake_plan(a.official, a.message, a.estimate, a.now, margin)
    print(json.dumps(plan, ensure_ascii=False) if a.json else plan["line"])
    return 0


if __name__ == "__main__":
    sys.exit(main())

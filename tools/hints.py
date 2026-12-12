"""One-line reminders that never block (5.0.0 S10, DISPATCH_BATCH3 3.3).

  hint(rule_id, text, *, round_key=None, state_dir=None, audit=None) -> str | None

returns `HINT <rule_id>: <text>`: the first line of TEXT only, the whole line at most 200 characters (a longer one is
cut and ends in "…"). hint() prints nothing; the caller sends the line (`_runtime.hook_remind`, or print).

round_key names this round (the hook gives it, for example f"{session_id}:{prompt number}"). The same rule_id with
the same round_key a second time gives None, so a reminder shows once a round. Without round_key (a plain command
tool) every call gives the line. The rounds seen are kept in <state_dir>/hints_seen.json as {round_key: [rule_id, ...]},
the latest 50 round keys only; state_dir defaults to the runtime setting stop_gate.state_dir (.dw_state) under the
current folder. When that file cannot be read or written the line is still returned (one reminder too many is better
than one lost) and no exception leaves hint().

audit: an audit_log.py log. When given, a shown hint adds one line kind=hint (rule, reason = the text masked and at
most 500 characters, result {"status": "shown"}, session_id = the part of round_key before ":" or null). A log that
cannot be written is left alone: the reminder still goes out.

  python -I -X utf8 hints.py show RULE_ID TEXT [--round-key K] [--state-dir DIR] [--audit LOG]
      prints the line, or nothing when this round already showed it; exit 0 either way.
"""
import argparse
import importlib.util
import json
import os
import pathlib
import sys

TOOLS = pathlib.Path(__file__).resolve().parent
LINE_LIMIT = 200
KEEP_ROUNDS = 50
STATE_NAME = "hints_seen.json"


def _load(name):
    spec = importlib.util.spec_from_file_location(f"dw_hints_{name}", TOOLS / f"{name}.py")
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def line_of(rule_id, text):
    """`HINT <rule_id>: <first line of text>`, at most LINE_LIMIT characters."""
    first = str(text or "").strip().splitlines()[0].strip() if str(text or "").strip() else ""
    line = f"HINT {rule_id}: {first}"
    return line if len(line) <= LINE_LIMIT else line[:LINE_LIMIT - 1] + "…"


def default_state_dir():
    """stop_gate.state_dir of the runtime defaults, under the current folder."""
    try:
        runtime = _load("_runtime")
        settings, base = runtime.load_runtime(None)
        return runtime.at(base, (settings.get("stop_gate") or {}).get("state_dir") or ".dw_state")
    except Exception:  # noqa: BLE001 - a reminder never fails on its own settings
        return pathlib.Path.cwd() / ".dw_state"


def _read_seen(path):
    try:
        data = json.loads(path.read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return {}
    if not isinstance(data, dict):
        return {}
    return {str(k): [str(x) for x in v] for k, v in data.items() if isinstance(v, list)}


def first_in_round(rule_id, round_key, state_dir):
    """True when RULE_ID has not been shown in ROUND_KEY yet (and marks it shown). Any file error -> True."""
    path = pathlib.Path(state_dir) / STATE_NAME
    seen = _read_seen(path)
    ids = seen.pop(round_key, [])
    if rule_id in ids:
        return False
    seen[round_key] = ids + [rule_id]
    while len(seen) > KEEP_ROUNDS:
        seen.pop(next(iter(seen)))
    try:
        path.parent.mkdir(parents=True, exist_ok=True)
        temp = path.with_name(f"{path.name}.{os.getpid()}.tmp")
        temp.write_text(json.dumps(seen, ensure_ascii=False), encoding="utf-8")
        os.replace(temp, path)
    except OSError:
        pass
    return True


def _audit(audit, rule_id, text, round_key):
    try:
        log = _load("audit_log")
        session = round_key.split(":", 1)[0] if isinstance(round_key, str) and ":" in round_key else None
        log.append_event(audit, "hint", rule_id, str(text).strip(), {"status": "shown"}, session or None)
    except Exception:  # noqa: BLE001 - the audit line is extra; the reminder still goes out
        pass


def hint(rule_id, text, *, round_key=None, state_dir=None, audit=None):
    line = line_of(rule_id, text)
    if round_key is not None:
        try:
            first = first_in_round(str(rule_id), str(round_key), state_dir or default_state_dir())
        except Exception:  # noqa: BLE001 - when in doubt, remind
            first = True
        if not first:
            return None
    if audit:
        _audit(audit, rule_id, text, round_key)
    return line


def main(argv=None):
    sys.stdout.reconfigure(encoding="utf-8")
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    sub = ap.add_subparsers(dest="cmd", required=True)
    p = sub.add_parser("show", help="print the hint line (nothing when this round already showed it)")
    p.add_argument("rule_id")
    p.add_argument("text")
    p.add_argument("--round-key")
    p.add_argument("--state-dir")
    p.add_argument("--audit")
    a = ap.parse_args(argv)
    line = hint(a.rule_id, a.text, round_key=a.round_key, state_dir=a.state_dir, audit=a.audit)
    if line:
        print(line)
    return 0


if __name__ == "__main__":
    sys.exit(main())

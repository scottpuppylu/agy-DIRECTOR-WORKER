"""One-line reminders that never block (5.0.0 S10, DISPATCH_BATCH3 3.3).

  hint(rule_id, text, *, round_key=None, state_dir=None, audit=None) -> str | None

ask(why, words, question, then, skip) makes such a text when somebody has to judge what WORDS mean (6.0.0, KI-486); see there.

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
import re
import sys

TOOLS = pathlib.Path(__file__).resolve().parent
LINE_LIMIT = 200
ASK_LIMIT = 420  # a line made by ask(): the words it is about are of no use when they are cut off
QUOTE = 160
KEEP_ROUNDS = 50
STATE_NAME = "hints_seen.json"


def _load(name):
    spec = importlib.util.spec_from_file_location(f"dw_hints_{name}", TOOLS / f"{name}.py")
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def _ready_state_dir(folder):
    """5.0.0 C4B B3: _runtime.ready_state_dir (a .dw_state folder ignores itself); a .gitignore there that already
    holds `*` (or `!*`) needs no _runtime load (hooks run this on every write)."""
    folder = pathlib.Path(folder)
    try:
        lines = {x.strip() for x in (folder / ".gitignore").read_text(encoding="utf-8-sig").splitlines()}
    except (OSError, UnicodeDecodeError):
        lines = set()
    if folder.name == ".dw_state" and not lines & {"*", "!*"}:
        try:
            _load("_runtime").ready_state_dir(folder)
            return
        except Exception:  # noqa: BLE001 - the state write goes on; only the folder is needed
            pass
    folder.mkdir(parents=True, exist_ok=True)


class Ask(str):
    """A reminder made by ask(); it may be longer than another one."""


def quote(text, most=QUOTE):
    """The words themselves on one line, never translated. Too long: the beginning and the end, and how much is left out."""
    text = re.sub(r"\s+", " ", str(text or "")).strip()
    if len(text) <= most:
        return text
    head, tail = text[:most * 2 // 3].rstrip(), text[-(most // 3):].lstrip()
    return f"{head} …（中間略 {len(text) - len(head) - len(tail)} 字）… {tail}"


def ask(why, words, question, then, skip="", user=False):
    """KI-486, the one form of a reminder that needs a judgement: WHY it comes up now (a fact: what just happened), the WORDS it is about with what
    stands around them, one QUESTION, what to do THEN, and how to pass it over in a word when it does not fit (SKIP). No code or list of words
    decides anything here; the reader does, and speaks to the user in the user's own language (USER: the answer is something the user will read)."""
    then += "（用使用者的語言寫）" if user else ""
    said = f"「{quote(words)}」" if str(words or "").strip() else ""
    return Ask(" ".join(f"{why}{said}{'。' if said else '：'}{question}{then}{f'；{skip}' if skip else ''}".split()))


def line_of(rule_id, text):
    """`HINT <rule_id>: <first line of text>`, at most LINE_LIMIT characters (ASK_LIMIT for one made by ask())."""
    first = str(text or "").strip().splitlines()[0].strip() if str(text or "").strip() else ""
    line = f"HINT {rule_id}: {first}"
    most = ASK_LIMIT if isinstance(text, Ask) else LINE_LIMIT
    return line if len(line) <= most else line[:most - 1] + "…"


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
        _ready_state_dir(path.parent)  # 5.0.0 C4B B3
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


def shown(rule_id, round_key, state_dir):
    """5.0.0 C4B B4: True when RULE_ID was already shown in ROUND_KEY (read only: nothing is marked)."""
    return str(rule_id) in _read_seen(pathlib.Path(state_dir) / STATE_NAME).get(str(round_key), [])


def mark_shown(rule_id, text, *, round_key, state_dir=None, audit=None):
    """5.0.0 C4B B4: mark a line that hint(..., mark=False) gave as shown in ROUND_KEY, once it was handed out (and add
    its audit line). True when this call marked it, False when it was marked already."""
    first = first_in_round(str(rule_id), str(round_key), state_dir or default_state_dir())
    if first and audit:
        _audit(audit, rule_id, text, round_key)
    return first


def hint(rule_id, text, *, round_key=None, state_dir=None, audit=None, mark=True):
    """The HINT line, or None when ROUND_KEY already showed RULE_ID. mark=False (5.0.0 C4B B4): only look, mark
    nothing and write no audit line; the caller marks it with mark_shown once the line was really handed out."""
    line = line_of(rule_id, text)
    if round_key is not None and not mark:
        try:
            return None if shown(rule_id, round_key, state_dir or default_state_dir()) else line
        except Exception:  # noqa: BLE001 - when in doubt, remind
            return line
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

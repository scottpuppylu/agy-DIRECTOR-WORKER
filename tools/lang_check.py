#!/usr/bin/env python3
"""Is a text written in the user's language? (4.0.0, P-LANG) A character count: standard library only, no model call.

  lang_check.py [FILE ... | -] [--config director_work.json] [--lang TAG] [--po] [--min-ratio R] [--min-units N]
                [--backend stdlib|lingua]
  lang_check.py --hook prompt|stop [--config director_work.json] [--state FILE]     (hook input JSON on stdin)

The language comes from --lang, else the `language` block of director_work.json (--config):

  "language": {"user": "zh-Hant-TW", "label": "繁體中文（台灣用語）", "check": "po_error", "min_ratio": 0.6,
               "min_units": 20}

check: "po_error" (default: a reply or file for the PO that drifts is an ERROR with --po, everything else a WARN),
"warn" (always a WARN) or "off" (SKIP). No config and no --lang: zh-Hant-TW with the defaults above.

What is not counted: fenced code, inline code, URLs, paths (a word with / or \\), words holding _ . = : or a digit,
ALL-CAPS codes (WARN, WO-012), quote lines (>), and everything between <!-- lang: off --> and <!-- lang: on -->.
Units: a word of a spaced script is 1 unit, two Chinese / Japanese / Korean characters are 1 unit. ratio = units in
the target language / all units. Fewer than min_units units in all: SKIP.

  ~ WARN LANG_DRIFT ratio=0.42 from line 37   the whole text is below min_ratio, or it switches language and stays
                                               switched to the end (at least min_units and a quarter of the text);
                                               the line is where the switch starts
  ~ WARN LANG_SCRIPT ...                       zh-Hant target: more than 5% of the Chinese characters are ones only
                                               simplified Chinese uses (vocabulary.json lang_simplified_only, from
                                               OpenCC)
  ~ WARN LANG_TERMS ...                        zh-Hant-TW / zh-TW: mainland terms (vocabulary.json lang_terms_cn,
                                               from OpenCC TWPhrases); a reminder only, never an ERROR
  LANG_CHECK: OK|WARN|ERROR|SKIP units=n ratio=x target=<lang>   (last line)

--po: the text is a reply or file for the PO. With check "po_error", LANG_DRIFT and LANG_SCRIPT become
`✗ ERROR` and the exit code 1. Exit 0 in every other case, 2 for bad arguments or an unreadable config / file.

Hooks (input: the hook's JSON on stdin; never a non-zero exit):
  --hook prompt   when the user sends a message: reads the last assistant reply from transcript_path; when it
                  drifted, prints one line for the context ("上一則回覆有 N% 不是 <label>，接下來改回"). Never blocks.
  --hook stop     when the assistant is about to end its reply: the reply text is last_assistant_message, else the
                  last assistant text of transcript_path. With check "po_error" a drifted reply is blocked once:
                  stdout {"decision": "block", "reason": "... 改用 <label> 重寫 ..."}. A second time only reminds
                  ({"systemMessage": ...}): when the input says stop_hook_active is true, or when the state file
                  (--state, default <temp>/dw_lang_check/<session_id>.json) already holds this session and the same
                  text's SHA-256. check "warn": only the reminder.
Claude Code fields read: session_id, transcript_path, last_assistant_message, stop_hook_active (tools/README.md lists
which were checked against the official hook reference and which are NOT_VERIFIED).

4.0.0 (P-PLAIN), plain words for the PO; a reminder only, exit 0 (2 for bad arguments):
  lang_check.py --plain [FILE ... | -] [--config director_work.json] [--glossary PO_GLOSSARY.md] [--keep-facts BEFORE]
  lang_check.py --vale-styles DIR [--glossary PO_GLOSSARY.md]     (writes DIR/DWPlain/Codes.yml and Glossary.yml)

  ~ WARN PLAIN_CODE line n: ...      a code such as WO-019 with no plain words at its first use
  ~ WARN PLAIN_TERM line n: ...      a PO_GLOSSARY.md term with no plain words at its first use (no glossary: one
                                     ~ NOTE line and this kind is skipped)
  ~ WARN PLAIN_ENGLISH / PLAIN_LONG  a sentence mostly in English, or longer than the limit (CJK targets only)
  ~ WARN PLAIN_MANUAL                a sentence that hands the PO a technical step (manual_step_scan.py's rules;
                                     5.0.0 KI-039): write the decision, the agent or a tool does the step
  ~ WARN PLAIN_FACT_LOST             --keep-facts: a number, date, version, code or file name of the earlier text
                                     that this one lost
  PLAIN_CHECK: OK|WARN|SKIP warns=n  (last line)
Thresholds: language.plain {"long_sentence": 60, "english_ratio": 0.4, "english_min_units": 10}. With `vale` on PATH
(or DW_VALE=<path>; DW_VALE=off turns it off) the DWPlain styles run too: codes and terms stay with the built-in check,
alerts of other Vale rules are merged in as PLAIN_VALE. What counts as explained, and what was checked against a real
Vale: tools/README.md.

5.1.0 (KI-334), the project's own words: "terms_ok" in the `language` block, a list of words (["Scheduler", "軟件X"]) or a
file beside director_work.json (one word a line, or the first column of a Markdown table). They are never named by
LANG_TERMS, LANG_SCRIPT, PLAIN_CODE and PLAIN_TERM, and one in another language counts neither for nor against the
target language (LANG_DRIFT, PLAIN_ENGLISH). Not set: nothing changes. A file that cannot be read is one `~ NOTE` line
and the check runs without it. (PO_GLOSSARY.md is the opposite list: words that do need plain words.)

--backend lingua: for spaced-script targets (English, French, ...) the optional lingua-py package tells languages that
share one script apart, line by line. When it is not installed, one `~ NOTE` line and the standard count is used.
"""
import argparse
import hashlib
import importlib.util
import json
import os
import pathlib
import re
import sys
import tempfile

HERE = pathlib.Path(__file__).resolve().parent
PLAIN_DEFAULTS = {"long_sentence": 60, "english_ratio": 0.4, "english_min_units": 10}  # 4.0.0 (P-PLAIN)
DEFAULTS = {"user": "zh-Hant-TW", "label": "", "check": "po_error", "min_ratio": 0.6, "min_units": 20,
            "plain": PLAIN_DEFAULTS, "terms_ok": []}
CHECKS = ("po_error", "warn", "off")
LABELS = {"zh-hant-tw": "繁體中文（台灣用語）", "zh-tw": "繁體中文（台灣用語）", "zh-hant": "繁體中文",
          "zh-hk": "繁體中文（香港）", "zh-hant-hk": "繁體中文（香港）", "zh-hans": "简体中文", "zh-cn": "简体中文",
          "zh-hans-cn": "简体中文", "zh": "中文", "ja": "日本語", "ko": "한국어", "en": "English", "fr": "français",
          "de": "Deutsch", "es": "español", "pt": "português", "it": "italiano", "ru": "русский", "vi": "Tiếng Việt"}
SCRIPT_SHARE = 0.05  # LANG_SCRIPT above this share of simplified-only characters
TAIL_SHARE = 0.25  # a switch that lasts to the end counts when it is at least this share of the text
FENCE = re.compile(r"^\s*(```|~~~)")
OFF = re.compile(r"<!--\s*lang\s*:\s*off\s*-->", re.I)
ON = re.compile(r"<!--\s*lang\s*:\s*on\s*-->", re.I)
INLINE_CODE = re.compile(r"`[^`]*`")
COMMENT = re.compile(r"<!--.*?-->")
URL = re.compile(r"(?i)\b(?:[a-z][a-z0-9+.-]*://|www\.)\S+")
EDGE = "\"'`()[]{}<>,;!?*#|~^&%$@+…“”‘’«»¿¡—–-、，。；：！？（）「」『』【】《》〈〉"
NOT_PROSE = re.compile(r"[/\\_.=:0-9]")
CYRILLIC = ("ru", "uk", "be", "bg", "sr", "mk", "kk", "ky", "mn", "tg")
SCRIPT_OF = {"el": "greek", "ar": "arabic", "fa": "arabic", "ur": "arabic", "ps": "arabic", "he": "hebrew",
             "yi": "hebrew", "hi": "devanagari", "mr": "devanagari", "ne": "devanagari", "sa": "devanagari",
             "th": "thai"}


# ------------------------------------------------------------------ settings ------------------------------------------
def settings_from(data):
    """(settings, problems) from a director_work.json object; settings None when it has no `language` block."""
    if not isinstance(data, dict) or "language" not in data:
        return None, []
    block, problems = data["language"], []
    if not isinstance(block, dict):
        return None, [f"language: an object with user / label / check / min_ratio / min_units, got {block!r}"]
    out = dict(DEFAULTS, plain=dict(PLAIN_DEFAULTS))
    for key, value in block.items():
        if key.startswith("_"):
            continue
        if key not in DEFAULTS:
            problems.append(f"language.{key}: not a key lang_check.py reads ({', '.join(DEFAULTS)})")
        elif key == "plain":
            out["plain"], bad = plain_problems(value)
            problems += bad
        elif key in ("user", "label") and not (isinstance(value, str) and (value.strip() or key == "label")):
            problems.append(f"language.{key}: a non-empty string, got {value!r}")
        elif key == "check" and value not in CHECKS:
            problems.append(f"language.check: {' / '.join(CHECKS)}, got {value!r}")
        elif key == "terms_ok" and not (isinstance(value, str) and value.strip() or isinstance(value, list)
                                        and all(isinstance(v, str) and v.strip() for v in value)):  # 5.1.0 (KI-334)
            problems.append(f"language.terms_ok: a list of words, or the path of a file that lists them, got {value!r}")
        elif key == "min_ratio" and not (isinstance(value, (int, float)) and not isinstance(value, bool)
                                         and 0 < value <= 1):
            problems.append(f"language.min_ratio: a number above 0 and at most 1, got {value!r}")
        elif key == "min_units" and not (isinstance(value, int) and not isinstance(value, bool) and value >= 1):
            problems.append(f"language.min_units: a whole number of at least 1, got {value!r}")
        else:
            out[key] = value.strip() if isinstance(value, str) else value
    if not out["label"]:
        out["label"] = label_of(out["user"])
    return out, problems


def label_of(tag):
    return LABELS.get(tag.lower().replace("_", "-"), tag)


def default_settings(tag=None):
    out = dict(DEFAULTS, plain=dict(PLAIN_DEFAULTS))
    if tag:
        out["user"] = tag
    out["label"] = label_of(out["user"])
    return out


def load_config(path):
    """(settings or None, problems) of a director_work.json; a file that is not there is (None, [])."""
    path = pathlib.Path(path)
    if not path.is_file():
        return None, []
    try:
        data = json.loads(path.read_text(encoding="utf-8-sig"))
    except (OSError, ValueError) as error:
        return None, [f"{path.name}: cannot read ({error.__class__.__name__})"]
    settings, problems = settings_from(data)
    if settings and isinstance(settings["terms_ok"], str):  # 5.1.0 (KI-334): a file, relative to the config
        listed = path.parent / settings["terms_ok"]
        try:
            settings["terms_ok"] = words_of(listed.read_text(encoding="utf-8-sig"))
        except (OSError, UnicodeError) as error:
            settings["terms_note"] = (f"~ NOTE language.terms_ok: {settings['terms_ok']} cannot be read "
                                      f"({type(error).__name__}); checked without it")
            settings["terms_ok"] = []
    return settings, problems


def words_of(text):
    """5.1.0 (KI-334): the words of a terms_ok file: one a line (a list mark and # headings left out), or the first
    column of a Markdown table without its header."""
    out, lines = [], text.splitlines()
    for n, line in enumerate(lines):
        if line.lstrip().startswith("|"):
            if re.match(r"^\s*\|[\s:|\-]+$", line) or re.match(r"^\s*\|[\s:|\-]+$", "".join(lines[n + 1:n + 2])):
                continue
            line = line.strip().strip("|").split("|")[0]
        word = re.sub(r"^\s*[-*+]\s+", "", line).strip().strip("`*").strip()
        if word and not word.startswith(("#", "<!--")):
            out.append(word)
    return out


def without_ok(text, settings, scripts=None):
    """5.1.0 (KI-334): TEXT with the project's own words blanked; with SCRIPTS only the words that hold none of them (a
    word in the target language keeps counting for it). A one-character word is ignored: it would blank ordinary text."""
    words = settings.get("terms_ok")
    for word in sorted(words if isinstance(words, list) else [], key=len, reverse=True):
        if len(word) > 1 and not (scripts and set(counts(word)[0]) & scripts):
            text = term_pattern(word).sub(lambda m: " " * len(m.group()), text)
    return text


def find_config(*starts):
    """The first director_work.json in each start folder (or a file's folder), its parent, or their DIRECTOR/."""
    for start in starts:
        if not start:
            continue
        folder = pathlib.Path(start).resolve()
        if folder.is_file() or not folder.exists():
            folder = folder.parent
        for base in (folder, folder.parent):
            for path in (base / "director_work.json", base / "DIRECTOR" / "director_work.json"):
                if path.is_file():
                    return path
    return None


def vocabulary():
    data = json.loads((HERE / "vocabulary.json").read_text(encoding="utf-8"))
    return set("".join(data.get("lang_simplified_only", []))), dict(data.get("lang_terms_cn", {}))


# ------------------------------------------------------------------ counting ------------------------------------------
def script_of(ch):
    o = ord(ch)
    if 0x4E00 <= o <= 0x9FFF or 0x3400 <= o <= 0x4DBF or 0xF900 <= o <= 0xFAFF or 0x20000 <= o <= 0x2FA1F:
        return "han"
    if 0x3040 <= o <= 0x30FF or 0x31F0 <= o <= 0x31FF or 0xFF66 <= o <= 0xFF9F:
        return "kana"
    if 0xAC00 <= o <= 0xD7AF or 0x1100 <= o <= 0x11FF or 0x3130 <= o <= 0x318F:
        return "hangul"
    return None


def word_script(word):
    for ch in word:
        if not ch.isalpha():
            continue
        o = ord(ch)
        if o < 0x250 or 0x1E00 <= o <= 0x1EFF:
            return "latin"
        if 0x400 <= o <= 0x52F:
            return "cyrillic"
        if 0x370 <= o <= 0x3FF:
            return "greek"
        if 0x590 <= o <= 0x5FF:
            return "hebrew"
        if 0x600 <= o <= 0x6FF:
            return "arabic"
        if 0x900 <= o <= 0x97F:
            return "devanagari"
        if 0xE00 <= o <= 0xE7F:
            return "thai"
        return "other"
    return None


def target_scripts(tag):
    """The scripts that count as the target language, and whether zh-Hant (LANG_SCRIPT) and zh-TW (LANG_TERMS)."""
    parts = [p.lower() for p in re.split(r"[-_]", tag) if p]
    main = parts[0] if parts else "zh"
    if main in ("zh", "yue", "cmn"):
        hant = "hant" in parts or any(p in ("tw", "hk", "mo") for p in parts)
        return {"han"}, hant, hant and ("tw" in parts)
    if main == "ja":
        return {"han", "kana"}, False, False
    if main == "ko":
        return {"hangul"}, False, False
    if main in CYRILLIC:
        return {"cyrillic"}, False, False
    if main in SCRIPT_OF:
        return {SCRIPT_OF[main]}, False, False
    return {"latin"}, False, False


def prose(text):
    """[(line number, text)] of the lines that count: no fences, lang-off blocks, quote lines, code, URLs."""
    out, fence, off = [], False, False
    for n, line in enumerate(text.splitlines(), 1):
        if FENCE.match(line):
            fence = not fence
            continue
        if fence:
            continue
        if off:
            if ON.search(line):
                off = False
            continue
        mark = OFF.search(line)
        if mark:
            off = not ON.search(line, mark.end())
            line = line[:mark.start()]
        if line.lstrip().startswith(">"):
            continue
        line = URL.sub(" ", INLINE_CODE.sub(" ", COMMENT.sub(" ", line)))
        out.append((n, line))
    return out


def counts(line):
    """{script: count}: characters for han / kana / hangul, words for the spaced scripts; and the Han characters."""
    found, han, word = {}, [], []

    def end_word():
        if word:
            w = "".join(word).strip(EDGE)
            word.clear()
            letters = [c for c in w if c.isalpha()]
            if not letters or NOT_PROSE.search(w) or (len(letters) >= 2 and all(c.isupper() for c in letters)):
                return
            kind = word_script(w)
            if kind:
                found[kind] = found.get(kind, 0) + 1

    for ch in line:
        kind = script_of(ch)
        if kind:
            end_word()
            found[kind] = found.get(kind, 0) + 1
            if kind == "han":
                han.append(ch)
        elif ch.isspace() or 0x3000 <= ord(ch) <= 0x303F or 0xFF00 <= ord(ch) <= 0xFF65:
            end_word()
        else:
            word.append(ch)
    end_word()
    return found, han


def units(found, scripts):
    """(target units, all units): two CJK characters are one unit, a word is one unit."""
    def unit(kind, n):
        return n / 2 if kind in ("han", "kana", "hangul") else n
    total = sum(unit(k, n) for k, n in found.items())
    target = sum(unit(k, n) for k, n in found.items() if k in scripts)
    return target, total


def lingua_detector(note):
    try:
        from lingua import LanguageDetectorBuilder  # optional; not part of the standard library
    except ImportError:
        note.append("~ NOTE lingua not installed; the standard character count is used (--backend stdlib)")
        return None
    return LanguageDetectorBuilder.from_all_languages().build()


def lingua_other(detector, line, main):
    """True when lingua names a language other than the target for this line."""
    try:
        found = detector.detect_language_of(line)
    except Exception:  # noqa: BLE001 - an optional backend must never break the check
        return False
    return found is not None and found.iso_code_639_1.name.lower() != main


# ------------------------------------------------------------------ analysis ------------------------------------------
def drift_line(rows, min_ratio, min_units):
    """The first line where a switch starts that lasts to the end: its own ratio and the ratio from it to the end are
    below min_ratio, with at least min_units units from it on. (line, tail units, all units) or None."""
    total = sum(t for _, _, t in rows)
    tail_target = tail_total = 0.0
    best = None
    for n, target, all_units in reversed(rows):
        tail_target += target
        tail_total += all_units
        if all_units and target / all_units < min_ratio and tail_total >= min_units \
                and tail_target / tail_total < min_ratio:
            best = (n, tail_total, total)
    return best


def analyze(text, settings, po=False, backend="stdlib"):
    """{'status', 'units', 'ratio', 'lines', 'kinds', 'exit'}: the check of one text."""
    tag, check = settings["user"], settings["check"]
    min_ratio, min_units = settings["min_ratio"], settings["min_units"]
    if check == "off":
        return {"status": "SKIP", "units": 0, "ratio": 0.0, "kinds": [], "exit": 0,
                "lines": [f"LANG_CHECK: SKIP units=0 ratio=0.00 target={tag} (check off)"]}
    scripts, hant, taiwan = target_scripts(tag)
    notes = [settings["terms_note"]] if settings.get("terms_note") else []
    detector = lingua_detector(notes) if backend == "lingua" and scripts == {"latin"} else None
    main = re.split(r"[-_]", tag)[0].lower()
    simplified, terms = vocabulary() if hant or taiwan else (set(), {})
    rows, han_all, odd, odd_first, term_hits = [], 0, [], None, {}
    for n, line in prose(text):
        found, _ = counts(without_ok(line, settings, scripts))
        line = without_ok(line, settings)
        han = counts(line)[1]
        target, total = units(found, scripts)
        if detector and found.get("latin") and lingua_other(detector, line, main):
            target -= found["latin"]
        if total:
            rows.append((n, target, total))
        if hant:
            han_all += len(han)
            bad = [c for c in han if c in simplified]
            if bad and odd_first is None:
                odd_first = n
            odd += bad
        if taiwan:
            for term, tw in terms.items():
                if term in line:
                    term_hits.setdefault(term, (tw, n))
    target = sum(t for _, t, _ in rows)
    total = sum(a for _, _, a in rows)
    ratio = target / total if total else 0.0
    shown = round(total)
    if total < min_units:
        return {"status": "SKIP", "units": shown, "ratio": ratio, "kinds": [], "exit": 0,
                "lines": notes + [f"LANG_CHECK: SKIP units={shown} ratio={ratio:.2f} target={tag} "
                                  f"(fewer than {min_units} units)"]}
    found = []
    start = drift_line(rows, min_ratio, min_units)
    if ratio < min_ratio or (start and start[1] >= max(min_units, TAIL_SHARE * start[2])):
        line = start[0] if start else min(rows, key=lambda r: r[1] / r[2])[0]
        found.append(("LANG_DRIFT", f"ratio={ratio:.2f} from line {line}"))
    if hant and han_all and len(odd) / han_all > SCRIPT_SHARE:
        sample = "".join(dict.fromkeys(odd))[:10]
        found.append(("LANG_SCRIPT", f"simplified={len(odd)}/{han_all} ({100 * len(odd) / han_all:.1f}%) "
                                     f"from line {odd_first}: {sample}"))
    hard = bool(found)
    if term_hits:
        listed = sorted(term_hits.items(), key=lambda kv: kv[1][1])
        sample = ", ".join(f"{k}→{tw}" for k, (tw, _) in listed[:6])
        found.append(("LANG_TERMS", f"{len(term_hits)} mainland term(s) from line {listed[0][1][1]}: {sample}"))
    error = po and check == "po_error" and hard
    lines = list(notes)
    for kind, detail in found:
        sign = "✗ ERROR" if error and kind != "LANG_TERMS" else "~ WARN"
        lines.append(f"{sign} {kind} {detail}")
    status = "ERROR" if error else ("WARN" if found else "OK")
    lines.append(f"LANG_CHECK: {status} units={shown} ratio={ratio:.2f} target={tag}")
    return {"status": status, "units": shown, "ratio": ratio, "kinds": [k for k, _ in found],
            "drift": hard, "exit": 1 if error else 0, "lines": lines}


def warn_notes(text, settings, where=""):
    """The `WARN LANG_*` notes other tools print (gate_check, handoff); never an ERROR, never a changed exit code."""
    result = analyze(text, settings)
    prefix = f"{where}: " if where else ""
    return [f"WARN {line[len('~ WARN '):].split(' ', 1)[0]} {prefix}{line[len('~ WARN '):].split(' ', 1)[1]}"
            for line in result["lines"] if line.startswith("~ WARN ")]


# ------------------------------------------------------------------ three places agree --------------------------------
RULE_LINE = re.compile(r"^\s*[-*]?\s*\**\s*(語言|Language)\b", re.I)
INDEX_LINE = re.compile(r"(回報語言|Report language)", re.I)


def imported_lines(path, depth=0, seen=None):
    """4.0.0 B7 (N10): the lines of the files a rule file imports with `@path` (CLAUDE.md `@AGENTS.md`), read with
    memory_size_check.imports_of, followed as deep as memory_size_check.IMPORT_DEPTH, each file once."""
    import importlib.util
    spec = importlib.util.spec_from_file_location("lang_memory_size_check", HERE / "memory_size_check.py")
    size = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(size)
    seen = set() if seen is None else seen
    seen.add(pathlib.Path(path).resolve())
    out = []
    try:
        targets = size.imports_of(pathlib.Path(path).read_bytes())
    except OSError:
        return out
    for target in targets:
        target = pathlib.Path(os.path.expanduser(target))
        target = (target if target.is_absolute() else pathlib.Path(path).parent / target).resolve()
        if target in seen or not target.is_file() or depth >= size.IMPORT_DEPTH:
            continue
        try:
            out += target.read_text(encoding="utf-8-sig").splitlines()
        except (OSError, UnicodeDecodeError):
            continue
        out += imported_lines(target, depth + 1, seen)
    return out


def mismatches(settings, rule_files=(), index=None):
    """`LANG_MISMATCH` details: a rule file whose 語言 line, or an INDEX.md whose 回報語言 line, lacks the label. 4.0.0 B7
    (N10): a rule file's 語言 line may sit in a file it imports (CLAUDE.md `@AGENTS.md`)."""
    label, out = settings["label"], []
    for path, pattern, what in [(p, RULE_LINE, "語言") for p in rule_files] + \
                                ([(index, INDEX_LINE, "回報語言")] if index else []):
        path = pathlib.Path(path)
        if not path.is_file():
            continue
        try:
            lines = path.read_text(encoding="utf-8-sig").splitlines()
        except (OSError, UnicodeDecodeError):
            out.append(f"{path.name}: cannot read")
            continue
        if pattern is RULE_LINE:  # 4.0.0 B7 (N10)
            lines += imported_lines(path)
        hits = [line for line in lines if pattern.search(line)]
        if not hits:
            out.append(f"{path.name}: no 「{what}」 line; copy language.label 「{label}」 into it")
        elif not any(label in line for line in hits):
            out.append(f"{path.name}: the 「{what}」 line does not hold language.label 「{label}」")
    return out


# ------------------------------------------------------------------ hooks ---------------------------------------------
def entry_text(entry):
    """(role, text, is_tool_result) of one transcript line: Claude Code's {type, message: {role, content}} lines or
    plain {role, content} lines."""
    message = entry.get("message") if isinstance(entry.get("message"), dict) else entry
    role = message.get("role") or entry.get("type")
    content = message.get("content")
    if isinstance(content, str):
        return role, content, False
    texts, tool = [], False
    for block in content if isinstance(content, list) else []:
        if isinstance(block, dict):
            if block.get("type") == "text" and isinstance(block.get("text"), str):
                texts.append(block["text"])
            elif block.get("type") == "tool_result":
                tool = True
    return role, "\n".join(texts), tool


def last_reply(transcript):
    """The text of the last assistant reply in a JSON-lines transcript: the assistant text after the last real user
    message (tool results do not end it). '' when there is none or the file cannot be read."""
    return "\n\n".join(round_texts(transcript))


def round_texts(transcript, tail_bytes=2_000_000):
    """6.0.0 (KI-355): every text of that reply, in order: what is said between two tool calls is a text of its own. Only
    the end of the file is read (a transcript can be over 1 GB)."""
    path = pathlib.Path(transcript)
    try:
        with open(path, "rb") as fh:
            fh.seek(max(0, path.stat().st_size - tail_bytes))
            raw = fh.read()
    except OSError:
        return []
    entries = []
    for line in raw.decode("utf-8", errors="replace").splitlines():
        try:
            entry = json.loads(line)
        except ValueError:
            continue
        if isinstance(entry, dict) and entry.get("type") != "api-request-blob":  # 6.0.0: a copy of a request
            entries.append(entry)
    parts = []
    for entry in reversed(entries):
        role, text, tool = entry_text(entry)
        if role == "assistant":
            if text.strip():
                parts.append(text)
        elif role == "user" and not tool and text.strip():
            if parts:
                break
    return parts[::-1]


SHORT_UNITS = 6  # 6.0.0 (KI-355): a text between two tool calls is often one sentence


def drifted_texts(texts, settings):
    """6.0.0 (KI-355): the texts of a round that are in another language, each judged on its own."""
    short = {**settings, "min_units": min(SHORT_UNITS, settings["min_units"])}
    return [text for text in texts if analyze(text, short).get("drift")]


def middle_line(texts, settings):
    """6.0.0 (KI-355): one line when a text of the round other than the last is in another language, else None."""
    off = drifted_texts(texts, settings)
    if not off:
        return None
    at = re.search(r"from line (\d+)", " ".join(analyze(off[0], {**settings, "min_units": min(SHORT_UNITS, settings["min_units"])})["lines"]))
    first = " ".join((off[0].splitlines()[int(at.group(1)) - 1:] if at else [off[0]])[0].split())  # the line that is off, not the first
    return (f"這一輪有 {len(off)} 則工作中途的說明不是 {settings['label']}（例如「{first[:40]}{'…' if len(first) > 40 else ''}」）："
            f"中途說明使用者也看得到，一樣用 {settings['label']}")


def prompt_lines(data):
    """6.0.0: what a new message of the user brings up: a thing the user has said before (KI-343) and the reminders kept
    for this session (KI-359). The text of this hook is one the agent does get."""
    try:
        def load(name):
            spec = importlib.util.spec_from_file_location(f"dw_lang_{name}", pathlib.Path(__file__).with_name(name + ".py"))
            module = importlib.util.module_from_spec(spec)
            spec.loader.exec_module(module)
            return module
        if data.get("agent_id") or not isinstance(data.get("cwd"), str):
            return []
        notices = load("notices")
        state = notices.home(data["cwd"])
        if state is None:
            return []
        said = load("request_ledger").said_before(state.parent, data.get("prompt"))
        load("heard").hear(state.parent, data, skip=data.get("prompt"))  # KI-375
        session = str(data.get("session_id") or "-")
        rows = notices.waiting(state, session)
        whole = [text for source, text in rows if source.startswith("heard:")]  # what the user said is not cut
        shown, left = notices.few(state, session, [text for source, text in rows if not source.startswith("heard:")])  # KI-486
        notices.keep_rest(state, session, left)
        notices.given(state, session, [source for source, _ in rows])
        return ([said] if said else []) + whole + shown
    except Exception:  # noqa: BLE001 - a reminder never fails the hook
        return []


def for_model(data, line):
    """6.0.0 (KI-486): what this hook tells the user when a turn ends waits for the model too (LINE ""): nothing is wrong now, or it is said right here."""
    try:
        spec = importlib.util.spec_from_file_location("dw_lang_runtime", pathlib.Path(__file__).with_name("_runtime.py"))
        module = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(module)
        state = module.project_state(data["cwd"]) if isinstance(data.get("cwd"), str) and not data.get("agent_id") else None
        if state is not None:
            session = str(data.get("session_id") or "-")
            module.keep_for_model(state, f"lang:{session}", [line], session)
    except Exception:  # noqa: BLE001 - a reminder never fails the hook
        pass


def state_path(given, session):
    if given:
        return pathlib.Path(given)
    safe = re.sub(r"[^A-Za-z0-9_.-]", "_", session or "nosession")[:80]
    return pathlib.Path(tempfile.gettempdir()) / "dw_lang_check" / f"{safe}.json"


def seen_before(path, session, digest):
    try:
        data = json.loads(path.read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return False
    return isinstance(data, dict) and digest in data.get(session or "nosession", [])


def remember(path, session, digest):
    try:
        data = json.loads(path.read_text(encoding="utf-8")) if path.is_file() else {}
    except (OSError, ValueError):
        data = {}
    if not isinstance(data, dict):
        data = {}
    key = session or "nosession"
    data[key] = (data.get(key, []) + [digest])[-20:]
    try:
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_bytes(json.dumps(data).encode("utf-8"))
    except OSError:
        pass


def what_off(result, label):
    """「有 N% 不是 <label>」 for a drift, 「夾了簡體字」 for simplified characters, or both."""
    parts = []
    if "LANG_DRIFT" in result["kinds"]:
        parts.append(f"有 {round(100 * (1 - result['ratio']))}% 不是 {label}")
    if "LANG_SCRIPT" in result["kinds"]:
        parts.append("夾了簡體字")
    return "、".join(parts)


def note_use(call, hook):
    """5.1.0 (KI-319): tool_use.py's record of this run. Never raises, prints nothing."""
    try:
        spec = importlib.util.spec_from_file_location("dw_lang_runtime", pathlib.Path(__file__).with_name("_runtime.py"))
        module = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(module)
        module.note_tool_use(call, hook)
    except Exception:  # noqa: BLE001 - a record is never worth a broken hook
        pass


def quoted(call, text):
    """6.0.0 (KI-404): None when the Director read this reply and said why it stays (a name, a quotation); else how he says so ("" when the call
    names no folder). What is copied word for word is not translated."""
    if not isinstance(call.get("cwd"), str) or not call["cwd"]:
        return ""
    try:
        spec = importlib.util.spec_from_file_location("dw_lang_runtime", pathlib.Path(__file__).with_name("_runtime.py"))
        module = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(module)
        left, said = module.director_read("reply_language", call["cwd"], [text[:300]], None, text)
    except Exception:  # noqa: BLE001 - the reply is stopped as before
        return ""
    return "照抄的名稱、引文不要改。" + said[0] if left and said else None if not left else ""


def hook(kind, settings, state, raw):
    """Run one hook. Prints what the hook returns; always exit 0 (a broken input is ignored, never blocks)."""
    try:
        data = json.loads(raw) if raw.strip() else {}  # bytes: json knows a byte order mark and UTF-16
    except (ValueError, UnicodeDecodeError):
        return 0
    note_use(data, "lang_check")
    if not isinstance(data, dict):
        return 0
    for_model(data, "")  # this hook looks at the last reply again
    for line in prompt_lines(data) if kind == "prompt" else []:
        print(line)
    if settings["check"] == "off":
        return 0
    text = data.get("last_assistant_message") if kind == "stop" else None
    if not (isinstance(text, str) and text.strip()):
        transcript = data.get("transcript_path")
        text = last_reply(transcript) if isinstance(transcript, str) and transcript else ""
    if not text.strip():
        return 0
    result = analyze(text, settings)
    if not result.get("drift"):
        source = data.get("transcript_path")
        line = middle_line(round_texts(source), settings) if isinstance(source, str) and source else None
        if line:  # 6.0.0 (KI-355): never a block
            for_model(data, line if kind == "stop" else "")
            print(line if kind == "prompt" else json.dumps({"systemMessage": line}, ensure_ascii=False))
        return 0
    label = settings["label"]
    why = "；".join(line[len("~ WARN "):] for line in result["lines"]
                   if line.startswith("~ WARN ") and "LANG_TERMS" not in line)
    remind = f"上一則回覆{what_off(result, label)}，接下來改回 {label}（{why}）。"
    if kind == "prompt":
        print(remind)
        return 0
    session = data.get("session_id") if isinstance(data.get("session_id"), str) else ""
    digest = hashlib.sha256(text.encode("utf-8")).hexdigest()
    path = state_path(state, session)
    again = data.get("stop_hook_active") is True or seen_before(path, session, digest)
    if settings["check"] == "po_error" and not again:
        said = quoted(data, text)
        if said is None:
            return 0
        remember(path, session, digest)
        print(json.dumps({"decision": "block",
                          "reason": f"這一則回覆{what_off(result, label)}（{why}）。改用 {label} 重寫這一則回覆；"
                                    f"程式碼、指令、檔名、識別字維持原文。" + said}, ensure_ascii=False))
        return 0
    for_model(data, remind)
    print(json.dumps({"systemMessage": remind}, ensure_ascii=False))
    return 0


# ------------------------------------------------------------------ plain words (P-PLAIN) ------------------------------
PLAIN_KINDS = ("CODE", "TERM", "ENGLISH", "LONG")
CJK = "㐀-䶿一-鿿豈-﫿぀-ヿ가-힯"
CODE = re.compile(r"(?<![A-Za-z0-9_\-/\\.])([A-Z][A-Z0-9]*-\d+[A-Za-z]?)(?![A-Za-z0-9_\-/\\]|\.[A-Za-z0-9])")
NOT_CODES = ("UTF", "SHA", "ISO", "IEC", "CP", "MD")  # standards, not project codes (UTF-8, SHA-256, ISO-8601)
SAYS_WHAT = re.compile("就是|指的是|意思是|也就是|是指|代表")
AFTER_OPEN = re.compile(rf"^\s*[（(][^（()）]*[{CJK}][^（()）]*[{CJK}][^（()）]*[)）]")
BEFORE_NAME = re.compile(rf"[{CJK}]{{2,}}\s*[（(][^（()）]*$")
AFTER_COLON = re.compile(rf"^\s*[：:]\s*[{CJK}]{{2}}")
# 4.0.0 (B8b): the term may be the head of a compound word, 「凍結項目（設定好、不准再改的部分）」: up to 4 more CJK
# characters, none of them a particle that starts a new phrase, may stand between the term and the bracket or colon.
PARTICLES = "的是了在和與及或把被就也都要會但而並且"
COMPOUND = re.compile(rf"^\s*(?:(?![{PARTICLES}])[{CJK}]){{1,4}}(?=\s*[（(：:])")
SPLIT_SENTENCE = re.compile(r"[。！？；!?|]|(?<=[A-Za-z)])\.\s+")
GLOSSARY_NAMES = ("PO_GLOSSARY.md", "DIRECTOR/PO_GLOSSARY.md")
FAMILIAR = re.compile("已熟")  # a glossary table under a heading with this word lists terms the PO already knows
W = "A-Za-z0-9_"  # ASCII word characters: \b and \w also take CJK characters as word characters
FACT_PATTERNS = (re.compile(r"(?<![0-9])\d{4}-\d{2}-\d{2}(?![0-9])"), re.compile(r"(?<![0-9:])\d{1,2}:\d{2}(?![0-9:])"),
                 re.compile(rf"(?<![{W}.])v?\d+(?:\.\d+){{2,}}(?:-[a-z]+\.\d+)?(?![{W}])"),
                 re.compile(rf"(?<![{W}\-/\\])[A-Z][A-Z0-9]*-\d+[A-Za-z]?(?![{W}])"),
                 re.compile(rf"(?<![{W}/\\-])[{W}-]*[A-Za-z][{W}-]*\.(?:md|py|jsonl|json|txt|html|yml|yaml|zip|csv|png|jpg)"
                            rf"(?![{W}])"),
                 re.compile(rf"(?<![{W}.,-])\d[\d,]*(?:\.\d+)?%?"))
LIST_MARK = re.compile(r"^\s*(?:\d+[.)]|[-*+])\s+")
PO_MARK = re.compile(r"^\s*<!--\s*dw\s*:\s*po-message\s*-->", re.I)
PO_HEAD = re.compile(r"^(#{1,6})\s+.*(給\s*PO|PO\s*版)")
HEADING = re.compile(r"^(#{1,6})\s")
# 4.0.0 B8e: codes and terms are judged by the built-in check only. Vale's Codes rule knows one way of explaining a
# code (「名稱（代號）」) and its Glossary rule none, so their alerts on words the built-in check takes as explained
# were false alarms (a real Vale 3.28.1 run, 2026-12-05). Alerts of other Vale rules are still merged as PLAIN_VALE.
VALE_BUILT_IN = ("DWPlain.Codes", "DWPlain.Glossary")


def plain_problems(value):
    """(merged thresholds, problems) of language.plain."""
    out, problems = dict(PLAIN_DEFAULTS), []
    if not isinstance(value, dict):
        return out, [f"language.plain: an object with {' / '.join(PLAIN_DEFAULTS)}, got {value!r}"]
    for key, item in value.items():
        if key.startswith("_"):
            continue
        number = isinstance(item, (int, float)) and not isinstance(item, bool)
        if key not in PLAIN_DEFAULTS:
            problems.append(f"language.plain.{key}: not a key lang_check.py reads ({', '.join(PLAIN_DEFAULTS)})")
        elif key == "english_ratio" and not (number and 0 < item <= 1):
            problems.append(f"language.plain.english_ratio: a number above 0 and at most 1, got {item!r}")
        elif key != "english_ratio" and not (number and isinstance(item, int) and item >= 1):
            problems.append(f"language.plain.{key}: a whole number of at least 1, got {item!r}")
        else:
            out[key] = item
    return out, problems


def find_glossary(start):
    """PO_GLOSSARY.md (or DIRECTOR/PO_GLOSSARY.md) in the start folder or a folder above it, up to the first folder
    that holds .git; None when there is none."""
    folder = pathlib.Path(start or ".").resolve()
    if folder.is_file() or not folder.exists():
        folder = folder.parent
    for base in [folder, *folder.parents]:
        for name in GLOSSARY_NAMES:
            if (base / name).is_file():
                return base / name
        if (base / ".git").exists():
            return None
    return None


def read_glossary(path):
    """[(term, plain words)] from the glossary's tables: the first cell (split on ／ / 、) is the term, the second the
    plain words. The header row, tables under a heading with 已熟, and code shapes such as R-xx are left out."""
    terms, familiar = [], False
    for line in pathlib.Path(path).read_text(encoding="utf-8-sig").splitlines():
        if HEADING.match(line):
            familiar = bool(FAMILIAR.search(line))
            continue
        cells = [c.strip() for c in line.strip().strip("|").split("|")] if line.lstrip().startswith("|") else []
        if familiar or len(cells) < 2 or set(cells[0]) <= set("-: ") or cells[0] in ("名詞", "Term", "term"):
            continue
        for term in re.split(r"[／/、]", cells[0]):
            term = term.replace("`", "").replace("**", "").strip()
            if term and not re.search(r"-?xx\b", term, re.I):
                terms.append((term, cells[1].replace("`", "").strip()))
    return terms


def term_pattern(term):
    if re.fullmatch(r"[\x00-\x7f]+", term):
        flags = re.I if term == term.lower() else 0
        return re.compile(rf"(?<![A-Za-z0-9_\-]){re.escape(term)}(?![A-Za-z0-9_\-])", flags)
    return re.compile(re.escape(term), re.I)


def sentences(text):
    """[(line number, sentence)]: prose lines (see prose()) without heading, list and table marks, cut at 。！？；!?|."""
    out = []
    for n, line in prose(text):
        line = LIST_MARK.sub("", re.sub(r"^\s*#{1,6}\s+", "", line)).replace("**", "")
        for part in SPLIT_SENTENCE.split(line):
            if part.strip(" -:*"):
                out.append((n, part))
    return out


def explained(sentence, start, end, plain=""):
    """Is the code or term at sentence[start:end] explained right there? Followed by （…two CJK characters…）, inside
    brackets right after a name of two CJK characters, followed by 「：」 and CJK words, a 就是 / 指的是 / 意思是 /
    也就是 / 是指 / 代表 in the same sentence, or (terms) part of the glossary's plain words in the sentence. Up to 4
    CJK characters that make a compound word with it (no particle such as 的 / 是) may come before the （ or ：."""
    before, after = sentence[:start], sentence[end:]
    tail = COMPOUND.match(after)
    if tail:
        after = after[tail.end():]
    if AFTER_OPEN.match(after) or AFTER_COLON.match(after) or SAYS_WHAT.search(sentence):
        return True
    if BEFORE_NAME.search(before) and re.match(r"^[^（(]*[)）]", after):
        return True
    for chunk in re.findall(rf"[{CJK}]{{4,}}", plain):
        if chunk in sentence:
            return True
    return False


def facts(text):
    """{fact: first line}: dates, times, versions, codes, file names and numbers (thousands separators dropped)."""
    out = {}
    for n, line in enumerate(text.splitlines(), 1):
        line = LIST_MARK.sub("", line)
        for pattern in FACT_PATTERNS:
            for m in pattern.finditer(line):
                fact = m.group().replace(",", "") if pattern is FACT_PATTERNS[-1] else m.group()
                if fact.strip("%") and fact not in out:
                    out[fact] = n
                line = line[:m.start()] + " " * (m.end() - m.start()) + line[m.end():]
    return out


def plain_findings(text, settings, glossary=None):
    """[(kind, line, detail)] of the built-in check; kinds CODE / TERM / ENGLISH / LONG."""
    limits = settings.get("plain") or PLAIN_DEFAULTS
    scripts, _, _ = target_scripts(settings["user"])
    cjk_target = bool(scripts & {"han", "kana", "hangul"})
    found, seen = [], set()
    patterns = [(term, plain, term_pattern(term)) for term, plain in glossary or []]
    words = settings.get("terms_ok")
    seen |= {w.lower() for w in words} | set(words) if isinstance(words, list) else set()  # 5.1.0 (KI-334)
    for n, sentence in sentences(text):
        for m in CODE.finditer(sentence):
            code = m.group(1)
            if code in seen or code.split("-")[0] in NOT_CODES:
                continue
            seen.add(code)
            if not explained(sentence, m.start(1), m.end(1)):
                found.append(("CODE", n, f"{code} has no plain words at its first use"))
        for term, plain, pattern in patterns:
            m = pattern.search(sentence)
            if not m or term.lower() in seen:
                continue
            seen.add(term.lower())
            if not explained(sentence, m.start(), m.end(), plain):
                found.append(("TERM", n, f"{term} has no plain words at its first use (glossary: {plain})"))
        if not cjk_target:
            continue
        kinds, _ = counts(sentence)
        target, total = units(kinds, scripts)
        latin = kinds.get("latin", 0)
        if latin and settings.get("terms_ok"):  # 5.1.0 (KI-334)
            outside, _ = counts(without_ok(sentence, settings, scripts))
            (_, total), latin = units(outside, scripts), outside.get("latin", 0)
        if total >= limits["english_min_units"] and latin / total >= limits["english_ratio"]:
            found.append(("ENGLISH", n, f"english={latin / total:.2f} in one sentence: {sentence.strip()[:40]}"))
        length = sum(v for k, v in kinds.items())
        if length > limits["long_sentence"]:
            found.append(("LONG", n, f"{length} characters in one sentence (limit {limits['long_sentence']}): "
                                     f"{sentence.strip()[:24]}…"))
    return found


def vale_program():
    """The Vale program: DW_VALE (a path, or off), else `vale` on PATH; None when there is none."""
    chosen = os.environ.get("DW_VALE", "")
    if chosen.lower() == "off":
        return None
    if chosen:
        return chosen if pathlib.Path(chosen).is_file() else None
    import shutil
    return shutil.which("vale")


def vale_escape(term):
    """A glossary term as a Vale regex: only regex symbols get a backslash (some engines refuse one before a space)."""
    return "".join("\\" + ch if ch in ".^$*+?()[]{}|\\" else ch for ch in term)


def vale_styles(folder, glossary):
    """Write <folder>/DWPlain/Codes.yml (copied from tools/styles) and Glossary.yml (a substitution rule made from the
    glossary's ASCII terms). Returns the paths written."""
    style = pathlib.Path(folder) / "DWPlain"
    style.mkdir(parents=True, exist_ok=True)
    codes = style / "Codes.yml"
    codes.write_bytes((HERE / "styles" / "DWPlain" / "Codes.yml").read_bytes())
    swap = [(t, p) for t, p in glossary or [] if re.fullmatch(r"[\x00-\x7f]+", t)]
    lines = ["# Made by lang_check.py --vale-styles from PO_GLOSSARY.md; do not edit by hand.",
             "extends: substitution",
             'message: "第一次出現請附白話：%s（原文 %s）"',
             "level: warning", "ignorecase: false", "swap:"]
    lines += [f"  {json.dumps(vale_escape(t), ensure_ascii=False)}: {json.dumps(p, ensure_ascii=False)}" for t, p in swap]
    if not swap:
        lines[-1] = "swap: {}"
    path = style / "Glossary.yml"
    path.write_bytes(("\n".join(lines) + "\n").encode("utf-8"))
    return [codes, path]


def vale_findings(text, glossary, program, notes):
    """[("VALE", line, detail)] from Vale with the DWPlain styles, leaving out the VALE_BUILT_IN rules; a note and []
    when it cannot run."""
    import subprocess
    with tempfile.TemporaryDirectory(prefix="dw_plain_vale_") as folder:
        root = pathlib.Path(folder)
        vale_styles(root / "styles", glossary)
        (root / ".vale.ini").write_bytes(b"StylesPath = styles\nMinAlertLevel = suggestion\n\n[*.md]\n"
                                         b"BasedOnStyles = DWPlain\n")
        (root / "text.md").write_bytes(text.encode("utf-8"))
        try:
            done = subprocess.run([program, "--config", str(root / ".vale.ini"), "--output=JSON", "--no-exit",
                                   str(root / "text.md")], capture_output=True, cwd=folder, timeout=120)
            data = json.loads(done.stdout.decode("utf-8", errors="replace") or "{}")
        except (OSError, ValueError, subprocess.SubprocessError) as error:
            notes.append(f"~ NOTE Vale 沒跑成（{type(error).__name__}），只用內建檢查")
            return []
    if done.returncode not in (0, 1) or not isinstance(data, dict):
        notes.append(f"~ NOTE Vale 沒跑成（exit {done.returncode}），只用內建檢查")
        return []
    out = []
    for alerts in data.values():
        for alert in alerts if isinstance(alerts, list) else []:
            if not isinstance(alert, dict) or str(alert.get("Check")) in VALE_BUILT_IN:
                continue  # codes and terms: the built-in check decides (VALE_BUILT_IN)
            out.append(("VALE", alert.get("Line") or 0,
                        f"{alert.get('Match') or ''}: {alert.get('Message') or ''} (Vale {alert.get('Check')})"))
    return out


def manual_steps(text):
    """5.0.0 KI-039: manual_step_scan.py's hits, so the plain check and the release scan use one rule list."""
    spec = importlib.util.spec_from_file_location("lang_check_manual_step_scan", HERE / "manual_step_scan.py")
    if spec is None or not (HERE / "manual_step_scan.py").is_file():
        return []
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module.hits(text)


def plain_analyze(text, settings, glossary=None, glossary_note="", before=None, vale=None):
    """{'status', 'warns', 'lines'}: the plain-words check of one text. Always a reminder (exit 0)."""
    notes = [glossary_note] if glossary_note else []
    found = plain_findings(text, settings, glossary)
    found += [("MANUAL", n, f"{kind}: hands the user a step; write the decision only, the agent or a tool does the step "
               f"({line[:80]})") for n, kind, line in manual_steps(text)]  # 5.0.0 KI-039
    if vale:
        have = {(k, d.split(" ", 1)[0]) for k, _, d in found}
        for kind, n, detail in vale_findings(text, glossary, vale, notes):
            key = (kind, detail.split(":", 1)[0])
            if key not in have:
                have.add(key)
                found.append((kind, n, detail))
    if before is not None:
        after = facts(text)
        for fact, n in facts(before).items():
            if fact not in after:
                found.append(("FACT_LOST", n, f"{fact} (line {n} of the earlier text) is not in this one"))
    lines = notes + [f"~ WARN PLAIN_{kind} line {n}: {detail}" for kind, n, detail in sorted(
        found, key=lambda f: (f[0] == "FACT_LOST", f[1]))]
    status = "WARN" if found else ("OK" if sentences(text) or before is not None else "SKIP")
    lines.append(f"PLAIN_CHECK: {status} warns={len(found)}")
    return {"status": status, "warns": len(found), "kinds": sorted({k for k, _, _ in found}), "lines": lines}


def po_part(text):
    """The part of a report the PO reads: the whole text when it starts with <!-- dw: po-message -->, else the
    sections under a heading with 給 PO or PO 版 (other lines blanked so line numbers stay); '' when there is none."""
    if PO_MARK.match(text.lstrip("﻿")):
        return text
    keep, level = [], None
    for line in text.splitlines():
        head = HEADING.match(line)
        if head and level is not None and len(head.group(1)) <= level:
            level = None
        if level is None and PO_HEAD.match(line):
            level = len(PO_HEAD.match(line).group(1))
        keep.append(line if level is not None else "")
    return "\n".join(keep) if any(keep) else ""


def plain_notes(text, settings, where="", glossary_from=None):
    """The `WARN PLAIN_*` notes gate_check and release print for the PO part of a text; [] when there is none."""
    part = po_part(text)
    if not part.strip():
        return []
    glossary_path = find_glossary(glossary_from) if glossary_from else None
    glossary = read_glossary(glossary_path) if glossary_path else None
    result = plain_analyze(part, settings, glossary)
    prefix = f"{where}: " if where else ""
    return [f"WARN {line[len('~ WARN '):].split(' ', 1)[0]} {prefix}{line[len('~ WARN '):].split(' ', 1)[1]}"
            for line in result["lines"] if line.startswith("~ WARN ")]


# ------------------------------------------------------------------ main ----------------------------------------------
def nothing_checked(name, why, folder=None):
    """6.0.0 (KI-411): the last line and exit code 3 when nothing was looked at (_runtime.py): never a pass."""
    import importlib.util  # noqa: PLC0415
    spec = importlib.util.spec_from_file_location("dw_runtime", pathlib.Path(__file__).with_name("_runtime.py"))
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module.nothing_checked(name, why, folder)


def main(argv=None):
    sys.stdout.reconfigure(encoding="utf-8")  # before parse_args: --help prints during parsing
    p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    p.add_argument("files", nargs="*", help="files to check; - or none = stdin")
    p.add_argument("--config", help="director_work.json with a `language` block")
    p.add_argument("--lang", help="the target language tag (overrides the config), e.g. zh-Hant-TW, en, ja")
    p.add_argument("--po", action="store_true", help="the text is a reply or file for the PO (DW1: ERROR, exit 1)")
    p.add_argument("--min-ratio", type=float, help="override language.min_ratio")
    p.add_argument("--min-units", type=int, help="override language.min_units")
    p.add_argument("--backend", choices=("stdlib", "lingua"), default="stdlib")
    p.add_argument("--hook", choices=("prompt", "stop"), help="run as a hook: the hook's JSON input on stdin")
    p.add_argument("--state", help="--hook stop: the file that remembers replies already blocked once")
    p.add_argument("--plain", action="store_true", help="4.0.0 (P-PLAIN): plain-words reminders for the PO, exit 0")
    p.add_argument("--glossary", help="--plain / --vale-styles: the PO_GLOSSARY.md (default: found from the file up "
                                      "to the repo root)")
    p.add_argument("--keep-facts", metavar="BEFORE", help="--plain: the earlier text; numbers, dates, versions, codes "
                                                          "and file names it has must stay")
    p.add_argument("--vale-styles", metavar="DIR", help="write the Vale styles DIR/DWPlain/*.yml from the glossary")
    a = p.parse_args(argv)
    if a.vale_styles:
        if a.plain or a.hook or a.po or a.files or a.keep_facts:
            p.error("--vale-styles goes alone (with --glossary)")
        path = pathlib.Path(a.glossary) if a.glossary else find_glossary(".")
        if not path or not path.is_file():
            print(f"lang_check: no glossary ({a.glossary or 'PO_GLOSSARY.md not found; give --glossary'})")
            return 2
        for written in vale_styles(a.vale_styles, read_glossary(path)):
            print(f"wrote {written}")
        return 0
    if (a.glossary or a.keep_facts) and not a.plain:
        p.error("--glossary and --keep-facts go with --plain")
    if a.plain and (a.po or a.hook):
        p.error("--plain is a reminder on its own: not with --po or --hook")
    settings, problems = load_config(a.config) if a.config else (None, [])
    if a.config and not pathlib.Path(a.config).is_file():
        problems.append(f"{a.config}: no such file")
    if a.hook:
        if a.config and (settings is None or problems):
            return 0  # a hook never fails: a config without a usable language block means nothing to check
        settings = settings or default_settings(a.lang)
        if a.lang:
            settings["user"], settings["label"] = a.lang, label_of(a.lang)
        return hook(a.hook, settings, a.state, sys.stdin.buffer.read())
    if problems:
        for problem in problems:
            print(f"lang_check: {problem}")
        print("LANG_CHECK: INVALID config")
        return 2
    if settings is None:
        settings = default_settings(a.lang)
    elif a.lang:
        settings["user"], settings["label"] = a.lang, label_of(a.lang)
    if a.min_ratio is not None:
        if not 0 < a.min_ratio <= 1:
            p.error("--min-ratio: above 0 and at most 1")
        settings["min_ratio"] = a.min_ratio
    if a.min_units is not None:
        if a.min_units < 1:
            p.error("--min-units: at least 1")
        settings["min_units"] = a.min_units
    texts = []
    for name in a.files or ["-"]:
        try:
            raw = sys.stdin.buffer.read() if name == "-" else pathlib.Path(name).read_bytes()
            texts.append(raw.decode("utf-8-sig", errors="replace"))  # any text is checked; only a missing file is 2
        except OSError as error:
            print(f"lang_check: {name}: cannot read ({error.__class__.__name__})")
            print(f"{'PLAIN' if a.plain else 'LANG'}_CHECK: INVALID input")
            return 2
    if a.plain:
        return plain_main(a, settings, texts)
    code = 0
    if texts and not any(text.strip() for text in texts):
        return nothing_checked("LANG_CHECK", "units=0: the text is empty")
    for name, text in zip(a.files or ["-"], texts):
        result = analyze(text, settings, po=a.po, backend=a.backend)
        if len(texts) > 1:
            print(f"== {name}")
        for line in result["lines"]:
            print(line)
        code = max(code, result["exit"])
    return code


def plain_main(a, settings, texts):
    """--plain: the reminders of each text. Exit 0; 2 only for a --glossary or --keep-facts file that is not there."""
    names = a.files or ["-"]
    note = ""
    if a.glossary:
        glossary_path = pathlib.Path(a.glossary)
        if not glossary_path.is_file():
            print(f"lang_check: {a.glossary}: no such file")
            print("PLAIN_CHECK: INVALID glossary")
            return 2
    else:
        glossary_path = find_glossary(names[0] if names[0] != "-" else ".")
        if glossary_path is None:
            note = "~ NOTE PLAIN_TERM skipped: no PO_GLOSSARY.md here or above, up to the repo root (--glossary)"
    glossary = read_glossary(glossary_path) if glossary_path else None
    before = None
    if a.keep_facts:
        try:
            before = pathlib.Path(a.keep_facts).read_bytes().decode("utf-8-sig", errors="replace")
        except OSError as error:
            print(f"lang_check: {a.keep_facts}: cannot read ({error.__class__.__name__})")
            print("PLAIN_CHECK: INVALID input")
            return 2
    program = vale_program()
    if program is None:
        print("~ NOTE 未偵測到 Vale，改用內建檢查")
    else:
        print("~ NOTE 偵測到 Vale：代號和名詞以內建檢查為準，其他 Vale 提醒併在下面（標 Vale）")
    if settings.get("terms_note"):
        print(settings["terms_note"])
    for name, text in zip(names, texts):
        if len(texts) > 1:
            print(f"== {name}")
        for line in plain_analyze(text, settings, glossary, note, before, program)["lines"]:
            print(line)
    return 0


if __name__ == "__main__":
    sys.exit(main())

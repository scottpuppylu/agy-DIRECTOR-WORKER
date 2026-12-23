"""Rebuild an action log from Claude Code transcripts (DIRECTOR-WORK 2.2.1, 2.2.5), for a project that ran without the hook.

  python -I -X utf8 transcript_audit.py build --out FILE [--force] --transcript FILE.jsonl [--transcript ...]
  python -I -X utf8 transcript_audit.py build --out FILE [--force] --session ID [--project-dir DIR] [--root DIR]
                                         [--no-subagents]

The output has the format audit_log.py append (the PostToolUse hook) writes, built with the same code (audit_log.py's
summary, output_record, digest and canonical), so `audit_log.py verify` and `report_vs_audit.py` read it as they read a
hook log. One line per tool call that has a result in the transcript:
  session_id / agent_id    the transcript line's sessionId / agentId (agentId only in subagent transcripts)
  tool / tool_use_id       the assistant message's tool_use name / id
  input                    audit_log.summary(tool_use input): masked; 2.2.5: whole (no 500-character cut). With
                           --input-limit N it is cut at N characters like the hook's, and a cut line gets
                           "input_cut": true (已截斷) so report_vs_audit.py matches that call on its first part only
  kind / result.status     the user message's tool_result: is_error -> failure / error (interrupted when it is the
                           user's interrupt message); else result / ok (interrupted when toolUseResult says so)
  result.sha256 / length   audit_log.output_record of toolUseResult (when the line holds one tool_result) or of the
                           tool_result content; NOT comparable with a hook log's hash (the hook sees tool_response)
  duration_ms              null (the transcript does not time the tool)
  ts                       the tool_result line's timestamp, as YYYY-MM-DDTHH:MM:SS.mmm+00:00
Lines are sorted by ts (ties in reading order) and chained from seq 1. Line 1 is kind=rebuild with a `source` field
(by, version, transcripts with name / sha256 / lines / bytes, lines, no_result, duplicates, no_time) so a rebuilt log is never
taken for one the hook wrote while the agent worked. Only `assistant` / `user` lines are read (the api-request copies
of the same blocks are not). A tool_use with no result (still running, cut transcript) is not written and is counted
as no_result; a tool_use_id seen again is counted as duplicates (the first one is kept); a result whose time cannot be
read is counted as no_time. hook_guard decision lines cannot be rebuilt.

--transcript also reads <stem>/subagents/*.jsonl beside each file unless --no-subagents. --session ID reads
<root>/<project-dir>/ID.jsonl, where <project-dir> is --project-dir (default: the current folder) with every character
other than A-Z a-z 0-9 turned into "-" (as usage_report.py) and <root> is ~/.claude/projects.

--out must not exist unless --force; the file is written to a temporary name and moved into place. Prints
`TRANSCRIPT_AUDIT file=... lines=n sessions=n no_result=n duplicates=n no_time=n` and the `AUDIT_HEAD` line of the new
log. Exit 0 written, 1 refused (--out exists) or not written, 2 cannot run (no transcript, no tool call, bad
arguments). Reads the transcripts only; writes only --out. Standard library only.

Blind audit (5.0.0, KI-172): after a blind review, prove the reviewer stayed blind:
  python -I -X utf8 transcript_audit.py blind --pack PACK --transcript REVIEWER.jsonl [--transcript ...]
                                         [--reader MODULE]
Every tool call in the reviewer's transcript must be Read, Glob or Grep, and every path it names (file_path, path,
notebook_path; a relative one is taken from the line's cwd) must be inside PACK; a Glob / Grep without a path searches
the reviewer's folder, which must be PACK. One line per call that is not (`OUTSIDE <tool> <what>`), then
`BLIND_AUDIT: PASS|FAIL calls=n outside=n tools=<names>`; exit 0 PASS, 1 FAIL, 2 no tool call or unreadable. A review
whose audit is not PASS is REVIEW_INVALID (gate_check --verdict needs this line). 5.0.0 KI-239: the calls are read with
transcript_reader.py (S4); --reader MODULE (a .py file, or a name looked up as tools/<name>.py) reads another platform's
transcript: the module's TOOL_MAP turns its tool names into Read / Glob / Grep (the lines name the platform's own tool)
and its PATH_FIELDS replace file_path / path / notebook_path. A reader that cannot be loaded or has no read_messages:
`BLIND_AUDIT: NOT_RUN reader ...`, exit 2. A call without an id is counted on its own (before, only the first was).

Limits: the transcript format is Claude Code's own and not documented; when its field names change this finds no tool
call and exits 2. A rebuilt log shows what the transcript holds; it cannot prove nothing else was done (a transcript
can be edited), so a hook log with AUDIT_HEAD anchors stays the stronger evidence.
"""
import argparse
import datetime
import hashlib
import importlib.util
import json
import os
import pathlib
import re
import sys

VERSION = "2.2.5"
INTERRUPT = "[Request interrupted by user"


class CannotRun(Exception):
    pass


def load_audit():
    spec = importlib.util.spec_from_file_location("audit_log", pathlib.Path(__file__).with_name("audit_log.py"))
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def load_transcript_reader():
    """5.0.0 S4 (KI-239): transcript_reader.py beside this file."""
    spec = importlib.util.spec_from_file_location("dw_transcript_reader", pathlib.Path(__file__).with_name(
        "transcript_reader.py"))
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def load_common():
    spec = importlib.util.spec_from_file_location("dw_common", pathlib.Path(__file__).with_name("_common.py"))
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def project_dir_name(path):
    return re.sub(r"[^A-Za-z0-9]", "-", str(pathlib.Path(path).resolve()))


def find_transcripts(a):
    """The transcript files to read, main files first, each followed by its subagent files."""
    if a.session:
        if not re.fullmatch(r"[A-Za-z0-9_-]+", a.session):
            raise CannotRun(f"--session {a.session!r}: only letters, digits, _ and -")
        mains = [pathlib.Path(a.root) / project_dir_name(a.project_dir or ".") / f"{a.session}.jsonl"]
    else:
        mains = [pathlib.Path(p) for p in a.transcript]
    files = []
    for main in mains:
        if not main.is_file():
            raise CannotRun(f"no transcript {main}")
        files.append(main)
        if not a.no_subagents:
            files += sorted((main.parent / main.stem / "subagents").glob("*.jsonl"))
    return files


def utc_ms(value):
    """A transcript timestamp as the hook writes ts (UTC, milliseconds, +00:00); None when it cannot be read."""
    if not isinstance(value, str):
        return None
    try:
        moment = datetime.datetime.fromisoformat(value[:-1] + "+00:00" if value.endswith("Z") else value)
    except ValueError:
        return None
    if moment.tzinfo is None:
        return None
    return moment.astimezone(datetime.timezone.utc).isoformat(timespec="milliseconds")


def blocks(line, kind):
    message = line.get("message")
    content = message.get("content") if isinstance(message, dict) else None
    return [b for b in content if isinstance(b, dict) and b.get("type") == kind] if isinstance(content, list) else []


def text_word(line, key):
    return line[key] if isinstance(line.get(key), str) else None


def content_text(content):
    if isinstance(content, str):
        return content
    if isinstance(content, list):
        return "".join(b.get("text", "") for b in content if isinstance(b, dict) and isinstance(b.get("text"), str))
    return ""


def read_calls(files, keep=None):
    """(calls in reading order, results by tool_use_id, counts, transcript records). KEEP(result): what is kept of a result, made at once:
    all the answers of the tools of one conversation do not fit in memory (6.0.0, KI-427)."""
    calls, results, counts, sources = {}, {}, {"duplicates": 0, "bad_lines": 0}, []
    order = 0
    for path in files:
        sha, size, nlines = hashlib.sha256(), 0, 0
        with open(path, "rb") as fh:  # line by line: a long session's transcript can be hundreds of MB
            for raw in fh:
                sha.update(raw)
                size += len(raw)
                nlines += 1
                line = parse(raw, counts)
                if line is not None:
                    order = take(line, order, calls, results, counts, keep)
        sources.append({"name": path.name, "sha256": sha.hexdigest(), "lines": nlines, "bytes": size})  # 3.0.0 (C9)
    return calls, results, counts, sources


def parse(raw, counts):
    """The transcript line as a dict, or None (blank, not JSON: counted as bad_lines, or not a dict)."""
    if not raw.strip():
        return None
    try:
        line = json.loads(raw.decode("utf-8", errors="replace"))
    except ValueError:
        counts["bad_lines"] += 1
        return None
    return line if isinstance(line, dict) else None


def take(line, order, calls, results, counts, keep=None):
    """Record the tool_use / tool_result blocks of one assistant / user line (the api-request copies of the same
    blocks are other line types and are skipped); returns the reading order reached."""
    if line.get("type") == "assistant":
        if any(isinstance(b.get("text"), str) and b["text"].strip() for b in blocks(line, "text")):
            # 3.0.0 B17: where the agent wrote text (reading order reached), for loop_guard's retry rule
            counts.setdefault("texts", []).append((order, text_word(line, "sessionId"), text_word(line, "agentId")))
        for use in blocks(line, "tool_use"):
            key = use.get("id")
            if not isinstance(key, str) or not isinstance(use.get("name"), str):
                continue
            if key in calls:
                counts["duplicates"] += 1
                continue
            order += 1
            calls[key] = {"order": order, "tool": use["name"], "input": use.get("input"),
                          "session_id": text_word(line, "sessionId"), "agent_id": text_word(line, "agentId"),
                          "ts": utc_ms(line.get("timestamp"))}
    elif line.get("type") == "user":
        found = blocks(line, "tool_result")
        single = len(found) == 1 and "toolUseResult" in line
        for result in found:
            key = result.get("tool_use_id")
            if not isinstance(key, str):
                continue
            if key in results:
                counts["duplicates"] += 1
                continue
            order += 1
            results[key] = {"order": order, "ts": utc_ms(line.get("timestamp")), "is_error": result.get("is_error") is True,
                            "content": result.get("content"), "has_structured": single,
                            "structured": line["toolUseResult"] if single else None}
            results[key] = keep(results[key]) if keep else results[key]
    return order


class CutAudit:
    """2.2.5: audit_log whose summary() keeps the whole input (limit None) or cuts it at limit characters."""

    def __init__(self, audit, limit):
        self.audit, self.limit = audit, limit

    def summary(self, tool_input):
        return self.audit.summary(tool_input, self.limit)

    def __getattr__(self, name):
        return getattr(self.audit, name)


def record_of(audit, result):
    """(kind, the record of the output) of one result, as the hook writes them."""
    if result["is_error"]:
        text = content_text(result["content"])
        return "failure", audit.output_record("interrupted" if text.startswith(INTERRUPT) else "error", text)
    output = result["structured"] if result["has_structured"] else result["content"]
    interrupted = isinstance(output, dict) and output.get("interrupted") is True
    return "result", audit.output_record("interrupted" if interrupted else "ok", output)


def entry_of(audit, call, result):
    kind, record = result["record"]
    return {"ts": result["ts"], "session_id": call["session_id"], "agent_id": call["agent_id"], "tool": call["tool"],
            "tool_use_id": None, "input": audit.summary(call["input"]), "kind": kind, "result": record,
            "duration_ms": None}


def build(a):
    plain = load_audit()
    limit = getattr(a, "input_limit", 0) or None  # 2.2.5: 0 / None = keep each input whole
    audit = CutAudit(plain, limit)
    files = find_transcripts(a)
    out = pathlib.Path(a.out)
    if out.exists() and not a.force:
        print(f"REFUSED {out} exists; pick a new --out or add --force")
        return 1
    calls, results, counts, sources = read_calls(files, lambda r: {"ts": r["ts"], "order": r["order"], "record": record_of(audit, r)})
    if not calls:
        raise CannotRun(f"no tool call found in {len(files)} transcript file(s) (has the transcript format changed?)")
    rows, no_result, no_time = [], 0, 0
    for key, call in calls.items():
        result = results.get(key)
        if result is None:
            no_result += 1
            continue
        if result["ts"] is None:
            no_time += 1
            continue
        entry = entry_of(audit, call, result)
        if limit is not None and entry["input"] != plain.summary(call["input"], None):
            entry["input_cut"] = True  # 2.2.5: marked, so the reader matches this call on its first part (已截斷)
        entry["tool_use_id"] = key
        rows.append((entry["ts"], result["order"], entry))
    rows.sort(key=lambda row: (row[0], row[1]))
    source = {"by": "transcript_audit.py", "version": VERSION, "transcripts": sources, "lines": len(rows),
              "no_result": no_result, "duplicates": counts["duplicates"], "no_time": no_time,
              "bad_lines": counts["bad_lines"], "input_limit": limit}
    now = datetime.datetime.now(datetime.timezone.utc).isoformat(timespec="milliseconds")
    first = {"ts": now, "session_id": None, "agent_id": None, "tool": None, "tool_use_id": None, "input": "",
             "kind": "rebuild", "result": {"status": "rebuilt"}, "duration_ms": None, "source": source}
    prev, lines = audit.GENESIS, []
    for seq, entry in enumerate([first] + [row[2] for row in rows], 1):
        entry = dict(entry, seq=seq, prev=prev)
        entry["hash"] = audit.digest(entry)
        prev = entry["hash"]
        lines.append(audit.canonical(entry) + "\n")
    out.parent.mkdir(parents=True, exist_ok=True)
    try:
        load_common().write_text_atomic(out, "".join(lines))  # 3.0.0 G1: temp, fsync, replace, temp removed on failure
    except OSError as error:
        print(f"NOT_WRITTEN {out}: {error}")
        return 1
    sessions = {row[2]["session_id"] for row in rows}
    shown = out.resolve().as_posix()
    print(f"TRANSCRIPT_AUDIT file={shown} lines={len(rows)} sessions={len(sessions)} no_result={no_result} "
          f"duplicates={counts['duplicates']} no_time={no_time}")
    print(f"AUDIT_HEAD file={shown} seq={len(lines)} sha={prev}")
    return 0


BLIND_TOOLS = ("Read", "Glob", "Grep")


def inside_pack(value, base, pack):
    """5.0.1 (KI-280): both sides through realpath, so a Windows short name (RUNNER~1) and its long name
    (runneradmin) are one folder; abspath kept the short name while the pack was resolved to the long
    one, so every read inside the pack was called OUTSIDE."""
    path = pathlib.Path(value)
    full = os.path.normcase(os.path.realpath(path if path.is_absolute() else pathlib.Path(base) / path))
    root = os.path.normcase(os.path.realpath(str(pack)))
    return full == root or full.startswith(root.rstrip("\\/") + os.sep)


def blind(a):
    """5.0.0 (KI-172): (exit code) of the blind audit of a reviewer's transcript. KI-239: the tool calls come from
    transcript_reader (S4), the Claude format by default or a platform reader (--reader): its TOOL_MAP turns its tool
    names into Read / Glob / Grep, its PATH_FIELDS name the input fields holding a path."""
    pack = pathlib.Path(a.pack).resolve()
    reader_module = load_transcript_reader()
    try:
        reader = reader_module.load_reader(a.reader)
    except reader_module.ReaderError as error:
        print(f"BLIND_AUDIT: NOT_RUN {error}")
        return 2
    fields = reader_module.path_fields(reader)
    seen, outside, tools = set(), [], set()
    for number, name in enumerate(a.transcript):
        for call in reader_module.iter_tool_calls(pathlib.Path(name), reader):
            meta = call.get("meta") if isinstance(call.get("meta"), dict) else {}
            key = meta.get("id") if meta.get("id") is not None else (number, meta.get("seq"), len(seen))
            if key in seen:
                continue
            seen.add(key)
            tool, shown = str(call.get("name")), str(meta.get("tool") or call.get("name"))
            tools.add(shown)
            base = meta.get("cwd") if isinstance(meta.get("cwd"), str) else str(pack)
            given = call.get("input") if isinstance(call.get("input"), dict) else {}
            if tool not in BLIND_TOOLS:
                outside.append(f"OUTSIDE {shown} (only Read, Glob and Grep keep a review blind)")
                continue
            paths = [given[k] for k in fields if isinstance(given.get(k), str)]
            for value in paths or ([] if tool == "Read" else [base]):
                if not inside_pack(value, base, pack):
                    outside.append(f"OUTSIDE {shown} {pathlib.Path(value).as_posix()}")
    for line in outside:
        print(line)
    if not seen:
        print("BLIND_AUDIT: NOT_RUN no tool call in the transcript")
        return 2
    print(f"BLIND_AUDIT: {'FAIL' if outside else 'PASS'} calls={len(seen)} outside={len(outside)} "
          f"tools={','.join(sorted(tools))}")
    return 1 if outside else 0


def main(argv=None):
    sys.stdout.reconfigure(encoding="utf-8")  # before parse_args: --help prints during parsing
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    sub = ap.add_subparsers(dest="cmd", required=True)
    p = sub.add_parser("build", help="write a hook-format log from transcripts")
    p.add_argument("--out", required=True, help="the log to write (refused when it exists, unless --force)")
    p.add_argument("--force", action="store_true", help="replace an existing --out")
    group = p.add_mutually_exclusive_group(required=True)
    group.add_argument("--transcript", action="append", help="a transcript .jsonl (may be repeated)")
    group.add_argument("--session", help="a session ID, looked up under --root/<project-dir>/")
    p.add_argument("--project-dir", help="with --session: the project's start folder (default: the current folder)")
    p.add_argument("--root", default=str(pathlib.Path.home() / ".claude" / "projects"),
                   help="with --session: the projects root (default ~/.claude/projects)")
    p.add_argument("--no-subagents", action="store_true", help="do not read <stem>/subagents/*.jsonl")
    p.add_argument("--input-limit", type=int, default=0,
                   help="2.2.5: cut each input at this many characters (default 0: keep it whole); a cut line is "
                        "marked input_cut")
    b = sub.add_parser("blind", help="5.0.0: check a blind reviewer used only Read / Glob / Grep inside the pack")
    b.add_argument("--pack", required=True, help="the review pack folder the reviewer was given")
    b.add_argument("--transcript", action="append", required=True, help="the reviewer's transcript .jsonl (repeatable)")
    b.add_argument("--reader", help="5.0.0 KI-239: a platform transcript reader (a .py file or a name, see "
                                    "transcript_reader.py); default: the Claude Code format")
    a = ap.parse_args(argv)
    sys.stdout.reconfigure(encoding="utf-8")
    if a.cmd == "blind":
        try:
            return blind(a)
        except (OSError, ValueError) as error:  # KI-239: ValueError: a transcript that is not UTF-8
            print(f"BLIND_AUDIT: NOT_RUN {type(error).__name__}: {error}")
            return 2
    if a.input_limit < 0:
        print("NOT_RUN --input-limit must be 0 (no cut) or more")
        return 2
    try:
        return build(a)
    except CannotRun as error:
        print(f"NOT_RUN {error}")
        return 2
    except OSError as error:
        print(f"NOT_RUN {error}")
        return 2


if __name__ == "__main__":
    sys.exit(main())

#!/usr/bin/env python3
"""Antigravity transcript reader for the base tools/transcript_reader.py (DIRECTOR-WORK 5.0.0 C4V KI-190, agy).

The base quota_report.py reads another platform's transcripts through a reader module that gives usage_calls(source):
  python -B -I -X utf8 <DW>/tools/quota_report.py --reader <DW>/adapters/antigravity/agy_reader.py \
      --transcript <~/.gemini/antigravity/brain/<conversation id>> [--since ...] [--until ...]
An Antigravity transcript is one JSON step per line (step_index, type, source, status, created_at, content, model,
input_tokens, cache_read_tokens, output_tokens, tool_calls [{name, args}]):
  read_messages(source)  USER_INPUT -> user / text; PLANNER_RESPONSE -> assistant / text (its content, when any);
                         GENERIC -> tool / tool_result; the others -> system / system
  tool_calls(source)     the tool_calls of each PLANNER_RESPONSE, args unwrapped ("\"x\"" -> x), names as written
  usage_calls(source)    one call per PLANNER_RESPONSE step: input_tokens = the uncached input, cache_read_tokens ->
                         cache_read_input_tokens, output_tokens; Antigravity reports no cache writes (0)
  TOOL_MAP               Antigravity tool names -> the base names (run_command -> Bash / PowerShell, ...)
A step written twice (transcript.jsonl and transcript_full.jsonl, or an update of the same step) counts once: the call
id is <transcript folder>:step-<step_index>, and the last line of a step wins. A step without a number in a usage field
counts 0 there and the base report says PARTIAL (never a made-up number). Standard library only; reads, writes nothing.
"""
import importlib.util
import json
import os
import pathlib

HERE = pathlib.Path(__file__).resolve().parent
TOOL_MAP = {
    "run_command": "PowerShell" if os.name == "nt" else "Bash",
    "view_file": "Read", "read_file": "Read", "list_dir": "Glob", "find_by_name": "Glob", "grep_search": "Grep",
    "write_to_file": "Write", "write_file": "Write",
    "replace_file_content": "Edit", "multi_replace_file_content": "Edit", "edit_file": "Edit",
    "send_message": "SendMessage", "read_url_content": "WebFetch", "search_web": "WebSearch",
}
PATH_FIELDS = ("file_path", "path", "AbsolutePath", "TargetFile", "Path", "SearchPath", "DirectoryPath")
USAGE = (("input_tokens", "input_tokens"), ("cache_read_tokens", "cache_read_input_tokens"),
         ("output_tokens", "output_tokens"))


def _unwrap(value):
    """Antigravity keeps string args JSON-quoted ("\"x\""): the plain value."""
    if isinstance(value, str) and len(value) >= 2 and value[0] == value[-1] == '"':
        try:
            inner = json.loads(value)
        except ValueError:
            return value
        return inner if isinstance(inner, str) else value
    return value


def _args(call):
    raw = call.get("args") if isinstance(call.get("args"), dict) else call.get("arguments")
    if isinstance(raw, str):
        try:
            raw = json.loads(raw)
        except ValueError:
            raw = {}
    return {k: _unwrap(v) for k, v in raw.items()} if isinstance(raw, dict) else {}


def _common():
    spec = importlib.util.spec_from_file_location("_agy_reader_common", HERE / "agy_common.py")
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def _steps(source):
    """(seq, step) in order, one per step_index (the last line of a step wins, at its first place). A file is read one step at a time
    (6.0.0, KI-427)."""
    if isinstance(source, (list, tuple)):
        rows = [row for row in source if isinstance(row, dict)]
    elif isinstance(source, bytes) or isinstance(source, str) and "\n" in source:
        text = source.decode("utf-8-sig") if isinstance(source, bytes) else source
        rows = []
        for raw in text.splitlines():
            try:
                row = json.loads(raw)
            except ValueError:
                continue
            if isinstance(row, dict):
                rows.append(row)
    else:
        rows = _common().HostSteps(source, whole=False)
    last, seq = {}, 0
    for spot, row in enumerate(rows):
        if row:
            key = row.get("step_index", f"line-{seq}")
            last[key] = (last[key][0] if key in last else seq, spot)
            seq += 1
    for seq, spot in last.values():
        yield seq, rows[spot]


def _base_input(name, args):
    """The input in the base field names, so the base sorts it (a shell command, a file path) as for Claude Code."""
    low, out = str(name).lower(), dict(args)
    if low == "run_command":
        out["command"] = args.get("CommandLine", args.get("command", ""))
        if "Cwd" in args:
            out["cwd"] = args["Cwd"]
    for key in PATH_FIELDS[1:]:
        if "file_path" not in out and isinstance(args.get(key), str):
            out["file_path"] = args[key]
    return out


def _folder(source):
    if isinstance(source, (str, pathlib.PurePath)) and "\n" not in str(source):
        return pathlib.Path(source).parent.name
    return "-"


def read_messages(source):
    out = []
    for seq, step in _steps(source):
        kind = str(step.get("type") or "")
        text = step.get("content") if isinstance(step.get("content"), str) else ""
        meta = {"seq": seq, "step_index": step.get("step_index")}
        if kind == "USER_INPUT":
            out.append({"role": "user", "content": text, "timestamp": step.get("created_at"), "kind": "text",
                        "meta": dict(meta, host=step.get("source") not in (None, "USER_EXPLICIT"))})
        elif kind == "PLANNER_RESPONSE":
            if text.strip():
                out.append({"role": "assistant", "content": text, "timestamp": step.get("created_at"), "kind": "text",
                            "meta": meta})
        elif kind == "GENERIC":
            out.append({"role": "tool", "content": text, "timestamp": step.get("created_at"), "kind": "tool_result",
                        "meta": meta})
        else:
            out.append({"role": "system", "content": text, "timestamp": step.get("created_at"), "kind": "system",
                        "meta": meta})
    return out


def is_user(msg):
    return (isinstance(msg, dict) and msg.get("role") == "user" and msg.get("kind") == "text"
            and not (msg.get("meta") or {}).get("host") and bool(str(msg.get("content") or "").strip()))


def tool_calls(source):
    out = []
    for seq, step in _steps(source):
        if step.get("type") != "PLANNER_RESPONSE":
            continue
        for call in step.get("tool_calls") or []:
            if isinstance(call, dict) and call.get("name"):
                out.append({"name": str(call["name"]), "input": _base_input(call["name"], _args(call)),
                            "timestamp": step.get("created_at"),
                            "meta": {"seq": seq, "step_index": step.get("step_index")}})
    return out


def usage_calls(source):
    folder, out = _folder(source), []
    for seq, step in _steps(source):
        if step.get("type") != "PLANNER_RESPONSE":
            continue
        usage = {"cache_creation_input_tokens": 0}
        for ours, base in USAGE:
            usage[base] = step.get(ours, 0)  # the base counts a non-number as 0 and says PARTIAL
        tools = [{"name": str(call["name"]), "input": _base_input(call["name"], _args(call))}
                 for call in step.get("tool_calls") or []
                 if isinstance(call, dict) and call.get("name")]
        out.append({"id": f"{folder}:step-{step.get('step_index', seq)}", "timestamp": step.get("created_at"),
                    "model": step.get("model") if isinstance(step.get("model"), str) else None, "usage": usage,
                    "tools": tools, "meta": {"seq": seq, "sidechain": False}})
    return out

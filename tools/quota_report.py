"""Where the quota went (DIRECTOR-WORK 5.0.0, KI-190). Prints numbers only: no message text, no file path.

  quota_report.py [--all | --project-dir NAME ...] [--root DIR] [--since YYYY-MM-DD] [--until YYYY-MM-DD] [--json]
  quota_report.py --transcript PATH ... [--reader MODULE] [--since ...] [--until ...] [--json]

One report of the model calls in a date range, split five ways:
  - by project (the transcript folder: a Claude Code project folder, or the folder a --transcript file is in);
  - main conversation or subagent (a subagent transcript, or a call the reader marks as a side chain), with the
    context size per call of each and the context a subagent starts with;
  - by model;
  - the context size per call (median, 90th percentile, largest);
  - what the calls chose to do: usage_mix.py's five groups (讀和查 / 協調 / 看圖與審查 / 實際動手 / 等待), and apart
    from them the calls that ran tests (pytest, selftest, regress_all, npm test, go test, ...) and those that waited.
Each call's cost is in quota-equivalent units (usage_mix.py's weights: input 1, cache write 1.25, cache read 0.1,
output 5 per token); a call that chose several tools splits its cost equally over them. One message id is counted once,
also when a forked or resumed session repeats it.

The range is local dates, both ends included: --since 2026-12-01 --until 2026-12-07 is those seven days by this
computer's clock; the default is the last 7 days up to today. Two runs, one before a release and one after, compare
what R-01 reviews or R-08 CI cost then and now (L0 KI-143); judging the numbers is the director's work, not this tool's.

Transcripts are read through tools/transcript_reader.py: Claude Code by default (~/.claude/projects/<project>/...,
subagent transcripts included); another platform with --reader MODULE --transcript PATH, when its reader gives
usage_calls(source) (a reader without it: exit 2, never a measured 0). No OpenTelemetry gen_ai.* names (L0-144): for
telemetry, use the platform's own export.

Exit 0 a report; 1 NO_DATA (no model call in the range: not a measured 0); 2 a reader or argument that cannot be used.
The transcript format is not an official interface; a usage value that is not a non-negative number counts as 0 and
the report says PARTIAL. Standard library only; reads transcripts, writes nothing (except --json-out).
"""
import argparse
import collections
import datetime
import importlib.util
import json
import os
import pathlib
import re
import statistics
import sys

TEST_RUN = re.compile(r"\b(pytest|unittest|selftest|regress_all|nose2|tox|jest|vitest|mocha|ctest)\b"
                      r"|\b(npm|pnpm|yarn)\s+(run\s+)?test\b|\b(go|cargo|dotnet|swift)\s+test\b|\bgradlew?\s+test\b"
                      r"|\bmvn\s+(\S+\s+)*test\b", re.I)
SHELLS = ("Bash", "PowerShell")


def sibling(name):
    spec = importlib.util.spec_from_file_location(f"dw_{name}", pathlib.Path(__file__).with_name(f"{name}.py"))
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def local_day(text, end=False):
    """The local start of the day YYYY-MM-DD (end: of the day after), as an aware datetime. ValueError otherwise."""
    if not re.fullmatch(r"\d{4}-\d{2}-\d{2}", text or ""):
        raise ValueError(f"{text!r}: give a date as YYYY-MM-DD")
    day = datetime.datetime.strptime(text, "%Y-%m-%d") + datetime.timedelta(days=1 if end else 0)
    return day.astimezone()


def when(call):
    try:
        moment = datetime.datetime.fromisoformat(str(call.get("timestamp")).replace("Z", "+00:00"))
    except ValueError:
        return None
    return moment if moment.tzinfo else moment.astimezone()


def transcripts(args, mix):
    """[(path, project, is subagent file)] for the arguments."""
    if args.transcript:
        found = []
        for given in args.transcript:
            path = pathlib.Path(given)
            files = sorted(p for p in path.rglob("*") if p.suffix in (".jsonl", ".json")) if path.is_dir() else [path]
            for file in files:
                parts = file.parts
                project = parts[parts.index("subagents") - 2] if "subagents" in parts[:-1] and \
                    parts.index("subagents") >= 2 else file.parent.name
                found.append((file, project, "subagents" in parts[:-1]))
        return found
    root = pathlib.Path(args.root)
    dirs = None if args.all else (args.project_dir or [mix.project_dir_name(os.getcwd())])
    return [(path, path.relative_to(root).parts[0] if root in path.parents else path.parent.name, sub)
            for path, _sid, sub in mix.transcript_files(root, dirs)]


def collect(args):
    """(calls, files read, partial fields). A call: project, agent, model, ctx, eq, shares {category: eq}."""
    reader_mod, mix = sibling("transcript_reader"), sibling("usage_mix")
    reader = reader_mod.load_reader(args.reader)
    pats, groups = mix.load_patterns(None)
    since, until = local_day(args.since), local_day(args.until, end=True)
    seen, calls, files, partial = set(), [], 0, set()
    for path, project, sub in transcripts(args, mix):
        if os.path.getmtime(path) < since.timestamp():
            continue
        try:
            found = reader_mod.usage_calls(path, reader)
        except (OSError, UnicodeDecodeError, ValueError):
            continue
        files += 1
        first = True
        for call in found:
            moment = when(call)
            if moment is None or not since <= moment < until or call.get("id") in seen:
                continue
            seen.add(call.get("id"))
            usage = call["usage"]
            partial.update(call["meta"].get("partial") or [])
            ctx = usage["input_tokens"] + usage["cache_creation_input_tokens"] + usage["cache_read_input_tokens"]
            eq = sum(usage[k] * w for k, w in mix.WEIGHTS.items())
            tools = call["tools"] or [None]
            shares = collections.Counter()
            for tool in tools:
                fine = mix.classify(tool["name"], tool["input"], pats) if tool else "text_reply"
                shares["group:" + groups.get(fine, "協調")] += eq / len(tools)
                if tool and tool["name"] in SHELLS and TEST_RUN.search(str(tool["input"].get("command", ""))):
                    shares["tests"] += eq / len(tools)
            agent = "subagent" if sub or call["meta"].get("sidechain") else "main"
            calls.append({"project": project, "agent": agent, "model": str(call.get("model") or "unknown"),
                          "ctx": ctx, "eq": eq, "shares": shares, "start": sub and first})
            first = False
    return calls, files, sorted(partial)


def quantile(values, q):
    values = sorted(values)
    return values[min(len(values) - 1, int(len(values) * q))] if values else None


def summarize(calls, mix):
    total = sum(c["eq"] for c in calls) or 1.0

    def part(rows):
        eq = sum(c["eq"] for c in rows)
        return {"calls": len(rows), "quota": round(eq), "share": round(eq / total, 4)}

    def by(key):
        keys = sorted({c[key] for c in calls}, key=lambda k: -sum(c["eq"] for c in calls if c[key] == k))
        return {k: part([c for c in calls if c[key] == k]) for k in keys}

    agents = by("agent")
    for name, row in agents.items():
        ctx = [c["ctx"] for c in calls if c["agent"] == name]
        row.update(ctx_median=round(statistics.median(ctx)), ctx_p90=quantile(ctx, 0.9))
    starts = [c["ctx"] for c in calls if c["start"]]
    if "subagent" in agents and starts:
        agents["subagent"]["start_ctx_median"] = round(statistics.median(starts))
    ctx = [c["ctx"] for c in calls]
    shares = collections.Counter()
    for c in calls:
        shares.update(c["shares"])
    counts = {key: sum(1 for c in calls if c["shares"].get(key)) for key in ("tests", "group:等待")}
    return {"calls": len(calls), "quota": round(sum(c["eq"] for c in calls)), "by_project": by("project"),
            "by_agent": agents, "by_model": by("model"),
            "context": {"median": round(statistics.median(ctx)), "p90": quantile(ctx, 0.9), "max": max(ctx)},
            "groups": {g: round(shares.get("group:" + g, 0) / total, 4) for g in mix.GROUPS},
            "tests": {"calls": counts["tests"], "share": round(shares.get("tests", 0) / total, 4)},
            "waiting": {"calls": counts["group:等待"], "share": round(shares.get("group:等待", 0) / total, 4)}}


def k(n):
    return "-" if n is None else f"{n / 1000:.0f}K" if n >= 1000 else str(n)


def p(x):
    return f"{x * 100:.1f}%"


def render(res):
    out = [f"QUOTA_REPORT {res['range']['since']}..{res['range']['until']}（本機日期，兩端都算） 呼叫 {res['calls']} 次，"
           f"額度當量 {res['quota']:,}（每 token：輸入 1、寫快取 1.25、讀快取 0.1、輸出 5）"]
    out.append("依專案：")
    out += [f"  {name}  {p(row['share'])}  呼叫 {row['calls']}" for name, row in res["by_project"].items()]
    out.append("主對話／子代理：")
    for name, row in res["by_agent"].items():
        out.append(f"  {'主對話' if name == 'main' else '子代理'}  {p(row['share'])}  呼叫 {row['calls']}  每次上下文中位數 "
                   f"{k(row['ctx_median'])}、九成在 {k(row['ctx_p90'])} 以下"
                   + (f"；子代理起始上下文中位數 {k(row['start_ctx_median'])}" if "start_ctx_median" in row else ""))
    out.append("依模型：")
    out += [f"  {name}  {p(row['share'])}  呼叫 {row['calls']}" for name, row in res["by_model"].items()]
    c = res["context"]
    out.append(f"每次呼叫的上下文：中位數 {k(c['median'])}，九成在 {k(c['p90'])} 以下，最大 {k(c['max'])}")
    out.append("花在哪（照工具和指令的名字分，是估計）：" + "、".join(f"{g} {p(s)}" for g, s in res["groups"].items()))
    out.append(f"  其中跑測試 {p(res['tests']['share'])}（{res['tests']['calls']} 次呼叫）；等待 "
               f"{p(res['waiting']['share'])}（{res['waiting']['calls']} 次呼叫）")
    if res["partial"]:
        out.append(f"PARTIAL usage: {', '.join(res['partial'])} 有不是數字的值，算成 0；總數是下限")
    out.append(f"RESULT: OK files={res['files']} calls={res['calls']}")
    return "\n".join(out)


def main(argv=None):
    if hasattr(sys.stdout, "reconfigure"):  # before --help prints (test_help_any_console_230)
        sys.stdout.reconfigure(encoding="utf-8")
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--root", default=str(pathlib.Path.home() / ".claude" / "projects"),
                    help="Claude Code projects folder (default ~/.claude/projects)")
    ap.add_argument("--project-dir", action="append", default=[], help="a project folder name under --root (repeatable)")
    ap.add_argument("--all", action="store_true", help="every project under --root")
    ap.add_argument("--transcript", action="append", default=[], help="a transcript file or folder (repeatable)")
    ap.add_argument("--reader", help="platform reader module (see transcript_reader.py); default Claude Code")
    today = datetime.date.today()
    ap.add_argument("--since", default=(today - datetime.timedelta(days=6)).isoformat(), help="YYYY-MM-DD, local")
    ap.add_argument("--until", default=today.isoformat(), help="YYYY-MM-DD, local, included")
    ap.add_argument("--json", action="store_true", help="print JSON instead of text")
    ap.add_argument("--json-out", help="also write the JSON to this file")
    a = ap.parse_args(argv)
    mix = sibling("usage_mix")
    try:
        if local_day(a.until, end=True) <= local_day(a.since):
            raise ValueError(f"--until {a.until} is before --since {a.since}")
        calls, files, partial = collect(a)
    except ValueError as error:
        print(f"INVALID: {error}")
        return 2
    except Exception as error:  # ReaderError and a reader that fails: refused, never a crash or a 0
        if type(error).__name__ != "ReaderError":
            error = f"reader failed: {type(error).__name__}: {error}"
        print(f"INVALID: {error}")
        return 2
    if not calls:
        print(f"NO_DATA: no model call from {a.since} to {a.until} (files read: {files}); this is not a measured 0")
        return 1
    res = summarize(calls, mix)
    res.update(schema="dw-quota-report/1", range={"since": a.since, "until": a.until, "clock": "local"},
               weights=mix.WEIGHTS, files=files, partial=partial)
    if a.json_out:
        pathlib.Path(a.json_out).write_text(json.dumps(res, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    print(json.dumps(res, ensure_ascii=False, indent=2) if a.json else render(res))
    return 0


if __name__ == "__main__":
    sys.exit(main())

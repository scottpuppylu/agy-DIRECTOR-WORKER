"""6.0.0 KI-476: usage_mix.py says how many subagents took tools along that they never used."""


def b20_agents(folder, rows):
    """Subagent transcripts: (name, kind, tools it used, calls)."""
    place = folder / "proj" / "s1" / "subagents"
    place.mkdir(parents=True)
    for name, kind, tools, calls in rows:
        lines = [{"type": "assistant", "uuid": f"{name}{n}", "timestamp": f"2026-12-01T10:{n:02}:00Z", "message": {
            "id": f"m-{name}-{n}", "content": [{"type": "tool_use", "id": f"t{n}", "name": tools[n % len(tools)], "input": {}}],
            "usage": {"input_tokens": 0, "cache_creation_input_tokens": 78000 + n, "output_tokens": 1}}} for n in range(calls)]
        (place / f"agent-{name}.jsonl").write_text("\n".join(map(json.dumps, lines)) + "\n", encoding="utf-8")
        if kind:
            (place / f"agent-{name}.meta.json").write_text(json.dumps({"agentType": kind}), encoding="utf-8")
    return folder


def test_b20_agents_that_took_too_much_along(tmp):
    """KI-476: 357 of 430 general-purpose subagents used only files and a shell. Said once with the number; not for the ones that needed more."""
    def said(name, rows, *more):
        code, out = run("usage_mix.py", "--root", b20_agents(tmp / f"b20_wide_{name}", rows), "--project-dir", "proj", "--no-loops", *more)
        return code, out
    plain = [(f"a{n}", "general-purpose", ["Bash", "Read"], 20) for n in range(3)]
    code, out = said("three", plain + [("u", "general-purpose", ["Bash", "mcp__unity__run"], 40), ("w", "dw-worker", ["Bash"], 40)])
    check("b20 476 three helpers with tools they never used", code == 0 and out.count("WIDE_AGENT") == 1 and "WIDE_AGENT 3 個" in out
          and "共 60 次呼叫" in out and "78.0K" in out and out.strip().splitlines()[-1].startswith("RESULT"), out)
    code, out = said("json", plain, "--json")
    check("b20 476 in the JSON too", json.loads(out)["wide_agents"] == {"agents": 3, "calls": 60, "first_call_ctx_median": 78000}, out[-300:])
    for name, rows in (("needed", [(f"a{n}", "general-purpose", [tool, "Read"], 20) for n, tool in enumerate(("mcp__unity__run", "WebFetch", "Skill"))]),
                       ("two", plain[:2]), ("short", [(n, k, t, 4) for n, k, t, _ in plain]), ("own", [(n, "dw-worker", t, c) for n, _, t, c in plain]),
                       ("unknown", [(n, None, t, c) for n, _, t, c in plain])):
        code, out = said(name, rows)
        check(f"b20 476 not said: {name}", code == 0 and "WIDE_AGENT" not in out, out)

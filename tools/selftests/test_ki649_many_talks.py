"""KI-649: on a computer with thousands of conversations a delete is answered in time. What is counted is the work, not the seconds: a name is looked up once
for each record, and the records are listed once for one delete, however many things it names."""


def test_ki649_many_talks(tmp):
    guard, base = load_tool_240("hook_guard"), tmp / "ki649"
    talks, sid = base / "projects", "11111111-2222-3333-4444-555555555555"
    mine = talks / "p" / f"{sid}.jsonl"
    line = json.dumps({"type": "assistant", "sessionId": sid, "message": {"stop_reason": "end_turn", "content": []}}) + "\n"
    agents = [mine.with_suffix("") / "subagents" / f"agent-a{n:03}.jsonl" for n in range(20)]
    others = [talks / f"q{n % 5}" / f"talk-{n:04}.jsonl" for n in range(200)]
    for path in [mine, *agents, *others]:
        path.parent.mkdir(parents=True, exist_ok=True)
        _write_text(path, line)
    seen, plain = [], guard.rule_path
    guard.rule_path = lambda *a, **k: seen.append(1) or plain(*a, **k)
    call = {"transcript_path": str(mine), "session_id": sid}
    own, rest = guard.talks_of(call)
    check("ki649 whose the records are", sorted(map(str, [mine, *agents])) == sorted(map(str, own)) and sorted(map(str, others)) == sorted(rest), f"{len(own)} own, {len(rest)} others")
    check("ki649 a name is looked up once for each record", len(seen) <= 3 * (1 + len(agents) + len(others)), f"{len(seen)} looks for {1 + len(agents) + len(others)} records")
    before = len(seen)
    check("ki649 the next path of the same delete lists nothing again", guard.talks_of(call) == (own, rest) and len(seen) == before, f"{len(seen) - before} more looks")
    given = {"transcript_path": str(mine), "session_id": sid, "cwd": str(base)}
    kept = dict(given)
    guard.must_stay(given, [base / "x"]), guard.spare_place(given, [base / "x"]), guard.own_temp(given, [("x", None)], [], str(base))
    check("ki649 the call itself is left as it came", given == kept, repr(sorted(map(str, given))))

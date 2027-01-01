"""6.2.0: records several programs change at the same time. Every hook wrote the whole file back from what it had read: of two at one moment one change was
gone, and a file that could not be read for a moment was written back as an empty one."""

WRITER_620 = """
import importlib.util, pathlib, sys, time
spec = importlib.util.spec_from_file_location("m", sys.argv[1]); m = importlib.util.module_from_spec(spec); spec.loader.exec_module(m)
path, who, most = pathlib.Path(sys.argv[2]), sys.argv[3], int(sys.argv[4])
while not (path.parent / "go").exists(): time.sleep(0.002)
for i in range(most):
    if sys.argv[5] == "json":
        data = m._read_json(path, {}); data[f"{who}-{i}"] = 1; m._write_json(path, data)
    else:
        m._records().add_line(path, f"{who}-{i} " + "x" * 200)
"""


def writers_620(folder, name, how, tool=None, people=6, most=40):
    """Start the writers together and wait for them."""
    path = folder / name
    runs = [subprocess.Popen([sys.executable, "-I", "-X", "utf8", "-c", WRITER_620, str(tool or TOOLS / "rule_hints.py"), str(path), str(n), str(most), how],
                             stdout=subprocess.PIPE, stderr=subprocess.STDOUT) for n in range(people)]
    (folder / "go").write_text("", encoding="utf-8")
    said = [r.communicate(timeout=120)[0] for r in runs]
    return path, {f"{n}-{i}" for n in range(people) for i in range(most)}, [s for s in said if s]


def test_620_many_writers(tmp):
    """Nothing that was written is gone, in a JSON file and in one with a line for each."""
    for how, name in (("json", "book.json"), ("line", "log.jsonl")):
        folder = tmp / f"k620w{how}"
        f502_write(folder, {"book.json": '{"before": 1}', "log.jsonl": "before\n"})
        path, want, said = writers_620(folder, name, how)
        text = path.read_text(encoding="utf-8")
        have = set(load_tool_240("_common").read_kept(path, {})) if how == "json" else {line.split()[0] for line in text.splitlines() if how == "line" and (line == "before" or len(line.split()[-1]) == 200)}
        check(f"ki620 {how}: all of them are there", have == want | {"before"} and not said, (len(want - have), sorted(have - want)[:3], said[:1]))
        left = sorted(p.name for p in folder.iterdir() if p.name.endswith(".tmp") or p.name == "not_written.jsonl")
        check(f"ki620 {how}: nothing is left over", not left, left)


def test_620_its_turn_did_not_come(tmp):
    """A program whose turn does not come (a slow disk, one that hangs) wrote without it: what the other one was writing was gone, or its own, without a
    word. Now it leaves the change beside the file, whoever reads sees it, and the next one to write takes it along."""
    common = load_tool_240("_common")
    common.LOCK_WAIT = 0.1
    book = tmp / "k620t" / "book.json"
    f502_write(book.parent, {"book.json": '{"before": 1, "gone": 1}'})
    beside = lambda: [p.name for p in (book.parent / common.LATER).iterdir()]  # noqa: E731
    fd = os.open(book.parent / ".dw_lock", os.O_RDWR | os.O_CREAT)
    try:
        with common.alone(fd) as ours:
            common.write_kept(book, {"before": 1, "mine": 1}, {"before": 1, "gone": 1})
            common.write_kept(book, {"before": 1, "mine": 2, "list": [1]}, {"before": 1, "mine": 1})
            check("ki620 turn: the file of the one at work is not touched", ours and json.loads(book.read_text(encoding="utf-8")) == {"before": 1, "gone": 1} and len(beside()) == 2, beside())
            check("ki620 turn: who reads sees it", common.read_kept(book, {}) == {"before": 1, "mine": 2, "list": [1]}, common.read_kept(book, {}))
            common.write_bytes_atomic(book, b'{"before": 1, "gone": 1, "theirs": 1}')
    finally:
        os.close(fd)
    common.write_kept(book, {"before": 1, "next": 1}, {"before": 1})
    got = json.loads(book.read_text(encoding="utf-8"))
    check("ki620 turn: the next one takes it along", got == {"before": 1, "theirs": 1, "mine": 2, "list": [1], "next": 1} and not beside(), (got, beside()))
    common.write_kept(book, got, got)
    check("ki620 turn: once", json.loads(book.read_text(encoding="utf-8")) == got)
    source = (TOOLS / "_common.py").read_text(encoding="utf-8")
    lost = {}
    for name, old, new in (("as it is", "LOCK_WAIT = 3 ", "LOCK_WAIT = 0.02 "), ("writes without its turn", "if not ours:", "if False:")):
        assert source.count(old) == 1, old
        source = source.replace(old, new)
        folder = tmp / f"k620t-{len(lost)}"
        shutil.copytree(TOOLS, folder / "tools", ignore=shutil.ignore_patterns("__pycache__", "selftest*"))
        f502_write(folder, {"book.json": '{"before": 1}', "tools/_common.py": source})
        path, want, said = writers_620(folder, "book.json", "json", folder / "tools/rule_hints.py")
        lost[name] = len(want - set(common.read_kept(path, {}))) if not said else said[0][-300:]
    check("ki620 turn: many at once, hardly any wait: none is gone, and without this some are", lost["as it is"] == 0 and lost["writes without its turn"] in range(1, 240), lost)


def test_620_only_what_changed(tmp):
    """What two programs changed since both read the file, put together."""
    join = load_tool_240("_common").with_changes
    cases = {
        "both add": (({"a": 1}, {"a": 1, "b": 2}, {"a": 1, "c": 3}), {"a": 1, "c": 3, "b": 2}), "one takes away, one adds": (({"a": 1, "z": 1}, {"a": 1}, {"a": 1, "z": 1, "c": 3}), {"a": 1, "c": 3}),
        "taken away by the other": (({"a": 1, "z": 1}, {"a": 1, "z": 1, "b": 2}, {"a": 1}), {"a": 1, "b": 2}), "taken away here, changed there": (({"z": 1}, {}, {"z": 2}), {"z": 2}),
        "inside": (({"s": {"x": [1]}}, {"s": {"x": [1, 2]}}, {"s": {"x": [1, 3], "y": 4}}), {"s": {"x": [1, 3, 2], "y": 4}}),
        "lists, the oldest goes": (([1, 2, 3], [2, 3, 4], [1, 2, 3, 5]), [2, 3, 5, 4]), "the same twice": (([1], [1, 1], [1, 2]), [1, 2, 1]),
        "nothing was read": ((None, {"a": 1}, {"b": 2}), {"b": 2, "a": 1}), "nobody else": (({"a": 1}, {"b": 1}, {"a": 1}), {"b": 1}), "the same value": (({"a": 1}, {"a": 2}, {"a": 3, "b": 1}), {"a": 2, "b": 1}),
    }
    wrong = [f"{name}: {join(*given)}" for name, (given, want) in cases.items() if join(*given) != want]
    check("ki620 changes are put together", not wrong, wrong)


def test_620_not_read_is_not_empty(tmp):
    """A file another program holds is not written back as an empty one, a broken one is put aside, and a write that fails is noted."""
    folder = tmp / "k620r"
    f502_write(folder, {"a.json": '{"old": 1}', "b.json": '{"old": 1', "c.json": '{"old": 1}'})
    hints, real = load_tool_240("rule_hints"), None
    common = hints._records()
    common.WAITS, real = (0, 0), common.read_kept

    def refused(*args):
        raise PermissionError(13, "held")
    common.read_kept = refused
    got = hints._read_json(folder / "a.json", {})
    common.read_kept = real
    hints._write_json(folder / "a.json", {**got, "new": 2})
    check("ki620 held while it was read: the old stays", json.loads((folder / "a.json").read_text(encoding="utf-8")) == {"old": 1, "new": 2})
    hints._write_json(folder / "b.json", {**hints._read_json(folder / "b.json", {}), "new": 2})
    aside = [p.read_text(encoding="utf-8") for p in folder.glob("b.json.broken-*")]
    check("ki620 a broken one is put aside", aside == ['{"old": 1'] and json.loads((folder / "b.json").read_text(encoding="utf-8")) == {"new": 2}, aside)
    common.write_bytes_atomic = refused
    wrote = hints._write_json(folder / "c.json", {**hints._read_json(folder / "c.json", {}), "new": 2})
    note = (folder / "not_written.jsonl").read_text(encoding="utf-8") if (folder / "not_written.jsonl").is_file() else ""
    check("ki620 not written: it is noted and the old stays", wrote is False and '"c.json"' in note and "PermissionError" in note and json.loads((folder / "c.json").read_text(encoding="utf-8")) == {"old": 1}, note)


def test_620_a_writer_that_is_ended(tmp):
    """Writers that are ended in the middle: what was there stays, the file can be read, and the next one need not wait for them."""
    folder = tmp / "k620e"
    f502_write(folder, {"book.json": json.dumps({f"old-{i}": 1 for i in range(300)})})
    runs = [subprocess.Popen([sys.executable, "-I", "-X", "utf8", "-c", WRITER_620, str(TOOLS / "rule_hints.py"), str(folder / "book.json"), str(n), "100000", "json"]) for n in range(3)]
    (folder / "go").write_text("", encoding="utf-8")
    time.sleep(1.5)
    for r in runs:
        r.kill()
        r.wait()
    hints, start = load_tool_240("rule_hints"), time.monotonic()
    data = hints._read_json(folder / "book.json", {})
    hints._write_json(folder / "book.json", {**data, "after": 1})
    took, data = time.monotonic() - start, json.loads((folder / "book.json").read_text(encoding="utf-8"))
    check("ki620 ended writers take nothing with them", sum(k.startswith("old-") for k in data) == 300 and "after" in data and len(data) > 301, len(data))
    check("ki620 and nobody waits for them", took < 2, took)


def test_620_what_was_judged_meanwhile_stays(tmp):
    """Two conversations answer at the same time: what a program read before the other one wrote does not put the older file back."""
    consent, ledger = load_tool_240("consent"), load_tool_240("request_ledger")
    (tmp / "DIRECTOR/.dw_state").mkdir(parents=True)
    (tmp / "DIRECTOR/director_work.json").write_text("{}", encoding="utf-8")
    git225(tmp, "init", "-q")
    row = lambda words: {"about": "x", "at": "2027-01-01T00:00:00+08:00", "judgement": "同意", "words": words}  # noqa: E731
    first = consent.judgements(str(tmp))
    first["rows"]["J-1"] = row("一")
    consent.keep_judgements(str(tmp), first)
    mine, other = consent.judgements(str(tmp)), load_tool_240("consent")
    theirs = other.judgements(str(tmp))
    theirs["rows"]["J-2"] = row("二")
    theirs["rows"].pop("J-1")
    other.keep_judgements(str(tmp), theirs)
    mine["rows"]["J-3"] = row("三")
    consent.keep_judgements(str(tmp), mine)
    check("620 judged: both are there, and what the other took away stays away", sorted(consent.judgements(str(tmp))["rows"]) == ["J-2", "J-3"], consent.judgements(str(tmp))["rows"])
    path, state = ledger.mentions_state(tmp / "DIRECTOR")
    common = load_tool_240("_common")
    common.write_kept(path, {"own": {}, "read": {"M-1": {"answer": "a"}}, "seen": {}})
    real, asked = ledger.mentions_state, [("M-2", "D-2", "D-1", [], "line")]

    def late(director):
        found = real(director)
        common.write_kept(path, {"own": {}, "read": {"M-1": {"answer": "a"}, "M-3": {"answer": "c"}}, "seen": {}}, {"own": {}, "read": {"M-1": {"answer": "a"}}, "seen": {}})
        return found
    ledger.mentions_state = late
    ledger.answer_mentions(tmp / "DIRECTOR", asked, ["M-2"], "b")
    check("620 answered: both answers are there", sorted(real(tmp / "DIRECTOR")[1]["read"]) == ["M-1", "M-2", "M-3"], real(tmp / "DIRECTOR")[1])


def test_620_a_record_that_was_not_written_is_said(tmp):
    doctor, common, state = load_tool_240("doctor"), load_tool_240("_common"), tmp / "DIRECTOR/.dw_state"
    state.mkdir(parents=True)
    (tmp / "DIRECTOR/director_work.json").write_text("{}", encoding="utf-8")
    said = lambda: [d for _, n, d in doctor.health_rows(tmp) if n == "records"]  # noqa: E731
    check("620 lost: nothing to say", said() == [], said())
    common.add_line(state / common.NOT_WRITTEN, json.dumps({"at": "2026-01-01T00:00:00+08:00", "file": "old.json", "why": "x"}))
    for _ in range(2):
        common.not_written(state / "prompts.json", PermissionError(13, "busy"))
    check("620 lost: the file, how often and why; what is long ago is not said", len(said()) == 1 and "prompts.json" in said()[0] and "2 次" in said()[0] and "PermissionError" in said()[0], said())

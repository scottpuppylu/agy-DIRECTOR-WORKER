"""6.1.0 KI-584: a platform packs old conversations. A yes in one counts as it did, and only when the conversation can be read and says the same."""


def test_610_584_a_yes_in_a_conversation_that_was_packed(tmp):
    """Codex packs a conversation 7 days after its last word; the lasting yes in it was not found any more and the user was asked again. Its reader now says
    where the text can be read (readable). What is compared stays the same, and a platform without that function reads the file it always read."""
    (tmp / "p584").mkdir()
    k, packed, asked = Ki299(tmp / "p584"), tmp / "p584" / "unpacked.jsonl", []
    said = [k.user("以後 topic 都直接推，不用再問我")]
    line = "git push origin topic"
    own = k.consent
    plain = load_tool_240("consent")  # reads the lines of this test for the reader of the platform
    own._READER[:], plain._READER[:] = [None], [None]
    first = k.grant(said, line, always=True)
    check("584: the yes is recorded from the conversation itself", first == "", first)
    text = k.transcript.read_text(encoding="utf-8")

    def reader(readable=None, **more):
        parts = {"spoken": plain.spoken, "words_of": plain.words_of, "calls_of": plain.parts, "same_host": lambda kept, source: True, **more}
        return types.SimpleNamespace(**parts, **({"readable": readable} if readable else {}))

    def unpacked(path):
        asked.append(path)
        return str(packed) if pathlib.Path(path) == k.transcript else path

    def broken(path):
        raise OSError("壓縮檔壞掉，打不開")

    here = tmp / "p584" / "now.jsonl"  # the conversation the push comes from: another one of his, he wrote nothing there yet
    here.write_text(json.dumps(k.agent("好")) + "\n", encoding="utf-8")

    def ask(module, with_reader, words=text, there=False):
        """What the hook's question gives when the conversation of the yes is packed (THERE: it is not) and unpacks to WORDS."""
        module._READER[:] = [with_reader]
        packed.write_text(words, encoding="utf-8")
        k.transcript.write_text(text, encoding="utf-8") if there else k.transcript.unlink(missing_ok=True)
        books = {p: p.read_bytes() for p in (k.repo / ".git" / "dw-consents").glob("*.json")}
        try:
            action = module.resolve(line.split(), str(k.repo))
            found, why = module.check(action, {"tool_name": "Bash", "tool_input": {"command": line}, "cwd": str(k.repo), "session_id": "now", "transcript_path": str(here)})
        finally:
            for path, data in books.items():
                path.write_bytes(data)
        return bool(found), why

    def wrong(module):
        out = []
        for what, given, words, there, want, says in (
                ("packed, and its reader says where it is read", reader(unpacked), text, False, True, ""),
                ("not packed, a reader without that function", reader(), text, True, True, ""),
                ("not packed, no reader of a platform", None, text, True, True, ""),
                ("packed, a reader without that function", reader(), text, False, False, "FileNotFoundError"),
                ("packed, no reader of a platform", None, text, False, False, "FileNotFoundError"),
                ("it cannot be unpacked", reader(broken), text, False, False, "壓縮檔壞掉，打不開"),
                ("it unpacks to another text", reader(unpacked), text.replace("不用再問我", "要先問我啊"), False, False, ""),
                ("his words are not in it", reader(unpacked), text.replace(said[0]["uuid"], str(uuid.uuid4())), False, False, ""),
                ("nothing is in it", reader(unpacked), "", False, False, ""),
                ("he said more there, nobody read it", reader(unpacked), text + json.dumps(k.user("先不要推", hours=0), ensure_ascii=False) + "\n", False, False, "先不要推")):
            found, why = ask(module, given, words, there)
            if found is not want or says not in why:
                out.append(f"{what}: {found} {why[:200]}")
        return out
    left = wrong(own)
    check("584: it counts when it can be read and says the same, and in no other case", left == [], left)
    check("584: the reader was asked", asked != [], asked)
    asked.clear()
    ask(own, reader(), there=True)
    check("584: the file that is read without that function is the one it always was", asked == [] and own.place_of(k.transcript) == k.transcript)
    book = next(p for p in (k.repo / ".git" / "dw-consents").glob("*.json") if json.loads(p.read_text(encoding="utf-8")).get("grants"))
    kept = book.read_text(encoding="utf-8")
    check("584: the record keeps the name the conversation had", json.loads(kept)["transcript"] == str(k.transcript.resolve()) or json.loads(kept)["transcript"] == str(k.transcript), kept[:300])
    for key, value in (("sha", "0" * 64), ("id", str(uuid.uuid4()))):
        data = json.loads(kept)
        data["grants"][0]["message"][key] = value
        book.write_text(json.dumps(data, ensure_ascii=False), encoding="utf-8")
        found, why = ask(own, reader(unpacked))
        check(f"584: a record whose {key} was changed is refused", not found and why != "", why)
    book.write_text(kept, encoding="utf-8")
    # recording: only from the conversation itself, packed or not
    own._READER[:] = [reader(unpacked)]
    packed.write_text(text, encoding="utf-8")
    for what, message in (("his message", said[0]["uuid"]), ("words nobody said", str(uuid.uuid4()))):
        try:
            own.cited({"id": message, "offset": 0, "sha": own.digest(said[0]["message"]["content"])}, k.transcript)
            got = ""
        except own.NoConsent as error:
            got = str(error)
        check(f"584: a citation is looked up in the packed one: {what}", (got == "") == (what == "his message"), got)
    for what, swap in (("the reader is not asked", ('    return reader.readable(str(path)) if hasattr(reader, "readable") else path', "    return path")),
                       ("another text counts", ('    if digest(words_of(entry)) != record["sha"]:', "    if False:"))):
        module = mutant(TOOLS / "consent.py", [swap], "ki584")
        if module:
            killed(f"584 {what}", wrong(module))

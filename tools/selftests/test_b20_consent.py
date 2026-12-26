"""6.0.0 KI-440: a .git nobody can write in (the sandbox of Codex). The folder is really closed here, by its rights, not by a made-up error."""
import contextlib


class ClosedGit:
    """Put before Ki299 (b20_room, when a test runs: this file is also loaded without the class): Ki299 with a .git that can be closed, and the director's commands run as the agent runs them: their output joins the conversation."""

    def __init__(self, folder):
        super().__init__(folder)
        self.said, self.closed, self.session = [], [], "chat"

    def rights(self, path, close):
        if os.name == "nt":
            who = "*S-1-1-0"  # everyone, whatever the language of Windows
            args = ["icacls", str(path), *(("/deny", f"{who}:(OI)(CI)(WD,AD,WEA,WA,DE,DC)") if close else ("/remove:d", who)), "/Q"]
            done = subprocess.run(args, capture_output=True)
            if done.returncode:
                raise RuntimeError(done.stdout + done.stderr)
            return
        for one in sorted([path, *(p for p in path.rglob("*") if p.is_dir())], key=str, reverse=not close):
            os.chmod(one, 0o555 if close else 0o755)

    def close(self, *paths):
        for path in paths or (self.repo / ".git",):
            self.rights(path, True)
            self.closed.append(path)

    def open(self):
        while self.closed:
            self.rights(self.closed.pop(), False)

    def say(self, *lines):
        self.said += lines
        self.call(self.said, "")
        return lines[-1].get("uuid")

    def command(self, *args, keep=True, cwd=None, failed=False):
        """consent.py ARGS as the agent runs it; KEEP: the call and its output are in the conversation afterwards."""
        rest = args[args.index("--"):] if "--" in args else ()
        args = args[:args.index("--")] if rest else args
        code, out = run("consent.py", args[0], *args[1:], "--session", self.session, "--transcript", self.transcript, "--cwd", cwd or self.repo, *rest)
        if keep:
            self.ran(f'python -I -X utf8 "{self.repo.as_posix()}/tools/consent.py" {" ".join(map(str, (*args, *rest)))}', out)
        return code, out

    def call(self, *args, **more):
        return dict(super().call(*args, **more), session_id=self.session)

    def ran(self, command, out, hours=0, failed=False):
        ident = f"toolu_{uuid.uuid4().hex}"
        call = self.agent(command=command)
        call["message"]["content"][0]["id"] = ident
        self.say(call, {"type": "user", "uuid": str(uuid.uuid4()), "timestamp": self.at(hours), "toolUseResult": {"stdout": out},
                        "message": {"role": "user", "content": [{"type": "tool_result", "tool_use_id": ident, "content": out, "is_error": failed}]}})

    def push(self, command="git push origin main", lines=None):
        """Does the hook let it run? (yes, what it said)"""
        code, out = self.hook(self.said if lines is None else lines, command)
        self.call(self.said, "")
        return code == 0 and not out.strip(), out

    def beside(self, top=None):
        return (top or self.repo) / ".dw_state" / "dw-consents"

    def start_again(self, *said):
        self.open()
        self.forget()
        shutil.rmtree(self.repo / ".dw_state", ignore_errors=True)
        shutil.rmtree(self.home / "wt-old" / ".dw_state", ignore_errors=True)
        self.said = []
        return self.say(*said) if said else None


def b20_room(tmp, name):
    folder = tmp / name
    folder.mkdir()
    room = type("B20", (ClosedGit, Ki299), {})(folder)
    room.close()
    try:
        (room.repo / ".git" / "try").write_text("x", encoding="utf-8")
        shut = False
    except OSError:
        shut = True
    return room, shut


PUSH_B20 = ("--", "git", "push", "origin", "main")
FULL_B20, OVER_B20 = "這裡寫不進去，記不下同意", "已經結束"


def test_b20_a_yes_with_a_closed_git_folder(tmp):
    """KI-440: `grant` ended with a PermissionError; he had said yes and the push stayed blocked."""
    k, shut = b20_room(tmp, "b20yes")
    try:
        check("b20 440: .git is really closed here", shut, "this account writes everywhere (root?)")
        for where in ("the hook can write .git", "the hook cannot either"):
            ident = k.start_again(k.user("推 main"))
            k.close()
            code, out = k.command("grant", "--message", ident, *PUSH_B20)
            check(f"b20 440 {where}: recorded beside .git, and it says so", code == 0 and "GRANTED G-1" in out and "紀錄印" in out and "Traceback" not in out, out)
            inside, near = k.repo / ".git" / "dw-consents", k.beside()
            check(f"b20 440 {where}: no record in the closed .git", not inside.exists() or not list(inside.iterdir()), str([p.name for p in inside.glob("*")]))  # an empty folder is no record: an administrator can make one there
            check(f"b20 440 {where}: the record is beside it", (near / "chat.json").is_file(), str([str(p) for p in near.parent.rglob("*")]))
            check(f"b20 440 {where}: git does not see the record", subprocess.run(["git", "status", "--porcelain"], cwd=k.repo, capture_output=True, text=True).stdout.strip() == "")
            code, out = k.command("status")
            check(f"b20 440 {where}: status finds it", code == 0 and "G-1 open git push origin main" in out, out)
            if where.startswith("the hook can "):
                k.open()
            went, out = k.push()
            check(f"b20 440 {where}: the push he agreed to runs", went, out)
            went, out = k.push("git push origin dev")
            check(f"b20 440 {where}: another branch does not", not went, out)
            ident = k.say(k.user("等一下", .2))
            went, out = k.push()
            check(f"b20 440 {where}: he said something since: read first", not went and "等一下" in out, out)
            k.closed or k.close()
            code, out = k.command("read", "--upto", ident, "--verdict", "同意", "--words", "等一下", "--note", "只是要我等")
            if where.startswith("the hook can "):
                k.open()
            went, said = k.push()
            check(f"b20 440 {where}: read, recorded beside .git, and it goes on", code == 0 and "紀錄印" in out and went, out + said)
    finally:
        k.open()


def test_b20_a_no_counts_from_both_places(tmp):
    """KI-440: a yes in one place and its end in the other: it is ended, whichever place holds which."""
    k, shut = b20_room(tmp, "b20no")
    try:
        ident = k.start_again(k.user("推 main"))
        code, out = k.command("grant", "--message", ident, *PUSH_B20)
        check("b20 440: with an open .git nothing changed: the record is there and nowhere else", code == 0 and (k.repo / ".git" / "dw-consents" / "chat.json").is_file()
              and not (k.repo / ".dw_state").exists() and "紀錄印" not in out, out)
        ident = k.say(k.user("先不要推", .2))
        k.close()
        code, out = k.command("read", "--upto", ident, "--verdict", "不同意", keep=False)  # an end needs no proof
        kept = json.loads((k.repo / ".git" / "dw-consents" / "chat.json").read_text(encoding="utf-8"))["grants"][0]["state"]
        check("b20 440: the no is beside .git, where the yes still stands open", code == 0 and kept == "open" and (k.beside() / "chat.json").is_file(), out)
        for open_ in (False, True):
            k.open() if open_ else None
            went, out = k.push()
            check(f"b20 440: the no counts ({'open' if open_ else 'closed'} .git)", not went and "總監讀過使用者後來的話，記的是不同意" in out, out)
        shutil.rmtree(k.repo / ".dw_state")
        went, out = k.push()
        check("b20 440: the hook wrote the no into .git, so it counts when the copy is deleted", not went and "記的是不同意" in out, out)
        # the other way round: the yes beside .git, the end in .git
        ident = k.start_again(k.user("推 main"))
        k.close()
        k.command("grant", "--message", ident, *PUSH_B20)
        k.open()
        went, out = k.push()
        code, said = k.command("done", "G-1")
        check("b20 440: ended in .git, still open in the copy beside it", went and code == 0
              and json.loads((k.beside() / "chat.json").read_text(encoding="utf-8"))["grants"][0]["state"] == "open", out + said)
        check("b20 440: ended", not k.push()[0])
        # written from a linked worktree whose main checkout is closed too: seen from the main checkout
        ident = k.start_again(k.user("推 main"))
        k.command("grant", "--message", ident, *PUSH_B20)
        ident = k.say(k.user("不要推了", .2))
        (k.repo / ".dw_state").mkdir()
        k.close(k.repo / ".git", k.repo / ".dw_state")
        code, out = k.command("read", "--upto", ident, "--verdict", "不同意", cwd=k.home / "wt-old")
        there = (k.beside(k.home / "wt-old") / "chat.json").is_file()
        k.open()
        went, said = k.push()
        check("b20 440: a no recorded in a worktree is seen from the main checkout", code == 0 and there and not went and "總監讀過使用者後來的話，記的是不同意" in said, out + said)
    finally:
        k.open()


def test_b20_nobody_writes_a_yes_by_hand(tmp):
    """KI-440: every worker can write in .dw_state, so what lets something through there needs the run in the user's conversation. Closed .git
    kept such a file out before (Codex); it still counts for nothing."""
    k, shut = b20_room(tmp, "b20hand")
    path = k.beside() / "chat.json"
    try:
        ident = k.start_again(k.user("推 main"))
        k.close()
        code, out = k.command("grant", "--message", ident, *PUSH_B20, keep=False)
        real_, line = path.read_text(encoding="utf-8"), re.search("紀錄印 \\w+", out).group(0)
        went, out = k.push()
        check("b20 440 by hand: a record the conversation shows no run of", not went and "找不到記它的那一次執行" in out, out)
        for name, lines in (("he pasted it", [k.user(line, 2), *k.said]), ("the assistant wrote it", [*k.said, k.agent(line)])):
            check(f"b20 440 by hand: {name}", not k.push(lines=lines)[0])
        for name, command in (("a report that says it", "cat report.md"), ("a search that finds it", "grep 紀錄印 consent.py notes.md")):
            before = list(k.said)
            k.ran(command, line)
            check(f"b20 440 by hand: {name}", not k.push()[0])
            k.said = before
        k.ran("python tools/consent.py grant --message x -- git push origin main", line)
        check("b20 440 by hand: with the run it counts (so the cases above say something)", k.push()[0])

        def forged(name, change, command="git push origin main", said=()):
            shutil.rmtree(k.repo / ".git" / "dw-consents", ignore_errors=True)
            data = json.loads(real_)
            change(data)
            path.write_text(json.dumps(data, ensure_ascii=False), encoding="utf-8")
            before = list(k.said)
            k.say(*said) if said else None
            went, out = k.push(command)
            check(f"b20 440 by hand: {name}", not went and "Traceback" not in out, out)
            k.said = before
        forged("another branch in the recorded grant", lambda d: d["grants"][0]["action"].update(names=["dev"]), "git push origin dev")
        forged("a grant for one time made lasting", lambda d: (d["grants"][0].update(always=True), d["grants"][0]["message"].update(at=k.at(90)), d["grants"][0].update(first=k.at(80))))
        no = k.user("先不要推", .2)
        forged("the place read up to moved past his no", lambda d: d.update(looked=10 ** 6), said=[no])
        forged("his no marked as read", lambda d: (d["read"].update({no["uuid"]: {"judgement": "同意"}}), d["log"].append(
            {"at": k.at(0), "size": 0, "read": [no["uuid"]], "cell": {"judgement": "同意", "words": "x", "message": "", "covers": "x", "note": "", "at": ""}})), said=[no])
        for junk in ("[]", "{}", '{"grants": [1], "log": 3, "session": "chat"}', '{"grants": [{}], "log": [], "session": ["x"]}', '{"grants": [], "log": [], "session": "chat", "places": []}'):
            path.write_text(junk, encoding="utf-8")
            went, out = k.push()
            check(f"b20 440 by hand: junk {junk[:30]}", not went and "Traceback" not in out, out)
        # a worker's own conversation: the user never spoke there
        k.open()
        k.start_again(k.user("推 main"))
        command = f"python tools/consent.py grant --message {k.said[0]['uuid']} -- git push origin main"
        call = dict(k.call(k.said, command), agent_id="w1")
        check("b20 440: a worker is still turned away from recording", load_tool_240("hook_guard").consent_writer(call, command, None, "director") is not None)
    finally:
        k.open()


def test_b20_an_end_nobody_can_take_out(tmp):
    """KI-440 (ruling of 12-26): the end of a yes stands in .dw_state, where anybody can delete it or change it back. It is looked for in the
    conversation, like the yes: found there, the yes is over whatever the record says."""
    k, shut = b20_room(tmp, "b20end")
    path = k.beside() / "chat.json"

    def back(*numbers):
        """The record as if these grants had never ended."""
        data = json.loads(path.read_text(encoding="utf-8"))
        for g in data["grants"]:
            if g["id"] in numbers:
                g.update(state="open")
                g.pop("last", None)
        path.write_text(json.dumps(data, ensure_ascii=False), encoding="utf-8")
    try:
        # the yes in .git, its end beside .git: deleted
        ident = k.start_again(k.user("推 main"))
        k.command("grant", "--message", ident, *PUSH_B20)
        k.close()
        before = list(k.said)
        code, line = k.command("done", "G-1")
        check("b20 440 end: the run that ends it prints what is looked for", code == 0 and "G-1 結束，紀錄印" in line, line)
        shutil.rmtree(k.repo / ".dw_state")
        went, out = k.push()
        check("b20 440 end: deleted: still ended", not went and OVER_B20 in out, out)
        code, out = k.command("status", keep=False)
        check("b20 440 end: deleted: status says so too", code == 0 and "G-1 done" in out and "open=0" in out, out)
        shutil.rmtree(k.repo / ".dw_state", ignore_errors=True)
        check("b20 440 end: without the run in the conversation it counts (so the case above says something)", k.push(lines=before)[0])
        for name, command in (("a report that says it", "cat report.md"), ("a search that finds it", "grep 結束 notes.md")):
            shutil.rmtree(k.repo / ".dw_state", ignore_errors=True)
            k.said = list(before)
            k.ran(command, line)
            check(f"b20 440 end: {name} ends nothing", k.push()[0])
        # both beside .git: changed back to open, his no still marked as read
        for hook_writes in (False, True):
            name = f"b20 440 end, the hook {'can' if hook_writes else 'cannot'} write .git"
            ident = k.start_again(k.user("推 main"))
            k.close()
            k.command("grant", "--message", ident, *PUSH_B20)
            code, out = k.command("read", "--upto", k.say(k.user("先不要推", .3)), "--verdict", "不同意")
            back("G-1")
            k.open() if hook_writes else None
            went, said = k.push()
            check(f"{name}: changed back to open: still ended", code == 0 and "結束，紀錄印" in out and not went and OVER_B20 in said, out + said)
            k.closed or k.close()
            code, out = k.command("grant", "--message", k.say(k.user("好了，現在推 main", .1)), *PUSH_B20)
            k.open() if hook_writes else None
            went, said = k.push()
            check(f"{name}: he agreed again after that: it counts", code == 0 and "GRANTED G-2" in out and went, out + said)
            k.closed or k.close()
            k.command("done", "G-2")
            back("G-1", "G-2")
            k.open() if hook_writes else None
            check(f"{name}: and ends again", not k.push()[0])
        # used, and the record of the use taken out
        for name, answer, failed, goes in (("a run that went through is its use", "main -> main", False, False), ("a run the hook stopped is none", "BLOCKED by hook_guard [G02]: x", True, True)):
            ident = k.start_again(k.user("推 main"))
            k.close()
            k.command("grant", "--message", ident, *PUSH_B20)
            k.ran("git push origin main", answer, .5, failed)
            went, out = k.push()
            check(f"b20 440 used: {name}", went is goes and (goes or "用過了" in out), out)
    finally:
        k.open()


def test_b20_an_end_and_other_conversations(tmp):
    """KI-440 (ruling of 12-26): the end of the yes of another conversation ends nothing here; the end of a lasting yes that was recorded in another
    conversation is found there."""
    k, shut = b20_room(tmp, "b20talks")
    old, top = os.environ.get("CLAUDE_CONFIG_DIR"), k.home / "claude"
    os.environ["CLAUDE_CONFIG_DIR"] = str(top)
    files = {name: top / "projects" / "p" / f"{name}.jsonl" for name in ("chat", "chat2")}
    files["chat"].parent.mkdir(parents=True)
    kept = {}

    def talk(name, *said):
        """Go on in the conversation NAME."""
        kept[k.session] = k.said
        k.session, k.transcript, k.said = name, files[name], kept.get(name, [])
        return k.say(*said) if said else None

    def anew():
        k.open()
        k.forget()
        shutil.rmtree(k.repo / ".dw_state", ignore_errors=True)
        kept.clear()
        k.said = []
    try:
        anew()
        k.close()
        for name in ("chat2", "chat"):
            k.command("grant", "--message", talk(name, k.user("推 main")), *PUSH_B20)
        talk("chat2")
        code, out = k.command("done", "G-1")
        talk("chat")
        k.ran("python tools/consent.py done G-1 --session chat2", out)  # also when it was run from here
        went, said = k.push()
        check("b20 440 talks: the end of the yes of another conversation ends nothing here", code == 0 and "結束，紀錄印" in out and went, out + said)
        # a lasting yes: he takes it back in another conversation
        for hook_writes in (True, False):
            name = f"b20 440 talks, the hook {'can' if hook_writes else 'cannot'} write .git"
            anew()
            talk("chat")
            k.said = []
            code, out = k.command("grant", "--always", "--message", k.say(k.user("main 以後直接推，不用問")), *PUSH_B20)
            talk("chat2")
            k.said = []
            no = k.say(k.user("main 先不要直接推了", .2))
            k.close() if not hook_writes else None
            went, said = k.push()
            check(f"{name}: what he said in the other conversation is read first", code == 0 and not went and "main 先不要直接推了" in said, out + said)
            k.closed or k.close()
            code, out = run("consent.py", "read", "--session", "chat", "--upto", no, "--verdict", "不同意", "--cwd", k.repo)
            k.ran("python tools/consent.py read --session chat --upto x --verdict 不同意", out)
            check(f"{name}: recorded beside .git", code == 0 and "G-1 結束，紀錄印" in out, out)
            shutil.rmtree(k.repo / ".dw_state")
            k.open() if hook_writes else None
            talk("chat") if hook_writes else None  # the hook wrote into .git where it was asked, so the end is found from the first conversation too
            went, said = k.push()
            check(f"{name}: the record deleted: still over", not went and OVER_B20 in said, said)
        # the conversation of the yes is gone: nobody can look up whether it ended
        anew()
        talk("chat")
        k.said = []
        k.command("grant", "--always", "--message", k.say(k.user("main 以後直接推，不用問")), *PUSH_B20)
        talk("chat2")
        k.said = []
        files["chat"].unlink()
        went, said = k.push()
        check("b20 440 talks: the conversation of the yes cannot be read: no yes", not went and "讀不到" in said, said)
    finally:
        k.open()
        os.environ.pop("CLAUDE_CONFIG_DIR", None) if old is None else os.environ.update(CLAUDE_CONFIG_DIR=old)


def test_b20_records_made_together_and_no_room_at_all(tmp):
    """KI-440: two records in one command (the first is not in the conversation yet when the second is written), and no folder to write in."""
    k, shut = b20_room(tmp, "b20two")
    try:
        ident = k.start_again(k.user("main 和 dev 都推"))
        k.close()
        one = k.command("grant", "--message", ident, *PUSH_B20, keep=False)[1]
        two = k.command("grant", "--message", ident, "--", "git", "push", "origin", "dev", keep=False)[1]
        k.ran("python tools/consent.py grant --message x -- git push origin main; python tools/consent.py grant --message x -- git push origin dev", one + two)
        check("b20 440: both records are kept, each with its number", "GRANTED G-1" in one and "GRANTED G-2" in two and k.push()[0], one + two)
        code, out = k.command("status")
        check("b20 440: both are there", "G-1 open git push origin main" in out and "G-2 open git push origin dev" in out, out)
        k.open()
        f502_write(k.repo, {"DIRECTOR/DIRECTOR_LOG.md": "# log\n"})
        consent, state = load_tool_240("consent"), os.path.realpath(k.repo / "DIRECTOR" / ".dw_state" / "dw-consents")
        found = [str(p) for p in consent.stand_ins(consent.home(str(k.repo)), True)]
        shutil.rmtree(k.repo / "DIRECTOR")
        check("b20 440: a project with a DIRECTOR folder: its one state folder", found == [state], str(found))
        k.start_again(k.user("推 main"))
        (k.repo / ".git" / "dw-consents").mkdir()  # it was there before the folder was closed: tempfile then tried names without an end
        (k.repo / ".dw_state").mkdir()
        k.close(k.repo / ".git", k.repo / ".dw_state")
        code, out = k.command("grant", "--message", k.said[0]["uuid"], *PUSH_B20)
        check("b20 440: no room anywhere: it says so", code == 1 and f"REFUSED {FULL_B20}" in out and "什麼都沒記下" in out and "Traceback" not in out, out)
        went, out = k.push()
        check("b20 440: no room anywhere: the hook stops and gives that reason", not went and FULL_B20 in out and "HOOK_ERROR" not in out, out)
        for name, no, reason in (("a yes from before whose use cannot be written down", False, FULL_B20), ("he said no before: that stays the reason", True, "記的是不同意")):
            ident = k.start_again(k.user("推 main"))
            k.command("grant", "--message", ident, *PUSH_B20)
            k.command("read", "--upto", k.say(k.user("先不要推", .2)), "--verdict", "不同意") if no else None
            (k.repo / ".dw_state").mkdir(exist_ok=True)
            k.close(k.repo / ".git", k.repo / ".dw_state")
            went, out = k.push()
            check(f"b20 440 no room: {name}", not went and reason in out and "HOOK_ERROR" not in out, out)
    finally:
        k.open()


def test_b20_judgements_with_a_closed_git_folder(tmp):
    """KI-440: what a tool does, a text he read and a small fix are kept in the same folder as the yes."""
    k, shut = b20_room(tmp, "b20judged")
    old = os.environ.get("CLAUDE_CONFIG_DIR")
    os.environ["CLAUDE_CONFIG_DIR"] = str(k.home / "claude")
    k.transcript = k.home / "claude" / "projects" / "p" / "chat.jsonl"
    k.transcript.parent.mkdir(parents=True)
    tool, consent = "mcp__shop__list", load_tool_240("consent")
    try:
        k.start_again(k.user("看一下清單"))
        k.close()
        code, out = k.command("tool", tool, "查詢", keep=False)
        check("b20 440 tool: kept beside .git", code == 0 and "紀錄印" in out and (k.beside() / "judgements.json").is_file(), out)
        check("b20 440 tool: no run in the conversation: not believed", consent.tool_kind(str(k.repo), tool) is None)
        k.ran(f"python tools/consent.py tool {tool} 查詢", out)
        check("b20 440 tool: with the run it is", consent.tool_kind(str(k.repo), tool) == "查詢")
        data = json.loads((k.beside() / "judgements.json").read_text(encoding="utf-8"))
        data["rows"]["mcp__shop__pay"] = dict(data["rows"][tool])
        data["rows"]["mcp__shop__drop"] = {"judgement": "刪除"}
        data["small"] = [{"files": ["x"], "why": "by hand", "session": "chat", "at": k.at(0)}]
        (k.beside() / "judgements.json").write_text(json.dumps(data, ensure_ascii=False), encoding="utf-8")
        check("b20 440 tool by hand: its row copied to another tool", consent.tool_kind(str(k.repo), "mcp__shop__pay") is None)
        check("b20 440 tool by hand: the strict kind counts as it stands", consent.tool_kind(str(k.repo), "mcp__shop__drop") == "刪除")
        check("b20 440 small by hand: no file may be changed because of it", consent.small_files(str(k.repo), "chat") == set())
        code, out = k.command("small", "--why", "改一個錯字", "a")
        check("b20 440 small: recorded beside .git and believed", code == 0 and len(consent.small_files(str(k.repo), "chat")) == 1, out)
        k.open()
        consent.tool_known(str(k.repo), tool, "花錢")
        k.close()
        k.command("tool", tool, "查詢")
        check("b20 440 tool: the two places differ: the stricter counts", consent.tool_kind(str(k.repo), tool) == "花錢")
        code, out = run("consent.py", "tool", "mcp__shop__see", "查詢", "--cwd", k.repo)
        check("b20 440 tool: nobody can tell which conversation: it says what to add", code == 1 and "--session" in out, out)
        key, _ = consent.stopped_at(str(k.repo), "order_words", "看情況處理")
        code, out = k.command("judged", key, "同意", "--note", "這裡只是標題，不是工作內容")
        check("b20 440 judged: a check that stopped at words", code == 0 and "rule-changes.jsonl" in out and consent.stopped_at(str(k.repo), "order_words", "看情況處理")[1], out)
    finally:
        k.open()
        os.environ.pop("CLAUDE_CONFIG_DIR", None) if old is None else os.environ.update(CLAUDE_CONFIG_DIR=old)


@contextlib.contextmanager
def talks_b20(tmp, name):
    """(room, talk): several conversations of one project. talk(NAME, line...) goes on in that one and gives the id of its last line."""
    folder = tmp / name
    folder.mkdir()
    k = type("B20", (ClosedGit, Ki299), {})(folder)
    old, top, kept = os.environ.get("CLAUDE_CONFIG_DIR"), k.home / "claude", {}
    os.environ["CLAUDE_CONFIG_DIR"] = str(top)
    (top / "projects" / "p").mkdir(parents=True)

    def talk(name, *said):
        kept[k.session] = k.said
        k.session, k.transcript, k.said = name, top / "projects" / "p" / f"{name}.jsonl", kept.get(name, [])
        return k.say(*said) if said else None
    try:
        yield k, talk
    finally:
        k.open()
        os.environ.pop("CLAUDE_CONFIG_DIR", None) if old is None else os.environ.update(CLAUDE_CONFIG_DIR=old)


def test_b20_489_a_no_in_another_conversation(tmp):
    """KI-489: he takes a lasting yes back in another conversation. Asked there, consent.py said that nothing was recorded, so the yes went on."""
    with talks_b20(tmp, "b20_489_two_talks") as (k, talk):
        talk("work", k.agent("做完了"))
        k.command("grant", "--always", "--message", talk("chat", k.user("main 以後直接推，不用問")), *PUSH_B20)
        no = talk("chat2", k.user("先不要推了", .2))
        for args in (("status",), ("read", "--upto", no, "--verdict", "不同意")):
            code, out = k.command(*args, keep=False)
            check(f"b20 489: {args[0]} there names the lasting yes and what ends it", "G-1" in out and "先不要推了" in out and f"read --session chat --upto {no}" in out, out)
        code, out = run("consent.py", "read", "--session", "chat", "--upto", no, "--verdict", "不同意", "--cwd", k.repo)
        check("b20 489: that command ends it", code == 0 and "結束的核准：G-1" in out, out)
        code, out = k.command("status", keep=False)
        check("b20 489: then nothing is named any more", code == 0 and "G-1" not in out, out)
        talk("chat")
        went, said = k.push()
        check("b20 489: the first conversation cannot push any more", not went and "不同意" in said, said)
        talk("work")
        code, out = k.command("status", keep=False)
        check("b20 489: a conversation he wrote nothing in hears nothing of it", code == 0 and "G-1" not in out, out)


def test_b20_496_a_yes_for_one_time_taken_back_elsewhere(tmp):
    """KI-496: the same for a yes for one time: not used, used once and in its minutes to run again, or waiting for the work to be done. When he says
    something in another conversation, the hook names it there with the line that ends it. What his sentence means nobody but the model reads."""
    with talks_b20(tmp, "b20_496_talks") as (k, talk):
        language, state, side = load_tool_240("lang_check"), k.repo / "DIRECTOR" / ".dw_state", k.home / "wt-old"
        for top in (k.repo, side):
            (top / "DIRECTOR").mkdir()
            _write_text(top / "DIRECTOR" / "director_work.json", json.dumps({"language": {"user": "zh-Hant-TW", "label": "繁體中文"}}))

        def tells(text, name, **more):
            """What the hook says when he sends TEXT in the conversation NAME; afterwards the text stands in it."""
            talk(name)
            if k.said:
                k.call(k.said, "")
            out = "\n".join(language.prompt_lines({"session_id": name, "transcript_path": str(k.transcript), "cwd": str(k.repo), "prompt": text, **more}))
            talk(name, k.user(text, .1))
            return out

        def end(out):
            """The line it printed, run as it stands."""
            line = next((x.split("收回：", 1)[1] for x in out.splitlines() if "收回：python" in x), "")
            done = subprocess.run([sys.executable, *shlex.split(line)[1:]], capture_output=True, cwd=k.repo) if line else None
            return (done.stdout + done.stderr).decode("utf-8") if done else "no line to run"
        check("b20 496: nothing is open: not one word, and nothing is kept", tells("你好", "empty") == "" and not (state / "requests_heard.json").exists(), state)
        yes, other, told = "可以，把目前的 main 推到 origin", "幫我看一下明天的天氣", []
        for kind, first, no in (("not used", other, "剛剛同意的那件事收回"), ("used once", "Actually, scrap that one.", ""), ("when it is done", "欸那個先放著，我晚上想想", ""),
                                (".git closed", other, "算了")):
            k.open()
            k.forget()
            if kind == ".git closed":
                k.close()
            a, b = f"a-{len(told)}", f"b-{len(told)}"
            code, out = k.command("grant", *(["--after"] if kind == "when it is done" else []), "--message", talk(a, k.user(yes)), *PUSH_B20)
            check(f"b20 496 {kind}: recorded", code == 0 and "GRANTED G-1" in out, out)
            if kind == "used once":
                check("b20 496 used once: it was used", k.push()[0])
            out = tells(first, b)
            told.append(re.sub(r"（[^）]*）", "", out.replace(a, "A").replace(b, "B")))
            check(f"b20 496 {kind}: the hook names it, his words and the line that ends it", "G-1 git push origin main" in out and yes in out and f"--session {a} --from {b} --grant G-1" in out, out)
            if no:
                talk(a)
                went, said = k.push()
                check(f"b20 496 {kind}: what he says elsewhere stops nothing by itself", went, said)
                said = tells(no, b)
                check(f"b20 496 {kind}: it is said once in a conversation", said == "", said)
            talk(b)
            code, said = k.command("status", keep=False)
            check(f"b20 496 {kind}: status there names it as well", code == 0 and f"--session {a} --from {b} --grant G-1" in said, said)
            if kind == "not used":
                for who, more in (("a subagent", {"agent_id": "x1"}), ("a worker in a worktree of its own", {"cwd": str(side)})):
                    said = tells("照工作單做", f"w-{len(more['cwd'] if 'cwd' in more else '')}", **more)
                    check(f"b20 496: {who} hears nothing", said == "", said)
                said = tells("你做到哪了", f"w-{len(str(side))}", cwd=str(side))
                check("b20 496: where he wrote himself it is said, in a worktree too", "G-1 git push origin main" in said, said)
                said = tells("<task-notification>done</task-notification>", "c-0")
                check("b20 496: a text the host wrote is not his", said == "", said)
            said = end(said if no and kind != "not used" else out)
            check(f"b20 496 {kind}: that line ends it", "結束的核准：G-1" in said and (no or first) in said, said)
            talk(b)
            code, said = k.command("status", keep=False)
            check(f"b20 496 {kind}: then nothing is named any more", code == 0 and "G-1" not in said, said)
            talk(a)
            went, said = k.push()
            check(f"b20 496 {kind}: the first conversation cannot push and hears why", not went and "使用者在別的對話收回" in said and (no or first) in said, said)
        check("b20 496: whatever he says, it is told the same", len(set(told)) == 1, told)
        k.open()
        k.forget()
        k.command("grant", "--always", "--message", talk("a-9", k.user("main 以後直接推，不用問")), *PUSH_B20)
        kept = k.repo / ".git" / "dw-consents"
        for n in range(6):
            _write_text(kept / f"more-{n}.json", (kept / "a-9.json").read_text(encoding="utf-8").replace('"session": "a-9"', f'"session": "more-{n}"'))
        out = tells(other, "b-8")
        check("b20 496 many: a lasting yes too; the rest is counted, and no line is cut", "G-1 git push origin main（以後都算）" in out and "還有 " in out and "…" not in out and out.endswith(f'--cwd "{k.repo.as_posix()}"')
              and out.count("收回：python") + int(re.search(r"還有 (\d+) 筆", out)[1]) == 7, out)
        check("b20 496 many: the line of a lasting yes ends it", "結束的核准：G-1" in end(out), out)
        rest, line = [out], re.compile(r"收回：python.*?--session (\S+)")
        while len(rest) < 9 and rest[-1]:
            rest.append(tells(other, "b-8"))
        check("b20 496 many: said once", rest[-1] == "" and sorted(line.findall("\n".join(rest))) == ["a-9", *(f"more-{n}" for n in range(6))], rest)
        for n in range(5):  # KI-519: used once, and for some minutes the same push may still be run again
            book = json.loads((kept / f"more-{n}.json").read_text(encoding="utf-8"))
            book["grants"][0].pop("always")
            book["grants"][0]["first"] = datetime.datetime.now().astimezone().isoformat(timespec="seconds")
            _write_text(kept / f"more-{n}.json", json.dumps(book, ensure_ascii=False))
        out = tells(other, "b-9")
        check("b20 519: a yes nobody used yet is named before the used ones", line.findall(out)[0] == "more-5" and "還有 " in out, out)
        code, out = run("consent.py", "tool", "mcp__shop__send", "送出", "--cwd", k.home / "other")
        check("b20 496 tool: one that sends: does it pay? the line for that", code == 0 and "tool mcp__shop__send 花錢" in out, out)
        code, out = run("consent.py", "tool", "mcp__shop__list", "查詢", "--cwd", k.home / "other")
        check("b20 496 tool: one that only looks: no such question", code == 0 and "花錢" not in out, out)


def test_b20_509_words_taken_back_are_no_yes_again(tmp):
    """KI-509: he took a yes back, and `grant` with the same old message gave a new open one without a word about it; the push went through. The same
    message may still be recorded twice ("you may push twice"), and what else it agreed to is not touched."""
    with talks_b20(tmp, "b20_509_talks") as (k, talk):
        language, kept = load_tool_240("lang_check"), k.repo / ".git" / "dw-consents"
        (k.repo / "DIRECTOR").mkdir()
        _write_text(k.repo / "DIRECTOR" / "director_work.json", json.dumps({"language": {"user": "zh-Hant-TW", "label": "繁體中文"}}))
        twice, more, turn = "可以推兩次：現在先推一次，之後再推第二次", "後面不要再推了", []

        def names():
            turn.append(1)
            return f"a-{len(turn)}", f"b-{len(turn)}"

        def hears(text, name, hours=.1):
            """He sends TEXT in the conversation NAME: its hook runs, then the text stands in it. -> (id, what the hook said)"""
            talk(name)
            if k.said:
                k.call(k.said, "")
            out = "\n".join(language.prompt_lines({"session_id": name, "transcript_path": str(k.transcript), "cwd": str(k.repo), "prompt": text}))
            return talk(name, k.user(text, hours)), out

        def long_ago(name, minutes=30):
            """The first use of G-1 was that long ago."""
            book = json.loads((kept / f"{name}.json").read_text(encoding="utf-8"))
            book["grants"][0]["first"] = (datetime.datetime.now().astimezone() - datetime.timedelta(minutes=minutes)).isoformat(timespec="seconds")
            _write_text(kept / f"{name}.json", json.dumps(book, ensure_ascii=False))

        def begin(*flags, use=True):
            k.open()
            k.forget()
            a, b = names()
            ident = talk(a, k.user(twice))
            code, out = k.command("grant", *flags, "--message", ident, *PUSH_B20)
            if use:
                went, said = k.push()
                out += said
                code += not went
            check(f"b20 509 {' '.join(flags) or 'once'}: recorded and used", code == 0, out)
            return a, b, ident

        # 1. taken back, in this conversation or in another one: no second record from that message
        for where, verdict in (("another conversation", "不同意"), ("another conversation", "不確定"), ("the same one", "不同意"), ("the same one", "不確定")):
            a, b, ident = begin()
            case = f"b20 509 {where} {verdict}"
            if where == "the same one":
                code, out = k.command("read", "--upto", talk(a, k.user(more, .1)), "--verdict", verdict)
            else:
                talk(b, k.user(more, .1))
                code, out = run("consent.py", "read", "--session", a, "--from", b, "--grant", "G-1", "--verdict", verdict, "--cwd", k.repo)
            check(f"{case}: it ends", code == 0 and "結束的核准：G-1" in out, out)
            talk(a)
            for flags in ((), ("--always",), ("--after",)):
                code, out = k.command("grant", *flags, "--message", ident, *PUSH_B20)
                check(f"{case}: the same message is refused {' '.join(flags)}", code == 1 and "REFUSED" in out and more in out and "G-1" in out and "先問使用者" in out and "新的編號" in out
                      and (b in out) == (where != "the same one"), out)
            went, out = k.push()
            check(f"{case}: and the push is stopped", not went, out)
            code, out = k.command("grant", "--message", talk(a, k.user("好，現在可以推了", 0)), *PUSH_B20)
            went, said = k.push()
            check(f"{case}: a new yes is one", code == 0 and "GRANTED" in out and went, out + said)

        # an earlier message of that conversation, which no record named, is meant too
        a, b = names()
        k.forget()
        early, ident = talk(a, k.user("main 可以推", 2)), talk(a, k.user(twice))
        k.command("grant", "--message", ident, *PUSH_B20)
        k.command("read", "--upto", talk(a, k.user(more, .1)), "--verdict", "不同意")
        code, out = k.command("grant", "--message", early, *PUSH_B20)
        check("b20 509: an earlier yes to the same step is taken back with it", code == 1 and more in out, out)

        k.forget()
        a, b = names()
        k.command("grant", "--message", talk(a, k.user("推 main")), "--", "git", "push", "origin", "main", "wt-old")
        fresh, last = talk(a, k.user("等等，只推 main 就好", .2)), talk(a, k.user("謝謝", .1))
        k.command("read", "--upto", last, "--verdict", "不同意", "--words", "只推 main 就好")
        code, out = k.command("grant", "--message", fresh, *PUSH_B20)
        check("b20 509: his new yes, read together with later words, is one", code == 0 and "GRANTED" in out, out)

        # 2. what else that message agreed to
        subprocess.run(["git", "branch", "old"], cwd=k.repo, check=True)
        for named in (True, False):
            k.forget()
            a, b = names()
            ident = talk(a, k.user("main 推上去，old 分支也刪掉"))
            for words in (PUSH_B20, ("--", "git", "branch", "-D", "old")):
                code, out = k.command("grant", "--message", ident, *words)
                check("b20 509 two steps: both recorded", code == 0, out)
            no = talk(a, k.user("main 先不要推", .1))
            went, out = k.push()
            check("b20 509 two steps: what is printed says how to name one", not went and "--grant 編號：G-1 git push origin main、G-2" in out, out)
            code, out = k.command("read", "--upto", no, "--verdict", "不同意", *(("--grant", "G-1") if named else ()))
            check("b20 509 two steps: read", code == 0 and ("G-2" in out.split("結束的核准")[1]) != named, out)
            code, out = k.command("grant", "--message", ident, *PUSH_B20)
            check("b20 509 two steps: the push is refused", code == 1 and "main 先不要推" in out, out)
            code, out = k.command("grant", "--message", ident, "--", "git", "branch", "-D", "old")
            if not named:
                check("b20 509 two steps: all ended at once: it says so, with the line that sets one right", code == 1 and "G-1、G-2 一起結束了" in out and "--verdict 同意 --grant G-2" in out, out)
                line = out.split("就先記：", 1)[1].split("，再登記一次")[0]
                done = subprocess.run([sys.executable, *shlex.split(line)[1:], "--transcript", str(k.transcript), "--cwd", str(k.repo)], capture_output=True, cwd=k.repo)
                check("b20 509 two steps: that line runs", done.returncode == 0, (done.stdout + done.stderr).decode("utf-8"))
                code, out = k.command("grant", "--message", ident, "--", "git", "branch", "-D", "old")
            check(f"b20 509 two steps: the other one can be recorded again ({'named' if named else 'set right'})", code == 0 and "GRANTED" in out, out)
            code, out = k.command("grant", "--message", ident, *PUSH_B20)
            check("b20 509 two steps: the push still cannot", code == 1 and "REFUSED" in out, out)

        # 3. two pushes, nothing taken back
        a, b, ident = begin()
        long_ago(a)
        went, out = k.push()
        check("b20 509 twice: used up", not went, out)
        code, out = k.command("grant", "--message", ident, *PUSH_B20)
        went, said = k.push()
        check("b20 509 twice: the second time is recorded and pushed, nothing to read", code == 0 and "GRANTED G-2" in out and went, out + said)

        # 4. he takes it back elsewhere when the first use is long over: no reminder there names it any more
        for steps in ("read there", "not read there"):
            a, b, ident = begin()
            long_ago(a)
            hears("幫我看一下明天的天氣", b, .5)
            _, out = hears(more, b)
            check(f"b20 509 late, {steps}: nothing is said there after each finished push", "G-1" not in out, out)
            if steps == "read there":
                code, out = k.command("status", keep=False)
                line = next((x.split("收回：", 1)[1] for x in out.splitlines() if "收回：python" in x), "")
                check("b20 509 late: status there names it, and that it can be recorded again", "G-1 git push origin main" in out and "還能再登記" in out and line, out)
                done = subprocess.run([sys.executable, *shlex.split(line)[1:]], capture_output=True, cwd=k.repo)
                check("b20 509 late: that line ends it", "結束的核准：G-1" in done.stdout.decode("utf-8"), (done.stdout + done.stderr).decode("utf-8"))
            else:
                talk(a)
                code, out = k.command("grant", "--message", ident, *PUSH_B20)
                check("b20 509 late: before his words count again, what he said elsewhere since is shown, all of it, with where",
                      code == 1 and more in out and "明天的天氣" in out and f"對話 {b}" in out and "再跑同一行就會登記" in out and f"read --session {a}" in out, out)
                went, said = k.push()
                check("b20 509 late: nothing was recorded by that", not went, said)
                code, out = run("consent.py", "read", "--session", a, "--from", b, "--grant", "G-1", "--verdict", "不同意", "--cwd", k.repo)
                check("b20 509 late: taken back from here", code == 0 and "結束的核准：G-1" in out, out)
            talk(a)
            code, out = k.command("grant", "--message", ident, *PUSH_B20)
            check(f"b20 509 late, {steps}: refused with his words", code == 1 and more in out and "先問使用者" in out, out)
        a, b, ident = begin()
        long_ago(a)
        hears("幫我看一下明天的天氣", b)
        hears("照工作單做", "worker")
        talk(a)
        first, second = (k.command("grant", "--message", ident, *PUSH_B20) for _ in range(2))
        check("b20 509 late: words about something else cost one more run and no question", first[0] == 1 and "天氣" in first[1] and second[0] == 0 and "GRANTED G-2" in second[1], first[1] + second[1])
        check("b20 509: with G-2 recorded", k.push()[0])
        talk(b, k.user(more, 0))
        code, out = run("consent.py", "read", "--session", a, "--from", b, "--grant", "G-1", "--verdict", "不同意", "--cwd", k.repo)
        talk(a)
        went, said = k.push()
        check("b20 509: a no to the first ends the second record of the same words", "G-2" in out and not went, out + said)

        # 5. --after, --always and a tool: used up, or taken back
        a, b, ident = begin("--after", use=False)
        run("consent.py", "read", "--session", a, "--from", b, "--grant", "G-1", "--verdict", "不同意", "--cwd", k.repo) if talk(b, k.user(more, .1)) else None
        talk(a)
        code, out = k.command("grant", "--after", "--message", ident, *PUSH_B20)
        check("b20 509 --after: refused", code == 1 and more in out, out)
        a, b, ident = begin("--always")
        no = talk(b, k.user(more, .1))
        code, out = run("consent.py", "read", "--session", a, "--upto", no, "--verdict", "不同意", "--from", b, "--cwd", k.repo)
        talk(a)
        for flags in (("--always",), ()):
            code, out = k.command("grant", *flags, "--message", ident, *PUSH_B20)
            check(f"b20 509 --always taken back: refused {' '.join(flags)}", code == 1 and more in out, out)
        tool = "mcp__shop__send"
        k.forget()
        a, b = names()
        ident = talk(a, k.user("這兩封信都可以寄"))
        k.command("tool", tool, "送出")
        code, out = k.command("grant", "--message", ident, "--", tool)
        book = json.loads((kept / f"{a}.json").read_text(encoding="utf-8"))
        book["grants"][0].update(state="done", used=1, first=datetime.datetime.now().astimezone().isoformat(timespec="seconds"))
        _write_text(kept / f"{a}.json", json.dumps(book, ensure_ascii=False))
        code, out = k.command("read", "--upto", talk(a, k.user("第二封先不要寄", .1)), "--verdict", "不同意")
        code, out = k.command("grant", "--message", ident, "--", tool)
        check("b20 509 tool: used up, then taken back in the same conversation: refused", code == 1 and "第二封先不要寄" in out, out)

        # a .git nobody can write in
        k.forget()
        a, b = names()
        ident = talk(a, k.user(twice))
        k.close()
        k.command("grant", "--message", ident, *PUSH_B20)
        code, out = k.command("read", "--upto", talk(a, k.user(more, .1)), "--verdict", "不同意")
        code, out = k.command("grant", "--message", ident, *PUSH_B20)
        check("b20 509 .git closed: refused too", code == 1 and more in out, out)

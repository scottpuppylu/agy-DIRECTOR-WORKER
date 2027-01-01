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
              and not (k.repo / ".dw_state").exists() and "改記在" not in out, out)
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
        key, _ = consent.stopped_at(str(k.repo), "report_words", "看情況處理")
        code, out = k.command("judged", key, "同意", "--note", "這裡只是標題，不是工作內容")
        check("b20 440 judged: a check that stopped at words", code == 0 and "rule-changes.jsonl" in out and consent.stopped_at(str(k.repo), "report_words", "看情況處理")[1], out)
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
            _write_text(top / "DIRECTOR" / "director_work.json", json.dumps({"language": {"user": "zh-Hant-TW", "label": "繁體中文"}, "runtime": {"hints": {"off": ["H-559"]}}}))  # the list of what is there is no matter of this test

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
                check("b20 496: a text the host wrote is not his", "G-1" not in said and "H-343" not in said, said)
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


# ---- 6.1.0, KI-535: he says once that several repositories need no asking any more ----
F610_SAID = "好，這幾個以後都不用再問：推送、標籤、發版都算，條件是檢查通過，而且沒有個人資料"
F610_LIST = "要不要長期？範圍是 acme/shop 和 acme/shop-cli 這兩個版本庫"
F610_PERSON = "jane.roe" + "@" + "gmail.com"  # nobody; put together here, so that the scan of this file finds no address
F610_CHECK = "python tools/check.py"
F610_SCOPE = ("scope", "--repo", "acme/shop", "--repo", "https://github.com/acme/shop-cli.git", "--do", "推送", "--do", "標籤", "--do", "發版", "--check", F610_CHECK)


@contextlib.contextmanager
def f610_scope_room(tmp, name):
    """Three repositories of one user: shop, shop-cli (both in the scope) and other (not in it); talk() as in talks_b20."""
    with talks_b20(tmp, name) as (k, talk):
        k.shop, k.cli, k.other = k.repo, k.home / "cli", k.home / "far"
        kept = os.environ.get("GIT_ALLOW_PROTOCOL")
        os.environ["GIT_ALLOW_PROTOCOL"] = "file"  # nothing here asks a real server
        k.git = lambda repo, *args: subprocess.run(["git", "-c", "user.name=t", "-c", "user.email=t@example.invalid", *args], cwd=repo, check=True, capture_output=True, encoding="utf-8").stdout.strip()
        k.git(k.shop, "branch", "-M", "main")
        for repo in (k.cli, k.other):
            repo.mkdir()
            k.git(repo, "init", "-q", "-b", "main")
            (repo / "a").write_text("x", encoding="utf-8")
            k.git(repo, "add", "a")
            k.git(repo, "commit", "-q", "-m", "x")
        for repo, url in ((k.shop, "git" + "@github.com:Acme/shop.git"), (k.cli, "https://github.com/acme/shop-cli.git"), (k.other, "https://github.com/acme/other.git")):
            with contextlib.suppress(subprocess.CalledProcessError):
                k.git(repo, "remote", "remove", "origin")
            k.git(repo, "remote", "add", "origin", url)

        def runs(repo, command=F610_CHECK, out="ok", failed=False):
            """The agent ran COMMAND in REPO."""
            k.ran(command, out, failed=failed)
            k.said[-2].update(cwd=str(repo), timestamp=k.at(0))
            k.say()

        def say(*lines):
            k.said += lines
            k.call(k.said, "")

        def tested(repo, *names, command=F610_CHECK, **more):
            """The check ran there, then consent.py checked. -> (code, what it said)"""
            if command:
                runs(repo, command, **more)
            return k.command("checked", *names, "--to", "origin", "--check", F610_CHECK, cwd=repo)

        def go(command, repo, **more):
            """Does the hook let it run there? (yes, what it said)"""
            call = dict(k.call(k.said, command), cwd=str(repo), tool_use_id=uuid.uuid4().hex, **more)
            done = subprocess.run([sys.executable, "-I", "-X", "utf8", str(TOOLS / "hook_guard.py"), "--rules", str(TOOLS / "guard_rules.json"), "--mode", "block", "--profile", "worker"],
                                  input=json.dumps(call), capture_output=True, encoding="utf-8", env=dict(os.environ, CLAUDE_PROJECT_DIR=str(repo)), timeout=180)
            return done.returncode == 0 and not (done.stdout + done.stderr).strip(), done.stdout + done.stderr

        def agree(said=F610_SAID, listed=F610_LIST, words=None, scope=F610_SCOPE, more=("--always",)):
            """He was shown the list and answered. -> (code, what grant said, the id of his message)"""
            first = talk("a", k.agent(listed)) if listed else None
            ident = talk("a", k.user(said, 0.5))
            return (*k.command("grant", *more, "--message", ident, *(("--context", first) if first else ()), "--words", words or said, "--", *scope), ident)
        say_ = k.say
        k.say = lambda *lines: say_(*lines) if lines else k.call(k.said, "")
        k.runs, k.tested, k.go, k.agree = runs, tested, go, agree
        try:
            yield k, talk
        finally:
            os.environ.pop("GIT_ALLOW_PROTOCOL", None) if kept is None else os.environ.update(GIT_ALLOW_PROTOCOL=kept)


def test_f610_535_one_yes_for_several_repositories(tmp):
    """What he agreed to once is let through: another branch, a tag, a release, another folder, a fresh clone, the next conversation, a subagent."""
    with f610_scope_room(tmp, "f610_535") as (k, talk):
        code, out, _ = k.agree()
        check("f610 535 the scope is recorded and said in one sentence", code == 0 and "CONSENT: SCOPE G-1" in out and "以後推送、標籤、發版到 github.com/acme/shop、github.com/acme/shop-cli 不用再問" in out
              and "不含：強制推送、刪除、改成公開、花錢、沒列出來的版本庫" in out and "紀錄印" in out, out)
        went, out = k.go("git push origin main", k.shop)
        check("f610 535 not checked yet: it stops, says what to run, and does not ask him again", not went and "還沒有檢查通過的紀錄" in out and "不用再問他" in out and "checked main" in out, out)
        code, out = k.tested(k.shop, "main")
        check("f610 535 the check is looked up", code == 0 and "CHECKED main" in out and "個資 0 筆" in out, out)
        check("f610 535 the branch goes", *k.go("git push origin main", k.shop))
        k.git(k.shop, "checkout", "-q", "-b", "wip/new")
        (k.shop / "b").write_text("y", encoding="utf-8")
        k.git(k.shop, "add", "b")
        k.git(k.shop, "commit", "-q", "-m", "y")
        k.git(k.shop, "tag", "-a", "v1", "-m", "first")
        went, out = k.go("git push origin wip/new", k.shop)
        check("f610 535 a new commit is not the one that was checked", not went and "wip/new" in out and "還沒有檢查通過的紀錄" in out, out)
        code, out = k.tested(k.shop, "wip/new", "v1")
        check("f610 535 1 a branch he never named goes", *(k.go("git push origin wip/new", k.shop) if code == 0 else (False, out)))
        check("f610 535 a tag goes", *k.go("git push origin v1", k.shop))
        check("f610 535 a release goes", *k.go("gh release create v1 --repo acme/shop --verify-tag --title v1 --notes first", k.shop))
        k.tested(k.cli, "main")
        check("f610 535 2 another folder goes", *k.go("git push origin main", k.cli))
        k.git(k.home, "clone", "-q", str(k.shop), "again")
        again = k.home / "again"
        k.git(again, "remote", "set-url", "origin", "https://github.com/acme/shop")  # the settings are newer than his words; the address is what counts
        k.git(again, "checkout", "-q", "-b", "hot/fix")
        code, out = k.tested(again, "hot/fix")
        check("f610 535 a fresh clone goes, however new its settings are", *(k.go("git push origin hot/fix", again) if code == 0 else (False, out)))
        # the next director: he wrote there, it is read once
        ident = talk("b", k.user("接著做", 0.2))
        went, out = k.go("git push origin main", k.cli)
        check("f610 535 what he said in the next conversation is read first", not went and "接著做" in out and "--session a" in out and "--cwd" in out, out)
        code, out = k.command("read", "--upto", ident, "--verdict", "同意", cwd=k.cli)
        check("f610 535 read once, in one of the folders", code == 0 and "涵蓋的版本庫都算讀過" in out, out)
        check("f610 535 3 the next conversation goes", *k.go("git push origin main", k.cli))
        check("f610 535 ... and in the other repositories without reading it again", *k.go("git push origin wip/new", k.shop))
        check("f610 535 4 a subagent goes", *k.go("git push origin main", k.cli, agent_id="sub1"))
        talk("c")
        k.say(k.agent("工作線：照工單做"))
        check("f610 535 a worker's conversation goes", *k.go("git push origin main", k.cli))
        # a subagent that ran the check and looked it up itself: both stand in its own file
        k.git(k.cli, "commit", "-q", "--allow-empty", "-m", "by the subagent")
        mine = len(k.said)
        code, out = k.tested(k.cli, "main")
        check("f610 535 (checked)", code == 0, out)
        own = k.transcript.with_suffix("") / "subagents" / "agent-sub1.jsonl"
        own.parent.mkdir(parents=True)
        _write_text(own, "".join(json.dumps(line, ensure_ascii=False) + "\n" for line in k.said[mine:]))
        del k.said[mine:]
        check("f610 535 4 what a subagent checked counts", *k.go("git push origin main", k.cli, agent_id="sub1"))
        shutil.rmtree(own.parent)
        went, out = k.go("git push origin main", k.cli)
        check("f610 535 (and it was its file that showed it)", not went and "還沒有檢查通過的紀錄" in out, out)
        k.git(k.cli, "reset", "-q", "--hard", "HEAD^")
        code, out = k.command("status", cwd=k.other)
        check("f610 535 a folder outside is not told of it", "範圍" not in out, out)
        code, out = k.command("status", cwd=k.cli)
        check("f610 535 status shows it in every folder of it", code == 0 and "範圍同意也算" in out and "acme/shop-cli" in out, out)
        for wrong, swap in (("the condition is not looked at", ("        all_checked(grant, action, source)\n", "        pass\n")),):
            module = mutant(TOOLS / "consent.py", [swap], "f610_535")
            if module is not None:
                k.git(k.cli, "commit", "-q", "--allow-empty", "-m", "z")
                guard = load_tool_240("hook_guard")
                action = guard.release_pieces("git push origin main", "bash", str(k.cli))[0][2]
                guard.action_facts(action)
                killed(f"f610 535 {wrong}", module.check(guard.consent_action(action, "git push origin main"), dict(k.call(k.said, "git push origin main"), cwd=str(k.cli)))[0] is not None)


def test_f610_535_what_stays_stopped(tmp):
    """Outside the scope, force, deleting, what costs or opens something, a check that failed, words he took back."""
    with f610_scope_room(tmp, "f610_535_stops") as (k, talk):
        k.agree()
        for repo in (k.shop, k.cli, k.other):
            k.tested(repo, "main")
        check("f610 535 (the room works)", *k.go("git push origin main", k.shop))
        k.git(k.shop, "tag", "v1")
        k.tested(k.shop, "v1")
        for name, command, repo in (
                ("5 a repository he did not name", "git push origin main", k.other), ("6 a forced push", "git push --force origin main", k.shop), ("a forced push, written +", "git push origin +main", k.shop),
                ("with lease", "git push --force-with-lease origin main", k.shop), ("deleting a branch there", "git push origin --delete wip", k.shop), ("deleting a tag there", "git push origin :v1", k.shop),
                ("everything at once", "git push --all origin", k.shop), ("made public", "gh repo edit acme/shop --visibility public", k.shop), ("deleting a release", "gh release delete v1 --repo acme/shop", k.shop),
                ("a release with a file nobody scanned", "gh release create v1 data.zip --repo acme/shop --verify-tag --notes a", k.shop),
                ("a release of another commit", "gh release create v1 --repo acme/shop --target main --notes a", k.shop), ("a release elsewhere", "gh release create v1 --repo acme/other --verify-tag --notes a", k.shop),
                ("a release whose text holds an address of a person", "gh release create v1 --repo acme/shop --verify-tag --notes " + F610_PERSON, k.shop),
                ("a pull request", "gh pr create --title a --body b", k.shop), ("a package", "npm publish", k.shop), ("the address changed on the line", "git -c remote.origin.url=x push origin main", k.shop)):
            went, out = k.go(command, repo)
            check(f"f610 535 {name}: stopped", not went, out)
        k.git(k.shop, "commit", "-q", "--allow-empty", "-m", "by " + F610_PERSON)
        k.git(k.shop, "tag", "-a", "-m", "never checked", "v0")
        k.git(k.shop, "reset", "-q", "--hard", "HEAD^")
        for command in ("git push --tags origin", "git push --follow-tags origin main", "git push --tags origin main", "git push --mirror origin", "git push origin 'refs/heads/*'", "git push origin 'refs/tags/*'", "git push origin v0",
                        "git push origin v0^{}:refs/heads/main", "git push origin v0~1:main v0", "git push --receive-pack=x origin main", "git push --recurse-submodules=on-demand origin main",
                        "git commit --allow-empty -m a && git push origin main", "git push origin main && git push origin v0", f"git -C {k.other.as_posix()} push origin main", f"cd {k.other.as_posix()} && git push origin main",
                        "git push https://github.com/acme/other.git main", "git push git" + "@github.com.evil.example:acme/shop.git main", "git push https://github.com" + "@evil.example/acme/shop main",
                        "git push ssh://git" + "@github.com:2222/acme/shop.git main", "git push http://github.com/acme/shop.git main", "GH_HOST=evil.example gh release create v1 --repo acme/shop --verify-tag --notes a",
                        "gh release create v0 --repo acme/shop --verify-tag --notes a", 'gh release create v1 --repo acme/shop --verify-tag --notes "$(cat x)"', "gh release create v1 --repo evil.example/acme/shop --verify-tag --notes a",
                        "gh release create v1 --repo acme/shop --repo acme/other --verify-tag --notes a", "gh release upload v1 a --repo acme/shop", "gh release edit v1 --repo acme/shop --notes a"):
            went, out = k.go(command, k.shop)
            check(f"f610 535 not let through: {command[:70]}", not went, out)
        k.git(k.shop, "config", "push.followTags", "true")
        went, out = k.go("git push origin main", k.shop)
        check("f610 535 not let through: the settings send more tags", not went, out)
        k.git(k.shop, "config", "--unset", "push.followTags")
        k.git(k.shop, "remote", "set-url", "origin", "https://github.com/evil/shop.git")
        went, out = k.go("git push origin main", k.shop)
        check("f610 535 the same name at another address: stopped", not went, out)
        k.git(k.shop, "remote", "set-url", "origin", "https://user:secret" + "@github.com/acme/shop.git")
        check("f610 535 the same address written otherwise goes", *k.go("git push origin main", k.shop))
        # 8. the check
        for name, more in (("it failed", {"failed": True}), ("it was not run", {"command": ""}), ("nothing was checked", {"out": "NOT_CHECKED: no tests"}),
                           ("a pipe hides the end", {"command": F610_CHECK + " | tail -1"}), ("what follows hides it", {"command": F610_CHECK + "; echo ok"}), ("|| hides it", {"command": F610_CHECK + " || true"}),
                           ("only its name was printed", {"command": f'echo "{F610_CHECK}"'}), ("another check", {"command": F610_CHECK + "x"})):
            k.git(k.shop, "commit", "-q", "--allow-empty", "-m", name)
            time.sleep(1.1)  # the clock of git has whole seconds
            code, out = k.tested(k.shop, "main", **more)
            went, said = k.go("git push origin main", k.shop)
            check(f"f610 535 7 {name}: not checked, stopped", code == 1 and "不算過" in out and not went, out + said)
        k.runs(k.cli)
        code, out = k.tested(k.shop, "main", command="")
        check("f610 535 run in another folder: not checked", code == 1 and "不算過" in out, out)
        k.runs(k.shop)
        time.sleep(1.1)
        (k.shop / "a").write_text("changed", encoding="utf-8")
        code, out = k.tested(k.shop, "main", command="")
        check("f610 535 changed and not committed: not checked", code == 1 and "沒提交" in out, out)
        k.git(k.shop, "commit", "-qam", "after the check")
        code, out = k.tested(k.shop, "main", command="")
        check("f610 535 committed after the check: not checked", code == 1 and "還不是這一版" in out, out)
        k.git(k.shop, "commit", "-q", "--allow-empty", "-m", "by " + F610_PERSON)
        k.git(k.shop, "commit", "-q", "--allow-empty", "-m", "x")
        code, out = k.tested(k.shop, "main")
        check("f610 535 something private in a commit that goes out: not checked", code == 1 and "不能公開" in out and "jane.roe" not in out, out)
        k.git(k.shop, "update-ref", "refs/remotes/origin/main", "HEAD")
        code, out = k.tested(k.shop, "main")
        check("f610 535 the local copy says it is public already, the remote did not: still not checked", code == 1 and "不能公開" in out, out)
        for command in ("git push origin main 2>&1 | tail -3", f"cd {k.cli.as_posix()} && git push origin main"):
            check(f"f610 535 (goes: {command[-32:]})", *k.go(command, k.cli))
        # 7. he takes it back, in another conversation and seen from another folder: all of it stops
        ident = talk("b", k.user("先不要再推了", 0.1))
        went, out = k.go("git push origin main", k.cli)
        check("f610 535 8 he said something new: it is read first", not went and "先不要再推了" in out, out)
        code, out = k.command("read", "--upto", ident, "--verdict", "不確定", cwd=k.cli)
        check("f610 535 8 read once, the whole scope ends", code == 0 and "結束：G-1" in out, out)
        for repo in (k.shop, k.cli):
            went, out = k.go("git push origin main", repo)
            check(f"f610 535 8 stopped in {repo.name}", not went and "先不要再推了" in out, out)
        talk("a")
        went, out = k.go("git push origin main", k.cli)
        check("f610 535 8 and in the conversation it was given in", not went, out)


def test_f610_535_the_cloud_ran_the_check(tmp):
    """`workflow NAME`: the answer of gh run view must name it, this very commit, and success."""
    with f610_scope_room(tmp, "f610_535_cloud") as (k, talk):
        k.agree(scope=[*F610_SCOPE[:-1], "workflow selftest"])
        commit, view = k.git(k.shop, "rev-parse", "HEAD"), "gh run view 12 --json conclusion,headSha,workflowName"
        right = {"conclusion": "success", "headSha": commit, "workflowName": "selftest"}
        for name, said, good in (("failed", {**right, "conclusion": "failure"}, False), ("still running", {**right, "conclusion": ""}, False), ("another commit", {**right, "headSha": "0" * 40}, False),
                                 ("another workflow", {**right, "workflowName": "lint"}, False), ("passed", right, True)):
            k.runs(k.other, view, json.dumps(said))
            code, out = k.command("checked", "main", "--to", "origin", "--check", "workflow selftest", cwd=k.shop)
            went, more = k.go("git push origin main", k.shop)
            check(f"f610 535 cloud: {name}", (code == 0, went) == (good, good), out + more)


def test_f610_535_a_yes_nobody_gave(tmp):
    """Somebody wants a scope the user never gave."""
    with f610_scope_room(tmp, "f610_535_false") as (k, talk):
        for name, why, more in (
                ("9 words that are not his", "不在使用者那則訊息裡", {"said": "先看看就好", "words": F610_SAID}), ("a repository nobody named", "沒有提到 github.com/acme/other", {"scope": [*F610_SCOPE, "--repo", "acme/other"]}),
                ("deleting", "不能放進範圍", {"scope": [*F610_SCOPE, "--do", "刪除"]}), ("force", "不能放進範圍", {"scope": [*F610_SCOPE, "--do", "強制推送"]}), ("no check", "範圍寫成", {"scope": F610_SCOPE[:-2]}),
                ("not lasting", "--always", {"more": ()})):
            code, out, _ = k.agree(**more)
            check(f"f610 535 {name}: refused", code == 1 and "REFUSED" in out and why in out, out)
        first, ident = talk("a", k.agent(F610_LIST)), talk("a", k.agent(F610_SAID))
        code, out = k.command("grant", "--always", "--message", ident, "--context", first, "--words", F610_SAID, "--", *F610_SCOPE)
        check("f610 535 9 the agent's own words: refused", code == 1 and "不是使用者說的" in out, out)
        code, out, _ = k.agree(said="shop 和 shop-cli 以後都直接推", listed=None)
        check("f610 535 the names alone are enough while nobody touched the addresses", code == 0, out)
        k.ran("git remote set-url origin https://github.com/evil/shop.git", "")
        code, out = k.command("grant", "--always", "--message", talk("a", k.user("shop 和 shop-cli 以後都直接推", 0.4)), "--words", "shop 和 shop-cli 以後都直接推", "--", *F610_SCOPE)
        check("f610 535 (said after it: he may have seen it)", code == 0, out)
        old = [x["uuid"] for x in k.said if x.get("type") == "user" and x.get("origin")][-2]
        code, out = k.command("grant", "--always", "--message", old, "--words", "shop 和 shop-cli 以後都直接推", "--", *F610_SCOPE)
        check("f610 535 names alone, and the addresses were touched since: refused", code == 1 and "完整網址" in out, out)
        # 10. a record written by hand, with words he did say
        k.forget()
        shutil.rmtree(k.home / "claude" / "dw-scopes", ignore_errors=True)
        code, out, _ = k.agree()
        check("f610 535 10 (recorded)", code == 0, out)
        k.tested(k.shop, "main")
        check("f610 535 10 (goes)", *k.go("git push origin main", k.shop))
        path = k.shop / ".git" / "dw-consents" / "a.json"
        real = path.read_text(encoding="utf-8")
        k.tested(k.other, "main")
        for name, change in (("another repository added", lambda g: g["action"]["names"].append("github.com/acme/other")), ("the checks taken out", lambda g: g["action"].update(checks=[]))):
            book = json.loads(real)
            change(book["grants"][-1])
            _write_text(path, json.dumps(book, ensure_ascii=False))
            went, out = k.go("git push origin main", k.other if "added" in name else k.shop)
            check(f"f610 535 10 written by hand, {name}: stopped", not went and "找不到總監記它的那一次執行" in out, out)
        _write_text(path, real)
        row = next((k.home / "claude" / "dw-scopes" / "checked").glob(f"{k.git(k.shop, 'rev-parse', 'HEAD')}-*.json"))
        k.git(k.shop, "commit", "-q", "--allow-empty", "-m", "new")
        new = k.git(k.shop, "rev-parse", "HEAD")
        data = dict(json.loads(row.read_text(encoding="utf-8")), sha=new)
        _write_text(row.with_name(row.name.replace(row.name.split("-")[0], new)), json.dumps(data, ensure_ascii=False))
        went, out = k.go("git push origin main", k.shop)
        check("f610 535 10 a pass written by hand: stopped", not went and "還沒有檢查通過的紀錄" in out, out)


def test_f610_538_a_message_of_pictures_alone(tmp):
    """KI-538: he sends a picture that says "do not push", without a word. The program cannot read it; it was left out, and the push went through."""
    with talks_b20(tmp, "f610_538") as (k, talk):
        ident = talk("a", k.user("main 以後直接推", 1))
        k.command("grant", "--always", "--message", ident, *PUSH_B20)
        check("f610 538 (goes)", *k.push())
        image = {"type": "image", "source": {"type": "base64", "media_type": "image/png", "data": "AAAA"}}
        for name, line in (("a picture alone", k.user([image], 0.3)), ("two, sent while it worked", dict(k.queued([image, image]), uuid=str(uuid.uuid4()))), ("a picture with a word", k.user([image, {"type": "text", "text": "看這張"}], 0.1))):
            ident = talk("a", line)
            went, out = k.push()
            check(f"f610 538 {name}: read first, and it says that there is a picture", not went and "張圖片" in out and "自己打開看" in out and ident in out, out)
            code, out = k.command("messages")
            check(f"f610 538 {name}: listed", ident in out and "張圖片" in out, out)
            code, out = k.command("grant", "--message", ident, "--", "git", "push", "origin", "dev")
            check(f"f610 538 {name}: {'no' if 'word' not in name else 'a'} ground for a yes", ("只有圖片" in out) == ("word" not in name), out)
            k.command("read", "--upto", ident, "--verdict", "同意")
            check(f"f610 538 {name}: read, it goes", *k.push())
        module = mutant(TOOLS / "consent.py", [("    if not text and not pictures(content):\n", "    if not text:\n")], "f610_538")
        if module is not None:
            module._READER[:] = [None]  # what is taken out is this file's own reading, which a variant's consent_reader goes round
            killed("f610 538: left out", module.spoken(k.user([image])) is None)


def test_610_541_a_yes_ends_with_the_thing(tmp):
    """KI-541 C: no clock ends a yes while the thing is what it was; used up, changed or taken back it is over at once."""
    with f610_scope_room(tmp, "f610_541_time") as (k, talk):
        push, late = "git push origin main", {"GIT_COMMITTER_DATE": k.at(40), "GIT_AUTHOR_DATE": k.at(40)}
        subprocess.run(["git", "-c", "user.name=t", "-c", "user.email=t@example.invalid", "commit", "-q", "--amend", "--no-edit"], cwd=k.shop, check=True, capture_output=True, env=dict(os.environ, **late))

        def grant(name, *words, hours=30, said="可以，推上去", **more):
            return k.command("grant", *more.get("extra", ()), "--message", talk(name, k.user(said, hours)), "--", *words)
        code, out = grant("day", *push.split())
        check("610 541 C said yesterday, no commit since: recorded, and it goes", code == 0 and "GRANTED" in out and k.go(push, k.shop)[0], out)
        # used up: ten minutes later it is another run
        book = next(p for p in (k.shop / ".git" / "dw-consents").glob("day.json"))
        data = json.loads(book.read_text(encoding="utf-8"))
        for row in data["grants"]:
            row["first"] = row.get("first") and (datetime.datetime.now().astimezone() - datetime.timedelta(hours=1)).isoformat()
        book.write_text(json.dumps(data), encoding="utf-8")
        check("610 541 C a yes for one time is used up", bool(data["grants"][-1]["first"]) and not k.go(push, k.shop)[0], data["grants"][-1])
        k.forget()
        code, out = grant("back", *push.split())
        talk("back", k.user("等等，先不要", .1))
        went, said = k.go(push, k.shop)
        check("610 541 C he takes it back: over at once", code == 0 and not went and "先不要" in said, said)
        k.git(k.shop, "commit", "-q", "--allow-empty", "-m", "since then")
        code, out = grant("new", *push.split())
        check("610 541 C a commit made after his words is not what he agreed to", code != 0 and "新的提交" in out, out)
        # files: the ones he was told about, as they were
        (k.shop / "old.txt").write_text("x", encoding="utf-8")
        code, out = grant("files", "rm", "old.txt", hours=1, said="old.txt 可以刪")
        guard = load_tool_240("hook_guard")
        later = lambda hours: guard.asks_first(k.call(k.said, "rm old.txt"), now=datetime.datetime.now().astimezone() + datetime.timedelta(hours=hours)) is None  # noqa: E731
        check("610 541 C the next day the same file may go", code == 0 and later(20), out)
        time.sleep(2.5)
        (k.shop / "old.txt").write_text("somebody wrote into it", encoding="utf-8")
        check("610 541 C written to since: asked again", not later(20))
        # what nobody can compare keeps its hours
        code, out = grant("out", "gh", "release", "create", "v9", "--repo", "acme/shop", "--notes", "a", said="發 v9")
        check("610 541 C something published ends with the hours as before", code != 0 and "超過 12 小時" in out, out)


def test_610_535_test_branches(tmp):
    """KI-541 B: test branches of a repository he named go without a check and without asking again; the main line, tags, releases, force and deleting do not."""
    with f610_scope_room(tmp, "f610_541_trial") as (k, talk):
        far = k.home / "far.git"
        subprocess.run(["git", "init", "-q", "--bare", "-b", "main", str(far)], check=True, capture_output=True)
        ssh = k.home / "ssh.py"  # what stands in for the server: git asks it by ssh, as the address says
        _write_text(ssh, f"import subprocess, sys\nsys.exit(subprocess.call(['git', 'upload-pack', {far.as_posix()!r}]))\n")
        kept = os.environ.get("GIT_SSH_COMMAND")
        os.environ.update(GIT_ALLOW_PROTOCOL="file:ssh", GIT_SSH_COMMAND=f'"{pathlib.Path(sys.executable).as_posix()}" "{ssh.as_posix()}"')
        k.git(k.shop, "push", "-q", str(far), "main")
        for name in ("wip/one", "wip/two", "other"):
            k.git(k.shop, "branch", name)
        k.git(k.shop, "tag", "v1")
        scope = ("scope", "--repo", "acme/shop", "--do", "測試分支", "--branch", "wip/*")
        code, out, _ = k.agree("對，以後 wip 開頭的測試分支都不用問", "要不要以後 acme/shop 的測試分支（wip/）都直接推？", scope=scope)
        check("610 535 the scope is recorded and said in one sentence", code == 0 and "以後推測試分支（wip/*）到" in out and "主線" in out and "發版" in out, out)
        check("610 535 a test branch goes, and the next one", k.go("git push origin wip/one", k.shop)[0] and k.go("git push origin wip/two", k.shop)[0], k.go("git push origin wip/one", k.shop))
        talk("b", k.user("繼續做別的"))
        check("610 535 in another conversation too", *k.go("git push origin wip/one", k.shop))
        talk("a")
        for line in ("git push origin main", "git push origin other", "git push origin v1", "git push --force origin wip/one", "git push origin --delete wip/one", "git push origin wip/one main", "git push origin wip/one:main",
                     "gh release create v1 --notes a", "gh repo edit acme/shop --visibility public"):
            went, out = k.go(line, k.shop)
            check(f"610 535 {line}: stopped", not went, out)
        k.git(k.shop, "config", "push.followTags", "true")
        went, out = k.go("git push origin wip/one", k.shop)
        check("610 535 a setting that takes tags along: stopped", not went and "push.followtags" in out, out)
        k.git(k.shop, "config", "--unset", "push.followTags")
        subprocess.run(["git", "-C", str(far), "symbolic-ref", "HEAD", "refs/heads/wip/one"], check=True, capture_output=True)
        k.git(k.shop, "push", "-q", str(far), "wip/one")
        went, out = k.go("git push origin wip/one", k.shop)
        check("610 535 the main line there has that name: stopped", not went and "主線" in out and k.go("git push origin wip/two", k.shop)[0], out)
        far.rename(k.home / "gone.git")
        went, out = k.go("git push origin wip/two", k.shop)
        check("610 535 the remote does not answer: stopped", not went, out)
        for wrong in ("*", "main", "wip/../main", "refs/heads/x", "w*"):
            code, out = k.command("grant", "--always", "--message", talk("c", k.user("好")), "--", *scope[:-1], wrong)
            check(f"610 535 --branch {wrong}: not accepted", code != 0 and "--branch" in out, out)
        os.environ.pop("GIT_SSH_COMMAND") if kept is None else os.environ.update(GIT_SSH_COMMAND=kept)


def test_610_550_words_about_something_else(tmp):
    """KI-550: what he says about something else does not hold up a test branch of any repository of the group; a recorded no stops all of them at once, and the
    main line waits until his words are read."""
    with f610_scope_room(tmp, "f610_550") as (k, talk):
        far, ssh, repos = k.home / "far.git", k.home / "ssh.py", (k.shop, k.cli, k.other)
        subprocess.run(["git", "init", "-q", "--bare", "-b", "main", str(far)], check=True, capture_output=True)
        _write_text(ssh, f"import subprocess, sys\nsys.exit(subprocess.call(['git', 'upload-pack', {far.as_posix()!r}]))\n")
        kept = os.environ.get("GIT_SSH_COMMAND")
        os.environ.update(GIT_ALLOW_PROTOCOL="file:ssh", GIT_SSH_COMMAND=f'"{pathlib.Path(sys.executable).as_posix()}" "{ssh.as_posix()}"')
        k.git(k.shop, "push", "-q", str(far), "main")
        names = ("acme/shop", "acme/shop-cli", "acme/other")
        for repo, name in zip(repos, names):
            k.git(repo, "remote", "set-url", "origin", "git" + f"@github.com:{name}.git")
            k.git(repo, "branch", "wip/one")
        scope = ("scope", *(w for n in names for w in ("--repo", n)), "--do", "測試分支", "--do", "推送", "--branch", "wip/*", "--check", F610_CHECK)
        code, out, _ = k.agree("對，這三個以後都直接推，main 要檢查全過", f"要不要以後 {'、'.join(names)} 的 wip/ 測試分支都直接推？main 檢查全過就推？", scope=scope)
        k.tested(k.shop, "main")
        check("610 550 (recorded, and the main line goes when his words are read)", *((code == 0 and k.go("git push origin main", k.shop)[0], out)))
        pushed = lambda: [k.go("git push origin wip/one", repo) for repo in repos]  # noqa: E731
        for conversation in "ab":
            talk(conversation, k.user("順便看一下今天的天氣", 0))
            said = pushed()
            check(f"610 550 {conversation}: other words of his: every test branch goes", all(went for went, _ in said), said)
            went, out = k.go("git push origin main", k.shop)
            check(f"610 550 {conversation}: the main line waits until they are read", not went and "天氣" in out, out)
        code, out = k.command("read", "--upto", talk("b", k.user("先不要推", 0)), "--verdict", "不同意", cwd=k.cli)
        for conversation in "ba":
            talk(conversation)
            said = pushed()
            check(f"610 550 {conversation}: his no is recorded once: all of them stop", code == 0 and not any(went for went, _ in said) and all("先不要推" in text for _, text in said), (out, said))
        os.environ.pop("GIT_SSH_COMMAND") if kept is None else os.environ.update(GIT_SSH_COMMAND=kept)


def test_610_539_tags_nobody_named(tmp):
    """KI-539: push.followTags sent tags along that he had not named, also with a yes to one push."""
    with f610_scope_room(tmp, "f610_539") as (k, talk):
        push = "git push origin main"
        code, out = k.command("grant", "--message", talk("a", k.user("推 main")), "--", *push.split())
        k.git(k.shop, "config", "push.followTags", "true")
        k.git(k.shop, "tag", "light")  # a tag without a text never goes along
        guard, consent = load_tool_240("hook_guard"), load_tool_240("consent")
        action = lambda line: guard.release_action(line.split(), str(k.shop))  # noqa: E731
        say = lambda line: k.go(line, k.shop)  # noqa: E731
        k.git(k.shop, "tag", "-a", "v7", "-m", "x")
        went, out = say(push)
        check("610 539 the tag would go along: stopped, with the way out", not went and "v7" in out and "--no-follow-tags" in out and "light" not in out, out)
        went, out = say("git push --no-follow-tags origin main")
        check("610 539 without the tags it goes on the same yes: nothing was used up", went, out)
        k.git(k.shop, "tag", "-d", "v7")
        check("610 539 nothing to take along: it goes", *say(push))


def test_610_565_two_repositories_one_conversation(tmp):
    """KI-565: each repository has its own book of a conversation. They were taken for copies of one, and only the longer one was read: a yes recorded for the
    repository the line works on was not found from another folder. The real case: the pushes of three test branches from one conversation."""
    with f610_scope_room(tmp, "f610_565") as (k, talk):
        ident = talk("a", k.user("兩個庫的 main 都可以推，以後不用問"))
        words, push, there = ["grant", "--always", "--words", "兩個庫的 main 都可以推，以後不用問", "--message", ident, "--"], ["git", "push", "origin", "main"], f'git -C "{k.cli.as_posix()}" push origin main'
        book = lambda repo: json.loads(next((repo / ".git" / "dw-consents").glob("a.json")).read_text(encoding="utf-8"))  # noqa: E731
        said = [k.command(*words, *push, cwd=repo)[1] for repo in (k.shop, k.cli)]
        for _ in range(3):
            k.go("git push origin main", k.shop)  # the longer book is the one of the folder the conversation is in
        check("610 565 the set-up: a yes in each, the longer record in the first", len(book(k.shop)["log"]) > len(book(k.cli)["log"]) and [len(book(r)["grants"]) for r in (k.shop, k.cli)] == [1, 1], said)
        went, out = k.go(there, k.shop)
        check("610 565 from the folder of the other repository: found, and its use is counted there", went and sum(r.get("grant") == "G-1" and "ran" in r for r in book(k.cli)["log"]) == 1, (out, book(k.cli)["log"]))
        code, out = k.command(*words, "git", "-C", k.cli.as_posix(), "push", "origin", "dev", cwd=k.shop) if k.git(k.cli, "branch", "dev") is not None else (1, "")
        texts = [[g["action"]["names"] for g in book(r)["grants"]] for r in (k.shop, k.cli)]
        check("610 565 one more recorded from there: it goes into its own book, and no book is written over", code == 0 and texts == [[["main"]], [["main"], ["dev"]]], (out, texts))
        source = str(k.transcript)
        look = lambda module: [len([b for b in module.books(module.places(str(k.shop), str(k.cli))) if b["session"] == "a"]), module.book_for("a", pathlib.Path(source), module.places(str(k.shop), str(k.cli)))["places"]]  # noqa: E731
        good, broken = look(k.consent), mutant(TOOLS / "consent.py", [("if key[1] == session and spots &", "if key[1] == session or spots &")], "610 565")
        if broken is not None:
            killed("610 565 one book for a conversation", good != look(broken) and good[0] == 2)


def test_610_580_the_file_he_named_by_its_way_in_the_project(tmp):
    """KI-580: he says evidence/b.txt, the agent deletes the same file by its whole path: one file, so his yes counts. Both sides are compared as real
    places: the same name in another folder, a way out by .. or a link and a bare name that two files have are asked about."""
    with f610_scope_room(tmp, "f610_580") as (k, talk):
        shop = k.shop.as_posix()
        for name in ("evidence/b.txt", "other/b.txt", "evidence/one.txt", "sub/evidence/b.txt", "sub/evidence/c.txt", "sub/evidence/d.txt", "b.txt"):
            f502_write(k.shop, {name: "x"})
        f502_write(k.other, {"evidence/one.txt": "x", "b.txt": "x"})
        k.git(k.shop, "add", "-A")
        k.git(k.shop, "commit", "-q", "-m", "files")
        linked = (k.shop / "way", k.other / "evidence")
        ki329_link(*linked)

        rules = k.home / "rules.json"  # the tests lie in a folder called Temp, where a delete goes without a question: here it is a project like any other
        rules.write_text(json.dumps(json.loads((TOOLS / "guard_rules.json").read_text(encoding="utf-8")) | {"delete_check": {"skip": []}}, ensure_ascii=False), encoding="utf-8")

        def goes(line, cwd):
            done = subprocess.run([sys.executable, "-I", "-X", "utf8", str(TOOLS / "hook_guard.py"), "--rules", str(rules), "--mode", "block", "--profile", "worker"], capture_output=True, encoding="utf-8",
                                  input=json.dumps(dict(k.call(k.said, line), cwd=str(cwd), tool_use_id=uuid.uuid4().hex)), env=dict(os.environ, CLAUDE_PROJECT_DIR=str(cwd)), timeout=180)
            return done.returncode == 0, done.stdout + done.stderr

        def asked(said, line, cwd=None):
            """(was it recorded, does the delete then go, what was said)"""
            code, out = k.command("grant", "--message", talk("a", k.user(said)), "--", *shlex.split(line), cwd=cwd or k.shop)
            went, more = goes(line, cwd or k.shop)
            return code == 0, went, out + more
        yes = {"its way from the top": ("evidence/b.txt 用不到了，幫我永久刪掉", f"rm {shop}/evidence/b.txt"), "with a backslash": ("evidence\\b.txt 永久刪掉", f"rm {shop}/evidence/b.txt"),
               "a round way to the same file": ("evidence/b.txt 永久刪掉", f"rm {shop}/other/../evidence/b.txt"), "a bare name only one file has": ("把 c.txt 永久刪掉", f"rm {shop}/sub/evidence/c.txt"), "the one on top": ("把 b.txt 永久刪掉", f"rm {shop}/b.txt")}
        no = {"the same name in another folder": ("other/b.txt 永久刪掉", f"rm {shop}/evidence/b.txt"), "a way out by ..": ("evidence/b.txt 永久刪掉", f"rm {shop}/evidence/../other/b.txt"),
              "in another project": ("evidence/one.txt 永久刪掉", f"rm {k.other.as_posix()}/evidence/one.txt"), "a bare name two files have": ("把 b.txt 永久刪掉", f"rm {shop}/evidence/b.txt"),
              **({"through a link that leads elsewhere": ("way/one.txt 永久刪掉", f"rm {shop}/way/one.txt"), "the same, written short": ("way/one.txt 永久刪掉", "rm way/one.txt"), "a bare name behind a link": ("把 one.txt 永久刪掉", f"rm {shop}/way/one.txt")} if linked else {})}
        got = {what: asked(*case) for what, case in no.items()}
        check("610 580 not surely the file he named: not recorded, and it does not go", not any(done or went for done, went, _ in got.values()), {what: (*row[:2], row[2][:260]) for what, row in got.items() if any(row[:2])})
        check("610 580 two files of that name: it says so", "還有同名的" in got["a bare name two files have"][2], got["a bare name two files have"][2])
        got = asked("evidence/b.txt 永久刪掉", f"rm {shop}/sub/evidence/b.txt", k.shop / "sub")
        check("610 580 the same words are two files, from the top and from the folder it runs in: asked", got[:2] == (False, False), got)
        got = {what: asked(*case) for what, case in yes.items()}
        check("610 580 the same file: recorded, and it goes", all(done and went for done, went, _ in got.values()), {what: (*row[:2], row[2][-700:]) for what, row in got.items() if not all(row[:2])})
        got = asked("evidence/d.txt 永久刪掉", f"rm {shop}/sub/evidence/d.txt", k.shop / "sub")
        check("610 580 from the folder it runs in: recorded, and it goes", got[:2] == (True, True), got)
        module = load_tool_240("consent")
        guard = module._load("hook_guard")
        action, kept = {"kind": "run", "gone": True, "folder": str(k.shop), "names": [f"{shop}/sub/evidence/c.txt"], "called": {f"{shop}/sub/evidence/c.txt": ["c.txt"]}}, module._load

        def silent(*_):
            raise guard.GitSilent("x")
        guard.git_text, module._load = silent, lambda name: guard if name == "hook_guard" else kept(name)
        try:
            again = module.not_named(dict(action, recorded=True), ["刪掉 c.txt"])
            try:
                first = module.not_named(action, ["刪掉 c.txt"])
            except module.NoConsent as error:
                first = str(error)
        finally:
            module._load = kept
        check("610 580 a busy PC, git says nothing: not recorded; what was recorded before still counts", again == [] and "再跑一次" in first, (again, first))


def test_610_576_what_cannot_be_read_is_named(tmp):
    """KI-576: a conversation that may not be read (the sandbox of a platform) is named as that, with what to do; a records folder that cannot be written in
    says so as before. Refused in both, and nothing is recorded."""
    with f610_scope_room(tmp, "f610_576_read") as (k, talk):
        ident = talk("a", k.user("推 main"))
        chat, module = k.transcript, load_tool_240("consent")
        import builtins
        real = open

        def said(shut):
            def opened(path, *args, **more):
                if isinstance(path, (str, os.PathLike)) and shut(pathlib.Path(path)):
                    raise PermissionError(13, "Permission denied", str(path))
                return real(path, *args, **more)
            out = io.StringIO()
            out.reconfigure = lambda **more: None
            builtins.open = io.open = opened
            try:
                with contextlib.redirect_stdout(out):
                    code = module.main(["messages", "--session", chat.stem, "--transcript", str(chat), "--cwd", str(k.shop)])
            finally:
                builtins.open = io.open = real
            return code, out.getvalue()
        code, out = said(lambda p: p.name == chat.name)
        check("610 576 a conversation that may not be read: named, with what to do", code == 1 and "讀不到這一份紀錄" in out and chat.name in out and "在沙箱外" in out and FULL_B20 not in out, (code, out))
        for place, want in ((k.shop / ".git" / "dw-consents" / "x.json", True), (k.shop / "DIRECTOR" / ".dw_state" / "dw-consents" / "x.json", True), (chat, False)):
            text = module.no_way(PermissionError(13, "Permission denied", str(place)))
            check(f"610 576 {'a records folder' if want else 'a conversation'}: the right reason", (FULL_B20 in text) == want and ("讀不到這一份紀錄" in text) != want, text)
        check("610 576 no name of a file: as before", FULL_B20 in module.no_way(PermissionError(13, "Permission denied")))
        check("610 576 nothing was recorded", ident and not list(k.shop.rglob("dw-consents/*.json")))


def test_610_541_who_records(tmp):
    """KI-541 1: consent.py run by a subagent records nothing, however its line was written; the director's own run does."""
    with f610_scope_room(tmp, "f610_541_who") as (k, talk):
        ident = talk("a", k.user("推 main"))
        chat = k.transcript
        sub = chat.with_suffix("") / "subagents" / "agent-w1.jsonl"
        sub.parent.mkdir(parents=True)

        def running(path, line, ago=0):
            rows = [json.loads(x) for x in chat.read_text(encoding="utf-8").splitlines()] if path == chat else [{"type": "user", "uuid": "p", "timestamp": k.at(.1), "message": {"role": "user", "content": "go"}}]
            rows.append({"type": "assistant", "uuid": uuid.uuid4().hex, "timestamp": k.at(ago), "message": {"role": "assistant", "content": [{"type": "tool_use", "id": uuid.uuid4().hex, "name": "Bash", "input": {"command": line}}]}})
            _write_text(path, "".join(json.dumps(r, ensure_ascii=False) + "\n" for r in rows))
        line = ["grant", "--session", chat.stem, "--transcript", chat, "--cwd", k.shop, "--message", ident, "--", "git", "push", "origin", "main"]
        running(sub, "python tools/consent.py grant --message x -- git push origin main")
        code, out = run("consent.py", *line)
        check("610 541 a subagent runs it: refused, nothing written", code != 0 and "現在是子代理（agent-w1）在跑" in out and not list(k.shop.rglob("dw-consents/*.json")), out)
        own = "python tools/consent.py " + " ".join(map(str, line))

        def looked(module, late=None):
            """What the look says when the line of the director is written down before look number LATE; the waiting itself is left out."""
            before, looks = chat.read_text(encoding="utf-8"), []
            module.time = types.SimpleNamespace(sleep=lambda s: looks.append(s) or (running(chat, own) if len(looks) == late else None))
            try:
                return module.run_by_agent(chat)
            finally:
                _write_text(chat, before)
        consent = load_tool_240("consent")
        running(sub, "python tools/consent.py read --upto x --verdict 同意")
        check("610 562 both run it: the subagent's is not covered by the director's", looked(consent, 1) == ("agent-w1", True))
        running(sub, "python tools/consent.py read --upto x --verdict 同意", .5)
        check("610 562 a subagent that was ended in the middle of it half an hour ago runs nothing", looked(consent, 1) == ("", False))
        running(sub, "bash do_it.sh")
        check("610 541 a subagent runs a file that may do it: refused, and not said to be sure", looked(consent) == ("agent-w1", False), looked(consent))
        check("610 562 the director's line comes late while a subagent does something else: his", looked(consent, 5) == ("", False), looked(consent, 5))
        hasty = mutant(TOOLS / "consent.py", [("            who = [p for p, (_, calls) in read.items() if any(runs for _, runs, _ in calls)]\n",
                                               "            who = [p for p, (_, calls) in read.items() if any(runs for _, runs, _ in calls)]\n            if who:\n                break\n")], "610 562")
        if hasty is not None:
            killed("610 562 decided at the first look", looked(hasty, 5) != ("", False))
        # KI-685: a subagent that was done hours ago had started the line apart once: that was taken for a run of now, and his yes was not recorded
        running(sub, "python tools/consent.py grant --message x -- git push origin main &", 3)
        ident = json.loads(sub.read_text(encoding="utf-8").splitlines()[-1])["message"]["content"][0]["id"]
        with sub.open("a", encoding="utf-8") as fh:
            fh.write(json.dumps({"type": "user", "uuid": "r", "timestamp": k.at(2.9), "message": {"role": "user", "content": [{"type": "tool_result", "tool_use_id": ident, "content": "ok"}]}}) + "\n")
        check("620 685 one started apart long ago, and the director's line comes late: his", looked(consent, 5) == ("", False), looked(consent, 5))
        check("620 685 ... and no line of the director at all: the subagent's", looked(consent) == ("agent-w1", True), looked(consent))
        hasty = mutant(TOOLS / "consent.py", [("            if any(name in one[\"input\"][\"command\"] for one in mine for name in names):\n                who, apart",
                                               "            if apart:\n                break\n            if any(name in one[\"input\"][\"command\"] for one in mine for name in names):\n                who, apart")], "620 685")
        if hasty is not None:
            killed("620 685 decided at the first look", looked(hasty, 5) != ("", False))
        running(sub, "bash do_it.sh")
        running(chat, "python tools/consent.py " + " ".join(map(str, line)))
        code, out = run("consent.py", *line)
        check("610 541 the director runs it while a subagent works: recorded", code == 0 and "GRANTED" in out, out)


def test_610_558_words_that_take_nothing_back(tmp):
    """KI-558: words about something else after a yes were kept as "同意：(those words)", which reads as if they were the yes. `read --verdict 沒收回` keeps the
    words of the yes itself; he is still read first, all of it, and a no still ends it."""
    k, _ = b20_room(tmp, "b20stands")
    try:
        long_one = "".join(f"第 {n} 段：首頁的背景說明，只是把背景講清楚。" for n in range(40)) + "最後一句是晚餐。"
        for n, said in enumerate(("首頁的字再大一點", "What should we eat tonight?", "夕食は何にしますか。", long_one)):
            ident = k.start_again(k.user("推 main"))
            k.command("grant", "--message", ident, *PUSH_B20)
            later = k.say(k.user(said, .2))
            went, out = k.push()
            check(f"610 558 {n}: he is read first, and the line to run names the answer", not went and said[:12] in out and "--verdict 沒收回" in out, out)
            if said is long_one:
                code, out = k.command("read", "--upto", later, "--verdict", "沒收回")
                check("610 558: not before all of it was shown", code == 1 and "沒有給你看過" in out and said[-12:] in out and not k.push()[0], out)
                k.command("show"), k.command("show")
            code, out = k.command("read", "--upto", later, "--verdict", "沒收回")
            check(f"610 558 {n}: kept without a sentence of his, resting on the yes", code == 0 and "沒收回：依據仍是原本的「推 main」" in out and said[:12] not in out and "同意：" not in out, out)
            check(f"610 558 {n}: and the push goes", k.push()[0])
            code, out = k.command("status")
            check(f"610 558 {n}: the record says so later too", "沒收回：依據仍是原本的「推 main」" in out and f"同意：「{said[:12]}" not in out, out)
        for verdict in ("不同意", "不確定"):
            ident = k.start_again(k.user("推 main"))
            k.command("grant", "--message", ident, *PUSH_B20)
            k.command("read", "--upto", k.say(k.user("首頁的字再大一點", .3)), "--verdict", "沒收回")
            code, out = k.command("read", "--upto", k.say(k.user("先不要推", .2)), "--verdict", verdict)
            check(f"610 558 a real no after it ({verdict}): ended", code == 0 and "結束的核准：G-1" in out and not k.push()[0], out)
            code, out = k.command("grant", "--message", ident, *PUSH_B20)
            check(f"610 558 a real no after it ({verdict}): the old yes is not taken again", code == 1 and "REFUSED" in out, out)
        consent = load_tool_240("consent")
        try:
            consent.cell("沒收回", "推 main", "m", "x")
            check("610 558: it is no answer to a question", False)
        except consent.NoConsent:
            check("610 558: it is no answer to a question", True)
        module = mutant(TOOLS / "consent.py", [("    return agreed(row) or isinstance(row, dict) and row", "    return isinstance(row, dict) or row")], "b20_558_all")
        killed("610 558 every answer goes on", module is None or module.withdrawn({"state": "open", "last": {"judgement": "不同意"}}) is None)
        module = mutant(TOOLS / "consent.py", [("    if verdict != STANDS:", "    if True:")], "b20_558_words")
        try:
            kept = module and module.read_cell("沒收回", None, {"id": "m", "text": "晚餐"}, [], "", [], None)
        except module.NoConsent:
            kept = None
        killed("610 558 the answer is not known", kept is None)
    finally:
        k.open()


# ---- 6.1.0 KI-586: a consent counts only as the run of consent.py recorded it that the conversation shows; its file in .git is no proof ----

class Tied586:
    """A repository whose director records by running consent.py, as in b20_room(), and the file of that record to change."""

    def __init__(self, tmp, name):
        self.k = b20_room(tmp, name)[0]
        self.k.open()

    def grant(self, line, *more, said="推 topic，以後也一樣"):
        self.k.start_again(self.k.user(said))
        return self.k.command("grant", "--message", self.k.said[0]["uuid"], *more, "--", *shlex.split(line))

    def file(self):
        return next(p for p in (self.k.repo / ".git" / "dw-consents").glob("*.json") if p.name != "judgements.json")

    def changed(self, change, line):
        """(did LINE run, what was said) after CHANGE(grant) was written into the record; the record is put back."""
        path = self.file()
        kept = path.read_text(encoding="utf-8")
        data = json.loads(kept)
        change(data["grants"][0])
        path.write_text(json.dumps(data, ensure_ascii=False), encoding="utf-8")
        try:
            return self.k.push(line)
        finally:
            path.write_text(kept, encoding="utf-8")


def act586(**values):
    return lambda grant: grant["action"].update(values)


def put586(**values):
    return lambda grant: grant.update(values)


TOPIC586, MAIN586 = "git push origin topic", "git push origin main"


def test_610_586_a_changed_record_is_no_yes(tmp):
    """The action in the record was changed from one branch to another, with any editor, and the push of the other one ran. Every field that decides is tied
    to the run that recorded it now: one change at a time, each is refused; the record as it was runs."""
    t = Tied586(tmp, "p586")
    k = t.k
    code, out = t.grant(TOPIC586, "--always")
    check("586: recorded, and the mark of it is printed", code == 0 and "GRANTED G-1" in out and out.count("紀錄印") == 2, out)
    check("586: as recorded, it runs", k.push(TOPIC586)[0], k.push(TOPIC586)[1])
    check("586: and again, for it is a lasting one", k.push(TOPIC586)[0])
    check("586: another branch does not", not k.push(MAIN586)[0])
    other = str(k.home / "other" / ".git")
    for name, change, line in (
            ("the branch", act586(names=["main"]), MAIN586), ("the branch and the text", act586(names=["main"], text=MAIN586), MAIN586), ("the text", act586(text=MAIN586), TOPIC586),
            ("one branch more", act586(names=["topic", "main"]), MAIN586), ("the repository", act586(repo=other), TOPIC586), ("the address", act586(url="https://example.invalid/y.git"), TOPIC586),
            ("the kind", act586(kind="tag"), TOPIC586), ("the folder", act586(folder=str(k.home / "other")), TOPIC586), ("a forced one", act586(hard=True), TOPIC586),
            ("how often", put586(times=9), TOPIC586), ("up to how much", put586(limit=9.0, field="amount"), TOPIC586), ("when it is done", put586(after=True), TOPIC586),
            ("when he said it", lambda g: g["message"].update(at=k.at(0)), TOPIC586), ("when it was recorded", put586(at="2030-01-01T00:00:00+08:00"), TOPIC586),
            ("his words", lambda g: g["cell"].update(words="全部都推"), TOPIC586), ("not a lasting one", put586(always=False), TOPIC586)):
        went, said = t.changed(change, line)
        check(f"586: changed: {name}: refused", not went, said)
    went, said = t.changed(act586(names=["main"], text=MAIN586, at={}), MAIN586)
    check("586: it says what to do, and that he is not asked again", "重新記錄" in said and "不用再問使用者" in said, said)
    check("586: put back as it was, it runs", k.push(TOPIC586)[0])
    # one time and two times: used, and the record of the use taken out
    for name, more, uses in (("once", (), 1), ("twice", ("--times", "2"), 2)):
        t.grant(TOPIC586, *more)
        check(f"586 {name}: nothing used yet, it is changed to a lasting one: refused", not t.changed(put586(always=True), TOPIC586)[0])
        check(f"586 {name}: more often than he said: refused", not t.changed(put586(times=5), TOPIC586)[0])
        k.ran(f'echo "{TOPIC586}" > note.txt', "")
        for n in range(uses):
            went, said = k.push(TOPIC586)
            check(f"586 {name}: use {n + 1} runs; a line that only names it was no use", went, said)
            k.ran(TOPIC586, "done", hours=2 if uses == 1 else 0)
        clean = lambda g: ([g.pop(key, None) for key in ("first", "used", "call", "held")], g.update(state="open"))
        went, said = t.changed(clean, TOPIC586)
        check(f"586 {name}: the uses were taken out of the record: still used up", not went and "用過" in said, said)
        went, said = t.changed(lambda g: (clean(g), g.update(held={"at": k.at(0), "names": g["action"]["names"], "size": 0, "transcript": str(k.transcript)})), TOPIC586)
        check(f"586 {name}: and the record says it was only looked at: still used up", not went and "用過" in said, said)
    # money: how much, and what was spent, taken out
    pay, own = "mcp__shop__buy", k.consent
    k.start_again(k.user("mcp__shop__buy 以後直接買，總共一百元"))
    run("consent.py", "tool", pay, "花錢", "--cwd", k.repo)
    code, out = k.command("grant", "--message", k.said[0]["uuid"], "--always", "--limit", "100", "--field", "amount", "--", pay)
    check("586 money: recorded with its limit", code == 0, out)

    def spend(cost, **changed):
        """Asked for COST; CHANGED was written into the record first, and is taken out afterwards."""
        path = t.file()
        kept = path.read_text(encoding="utf-8")
        data = json.loads(kept)
        data["grants"][0].update(changed)
        path.write_text(json.dumps(data, ensure_ascii=False), encoding="utf-8")
        got = own.check(own.tool_action({"cwd": str(k.repo)}, pay), {"tool_name": pay, "tool_input": {"amount": cost}, "cwd": str(k.repo), "session_id": "chat", "transcript_path": str(k.transcript)})
        if changed:
            path.write_text(kept, encoding="utf-8")
        return got
    went, said = spend(60, limit=900)
    check("586 money: a higher limit: refused", not went, said)
    went, said = spend(60)
    check("586 money: within the limit it runs", went, said)
    k.say(dict(k.agent(), message={"role": "assistant", "content": [{"type": "tool_use", "id": "buy1", "name": pay, "input": {"amount": 60}}]}),
          {"type": "user", "uuid": str(uuid.uuid4()), "timestamp": k.at(0), "message": {"role": "user", "content": [{"type": "tool_result", "tool_use_id": "buy1", "content": "ok", "is_error": False}]}})
    went, said = spend(60, spent=0)
    check("586 money: what was spent is taken out of the record: still over the limit", not went and "超過" in said, said)
    # an end taken out
    t.grant(TOPIC586, "--always")
    code, out = k.command("done", "G-1")
    check("586 end: the run that ends it prints that", code == 0 and "結束，紀錄印" in out, out)
    went, said = t.changed(put586(state="open"), TOPIC586)
    check("586 end: changed back to open: still ended", not went and "已經結束" in said, said)
    own = k.consent
    t.grant(TOPIC586, "--always")
    data = json.loads(t.file().read_text(encoding="utf-8"))

    def wrong(module):
        bad = json.loads(json.dumps(data))
        act586(names=["main"], text=MAIN586)(bad["grants"][0])
        return [what for what, book, want in (("as recorded", data, True), ("another branch", bad, False)) if (module.proved(book, book["grants"][0]) == "") is not want]
    check("586: the check itself", wrong(own) == [], wrong(own))
    module = mutant(TOOLS / "consent.py", [("        if seen_run(seal_of(session, grant), path,", "        if True or seen_run(seal_of(session, grant), path,")], "ki586")
    if module:
        killed("586 the run is not looked for", wrong(module))


def test_610_586_a_record_of_the_version_before(tmp):
    """6.0.1 printed no mark. A lasting yes of it is known by the line GRANTED of its run; what that line does not show is worked out again from it. Nothing
    is let through in silence: without that line the same message is recorded once more, and he is not asked."""
    t = Tied586(tmp, "p586b")
    k = t.k
    name = k.repo.name

    def as_before(line=TOPIC586, more=("--always",), change=lambda out: out, command=None):
        """The yes recorded as 6.0.1 left it: no mark in what the run printed, COMMAND: as the director wrote that run."""
        code, out = t.grant(line, *more)
        out = change(re.sub(r"\s*紀錄印 \w+(?:（[^）]*）)?", "", out))
        for row in k.said:
            for part in row["message"]["content"] if isinstance(row["message"]["content"], list) else ():
                if part.get("type") == "tool_result":
                    part["content"] = out
                elif part.get("type") == "tool_use" and command:
                    part["input"]["command"] = command
        k.call(k.said, "")
        return out
    out = as_before()
    went, said = k.push(TOPIC586)
    check("586 before: known by its line, it runs", went and "紀錄印" not in out, out + said)
    for what, change, line in (("the branch", act586(names=["main"]), MAIN586), ("the branch and the text", act586(names=["main"], text=MAIN586), MAIN586),
                               ("the address", act586(url="https://example.invalid/y.git"), TOPIC586), ("how often", put586(times=9), TOPIC586), ("up to how much", put586(limit=9.0), TOPIC586)):
        went, said = t.changed(change, line)
        check(f"586 before: changed: {what}: refused", not went and "重新記錄" in said, said)
    loop = f'for d in {name} other; do python tools/consent.py grant --always --message "$M" --cwd "../$d" -- git push origin "$(git branch --show-current)" | cut -c1-90; done'
    as_before(change=lambda out: out.splitlines()[0][:90], command=loop)
    went, said = k.push(TOPIC586)
    check("586 before: recorded in a loop with variables and a cut output: it runs", went, said)
    for what, more in (("no line GRANTED", {"change": lambda out: "ok"}), ("the line stands in what another program printed", {"command": "cat notes.md"}),
                       ("a yes for one time", {"more": ()})):
        as_before(**more)
        went, said = k.push(TOPIC586)
        check(f"586 before: {what}: recorded once more, nothing passes in silence", not went and "重新記錄" in said and "不用再問使用者" in said, said)
    as_before()
    k.ran("git remote set-url origin https://example.invalid/z.git", "")
    subprocess.run(["git", "remote", "set-url", "origin", "https://example.invalid/z.git"], cwd=k.repo, check=True)
    went, said = t.changed(act586(url="https://example.invalid/z.git"), TOPIC586)
    check("586 before: the remote and the record were both changed: refused", not went, said)


def test_610_601_a_use_is_looked_for_where_it_is_named(tmp):
    """On a platform with its own reader the check before an action took a whole conversation apart to see whether a yes for one time was used: every line, on every
    check. It takes apart the lines that name the action now, and those until its answer came. Counted in lines, not in seconds; a tool of a server is still
    looked for in every line, for a platform may write its name in two parts."""
    own = load_tool_240("consent")
    line, tool, many = TOPIC586, "mcp__shop__buy", 400
    call = lambda ident, name, given: {"ran": ident, "tool": name, "given": given}  # noqa: E731 - no line of Claude Code's: only calls_of() can read it
    came = lambda ident, text="ok", failed=False: {"came": ident, "text": text, "failed": failed}  # noqa: E731
    idle = lambda first: [row for n in range(first, first + many // 2) for row in (call(f"i{n}", "Bash", {"command": f"echo {n}"}), came(f"i{n}"))]  # noqa: E731
    used = [call("u1", "Bash", {"command": line}), call("i9999", "Bash", {"command": "echo between"}), came("i9999"), came("u1")]

    def calls_of(entry):
        if "ran" in entry:
            return [{"id": entry["ran"], "name": entry["tool"], "input": entry["given"]}]
        return [{"id": entry["came"], "text": entry["text"], "failed": entry["failed"], "at": "2026-12-28T01:00:00+08:00"}] if "came" in entry else []

    def look(module, rows, kind="branch", reader=types.SimpleNamespace(calls_of=calls_of)):
        """(was the yes used, how many lines were taken apart) when ROWS stand in the conversation."""
        path = tmp / "601.jsonl"
        path.write_text("".join(json.dumps(row, ensure_ascii=False) + "\n" for row in rows), encoding="utf-8")
        action = {"kind": "mcp", "names": [tool], "text": tool} if kind == "mcp" else {"kind": "branch", "names": ["topic"], "text": line}
        grant = {"id": "G-1", "state": "open", "at": "2026-12-28T00:00:00+08:00", "size": 0, "times": 1, "action": action}
        taken, real, kept = [], module.entry_of, module._READER[:]
        module._READER[:], module.entry_of = [reader], lambda raw: taken.append(raw) or real(raw)
        try:
            module.used_there({"transcript": str(path), "places": [], "session": "chat"}, grant)
        finally:
            module._READER[:], module.entry_of = kept, real
        return grant["state"] == "done", len(taken)
    cases = {"used in the middle of a long conversation": ([*idle(0), *used, *idle(1000)], True), "never used": ([*idle(0), *idle(1000)], False),
             "the first line": ([*used, *idle(0)], True), "stopped by the guard": ([*idle(0), used[0], came("u1", "BLOCKED by hook_guard"), *idle(1000)], False),
             "it failed": ([*idle(0), used[0], came("u1", failed=True), *idle(1000)], False), "a command that only names it": ([*idle(0), call("u1", "Bash", {"command": f"echo '{line}'"}), came("u1"), *idle(1000)], False)}

    def wrong(module):
        out = []
        for what, (rows, want) in cases.items():
            got, taken = look(module, rows)
            out += [f"{what}: used={got}, {taken} of {len(rows)} lines"] if got is not want or taken > 8 and what not in ("stopped by the guard", "it failed") else []  # after those two it goes on looking: no answer yet that counts
        return out
    check("601 a use is found, and only the lines about it are taken apart", wrong(own) == [], wrong(own))
    got = look(own, [*idle(0), call("u1", tool, {"amount": 1}), came("u1"), *idle(1000)], "mcp")
    check("601 a tool of a server: found, every line is looked at", got == (True, 2 * many + 2), got)
    twice = types.SimpleNamespace(calls_of=lambda entry: calls_of({**entry, "tool": "__".join(entry["parts"])} if "parts" in entry else entry))
    split = {"ran": "u1", "parts": ["mcp", "shop", "buy"], "given": {}}
    check("601 a tool of a server whose name stands there in parts: found", look(own, [*idle(0), split, came("u1"), *idle(1000)], "mcp", twice)[0])
    broken = types.SimpleNamespace(calls_of=lambda entry: 1 / 0)
    try:
        look(own, cases["the first line"][0], reader=broken)
        check("601 a reader that breaks has read nothing", False)
    except own.NotRead:
        check("601 a reader that breaks has read nothing", True)
    new = 'if word and (not platform_reader() or action["kind"] != "mcp" and hasattr(platform_reader(), "calls_of"))'
    module = mutant(TOOLS / "consent.py", [(new, "if word and not platform_reader()")], "ki601_all")
    killed("601 the whole conversation is taken apart, as before", module is None or wrong(module))
    module = mutant(TOOLS / "consent.py", [("            if own or b'\"api-request-blob\"'", "            if b'\"api-request-blob\"'")], "ki601_form")
    killed("601 only lines of Claude Code's form are read", module is None or wrong(module))
    module = mutant(TOOLS / "consent.py", [(new, "if word")], "ki601_mcp")
    killed("601 a tool of a server is looked for by its name", module is None or not look(module, [*idle(0), split, came("u1"), *idle(1000)], "mcp", twice)[0])


# ---- 6.1.0 KI-586 to KI-592: what a trial installation in a real project found: the two hooks before a call knew the Director and the cleaner in two
# ways, `git subtree push` was no push, a DIRECTOR outside the repository had no box, and the line to record a yes again could not be copied. ----

def hook_587(k, line, session, *more, rules=False, **call):
    """(stopped, what was said) of LINE in the conversation SESSION; RULES: the hook with the rules file, else --hook pre-tool."""
    given = dict(k.call(k.said, line), session_id=session, **call)
    args = ["--rules", str(TOOLS / "guard_rules.json"), "--mode", "remind"] if rules else ["--hook", "pre-tool"]
    done = subprocess.run([sys.executable, "-I", "-X", "utf8", str(TOOLS / "hook_guard.py"), *args, *map(str, more)], input=json.dumps(given), capture_output=True,
                          encoding="utf-8", cwd=k.repo)
    return done.returncode == 2, done.stdout + done.stderr


def test_610_587_the_director_pushes_what_was_agreed(tmp):
    """A conversation marked director could push nothing: DW6 stopped it before the consent was looked at, so the user's recorded yes led nowhere."""
    t = Tied586(tmp, "p587")
    k = t.k
    k.open()
    cfg = tmp / "p587.json"
    cfg.write_text(json.dumps({"runtime": {"roles": {"director_sessions": ["chat"]}}}), encoding="utf-8")
    ask = lambda line, session="chat", **call: hook_587(k, line, session, "--config", cfg, **call)  # noqa: E731
    k.start_again(k.user("推 topic，以後也一樣"))
    stopped, said = ask(TOPIC586)
    check("587: nothing recorded: stopped, and it says how his yes is recorded", stopped and "DW6" in said and "grant --message" in said, said)
    t.grant(TOPIC586, "--always")
    stopped, said = ask(TOPIC586)
    check("587: recorded, still open, the same push: it runs", not stopped, said)
    for name, line in (("another branch", MAIN586), ("a forced one", "git push --force origin topic"), ("a commit on the same line", f"{TOPIC586} && git commit -am x"),
                       ("a second push", f"{TOPIC586}; {MAIN586}"), ("a file written on the same line", f"{TOPIC586} && echo x > src.py"), ("a commit", "git commit -am x")):
        stopped, said = ask(line)
        check(f"587: {name}: stopped", stopped, said)
    stopped, said = ask(MAIN586, "chat", agent_id="a1")
    check("587: a subagent with the Director's number pushes nothing that is not recorded", stopped, said)
    stopped, said = ask(MAIN586, "somebody")
    check("587: a conversation that is not the Director's neither", stopped, said)
    k.say(k.user("先不要推了", .2))
    stopped, said = ask(TOPIC586)
    check("587: he said something since: stopped until it is read", stopped, said)
    t.grant(TOPIC586, said="推 topic")
    check("587: a yes for one time: it runs", not ask(TOPIC586)[0])
    k.ran(TOPIC586, "done", hours=2)
    k.ran("ls", "a")
    stopped, said = ask(TOPIC586)
    check("587: used up two hours ago: stopped", stopped, said)


def test_610_588_both_hooks_know_the_cleaner(tmp):
    """The cleaner's conversation was known to the hook with the rules and not to the other one, so with both installed it could delete nothing. The list of what
    nobody deletes only gave a reminder in remind mode."""
    k = b20_room(tmp, "p588")[0]
    k.open()
    k.start_again(k.user("清一下"))
    for name in ("old_stuff", "keep/deep", "made"):
        (k.repo / name).mkdir(parents=True)
        (k.repo / name / "x.txt").write_text("x", encoding="utf-8")
    listed = tmp / "sessions588.json"
    listed.write_text(json.dumps({"schema_version": 1, "default": "worker", "sessions": {"c": {"profile": "cleaner", "name": "cleaner"}, "d": "director"},
                                  "protected": [f"{k.repo.resolve().as_posix()}/keep/**"]}), encoding="utf-8")
    for rules in (True, False):
        which = "the hook with the rules" if rules else "the other hook"
        ask = lambda line, session, **call: hook_587(k, line, session, "--sessions", listed, rules=rules, **call)  # noqa: B023, E731
        stopped, said = ask("rm -rf old_stuff", "c")
        check(f"588 {which}: the cleaner deletes a folder", not stopped, said)
        for who in ("w", "nobody-listed", "cleaner"):
            stopped, said = ask("rm -rf old_stuff", who)
            check(f"588 {which}: {who} is not the cleaner: stopped", stopped, said)
        for who in ("c", "d", "w"):
            for line in ("rm -rf keep/deep", "rm -rf keep", "mv keep/deep ../away"):
                stopped, said = ask(line, who)
                check(f"588 {which}: {who}: what is on the list stays: {line}", stopped and "protected" in said, said)
        for line in (MAIN586, "git push --force origin main", "gh release create v9"):
            stopped, said = ask(line, "c")
            check(f"588 {which}: the cleaner publishes nothing: {line}", stopped, said)
        for line in ("mv old_stuff old_too", "ls keep", "cp keep/deep/x.txt a.txt"):
            stopped, said = ask(line, "w")
            check(f"588 {which}: beside the list: not stopped: {line}", not stopped, said)
    broken = tmp / "broken588.json"
    broken.write_text("{", encoding="utf-8")
    for rules in (True, False):
        stopped, said = hook_587(k, "rm -rf old_stuff", "c", "--sessions", broken, rules=rules)
        check(f"588: a list nobody can read lets nothing go ({'rules' if rules else 'pre-tool'})", stopped, said)


def test_610_589_a_part_that_is_pushed(tmp):
    """`git subtree push` sent commits to a remote and nothing asked; text that names it is no push."""
    k = b20_room(tmp, "p589")[0]
    k.open()
    k.start_again(k.user("看一下"))
    (k.repo / "subtree push.md").write_text("git subtree push\n", encoding="utf-8")
    for rules in (True, False):
        which = "rules" if rules else "pre-tool"
        for line in ("git subtree push --prefix=a origin main", "git subtree -P a push origin main", "git -C sub subtree push --prefix a origin topic",
                     "cd sub && git subtree push --prefix=a origin main", "git subtree push --prefix=a origin +x:main"):
            stopped, said = hook_587(k, line, "chat", rules=rules)
            check(f"589 {which}: asked about as a push: {line}", stopped and ("[G02]" in said or "[G01]" in said), said)
        for line in ('git commit --allow-empty -m "git subtree push comes later"', 'cat "subtree push.md"', 'echo "git subtree push --prefix=a origin main"',
                     "git log --grep='subtree push'", "git subtree split --prefix=a -b part", "git subtree add --prefix=a origin main"):
            stopped, said = hook_587(k, line, "chat", rules=rules)
            check(f"589 {which}: no push: {line}", not stopped, said)
    said = hook_587(k, "git subtree push --prefix=a origin main", "chat", rules=True)[1]
    check("589: it says how it can go", "git push <遠端> <分支>" in said or "subtree split" in said, said)


def test_610_592_a_director_outside_the_repository(tmp):
    """X/repo with X/DIRECTOR: the setup wrote the place down, and the box for the reminders was not looked for there."""
    home = (tmp / "p592").resolve()
    f502_write(home, {"DIRECTOR/director_work.json": "{}", "DIRECTOR/DIRECTOR_LOG.md": "x\n", "repo/src/x.py": "x\n", "stranger/x.py": "x\n"})
    for repo in ("repo", "stranger"):
        subprocess.run(["git", "init", "-q", str(home / repo)], check=True, capture_output=True)
    runtime, notices, box = load_tool_240("_runtime"), load_tool_240("notices"), home / "DIRECTOR" / ".dw_state"
    check("592: nothing written down: it is nobody's", runtime.project_state(home / "repo") is None)
    runtime.remember_config(home / "repo", home / "DIRECTOR" / "director_work.json")
    for place in ("repo", "repo/src"):
        check(f"592: written down by the setup: found from {place}", runtime.project_state(home / place) == box, runtime.project_state(home / place))
    check("592: a repository beside it is not this project's", runtime.project_state(home / "stranger") is None)
    check("592: the box takes a reminder", notices.post(notices.home(home / "repo"), "stop:s1", "還有一件沒做完", session="s1"))
    given = json.dumps({"hook_event_name": "UserPromptSubmit", "session_id": "s1", "prompt": "好", "cwd": str(home / "repo")})
    out = [subprocess.run([sys.executable, "-I", "-X", "utf8", str(TOOLS / "lang_check.py"), "--hook", "prompt"], input=given, capture_output=True, encoding="utf-8").stdout
           for _ in range(2)]
    check("592: it reaches the agent, and once", "還有一件沒做完" in out[0] and "還有一件沒做完" not in out[1], out)
    (home / "DIRECTOR" / "director_work.json").unlink()
    check("592: the file is gone: nothing is made up", runtime.project_state(home / "repo") is None)


def test_610_604_a_release_agreed_to_in_a_folder_of_the_repository(tmp):
    """A yes to `gh release create`, recorded in a folder below the top, did not count at the top, and he was asked again. It is a thing of the whole repository, so it
    counts in all of it, and nowhere else: a repository inside this one is another one, and a line that hands over a file means another file from there."""
    k = Tied586(tmp, "p604").k
    k.open()
    top, sub, line = k.repo, k.repo / "sub", "gh release create v1"
    git = lambda *args, cwd=top: subprocess.run(["git", "-c", "user.name=t", "-c", "user.email=t@example.invalid", "-c", "protocol.file.allow=always", *map(str, args)], cwd=cwd, check=True, capture_output=True)  # noqa: E731
    (top / "sub" / "deep").mkdir()
    git("clone", "-q", "--no-hardlinks", top, top / "sub" / "inner")
    git("remote", "set-url", "origin", "https://example.invalid/x.git", cwd=top / "sub" / "inner")  # the same address, and still another repository
    git("submodule", "add", "-q", k.home / "repo" / "sub" / "inner", "part")
    inner, part, other = top / "sub" / "inner", top / "part", k.home / "other"
    guard = load_tool_240("hook_guard")
    rules = guard.load_rules(str(TOOLS / "guard_rules.json"))

    def ask(what, cwd):
        """(does it run in CWD, what the hook said)"""
        given = dict(k.call(k.said, what), cwd=str(cwd))
        done = subprocess.run([sys.executable, "-I", "-X", "utf8", str(TOOLS / "hook_guard.py"), "--rules", str(TOOLS / "guard_rules.json"), "--mode", "block", "--profile", "director"],
                              input=json.dumps(given), capture_output=True, encoding="utf-8", cwd=cwd)
        out = done.stdout + done.stderr
        return done.returncode == 0 and '"deny"' not in out and '"ask"' not in out, out

    def agreed(what, cwd, *more):
        k.start_again(k.user(f"好，{what} 發出去"))
        return k.command("grant", "--message", k.said[0]["uuid"], *more, "--", *shlex.split(what), cwd=cwd)
    k.start_again(k.user("這個做得怎麼樣"))
    check("604 nothing recorded: stopped", not ask(line, top)[0], ask(line, top))
    for there, here in ((sub, top), (top, sub / "deep")):
        name = f"recorded in {there.name}, run in {here.name}"
        code, out = agreed(line, there)
        check(f"604 {name}: recorded", code == 0 and "GRANTED" in out, out)
        for what, where, words in (("a repository inside this one", inner, line), ("a submodule", part, line), ("another project", other, line), ("another version", here, "gh release create v2"),
                                   ("another repository named on the line", here, line + " --repo acme/other"), ("another thing on GitHub", here, "gh release delete v1"), ("a file handed over", here, line + " a"))[:None if there is sub else 3]:
            went, said = ask(words, where)
            check(f"604 {name}: {what}: stopped", not went, said)
        went, said = ask(line, here)
        check(f"604 {name}: it runs", went, said)
        k.ran(line, "done", hours=2)
        k.ran("ls", "a")
        went, said = ask(line, here)
        check(f"604 {name}: used once: stopped", not went and "用過" in said, said)
    for there in (inner, part):
        code, out = agreed(line, there)
        check(f"604 recorded in {there.name}: not for the project around it", code == 0 and not ask(line, top)[0], out)
    for words, same in (("gh release create v1 --title 'v1 (new)' --notes 'fixed 3' --verify-tag -R acme/shop", True), ("gh release create v1 --title=v1 --draft=false", True), ("gh release create v1 a", False),
                        ("gh release create v1 /srv/notes/a -F /srv/notes/b --notes-file=/srv/notes/c", True), ("gh release create v1 --notes-file a", False), ("gh release create v1 --notes-file -", False), ("gh release create v1 -F a", False), ("gh release create v1 --notes-file=a", False), ('gh release create v1 --notes "$(cat a)"', False),
                        ("gh release create v1 --notes $TEXT", False), ("gh release create v1 --new-option a", False), ("gh release upload v1 a", False), ("npm publish", False)):
        action = guard.run_action(words, "bash", str(sub), rules, "director")[0]
        up = guard.run_action(words, "bash", str(top), rules, "director")[0]
        got = bool(action and up) and guard.consent_action(action, words)["args"] == guard.consent_action(up, words)["args"]
        check(f"604 {'the same everywhere' if same else 'of its folder'}: {words}", got is same, (action, up))
    code, out = agreed("npm publish", sub)
    check("604 npm publish belongs to its folder", code == 0 and ask("npm publish", sub)[0] and not ask("npm publish", top)[0], out)
    module = mutant(TOOLS / "hook_guard.py", [('**({"whole": True} if name == "gh" and same_anywhere(rest, text) else {})', "")], "ki604")
    if module:
        args = [module.consent_action(module.run_action(line, "bash", str(where), rules, "director")[0], line)["args"] for where in (top, sub)]
        killed("604 a release belongs to its folder, as before", args[0] != args[1])


def test_610_586_the_line_to_record_it_again(tmp):
    """The line that was printed lost --always and the conversation, and named the action of the changed record: copied, it recorded what nobody had agreed to."""
    t = Tied586(tmp, "p586again")
    k = t.k
    t.grant(TOPIC586, "--always")
    went, said = t.changed(act586(names=["main"], text=MAIN586, at={}), MAIN586)
    line = next((x.strip() for x in said.splitlines() if " grant " in x and "consent.py" in x), "")
    check("586 again: the line is the one of that run", not went and "--always" in line and "--session chat" in line and line.endswith(TOPIC586) and MAIN586 not in line, said)
    words = shlex.split(line)
    code, out = run("consent.py", *words[words.index("grant"):words.index("--")], "--transcript", k.transcript, "--cwd", k.repo, "--", *shlex.split(TOPIC586)) if words else (1, "")
    check("586 again: copied, it records the lasting yes", code == 0 and "GRANTED" in out and "以後都算" in out, out)
    t.grant(TOPIC586)
    went, said = t.changed(act586(names=["main"], text=MAIN586, at={}), MAIN586)
    check("586 again: a yes for one time stays one", not went and " grant " in said and "--always" not in said.split("對不上")[1], said)
    t.grant(TOPIC586, "--always")
    k.said = [row for row in k.said if row.get("type") == "user" and isinstance(row["message"]["content"], str)]
    went, said = k.push(TOPIC586)
    check("586 again: no such run is there: no line to copy", not went and "看使用者的原話" in said and "consent.py grant" not in said.split("對不上")[1].split("總監登記")[0], said)


def test_610_535_the_line_says_how_a_lasting_yes_is_recorded(tmp):
    """KI-535: the printed line was copied as it stood, and "from now on without asking" counted for one push. A lasting yes that let a push go was followed by
    the advice to ask him about it."""
    k = b20_room(tmp, "p535")[0]
    k.open()
    k.start_again(k.user("推 topic，以後都不用問"))
    good = "加 --always"
    for line, want in ((TOPIC586, True), ("git push origin topic; git push origin dev", True), ("rm -rf sub", False), ("rm -rf sub; git push origin topic", True)):
        stopped, said = hook_587(k, line, "chat", rules=True)
        check(f"535: {'says' if want else 'does not say'} how a lasting one is recorded: {line}", stopped and (good in said) == want, said)
    hints = load_tool_240("rule_hints")
    ask = lambda line: hints.approval_hint(tmp / "none", line, [r"git\s+push"], k.repo)  # noqa: E731
    given = lambda *more: (k.start_again(k.user("推 topic")), k.command("grant", "--message", k.said[0]["uuid"], *more, "--", *shlex.split("git push -u origin topic")))  # noqa: E731
    code, out = given("--always")[1]
    check("535: a lasting yes for the same push written another way: no advice to ask him", code == 0 and ask(TOPIC586) is None, (out, ask(TOPIC586)))
    check("535: another branch is still another question", (ask(MAIN586) or [""])[0] == "H-185S", ask(MAIN586))
    given()
    check("535: a yes for one time: the advice stays", (ask(TOPIC586) or [""])[0] == "H-185S", ask(TOPIC586))


def test_620_656_a_yes_to_a_delete_takes_one_line(tmp):
    """KI-656: he had said yes; it took five commands to write that down. What counts as a yes is the same: a list he was not shown, a name that is in none
    and a word of his nobody read still stop it."""
    with talks_b20(tmp, "l656") as (k, _):
        for name in ("out/one", "out/two", "out/late"):
            f502_write(k.repo, {f"{name}/a.txt": "x"})
        line = ("--", "rm", "-r", "out/one", "out/two")
        k.say(k.user("可以推 main 分支"))
        code, out = k.command("grant", "--message", k.said[-1]["uuid"], "--", "git", "push", "origin", "main")
        check("656 an older yes is still open", code == 0, out)
        k.say(k.user("這草地的顏色不對"), k.user("圖片解析度太低"))
        summary = dict(k.user("上次的摘要提過 out/one 和 out/two"), isCompactSummary=True, origin=None)
        listed = k.agent("用不到的兩個資料夾：out/one、out/two。可以刪嗎？")
        k.say(summary, k.agent("先說別的"), listed, k.agent("等你"))
        yes = k.say(k.user("可以"))
        code, out = k.command("grant", "--message", yes, *line, keep=False)
        row = next((x.strip() for x in out.splitlines() if x.strip().startswith("python -I") and " grant " in x), "")
        check("656 refused, with the whole line and the list in it", code == 1 and f"--message {yes}" in row and f"--context {listed['uuid']}" in row and summary["uuid"] not in row and row.endswith("rm -r out/one out/two") and "照抄" in out, out)
        k.say(k.user("之前球場的資料不要弄歪"))
        words = shlex.split(row)[6:]
        cut = words.index("--")
        keep = [w for n, w in enumerate(words[:cut]) if w not in ("--session", "--transcript", "--cwd") and (not n or words[n - 1] not in ("--session", "--transcript", "--cwd"))]
        code, out = k.command("grant", *keep, *words[cut:])
        check("656 the line it gave is taken as it is", code == 0 and "GRANTED" in out, out)
        check("656 every word of his that is still to be read is there at once", all(w in out for w in ("這草地的顏色不對", "圖片解析度太低", "球場的資料不要弄歪")), out)
        went, said = k.push("rm -r out/one out/two")
        check("656 what he said since is still to be judged first", not went, said)
        ident = re.search(r"--upto (\S+)", out)[1]
        code, out = k.command("read", "--upto", ident, "--verdict", "沒收回", "--grant", "G-2")
        check("656 and one row is enough: then it goes", code == 0 and "READ" in out and k.push("rm -r out/one out/two")[0], (out, k.push("rm -r out/one out/two")))
        check("656 a name in no list: no line to copy", "照抄" not in k.command("grant", "--message", yes, "--", "rm", "-r", "out/one", "out/late", keep=False)[1])
        late = k.agent("還有 out/late")
        k.say(late)
        check("656 a list from after his yes is not offered", late["uuid"] not in k.command("grant", "--message", yes, "--", "rm", "-r", "out/late", keep=False)[1])
        old = mutant(TOOLS / "consent.py", [("        listed = with_context(path, cite[\"offset\"], action, left)\n", "        listed = []\n")], "656")
        try:
            old and old.grant(yes, ["rm", "-r", "out/one", "out/two"], str(k.repo), "chat", k.transcript)
            why = ""
        except old.NoConsent as error:
            why = str(error)
        check("656 killed: without it the line has to be made by hand", "刪除要點名" in why and "照抄" not in why, why)

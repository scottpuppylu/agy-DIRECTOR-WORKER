"""The user's words and what may be done because of them (6.0.0, KI-351, KI-372). The meaning is read by the director;
this program only looks up facts. There is no list of words that mean yes or no in it, and none may be added.

  python -I -X utf8 tools/consent.py messages [--last N]                       the user's messages with their ids
  python -I -X utf8 tools/consent.py grant --message ID [--context ID ...] [--list FILE] -- git push origin main
  python -I -X utf8 tools/consent.py read --upto ID --verdict 仍有效|改了|取消 [--grant GRANT-ID ...]
  python -I -X utf8 tools/consent.py done GRANT-ID                              the job is finished: the grant ends
  python -I -X utf8 tools/consent.py status                                     what is open, what is not read yet
  python -I -X utf8 tools/consent.py tool-reads mcp__server__tool --why TEXT    this MCP tool only reads, whatever its name says
  common options: --transcript FILE, --session ID (default: CLAUDE_CODE_SESSION_ID), --cwd DIR

How it goes: the user says something; the director reads it and records which action it allows (grant), naming the message
by its id. The whole message is copied from the transcript by this program, never typed. When the action is about to run,
hook_guard.py asks check():
  1. the message is in the transcript of that conversation, a person sent it, and it still has the same text
  2. the command is the one of the grant: same kind, same repository, same remote (and the remote still has the address it
     had), same names; a branch to delete still ends at the same commit
  3. for a deletion: each name stands in the message, in a message the grant cites (--context: an option card, the list the
     user answered) or in a list file named in one of them (--list; its hash is kept)
  4. the user has said nothing since, or every message since is read (read --upto): what he said may change the answer, so
     the director reads it first. All unread messages are shown at once, and one `read` serves every open grant.
A grant has no time limit. It ends when it is done, when `read` says 改了 or 取消, or when the thing itself changed (2).
What is never let through by any grant: hook_guard.py's own list (force, a published tag, the main branch, prune).

Who is a person, in a Claude Code transcript: a user line or a mid-turn message (attachment queued_command) whose origin is
`human`, whatever device it was typed on; an answer to a question card; a tool call the user turned down. A message that is
only queued so far has no origin written: it counts as unread (stop and read it) but no grant can cite it. Notices of
background work and messages of other sessions and agents start with a tag of the host and are not a person's. In a
transcript of an older version, which writes no origin at all, a typed line without such a tag counts.

Speed: a transcript can be over 1 GB. The place of each cited message is kept, and only what was added since the last look
is read. When the place no longer fits (the conversation was compacted or continued in another file) the message is looked
for once by its id; not found means: record it again, never a yes.

Records: consents/<session>.json in the git folder of the repository (shared by its worktrees, so a worker finds what the
director recorded), or in .dw_state without git. Only a director records; hook_guard.py turns a worker's or a subagent's
grant / read away. Limits: a director who misreads the user is not caught here; the message is kept word for word, and
`status` lists what was let through because of which words, for the report. A platform whose hook input names no transcript
gets TRANSCRIPT_UNREADABLE: ask the user once before a step that cannot be undone.
"""
import argparse
import datetime
import hashlib
import importlib.util
import json
import os
import pathlib
import re
import shlex
import subprocess
import sys

HERE = pathlib.Path(__file__).resolve().parent
FOLDER = "dw-consents"
VERDICTS = {"仍有效": True, "改了": False, "取消": False}
TAGGED = re.compile(r"\s*<(?!pasted_content\b)[A-Za-z]")  # a block the host wrote; <pasted_content> is what the user pasted
CHUNK = 8 * 1024 * 1024
SHOWN = 600  # characters of an unread message in the text of the hook
# what a line must hold to be worth parsing: most of a transcript is tool results and copies of requests
WORTH = (b'"queued_command"', b'"queue-operation"', b'"type":"user"', b'"type": "user"', b'"role":"user"', b'"role": "user"')


class NoConsent(Exception):
    """Why a grant cannot be made or used."""


def _load(name):
    spec = importlib.util.spec_from_file_location(f"dw_consent_{name}", HERE / f"{name}.py")
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def digest(text):
    return hashlib.sha256(text.encode("utf-8")).hexdigest()


# ---- the transcript ----

_READER = []


def platform_reader():
    """The module of a platform whose transcript is not Claude Code's: "consent_reader": "adapters/<x>/<file>.py" in its
    VARIANT.json. It has spoken(entry) and may have words_of(entry) and transcript_of(session); one JSON object a line."""
    if not _READER:
        named = [v for v in _load("variant_info").variant_values("consent_reader")[0].values() if isinstance(v, str)]
        module = None
        if named:
            spec = importlib.util.spec_from_file_location("dw_consent_reader", HERE.parent / named[0])
            module = importlib.util.module_from_spec(spec)
            spec.loader.exec_module(module)
        _READER.append(module)
    return _READER[0]


def text_of(content):
    if isinstance(content, str):
        return content
    return "\n".join(str(p.get("text") or "") for p in content or [] if isinstance(p, dict) and p.get("type") == "text")


def spoken(entry):
    """{"id", "text", "sure", "at"} when this line of the transcript is something the user said or chose, else None.
    sure is False for a queued line that does not say yet who sent it."""
    if platform_reader():
        return platform_reader().spoken(entry) if isinstance(entry, dict) else None
    if not isinstance(entry, dict) or entry.get("type") == "api-request-blob" or entry.get("isSidechain") \
            or entry.get("isMeta") or entry.get("isCompactSummary"):
        return None
    out = {"id": str(entry.get("uuid") or ""), "sure": True, "at": entry.get("timestamp")}
    attached = entry.get("attachment")
    if isinstance(attached, dict) and attached.get("type") == "queued_command":
        origin = attached.get("origin") if isinstance(attached.get("origin"), dict) else {}
        if origin.get("kind") != "human" or attached.get("isMeta"):
            return None
        return dict(out, text=text_of(attached.get("prompt")).strip(), id=out["id"] or str(attached.get("source_uuid") or ""))
    if entry.get("type") == "queue-operation":
        text = entry.get("content")
        if entry.get("operation") != "enqueue" or not isinstance(text, str) or not text.strip() or TAGGED.match(text):
            return None
        return dict(out, text=text.strip(), id="q-" + digest(f"{entry.get('timestamp')}{text}")[:12], sure=False)
    message = entry.get("message") if isinstance(entry.get("message"), dict) else entry
    if (message.get("role") or entry.get("type")) != "user":
        return None
    content, result = message.get("content"), entry.get("toolUseResult")
    if isinstance(result, dict) and isinstance(result.get("answers"), dict) and result["answers"]:  # a question card
        lines = [f"{q} -> {a}" for q, a in result["answers"].items()]
        notes = result.get("annotations") if isinstance(result.get("annotations"), dict) else {}
        lines += [str(v["notes"]) for v in notes.values() if isinstance(v, dict) and v.get("notes")]
        return dict(out, text="\n".join(lines), card=True)
    if entry.get("toolDenialKind") == "user-rejected":  # he pressed no, with or without words
        said = " ".join(str(p.get("content") or "") for p in content if isinstance(p, dict)) if isinstance(content, list) else ""
        return dict(out, text="（使用者拒絕了這一步）" + (said.split("the user said:", 1)[1].strip() if "the user said:" in said else ""))
    if result is not None:
        return None
    text = text_of(content).strip()
    if not text:
        return None
    origin = entry.get("origin")
    if isinstance(origin, dict):
        if origin.get("kind") != "human":
            return None
    elif TAGGED.match(text) or "promptSource" in entry:
        return None  # an entry of a version that marks its origin and did not, or a line of the host
    return dict(out, text=text)


def lines_from(path, start=0):
    """(offset, raw line) of each whole line from START on; a last line that is still being written is left for later."""
    with open(path, "rb") as fh:
        fh.seek(start)
        for raw in fh:
            if not raw.endswith(b"\n"):
                return
            yield start, raw
            start += len(raw)


def entry_of(raw):
    try:
        data = json.loads(raw.decode("utf-8-sig", "replace"))
    except ValueError:
        return None
    return data if isinstance(data, dict) else None


def said_since(path, start):
    """(messages of the user from byte START on, each with its offset; the byte the next look starts at)."""
    found, end = [], start
    for offset, raw in lines_from(path, start):
        end = offset + len(raw)
        if len(raw) > 200 and b'"api-request-blob"' in raw[:400] or not (platform_reader() or any(word in raw for word in WORTH)):
            continue
        said = spoken(entry_of(raw))
        if said and said["text"]:
            found.append(dict(said, offset=offset))
    return found, end


def once(messages):
    """A sentence typed during work is written when it is queued, and again when it is handed over: the queued line is left
    out when a sure one with its text follows."""
    out = []
    for m in messages:
        if m["sure"]:
            twin = next((o for o in out if not o["sure"] and o["text"] == m["text"]), None)
            if twin is not None:
                out[out.index(twin)] = dict(m, was=twin["id"], offset=m["offset"])
                continue
        out.append(m)
    return out


def find(path, ident):
    """(offset, raw line) of the entry with this id, by reading the file backwards for it once; None when it is not there."""
    want = str(ident).encode("utf-8")
    if not re.fullmatch(rb"[0-9A-Za-z_-]{8,}", want):
        return None
    with open(path, "rb") as fh:
        end, seen = fh.seek(0, os.SEEK_END), None
        while end > 0:  # from the end: what is cited was mostly said lately
            start = max(0, end - CHUNK)
            fh.seek(start)
            data = fh.read(end - start + len(want))
            at = data.rfind(want)
            while at >= 0:
                line, raw = line_at(path, start + at)
                if line != seen:
                    seen, entry = line, entry_of(raw)
                    if entry and entry.get("type") != "api-request-blob" and (entry.get("uuid") == ident or same_id(entry, ident)):
                        return line, raw
                at = data.rfind(want, 0, at)
            end = start
    return None


def same_id(entry, ident):
    said = spoken(entry)
    return bool(said) and said["id"] == ident


def line_at(path, offset):
    """(offset, raw bytes) of the line that holds byte OFFSET."""
    with open(path, "rb") as fh:
        start = offset
        while start > 0:
            back = max(0, start - 65536)
            fh.seek(back)
            block = fh.read(start - back)
            cut = block.rfind(b"\n")
            if cut >= 0:
                start = back + cut + 1
                break
            start = back
        fh.seek(start)
        return start, fh.readline()


def words_of(entry):
    """What an entry says, whoever wrote it: the user's message, the assistant's text, a question card with its options."""
    said = spoken(entry)
    if said:
        return said["text"]
    if hasattr(platform_reader(), "words_of"):
        return platform_reader().words_of(entry)
    message = entry.get("message") if isinstance(entry.get("message"), dict) else entry
    out = [text_of(message.get("content"))]
    for part in message.get("content") if isinstance(message.get("content"), list) else []:
        if isinstance(part, dict) and part.get("type") == "tool_use" and "question" in json.dumps(list(part.get("input") or {})):
            out.append(json.dumps(part["input"], ensure_ascii=False))
    return "\n".join(x for x in out if x)


def cited(record, path):
    """The entry a citation {"id", "offset", "sha"} points at: at its place, else looked for once. NoConsent when it is not
    there or says something else now."""
    try:
        offset, raw = line_at(path, record["offset"]) if record["offset"] < os.path.getsize(path) else (None, b"")
    except OSError as error:
        raise NoConsent(f"讀不到對話紀錄（{type(error).__name__}）") from None
    entry = entry_of(raw) if offset == record["offset"] else None
    if not entry or not (entry.get("uuid") == record["id"] or same_id(entry, record["id"])):
        found = find(path, record["id"])
        if found is None:
            raise NoConsent(f"對話紀錄裡找不到訊息 {record['id']}：請重新記錄（consent.py messages，再 grant）")
        record["offset"], raw = found
        entry = entry_of(raw)
    if digest(words_of(entry)) != record["sha"]:
        raise NoConsent(f"訊息 {record['id']} 的文字和記錄的不同：請重新記錄")
    return entry


# ---- where the records are ----

def git_folder(folder):
    """The common git folder of FOLDER, read from its files: a git call that a busy PC made too slow gave no answer, the record
    was then looked for in another place and a yes the user had given did not count. git is asked for the rest."""
    if not any(os.environ.get(name) for name in ("GIT_DIR", "GIT_COMMON_DIR")):
        common = _load("_runtime").git_folders(folder)[1]
        if common is not None and (common / "HEAD").is_file() and (common / "objects").is_dir():
            return pathlib.Path(os.path.realpath(common))
    try:
        done = subprocess.run(["git", "-C", str(folder), "rev-parse", "--path-format=absolute", "--git-common-dir"],
                              capture_output=True, timeout=10)
    except (OSError, subprocess.SubprocessError):
        return None
    out = done.stdout.decode("utf-8", "replace").strip()
    return pathlib.Path(out) if done.returncode == 0 and out else None


def home(folder):
    """The folder the records of FOLDER's project are in."""
    common = git_folder(folder)
    if common:
        return common / FOLDER
    return (_load("notices").home(folder) or pathlib.Path(folder) / ".dw_state") / FOLDER


def places(cwd, *others):
    """Every folder to look in or write to: the project's, and that of the repository the command works on."""
    return list(dict.fromkeys(home(f) for f in (cwd, *others) if f and os.path.isdir(f)))


def read_file(path):
    try:
        data = json.loads(pathlib.Path(path).read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return None
    return data if isinstance(data, dict) and isinstance(data.get("grants"), list) else None


def write_file(path, data):
    path = pathlib.Path(path)
    path.parent.mkdir(parents=True, exist_ok=True)
    _load("_common").write_json_atomic(path, data)


def save(data):
    """The book of one conversation, in every place it is needed."""
    for place in data["places"]:
        write_file(pathlib.Path(place) / f"{data['session']}.json", data)


def books(folders):
    """The books in these folders, one per conversation."""
    out = {}
    for folder in folders:
        for path in sorted(folder.glob("*.json")) if folder.is_dir() else []:
            data = read_file(path)
            if data and (data.get("session") not in out or len(data["log"]) > len(out[data["session"]]["log"])):
                out[data["session"]] = data
    return list(out.values())


def mark(path, offset):
    """What stands right before byte OFFSET, to see later whether the file is still the same up to there."""
    with open(path, "rb") as fh:
        fh.seek(max(0, offset - 400))
        return hashlib.sha256(fh.read(min(offset, 400))).hexdigest()[:16]


def catch_up(book):
    """Read what was added to the conversation since the last look; the user's messages in it join the book."""
    path = book["transcript"]
    try:
        size = os.path.getsize(path)
    except OSError as error:
        raise NoConsent(f"讀不到對話紀錄（{type(error).__name__}）") from None
    if size < book["looked"] or mark(path, book["looked"]) != book.get("mark"):
        # compacted or continued: the place is not the one it was. Find the cited messages again and read on from the first
        rest = [g for g in book["grants"] if g["state"] == "open"]
        for g in rest:
            try:
                for record in (g["message"], *g["context"]):
                    cited(record, path)
            except NoConsent:
                g["state"] = "lost"  # not there any more, or another text: no yes; the other grants go on
        book["looked"], book["messages"] = min((g["message"]["offset"] for g in rest if g["state"] == "open"), default=size), []
    new, book["looked"] = said_since(path, book["looked"])
    book["mark"] = mark(path, book["looked"])
    known = {m["id"] for m in book["messages"]}
    merged = once(book["messages"] + [m for m in new if m["id"] not in known])
    changed = merged != book["messages"]
    book["messages"] = merged
    return changed


def unread(book, grant):
    """The user's messages after the one the grant rests on that the director has not read for it."""
    ids = {grant["message"]["id"], *(c["id"] for c in grant["context"])}
    done = set(book["read"])
    return [m for m in book["messages"] if m["offset"] > grant["message"]["offset"] and m["id"] not in ids
            and m["id"] not in done and m.get("was") not in done]


# ---- the question the hook asks ----

def whole_name(text, word, path=False):
    """WORD stands in TEXT as a whole name: main is not in main2, main/x or my-main. path: Windows compares without case."""
    text, word = text.replace("\\", "/"), word.replace("\\", "/")
    edge = "A-Za-z0-9_" if word.isascii() else r"\w"
    return bool(re.search(rf"(?<![{edge}./#@-])" + re.escape(word) + rf"(?![{edge}/#@-]|\.[A-Za-z0-9])", text,
                          re.I if path and os.name == "nt" else 0))


def evidence(book, grant):
    """The texts a grant rests on, each checked against the transcript: the message, what it cites, its list file."""
    path = book["transcript"]
    entry = cited(grant["message"], path)
    said = spoken(entry)
    if not said or not said["sure"]:
        raise NoConsent(f"訊息 {grant['message']['id']} 不是使用者說的")
    texts = [words_of(entry)] + [words_of(cited(c, path)) for c in grant["context"]]
    if grant.get("list"):
        try:
            data = pathlib.Path(grant["list"]["path"]).read_bytes()
        except OSError as error:
            raise NoConsent(f"讀不到清單檔 {grant['list']['path']}（{type(error).__name__}）") from None
        if hashlib.sha256(data).hexdigest() != grant["list"]["sha"]:
            raise NoConsent(f"清單檔 {grant['list']['path']} 在核准後改過：把新的清單給使用者看，再重新記錄")
        if not any(whole_name(t, pathlib.Path(grant["list"]["path"]).name) for t in texts):
            raise NoConsent(f"引用的訊息都沒有提到清單檔 {pathlib.Path(grant['list']['path']).name}：請把提到它的那則也用 --context 帶上")
        texts.append(data.decode("utf-8-sig", "replace"))
    return texts


def fits(grant, action):
    """Is this the action of the grant? action: what hook_guard.consent_action gives. git branch -D (hard) needs a grant
    that says -D; -d stops by itself when commits would be lost."""
    mine = grant["action"]
    return all(mine.get(key) == action.get(key) for key in ("kind", "gone", "repo", "remote")) \
        and set(action["names"]) <= set(mine["names"]) and (mine.get("hard") or not action.get("hard"))


def differs(grant, action):
    """What changed about the thing since the grant, or None."""
    mine = grant["action"]
    if mine.get("url") != action.get("url"):
        return f"遠端 {action.get('remote')} 的網址在核准後改過（{mine.get('url')} -> {action.get('url')}）"
    moved = [n for n in action["names"] if (mine.get("at") or {}).get(n) != (action.get("at") or {}).get(n)]
    if deletion(action) and moved:
        return f"{'、'.join(moved)} 在核准後又有新的提交：先告訴使用者，再重新記錄"
    return None


def deletion(action):
    return action["kind"] in ("branch", "worktree") or bool(action.get("gone"))


def not_named(action, texts):
    """Names of a deletion that stand in none of the texts."""
    called, path = action.get("called") or {}, action["kind"] == "worktree"
    return [n for n in action["names"] if not any(whole_name(t, w, path) for t in texts for w in [n, *called.get(n, [])])]


def who_names(path, offset, action, names):
    """[(id, text)] of the newest lines before byte OFFSET that name one of these, from the last 64 MB: what to cite."""
    found = []
    for at, raw in lines_from(path, line_at(path, max(0, offset - 8 * CHUNK))[0]):
        if at >= offset:
            break
        if b'"api-request-blob"' in raw[:400] or b'"tool_result"' in raw:
            continue
        entry = entry_of(raw)
        if not entry or not entry.get("uuid") or entry.get("isSidechain"):
            continue
        text = words_of(entry)
        if text and len(not_named(dict(action, names=names), [text])) < len(names):
            found.append((entry["uuid"], text))
    return found[-3:]


def real(path):
    """One spelling of a place on disk: links followed, one letter case where the disk has one."""
    return pathlib.Path(os.path.normcase(os.path.realpath(path)))


def host_projects():
    return pathlib.Path(os.environ.get("CLAUDE_CONFIG_DIR") or pathlib.Path.home() / ".claude") / "projects"


def same_host(kept, source):
    """Is KEPT, the conversation a yes was recorded from, one the host of this hook keeps? SOURCE is the transcript the hook was
    given. 6.0.0 (KI-380): both are compared as real places, and a project folder under projects/ that is a link (moved to
    another disk) counts with the folder it leads to: which links there are is the host's own listing, not a path somebody
    names. Any other place is still a file anybody can write."""
    kept, given = real(kept), pathlib.Path(source)
    if kept.parent == real(source).parent:
        return True
    roots = lambda top: [real(root) for root in _load("hook_guard").transcript_roots(top)]
    top = next((p for p in given.parents if os.path.normcase(p.name) == "projects"), None)
    if top is not None:
        return real(top) in kept.parents or any(root in kept.parents for root in roots(top))
    known = roots(host_projects())  # the hook was given the real place of a linked folder
    return any(root in real(source).parents for root in known) and any(root in kept.parents for root in known)


def check(action, call, now=None):
    """(grant, "") when the user's words on record cover this action, else (None, why). The hook's question."""
    source = call.get("transcript_path")
    if not isinstance(source, str) or not os.path.isfile(source):
        return None, ("TRANSCRIPT_UNREADABLE 這個平台沒有給對話紀錄，程式查不到使用者的話：這一步救不回來，先問使用者一次，再請他自己執行")
    cwd = call.get("cwd") if isinstance(call.get("cwd"), str) else None
    why = "沒有記錄使用者同意這個動作：使用者說過的話，用 consent.py messages 找到那則的編號，再 consent.py grant --message <編號> -- <這個指令>"
    for book in books(places(cwd, action.get("folder"))):
        if not same_host(book["transcript"], source):
            continue  # not a conversation of this host: a file anybody can write is no transcript
        for grant in reversed(book["grants"]):
            if grant["state"] != "open" or not fits(grant, action):
                continue
            try:
                changed = catch_up(book)
                if grant["state"] != "open":
                    save(book)
                    raise NoConsent(f"對話紀錄裡找不到 {grant['id']} 引用的訊息（對話壓縮過或換了檔）：請重新記錄（consent.py messages，再 grant）")
                changed_what = differs(grant, action)
                if changed_what:
                    raise NoConsent(changed_what)
                texts = evidence(book, grant)
                left = not_named(action, texts) if deletion(action) else []
                if left:
                    raise NoConsent(f"引用的訊息和清單都沒有提到 {'、'.join(left)}")
                waiting = unread(book, grant)
                if changed or waiting:
                    save(book)
                if waiting:
                    raise NoConsent(unread_text(waiting))
            except NoConsent as error:
                why = str(error)
                break
            stamp = (now or datetime.datetime.now().astimezone()).isoformat(timespec="seconds")
            book["log"].append({"at": stamp, "grant": grant["id"], "ran": action.get("text"), "by": call.get("session_id")})
            book["log"] = book["log"][-500:]
            save(book)
            return grant, ""
    return None, why


def unread_text(messages):
    """The user's unread messages, all of them, and the one command that goes on."""
    shown = "\n".join(f"  [{m['id']}] {m['text'][:SHOWN]}{'…' if len(m['text']) > SHOWN else ''}" for m in messages[-12:])
    more = f"（前面還有 {len(messages) - 12} 則，用 consent.py status 看）\n" if len(messages) > 12 else ""
    return (f"使用者在核准之後又說了 {len(messages)} 則話，先讀完再決定：\n{more}{shown}\n讀完跑一次（全部一起記）："
            f"consent.py read --upto {messages[-1]['id']} --verdict 仍有效|改了|取消；看不懂又救不回來，就用選項卡問使用者一次")


# ---- the director's side ----

def transcript_of(session=None, given=None):
    """The transcript of this conversation: --transcript, else the file the host keeps under the session's id."""
    if given:
        path = pathlib.Path(given)
        if not path.is_file():
            raise NoConsent(f"沒有這個對話紀錄：{given}")
        if session and path.stem != session:
            raise NoConsent("只能記錄這個對話自己的訊息：--transcript 指到別的對話")
        return path.resolve()
    if not session or not re.fullmatch(r"[\w-]+", session):
        raise NoConsent("不知道是哪個對話：平台沒有給 session 編號，請用 --transcript 指定這個對話的紀錄檔")
    if hasattr(platform_reader(), "transcript_of"):
        given = platform_reader().transcript_of(session)
        if given and pathlib.Path(given).is_file():
            return pathlib.Path(given).resolve()
    top = host_projects()
    found = sorted(top.glob(f"*/{session}.jsonl"), key=lambda p: p.stat().st_mtime) if top.is_dir() else []
    if not found:
        raise NoConsent(f"讀不到這個對話的紀錄（{session}）：這個平台可能沒有；救不回來的動作請問使用者一次，再由他執行")
    return found[-1].resolve()


def book_for(session, transcript, folders):
    session = session or transcript.stem
    book = next((b for b in books(folders) if b["session"] == session), None) or {
        "schema_version": 1, "session": session, "transcript": str(transcript), "looked": None, "places": [], "messages": [],
        "read": {}, "grants": [], "log": []}
    book["transcript"] = str(transcript)
    book["places"] = list(dict.fromkeys(book["places"] + [str(f) for f in folders]))
    return book


def place(path, ident):
    found = find(path, ident)
    if found is None:
        raise NoConsent(f"對話紀錄裡找不到訊息 {ident}：編號用 consent.py messages 查")
    entry = entry_of(found[1])
    return entry, {"id": ident, "offset": found[0], "sha": digest(words_of(entry)), "text": words_of(entry)[:2000]}


def resolve(words, cwd):
    """The action of a command line, as hook_guard.py understands it, with the facts about it now."""
    guard = _load("hook_guard")
    guard.GIT_WAIT = max(guard.GIT_WAIT, 60)  # nobody waits for a hook here: a busy PC gets the time it needs
    line = " ".join(shlex.quote(w) for w in words)
    actions = [(text, action, note) for _, text, action, note, _ in guard.release_pieces(line, "bash", cwd) if action or note]
    if len(actions) != 1 or not actions[0][1]:
        raise NoConsent((actions[0][2] if actions else None)
                        or "只能記錄一個動作：git push <遠端> <分支或標籤>、git push <遠端> --delete <分支>、git branch -d <分支>、git worktree remove <路徑>")
    action = actions[0][1]
    try:
        why = guard.action_facts(action)
        if why:
            raise NoConsent(why)
        found = guard.consent_action(action, actions[0][0])
        if deletion(found):
            found["only_here"] = guard.only_here(action)
    except guard.GitSilent as error:
        raise NoConsent(f"git 沒有回答，所以還沒記錄（不是查不到遠端或分支）：再跑一次同一行。{error}") from None
    return found


def grant(message, words, cwd, session=None, transcript=None, context=(), list_file=None, now=None):
    """Record one grant; -> (book, grant). NoConsent says why not."""
    path = transcript_of(session, transcript)
    action = resolve(words, cwd)
    book = book_for(session, path, places(cwd, action.get("folder")))
    entry, cite = place(path, message)
    said = spoken(entry)
    if not said:
        raise NoConsent(f"訊息 {message} 不是使用者說的（可能是助理、背景通知或別的對話）")
    if not said["sure"]:
        raise NoConsent(f"訊息 {message} 還沒標明是誰送的：等這一輪交到你手上，再用 consent.py messages 看新的編號")
    if said.get("card") and entry.get("sourceToolAssistantUUID"):  # the options of the card the user answered
        context = [*context, entry["sourceToolAssistantUUID"]]
    record = {"id": f"G-{len(book['grants']) + 1}", "state": "open", "message": dict(cite, at=said["at"]), "action": action,
              "context": [place(path, c)[1] for c in dict.fromkeys(context)],
              "at": (now or datetime.datetime.now().astimezone()).isoformat(timespec="seconds")}
    late = [c["id"] for c in record["context"] if c["offset"] > cite["offset"]]
    if late:
        raise NoConsent(f"{'、'.join(late)} 是使用者那則之後才出現的，他回答的時候還沒看到")
    if list_file:
        file = pathlib.Path(cwd, list_file).resolve()
        if not file.is_file():
            raise NoConsent(f"沒有這個清單檔：{file}")
        when = _load("_runtime").parse_iso(said["at"]) if isinstance(said["at"], str) else None
        if when is not None and file.stat().st_mtime > when.timestamp() + 2:
            raise NoConsent(f"清單檔 {file.name} 在使用者說完之後改過：把現在的清單給他看，再記錄他的回覆")
        record["list"] = {"path": str(file), "sha": hashlib.sha256(file.read_bytes()).hexdigest()}
    left = not_named(action, evidence(book, record)) if deletion(action) else evidence(book, record) and []
    if left:
        near = "\n".join(f"  [{i}] {shown(t, 120)}" for i, t in who_names(path, cite["offset"], action, left))
        raise NoConsent(f"刪除要點名：使用者那則和你引用的訊息都沒有提到 {'、'.join(left)}。列出名稱的那則（你的清單、選項卡）用 --context <編號> 帶上，"
                        "或用 --list <清單檔>" + (f"。之前提到它的有：\n{near}" if near else "。之前的對話也沒有提到：先列給使用者看"))
    if remote_changed(path, cite["offset"]):
        raise NoConsent("使用者說完之後改過 git 遠端設定：先告訴使用者現在會推到哪裡，等他回覆再記錄")
    if book["looked"] is None or cite["offset"] < book["looked"] and not any(g["state"] == "open" for g in book["grants"]):
        book["looked"], book["messages"], book["mark"] = cite["offset"], [], mark(path, cite["offset"])
    elif cite["offset"] < min((m["offset"] for m in book["messages"]), default=book["looked"]):
        before, _ = said_since(path, cite["offset"])
        book["messages"] = once([m for m in before if m["id"] not in {x["id"] for x in book["messages"]} and m["offset"] < book["looked"]] + book["messages"])
    catch_up(book)
    book["grants"].append(record)
    book["log"].append({"at": record["at"], "granted": record["id"], "action": action.get("text"), "words": cite["text"][:300]})
    save(book)
    return book, record


def remote_changed(path, offset):
    """A git remote / config command was run in the conversation after byte OFFSET."""
    edit = _load("hook_guard").REMOTE_EDIT
    for _, raw in lines_from(path, offset):
        if b'"tool_use"' not in raw or b"git" not in raw or b'"api-request-blob"' in raw[:400]:
            continue
        message = (entry_of(raw) or {}).get("message")
        for part in message.get("content") if isinstance(message, dict) and isinstance(message.get("content"), list) else []:
            if isinstance(part, dict) and part.get("type") == "tool_use" and part.get("name") not in ("Read", "Grep", "Glob") \
                    and edit.search(json.dumps(part.get("input"), ensure_ascii=False)):
                return True
    return False


def mark_read(book, upto, verdict, only=(), now=None):
    """Read every message up to UPTO; 改了 / 取消 end the open grants (or only those named). -> (read, ended)."""
    if verdict not in VERDICTS:
        raise NoConsent(f"--verdict 只能是 {'／'.join(VERDICTS)}")
    catch_up(book)
    last = next((m for m in book["messages"] if upto in (m["id"], m.get("was"))), None)
    if last is None:
        raise NoConsent(f"沒有這則還沒讀的訊息：{upto}（用 consent.py status 看）")
    stamp = (now or datetime.datetime.now().astimezone()).isoformat(timespec="seconds")
    done = [m for m in book["messages"] if m["offset"] <= last["offset"] and m["id"] not in book["read"]]
    for m in done:
        book["read"][m["id"]] = {"at": stamp, "verdict": verdict}
    ended = []
    for g in book["grants"]:
        if not VERDICTS[verdict] and g["state"] == "open" and (not only or g["id"] in only) and g["message"]["offset"] <= last["offset"] \
                and g["message"]["id"] != last["id"]:
            g["state"] = verdict
            ended.append(g["id"])
    book["log"].append({"at": stamp, "read": [m["id"] for m in done], "verdict": verdict, "ended": ended, "words": [m["text"][:300] for m in done]})
    save(book)
    return done, ended


def used(folder, last=12):
    """What was let through in this project and the words it rests on: note lines for the final report (gate_check --final)."""
    out = []
    for book in books(places(str(folder))):
        for g in book["grants"]:
            ran = [row for row in book["log"] if row.get("grant") == g["id"]]
            if ran:
                out.append((ran[-1]["at"], f"~ 依使用者的話做過：{ran[-1].get('ran') or g['action']['text']}（{ran[-1]['at']}，{len(ran)} 次）"
                                           f" 原話：「{shown(g['message']['text'], 160)}」"))
    out = [line for _, line in sorted(out)]
    return out if len(out) <= last else [f"~ 更早還有 {len(out) - last} 項：consent.py status", *out[-last:]]


def standing(folder):
    """The open grants of this project as {action, words, scope, source, at}, for the reminder not to ask twice."""
    return [{"action": g["action"]["text"], "words": g["message"]["text"][:200], "scope": g["action"]["text"], "at": g["at"],
             "source": f"consent.py {g['id']}"} for b in books(places(str(folder))) for g in b["grants"] if g["state"] == "open"]


READ_TOOLS = "tools_that_read.json"


def read_tools(cwd):
    """6.0.0 (KI-410): the MCP tools the Director confirmed as reading only, for the project of CWD."""
    try:
        return set(json.loads((home(cwd) / READ_TOOLS).read_text(encoding="utf-8"))["tools"])
    except (OSError, ValueError, KeyError, TypeError):
        return set()


def tool_reads(tool, why, cwd):
    """Keep that TOOL only reads. A name that itself says two things (check_and_buy) is not confirmed."""
    guard = _load("hook_guard")
    if not re.fullmatch(r"mcp__\S+?__\S+", tool):
        raise NoConsent(f"{tool} 不是外掛工具的完整名稱（mcp__伺服器__工具）")
    if not why.strip():
        raise NoConsent("--why 要寫你從工具說明讀到它只做什麼")
    words = guard.mcp_words(guard.load_rules(str(HERE / "guard_rules.json")))
    if guard.mcp_joined(guard.mcp_action(tool).split("_"), words) and guard.mcp_kind(tool)[0] not in (None, "read"):
        raise NoConsent(f"{tool} 的名字寫著會做兩件事，其中一件要使用者同意；用它時照平常問使用者")
    path = home(cwd) / READ_TOOLS
    try:
        data = json.loads(path.read_text(encoding="utf-8"))["tools"]
    except (OSError, ValueError, KeyError, TypeError):
        data = {}
    data[tool] = {"why": why.strip(), "at": datetime.datetime.now().astimezone().isoformat(timespec="seconds")}
    path.parent.mkdir(parents=True, exist_ok=True)
    _load("_common").write_json_atomic(path, {"tools": data})
    return path


def shown(text, limit=200):
    text = " ".join(text.split())
    return text if len(text) <= limit else text[:limit - 1] + "…"


def main(argv=None):
    sys.stdout.reconfigure(encoding="utf-8")
    argv = list(sys.argv[1:] if argv is None else argv)
    words = argv[argv.index("--") + 1:] if "--" in argv else []
    argv = argv[:argv.index("--")] if "--" in argv else argv
    common = argparse.ArgumentParser(add_help=False)
    common.add_argument("--transcript")
    common.add_argument("--session", default=os.environ.get("CLAUDE_CODE_SESSION_ID"))
    common.add_argument("--cwd", default=os.getcwd())
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    sub = ap.add_subparsers(dest="cmd", required=True)
    p = sub.add_parser("messages", parents=[common])
    p.add_argument("--last", type=int, default=10)
    p = sub.add_parser("grant", parents=[common])
    p.add_argument("--message", required=True)
    p.add_argument("--context", action="append", default=[])
    p.add_argument("--list")
    p = sub.add_parser("read", parents=[common])
    p.add_argument("--upto", required=True)
    p.add_argument("--verdict", required=True, choices=list(VERDICTS))
    p.add_argument("--grant", action="append", default=[])
    p = sub.add_parser("done", parents=[common])
    p.add_argument("grant")
    sub.add_parser("status", parents=[common])
    p = sub.add_parser("tool-reads", parents=[common])
    p.add_argument("tool")
    p.add_argument("--why", required=True)
    a = ap.parse_args(argv)
    try:
        if a.cmd == "tool-reads":
            print(f"CONSENT: TOOL_READS {a.tool}（這個專案以後不再擋）\n  寫入：{tool_reads(a.tool, a.why, a.cwd)}")
            return 0
        if a.cmd == "messages":
            path = transcript_of(a.session, a.transcript)
            size, back = os.path.getsize(path), 4 * CHUNK
            while True:  # from the end, further back until there are enough
                found = once(said_since(path, line_at(path, max(0, size - back))[0])[0])
                if len(found) >= a.last or back >= size:
                    break
                back *= 4
            for m in found[-a.last:]:
                print(f"[{m['id']}] {m['at'] or ''} {'' if m['sure'] else '（剛送出，還不能引用）'}{shown(m['text'])}")
            print(f"CONSENT: messages={len(found[-a.last:])} of {path}")
            return 0
        if a.cmd == "grant":
            book, record = grant(a.message, words, a.cwd, a.session, a.transcript, a.context, a.list)
            waiting = unread(book, record)
            print(f"CONSENT: GRANTED {record['id']} {record['action']['text']}\n  使用者原話：{shown(record['message']['text'], 300)}")
            if record["action"].get("only_here"):
                print(f"  ~ NOTE {'、'.join(record['action']['only_here'])} 的提交不在別的分支上（squash 合併也會這樣），刪掉就只剩提交編號；使用者若以為已經合併，先告訴他")
            if record["action"]["kind"] == "worktree":  # KI-376: what goes with the folder
                notes = [_load("check_scope").ignored_note(name) for name in record["action"]["names"]]
                print("".join(f"  ~ NOTE {note}\n" for note in notes if note), end="")
            if waiting:
                print(unread_text(waiting))
            return 0
        path = transcript_of(a.session, a.transcript)
        book = next((b for b in books(places(a.cwd)) if b["session"] == (a.session or path.stem)), None)
        if book is None:
            print("CONSENT: NONE 這個對話沒有記錄過核准")
            return 0 if a.cmd == "status" else 1
        if a.cmd == "read":
            done, ended = mark_read(book, a.upto, a.verdict, a.grant)
            print(f"CONSENT: READ {len(done)} 則，{a.verdict}" + (f"；結束的核准：{'、'.join(ended)}" if ended else ""))
            return 0
        if a.cmd == "done":
            found = next((g for g in book["grants"] if g["id"] == a.grant), None)
            if found is None:
                raise NoConsent(f"沒有 {a.grant}")
            found["state"] = "done"
            save(book)
            print(f"CONSENT: DONE {a.grant}")
            return 0
        if catch_up(book):
            save(book)
        for g in book["grants"]:
            ran = sum(1 for row in book["log"] if row.get("grant") == g["id"])
            print(f"{g['id']} {g['state']} {g['action']['text']}（執行 {ran} 次）\n  使用者原話：{shown(g['message']['text'])}")
        waiting = {m["id"]: m for g in book["grants"] if g["state"] == "open" for m in unread(book, g)}
        if waiting:
            print(unread_text(sorted(waiting.values(), key=lambda m: m["offset"])))
        print(f"CONSENT: STATUS grants={len(book['grants'])} open={sum(g['state'] == 'open' for g in book['grants'])} unread={len(waiting)}")
        return 0
    except NoConsent as error:
        print(f"CONSENT: REFUSED {error}")
        return 1


if __name__ == "__main__":
    sys.exit(main())

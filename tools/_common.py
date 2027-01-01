"""Shared helpers for the DIRECTOR-WORK tools (3.0.0, items G1 and G6 of the series plan). Standard library only,
Python 3.9 or later; nothing here starts a process.

  atomic writes  write_bytes_atomic / write_text_atomic / write_json_atomic: a crash leaves the old file or the new
                 one, never half of one.
  git folders    git_dir / git_common_dir / find_repo / same_repo / exclude_file: tell a checkout, a linked worktree
                 and its main checkout apart by reading .git, gitdir: and commondir only (works where git is missing).
  log tails      read_tail / tail_lines / tail_jsonl: one read of the end of a log, the cut first line dropped.
  gate results   exit_code_from / gate_status (G2): a gate that cannot read a result never passes. A missing exit
                 code, two different ones, an empty or unreadable input is INVALID, never PASS (the agy P0: a
                 workflow took output without a `Command exited with code N` line for exit 0).
  usage numbers  usage_number / usage_numbers / usage_partial / partial_line (D7): a token count is a non-negative
                 finite number; a bool, text, a negative or not-finite number counts as 0 and marks the total
                 `partial`. Which file and which fields hold the counts is each platform's own (its adapter reads
                 them); the rule for a value that is not a count is this one.
  4.0.0 B7 (N6, N7, N5):
  exclusive      write_bytes_atomic(..., exclusive=True): refuses (FileExistsError) when the target exists (L-400-17).
  time           now_local / now_line: the time a tool prints for the agent to copy (`NOW: <ISO with offset>`);
                 the agent never writes a time itself (L-400-15: one fixed format).
  trash          trash / restore / trash_entries: a file or folder a DW tool removes is moved, never deleted:
                 send2trash when it is installed, else <root>/.dw_trash/<stamp>/<name> with a line in
                 <root>/.dw_trash/INDEX.jsonl (time, original path, where it went); restore puts it back.
  formats        schema_problems: a minimal JSON Schema subset (type, required, properties, additionalProperties,
                 items, enum, pattern, minimum, maximum, minItems, minLength) checked with the standard library.
  versions       parse_version / version_key / format_version (4.0.0 B8a): X.Y.Z, X.Y.Z+<label>.N (new variant
                 mark, PEP 440) and X.Y.Z-<label>.N (old mark, still read); anything else is None.

The tools run under `python -I`, which leaves the tools folder off sys.path, so a tool loads this file by path:

    spec = importlib.util.spec_from_file_location("dw_common", pathlib.Path(__file__).with_name("_common.py"))
    common = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(common)

Where each part comes from (the best of the four versions, merged):
  atomic writes  DW gate_check.write_snapshot and cdxdw cdx_common.atomic_write (temp file in the same folder, fsync,
                 os.replace, temp removed on any failure) with the text / JSON wrappers of agydw agy_common.
  git folders    agydw agy_common.find_git_root_and_common and dshdw bootstrap_repo.exclude_path; a .git file with no
                 commondir (a submodule) is no longer taken for a linked worktree.
  log tails      DW loop_guard.tail_entries and line_brief.tail; agydw agy_common.scan_tail_for_step is the same idea
                 for Antigravity's step logs and stays in that adapter.
  gate results   the agydw tools/agy_audit.py exit-line patterns, read strictly: no line or two codes is no result.
  usage numbers  dshdw ds.7 dsh_usage.read_number / read_usage (A1): bad fields are named and the result is partial.
"""
import base64
import collections
import contextlib
import datetime
import itertools
import json
import math
import os
import pathlib
import re
import stat
import sys
import time

TAIL_BYTES = 64 * 1024

GitRepo = collections.namedtuple("GitRepo", "root git_dir common_dir linked")
GitRepo.__doc__ = """root: the checkout folder; git_dir: its own git folder; common_dir: the folder all worktrees of the
repo share (git_dir itself for a main checkout); linked: True for a linked worktree (`git worktree add`)."""


# ------------------------------------------------------------------ atomic writes ------------------------------------

def _mode_for(target):
    try:
        return stat.S_IMODE(os.stat(target).st_mode)
    except OSError:
        mask = os.umask(0)
        os.umask(mask)
        return 0o666 & ~mask

def write_bytes_atomic(path, data, exclusive=False):
    """Write data to path through a temp file in the same folder (flush, fsync, os.replace), so a crash or a full disk
    leaves the old file or the new one, never a cut one. Makes the folder if needed; removes the temp file on any
    failure and raises. The temp name is short (.dw-XXXXXXXX.tmp) so a path near the Windows limit still fits.
    exclusive=True (4.0.0 B7, L-400-17): raise FileExistsError when the target exists, before and at the final step
    (a hard link, which fails on an existing name; where links are not supported, a check just before os.replace).
    Returns the target path."""
    target = pathlib.Path(path)
    if exclusive and target.exists():
        raise FileExistsError(f"{target} exists (exclusive write)")
    target.parent.mkdir(parents=True, exist_ok=True)
    # not tempfile.mkstemp: on Windows it takes a folder nobody may write in for a name that is taken, and tries for hours (KI-543)
    temp = str(target.parent / f".dw-{os.urandom(4).hex()}.tmp")
    fd = os.open(temp, os.O_RDWR | os.O_CREAT | os.O_EXCL | getattr(os, "O_BINARY", 0) | getattr(os, "O_NOINHERIT", 0), 0o600)
    try:
        fh = os.fdopen(fd, "wb")
    except BaseException:
        os.close(fd)
        with contextlib.suppress(OSError):
            os.unlink(temp)
        raise
    try:
        with fh:
            fh.write(data)
            fh.flush()
            os.fsync(fh.fileno())
        if os.name != "nt":  # mkstemp makes 0600; keep the old file's mode, or what open() would give a new one
            os.chmod(temp, _mode_for(target))
        if exclusive:
            _link_exclusive(temp, target)
        else:
            try:
                os.replace(temp, str(target))
            except PermissionError:  # KI-572: Windows refuses while another program has the old file open: once more
                time.sleep(0.2)
                os.replace(temp, str(target))
    except BaseException:
        with contextlib.suppress(OSError):
            os.unlink(temp)
        raise
    return target


# ---- records several programs change at the same time (6.2.0) -------------------------------------------------------
# Every hook read the whole file, changed its own part and wrote the whole file back. Of two at the same moment one change was gone; a file that could not
# be read just then counted as empty and was written back as that; a write that failed said nothing. So: one at a time, what is there now is read
# again, and only what this program changed goes into it.

LOCK_WAIT = 3  # seconds for its turn; a hook may not take longer
LATER = ".dw_later"  # beside the file: what a program could not write in its turn; the next one to write takes it along
WAITS = (0, 0.01, 0.02, 0.04, 0.08, 0.15, 0.3, 0.6)  # seconds between tries; Windows refuses while another program has the file open


def again(act):
    """act(), tried again while the system refuses it; the last refusal is raised."""
    for wait in WAITS[1:]:
        try:
            return act()
        except PermissionError:
            time.sleep(wait)
    return act()


@contextlib.contextmanager
def alone(fd):
    """One program at a time. The system gives it back when the program ends, however it ends. False: not ours within LOCK_WAIT."""
    held = False
    if os.name == "nt":
        import msvcrt
        far = 1 << 40  # no byte of the file itself: whoever reads it is not kept waiting

        def turn(how):
            at = os.lseek(fd, 0, os.SEEK_CUR)
            os.lseek(fd, far, os.SEEK_SET)
            try:
                msvcrt.locking(fd, how, 1)
            finally:
                os.lseek(fd, at, os.SEEK_SET)
        take, give = (lambda: turn(msvcrt.LK_NBLCK)), (lambda: turn(msvcrt.LK_UNLCK))
    else:
        import fcntl
        take, give = (lambda: fcntl.flock(fd, fcntl.LOCK_EX | fcntl.LOCK_NB)), (lambda: fcntl.flock(fd, fcntl.LOCK_UN))
    end = time.monotonic() + LOCK_WAIT
    while not held:
        try:
            take()
            held = True
        except OSError:
            if time.monotonic() > end:
                break
            time.sleep(0.005)
    try:
        yield held
    finally:
        if held:
            with contextlib.suppress(OSError):
                give()


def add_line(path, line):
    """LINE at the end of PATH. open(path, "a") of two programs on Windows writes one line over the other."""
    fd = again(lambda: os.open(path, os.O_RDWR | os.O_CREAT | os.O_APPEND | getattr(os, "O_BINARY", 0) | getattr(os, "O_NOINHERIT", 0), 0o644))
    try:
        with alone(fd):
            os.write(fd, line.rstrip("\n").encode("utf-8") + b"\n")
    finally:
        os.close(fd)


def read_kept(path, default):
    """The JSON in PATH, with what still waits beside it; DEFAULT when there is none or it is of another kind. OSError when it is there and cannot be read:
    that is not "empty"."""
    path = pathlib.Path(path)
    try:
        data = json.loads(again(path.read_bytes).decode("utf-8-sig"))
    except (FileNotFoundError, NotADirectoryError, ValueError):
        data = None
    data = with_later(path, data)[0]
    return data if isinstance(data, type(default)) else default


def with_later(path, now):
    """(NOW with the changes that wait for PATH, the files they are in)."""
    try:
        names = sorted(n for n in os.listdir(path.parent / LATER) if n.startswith(path.name + "@") and not n.endswith(".tmp"))
    except (FileNotFoundError, NotADirectoryError):
        return now, []
    found = []
    for file in (path.parent / LATER / n for n in names):
        try:
            one = json.loads(again(file.read_bytes).decode("utf-8"))
        except (FileNotFoundError, ValueError):  # the one whose turn it is took it along just now
            continue
        now = merged(one["base"], one["new"], now)
        found.append(file)
    return now, found


def merged(base, new, now):
    return new if now is None else with_changes(type(new)() if base is None else base, new, now)


def with_changes(base, new, now):
    """NOW with what changed from BASE to NEW."""
    if now == base or type(now) is not type(new):
        return new
    if new == base:
        return now
    if isinstance(new, dict):
        base = base if isinstance(base, dict) else {}
        out = {k: with_changes(base.get(k), new[k], v) if k in new else v for k, v in now.items() if k in new or k not in base or base[k] != v}
        return {**out, **{k: v for k, v in new.items() if k not in now and (k not in base or base[k] != v)}}
    if isinstance(new, list):
        key = lambda x: json.dumps(x, sort_keys=True, ensure_ascii=False)  # noqa: E731
        had, have = (collections.Counter(map(key, x)) for x in (base if isinstance(base, list) else [], new))
        gone, more, out, fresh = had - have, have - had, [], []
        for x in now:
            if gone[key(x)] > 0:
                gone[key(x)] -= 1
            else:
                out.append(x)
        for x in reversed(new):  # of equal ones the last is the new one
            if more[key(x)] > 0:
                more[key(x)] -= 1
                fresh.insert(0, x)
        return out + fresh
    return new


def write_kept(path, new, base=None):
    """Write NEW, which was made from BASE (what read_kept() gave; None: nothing was read), into PATH. What others changed since stays. A file that cannot be
    read as JSON is put beside it, not thrown away. Raises OSError when it cannot be written."""
    path = pathlib.Path(path)
    path.parent.mkdir(parents=True, exist_ok=True)
    fd = again(lambda: os.open(path.parent / ".dw_lock", os.O_RDWR | os.O_CREAT | getattr(os, "O_NOINHERIT", 0), 0o644))
    try:
        with alone(fd) as ours:
            if not ours:  # written now, one of the two changes would be gone without a word
                (path.parent / LATER).mkdir(exist_ok=True)
                again(lambda: write_bytes_atomic(path.parent / LATER / f"{path.name}@{time.time_ns()}-{os.getpid()}", json.dumps({"base": base, "new": new}).encode("utf-8")))
                return new
            try:
                now = json.loads(again(path.read_bytes).decode("utf-8-sig"))
            except FileNotFoundError:
                now = None
            except ValueError:
                now = None
                again(lambda: os.replace(path, path.with_name(f"{path.name}.broken-{time.strftime('%m%d-%H%M%S')}")))
            all_of_it, waited = with_later(path, now)
            new = merged(base, new, all_of_it)
            if new != now:
                text = json.dumps(new, ensure_ascii=False)
                again(lambda: write_bytes_atomic(path, text.encode("utf-8")))
            for file in waited:
                with contextlib.suppress(FileNotFoundError):
                    again(file.unlink)
    finally:
        os.close(fd)
    return new


NOT_WRITTEN = "not_written.jsonl"


def not_written(path, error):
    """A record that could not be written is named in the state folder (doctor.py reads it); never raises."""
    path = pathlib.Path(path)
    with contextlib.suppress(OSError):
        add_line(path.parent / NOT_WRITTEN, json.dumps({"at": now_local(), "file": path.name, "why": f"{type(error).__name__} {getattr(error, 'winerror', None) or error.errno}"}, ensure_ascii=False))


def free_path(path, tail=""):
    """6.0.0 (KI-422): path when nothing has that name, else the same name with -2, -3 ... (before `tail`, which the name
    ends with): two backups of one second never take each other's place."""
    path, count = pathlib.Path(path), 1
    head = path.name[:len(path.name) - len(tail)] if tail else path.name
    while os.path.lexists(path):
        count += 1
        path = path.with_name(f"{head}-{count}{tail}")
    return path


def _link_exclusive(temp, target):
    """Give the finished temp file the target name only when that name is free; the temp file is removed after."""
    try:
        os.link(temp, str(target))
    except FileExistsError:
        raise
    except (OSError, NotImplementedError, AttributeError):
        if target.exists():
            raise FileExistsError(f"{target} exists (exclusive write)") from None
        os.replace(temp, str(target))
        return
    with contextlib.suppress(OSError):
        os.unlink(temp)


def write_text_atomic(path, text, encoding="utf-8", newline="\n", exclusive=False):
    """write_bytes_atomic for text. newline="\\n" (default) writes LF on every system; newline=None writes the
    system's line ending as open(path, "w") does; any other string replaces each "\\n"."""
    if newline is None:
        newline = os.linesep
    if newline != "\n":
        text = text.replace("\n", newline)
    return write_bytes_atomic(path, text.encode(encoding), exclusive=exclusive)


def write_json_atomic(path, value, indent=2, newline="\n", exclusive=False):
    """value as UTF-8 JSON (non-ASCII kept as is) and a closing newline, written atomically."""
    return write_text_atomic(path, json.dumps(value, ensure_ascii=False, indent=indent) + "\n", newline=newline,
                             exclusive=exclusive)


# ------------------------------------------------------------------ time from the tool (4.0.0 N6) --------------------

PLAIN_WORD = re.compile(r"(?![-=][^\n]*[.:])[\w./:=+-]+")


def shell_word(word):
    """WORD as one argument that PowerShell, cmd and POSIX shells all take for exactly this text and nothing to run, or None: no quoting does that."""
    if PLAIN_WORD.fullmatch(word):
        return word
    return None if not word or re.search(r"[\"`$%!\u201c-\u201f\x00-\x1f\x7f-\x9f\u2028\u2029]|\\\\|\\$", word) else f'"{word}"'


def shell_folder(path):
    """PATH in quotes for a line that is printed to be copied; a folder whose name a shell would read as something else is not written out."""
    path = str(path).replace("\\", "/")
    return f'"{path}"' if shell_word(path) else "這個資料夾"


def shell_words(words, before=""):
    """The words for a line that is printed to be copied (6.0.0): BEFORE and each quoted, or `--words64` with all of them in letters and digits when
    one cannot be, or when it is long. unpacked() reads that."""
    out = [shell_word(str(w)) for w in words]
    if None not in out and sum(map(len, out)) < 300:
        return " ".join([*([before] if before else []), *out])
    return "--words64 " + base64.urlsafe_b64encode(json.dumps([str(w) for w in words], ensure_ascii=False).encode("utf-8")).decode("ascii").rstrip("=")


def own_names(text, paper):
    """6.1.0 (KI-515): TEXT with the fixed English keys of PAPER (vocabulary.json own_names: brief, verdict, handover) read as DW's own names, whatever
    display name stands beside them in the user's language. Only where a name counts: a heading, the start of a line, the second cell of a row. The file is not changed."""
    names = json.loads(pathlib.Path(__file__).with_name("vocabulary.json").read_text(encoding="utf-8"))["own_names"][paper]
    keys = "|".join(sorted(names, key=len, reverse=True))
    one = rf"(?<![A-Za-z0-9_])({keys})(?![A-Za-z0-9_])"
    text = re.sub(rf"(?m)^(##[ \t]+)[^\n]*?{one}[^\n]*", lambda m: m[1] + names[m[2]], text)
    text = re.sub(rf"(?m)^([ \t]*(?:[-*][ \t]*)?){one}(?:[ \t]*[（(][^）)\n]*[）)])?(?=[ \t]*[:：])", lambda m: m[1] + names[m[2]], text)
    return re.sub(rf"(?m)^([ \t]*\|[^|\n]*\|[ \t]*){one}[^|\n]*(?=\|)", lambda m: m[1] + names[m[2]] + " ", text)


def unpacked(text):
    """The words of `--words64 TEXT`; ValueError: it is not one."""
    words = json.loads(base64.urlsafe_b64decode(text + "=" * (-len(text) % 4)).decode("utf-8"))
    if not (isinstance(words, list) and words and all(isinstance(w, str) for w in words)):
        raise ValueError("no list of words")
    return words


def now_local(override=None):
    """Now as ISO 8601 with this computer's offset, to the second (2026-12-04T15:03:00+08:00). override: an aware
    datetime (tests)."""
    stamp = override or datetime.datetime.now(datetime.timezone.utc)
    return stamp.astimezone().isoformat(timespec="seconds")


def now_line(override=None):
    """The one line a tool or hook prints so the agent copies the time instead of writing one (L-400-15)."""
    return f"NOW: {now_local(override)} (clock)"


# ------------------------------------------------------------------ trash instead of delete (4.0.0 N7) ---------------

TRASH_DIR = ".dw_trash"
TRASH_INDEX = "INDEX.jsonl"


def _send2trash():
    try:
        from send2trash import send2trash  # noqa: PLC0415 - optional, used only when installed
        return send2trash
    except ImportError:
        return None


def trash(path, root, use_system=None, now=None, **more):
    """Move a file or folder out of the way instead of deleting it. use_system None: the system recycle bin through
    send2trash when it is installed, else the project trash; False: always the project trash
    (<root>/.dw_trash/<UTC stamp>-<n>/<name>, with a line in INDEX.jsonl). Returns {"how", "original", "stored"};
    raises FileNotFoundError when the path is not there. MORE: what else its line in the index keeps. Never deletes."""
    source = pathlib.Path(path).resolve()
    if not source.exists() and not source.is_symlink():
        raise FileNotFoundError(str(source))
    send = _send2trash() if use_system is not False else None
    stamp = (now or datetime.datetime.now(datetime.timezone.utc)).astimezone(datetime.timezone.utc)
    if send is not None:
        send(str(source))
        entry = {"at": stamp.isoformat(timespec="seconds"), "how": "send2trash", "original": str(source), "stored": None}
    else:
        base = pathlib.Path(root).resolve() / TRASH_DIR
        if base == source or base in source.parents:
            raise ValueError(f"{source} is inside the trash; it is not moved again")
        base.mkdir(parents=True, exist_ok=True)
        for n in itertools.count(1):  # 6.2.0: made, not looked for first: two programs at the same second took the same number and one of them failed
            folder = base / f"{stamp:%Y%m%dT%H%M%SZ}-{n}"
            with contextlib.suppress(FileExistsError):
                folder.mkdir()
                break
        if not (base / ".gitignore").exists():  # 6.1.0 (KI-544): git add -A must not take what was thrown away
            (base / ".gitignore").write_text("*\n", encoding="utf-8")
        stored = folder / source.name
        os.replace(str(source), str(stored)) if _same_drive(source, folder) else _move(source, stored)
        entry = {"at": stamp.isoformat(timespec="seconds"), "how": "dw_trash", "original": str(source),
                 "stored": str(stored), **more}
        add_line(base / TRASH_INDEX, json.dumps(entry, ensure_ascii=False))
    return entry


def _same_drive(a, b):
    return os.path.splitdrive(str(a))[0].lower() == os.path.splitdrive(str(b))[0].lower()


def _move(source, stored):
    import shutil  # noqa: PLC0415
    shutil.move(str(source), str(stored))


def trash_entries(root):
    """The project trash index of root, oldest first: a list of {"at", "how", "original", "stored"}."""
    index = pathlib.Path(root).resolve() / TRASH_DIR / TRASH_INDEX
    out = []
    try:
        lines = index.read_text(encoding="utf-8").splitlines()
    except OSError:
        return out
    for line in lines:
        with contextlib.suppress(ValueError):
            item = json.loads(line)
            if isinstance(item, dict) and item.get("stored"):
                out.append(item)
    return out


def restore(root, original=None, stored=None):
    """Put the newest trashed copy of `original` (or the entry whose stored path is `stored`) back where it was.
    Refuses (FileExistsError) when something is at the original path now; FileNotFoundError when there is no such
    entry or its stored copy is gone. Returns the entry."""
    want_o = str(pathlib.Path(original).resolve()) if original else None
    want_s = str(pathlib.Path(stored).resolve()) if stored else None
    found = [e for e in trash_entries(root) if (want_o and e["original"] == want_o) or (want_s and e["stored"] == want_s)]
    found = [e for e in found if pathlib.Path(e["stored"]).exists()]
    if not found:
        raise FileNotFoundError(f"no trashed copy of {original or stored} in {pathlib.Path(root) / TRASH_DIR}")
    entry = found[-1]
    target = pathlib.Path(entry["original"])
    if target.exists():
        raise FileExistsError(f"{target} exists; move it away first (restore never overwrites)")
    target.parent.mkdir(parents=True, exist_ok=True)
    os.replace(entry["stored"], str(target)) if _same_drive(entry["stored"], target) else _move(entry["stored"], target)
    return entry


# ------------------------------------------------------------------ format definitions (4.0.0 N5) -------------------

SCHEMA_TYPES = {"object": dict, "array": list, "string": str, "boolean": bool, "null": type(None)}


def _is_type(value, kind):
    if kind == "integer":
        return isinstance(value, int) and not isinstance(value, bool)
    if kind == "number":
        return isinstance(value, (int, float)) and not isinstance(value, bool)
    return isinstance(value, SCHEMA_TYPES.get(kind, ()))


def schema_problems(value, schema, where="$"):
    """Problems of value against a JSON Schema subset (type, enum, required, properties, additionalProperties,
    items, pattern, minLength, minItems, minimum, maximum); [] when it fits. Keys outside the subset are ignored."""
    out = []
    kinds = schema.get("type")
    if kinds is not None:
        kinds = kinds if isinstance(kinds, list) else [kinds]
        if not any(_is_type(value, k) for k in kinds):
            return [f"{where}: want {' or '.join(kinds)}, got {type(value).__name__}"]
    if "enum" in schema and value not in schema["enum"]:
        out.append(f"{where}: {value!r} is not one of {schema['enum']}")
    if isinstance(value, str):
        if len(value) < schema.get("minLength", 0):
            out.append(f"{where}: shorter than {schema['minLength']}")
        if "pattern" in schema and not re.search(schema["pattern"], value):
            out.append(f"{where}: does not match {schema['pattern']}")
    if _is_type(value, "number"):
        if "minimum" in schema and value < schema["minimum"]:
            out.append(f"{where}: below {schema['minimum']}")
        if "maximum" in schema and value > schema["maximum"]:
            out.append(f"{where}: above {schema['maximum']}")
    if isinstance(value, list):
        if len(value) < schema.get("minItems", 0):
            out.append(f"{where}: fewer than {schema['minItems']} items")
        if isinstance(schema.get("items"), dict):
            for i, item in enumerate(value):
                out += schema_problems(item, schema["items"], f"{where}[{i}]")
    if isinstance(value, dict):
        props = schema.get("properties", {})
        for key in schema.get("required", []):
            if key not in value:
                out.append(f"{where}: missing {key}")
        extra = schema.get("additionalProperties", True)
        for key, item in value.items():
            if key in props:
                out += schema_problems(item, props[key], f"{where}.{key}")
            elif extra is False and not str(key).startswith("_"):
                out.append(f"{where}: unknown key {key}")
            elif isinstance(extra, dict):
                out += schema_problems(item, extra, f"{where}.{key}")
    return out


# ------------------------------------------------------------------ git folders (files only) -------------------------

def _resolve(base, text):
    p = pathlib.Path(text.strip())
    return (p if p.is_absolute() else pathlib.Path(base) / p).resolve()


def git_dir(folder):
    """The git folder of the checkout at `folder` (not its parents): <folder>/.git when that is a folder, the folder a
    `.git` file names (`gitdir: ...`, a linked worktree or a submodule), else None. Reads files only."""
    dot = pathlib.Path(folder) / ".git"
    try:
        if dot.is_dir():
            return dot.resolve()
        if dot.is_file():
            m = re.match(r"gitdir:\s*(.+)", dot.read_text(encoding="utf-8", errors="replace").strip())
            if m:
                return _resolve(dot.parent, m.group(1))
    except (OSError, ValueError):
        pass
    return None


def git_common_dir(gitdir):
    """The common git folder for a git folder: the one its `commondir` file names (a linked worktree), else gitdir."""
    gitdir = pathlib.Path(gitdir)
    try:
        text = (gitdir / "commondir").read_text(encoding="utf-8", errors="replace").strip()
    except OSError:
        return gitdir
    return _resolve(gitdir, text) if text else gitdir


def worktree_line(path):
    """The report's WORKTREE line for the checkout holding path, or None outside a checkout: `WORKTREE: 隔離 worktree
    <root>` for a linked worktree, `WORKTREE: 共用 checkout（主 checkout） <root>` for a main checkout. Read from the git
    folders (find_repo), so a path spelled through a link or a junction is never taken for an isolated worktree and it
    works where git is missing. 5.0.0 (KI-099): the one copy; scope_check.py, worktree.py status and gate_check's report
    skeleton all print this line (it was two copies that printed the root two ways)."""
    repo = find_repo(path)
    if repo is None:
        return None
    root = pathlib.Path(repo.root).resolve()
    return f"WORKTREE: {'隔離 worktree' if repo.linked else '共用 checkout（主 checkout）'} {root}"


def find_repo(start):
    """GitRepo for the checkout holding `start` (a file or a folder), walking up its parents; None outside a repo or
    when the first .git found cannot be read. Reads files only, so it also works where git is not installed."""
    try:
        cur = pathlib.Path(start).resolve()
    except (OSError, ValueError, RuntimeError):
        return None
    if cur.is_file():
        cur = cur.parent
    for folder in (cur, *cur.parents):
        if not os.path.lexists(folder / ".git"):
            continue
        gd = git_dir(folder)
        if gd is None:
            return None
        common = git_common_dir(gd)
        return GitRepo(folder, gd, common, (gd / "commondir").is_file())
    return None


def _key(path):
    return os.path.normcase(str(path))


def same_repo(a, b):
    """True when a and b sit in checkouts of the same repository (a worktree and its main checkout count as the same,
    two clones do not): their common git folders are the same folder. False when either is outside a repo."""
    ra, rb = find_repo(a), find_repo(b)
    return bool(ra and rb) and _key(ra.common_dir) == _key(rb.common_dir)


def exclude_file(start):
    """The info/exclude file git reads for the checkout holding `start`: it lives in the common git folder, so every
    worktree of a repo shares it (what `git rev-parse --git-path info/exclude` prints). None outside a repo."""
    repo = find_repo(start)
    return None if repo is None else repo.common_dir / "info" / "exclude"


# ------------------------------------------------------------------ log tails ----------------------------------------

def read_tail(path, limit=TAIL_BYTES):
    """(data, cut): the last `limit` bytes of a file in one read; cut is True when the file is longer, so the first
    line of data may be the end of a longer line. Raises OSError (FileNotFoundError for a missing file)."""
    with open(path, "rb") as fh:
        fh.seek(0, os.SEEK_END)
        size = fh.tell()
        fh.seek(max(0, size - limit))
        return fh.read(), size > limit


def _tail_raw_lines(data, cut):
    lines = data.split(b"\n")
    if cut:
        lines = lines[1:]
    if lines and lines[-1] == b"":
        lines.pop()
    return lines


def tail_lines(path, count=None, limit=TAIL_BYTES):
    """The last `count` lines (all of the tail when count is None) of a text file, UTF-8 with bad bytes replaced,
    line endings removed; a cut first line is dropped. Raises OSError like read_tail."""
    data, cut = read_tail(path, limit)
    lines = [line.decode("utf-8", errors="replace").rstrip("\r") for line in _tail_raw_lines(data, cut)]
    if count is None:
        return lines
    return lines[-count:] if count > 0 else []


def tail_jsonl(path, limit=TAIL_BYTES):
    """The JSON objects (dicts) on the lines in the last `limit` bytes of a JSON-lines log, oldest first. A cut first
    line, blank lines, lines that are not JSON and JSON that is not an object are skipped; [] when the file cannot be
    read."""
    try:
        data, cut = read_tail(path, limit)
    except OSError:
        return []
    out = []
    for line in _tail_raw_lines(data, cut):
        try:
            entry = json.loads(line.decode("utf-8", errors="replace"))
        except ValueError:
            continue
        if isinstance(entry, dict):
            out.append(entry)
    return out


# ------------------------------------------------------------------ gate results (G2) --------------------------------
# A line that states a command's exit code, at the start of a line: `Command exited with code 3` (Antigravity),
# `Exit code: 3`, `EXIT_CODE: 3`, `exit=3`.
EXIT_LINE = re.compile(r"^[ \t]*(?:Command exited with code|Exit code:|EXIT_CODE[ \t]*[:=]|exit=)[ \t]*(-?\d+)\b",
                       re.M | re.I)


def exit_code_from(text, pattern=EXIT_LINE):
    """The exit code a command's text output states, or None: no such line, or lines with two different codes (a
    command can print a line that looks like the harness's own). None is no result; gate_status(None) is INVALID."""
    if not isinstance(text, str):
        return None
    codes = {int(m.group(1)) for m in pattern.finditer(text)}
    return codes.pop() if len(codes) == 1 else None


def gate_status(code):
    """PASS only for exit code 0; INVALID for no code (None, or not a whole number); FAIL for any other code."""
    if isinstance(code, bool) or not isinstance(code, int):
        return "INVALID"
    return "PASS" if code == 0 else "FAIL"


# ------------------------------------------------------------------ rules-pack versions (4.0.0 B8a) ------------------
# A rules-pack version: <major>.<minor>.<patch>, a leading v allowed, plus an optional variant mark. Since 4.0.0 the
# mark is PEP 440's local version, +<label>.<n> (4.0.0+cld.2); the old -<label>.<n> (3.0.0-cld.1, not PEP 440) is
# still read, so a project written before 4.0.0 keeps working. The label is letters only (cld, cdx, agy, ds, ...).
VERSION_SHAPE = re.compile(r"^v?(\d+)\.(\d+)\.(\d+)(?:([+-])([A-Za-z]+)\.(\d+))?$")
# 6.0.0: 1.2.0-beta.1 is a test version (common.test_version), no old platform mark; behind a + stands a platform, never one of these.
TEST_LABELS = ("alpha", "beta", "rc", "dev", "test", "internal", "pre")
# Order of one base version: x.y.z-<label>.n (the old mark, ordered as a pre-release, as release.py always did) <
# x.y.z < x.y.z+<label>.n (PEP 440: a local version sorts after its public version).
_MARK_RANK = {"-": 0, "": 1, "+": 2}


def parse_version(text):
    """(major, minor, patch, sep, label, n) of a rules-pack version, sep "+" (new), "-" (old) or "" (no mark; label ""
    and n 0), or None when the text is not of that shape (a caller prints INVALID, never guesses)."""
    m = VERSION_SHAPE.match(text.strip()) if isinstance(text, str) else None
    if not m:
        return None
    major, minor, patch, sep, label, n = m.groups()
    return int(major), int(minor), int(patch), sep or "", label or "", int(n or 0)


def test_version(text):
    """Is this a test version (1.2.0-beta.1, 1.2.0-rc.2), which is not the version users get?"""
    parsed = parse_version(text)
    return bool(parsed and parsed[3] == "-" and parsed[4].lower() in TEST_LABELS)


def version_key(text):
    """A sort key (major, minor, patch, rank, label, n), or None for a text that is not a version: the base version
    first, then -<label>.n < plain < +<label>.n, then the label, then n."""
    parsed = parse_version(text)
    if parsed is None:
        return None
    major, minor, patch, sep, label, n = parsed
    return major, minor, patch, _MARK_RANK[sep], label, n


def format_version(major, minor, patch, label="", n=0, sep="+"):
    """The text of a version; with a label the mark is +<label>.<n> unless sep says otherwise."""
    return f"{major}.{minor}.{patch}" + (f"{sep}{label}.{n}" if label else "")


# ------------------------------------------------------------------ usage numbers (D7) -------------------------------
def usage_number(value, field="value", invalid=None):
    """A token count from a platform's usage record: a non-negative finite int or float is itself. None (the record
    has no such field) is 0 and fine. Anything else is 0 and `(field, what it was)` is added to invalid: a bool (True is
    not 1 token), text (even "12"), a negative or not-finite number, a list or an object. A total that took such a 0 is
    partial, never a measured number (3.0.0 D7, from dshdw ds.7)."""
    if value is None:
        return 0
    if isinstance(value, (int, float)) and not isinstance(value, bool) and math.isfinite(value) and value >= 0:
        return value
    if invalid is not None:
        kind = "bool" if isinstance(value, bool) else type(value).__name__
        invalid.append((field, f"{kind}({value!r})"[:40]))
    return 0


def usage_numbers(record, keys, prefix="", invalid=None):
    """[usage_number(record[key]) for key in keys]. None gives zeros; a record that is not an object is one invalid
    field (prefix without its dot, or "usage") and gives zeros."""
    if record is None:
        return [0] * len(keys)
    if not isinstance(record, dict):
        if invalid is not None:
            invalid.append((prefix.rstrip(".") or "usage", f"{type(record).__name__}({record!r})"[:40]))
        return [0] * len(keys)
    return [usage_number(record.get(key), prefix + key, invalid) for key in keys]


def usage_partial(invalid):
    """The fields every usage report carries: {"partial": bool, "invalid_count": n, "invalid_fields": sorted names}."""
    invalid = invalid or []
    return {"partial": bool(invalid), "invalid_count": len(invalid),
            "invalid_fields": sorted({field for field, _ in invalid})}


def partial_line(invalid, shown=5):
    """One line for a partial usage read, or None when nothing was invalid: how many values, the first few, and that the
    totals are a lower bound, not a measurement."""
    if not invalid:
        return None
    first = ", ".join(f"{field}={what}" for field, what in invalid[:shown])
    more = f" (+{len(invalid) - shown} more)" if len(invalid) > shown else ""
    return (f"PARTIAL usage: {len(invalid)} value(s) were not a non-negative number and count as 0: {first}{more}; "
            "the totals are a lower bound, not a measurement")


def main(argv=None):
    import argparse
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--now", action="store_true", help="4.0.0 B7: print the NOW line (the time to copy, L-400-15)")
    a = ap.parse_args(argv)
    if a.now:
        print(now_line())
        return 0
    print("_common: shared helpers for the tools in this folder; nothing to run (see --help)")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())


# ------------------------------------------------------------------ what several tools read or say alike ------------

def parse_list(text, key):
    """Items of a `KEY:` line followed by `- item` lines; None when the key is missing. ` #` starts a comment; an item
    written in backticks (`- `a #b.txt``) is taken as it is, so a name holding ` #` round-trips (S02)."""
    lines = text.splitlines()
    for n, line in enumerate(lines):
        if re.fullmatch(rf"\s*{key}\s*[:：]\s*", line):
            items = []
            for item in lines[n + 1:]:
                m = re.match(r"\s*-\s+(.*)", item)
                if not m:
                    break
                quoted = re.fullmatch(r"`([^`]+)`(?:\s+#.*)?\s*", m.group(1))
                items.append(quoted.group(1) if quoted else re.split(r"\s+#", m.group(1))[0].strip())
            return items
    return None


def split_cells(line):
    r"""The cells of a table row: `|` splits, except inside a backtick code span or escaped as `\|` (which becomes `|`)."""
    cells, cell, fence, i = [], [], 0, 0
    line = line.strip()
    if line.startswith("|"):
        line = line[1:]
    if line.endswith("|") and not line.endswith("\\|"):
        line = line[:-1]
    while i < len(line):
        ch = line[i]
        if ch == "`":
            run = len(line[i:]) - len(line[i:].lstrip("`"))
            fence = 0 if fence == run else (run if fence == 0 else fence)
            cell.append("`" * run)
            i += run
            continue
        if ch == "\\" and i + 1 < len(line) and line[i + 1] == "|":
            cell.append("|")
            i += 2
            continue
        if ch == "|" and not fence:
            cells.append("".join(cell).strip())
            cell = []
        else:
            cell.append(ch)
        i += 1
    cells.append("".join(cell).strip())
    return cells


def not_utf8(error, argv=None):
    """2.2 (v2.1.0 known issue): one line, never a traceback, for an input file that is not UTF-8 text. It names the
    file when it is on the command line or in a folder there (text files only: .md .json .jsonl .txt .log)."""
    named = []
    for arg in (sys.argv[1:] if argv is None else argv):
        path = pathlib.Path(arg)
        try:
            files = [path] if path.is_file() else (list(itertools.islice(
                (p for p in path.rglob("*") if p.suffix.lower() in (".md", ".json", ".jsonl", ".txt", ".log")
                 and ".git" not in p.parts), 2000)) if path.is_dir() else [])
        except (OSError, ValueError):
            files = []
        for file in files:
            try:
                file.read_bytes().decode("utf-8")
            except UnicodeDecodeError:
                named.append(str(file))
            except OSError:
                pass
    where = f" ({', '.join(dict.fromkeys(named[:3]))})" if named else ""
    return f"a file is not UTF-8 text{where}: {error.reason} at byte {error.start}; save it as UTF-8 and run again"


def use_work_temp():
    """2.2.5 (B9): with WORK_DIR set, temp files go to WORK_DIR/tmp. Git Bash exports TMPDIR (the system temp folder)
    and Python's tempfile reads TMPDIR before TEMP / TMP, so `export TEMP=...` alone never reached Windows Python."""
    work = os.environ.get("WORK_DIR", "").strip()
    if not work:
        return None
    folder = os.path.join(work, "tmp")
    os.makedirs(folder, exist_ok=True)
    import tempfile  # here only: every hook loads this file
    tempfile.tempdir = folder
    for name in ("TMPDIR", "TEMP", "TMP"):
        os.environ[name] = folder
    return folder

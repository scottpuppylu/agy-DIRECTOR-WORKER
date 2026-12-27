#!/usr/bin/env python3
"""fast_start.py: a hook that starts sooner, with the same checks and the same answers (6.1.0, KI-517).

What a user waits for at every action is Python getting ready, not the check itself: a hook of this folder prepares 50 to 460 patterns
and uses a few of them. Here a pattern is prepared when it is first used. That holds only for a file whose patterns were ALL prepared
without an error once, by this same Python, and that has not changed since (time and size, what Python goes by for its own compiled
files). A file that is new or changed is prepared in full at the start, as without this program, so a pattern that is written wrong is
reported at once. The rules file is treated the same way, by its content (hook_guard.load_rules).

What was seen in order is kept in __pycache__/dw_ready.<python>.json beside the tools. No file, one that cannot be read, or one of another
Python: nothing is known, all is prepared. If a pattern kept back turns out broken all the same, the hook ends with an error and
safe_hook_guard.py stops the call: it is never taken for "no rule applies".

Usage (the hook commands setup_project_settings.py writes; every tool still works by itself, only slower):
  python -I -X utf8 fast_start.py TOOL.py [the options of the tool]
runs TOOL.py exactly as `python TOOL.py` does, from the form Python keeps of a program it has read before: a program named on the
command line is translated anew at every start, 3 to 22 ms for these. A tool that changed is translated anew, as for every import.
Input, output and exit code are those of the tool. safe_hook_guard.py takes class Ready from here, and works without it.
  python -I -X utf8 fast_start.py TOOL.py [its options] + OTHER.py [its options]
runs both on the same input in one start: after a tool ran, its record (audit_log.py) and the look for planted instructions
(inject_scan.py). Neither sees the other, one that breaks does not take the other with it, and what both say comes back as one answer.
A tool named in ONLY is run for those tools of the host alone, as its own hook entry would be."""
import contextlib
import hashlib
import importlib.machinery
import importlib.util
import io
import json
import os
import pathlib
import re
import sys
import types

HERE = pathlib.Path(__file__).resolve().parent
OFTEN = ("match", "search", "sub", "fullmatch", "finditer", "findall", "split", "subn")
INLINE = ("<listcomp>", "<genexpr>", "<dictcomp>", "<setcomp>")  # before Python 3.12 these have a frame of their own
MOST = 40  # rules files remembered
ONLY = {"inject_scan.py": r"Read|WebFetch|WebSearch|Bash|PowerShell|Grep|mcp__.*"}  # INJECT_MATCHER of setup_project_settings.py


class Later:
    """A pattern that is prepared when it is first used. It says it is a re.Pattern, so re.sub(pattern, ...) takes it."""

    def __init__(self, make, pattern, flags):
        self._given = make, pattern, flags

    __class__ = property(lambda self: re.Pattern)

    def __getattr__(self, name):  # only what the object does not have yet
        make, pattern, flags = self.__dict__["_given"]
        if name == "pattern":
            return pattern
        try:
            made = make(pattern, flags)
        except re.error as error:  # SystemExit: no `except Exception` on the way may take it for "nothing found"
            raise SystemExit(f"a pattern is written wrong: {str(pattern)[:80]!r}: {error}") from None
        self.__dict__.update({n: getattr(made, n) for n in OFTEN})
        return getattr(made, name)


class Ready:
    """What this Python has prepared in full before: {file: [time, size]} of the tools, and the rules files by content."""

    def __init__(self, folder=HERE):
        self.folder = pathlib.Path(folder).resolve()
        self.home = os.path.normcase(str(self.folder))
        self.path = pathlib.Path(importlib.util.cache_from_source(str(self.folder / "dw_ready.py"))).with_suffix(".json")
        self.new, self.bad, self.seen = {}, set(), {}
        try:
            data = json.loads(self.path.read_text(encoding="utf-8"))
            files, rules = data["files"], data["rules"]
            good = data["python"] == sys.version and isinstance(files, dict) and isinstance(rules, list)
        except (OSError, ValueError, KeyError, TypeError):
            good = False
        self.files, self.rules = (files, rules) if good else ({}, [])

    def mark(self, file):
        try:
            found = os.stat(file)
        except OSError:
            return None
        return [found.st_mtime_ns, found.st_size]

    def known(self, file):
        """Was every pattern of this tool file prepared once, as the file is now? Asked once a file."""
        if file not in self.seen:
            ours = os.path.normcase(os.path.dirname(os.path.abspath(file))) == self.home
            mark = self.mark(file) if ours else None
            self.seen[file] = mark is not None and self.files.get(os.path.basename(file)) == mark
            if mark is not None and not self.seen[file]:
                self.new[os.path.basename(file)] = mark
        return self.seen[file]

    @contextlib.contextmanager
    def later(self):
        """While this runs, the patterns a known tool file makes as it is loaded are prepared when they are used."""
        real = re.compile

        def compile(pattern, flags=0):  # noqa: A001 - it stands in for re.compile
            frame = sys._getframe(1)
            while frame.f_code.co_name in INLINE and frame.f_back:
                frame = frame.f_back
            file = frame.f_globals.get("__file__") if frame.f_code.co_name == "<module>" else None
            if isinstance(file, str) and self.known(file) and isinstance(pattern, (str, bytes)):
                return Later(real, pattern, flags)
            try:
                return real(pattern, flags)
            except re.error:
                self.bad.add(os.path.basename(str(file)))
                raise
        re.compile = compile
        try:
            yield self
        finally:
            re.compile = real

    def rules_key(self, raw):
        """The number of a rules file as it is, with the program that checks it."""
        return hashlib.sha256(json.dumps(self.mark(self.folder / "hook_guard.py")).encode() + raw).hexdigest()

    def keep(self, rules=None):
        """Write down what was prepared in full this time. One that cannot be written changes nothing: the next start prepares all again."""
        files = {n: m for n, m in self.new.items() if n not in self.bad and self.mark(self.folder / n) == m}
        if not files and rules is None or sys.dont_write_bytecode:
            return
        self.files, self.new = {**self.files, **files}, {}
        if rules is not None:
            self.rules = [*(r for r in self.rules if r != rules), rules][-MOST:]
        beside = self.path.with_name(f"{self.path.name}.{os.getpid()}.tmp")
        try:
            self.path.parent.mkdir(exist_ok=True)
            beside.write_text(json.dumps({"python": sys.version, "files": self.files, "rules": self.rules}), encoding="utf-8")
            os.replace(beside, self.path)
        except OSError:
            with contextlib.suppress(OSError):
                beside.unlink()


def run(argv):
    """Run a tool as the program: argv is its file and its options. It ends as the tool does (SystemExit, or the error it dies of)."""
    file = os.path.abspath(argv[0])
    module = types.ModuleType("__main__")
    module.__file__, module.__loader__ = file, importlib.machinery.SourceFileLoader("__main__", file)
    sys.argv, sys.modules["__main__"] = [file, *argv[1:]], module
    ready = Ready(os.path.dirname(file))
    try:
        with ready.later():
            exec(module.__loader__.get_code("__main__"), module.__dict__)
    except SystemExit as end:
        if not isinstance(end.code, str):  # text: it died of something
            ready.keep()
        raise
    ready.keep()


def part(argv, raw):
    """(exit code, what it printed, what it said on stderr) of one tool that is given RAW as its input."""
    kept = sys.stdin, sys.stdout, sys.stderr, sys.argv, sys.modules["__main__"]
    out, err = (io.TextIOWrapper(io.BytesIO(), encoding="utf-8", errors="backslashreplace", newline="\n") for _ in range(2))
    code, said = 0, ""
    sys.stdin, sys.stdout, sys.stderr = io.TextIOWrapper(io.BytesIO(raw), encoding="utf-8", errors="replace"), out, err
    try:
        run(argv)
    except SystemExit as end:
        code, said = (end.code or 0, "") if isinstance(end.code, (int, type(None))) else (1, f"{end.code}\n")
    except Exception as error:  # noqa: BLE001 - it is reported, and the other one still runs
        code, said = 1, f"{os.path.basename(argv[0])}: {type(error).__name__}: {error}\n"
    finally:
        sys.stdin, sys.stdout, sys.stderr, sys.argv, sys.modules["__main__"] = kept
    texts = []
    for stream in (out, err):
        stream.flush()
        texts.append(stream.buffer.getvalue().decode("utf-8", "replace"))
    return code, texts[0], texts[1] + said


def joined(texts):
    """One answer of what several hooks printed: their words for the agent and for the user one after the other, every other field as it was."""
    texts = [t for t in texts if t.strip()]
    if len(texts) < 2:
        return "".join(texts)
    whole, inner, words = {}, {"hookEventName": "PostToolUse"}, []
    for text in texts:
        try:
            data = json.loads(text)
        except ValueError:
            data = None
        if not isinstance(data, dict):
            words.append(text.strip())
            continue
        own = data.pop("hookSpecificOutput", None)
        own = dict(own) if isinstance(own, dict) else {}
        words.append(str(own.pop("additionalContext", "") or ""))
        inner.update(own)
        for key, value in data.items():
            whole[key] = f"{whole[key]}\n{value}" if isinstance(value, str) and isinstance(whole.get(key), str) and whole[key] != value else value
    if any(words):
        inner["additionalContext"] = "\n".join(w for w in words if w)
    return json.dumps({**whole, "hookSpecificOutput": inner}) + "\n"


def run_each(tools):
    """Every tool of TOOLS ([[file, its options...], ...]) on this input; the exit code of the whole."""
    raw = sys.stdin.buffer.read()
    try:
        name = str(json.loads(raw.decode("utf-8-sig")).get("tool_name") or "")
    except (ValueError, AttributeError):
        name = None  # not readable: each says so itself
    done = [part(argv, raw) for argv in tools if name is None or re.fullmatch(ONLY.get(os.path.basename(argv[0]), ".*"), name, re.S)]
    text, said, code = joined([out for _, out, _ in done]), "".join(err for *_, err in done), max((code for code, *_ in done), default=0)
    if code == 2:  # the host reads stderr alone then
        said, text = said + text, ""
    elif code and text:  # and nothing but stderr after another error: the words of the one that went well must arrive
        text, said, code = joined([text, json.dumps({"systemMessage": said.strip()})]), "", 0
    for stream, words in ((sys.stdout, text), (sys.stderr, said)):
        stream.reconfigure(encoding="utf-8", errors="backslashreplace")
        stream.write(words)
    return code


def split(argv):
    """The tools of a command line, one after each +."""
    out = [[]]
    for word in argv:
        if word == "+":
            out.append([])
        else:
            out[-1].append(word)
    return [one for one in out if one]


if __name__ == "__main__":
    if not sys.argv[1:] or sys.argv[1] in ("-h", "--help"):
        sys.stdout.reconfigure(encoding="utf-8")
        print(__doc__)
        sys.exit(0 if sys.argv[1:] else 2)
    if "+" in sys.argv:
        sys.exit(run_each(split(sys.argv[1:])))
    run(sys.argv[1:])

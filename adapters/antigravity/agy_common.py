#!/usr/bin/env python3
"""Shared stdlib helpers for the Antigravity adapter (6.1.0+agy.15).

Delegates atomic writes, git folder/worktree/common-dir discovery, JSONL tail
reading, G2 exit-code parsing, and D7 usage number validation to the frozen
base `tools/_common.py` module without duplicating upstream implementations.
"""
import argparse
import array
import collections.abc
import datetime
import hashlib
import importlib.util
import json
import os
import pathlib
import re
import sys
import threading

HERE = pathlib.Path(__file__).resolve().parent


def find_base_tools(here=None):
    """Locate the base DIRECTOR-WORK `tools/` directory containing `_common.py`."""
    base = pathlib.Path(here or HERE).resolve()
    candidates = (
        base.parent.parent / "tools",
        base / "tools",
        base.parent / "tools",
        base,
    )
    for cand in candidates:
        if (cand / "_common.py").is_file():
            return cand
    raise FileNotFoundError(f"cannot locate base tools/_common.py relative to {base.as_posix()}")


def _load_module(path, cache_prefix):
    resolved = pathlib.Path(path).resolve()
    digest = hashlib.sha256(os.path.normcase(resolved.as_posix()).encode("utf-8")).hexdigest()[:10]
    mod_name = f"{cache_prefix}{resolved.stem}_{digest}"
    cached = sys.modules.get(mod_name)
    if cached is not None:
        return cached
    spec = importlib.util.spec_from_file_location(mod_name, resolved)
    if spec is None or spec.loader is None:
        raise ImportError(f"cannot create module spec for {resolved.as_posix()}")
    mod = importlib.util.module_from_spec(spec)
    sys.modules[mod_name] = mod
    spec.loader.exec_module(mod)
    return mod


def load_base_tool(name, here=None, prefix="_dw_base_"):
    """Load and cache a frozen base tool module `<tools_dir>/<name>.py`."""
    tools_dir = find_base_tools(here)
    target = tools_dir / f"{name}.py"
    if not target.is_file():
        raise FileNotFoundError(f"base tool missing: {target.as_posix()}")
    return _load_module(target, prefix)


def command_text(given, powershell=False):
    """6.0.0 KI-487: (a command as one line, what no check can read). A command may come as a list of words (["git","push","--force"]); the base
    joins it (hook_guard.one_line) and names what is neither a text nor such a list (hook_guard.unread). It used to be judged as an empty command."""
    if isinstance(given, str) or not given:
        return given if isinstance(given, str) else "", None
    hg = load_base_tool("hook_guard", here=HERE, prefix="_agy_cmd_")
    what, told = hg.unread(json.dumps({"tool_name": "PowerShell" if powershell else "Bash", "tool_input": {"command": given}}))
    line = told["tool_input"].get("command") if isinstance(told.get("tool_input"), dict) else None
    return (line if isinstance(line, str) else ""), what


def note_moment(event, hook, payload, config=None):
    """KI-560: the host really called this hook at this moment (base tool_use.py; doctor.py says when each moment last came). At most once an
    hour, and nothing for a sample run. A record is never worth a broken hook."""
    try:
        folder = payload.get("cwd") or (payload.get("workspacePaths") or [None])[0]
        if not isinstance(folder, str) or not os.path.isdir(folder):
            return
        runtime = load_base_tool("_runtime", here=HERE)
        runtime.note_tool_use({"hook_event_name": event, "cwd": folder}, hook, config)
    except Exception:  # noqa: BLE001
        pass


def load_sibling(here, name, prefix="_agy_"):
    """Load a sibling module in `here/<name>.py`, falling back to base `tools/<name>.py`."""
    local = pathlib.Path(here).resolve() / f"{name}.py"
    if local.is_file():
        return _load_module(local, prefix)
    return load_base_tool(name, here=here, prefix=prefix)


_BASE_COMMON = load_base_tool("_common", here=HERE)

write_bytes_atomic = _BASE_COMMON.write_bytes_atomic
write_text_atomic = _BASE_COMMON.write_text_atomic
write_json_atomic = _BASE_COMMON.write_json_atomic
git_dir = _BASE_COMMON.git_dir
git_common_dir = _BASE_COMMON.git_common_dir
find_repo = _BASE_COMMON.find_repo
same_repo = _BASE_COMMON.same_repo
exclude_file = _BASE_COMMON.exclude_file
read_tail = _BASE_COMMON.read_tail
tail_lines = _BASE_COMMON.tail_lines
tail_jsonl = _BASE_COMMON.tail_jsonl
EXIT_LINE = _BASE_COMMON.EXIT_LINE
exit_code_from = _BASE_COMMON.exit_code_from
gate_status = _BASE_COMMON.gate_status
usage_number = _BASE_COMMON.usage_number
usage_numbers = _BASE_COMMON.usage_numbers
usage_partial = _BASE_COMMON.usage_partial
partial_line = _BASE_COMMON.partial_line


def pause_flag(director):
    """The pause file of a DIRECTOR folder. Its name has one source, the base pause_ctl.py that writes it (6.0.0, KI-409)."""
    return load_base_tool("pause_ctl", here=HERE).flag_paths(argparse.Namespace(flag=None, director=str(director)))[0]


def answer_in_time(seconds, give):
    """6.0.0 KI-432: a clock that runs GIVE() (the decision, printed) and ends this process after SECONDS; cancel() it when the hook is
    done. The host lets a call through when its hook runs out of time, so a gate has to answer before that. 6.1.0 KI-556: SECONDS since this
    process began (agy_guard.left), as the host counts."""
    def late():
        give()
        sys.stdout.flush()
        os._exit(0)
    try:
        seconds = _load_module(HERE / "agy_guard.py", "_agy_clock_").left(seconds)
    except Exception:  # noqa: BLE001 - no agy_guard.py here: counted from now
        pass
    clock = threading.Timer(seconds, late)
    clock.daemon = True
    clock.start()
    return clock


def hook_raw():
    """What the host sent this hook, as it came: bytes, or a text when a test or another hook calls it in this process."""
    return b"" if sys.stdin is None else getattr(sys.stdin, "buffer", sys.stdin).read()


def hook_text(raw=None):
    """6.0.0: the text of a hook's input, with or without a byte order mark, UTF-8 or UTF-16: the base _runtime.hook_text, for every hook here."""
    return load_base_tool("_runtime", here=HERE).hook_text(hook_raw() if raw is None else raw)


def safe_cid(cid):
    """Sanitize conversationId for use in state filenames."""
    return re.sub(r"[^A-Za-z0-9._-]", "_", cid or "default") or "default"


def queue_alert(state_dir, conv_id, message):
    """Append an alert message to `pending_<conv>.jsonl` under `state_dir`; the bridge's PreInvocation hands it out. No
    conversation id: the `default` file, which the next conversation that asks is given."""
    folder = pathlib.Path(state_dir)
    folder.mkdir(parents=True, exist_ok=True)
    path = folder / f"pending_{safe_cid(conv_id)}.jsonl"
    entry = {"ts": datetime.datetime.now(datetime.timezone.utc).isoformat(timespec="seconds"), "message": message}
    with open(path, "a", encoding="utf-8", newline="\n") as fh:
        fh.write(json.dumps(entry, ensure_ascii=False) + "\n")


def unchecked_new(state_dir, conv_id, rows):
    """6.0.0 (KI-404, KI-411): one line for each (what, error) of ROWS not yet said in this conversation: which check did not
    look, when and why. Not looked is never the same as nothing found. A folder that cannot be written: stderr only, and
    the start of the session says that reminders do not arrive."""
    lines, said = [], {}
    if not rows:
        return lines
    path = pathlib.Path(state_dir or "") / f"unchecked_{safe_cid(conv_id)}.json"
    try:
        said = json.loads(path.read_text(encoding="utf-8")) if state_dir else {}
    except (OSError, ValueError):
        pass
    said = said if isinstance(said, dict) else {}
    now = datetime.datetime.now().astimezone().isoformat(timespec="seconds")
    for what, error in rows:
        kind = type(error).__name__ if isinstance(error, BaseException) else ""
        why = " ".join(f"{kind}: {error}".split() if kind else str(error).split())[:240]
        key = hashlib.sha256(f"{what}|{kind or why}".encode("utf-8")).hexdigest()[:16]
        if key not in said:
            said[key] = now
            lines.append(f"~ WARN NOT_CHECKED {what}（{now}）：{why}。這次沒有查到，不等於沒問題；同一個原因，這個對話只說一次")
    try:
        if not state_dir:
            raise OSError("no --state-dir / --bridge-state")
        if lines:
            path.parent.mkdir(parents=True, exist_ok=True)
            write_text_atomic(path, json.dumps(said))
    except OSError as error:
        for line in lines:
            print(f"{line} ({error})", file=sys.stderr)
        return []
    return lines


def tell_unchecked(state_dir, conv_id, rows):
    """Queue what unchecked_new says for the next model call. Never raises: a reminder never costs a hook its answer."""
    try:
        for line in unchecked_new(state_dir, conv_id, rows):
            queue_alert(state_dir, conv_id, line)
    except Exception as error:  # noqa: BLE001
        print(f"agy hook: NOT_CHECKED could not be kept: {type(error).__name__}: {error}; {rows}", file=sys.stderr)


def _strip_nt_ext(text):
    """Drop Windows \\\\?\\ drive/UNC extended prefix while preserving valid UNC shares."""
    if os.name != "nt" or not isinstance(text, str):
        return text
    s = text.replace("\\", "/")
    if s.startswith("//?/UNC/"):
        return "//" + s[8:]
    if s.startswith("//?/"):
        return s[4:]
    return text


def norm_path_key(path_like):
    """Canonical path comparison key (forward slashes, case-folded only on Windows)."""
    raw = str(path_like or "").strip()
    if not raw:
        return ""
    try:
        resolved = _strip_nt_ext(pathlib.Path(raw).resolve().as_posix())
    except (OSError, RuntimeError, ValueError):
        resolved = _strip_nt_ext(raw).replace("\\", "/")
    return os.path.normcase(resolved) if os.name == "nt" else resolved


def case_norm(text):
    """Case-fold string on Windows while preserving exact case on POSIX filesystems."""
    return text.lower() if os.name == "nt" else text


def find_git_root_and_common(start_path):
    """Return `(root, common_dir, is_linked_worktree)` using frozen `tools/_common.find_repo`."""
    repo = find_repo(start_path)
    if repo is None:
        return None, None, False
    return repo.root, repo.common_dir, bool(repo.linked)


def unwrap_arg_value(val):
    """Unwrap Antigravity PLANNER_RESPONSE JSON-quoted string args (e.g. '\"git status\"' -> 'git status')."""
    if isinstance(val, str):
        s = val.strip()
        if len(s) >= 2 and s.startswith('"') and s.endswith('"'):
            try:
                decoded = json.loads(s)
                if isinstance(decoded, (str, int, float, bool, list, dict)) or decoded is None:
                    return decoded
            except ValueError:
                pass
    return val


def parse_raw_args(tc):
    """Extract tool call args dict supporting Antigravity `args` / `arguments` (dict or JSON string)."""
    if not isinstance(tc, dict):
        return {}
    for key in ("args", "arguments", "tool_input", "input"):
        raw = tc.get(key)
        if isinstance(raw, dict):
            return {k: unwrap_arg_value(v) for k, v in raw.items()}
        if isinstance(raw, str) and raw.strip():
            try:
                parsed = json.loads(raw)
                if isinstance(parsed, dict):
                    return {k: unwrap_arg_value(v) for k, v in parsed.items()}
            except ValueError:
                pass
    return {}


def scan_tail_for_step(path, step_idx, require_generic=False, max_scan_bytes=2 * 1024 * 1024):
    """Scan JSONL backwards in bounded chunks for an entry with exact `step_index == step_idx`."""
    if not path or step_idx is None:
        return None
    tp = pathlib.Path(path)
    if not tp.is_file():
        return None
    try:
        idx_int = int(step_idx)
    except (TypeError, ValueError):
        return None
    idx_bytes_a = f'"step_index":{idx_int}'.encode("ascii")
    idx_bytes_b = f'"step_index": {idx_int}'.encode("ascii")
    try:
        size = tp.stat().st_size
    except OSError:
        return None
    start = max(0, size - max_scan_bytes)
    try:
        with open(tp, "rb") as fh:
            fh.seek(start)
            data = fh.read(size - start)
    except OSError:
        return None
    lines = data.split(b"\n")
    if start > 0 and lines:
        lines = lines[1:]
    for raw_line in reversed(lines):
        if not raw_line.strip():
            continue
        if idx_bytes_a not in raw_line and idx_bytes_b not in raw_line:
            continue
        if require_generic and b'"GENERIC"' not in raw_line:
            continue
        try:
            obj = json.loads(raw_line.decode("utf-8", errors="replace"))
        except ValueError:
            continue
        if not isinstance(obj, dict) or obj.get("step_index") != idx_int:
            continue
        if require_generic and obj.get("type") != "GENERIC":
            continue
        return obj
    return None


STEP_TYPE = re.compile(rb'"type"\s*:\s*"([A-Z_]+)"')


class HostSteps(collections.abc.Sequence):
    """The steps of a host log (one JSON object a line), read one at a time (6.0.0, KI-427: a log is never in memory as a whole). Kept are
    only where each step stands and its type; steps[i], a slice and a loop read the file again. A step the host shortened
    (truncated_fields) comes from transcript_full.jsonl beside it. A line that is no object counts as a step nobody can read: {}."""

    def __init__(self, path, whole=True):
        """WHOLE False: the log as it is, without the longer steps of transcript_full.jsonl."""
        self.path, self.full, self.kinds, self.sources = pathlib.Path(path), None, [], []
        self._at, self._long, short = array.array("Q"), {}, {}
        for at, raw in self._lines(self.path, "primary"):
            if not raw.startswith(b"{"):
                continue
            named = STEP_TYPE.search(raw[:600])
            if whole and b'"truncated_fields"' in raw:
                step = self._step(raw)
                if step.get("truncated_fields") and "step_index" in step:
                    short.setdefault(step["step_index"], []).append(len(self._at))
            self._at.append(at)
            self.kinds.append(sys.intern(named.group(1).decode("ascii")) if named else "")
        full = self.path.with_name("transcript_full.jsonl")
        if short and full.is_file() and full.resolve() != self.path.resolve():
            self.full = full
            for at, raw in self._lines(full, "full_companion"):
                index = self._step(raw).get("step_index") if raw.startswith(b"{") else None
                for spot in short.get(index, ()) if isinstance(index, (int, str)) else ():
                    self._long[spot] = at

    def _lines(self, path, role):
        """(where it starts, the line) of each line that holds something; then what was read goes into sources."""
        digest, at = hashlib.sha256(), 0
        with open(path, "rb") as fh:
            for raw in fh:
                digest.update(raw)
                text = raw.removeprefix(b"\xef\xbb\xbf").strip()
                if text:
                    yield at, text
                at += len(raw)
        self.sources.append({"path": path.resolve(), "name": path.name, "role": role, "sha256": digest.hexdigest(), "bytes": at})

    @staticmethod
    def _step(raw):
        try:
            step = json.loads(raw.removeprefix(b"\xef\xbb\xbf").decode("utf-8", errors="replace"))
        except ValueError:
            return {}
        return step if isinstance(step, dict) else {}

    def _read(self, spots):
        with open(self.path, "rb") as main, open(self.full or self.path, "rb") as full:
            for spot in spots:
                fh, at = (full, self._long[spot]) if spot in self._long else (main, self._at[spot])
                fh.seek(at)
                yield self._step(fh.readline())

    def __len__(self):
        return len(self._at)

    def __iter__(self):
        return self._read(range(len(self)))

    def __getitem__(self, index):
        if isinstance(index, slice):
            return list(self._read(range(len(self))[index]))
        return next(self._read([range(len(self))[index]]))


def split_cmd_tokens(cmd_str):
    """Split a shell command line into unquoted tokens cleanly across quotes."""
    if not cmd_str or not isinstance(cmd_str, str):
        return []
    toks, cur, quote = [], [], None
    for ch in cmd_str:
        if quote:
            if ch == quote:
                quote = None
            else:
                cur.append(ch)
        elif ch in ('"', "'"):
            quote = ch
        elif ch.isspace():
            if cur:
                toks.append("".join(cur))
                cur = []
        else:
            cur.append(ch)
    if cur:
        toks.append("".join(cur))
    return toks


def extract_opt(tokens, flag):
    """Return the first value passed to `--flag VAL` or `--flag=VAL`."""
    for i, t in enumerate(tokens):
        if t == flag and i + 1 < len(tokens):
            return tokens[i + 1]
        if t.startswith(flag + "="):
            return t.split("=", 1)[1]
    return None


def extract_all_opts(tokens, flag):
    """Return all values passed to repeatable `--flag VAL` / `--flag=VAL`."""
    vals = []
    for i, t in enumerate(tokens):
        if t == flag and i + 1 < len(tokens):
            vals.append(tokens[i + 1])
        elif t.startswith(flag + "="):
            vals.append(t.split("=", 1)[1])
    return vals


def lf_sha256(path):
    """Return hex SHA-256 of `path` with CRLF normalized to LF."""
    data = pathlib.Path(path).read_bytes().replace(b"\r\n", b"\n")
    return hashlib.sha256(data).hexdigest()


def main(argv=None):
    argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter).parse_args(argv)
    print("agy_common: shared helpers for adapters/antigravity/ (delegating to tools/_common.py)")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())

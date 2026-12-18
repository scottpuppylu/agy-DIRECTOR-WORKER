#!/usr/bin/env python3
"""migrate_check.py - 5.0.2 (KI-332): what an older project still writes in a form the installed tools read differently.

  python -I -X utf8 tools/migrate_check.py --project <folder>            # reads only: every item and how to change it
  python -I -X utf8 tools/migrate_check.py --project <folder> --write    # backs up, then changes the `auto` items

Read: the project's director folder (the folder of director_work.json, else <project>/DIRECTOR), its rule files and
orders/. One line per item, `~ <KIND> [auto|manual] <file>:<line> <what>` and `  -> <how to change it>`:

  SCOPE_BARE     an entry of an order's SCOPE / FORBIDDEN / REQUIRED_CHANGES with no slash. Before 5.0.2 it meant the top
                 folder only, now any folder, as in gitignore (KI-314). auto: `x.py` becomes `/x.py`, the old meaning;
                 write `**/x.py` yourself where any folder is right. manual: an order that was dispatched (its hash is in
                 DIRECTOR_LOG.md: a change is a new REVISION); protected_tests in director_work.json
  OLD_VERSION    a rule file that still names another version of the rule pack (the lines install.py lists, KI-308).
                 auto: the one version on an undated line becomes the installed one. manual: a line with a date or with
                 several versions (it may be history). At most 20 lines a run: run again after --write
  STATE_MISSING  a line or section the templates have and the file lacks: DIRECTOR_STATE.md (UPDATED, PO_PAGE_URL,
                 PO_PAGE_PINNED, three sections), RESUME_STATE.md (PROGRESS, DOING, NEXT_STEP, COMMS on top, UPDATED).
                 auto: added with the mark `<待填：migrate_check>`; what belongs there is never made up
  TODO_FORMAT    the todo list stop_gate.py reads (runtime.stop_gate.todo_file, todo_heading). auto: no such section:
                 a section headed 待辦 / to-do gets the heading's word, else an empty section is added; a section of
                 plain `- x` lines becomes `- [ ] x` (`- [x] x` for ✅, ~~x~~). manual: a plain line beside `- [ ]`
                 lines (a note or an item?), a second `- [ ]` in one line
  TO_FILL        a mark of an earlier --write nobody filled in yet (manual)
  CONFIG         what setup_check.py says about director_work.json (manual)

--write first copies every file it changes to <director folder>/migrate_backup/<time>/ and compares the copy; a copy that
is not identical stops the run before anything is changed. Line endings and everything else in a file stay. A second
--write finds nothing to change, writes nothing and makes no backup. A file that is not UTF-8 is named and left alone.
Only a report: exit 0 also when items are left; 2 = the project or its config cannot be read, or the backup failed.
Last line: `MIGRATE: OK|LISTED|WRITTEN items=<n> auto=<n> manual=<n> changed_files=<n>`.
"""
import argparse
import difflib
import importlib.util
import json
import pathlib
import re
import sys
import time

HERE = pathlib.Path(__file__).resolve().parent
MARK = "<待填：migrate_check>"
BACKUP = "migrate_backup"
HEADER = ("PROGRESS", "DOING", "NEXT_STEP", "COMMS")
STATE_LINES = ("UPDATED", "PO_PAGE_URL", "PO_PAGE_PINNED")
STATE_SECTIONS = ("專案概況", "各工作線狀態", "下一步")
LISTS = ("SCOPE", "FORBIDDEN", "REQUIRED_CHANGES")
TODO_WORDS = re.compile(r"待辦|待办|to-?do", re.I)
DATE = re.compile(r"\d{4}-\d{2}-\d{2}")
PLAIN = re.compile(r"^[-*] +(?!\[[^\]]?\])(?P<text>\S.*?)\s*$")
DONE = re.compile(r"^(?:✅|✔️?|☑️?|\[?done\]?[:：]?\s)\s*|^~~(?P<struck>.+)~~$", re.I)


def tool(name):
    spec = importlib.util.spec_from_file_location(f"dw_migrate_{name}", HERE / f"{name}.py")
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


class Files:
    """The texts as they will be after the auto items; nothing is written before save()."""

    def __init__(self, root):
        self.root, self.texts, self.was, self.items = root, {}, {}, []

    def read(self, path):
        """The text with LF line ends, None when it is not there or not UTF-8."""
        path = pathlib.Path(path).resolve()
        if path not in self.texts:
            try:
                raw = path.read_bytes() if path.is_file() else None
                text = None if raw is None else raw.decode("utf-8")
            except (OSError, UnicodeDecodeError) as error:
                raw, text = None, None
                print(f"~ NOTE {self.name(path)}: not read ({type(error).__name__}), left alone")
            self.was[path] = raw
            self.texts[path] = None if text is None else text.lstrip("\ufeff").replace("\r\n", "\n")
        return self.texts[path]

    def change(self, path, lines):
        self.texts[pathlib.Path(path).resolve()] = "\n".join(lines)

    def name(self, path):
        path = pathlib.Path(path).resolve()
        return path.relative_to(self.root).as_posix() if self.root in path.parents else path.as_posix()

    def item(self, kind, auto, path, line, what, how):
        where = self.name(path) + (f":{line}" if line else "")
        self.items.append((kind, auto, where, what, how))

    def changed(self):
        """{path: new bytes} of the files whose text differs; an untouched line keeps its own line end."""
        out = {}
        for path, text in self.texts.items():
            raw = self.was[path]
            if text is None or raw is None:
                continue
            old = raw.decode("utf-8")
            before, after = old.lstrip("\ufeff").split("\n"), text.split("\n")
            bare = [line[:-1] if line.endswith("\r") else line for line in before]
            if bare == after:
                continue
            end, lines = "\r" if old.count("\r\n") * 2 > old.count("\n") else "", []
            for kind, i, j, k, m in difflib.SequenceMatcher(None, bare, after, False).get_opcodes():
                lines += before[i:j] if kind == "equal" else [
                    line + (before[i + n][len(bare[i + n]):] if j - i == m - k and i + n < len(before) - 1 else end)
                    for n, line in enumerate(after[k:m])]
                if kind == "equal" and j == len(before) and m < len(after):
                    lines[-1] += end  # was the last one, without a line end
            if lines[-1].endswith("\r"):  # the last one has no line end
                lines[-1] = lines[-1][:-1]
            out[path] = ("\ufeff" * old.startswith("\ufeff") + "\n".join(lines)).encode("utf-8")
        return out


def scope_items(files, director, dispatched, gate):
    """KI-314: list entries with no slash in the orders."""
    for path in sorted((director / "orders").rglob("*.md")):
        text = files.read(path)
        if text is None:
            continue
        sent = {name.upper() for name in gate.order_ids(text, path)} & dispatched
        lines, inside = text.split("\n"), False
        for n, line in enumerate(lines):
            if re.fullmatch(rf"\s*(?:{'|'.join(LISTS)})\s*[:：]\s*", line):
                inside = True
                continue
            entry = re.match(r"(\s*-\s+`?)([^`#\s][^`#]*?)(`?(?:\s+#.*|\s*（[^（）]*）)?\s*)$", line) if inside else None
            inside = inside and bool(re.match(r"\s*-\s+", line))
            if not entry or re.search(r"[/\\<>]", entry[2]) or entry[2] in ("NONE", "無", "*", "**", "."):
                continue
            how = f"write `/{entry[2]}` (the top folder only, what it meant before) or `**/{entry[2]}` (any folder)"
            if sent:
                files.item("SCOPE_BARE", False, path, n + 1, f"{entry[2]} now matches in any folder",
                           f"{how}; the order was dispatched, so change it only with a new REVISION")
            else:
                files.item("SCOPE_BARE", True, path, n + 1, f"{entry[2]} now matches in any folder", how)
                lines[n] = f"{entry[1]}/{entry[2]}{entry[3]}"
        files.change(path, lines)


def version_items(files, director, install):
    """KI-308: rule files that name another version of the pack than the tools'."""
    record = install.read_record(HERE) if (HERE / "INSTALL_MANIFEST.json").is_file() else None
    own = (record or {}).get("version")
    if not own and (HERE.parent / "VERSION").is_file():
        own = (HERE.parent / "VERSION").read_text(encoding="utf-8-sig").strip()
    if not own:
        print("~ NOTE the version of these tools is not known (no INSTALL_MANIFEST.json or VERSION): OLD_VERSION not checked")
        return
    install.VERSION_WORD = re.compile(install.VERSION_WORD.pattern.replace(r"(?<![\w.])", r"(?:(?<![\w.])|(?<=\bv))", 1),
                                      re.I)  # `v4.0.0` too, the way most rule files write it
    for found in install.old_versions(director / "tools", own):
        hit = re.match(r"~ OLD_VERSION (.+):(\d+) says (.+), the tools are ", found)
        if not hit:
            print(found)
            continue
        path, n, says = hit[1], int(hit[2]), hit[3].split(", ")
        text = files.read(path)
        if text is None:
            continue
        lines = text.split("\n")
        auto = len(says) == 1 and not DATE.search(lines[n - 1]) and len(install.VERSION_WORD.findall(lines[n - 1])) == 1
        files.item("OLD_VERSION", auto, path, n, f"says {', '.join(says)}, the tools are {own}", f"write {own}"
                   + ("" if auto else ", unless the line is history (it has a date or several versions)"))
        if auto:
            lines[n - 1] = install.VERSION_WORD.sub(own, lines[n - 1])
            files.change(path, lines)


def state_items(files, director):
    """Lines and sections of templates/DIRECTOR_FILES.md and templates/RESUME_STATE.md that a state file lacks."""
    path = director / "DIRECTOR_STATE.md"
    text = files.read(path)
    if text is not None:
        lines = text.split("\n")
        at = 1 + next((n for n, line in enumerate(lines) if line.startswith("# ")), -1)
        for key in STATE_LINES:
            here = next((n for n, line in enumerate(lines) if re.match(rf"\s*{key}\s*[:：]", line)), None)
            if here is None:
                files.item("STATE_MISSING", True, path, None, f"no `{key}:` line", f"add `{key}: {MARK}` under the title")
                lines.insert(at, f"{key}: {MARK}")
            at = (at if here is None else max(at - 1, here)) + 1
        for head in STATE_SECTIONS:
            if not any(re.match(r"#+\s", line) and head in line for line in lines):
                files.item("STATE_MISSING", True, path, None, f"no `## {head}` section", f"add `## {head}` at the end")
                lines = [*("\n".join(lines).rstrip("\n").split("\n")), "", f"## {head}", MARK, ""]
        files.change(path, lines)
    for path in sorted(p for p in director.rglob("RESUME_STATE.md") if BACKUP not in p.parts):
        text = files.read(path)
        if text is None:
            continue
        lines, at = text.split("\n"), 0  # at: where the next header line belongs
        for n, key in enumerate(HEADER):
            here = next((i for i, line in enumerate(lines) if re.match(rf"{key}\s*:", line)), None)
            if here is None:
                files.item("STATE_MISSING", True, path, None, f"no `{key}:` line on top", f"add `{key}: {MARK}` as line {n + 1}")
                lines.insert(at, f"{key}: {MARK}")
            elif any(line.strip() for line in lines[at:here]) or here < at:
                alone = here > at and not (lines[here + 1:here + 2] and lines[here + 1].strip()
                                           and not re.match(r"#|[A-Z][A-Z_ /]*\s*:", lines[here + 1]))
                files.item("STATE_MISSING", alone, path, here + 1, f"`{key}:` is not line {n + 1}", f"move it to line {n + 1}"
                           + ("" if alone else " with the lines that belong to it"))
                if not alone:
                    continue
                lines.insert(at, lines.pop(here))
            else:
                at = here
            at += 1
        if not any(re.match(r"UPDATED\s*:", line) for line in lines):
            files.item("STATE_MISSING", True, path, None, "no `UPDATED:` line", f"add `UPDATED: {MARK}` under the four lines")
            lines.insert(at, f"UPDATED: {MARK}")
        files.change(path, lines)


def todo_items(files, config, gate):
    """The section stop_gate.py reads at the end of a turn."""
    settings, base = gate.rt.load_runtime(str(config) if config else None)
    todo = settings["stop_gate"]
    if todo.get("todo_json"):
        return
    path, heading = gate.rt.at(base if config else files.root, todo["todo_file"]), todo["todo_heading"]
    text = files.read(path) if path else None
    if text is None:
        return
    lines = text.split("\n")
    heads = [n for n, line in enumerate(lines) if line.startswith("#")]
    if not any(heading.lower() in lines[n].lower() for n in heads):
        near = next((n for n in heads if TODO_WORDS.search(lines[n])), None)
        what = f"no `{heading}` heading: stop_gate.py cannot read the todo list"
        if near is not None:
            files.item("TODO_FORMAT", True, path, near + 1, what, f"write `{heading}` into the heading `{lines[near]}`")
            lines[near] = re.sub(r"^(#+)\s*", lambda m: f"{m[1]} {heading} ", lines[near])
        else:
            files.item("TODO_FORMAT", True, path, None, what, f"add `## {heading}`, one `- [ ] item owner=<order> due=<date>` a line")
            lines = [*("\n".join(lines).rstrip("\n").split("\n")), "", f"## {heading}",
                     f"- [ ] {MARK} 把還沒做完的事逐件寫成一行 `- [ ] <待辦> owner=<工單> due=<日期>`，再刪掉這一行", ""]
    inside, fence, section = False, False, []
    for n, line in enumerate(lines):
        fence ^= line.lstrip().startswith("```")
        if line.startswith("#") and not fence:
            inside = heading.lower() in line.lower()
        elif inside and not fence:
            section.append(n)
    boxes = [n for n in section if gate.CHECKBOX.match(lines[n])]
    for n in section:
        hit = PLAIN.match(lines[n])
        if hit and boxes:
            files.item("TODO_FORMAT", False, path, n + 1, f"a plain line beside `- [ ]` lines is not read: {hit['text'][:60]}",
                       "an item: write `- [ ] ...`; a note: leave it")
        elif hit:
            done = DONE.match(hit["text"])
            said = hit["text"] if not done else done["struck"] or hit["text"][done.end():]
            files.item("TODO_FORMAT", True, path, n + 1, f"not a `- [ ]` line, so not read: {hit['text'][:60]}",
                       f"write `- [{'x' if done else ' '}] {said[:60]}`")
            lines[n] = f"- [{'x' if done else ' '}] {said}"
    for line in gate.inline_boxes("\n".join(lines), heading):
        files.item("TODO_FORMAT", False, path, None, f"a second `- [ ]` in one line is not read: {line[:80]}",
                   "give each item its own line")
    files.change(path, lines)


def config_items(files, config, director):
    if config:
        text = files.read(config)
        for problem in tool("setup_check").check_config(text or "", []):
            files.item("CONFIG", False, config, None, problem.split(": ", 1)[-1], "fix the key (director_work.example.json shows each)")
        try:
            entries = json.loads(text or "").get("protected_tests")
        except (ValueError, AttributeError):
            entries = None
        for entry in entries if isinstance(entries, list) else []:
            if isinstance(entry, str) and "/" not in entry:
                files.item("SCOPE_BARE", False, config, None, f"protected_tests {entry} now matches in any folder",
                           f"write /{entry} (the top folder only) or leave it")
    for path in sorted(files.texts):
        for n, line in enumerate((files.was[path] or b"").decode("utf-8", "replace").splitlines(), 1):
            if MARK in line:
                files.item("TO_FILL", False, path, n, "an earlier --write left this for you", "write what belongs there")


def backup(files, changed, director):
    """Copy every file before it changes; the folder, or None when a copy is not what it should be."""
    folder = director / BACKUP / time.strftime("%Y%m%d-%H%M%S")
    count = 1
    while folder.exists():
        count += 1
        folder = folder.with_name(f"{time.strftime('%Y%m%d-%H%M%S')}-{count}")
    for path in changed:
        inside = files.root in path.parents
        copy = folder / (path.relative_to(files.root) if inside else pathlib.Path("_outside") / path.name)
        copy.parent.mkdir(parents=True, exist_ok=True)
        copy.write_bytes(files.was[path])
        if copy.read_bytes() != path.read_bytes():
            return None
    return folder


def main(argv=None):
    sys.stdout.reconfigure(encoding="utf-8")
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--project", required=True, help="the project's folder")
    ap.add_argument("--config", help="its director_work.json (default: found as setup and doctor find it)")
    ap.add_argument("--write", action="store_true", help="back up, then change the `auto` items")
    a = ap.parse_args(argv)
    root = pathlib.Path(a.project).resolve()
    try:
        if not root.is_dir():
            raise ValueError(f"{a.project}: no such folder")
        config = tool("_runtime").config_for(root, a.config)
        config = pathlib.Path(config).resolve() if config else None
        director = config.parent if config else root / "DIRECTOR" if (root / "DIRECTOR").is_dir() else root
        files, gate, stop = Files(root), tool("gate_check"), tool("stop_gate")
        log = files.read(director / "DIRECTOR_LOG.md") or ""
        dispatched = {hit[1].upper() for hit in map(gate.DISPATCH.fullmatch, log.split("\n")) if hit}
        scope_items(files, director, dispatched, gate)
        version_items(files, director, tool("install"))
        state_items(files, director)
        todo_items(files, config, stop)
        config_items(files, config, director)
    except (OSError, ValueError) as error:
        print(f"FAIL {error}")
        print("MIGRATE: INVALID items=0 auto=0 manual=0 changed_files=0")
        return 2
    print(f"project {root.as_posix()}, director folder {director.as_posix()}" + ("" if config else " (no director_work.json)"))
    for kind, auto, where, what, how in files.items:
        print(f"~ {kind} [{'auto' if auto else 'manual'}] {where} {what}\n  -> {how}")
    auto = sum(1 for item in files.items if item[1])
    changed = files.changed()
    state = "LISTED" if files.items else "OK"
    if a.write and changed:
        folder = backup(files, changed, director)
        if folder is None:
            print("FAIL a backup copy is not identical (was the file being written?); nothing was changed, run again")
            print(f"MIGRATE: INVALID items={len(files.items)} auto={auto} manual={len(files.items) - auto} changed_files=0")
            return 2
        print(f"BACKUP {folder.as_posix()} ({len(changed)} file(s))")
        common = tool("_common")
        for path, data in changed.items():
            common.write_bytes_atomic(path, data)
            print(f"CHANGED {files.name(path)}")
        state = "WRITTEN"
    elif auto:
        print("nothing was written; --write changes the auto items (backup first), the manual ones are yours")
    print(f"MIGRATE: {state} items={len(files.items)} auto={auto} manual={len(files.items) - auto} "
          f"changed_files={len(changed) if state == 'WRITTEN' else 0}")
    return 0


if __name__ == "__main__":
    sys.exit(main())

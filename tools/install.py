"""Install or upgrade the rules' tools/ in a project's DIRECTOR/tools/ (DIRECTOR-WORK 3.0.0, item C7 of the series plan).

  python -I -X utf8 tools/install.py manifest [--rules DIR] [--json]
  python -I -X utf8 tools/install.py install --to DIRECTOR/tools [--rules DIR] [--skip-optional] [--execute]
  python -I -X utf8 tools/install.py check --to DIRECTOR/tools
  python -I -X utf8 tools/install.py rollback --to DIRECTOR/tools [--version 5.1.0] [--rules DIR] [--repo DIR] [--execute]

manifest  the versioned file list: VERSION of the rules checkout and every file under its tools/ with its size and
          SHA-256 (caches left out). tools/base_sync_check.py (in the base since 3.0.0 B6): base_sync_check reads
          the same list (install.manifest), so an install and a sync check do not disagree about what the base holds
          (review 5-1). 3.0.0 B11: a file only one platform uses carries "optional": "<platform>: <what for>" (the
          OPTIONAL table below); the text listing marks it `optional`.
install   a dry run by default: ADD / UPDATE / REMOVE / SAME per file, `~ EDITED` for an installed file changed
          since the last install, `~ LOCAL` for a file the project added (kept). --execute:
            1. takes the lock folder <to>.install.lock (mkdir; a second install prints BUSY and changes nothing);
            2. puts the new folder together in <to>.staging-<time> and checks every copied file against the list;
            3. renames the old folder to <to>.bak-<old version>-<time> (6.0.0: -2 when that name is taken; its
               BACKUP_ORDER.json says which backup is the last one) and checks the backup holds every old file
               unchanged (the old folder is never edited in place);
            4. renames the staging folder to <to> and writes INSTALL_MANIFEST.json there.
          A failure in 3 or 4 puts the old folder back. Nothing to change prints `INSTALL: OK` and makes no backup.
          --skip-optional (3.0.0 B11): leave the optional files out (a platform that does not use them); the record
          lists them under "skipped_optional", and one installed before is removed (REMOVE, the backup keeps it).
          5.0.0 (KI-097, review phase 1 P2-14): a first install (no INSTALL_MANIFEST.json yet) into a folder that
          already holds files the new list does not have prints them as `~ PREEXISTING <path>` (old tools that may be
          stale, or the project's own). 5.0.0 batch 2: no flag is needed. An empty folder, or one that holds only
          files of DW's list, is installed as it is; with other files --execute backs the whole old folder up (step
          3), keeps them in the new folder as the project's own (`~ LOCAL` from then on) and prints the backup folder.
          To choose yourself:
            --adopt        the same as the default: keep them;
            --clean-stale  leave them out of the new folder; the backup folder of step 3 still holds them, so
                           nothing is deleted (copy one back by hand if it was the project's own).
          The install list is tools/ only (KI-097, P2-15): docs/ and templates/ are not installed into a project, and
          base_sync_check compares every file of the base checkout (docs/ and templates/ too), with tools/ read
          from this same list.
          5.1.0 (KI-303): `~ EDITED` also says how the edited file differs from the new version, and --execute
          prints where the backup keeps it and the command that compares the two. tools/local_checks/ is the project's
          own folder (its checks, read by _runtime.local_checks): never in DW's list, kept by every install, also with
          --clean-stale. A project's own rule goes there, not into an installed file the next install replaces.
          6.0.0 (KI-422): an install that was cut off (the PC went down, the program was ended) is known by its lock, whose
          program is not there any more: the next `install --execute` or `rollback --execute` first puts the old folder
          back where it was missing (`~ RECOVERED`), then does its work from the start. At an upgrade it also makes the
          empty tables --final reads when the project has none (KNOWN_ISSUES.md, ANTI_REPEAT_INDEX.md; one that is there,
          or named in project_rules, is not touched), prints what only the user decides in one question (ASK_USER, see
          migrate_check.py), and the command that writes the hooks of the new version (NEXT).
rollback  6.0.0 (KI-422, X-57): back to the version before, from the newest tools.bak-<version>-<time> folder beside --to
          (--version names another one; --rules DIR: a rules checkout of that version, when no backup is left). A dry run by
          default. --execute, in this order: the settings files of the worktrees whose hooks run these tools get the
          command the old version has (safe_hook_guard.py -> hook_guard.py; a hook on a file the old version does not have
          is taken out and named); the lasting yeses are stopped (consent.py: the records stay); the folder is swapped as in
          an install, with the project's own files as they are now; the old setup_project_settings.py writes its own
          entries. Nothing in the project is deleted or changed otherwise: what the old version cannot read is listed.
          The folder of the newer version is kept as a backup too, so `install` or `rollback --version 6.0.0` goes forward.
check     every file INSTALL_MANIFEST.json lists is there with its size and SHA-256 (MISSING / CHANGED); files the
          project added are notes. NOT_INSTALLED (exit 2) without an install record.

--rules defaults to the folder above this file (the rules checkout). Writing hooks into a platform's settings is
not done here: each platform's adapter does that and keeps the user's own hook entries.
Last line INSTALL: DRY_RUN|DONE|OK|BUSY|FAIL, ROLLBACK: DRY_RUN|DONE|OK|BUSY|FAIL or INSTALL_CHECK: PASS|FAIL|NOT_INSTALLED; exit 0 / 1 / 2 (cannot run).
Standard library only.
"""
import argparse
import collections
import datetime
import hashlib
import importlib.util
import json
import os
import pathlib
import re
import shutil
import subprocess
import sys

_spec = importlib.util.spec_from_file_location("dw_common", pathlib.Path(__file__).with_name("_common.py"))
common = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(common)

SCHEMA = "dw-install/1"
RECORD = "INSTALL_MANIFEST.json"
ORDER = "BACKUP_ORDER.json"  # 6.0.0 (KI-422): in a backup folder: its number, the highest is the last one made
SKIP_DIRS = {"__pycache__", ".pytest_cache"}
LOCAL_DIR = "local_checks/"  # 5.1.0 (KI-303): the project's own checks; no install touches them
SKIP_SUFFIXES = (".pyc", ".pyo")
# 3.0.0 B11 (audit CROSS_VARIANT_AUDIT_300 B11, plan W3): tools/ files only one platform uses. They stay in the base
# (byte for byte where a variant carries them); a variant that does not use them may leave them out: install
# --skip-optional, base_sync_check prints OPTIONAL instead of MISSING, selftest skips the groups that need them.
# Not here on purpose: setup_project_settings.py (setup_check.py reads its CONFIG_VERSION / MODES / PROFILES for every
# platform) and guard_rules.json (setup_project_settings.py reads it). 4.0.0 B8g: hook_guard.py is no longer optional:
# since 4.0.0 B7 it is the danger checker every platform shares (pause_ctl hook, the platform-neutral rules).
OPTIONAL = {
    "transcript_audit.py": "claude: rebuilds an action log from Claude Code transcripts (loop_guard --transcript)",
    "context_probe.py": "claude: probes a Claude Code session's fixed context cost",
    "browser_check.py": "claude: headless Chrome checks of templates/choice_page.html (the Claude choice page)",
}


class CannotRun(Exception):
    """exit 2"""


def digest(path):
    h = hashlib.sha256()
    with open(path, "rb") as fh:
        for block in iter(lambda: fh.read(1 << 20), b""):
            h.update(block)
    return h.hexdigest()


def files_of(folder, skip=(RECORD, ORDER)):
    """[{path, bytes, sha256}] for every file under folder (paths with /, sorted); caches and `skip` left out."""
    folder = pathlib.Path(folder)
    out = []
    for dirpath, dirnames, filenames in os.walk(folder):
        dirnames[:] = sorted(d for d in dirnames if d not in SKIP_DIRS)
        for name in sorted(filenames):
            full = pathlib.Path(dirpath) / name
            rel = full.relative_to(folder).as_posix()
            if name.endswith(SKIP_SUFFIXES) or rel in skip:
                continue
            out.append({"path": rel, "bytes": full.stat().st_size, "sha256": digest(full)})
    return sorted(out, key=lambda f: f["path"])


def manifest(rules):
    """The versioned file list of a rules checkout: {schema, version, source, files}."""
    rules = pathlib.Path(rules)
    version_file = rules / "VERSION"
    if not version_file.is_file():
        raise CannotRun(f"no VERSION in {rules}: --rules must be a rules checkout")
    if not (rules / "tools").is_dir():
        raise CannotRun(f"no tools/ folder in {rules}")
    files = [f for f in files_of(rules / "tools") if not f["path"].startswith(LOCAL_DIR)]
    for item in files:  # 3.0.0 B11
        if item["path"] in OPTIONAL:
            item["optional"] = OPTIONAL[item["path"]]
    return {"schema": SCHEMA, "version": version_file.read_text(encoding="utf-8-sig").strip(), "source": "tools",
            "files": files}


def read_record(to):
    path = pathlib.Path(to) / RECORD
    try:
        data = json.loads(path.read_text(encoding="utf-8-sig"))  # 5.0.0 KI-105: BOM ok
    except (OSError, ValueError):
        return None
    return data if isinstance(data, dict) and data.get("schema") == SCHEMA else None


def local_edits(to):
    """5.1.0 (KI-303): the installed files somebody changed since the last install (their hash is not the recorded
    one), sorted; [] without an install record."""
    to = pathlib.Path(to)
    listed = {f["path"]: f.get("sha256") for f in (read_record(to) or {}).get("files", [])}
    return sorted(p for p, sha in listed.items() if (to / p).is_file() and digest(to / p) != sha)


def difference(mine, theirs):
    """One phrase: how many lines only the one or the other file has (line ends do not count)."""
    try:
        a, b = (collections.Counter(pathlib.Path(p).read_text(encoding="utf-8", errors="replace").splitlines())
                for p in (mine, theirs))
    except OSError as error:
        return f"not compared: {error}"
    only_mine, only_theirs = sum((a - b).values()), sum((b - a).values())
    if not only_mine and not only_theirs:
        return "same lines as the new version" if a == b else "same lines, another order"
    return f"against the new version: {only_mine} line(s) only in yours, {only_theirs} only in the new one"


def plan(new, to):
    """(rows, counts, local): what an install of manifest `new` would do to folder `to`."""
    to = pathlib.Path(to)
    have = {f["path"]: f for f in files_of(to)} if to.is_dir() else {}
    old = read_record(to) if to.is_dir() else None
    installed = {f["path"]: f for f in (old or {}).get("files", [])}
    want = {f["path"]: f for f in new["files"]}
    rows, counts = [], {"add": 0, "update": 0, "remove": 0, "same": 0, "local": 0}
    for path in sorted(set(want) | set(installed)):
        if path in want and path not in have:
            rows.append(("ADD   ", path))
            counts["add"] += 1
        elif path in want and have[path]["sha256"] != want[path]["sha256"]:
            rows.append(("UPDATE", path))
            counts["update"] += 1
        elif path in want:
            counts["same"] += 1
        elif path in have:
            rows.append(("REMOVE", path))
            counts["remove"] += 1
    notes = [f"~ EDITED {p} (changed since the last install; the backup keeps it)" for p in sorted(installed)
             if p in have and have[p]["sha256"] != installed[p]["sha256"]]
    local = sorted(p for p in have if p not in want and p not in installed)
    counts["local"] = len(local)
    notes += [f"~ LOCAL {p} (kept)" for p in local]
    return rows, counts, notes, local, old


OWNER = "owner.json"  # 6.0.0 (KI-422): whose lock it is and which folders that run was moving


def take_lock(lock):
    try:
        os.mkdir(lock)
    except FileExistsError:
        return False
    note_lock(lock, pid=os.getpid(), created=neighbour("_runtime").process_created(os.getpid()))
    return True


def lock_note(lock):
    try:
        data = json.loads((pathlib.Path(lock) / OWNER).read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return None
    return data if isinstance(data, dict) else None


def note_lock(lock, **more):
    """Write down what this run is about to move, before it moves it."""
    try:
        if pathlib.Path(lock).is_dir():
            common.write_json_atomic(pathlib.Path(lock) / OWNER, dict(lock_note(lock) or {}, **more))
    except OSError:
        pass  # without the note a run that is cut off is BUSY, as before 6.0.0


def drop_lock(lock):
    cut = [lambda p=p: p.unlink(missing_ok=True) for p in pathlib.Path(lock).glob(".dw-*.tmp")]  # 6.2.0 (KI-683): cut off while it wrote its note, the folder was never empty: BUSY for good
    for step in (lambda: (pathlib.Path(lock) / OWNER).unlink(missing_ok=True), *cut, lambda: os.rmdir(lock)):
        try:
            step()
        except OSError:
            pass


_LOADED = {}


def neighbour(name):
    """A tool beside this one, read once: after a rollback the folder this program came from holds the old version."""
    if name not in _LOADED:
        spec = importlib.util.spec_from_file_location(f"dw_install_{name}", pathlib.Path(__file__).with_name(name + ".py"))
        module = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(module)
        _LOADED[name] = module
    return _LOADED[name]


def cut_off(lock):
    """The note of a run that ended without finishing (its program is gone), or None: no lock, a run that goes on, or a lock
    that does not say whose it is."""
    note = lock_note(lock)
    if not note or neighbour("_runtime").owner_alive(note.get("pid"), note.get("created")):
        return None
    return note


def recover(to, lock):
    """6.0.0 (KI-422): after a run that was cut off, the folder as it was before that run; the lines that say what was done.
    Only the two folders that run wrote down are touched: its unfinished copy is removed, the old folder is put back."""
    note, lines = cut_off(lock), []
    if note is None:
        return lines
    to, staging, backup = pathlib.Path(to), note.get("staging"), note.get("backup")
    if not to.exists() and backup and pathlib.Path(backup).is_dir():
        os.replace(backup, to)
        lines.append(f"~ RECOVERED an earlier run was cut off between its two steps: {backup} is back at {to}")
    elif backup and pathlib.Path(backup).is_dir() and not backup_number(backup):
        number_backup(to, backup)
    if staging and pathlib.Path(staging).is_dir() and pathlib.Path(staging).name.startswith(to.name + ".staging-"):
        shutil.rmtree(staging, ignore_errors=True)
        lines.append(f"~ RECOVERED an earlier run was cut off while it copied: its unfinished copy {staging} is removed")
    drop_lock(lock)
    return lines or ["~ RECOVERED an earlier run was cut off after its last step: nothing to put back"]


def same_tree(folder, expected):
    """True when folder holds every expected file ({path: sha256}) unchanged."""
    folder = pathlib.Path(folder)
    for path, sha in expected.items():
        full = folder / path
        if not full.is_file() or digest(full) != sha:
            return False
    return True


def install(rules, to, execute=False, skip_optional=False, adopt=False, clean_stale=False):
    """(exit, lines). skip_optional (3.0.0 B11): leave the OPTIONAL files out. adopt / clean_stale (5.0.0 KI-097):
    what a first install does with the files already in the folder."""
    new = manifest(rules)
    if skip_optional:
        new["skipped_optional"] = [f["path"] for f in new["files"] if f.get("optional")]
        new["files"] = [f for f in new["files"] if not f.get("optional")]
    to = pathlib.Path(to).resolve()
    rules = pathlib.Path(rules).resolve()
    rows, counts, notes, local, old = plan(new, to)
    first = old is None and bool(local)  # 5.0.0 KI-097: files no install record explains
    if first:
        notes = [n for n in notes if not n.startswith("~ LOCAL ")] + [f"~ PREEXISTING {p}" for p in local]
    edited = local_edits(to)  # 5.1.0 (KI-303)
    replaced = {f["path"] for f in new["files"]}
    for path in edited:
        if path in replaced:
            notes = [f"{n[:-1]}; {difference(to / path, rules / 'tools' / path)})"
                     if n.startswith(f"~ EDITED {path} (") else n for n in notes]
    if edited:
        notes.append(f"~ LOCAL_EDITS {len(edited)} installed file(s) were changed by hand: the new version replaces them; "
                     f"a rule of your own belongs in {LOCAL_DIR}*.py, which every install keeps (tools/README.md)")
    lines = [f"{tag} {path}" for tag, path in rows] + notes
    summary = " ".join(f"{k}={v}" for k, v in counts.items())
    changed = counts["add"] + counts["update"] + counts["remove"]
    if execute and cut_off(to.parent / (to.name + ".install.lock")):  # 6.0.0 (KI-422)
        note = lock_note(to.parent / (to.name + ".install.lock")) or {}
        put_back = recover(to, to.parent / (to.name + ".install.lock"))
        if note.get("target") == new["version"] == (read_record(to) or {}).get("version"):
            put_back += upgrade_lines(to, rules, new["version"], note.get("before"), True)  # the swap was done, the rest not
        code, out = install(rules, to, execute, skip_optional, adopt, clean_stale)
        return code, put_back + out
    if not changed and old is not None and old.get("version") == new["version"]:
        lines += upgrade_lines(to, rules, new["version"], old.get("version"), execute)
        lines += [f"! {line}" for line in neighbour("safe_hook_guard").unhooked(to)]  # 6.2.0 (KI-683)
        return 0, lines + [f"INSTALL: OK nothing to change version={new['version']} files={len(new['files'])}"]
    if first and not execute:
        what = "leaves them out" if clean_stale else "keeps them as the project's own (--clean-stale leaves them out)"
        lines.append(f"~ FIRST_INSTALL {len(local)} file(s) already in {to} that DW's list does not have: --execute "
                     f"backs the whole folder up first and {what}")
    lock = to.parent / (to.name + ".install.lock")
    if not execute and cut_off(lock):
        lines.append("~ INTERRUPTED an earlier run was cut off: --execute puts the old folder in order first, then installs; "
                     "`rollback --execute` goes back to the version before")
    if not execute:
        lines += upgrade_lines(to, rules, new["version"], (old or {}).get("version"), False)
        return 0, lines + [f"INSTALL: DRY_RUN {summary} version={new['version']} (add --execute to install)"]
    if first and adopt and clean_stale:
        return 1, lines + ["INSTALL: FAIL --adopt and --clean-stale both given: give one of them, or neither (keep "
                           "the files); nothing changed"]
    found = len(local) if first else 0
    if first and clean_stale:
        # not carried into the new folder; the backup folder keeps them (5.1.0: the project's own checks stay)
        local = [p for p in local if p.startswith(LOCAL_DIR)]
    to.parent.mkdir(parents=True, exist_ok=True)
    if not take_lock(lock):
        return 1, lines + [f"INSTALL: BUSY {lock} exists: another install is running; run again after it ends "
                           "(remove the folder only when no install is running)"]
    note_lock(lock, before=(old or {}).get("version"), target=new["version"])
    try:
        code, out = _install_locked(new, rules, to, lines, local)
        if code == 0:  # 5.1.0 (KI-303): where each edited file is now, and how to compare it
            kept_in = next((line[len("BACKUP: "):].rsplit(" files=", 1)[0] for line in out if line.startswith("BACKUP: ")), "")
            for path in edited if kept_in else []:
                mine = (pathlib.Path(kept_in) / path).as_posix()
                out.insert(-1, f"~ EDITED_KEPT {path}: {mine}" + (f"; compare: git diff --no-index \"{mine}\" "
                                                                  f"\"{(to / path).as_posix()}\"" if path in replaced else ""))
        if code == 0 and found:  # 5.0.0 batch 2: say where the files that were already there are
            backup = next((line[len("BACKUP: "):].rsplit(" files=", 1)[0] for line in out if line.startswith("BACKUP: ")),
                          "?")
            kept = "left out of the new folder" if clean_stale else "kept as the project's own (~ LOCAL from now on)"
            out.insert(-1, f"~ FIRST_INSTALL {found} file(s) that were already there {kept}; the old folder is backed "
                           f"up whole at {backup}")
        if code == 0:  # 6.0.0 (KI-422)
            out[-1:-1] = upgrade_lines(to, rules, new["version"], (old or {}).get("version"), True) + own_checks(to)
        return code, out
    finally:
        drop_lock(lock)


def standing_in(folder):
    """6.0.0 (KI-349): the current folder when it is `folder` or below it, else None. Windows does not rename a folder
    somebody stands in."""
    try:
        here, top = pathlib.Path.cwd(), pathlib.Path(folder)
        mine, theirs = (os.path.normcase(os.path.realpath(str(p))) for p in (here, top))
    except OSError:
        return None
    return here if mine == theirs or mine.startswith(theirs.rstrip("\\/") + os.sep) else None


def _install_locked(new, rules, to, lines, local):
    """6.0.0 (KI-349): this program steps out of the folder it is about to rename and back in afterwards. A shell that
    stands there itself still stops the rename; only then the message says to leave the folder. Any other program that
    holds a file is reported as Windows words it."""
    inside = standing_in(to) if to.exists() else None
    if inside is None:
        return _swap(new, rules, to, lines, local)
    os.chdir(to.parent)
    try:
        code, out = _swap(new, rules, to, lines, local)
    finally:
        try:
            os.chdir(inside)
        except OSError:
            pass  # the new version has no such subfolder: stay beside the tools
    if code and " FAIL backup: " in out[-1]:
        out[-1] += (f"; the command was started from inside this folder ({inside}): leave it first (cd \"{to.parent}\") and "
                    "run the same command again with full paths (先離開這個資料夾再重跑)")
    return code, out


def _swap(new, rules, to, lines, local, source=None, record=None, word="INSTALL"):
    """source / record / word: a rollback copies from the backup folder and writes that folder's own record back."""
    stamp = datetime.datetime.now().strftime("%Y%m%d-%H%M%S")
    staging = common.free_path(to.parent / f"{to.name}.staging-{stamp}")
    backup = common.free_path(to.parent / f"{to.name}.bak-{(read_record(to) or {}).get('version', 'unknown')}-{stamp}") if to.exists() else None
    note_lock(to.parent / (to.name + ".install.lock"), staging=str(staging), backup=str(backup) if backup else None)
    try:
        for item in new["files"]:
            dest = staging / item["path"]
            dest.parent.mkdir(parents=True, exist_ok=True)
            shutil.copy2((source or rules / "tools") / item["path"], dest)
            if digest(dest) != item["sha256"] or dest.stat().st_size != item["bytes"]:
                raise OSError(f"{item['path']} changed while it was copied")
        for path in local:
            dest = staging / path
            dest.parent.mkdir(parents=True, exist_ok=True)
            shutil.copy2(to / path, dest)
        now = datetime.datetime.now().isoformat(timespec="seconds")
        before = (read_record(to) if to.exists() else None) or {}
        # 6.0.0 (KI-411): when the project first got this major version; what was there before is an old order
        record = record or dict(new, installed=now, since={str(new["version"]).split(".")[0]: now, **(before.get("since") or {})})
        common.write_json_atomic(staging / RECORD, record)
    except OSError as error:
        shutil.rmtree(staging, ignore_errors=True)
        return 1, lines + [f"{word}: FAIL staging: {error}; {to} not changed"]
    if backup is not None:
        before = {f["path"]: f["sha256"] for f in files_of(to, skip=())}
        try:
            os.replace(to, backup)
        except OSError as error:
            shutil.rmtree(staging, ignore_errors=True)
            return 1, lines + [f"{word}: FAIL backup: {error}; {to} not changed"]
    # nothing between the two renames (6.0.0, KI-422): while there is no folder every hook that runs a tool of it stops the call
    try:
        os.replace(staging, to)
    except OSError as error:
        if backup is not None:
            os.replace(backup, to)
        return 1, lines + [f"{word}: FAIL activate: {error}; the old folder is back, staging left at {staging}"]
    if backup is not None:
        if not same_tree(backup, before):
            os.replace(to, staging)
            os.replace(backup, to)
            shutil.rmtree(staging, ignore_errors=True)
            return 1, lines + [f"{word}: FAIL the backup {backup} does not match the old folder; {to} put back"]
        number_backup(to, backup)
        lines.append(f"BACKUP: {backup} files={len(before)} verified")
    return 0, lines + [f"{word}: DONE version={new['version']} files={len(new['files'])} to={to}"]


# ---- 6.0.0 (KI-422): the settings files that run these tools, what an upgrade asks and makes, and the way back ----

SETTINGS = (".claude/settings.local.json", ".claude/settings.json")
OTHER_SETTINGS = (".codex/hooks.json", ".codex/config.toml", ".agents/hooks.json", ".gemini/settings.json")


def worktrees_of(to, repo=None):
    """[top folder] of the worktrees of the repository --to lies in, and of the ones beside its DIRECTOR folder. Read from the
    files of .git, with no git process."""
    rt, found = neighbour("_runtime"), []
    director = pathlib.Path(to).resolve().parent
    places = [pathlib.Path(repo)] if repo else [director]
    try:
        places += [] if repo else sorted(p for p in director.parent.iterdir() if (p / ".git").exists())
    except OSError:
        pass
    for place in places:
        top, shared = rt.git_folders(place)
        if top is None:
            continue
        found.append(top)
        if shared is not None and shared.name == ".git":
            found.append(shared.parent)
        for link in sorted((shared / "worktrees").glob("*/gitdir")) if shared is not None and (shared / "worktrees").is_dir() else []:
            try:
                found.append(pathlib.Path(link.read_text(encoding="utf-8").strip()).parent)
            except OSError:
                continue
    out = {}
    for top in found:
        if top.is_dir():
            out.setdefault(os.path.normcase(os.path.realpath(top)), top)
    return list(out.values())


def platform_files():
    """((files, what its programs run) or None, what is wrong): the field hook_files of a variant (variant_info.py)."""
    try:
        return neighbour("variant_info").hook_files(), ""
    except ValueError as error:
        return None, str(error)


def platform_hooks(trees):
    """What the hook files of a platform version say (None: this pack names none, Claude Code's settings are the ones). They are only read
    here: the platform's own setup writes them, for the version that is in place."""
    named, wrong = platform_files()
    if named is None:
        return [f"~ NOT_CHECKED {wrong}"] if wrong else None
    out = []
    for tree in trees:
        for path, data in neighbour("variant_info").hook_settings(tree, user=False):
            runs = sorted({m for entries in data["hooks"].values() for m in re.findall(r"([\w-]+\.py)", json.dumps(entries))})
            out += [f"~ NOTE {path.as_posix()} connects the guards of this platform ({', '.join(runs)}); it is not changed here: run the hook setup of that "
                    "platform's version that is back"] if runs else []
    if not named[0]:
        return [f"~ NOTE this platform has no hook file ({neighbour('variant_info').no_hook_file()}): none was looked at, and none is to be set up"]
    return out or [f"~ NOTE no hook of this platform is connected ({', '.join(f for f in named[0] if not f.startswith('~/'))}): run its hook setup"]


def settings_of(tree):
    """[(path, its text, its data)] of the settings files of a worktree that can be read."""
    out = []
    for name in SETTINGS:
        path = pathlib.Path(tree) / name
        try:
            text = path.read_bytes().decode("utf-8-sig")
            data = json.loads(text)
        except (OSError, ValueError):
            continue
        if isinstance(data, dict):
            out.append((path, text, data))
    return out


PROJECT_DIR = re.compile(r"\$\{?CLAUDE_PROJECT_DIR\}?|%CLAUDE_PROJECT_DIR%")


def scripts_in(command, to, tree):
    """The files of the tools folder a text names, relative to it (for a hook command: the one it runs). The folder may be written in full, from
    $CLAUDE_PROJECT_DIR, or from the worktree --to is in."""
    top, folder, ways = pathlib.Path(tree).resolve(), pathlib.Path(to).resolve(), re.I if os.name == "nt" else 0
    text = PROJECT_DIR.sub(lambda m: top.as_posix(), str(command)).replace("\\", "/").replace('"/', "/").replace("'/", "/")
    names = [re.escape(folder.as_posix())]
    try:
        names.append(r"(?<![\w./:-])(?:\./)?" + re.escape(folder.relative_to(top).as_posix()))
    except ValueError:
        pass
    return [m[1] for name in names for m in re.finditer(name + r"/([\w./-]+\.py)", text, ways)]


def script_in(command, to, tree):
    """The one it runs; fast_start.py (6.1.0, KI-517) only starts the one after it."""
    found = scripts_in(command, to, tree)
    return next((n for n in found if n != "fast_start.py"), found[0] if found else None)


def hooks_left(to, trees, has):
    """Settings files of other platforms that run a tool the old version does not have: their own setup writes them."""
    out, own = [], [f for f in (platform_files()[0] or ([],))[0] if not f.startswith("~/")]
    for path in (pathlib.Path(t) / name for t in trees for name in dict.fromkeys([*OTHER_SETTINGS, *own])):
        try:
            text = path.read_text(encoding="utf-8-sig")
        except (OSError, UnicodeDecodeError):
            continue
        gone = sorted({n for n in scripts_in(text.replace("\\\\", "/"), to, path.parent.parent) if not has(n)})
        out += [f"~ HOOK_LEFT {path.as_posix()} runs {', '.join(gone)}: the old version has no such file, and this hook stops every call; "
                "run the hook setup of that platform's older version"] if gone else []
    return out


def hooks_on(data, to, tree):
    """[(event, entry, hook, file of the tools folder)] of a settings file."""
    hooks = data.get("hooks") if isinstance(data.get("hooks"), dict) else {}
    return [(event, entry, hook, script_in(hook.get("command", ""), to, tree)) for event, entries in hooks.items() if isinstance(entries, list)
            for entry in entries if isinstance(entry, dict) for hook in entry.get("hooks") or []
            if isinstance(hook, dict) and script_in(hook.get("command", ""), to, tree)]


def wired(to, repo=None):
    """[worktree] whose settings run a tool of --to."""
    return [tree for tree in worktrees_of(to, repo) if any(hooks_on(data, to, tree) for _, _, data in settings_of(tree))]


def project_trees(to, repo=None):
    """The worktrees of the project --to belongs to: of the repository it lies in (or --repo), and any other that runs its
    tools. A repository that only stands beside it is somebody else's."""
    found = worktrees_of(to, repo or pathlib.Path(to).resolve().parent) + wired(to, repo)
    return list({os.path.normcase(os.path.realpath(t)): t for t in found}.values())


def thresholds(to, repo=None):
    """The compaction thresholds in the settings files of the worktrees (migrate_check asks about DW's old one)."""
    setup, out = neighbour("setup_project_settings"), []
    for tree in project_trees(to) + (worktrees_of(to, repo) if repo else []):
        out += [setup.installed_window(data) for _, _, data in settings_of(tree)]
    return [w for w in out if w]


PAPERS = {"known_issues_file": ("KNOWN_ISSUES.md", "| ID | 問題 | 變體層 | 來源 | 嚴重度 | 負責工單 | 狀態 | 證據 | 相關防重犯條目 |\n|---|---|---|---|---|---|---|---|---|\n"),
          "anti_repeat_file": ("ANTI_REPEAT_INDEX.md", "| 編號 | 結論 | 出處(檔:行) | 範圍 | 為什麼 | 試過沒用的 | 靠什麼守住 |\n|---|---|---|---|---|---|---|\n")}


def papers(to, rules):
    """The two tables gate_check.py --final reads, empty, where the project has none: the template without its example rows."""
    director, made, rt = pathlib.Path(to).resolve().parent, [], neighbour("_runtime")
    config = director / "director_work.json"
    for rule, (name, head) in PAPERS.items():
        if (director / name).exists() or rt.project_rule(rule, director, config if config.is_file() else None):
            continue
        template = pathlib.Path(rules) / "templates" / name
        text = template.read_text(encoding="utf-8-sig") if template.is_file() else f"# {name[:-3]}\n\n{head}"
        text = "".join(line for line in text.splitlines(True) if not (line.startswith(("|", "- `<")) and re.search(r"<[^>|]+>", line)))
        try:
            with open(director / name, "x", encoding="utf-8", newline="\n") as fh:
                fh.write(text)
        except OSError as error:
            made.append(f"~ NOTE {name} not made ({type(error).__name__})")
            continue
        made.append(f"~ PAPER_MADE {(director / name).as_posix()}（空的表；gate_check.py --final 會讀。專案放在別處，就在 project_rules 寫 {rule}）")
    return made


def first_papers(director):
    """Before the first order goes out: the empty tables an install could not make because the project's records were not there yet. Later
    a table that is not there was lost or moved, and an empty one in its place would hide that: it stays named as not looked at."""
    director = pathlib.Path(director)
    if not any((director / n).exists() for n in ("director_work.json", "DIRECTOR_LOG.md", "orders")):
        return []
    log = director / "DIRECTOR_LOG.md"
    if any((director / "orders").rglob("*.md")) and log.is_file() and re.search(r"(?m)^(?:[^|`\n]*\|[ \t]*)?DISPATCH[ \t]", log.read_text(encoding="utf-8-sig", errors="replace")):
        return []
    made = neighbour("request_ledger").init(director)
    return papers(director / "tools", pathlib.Path(__file__).resolve().parent.parent) + ([made] if made else [])


def platform_line(to, rules, repo=None):
    """The rest of the upgrade that only the platform can do: its own command (setup_command of its VARIANT.json), whole and ready to run."""
    try:
        own = neighbour("variant_info").own_command("setup_command", pathlib.Path(rules) / "tools")
    except ValueError as error:
        return [f"~ NOT_CHECKED {error}; this platform's own part is still the old one"]
    if not own:
        return []
    home = pathlib.Path(to).resolve().parent
    project = pathlib.Path(repo).resolve() if repo else home.parent if home.name == "DIRECTOR" else home
    return [f'NEXT 再換這個平台自己的部分：python -I -X utf8 "{pathlib.Path(own[0]).as_posix()}" {" ".join([*own[1:], ""])}--repo "{project.as_posix()}" --tools "{pathlib.Path(to).resolve().as_posix()}"']


def back_line(to, rules, before):
    """The line that goes back to BEFORE: the platform's own command for it (rollback_command of its VARIANT.json) takes its own part back too."""
    out, words, top = [], [(pathlib.Path(rules) / "tools" / "install.py").as_posix(), "rollback"], pathlib.Path(to)
    try:
        own = neighbour("variant_info").own_command("rollback_command", pathlib.Path(rules) / "tools")
    except ValueError as error:
        own, out = None, [f"~ NOT_CHECKED {error}; the line below takes back the tools only"]
    if own:
        words, top = [pathlib.Path(own[0]).as_posix(), *own[1:]], top.parent
    return out + [f'~ BACK 要退回 {before}：python -I -X utf8 "{words[0]}" {" ".join([*words[1:], ""])}--to "{top.as_posix()}" --version {before} --execute']


def upgrade_lines(to, rules, version, before, execute, repo=None):
    """What an install of another version leaves to do: the empty tables, the one question for the user, the settings command."""
    try:
        director = pathlib.Path(to).resolve().parent
        if not any((director / n).is_file() for n in ("director_work.json", "DIRECTOR_LOG.md")):
            return []
        lines = papers(to, rules) if execute else []
        migrate, config = neighbour("migrate_check"), director / "director_work.json"
        asks = migrate.open_questions(director, migrate.questions(
            director, config if config.is_file() else None, thresholds(to, repo), bool(before and before != version and no_stop_check(to, repo))))
        known = {row[:2] for row in migrate.read_record(director)}
        new = [q for q in asks if (q["key"], q["now"]) not in known]
        if new and not execute:
            lines.append(f"~ ASK_USER {len(new)} 件事要使用者決定，--execute 之後會列出來一次問完")
        elif new:
            project = director.parent if director.name == "DIRECTOR" else director
            lines += migrate.ask_lines(new, f'python -I -X utf8 "{(pathlib.Path(to).resolve() / "migrate_check.py").as_posix()}" --project "{project.as_posix()}"')
            migrate.note_rows(director, version, [(q["key"], q["now"], migrate.NO_ANSWER, "—") for q in new])
        if execute and before and before != version:
            migrate.note_rows(director, version, [("換版本", before, f"升到 {version}", "—")])
            stopped = neighbour("consent").stopped([director, *project_trees(to, repo)])
            lines += [f"~ CONSENT_STOPPED {len(stopped)} 條長期同意在退回舊版時停用了：{'、'.join(stopped)}。要再用，總監讀過那句原話再登記一次（{neighbour('consent').called()} grant --always）"] if stopped else []
            lines += ["NEXT 換上新版的掛鉤和設定：" + " ".join(setup_command(to, tree, True)) for tree in wired(to, repo)
                      if {n for _, _, d in settings_of(tree) for *_, n in hooks_on(d, to, tree)} != {"stop_gate.py"}]  # it took only that one
            lines += platform_line(to, rules, repo) + back_line(to, rules, before)
        return lines
    except Exception as error:  # noqa: BLE001 - the tools are in place; what was not done is said
        return [f"~ NOT_CHECKED upgrade questions and empty tables: {type(error).__name__}: {error}; run migrate_check.py"]


def own_checks(to):
    """6.0.0 (KI-405): the project's own checks (local_checks/) are tried once with the tools that are now in place. A broken
    one is named; the install is done either way."""
    to = pathlib.Path(to).resolve()
    if not any(p.name[:1] != "_" for p in (to / LOCAL_DIR).glob("*.py")) or not (to / "doctor.py").is_file():
        return []
    config, words = to.parent / "director_work.json", ["--local-checks", "--repo", str(to.parent.parent if to.parent.name == "DIRECTOR" else to.parent)]
    try:
        done = subprocess.run([sys.executable, "-I", "-X", "utf8", str(to / "doctor.py"), *words, *(["--config", str(config)] if config.is_file() else [])],
                              cwd=to.parent, capture_output=True, encoding="utf-8", errors="replace", timeout=120)
    except (OSError, subprocess.SubprocessError) as error:
        return [f"~ NOT_CHECKED local_checks/: {type(error).__name__}; run doctor.py --local-checks"]
    said = [line for line in done.stdout.splitlines() if line.strip()]
    if done.returncode == 0 and said:
        return [f"~ {said[-1]}"]
    return ["~ LOCAL_CHECKS 專案自己的檢查有跑不起來的（安裝已經完成，不受影響；總監修好再跑一次 doctor.py --local-checks）：",
            *[f"  {line[:300]}" for line in said or done.stderr.splitlines()[-3:]]]


def no_stop_check(to, repo=None):
    """6.0.0 (KI-405): [worktree] of a project that runs hooks, when none of its settings files runs stop_gate.py at the end of a turn."""
    if platform_files() != (None, ""):
        return []  # the command that adds it writes Claude Code's settings; a platform's own setup connects its own
    setup, with_hooks = neighbour("setup_project_settings"), []
    for tree in project_trees(to, repo):
        found = [data for _, _, data in settings_of(tree)]
        if any(setup.stop_wired(data) for data in found):
            return []
        with_hooks += [tree] if any(data.get("hooks") for data in found) else []
    return [] if any(setup.stop_wired(data) for _, _, data in settings_of(pathlib.Path.home())) else with_hooks


def stop_command(to, tree, config=None):
    """The command that adds the hook of stop_gate.py to one worktree and nothing else."""
    words = [sys.executable, "-I", "-X", "utf8", (pathlib.Path(to).resolve() / "setup_project_settings.py").as_posix(), "--repo", pathlib.Path(tree).as_posix(),
             *(["--config", pathlib.Path(config).as_posix()] if config else []), "--stop-gate-only", "--apply"]
    return " ".join(f'"{w}"' if re.search(r"[\s\\/:]", w) else w for w in words)


def setup_command(to, tree, quoted=False, window=None):
    """The setup run for one worktree, with the options the project was set up with. It keeps the threshold that is there,
    unless `window` says another one."""
    read, options, skip = neighbour("setup_project_settings").installed_window, [], False
    for word in neighbour("_runtime").read_memory(tree).get("options") or []:
        skip, drop = (window and word == "--window"), skip or (window and str(word).startswith("--window"))
        options += [] if drop else [str(word)]
    try:  # a number in the config is the project's word
        config = json.loads(pathlib.Path(neighbour("_runtime").read_memory(tree)["config"]).read_text(encoding="utf-8-sig"))
    except (OSError, ValueError, KeyError, TypeError):
        config = {}
    if not window and not (isinstance(config, dict) and config.get("window")):
        window = next((w for w in (read(d) for _, _, d in settings_of(tree)) if w), None)
    if window and not any(o.split("=", 1)[0] == "--window" for o in options):
        options += ["--window", str(window)]
    words = [sys.executable, "-I", "-X", "utf8", (pathlib.Path(to).resolve() / "setup_project_settings.py").as_posix(),
             "--repo", pathlib.Path(tree).as_posix(), "--only-this", *options, "--apply"]
    return [f'"{w}"' if re.search(r"[\s\\/:]", w) else w for w in words] if quoted else words


def backup_number(folder):
    """The number of a backup, or 0: made by a version before 6.0.0."""
    try:
        number = json.loads((pathlib.Path(folder) / ORDER).read_text(encoding="utf-8")).get("number")
    except (OSError, ValueError, AttributeError):
        return 0
    return number if isinstance(number, int) else 0


def number_backup(to, folder):
    """Write into a backup that it is the last one made. Clocks and names do not say it: two can be made in one second."""
    try:
        number = 1 + max(backup_number(p) for p in to.parent.glob(to.name + ".bak-*"))
        common.write_json_atomic(pathlib.Path(folder) / ORDER, {
            "schema": "dw-backup/1", "number": number, "at": datetime.datetime.now().astimezone().isoformat(timespec="seconds")})
    except (OSError, ValueError):
        pass  # it counts as one without a number


def backups_of(to):
    """[(version, folder)] of the backups beside --to, newest first: by their number; those without one were made by an older
    version and come after them, by the time their own record says they were installed."""
    out = []
    for folder in to.parent.glob(to.name + ".bak-*"):
        record = read_record(folder) if folder.is_dir() else None
        if record and record.get("version"):
            out.append(((backup_number(folder), str(record.get("installed") or ""), folder.name), str(record["version"]), folder))
    return [(version, folder) for _, version, folder in sorted(out, reverse=True)]


def settings_back(to, tree, has, execute):
    """The hooks of one worktree as the old version can run them. has(name): the old version has that tool file."""
    lines = []
    for path, text, data in settings_of(tree):
        after, swaps, gone = json.loads(json.dumps(data)), [], []
        for event, entry, hook, name in hooks_on(after, to, tree):
            if "fast_start.py" in scripts_in(hook["command"], to, tree) and not has("fast_start.py"):  # the old version starts it directly
                old = hook["command"]
                hook["command"] = re.sub(r"""(?:"[^"]*fast_start\.py"|'[^']*fast_start\.py'|\S*fast_start\.py)\s+""", "", old, count=1)
                swaps.append((old, hook["command"]))
                first, plus, second = hook["command"].partition(" + ")
                if plus:  # two tools in one start: each gets its own hook again, the scan for the tools it looks at
                    hook["command"] = first
                    after["hooks"][event].append({"matcher": neighbour("setup_project_settings").INJECT_MATCHER, "hooks": [
                        dict(hook, command=first[:re.search(r"""(?:"[^"]*|'[^']*|\S*)audit_log\.py""", first).start()] + second)]})
            if has(name):
                continue
            if name == "safe_hook_guard.py":
                old = hook["command"]
                hook["command"] = old.replace("safe_hook_guard.py", "hook_guard.py")
                swaps.append((old, hook["command"]))
            else:
                entry["hooks"] = [h for h in entry["hooks"] if h is not hook]
                gone.append(f"{event} {name}")
        for event, entries in (after.get("hooks") or {}).items() if gone else ():
            after["hooks"][event] = [e for e in entries if not (isinstance(e, dict) and e.get("hooks") == [])]
        if after == data:
            continue
        new = text
        for old, now in swaps:
            for ascii_only in (False, True):
                new = new.replace(json.dumps(old, ensure_ascii=ascii_only), json.dumps(now, ensure_ascii=ascii_only))
        try:
            same = json.loads(new) == after
        except ValueError:
            same = False
        new = new if same else json.dumps(after, ensure_ascii=False, indent=2) + "\n"
        lines += [f"SETTINGS {path.as_posix()} {what}" for what in dict.fromkeys("safe_hook_guard.py -> hook_guard.py" if "safe_hook_guard.py" in old
                                                                                 else "fast_start.py taken out" for old, _ in swaps)]
        lines += [f"~ HOOK_OUT {path.as_posix()} {what}: the old version has no such file, so this hook would stop every call" for what in gone]
        if execute:
            stamp = datetime.datetime.now().strftime("%Y%m%d-%H%M%S")
            keep = ((neighbour("_runtime").git_folders(tree)[1] or path.parent) / "director-settings-backup"
                    / f"{pathlib.Path(tree).name}-{path.name}.before-rollback-{stamp}")
            keep.parent.mkdir(parents=True, exist_ok=True)
            keep = common.free_path(keep)
            shutil.copy2(path, keep)
            common.write_bytes_atomic(path, new.encode("utf-8"))
            lines.append(f"  the file from before: {keep.as_posix()}")
    return lines


def cannot_read(to, old, director):
    """What the old version finds in the project and cannot read. Nothing of it is changed."""
    out, has = [], (lambda name: (old / name).is_file())
    if (director / "REQUESTS.md").is_file() and not has("request_ledger.py"):
        out.append("REQUESTS.md（使用者的要求清單）：舊版不讀，內容都在")
    if (director / "UPGRADES.md").is_file():
        out.append("UPGRADES.md（升級紀錄）：舊版不讀，內容都在")
    config = director / "director_work.json"
    if config.is_file():
        try:
            done = subprocess.run([sys.executable, "-I", "-X", "utf8", "-c", "import importlib.util,json,sys\nspec=importlib.util.spec_from_file_location('old',sys.argv[1])\n"
                                   "m=importlib.util.module_from_spec(spec);spec.loader.exec_module(m)\nnotes=[]\n"
                                   "print(json.dumps(m.check_config(open(sys.argv[2],encoding='utf-8-sig').read(),notes)+notes))",
                                   str(old / "setup_check.py"), str(config)], capture_output=True, encoding="utf-8", timeout=60)
            out += [f"{said}（留著沒有影響）" if "keys no tool reads" in said else said for said in json.loads(done.stdout)]
        except (OSError, ValueError, subprocess.SubprocessError) as error:
            out.append(f"~ NOT_CHECKED director_work.json 有沒有舊版不認得的設定（{type(error).__name__}）")
    major = str((read_record(old) or {}).get("version", "0")).split(".")[0]
    newer = []
    for path in sorted((director / "orders").rglob("*.md")) if (director / "orders").is_dir() else []:
        hit = re.search(r"(?m)^\W*DW_RULES\W*[=:：]\W*(\d+)\.", path.read_text(encoding="utf-8", errors="replace"))
        if hit and int(hit[1]) > int(re.sub(r"\D", "", major) or 0):
            newer.append(path.name)
    if newer:
        out.append(f"{len(newer)} 張用新版格式寫的工單（{'、'.join(newer[:8])}{'…' if len(newer) > 8 else ''}）：舊版照舊格式檢查，多出來的欄位不讀")
    return [f"~ NOT_READ {line}" for line in out]


def numbers(version):
    return tuple(int(n) for n in re.findall(r"\d+", str(version))[:3])


def _rollback_swap(to, source, record, lines, rules):
    """The folder of the old version in the place of the one that is there, with the project's own files as they are now."""
    now = read_record(to) or {}
    theirs = {f["path"] for f in record.get("files", [])}
    ours = theirs | {f["path"] for f in now.get("files", [])}
    # a tool somebody had changed by hand comes back as it was: the hash is that of the file, the record stays the old one
    files = [f for f in files_of(source) if f["path"] in theirs]
    local = [f["path"] for f in files_of(to) if f["path"] not in ours] if to.exists() else []
    stamp = datetime.datetime.now().isoformat(timespec="seconds")
    kept = dict(record, installed=stamp, since=record.get("since") or {str(record["version"]).split(".")[0]: stamp}) if rules else record
    inside = standing_in(to) if to.exists() else None
    if inside:
        os.chdir(to.parent)
    return _swap({"version": record["version"], "files": files}, None, to, lines, local, source=source, record=kept, word="ROLLBACK")


def platform_first(to, version=None):
    """The lines that send a rollback to the platform's own command (it takes its part back too), or None: this edition has none, or a
    project of another edition is none of its business. Going on with the tools alone leaves a project whose every command is stopped."""
    here = pathlib.Path(__file__).resolve().parent.parent
    try:
        own = neighbour("variant_info").own_command("rollback_command", here / "tools")
    except ValueError:
        return None  # back_line says so
    now, found = (read_record(to) or {}).get("version"), backups_of(pathlib.Path(to).resolve())
    want = version or next((v for v, _ in found if not now or numbers(v) < numbers(now)), None)
    if not own or not want:
        return None
    want = next((v for v, _ in found if numbers(v) == numbers(want)), want)
    return [f"ROLLBACK: FAIL 沒有動到任何檔。只退共用工具會把專案留在一半；退回 {want} 跑下面這一行（平台的部分也會一起退）：", *back_line(to, here, want)]


def rollback(to, version=None, rules=None, repo=None, execute=False):
    """(exit, lines). One command back to the version before (KI-422, X-57)."""
    to = pathlib.Path(to).resolve()
    lock, director, lines = to.parent / (to.name + ".install.lock"), to.parent, []
    note = cut_off(lock) or {}
    if note and execute:
        lines += recover(to, lock)
    elif note:
        lines.append("~ INTERRUPTED an earlier run was cut off: --execute puts the folder in order first")
    now, found = (read_record(to) or {}).get("version"), backups_of(to)
    if not version and not rules:  # a rollback that was cut off goes on to the version it was going to
        version = note.get("rollback") or next((v for v, _ in found if not now or numbers(v) < numbers(now)), None)
    if rules:
        record = manifest(rules)
        if version and record["version"] != version:
            raise CannotRun(f"--rules {rules} is {record['version']}, not {version}")
        version, source = record["version"], pathlib.Path(rules).resolve() / "tools"
    else:
        source = next((folder for v, folder in found if v == version), None)
        record = read_record(source) if source else None
    back_already = bool(version) and now == version
    if back_already:  # only what comes after the swap is left
        source, record = to, read_record(to)
    if source is None:
        near = next((v for v, _ in found if version and numbers(v) == numbers(version)), None)
        if near:  # a platform's version carries its mark: 5.1.0+cld.6
            return 2, lines + [f"ROLLBACK: FAIL 沒有動到任何檔。這個專案的 {version} 是 {near}，跑下面這一行（平台的部分也會一起退）：",
                               *back_line(to, pathlib.Path(__file__).resolve().parent.parent, near)]
        have = "、".join(dict.fromkeys(v for v, _ in found)) or "none"
        return 2, lines + [f"ROLLBACK: FAIL {now or 'no version'} is what is there now, and there is no backup of {version or 'an older version'} beside {to} (there: {have}); "
                           "give a rules checkout of it with --rules DIR"]
    for name in ("_runtime", "migrate_check", "consent", "setup_project_settings", "variant_info"):
        neighbour(name)  # before the folder they are in is another version's
    has = lambda name: (source / name).is_file() and (name != "handoff.py" or b"takeover" in (source / name).read_bytes())  # noqa: E731 - 5.1.0's has no hook
    trees, places = wired(to, repo), [director, *project_trees(to, repo)]
    lines.append(f"~ ROLLBACK {now or '?'} -> {version}, from {source.as_posix()}")
    own = platform_hooks(places[1:])
    lines += own or []
    if not trees and own is None:
        lines.append("~ NOTE no settings file beside this DIRECTOR runs these tools; if a repository elsewhere does, name it with --repo")
    lines += cannot_read(to, source, director) + hooks_left(to, places[1:], has)
    consent, stops = neighbour("consent"), not has("consent.py")
    if not execute:
        for tree in trees:
            lines += settings_back(to, tree, has, False)
        lasting = consent.stop_lasting(places, version, write=False) if stops else []
        lines += [f"~ WOULD_STOP {len(lasting)} 條長期同意：{'、'.join(lasting)}"] if lasting else []
        return 0, lines + [*back_line(to, pathlib.Path(__file__).resolve().parent.parent, version),
                           f"ROLLBACK: DRY_RUN version={version} (the BACK line goes back; nothing in the project is deleted)"]
    mine = take_lock(lock)
    if not mine:
        return 1, lines + [f"ROLLBACK: BUSY {lock} exists: another install is running; run again after it ends"]
    note_lock(lock, before=now, rollback=version)
    try:
        # hooks both versions can run, the lasting yeses, the folder: cut off after any of them, the hooks still answer
        for tree in trees:
            lines += settings_back(to, tree, has, True)
        lasting = consent.stop_lasting(places, version) if stops else []
        if lasting:
            lines.append(f"~ STOPPED {len(lasting)} 條長期同意停用（紀錄都在），之後照舊版的規則：{'、'.join(lasting)}")
        done = f"ROLLBACK: DONE version={version} to={to} (the files were back already)"
        if not back_already:
            code, lines = _rollback_swap(to, source, record, lines, bool(rules))
            if code:
                return code, lines
            done = lines.pop()
        problems = 0
        for tree in trees:
            problems += _old_settings(to, tree, lines)
        code, checked = check(to)
        lines += [f"~ {line}" for line in checked if not line.startswith("~ LOCAL")]
        was = note.get("before") if back_already and note.get("rollback") else now
        if was and was != version:
            neighbour("migrate_check").note_rows(director, version, [("換版本", was, f"退回 {version}", "—")], common.write_bytes_atomic)
        lines += old_versions(to, version, was)
        lines.append(f"~ NOTE 規則包的資料夾（文件）也換回 v{version}；{was or '新版'} 的工具留在 {to.name}.bak-{was or '…'}-…，專案的檔案和紀錄都沒有刪")
        if problems:
            return 1, lines + [f"ROLLBACK: FAIL {problems} settings file(s) not checked by version {version} (see above); the tools are back; run the same command again"]
        return 0, lines + [done]
    finally:
        drop_lock(lock)


def _old_settings(to, tree, lines):
    """The setup tool of the version that is back writes and tests its own entries; 0, or 1 when it did not end in OK."""
    if not neighbour("_runtime").read_memory(tree):
        lines.append(f"~ NOTE {pathlib.Path(tree).as_posix()}: not set up with a remembered config, so only the hooks above were changed")
        return 0
    try:
        done = subprocess.run(setup_command(to, tree), cwd=tree, capture_output=True, encoding="utf-8", errors="replace", timeout=300)
    except (OSError, subprocess.SubprocessError) as error:
        lines.append(f"SETTINGS_FAIL {pathlib.Path(tree).as_posix()}: {type(error).__name__}")
        return 1
    said = [line for line in (done.stdout + done.stderr).splitlines() if line.strip()]
    if done.returncode == 0:
        lines.append(f"SETTINGS {pathlib.Path(tree).as_posix()}: written and tested by the old version ({said[-1] if said else ''})")
        return 0
    lines += [f"SETTINGS_FAIL {pathlib.Path(tree).as_posix()}:", *[f"  {line}" for line in said[-6:]]]
    return 1


def check(to):
    """(exit, lines)."""
    to = pathlib.Path(to)
    record = read_record(to)
    if record is None:
        return 2, [f"INSTALL_CHECK: NOT_INSTALLED no {RECORD} in {to}"]
    lines, bad = [], 0
    listed = {f["path"]: f for f in record.get("files", [])}
    for path, item in sorted(listed.items()):
        full = to / path
        if not full.is_file():
            lines.append(f"MISSING {path}")
            bad += 1
        elif full.stat().st_size != item.get("bytes") or digest(full) != item.get("sha256"):
            lines.append(f"CHANGED {path}")
            bad += 1
    lines += [f"~ LOCAL {f['path']}" for f in files_of(to) if f["path"] not in listed]
    word = "FAIL" if bad else "PASS"
    return (1 if bad else 0), lines + [f"INSTALL_CHECK: {word} files={len(listed)} version={record.get('version')}"
                                       + (f" problems={bad}" if bad else "")]


def used_yet(to):
    """5.1.0 (KI-319): files in place are not tools in use: what tool_use.py prints about the project of --to."""
    try:
        import importlib.util
        def load(name):
            spec = importlib.util.spec_from_file_location(f"dw_install_{name}", pathlib.Path(__file__).with_name(name + ".py"))
            module = importlib.util.module_from_spec(spec)
            spec.loader.exec_module(module)
            return module
        director = pathlib.Path(to).resolve().parent
        config = director / "director_work.json"
        if not config.is_file():
            config = load("_runtime").project_config(director)[0]
        return load("tool_use").after_install(config.parent if config else director, config, to)
    except Exception as error:  # noqa: BLE001 - the install is done; this is only a note
        return [f"~ NOTE tool use not checked ({type(error).__name__})"]


RULE_DOCS = ("DIRECTOR_OPERATING_RULES.md", "INDEX.md", "DIRECTOR_STATE.md", "CLAUDE.md", "CLAUDE.local.md", "AGENTS.md",
             "AGENTS.override.md", "GEMINI.md")
VERSION_WORD = re.compile(r"(?<![\w.])[vV]?\d+\.\d+\.\d+(?:[+-][a-z]+\.\d+)?(?![\w.]*\d)")  # 6.0.0 (KI-346): v4.0.0 too
# 6.1.0 (KI-515): the pack's own name, never words that may mean it: a field that holds the version, or a line that is only the name and the version, says so for certain; the name in a sentence,
# with the number right behind it, is only a hint
PACK_FIELD = re.compile(r"(?:\b(?:DW_RULES|DW_VERSION|VERSION)[`*]*\s*[:：=]|[:：=]\s*[`*]*DIRECTOR-WORK|^[\s#>`*-]*DIRECTOR-WORK(?=[\s`*]+[\w.+-]+[\s`*]*$))[\s`*]*(" + VERSION_WORD.pattern + ")")
PACK_NAMED = re.compile(r"\bDIRECTOR-WORK[\s`*]+(" + VERSION_WORD.pattern + ")")
NOT_SURE = "（照字找到的，不一定是規則包的版本：讀一次再決定）"


def request_lines(to, make=False):
    """6.0.0 (KI-347): the table of the user's requests is made at an install (never one that is there), and a 5.1.0
    interim copy left in local_checks/ is named."""
    try:
        import importlib.util
        spec = importlib.util.spec_from_file_location("dw_install_request_ledger", pathlib.Path(__file__).with_name("request_ledger.py"))
        module = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(module)
        director = pathlib.Path(to).resolve().parent
        project = any((director / n).is_file() for n in ("director_work.json", "DIRECTOR_LOG.md"))
        said = [module.init(director) if make and project else None, module.old_copy(to)]
        if project and not isinstance(module.settings(director)[0].get("switch_patterns"), (list, dict)):  # KI-374
            said.append("~ NOTE SWITCHES 總監看一次這個專案的功能開關寫在哪裡（設定檔、程式碼、啟動參數），程式碼裡的填進 director_work.json 的 "
                        "requests.switch_patterns，真的沒有就填 []；不用問使用者")
        return [x for x in said if x]
    except Exception as error:  # noqa: BLE001 - the install is done; this is only a note
        return [f"~ NOTE REQUESTS.md not made ({type(error).__name__})"]


def plain_version(text):
    """6.0.0 (KI-346): a version as DW writes it: `v4.0.0` and `V4.0.0` are 4.0.0."""
    return re.sub(r"^[vV](?=\d)", "", (text or "").strip())


def old_versions(to, version, before=None):
    """5.1.0 (KI-308): lines of the project's rule files that still name another version of the rule pack than `version`:
    ["~ OLD_VERSION <file>:<line> <what it names>"]. Read: RULE_DOCS beside --to and one folder up. A line counts when one of its
    fields holds another version (PACK_FIELD), when it writes DIRECTOR-WORK with another number behind it, or when it names the very
    version installed before. Facts only: the project's files are the project's to edit. Only a field says so for certain (6.0.0,
    KI-404); the others end in NOT_SURE and no tool changes them."""
    folder, found = pathlib.Path(to).resolve().parent, []
    version, before = plain_version(version), plain_version(before)
    for path in [base / name for base in (folder, folder.parent) for name in RULE_DOCS]:
        try:
            text = path.read_text(encoding="utf-8-sig", errors="replace") if path.is_file() else ""
        except OSError:
            continue
        for n, line in enumerate(text.splitlines(), 1):
            named, sure, near = ([plain_version(v) for v in p.findall(line)] for p in (VERSION_WORD, PACK_FIELD, PACK_NAMED))
            named = near or [v for v in named if v == before] if version not in named else []
            if (sure or named) and version not in sure:
                found.append(f"~ OLD_VERSION {path.as_posix()}:{n} says {', '.join(dict.fromkeys(sure or named))}, the tools are {version}{'' if sure else NOT_SURE}")
    return found[:20] + ([f"~ OLD_VERSION {len(found) - 20} more line(s)"] if len(found) > 20 else [])


def main(argv=None):
    sys.stdout.reconfigure(encoding="utf-8")
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    sub = ap.add_subparsers(dest="cmd", required=True)
    default_rules = pathlib.Path(__file__).resolve().parent.parent
    m = sub.add_parser("manifest", help="the versioned file list of the rules' tools/")
    m.add_argument("--rules", default=default_rules)
    m.add_argument("--json", action="store_true")
    i = sub.add_parser("install", help="dry run; --execute installs or upgrades")
    i.add_argument("--rules", default=default_rules)
    i.add_argument("--to", required=True, help="the project's DIRECTOR/tools folder")
    i.add_argument("--execute", action="store_true")
    i.add_argument("--skip-optional", action="store_true",
                   help="3.0.0 B11: leave out the files only one platform uses (manifest marks them optional)")
    i.add_argument("--adopt", action="store_true",
                   help="5.0.0: a first install keeps the files already in --to (the default since batch 2)")
    i.add_argument("--clean-stale", action="store_true",
                   help="5.0.0: a first install leaves the files already in --to out (the backup keeps them)")
    b = sub.add_parser("rollback", help="6.0.0: back to the version before; dry run, --execute does it")
    b.add_argument("--to", required=True, help="the project's DIRECTOR/tools folder")
    b.add_argument("--version", help="the version to go back to (default: the newest backup of an older one)")
    b.add_argument("--rules", help="a rules checkout of that version, when no backup is left")
    b.add_argument("--repo", help="a repository whose hooks run these tools and which does not lie beside --to")
    b.add_argument("--execute", action="store_true")
    b.add_argument("--platform-done", action="store_true", help=argparse.SUPPRESS)  # the platform's own command calls this for the tools
    c = sub.add_parser("check", help="the installed files match the install record")
    c.add_argument("--to", required=True)
    a = ap.parse_args(argv)
    try:
        before = (read_record(pathlib.Path(a.to)) or {}).get("version") if a.cmd == "install" else None
        if a.cmd == "manifest":
            data = manifest(a.rules)
            if a.json:
                print(json.dumps(data, ensure_ascii=False, indent=1))
            else:
                for f in data["files"]:
                    print(f"{f['sha256'][:16]} {f['bytes']:>8} {f['path']}" + ("  optional" if f.get("optional") else ""))
                optional = sum(1 for f in data["files"] if f.get("optional"))
                print(f"MANIFEST: version={data['version']} files={len(data['files'])} optional={optional}")
            return 0
        if a.cmd == "rollback":
            send = platform_first(a.to, a.version) if a.execute and not a.platform_done else None
            if send:
                print("\n".join(send))
                return 2
            code, lines = rollback(a.to, a.version, a.rules, a.repo, a.execute)
            print("\n".join(lines))
            return code
        code, lines = install(a.rules, a.to, a.execute, a.skip_optional, a.adopt, a.clean_stale) if a.cmd == "install" else check(a.to)
    except CannotRun as error:
        print(f"{'ROLLBACK' if a.cmd == 'rollback' else 'INSTALL'}: FAIL {error}")
        return 2
    if code == 0 and lines and lines[-1].startswith(("INSTALL: DONE", "INSTALL: OK", "INSTALL_CHECK: PASS")):  # 5.1.0 (KI-319)
        lines[-1:-1] = used_yet(a.to)
    named = re.search(r" version=(\S+)", lines[-1]) if code == 0 and lines else None
    if named:  # 5.1.0 (KI-308)
        lines[-1:-1] = old_versions(a.to, named.group(1), before)
    if code == 0 and lines and lines[-1].startswith(("INSTALL: DONE", "INSTALL: OK", "INSTALL_CHECK: PASS")):  # 6.0.0 (KI-347)
        lines[-1:-1] = request_lines(a.to, a.cmd == "install" and a.execute)
    print("\n".join(lines))
    return code


if __name__ == "__main__":
    sys.exit(main())

"""Install or upgrade the rules' tools/ in a project's DIRECTOR/tools/ (DIRECTOR-WORK 3.0.0, item C7 of the series plan).

  python -I -X utf8 tools/install.py manifest [--rules DIR] [--json]
  python -I -X utf8 tools/install.py install --to DIRECTOR/tools [--rules DIR] [--skip-optional] [--execute]
  python -I -X utf8 tools/install.py check --to DIRECTOR/tools

manifest  the versioned file list: VERSION of the rules checkout and every file under its tools/ with its size and
          SHA-256 (caches left out). tools/base_sync_check.py (in the base since 3.0.0 B6): base_sync_check reads
          the same list (install.manifest), so an install and a sync check do not disagree about what the base holds
          (review 5-1). 3.0.0 B11: a file only one platform uses carries "optional": "<platform>: <what for>" (the
          OPTIONAL table below); the text listing marks it `optional`.
install   a dry run by default: ADD / UPDATE / REMOVE / SAME per file, `~ EDITED` for an installed file changed
          since the last install, `~ LOCAL` for a file the project added (kept). --execute:
            1. takes the lock folder <to>.install.lock (mkdir; a second install prints BUSY and changes nothing);
            2. puts the new folder together in <to>.staging-<time> and checks every copied file against the list;
            3. renames the old folder to <to>.bak-<old version>-<time> and checks the backup holds every old file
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
check     every file INSTALL_MANIFEST.json lists is there with its size and SHA-256 (MISSING / CHANGED); files the
          project added are notes. NOT_INSTALLED (exit 2) without an install record.

--rules defaults to the folder above this file (the rules checkout). Writing hooks into a platform's settings is
not done here: each platform's adapter does that and keeps the user's own hook entries.
Last line INSTALL: DRY_RUN|DONE|OK|BUSY|FAIL or INSTALL_CHECK: PASS|FAIL|NOT_INSTALLED; exit 0 / 1 / 2 (cannot run).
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
import sys

_spec = importlib.util.spec_from_file_location("dw_common", pathlib.Path(__file__).with_name("_common.py"))
common = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(common)

SCHEMA = "dw-install/1"
RECORD = "INSTALL_MANIFEST.json"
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


def files_of(folder, skip=(RECORD,)):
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


def take_lock(lock):
    try:
        os.mkdir(lock)
        return True
    except FileExistsError:
        return False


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
    if not changed and old is not None and old.get("version") == new["version"]:
        return 0, lines + [f"INSTALL: OK nothing to change version={new['version']} files={len(new['files'])}"]
    if first and not execute:
        what = "leaves them out" if clean_stale else "keeps them as the project's own (--clean-stale leaves them out)"
        lines.append(f"~ FIRST_INSTALL {len(local)} file(s) already in {to} that DW's list does not have: --execute "
                     f"backs the whole folder up first and {what}")
    if not execute:
        return 0, lines + [f"INSTALL: DRY_RUN {summary} version={new['version']} (add --execute to install)"]
    if first and adopt and clean_stale:
        return 1, lines + ["INSTALL: FAIL --adopt and --clean-stale both given: give one of them, or neither (keep "
                           "the files); nothing changed"]
    found = len(local) if first else 0
    if first and clean_stale:
        # not carried into the new folder; the backup folder keeps them (5.1.0: the project's own checks stay)
        local = [p for p in local if p.startswith(LOCAL_DIR)]
    lock = to.parent / (to.name + ".install.lock")
    to.parent.mkdir(parents=True, exist_ok=True)
    if not take_lock(lock):
        return 1, lines + [f"INSTALL: BUSY {lock} exists: another install is running; run again after it ends "
                           "(remove the folder only when no install is running)"]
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
        return code, out
    finally:
        try:
            os.rmdir(lock)
        except OSError:
            pass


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


def _swap(new, rules, to, lines, local):
    stamp = datetime.datetime.now().strftime("%Y%m%d-%H%M%S")
    staging = to.parent / f"{to.name}.staging-{stamp}"
    try:
        for item in new["files"]:
            dest = staging / item["path"]
            dest.parent.mkdir(parents=True, exist_ok=True)
            shutil.copy2(rules / "tools" / item["path"], dest)
            if digest(dest) != item["sha256"] or dest.stat().st_size != item["bytes"]:
                raise OSError(f"{item['path']} changed while it was copied")
        for path in local:
            dest = staging / path
            dest.parent.mkdir(parents=True, exist_ok=True)
            shutil.copy2(to / path, dest)
        record = dict(new, installed=datetime.datetime.now().isoformat(timespec="seconds"))
        common.write_json_atomic(staging / RECORD, record)
    except OSError as error:
        shutil.rmtree(staging, ignore_errors=True)
        return 1, lines + [f"INSTALL: FAIL staging: {error}; {to} not changed"]
    backup = None
    if to.exists():
        old = read_record(to)
        before = {f["path"]: f["sha256"] for f in files_of(to, skip=())}
        backup = to.parent / f"{to.name}.bak-{(old or {}).get('version', 'unknown')}-{stamp}"
        try:
            os.replace(to, backup)
        except OSError as error:
            shutil.rmtree(staging, ignore_errors=True)
            return 1, lines + [f"INSTALL: FAIL backup: {error}; {to} not changed"]
        if not same_tree(backup, before):
            os.replace(backup, to)
            shutil.rmtree(staging, ignore_errors=True)
            return 1, lines + [f"INSTALL: FAIL the backup {backup} does not match the old folder; {to} put back"]
        lines.append(f"BACKUP: {backup} files={len(before)} verified")
    try:
        os.replace(staging, to)
    except OSError as error:
        if backup is not None:
            os.replace(backup, to)
        return 1, lines + [f"INSTALL: FAIL activate: {error}; the old folder is back, staging left at {staging}"]
    return 0, lines + [f"INSTALL: DONE version={new['version']} files={len(new['files'])} to={to}"]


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
PACK_WORD = re.compile(r"DIRECTOR-WORK|DW_RULES|\bDW\b|規則包|規則版本|rules? pack|rules version", re.I)
SINCE = re.compile(r"(?:>=|≥|\bsince|\bfrom)\s*[vV]?\d+\.\d+\.\d+\S*|[vV]?\d+\.\d+\.\d+(?:[+-][a-z]+\.\d+)?\s*(?:起|以後|之後|以上|前|or later)")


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
    ["~ OLD_VERSION <file>:<line> <what it names>"]. Read: RULE_DOCS beside --to and one folder up. A line counts when it
    names the version installed before, or names the pack and only versions other than `version`; `5.0.0 起` (since when a
    rule holds) is no such statement. Facts only: the project's files are the project's to edit."""
    folder, found = pathlib.Path(to).resolve().parent, []
    version, before = plain_version(version), plain_version(before)
    for path in [base / name for base in (folder, folder.parent) for name in RULE_DOCS]:
        try:
            text = path.read_text(encoding="utf-8-sig", errors="replace") if path.is_file() else ""
        except OSError:
            continue
        for n, line in enumerate(text.splitlines(), 1):
            named = [plain_version(v) for v in VERSION_WORD.findall(SINCE.sub(" ", line))]
            if named and version not in named and (before in named or PACK_WORD.search(line)):
                found.append(f"~ OLD_VERSION {path.as_posix()}:{n} says {', '.join(dict.fromkeys(named))}, the tools are {version}")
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
        code, lines = install(a.rules, a.to, a.execute, a.skip_optional, a.adopt, a.clean_stale) if a.cmd == "install" else check(a.to)
    except CannotRun as error:
        print(f"INSTALL: FAIL {error}")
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

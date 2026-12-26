#!/usr/bin/env python3
"""Base sync check (plan 6.1 and C7; written in cld 3.0.0-cld.1, in the base since 3.0.0 B6 so every variant runs the
same one): a variant is the base copied byte for byte plus its adapter.

  python -I -X utf8 tools/base_sync_check.py --base <checkout of the base at BASE_VERSION> [--variant .]
                                             [--registry adapters/<platform>/BASE_SYNC.json]
  python -I -X utf8 tools/base_sync_check.py --sync [VARIANT_SYNC.md] --latest <X.Y.Z | base checkout>
                                             [--variant .] [--registry ...] [--max-behind N] [--strict]

--variant defaults to the current folder; --registry to the one adapters/*/BASE_SYNC.json of the variant (none, or
more than one, cannot run: name it).

Every file of the base (all of the checkout but .git; caches left out as install.py leaves them out, tools/ read with
install.py's own manifest) must be in the variant with the same bytes (CRLF read as LF), unless the registry lists it:
  overrides    {path: {"why": reason, "base_sha256": hex}}  the variant changed this base file on purpose; the reason
               is required, the README must name the file (`path`; with a START.md, 6.1.0: a row of VARIANT_SYNC.md), and a listed file that is the same as the base is
               STALE (take it out). base_sha256 is the base file (CRLF read as LF) the override was last reviewed
               against: when the base file changes, OVERRIDE_STALE「覆寫已過期，要重新審」(review P1-8) until someone
               ports the base change into the override and records the new sha256 the line prints
  not_ported   {path: reason}  a base file the variant leaves out (README 拿掉 / NOT_PORTED)
  variant_files {path: reason} files only the variant has outside its adapter folder (BASE_VERSION...)
  variant_rules {name: text}  steps the variant adds around base files it does not change (e.g. the beginner
               fast path running hooks.py before the first question): documentation, a text is required
  With a README_REPO.json (6.1.0, KI-527) the pages and pictures readme_build.py makes from the shared template and that file
  need no entry: they pass when they are what it makes (line MADE), and are CHANGED as before when somebody edits one by hand.
  adapter      the variant's own folder (adapters/<platform>/); every file there is the variant's
3.0.0 B11: a base tools/ file install.py marks optional (OPTIONAL: transcript_audit.py,
context_probe.py, browser_check.py - only Claude uses them; hook_guard.py since 4.0.0 B8g is required) may be left out without a not_ported entry: line
`OPTIONAL <path> (<what for>)`, not MISSING. A variant that carries one carries it unchanged (or as an override).
Also: BASE_VERSION = the base's VERSION, the variant's VERSION is BASE_VERSION+<label>.<n> (release.py compares the
whole; 4.0.0 B8a: the old BASE_VERSION-<label>.<n> still passes, with a VERSION_MARK line), and CHANGELOG-upstream.md
is the base's CHANGELOG.md (a byte copy).

Lines: SAME (count only) / OVERRIDE / ADDED / NOT_PORTED / OPTIONAL, problems as MISSING / CHANGED (a base file differs and is not
an override) / EXTRA (a variant file outside the adapter, not listed) / STALE / OVERRIDE_STALE / REGISTRY / VERSION /
UPSTREAM / README.
Last line `BASE_SYNC: PASS|FAIL base=<v> variant=<v> same=N overrides=N added=N problems=N`; exit 0 / 1 / 2 (cannot
run: no VERSION, no registry, a registry that is not the schema). No release while it fails. Standard library only.

--shared FILE... (5.0.0 C3W, R-10 / KI-254; compound durable-bar-parity, MIT, method only): a FALLBACK for shared text
that cannot be pulled back into the base (one source in the base is still the first choice). Mark each copy with a line
`<!-- DW-SHARED <id> -->` (or `# DW-SHARED <id>`) and close it with `<!-- /DW-SHARED <id> -->` (`# /DW-SHARED <id>`);
every copy of an id across the files named must say the same (CRLF read as LF, end-of-line spaces ignored). Lines:
`SHARED_DIFFERS <id> <file>:<line>` (a copy unlike the first), `SHARED_UNCLOSED <file>:<line> <id>`, `~ WARN
SHARED_SINGLE <id>` (one copy only: nothing to compare). Last line `SHARED: PASS|FAIL ids=N copies=N problems=N`; no
marked block at all is `SHARED: EMPTY` (not a pass, exit 2).

--sync (4.0.0 B8a, L-400-05: variants that keep following an old base): the variant's version sync table, VARIANT_SYNC.md
in the variant (templates/VARIANT_SYNC.md; another path as the argument), says which base version it follows, how far
behind it may fall, and which base files it overrides. The tool reads the table's header lines
  BASE_VERSION = X.Y.Z    the base this variant follows (the same as the BASE_VERSION file)
  BASE_COMMIT = <hex>     the frozen base commit (7-40 hex)
  MAX_BEHIND_MINOR = N    how many MINOR versions behind the latest base is still fine (default 1; --max-behind wins)
and the `path` cells of its 覆寫 table, and checks them against the variant:
  INVALID (exit 2): no table, no BASE_VERSION file or registry, a version that is not X.Y.Z, no --latest or a
          --latest that is not X.Y.Z (or a checkout without VERSION), MAX_BEHIND_MINOR not a whole number >= 0
  WARN:   SYNC_LAG       the latest base is a MAJOR ahead, or more than MAX_BEHIND_MINOR MINOR ahead
          SYNC_STALE     the table's BASE_VERSION is not the BASE_VERSION file
          SYNC_OVERRIDES an override of the registry the table does not list, or a listed one the registry lacks
          SYNC_FIELD     BASE_COMMIT missing or not 7-40 hex
          VERSION_MARK   the variant's VERSION still uses the old -<label>.<n> mark
The difference itself is printed, never written by hand: `LAG major_behind=.. minor_behind=.. patch_behind=..`.
Last line `VARIANT_SYNC: OK|WARN|INVALID base=<v> latest=<v> ...`; exit 0 (OK, WARN), 1 (WARN with --strict), 2.
--base and --sync can run together (the worse exit wins).

5.0.0 (KI-098, review phase 2 P2-13): the base is pinned to a commit. --base-commit REV (or "base_commit" in the
registry) reads the base files from that commit of the --base checkout (`git ls-tree` / `git cat-file`), not from its
working tree, so a stray notes.txt or .venv, or an edit not committed, in the base folder changes nothing; when the
working tree differs from that commit one line `~ WARN BASE_WORKTREE_DIFFERS` says so (not a problem). Without a pin the
working tree is compared as before, and when it has changes git has not committed one line
`~ WARN BASE_UNPINNED_DIRTY` names how many (give --base-commit). A REV git cannot resolve in --base cannot run (exit 2).
A base file that cannot be read (no permission, locked) cannot run either: `BASE_SYNC: FAIL (cannot run)`, exit 2, not
a traceback (KI-093, review 300 P2-8).
"""
import argparse
import hashlib
import importlib.util
import json
import os
import pathlib
import re
import subprocess
import sys

SCHEMA = "dw-base-sync/1"
SYNC_FILE = "VARIANT_SYNC.md"
SYNC_DEFAULT_MAX_MINOR = 1
_SPEC = importlib.util.spec_from_file_location("dw_common", pathlib.Path(__file__).with_name("_common.py"))
common = importlib.util.module_from_spec(_SPEC)
_SPEC.loader.exec_module(common)


class CannotRun(Exception):
    """exit 2"""


def load_install(variant):
    path = pathlib.Path(variant) / "tools" / "install.py"
    try:
        spec = importlib.util.spec_from_file_location("dw_install", path)
        module = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(module)
    except (OSError, ImportError, SyntaxError) as error:
        raise CannotRun(f"cannot load {path} (and the _common.py it needs): {error}")
    return module


def listing(root, install):
    """{path: normalized bytes} of every file under root but .git, with install.py's skip rules; tools/ must give the
    same list as install.py manifest."""
    root = pathlib.Path(root)
    out = {}
    for dirpath, dirnames, filenames in os.walk(root):
        dirnames[:] = sorted(d for d in dirnames if d not in install.SKIP_DIRS and not (pathlib.Path(dirpath) == root and d == ".git"))
        for name in sorted(filenames):
            full = pathlib.Path(dirpath) / name
            rel = full.relative_to(root).as_posix()
            if name.endswith(install.SKIP_SUFFIXES) or rel == ".git":
                continue
            try:
                out[rel] = full.read_bytes().replace(b"\r\n", b"\n")
            except OSError as error:  # 5.0.0 KI-093 (review 300 P2-8): no traceback
                raise CannotRun(f"cannot read {full}: {error}")
    try:
        tools = sorted(f"tools/{f['path']}" for f in install.manifest(root)["files"])
    except install.CannotRun as error:  # no VERSION / no tools/: not a rules checkout
        raise CannotRun(str(error))
    if tools != sorted(p for p in out if p.startswith("tools/")):
        raise CannotRun(f"{root}: tools/ walk and install.py manifest disagree")
    return out


def _git(root, *args, data=None):
    try:
        done = subprocess.run(["git", "-C", str(root), *args], input=data, capture_output=True)
    except OSError as error:
        raise CannotRun(f"git did not start: {error}")
    if done.returncode != 0:
        raise CannotRun(f"git {' '.join(args[:2])} in {root} failed: "
                        f"{' '.join(done.stderr.decode('utf-8', 'replace').split())[-200:] or 'no output'}")
    return done.stdout


def skipped(rel, install):
    parts = rel.split("/")
    return any(part in install.SKIP_DIRS for part in parts[:-1]) or parts[-1].endswith(install.SKIP_SUFFIXES)


def commit_listing(root, commit, install):
    """5.0.0 (KI-098): {path: normalized bytes} of the base files in `commit` of the checkout `root`."""
    sha = _git(root, "rev-parse", "--verify", "-q", commit + "^{commit}").decode().strip()
    rows = _git(root, "ls-tree", "-r", "-z", "--full-tree", sha).split(b"\0")
    blobs = []
    for row in rows:
        if not row:
            continue
        meta, path = row.split(b"\t", 1)
        mode, kind, obj = meta.decode().split()
        rel = path.decode("utf-8", "replace")
        if kind == "blob" and not skipped(rel, install):
            blobs.append((rel, obj))
    raw = _git(root, "cat-file", "--batch", data="".join(obj + "\n" for _, obj in blobs).encode())
    out, at = {}, 0
    for rel, obj in blobs:
        end = raw.index(b"\n", at)
        size = int(raw[at:end].split()[2])
        out[rel] = raw[end + 1:end + 1 + size].replace(b"\r\n", b"\n")
        at = end + 2 + size
    return sha, out


def worktree_changes(root, install):
    """Paths git status names in the base checkout (skip rules applied); None when it is not a git checkout."""
    try:
        text = _git(root, "status", "--porcelain", "-z", "--untracked-files=all").decode("utf-8", "replace")
    except CannotRun:
        return None
    return sorted(e[3:] for e in text.split("\0") if len(e) > 3 and e[2] == " " and not skipped(e[3:], install))


def version(root):
    path = pathlib.Path(root) / "VERSION"
    if not path.is_file():
        raise CannotRun(f"no VERSION in {root}")
    return path.read_text(encoding="utf-8-sig").strip()


def read_registry(path):
    try:
        data = json.loads(pathlib.Path(path).read_text(encoding="utf-8-sig"))  # 5.0.0 KI-105: BOM ok
    except (OSError, ValueError) as error:
        raise CannotRun(f"registry {path}: {error}")
    if not isinstance(data, dict) or data.get("schema") != SCHEMA or not isinstance(data.get("adapter"), str):
        raise CannotRun(f"registry {path}: not {SCHEMA} with an adapter folder")
    for key in ("overrides", "not_ported", "variant_files", "variant_rules"):
        if not isinstance(data.get(key, {}), dict):
            raise CannotRun(f"registry {path}: {key} is not an object")
    return data


def adapter_files(top, pattern):
    """The files adapters/*/PATTERN below TOP, without the backup folders of an upgrade (variant_info.py)."""
    spec = importlib.util.spec_from_file_location("dw_variant_info", pathlib.Path(__file__).with_name("variant_info.py"))
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module.adapter_files(top, pattern)


def find_registry(variant):
    """The one adapters/*/BASE_SYNC.json of the variant."""
    found = adapter_files(variant, "BASE_SYNC.json")
    if len(found) != 1:
        raise CannotRun(f"{len(found)} adapters/*/BASE_SYNC.json in {variant}: give --registry")
    return found[0]


def made_pages(files):
    """The paths of FILES that are, byte for byte, what readme_build.py makes from the template and README_REPO.json (6.1.0, KI-527)."""
    if "README_REPO.json" not in files or "START.md" not in files:
        return set()
    spec = importlib.util.spec_from_file_location("dw_readme_build", pathlib.Path(__file__).with_name("readme_build.py"))
    module = importlib.util.module_from_spec(spec)
    folder = "templates/readme/figures/"
    try:
        spec.loader.exec_module(module)
        made = module.render(lambda name: files[name].decode("utf-8-sig") if name in files else None,
                             [p[len(folder):] for p in files if p.startswith(folder) and p.endswith(".svg")])
    except (OSError, ValueError, KeyError, TypeError, AttributeError, SyntaxError) as error:
        raise CannotRun(f"README_REPO.json with templates/readme makes no pages ({type(error).__name__}: {error})")
    return {path for path, text in made.items() if files.get(path) == text.encode("utf-8")}


def check(base, variant, registry, base_commit=None):
    """(lines, problems, counts)."""
    install = load_install(variant)
    reg = read_registry(registry)
    adapter = reg["adapter"].rstrip("/") + "/"
    gone, extra, rules = reg.get("not_ported", {}), reg.get("variant_files", {}), reg.get("variant_rules", {})
    overrides, recorded = {}, {}
    for path, entry in reg.get("overrides", {}).items():
        entry = entry if isinstance(entry, dict) else {"why": entry}
        overrides[path], recorded[path] = entry.get("why"), entry.get("base_sha256")
    pin = base_commit or reg.get("base_commit")
    lines, bad = [], []
    if pin:  # 5.0.0 KI-098
        sha, b = commit_listing(base, str(pin), install)
        changed = worktree_changes(base, install) or []
        head = _git(base, "rev-parse", "HEAD").decode().strip()
        if changed or head != sha:
            lines.append(f"~ WARN BASE_WORKTREE_DIFFERS the base folder is at {head[:12]} with {len(changed)} change(s) "
                         f"not committed; compared commit {sha[:12]}, not the folder")
    else:
        b = listing(base, install)
        changed = worktree_changes(base, install)
        if changed:
            lines.append(f"~ WARN BASE_UNPINNED_DIRTY the base working tree has {len(changed)} change(s) not "
                         f"committed (first: {changed[0]}); they are compared too: give --base-commit or registry "
                         "base_commit")
    v = listing(variant, install)
    made = made_pages(v)
    counts = {"same": 0, "overrides": 0, "added": 0, "optional": 0}
    optional = getattr(install, "OPTIONAL", {})  # 3.0.0 B11
    readme = v.get("README.md", b"").decode("utf-8", errors="replace")
    if "START.md" in v:  # 6.1.0 (KI-527): the README is for people then; an override has its own row in the table of VARIANT_SYNC.md
        readme = "\n".join(re.findall(r"(?m)^\| (`[^`]+`) \|", v.get("VARIANT_SYNC.md", b"").decode("utf-8", errors="replace").replace("\r\n", "\n")))
    for path, why in sorted({**overrides, **gone, **extra, **rules}.items()):
        if not isinstance(why, str) or not why.strip():
            bad.append(f"REGISTRY    {path}: no reason")
    for path in sorted(b):
        if path in gone:
            (bad.append(f"STALE       {path}: listed as not ported but the variant has it") if path in v
             else lines.append(f"NOT_PORTED  {path} ({gone[path]})"))
        elif path not in v and path[len("tools/"):] in optional and path.startswith("tools/"):
            counts["optional"] += 1  # 3.0.0 B11
            lines.append(f"OPTIONAL    {path} (not carried; {optional[path[len('tools/'):]]})")
        elif path not in v:
            bad.append(f"MISSING     {path}: a base file the variant does not have (not in not_ported)")
        elif v[path] == b[path]:
            if path in overrides:
                bad.append(f"STALE       {path}: listed as an override but the same as the base")
            else:
                counts["same"] += 1
        elif path in overrides:
            counts["overrides"] += 1
            lines.append(f"OVERRIDE    {path} ({overrides[path]})")
            now = hashlib.sha256(b[path]).hexdigest()
            if not isinstance(recorded[path], str) or not recorded[path]:
                bad.append(f"REGISTRY    {path}: an override without base_sha256 (the base file now: {now})")
            elif recorded[path].lower() != now:
                bad.append(f"OVERRIDE_STALE {path}: 覆寫已過期，要重新審 (the base file changed since the override was "
                           f"reviewed: recorded {recorded[path][:12]}, now {now}; port the change, then record it)")
            if f"`{path}`" not in readme:
                bad.append(f"README      {path}: an override the {'table of VARIANT_SYNC.md' if 'START.md' in v else 'README'} does not name")
        elif path in made:
            lines.append(f"MADE        {path} (readme_build.py, from the shared template and README_REPO.json)")
        else:
            bad.append(f"CHANGED     {path}: differs from the base and is not a registered override")
    for path in sorted(set(v) - set(b)):
        if path.startswith(adapter) or path in extra:
            counts["added"] += 1
            lines.append(f"ADDED       {path}")
        else:
            bad.append(f"EXTRA       {path}: only in the variant, outside {adapter} and not in variant_files")
    for path in sorted(set(overrides) - set(b)):
        bad.append(f"STALE       {path}: an override of a file the base does not have")
    if pin:
        base_v = b.get("VERSION", b"").decode("utf-8-sig", "replace").strip()
        if not base_v:
            raise CannotRun(f"no VERSION in commit {pin} of {base}")
    else:
        base_v = version(base)
    var_v = version(variant)
    listed = (v.get("BASE_VERSION") or b"").decode("utf-8", errors="replace").strip()
    if listed != base_v:
        bad.append(f"VERSION     BASE_VERSION is {listed or 'missing'}, the base is {base_v}")
    if not re.fullmatch(re.escape(base_v) + r"[+-][a-z]+\.[1-9]\d*", var_v):
        bad.append(f"VERSION     VERSION {var_v} is not {base_v}+<label>.<n>")
    elif common.parse_version(var_v)[3] == "-" and not common.test_version(var_v):  # 4.0.0 B8a: the old mark is read, the next release uses +
        lines.append(f"VERSION_MARK VERSION {var_v} uses the old -<label>.<n> mark; the next release is "
                     f"{base_v}+<label>.<n> (release.py)")
    if v.get("CHANGELOG-upstream.md") != b.get("CHANGELOG.md"):
        bad.append("UPSTREAM    CHANGELOG-upstream.md is not a copy of the base CHANGELOG.md")
    return lines, bad, counts, base_v, var_v


# ---------------------------------------------------------------- --sync (4.0.0 B8a, L-400-05) --------------------------
def sync_header(text, key):
    """The value of a `KEY = value` header line (a ` #` comment cut off), or None when the line is missing."""
    m = re.search(rf"^[ \t]*{re.escape(key)}[ \t]*=[ \t]*(.*)$", text, re.M)
    return re.split(r"\s+#", m.group(1))[0].strip() if m else None


def sync_overrides(text):
    """The backticked paths in the first column of the 覆寫 table (the `## 覆寫` section), as a set."""
    m = re.search(r"^##[ \t]+覆寫[^\n]*\n(.*?)(?=^##[ \t]|\Z)", text, re.M | re.S)
    paths = set()
    for line in (m.group(1).splitlines() if m else []):
        cells = [c.strip() for c in line.strip().strip("|").split("|")] if line.lstrip().startswith("|") else []
        hit = re.fullmatch(r"`([^`]+)`", cells[0]) if cells else None
        if hit:
            paths.add(hit.group(1))
    return paths


def plain_version(text, what):
    """(major, minor, patch) of a base version X.Y.Z; CannotRun (INVALID) for anything else, a variant mark too."""
    parsed = common.parse_version(text or "")
    if parsed is None or parsed[3]:
        raise CannotRun(f"{what} {text!r} is not a base version X.Y.Z")
    return parsed[:3]


def latest_version(value):
    """The latest base version from --latest: X.Y.Z itself, or the VERSION of a base checkout."""
    if not value:
        raise CannotRun("no --latest: give the latest base version (X.Y.Z) or a checkout of the latest base")
    path = pathlib.Path(value)
    if path.is_dir():
        return version(path)
    return value.strip()


def lag(mine, latest, max_minor):
    """(warn?, detail) for the base version a variant follows against the latest base."""
    major = latest[0] - mine[0]
    minor = latest[1] - mine[1] if major == 0 else latest[1]
    patch = latest[2] - mine[2] if major == 0 and latest[1] == mine[1] else latest[2]
    if major < 0 or (major == 0 and (minor < 0 or (minor == 0 and patch < 0))):
        return False, "major_behind=0 minor_behind=0 patch_behind=0 (the variant follows a newer base than --latest)"
    detail = f"major_behind={major} minor_behind={max(minor, 0)} patch_behind={max(patch, 0)}"
    return major > 0 or minor > max_minor, detail


def sync_check(variant, table, latest_arg, registry, max_behind=None):
    """(lines, warnings, summary); CannotRun is INVALID."""
    variant = pathlib.Path(variant)
    path = pathlib.Path(table) if table else variant / SYNC_FILE
    try:
        text = path.read_text(encoding="utf-8-sig")
    except (OSError, UnicodeDecodeError) as error:
        raise CannotRun(f"cannot read the version sync table {path} ({type(error).__name__}); copy "
                        f"templates/{SYNC_FILE} into the variant and fill it in")
    listed = sync_header(text, "BASE_VERSION")
    mine = plain_version(listed, f"{path.name} BASE_VERSION")
    file_path = variant / "BASE_VERSION"
    if not file_path.is_file():
        raise CannotRun(f"no BASE_VERSION in {variant}")
    on_file = file_path.read_text(encoding="utf-8-sig").strip()
    plain_version(on_file, "BASE_VERSION")
    latest_text = latest_version(latest_arg)
    latest = plain_version(latest_text, "--latest")
    setting = sync_header(text, "MAX_BEHIND_MINOR")
    if max_behind is not None:
        max_minor = max_behind
    elif setting is None:
        max_minor = SYNC_DEFAULT_MAX_MINOR
    elif re.fullmatch(r"\d+", setting):
        max_minor = int(setting)
    else:
        raise CannotRun(f"{path.name} MAX_BEHIND_MINOR {setting!r} is not a whole number >= 0")
    reg = read_registry(registry or find_registry(variant))
    lines, warns = [], []
    behind, detail = lag(mine, latest, max_minor)
    lines.append(f"LAG {detail} max_behind_minor={max_minor}")
    if behind:
        warns.append(f"~ WARN SYNC_LAG the variant follows base {listed}, the latest base is {latest_text} ({detail}; "
                     f"more than {max_minor} MINOR or a MAJOR behind): align with the latest base")
    if on_file != listed:
        warns.append(f"~ WARN SYNC_STALE {path.name} says BASE_VERSION {listed}, the BASE_VERSION file says {on_file}: "
                     "update the table when you align")
    commit = sync_header(text, "BASE_COMMIT")
    if not commit or not re.fullmatch(r"[0-9a-f]{7,40}", commit):
        warns.append(f"~ WARN SYNC_FIELD {path.name} BASE_COMMIT {commit or 'missing'}: the frozen base commit, 7-40 hex")
    registered, table_paths = set(reg.get("overrides", {})), sync_overrides(text)
    for name in sorted(registered - table_paths):
        warns.append(f"~ WARN SYNC_OVERRIDES {name}: an override in the registry that the 覆寫 table does not list")
    for name in sorted(table_paths - registered):
        warns.append(f"~ WARN SYNC_OVERRIDES {name}: listed in the 覆寫 table, not an override in the registry")
    var_path = variant / "VERSION"
    var_v = var_path.read_text(encoding="utf-8-sig").strip() if var_path.is_file() else ""
    parsed = common.parse_version(var_v)
    if parsed is None:
        raise CannotRun(f"the variant VERSION {var_v or 'missing'!r} is not X.Y.Z+<label>.<n>")
    if parsed[3] == "-" and not common.test_version(var_v):
        warns.append(f"~ WARN VERSION_MARK VERSION {var_v} uses the old -<label>.<n> mark; the next release is "
                     f"{on_file}+{parsed[4]}.<n>")
    summary = f"base={listed} latest={latest_text} overrides={len(registered)} warnings={len(warns)}"
    return lines, warns, summary


SHARED_MARK = re.compile(r"^\s*(?:<!--|#)\s*(/?)DW-SHARED\s+([\w.\-]+)\s*(?:-->)?\s*$")


def shared_blocks(paths):
    """5.0.0 C3W (R-10): ({id: [(file, line, text)]}, [problem lines]) of the DW-SHARED marked blocks in paths."""
    blocks, bad = {}, []
    for name in paths:
        try:
            lines = pathlib.Path(name).read_text(encoding="utf-8-sig").splitlines()
        except (OSError, UnicodeError) as error:
            bad.append(f"SHARED_UNREADABLE {name}: {type(error).__name__}")
            continue
        open_id, start, body = None, 0, []
        for n, line in enumerate(lines, 1):
            m = SHARED_MARK.match(line)
            if m and not m.group(1) and open_id is None:
                open_id, start, body = m.group(2), n, []
            elif m and m.group(1) and m.group(2) == open_id:
                blocks.setdefault(open_id, []).append((pathlib.Path(name).as_posix(), start,
                                                       "\n".join(s.rstrip() for s in body).strip("\n")))
                open_id = None
            elif open_id is not None:
                body.append(line)
        if open_id is not None:
            bad.append(f"SHARED_UNCLOSED {pathlib.Path(name).as_posix()}:{start} {open_id}")
    return blocks, bad


def shared_check(paths):
    """5.0.0 C3W (R-10): (lines, exit code) of the parity check over the marked shared blocks."""
    blocks, bad = shared_blocks(paths)
    out = []
    for ident, copies in sorted(blocks.items()):
        if len(copies) == 1:
            out.append(f"~ WARN SHARED_SINGLE {ident}: one copy only ({copies[0][0]}:{copies[0][1]}); nothing to compare")
        for where, n, text in copies[1:]:
            if text != copies[0][2]:
                bad.append(f"SHARED_DIFFERS {ident} {where}:{n} is not the same as {copies[0][0]}:{copies[0][1]}")
    count = sum(len(c) for c in blocks.values())
    if not blocks and not bad:
        return out + [f"SHARED: EMPTY ids=0 copies=0 (no DW-SHARED block in {len(paths)} file(s); not a pass)"], 2
    return out + bad + [f"SHARED: {'FAIL' if bad else 'PASS'} ids={len(blocks)} copies={count} problems={len(bad)}"], \
        (1 if bad else 0)


def main(argv=None):
    sys.stdout.reconfigure(encoding="utf-8")  # before parse_args: --help prints during parsing
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--base", help="a checkout of the base at BASE_VERSION (the byte-for-byte check)")
    ap.add_argument("--base-commit", metavar="REV", help="5.0.0 (KI-098): read the base from this commit of --base, "
                    "not its working tree (default: the registry's base_commit)")
    ap.add_argument("--variant", default=".", help="the variant checkout (default: the current folder)")
    ap.add_argument("--registry", help="default: the one adapters/*/BASE_SYNC.json of the variant")
    ap.add_argument("--sync", nargs="?", const="", default=None, metavar="VARIANT_SYNC.md",
                    help="4.0.0 B8a: check the version sync table (default <variant>/VARIANT_SYNC.md)")
    ap.add_argument("--latest", help="with --sync: the latest base version X.Y.Z, or a checkout of the latest base")
    ap.add_argument("--max-behind", type=int, help="with --sync: MINOR versions behind that are still fine "
                                                   "(default: MAX_BEHIND_MINOR of the table, else 1)")
    ap.add_argument("--strict", action="store_true", help="with --sync: a WARN exits 1")
    ap.add_argument("--shared", nargs="+", metavar="FILE", help="5.0.0 R-10: parity of the DW-SHARED marked blocks "
                    "across these files (a fallback for shared text that cannot live in the base)")
    a = ap.parse_args(argv)
    if a.shared:
        lines, code = shared_check(a.shared)
        for line in lines:
            print(line)
        if a.base is None and a.sync is None:
            return code
    if a.base is None and a.sync is None:
        ap.error("give --base (the byte-for-byte check), --sync (the version sync table), or both")
    if a.max_behind is not None and a.max_behind < 0:
        ap.error("--max-behind is a whole number >= 0")
    codes = []
    if a.base is not None:
        try:
            lines, bad, counts, base_v, var_v = check(a.base, a.variant, a.registry or find_registry(a.variant),
                                                   a.base_commit)
        except CannotRun as error:
            print(f"base_sync_check: {error}")
            print("BASE_SYNC: FAIL (cannot run)")
            codes.append(2)
        else:
            for line in lines + bad:
                print(line)
            print(f"BASE_SYNC: {'FAIL' if bad else 'PASS'} base={base_v} variant={var_v} same={counts['same']} "
                  f"overrides={counts['overrides']} added={counts['added']} problems={len(bad)}"
                  + (f" optional={counts['optional']}" if counts["optional"] else ""))
            codes.append(1 if bad else 0)
    if a.sync is not None:
        try:
            lines, warns, summary = sync_check(a.variant, a.sync or None, a.latest, a.registry, a.max_behind)
        except CannotRun as error:
            print(f"base_sync_check --sync: {error}")
            print("VARIANT_SYNC: INVALID")
            codes.append(2)
        else:
            for line in lines + warns:
                print(line)
            print(f"VARIANT_SYNC: {'WARN' if warns else 'OK'} {summary}")
            codes.append(1 if warns and a.strict else 0)
    return max(codes)


if __name__ == "__main__":
    raise SystemExit(main())

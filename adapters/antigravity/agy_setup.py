#!/usr/bin/env python3
"""Workspace bootstrap & upgrade helper for agy-DIRECTOR-WORKER (6.0.0+agy.13). Dry-run by default; --apply writes.

Places the project's `DIRECTOR/` folder INSIDE `<PRIMARY_REPO>/DIRECTOR/` (item R3),
git-ignores it via shared `.git/info/exclude` + `DIRECTOR/.gitignore`, deploys
`<REPO>/.agent/rules/director-work.md`, installs frozen base `tools/` via `tools/install.py`
into `DIRECTOR/tools/`, copies & SHA-256 verifies `adapters/antigravity/` into
`DIRECTOR/adapters/antigravity/`, and wires `.agents/hooks.json` + `.agents/plugins.json`.

In BOTH general mode and `--beginner` mode, installs `agydw-spec-gate` (`spec_gate_hook.py`, R6)
on PreToolUse (`matcher: "*"`) without caching. General mode also wires `agydw-guard` and
the unified `agydw-audit-and-bridge`.
"""
import argparse
import contextlib
import datetime
import hashlib
import json
import os
import pathlib
import random
import re
import shlex
import shutil
import subprocess
import sys
import time

HERE = pathlib.Path(__file__).resolve().parent


def _load_common():
    import importlib.util
    spec = importlib.util.spec_from_file_location("_agy_setup_common", HERE / "agy_common.py")
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


_COMMON = _load_common()

# 5.0.0 (KI-095 sync, base bootstrap_repo): the DIRECTOR/ line is anchored (`/DIRECTOR/`), so a DIRECTOR/ folder deeper in
# the project (docs/DIRECTOR/, or Director/ with core.ignorecase) is not hidden from git; an unanchored `DIRECTOR/` line
# written by an older setup still counts as present (nothing is added twice).
# 5.0.0 C4V A4/A6: /.dw_state/ is where the base spec_gate.keep_approval (rule_hints.record_approval) keeps the
# approvals the PreInvocation hook verified (<project>/.dw_state/approvals.json): this computer's state, not project
# content, so it stays out of git like DIRECTOR/.
BASE_LOCAL_EXCLUDES = ("AGENTS.local.md", ".agents/hooks.local.json", "_work/", ".claude/settings.local.json", "/DIRECTOR/",
                       "/.dw_state/")
AGENTS_LOCAL_EXCLUDES = (".agents/hooks.json", ".agents/plugins.json")
ADAPTER_MANIFEST_NAME = "AGYDW_ADAPTER_MANIFEST.json"
SETUP_STATE_NAME = ".agydw_setup_state.json"
# 6.0.0 KI-432: seconds (https://antigravity.google/docs/hooks; without a number the host takes 30). The host lets the call through when a
# hook runs out of time, so the two that stop things answer by themselves before that (agy_guard.ANSWER_BY)
GUARD_SECONDS, OTHER_SECONDS = 90, 60
OUR_HOOKS = re.compile(r"\b(?:agy_guard|agy_hook_bridge|agy_audit|spec_gate_hook|seatbelt_hook)\.py\b", re.I)


def _ensure_gitignore(folder, lines):
    """5.0.0 C4V A4 (base KI-256, S9): every .gitignore this setup writes goes through the base
    _runtime.ensure_gitignore, the one writer base install and bootstrap_repo use too: lines already there are kept as
    they are (BOM, LF or CRLF, order) and only the missing ones are added. Returns the lines it added."""
    return _COMMON.load_base_tool("_runtime", here=HERE, prefix="_agy_setup_").ensure_gitignore(folder, lines)


def read_version(rules_root):
    vf = pathlib.Path(rules_root) / "VERSION"
    if vf.is_file():
        txt = vf.read_text(encoding="utf-8-sig", errors="replace").strip()
        if txt:
            return txt
    return "6.0.0+agy.13"


def _read_language_settings(director_dir, rules_root):
    """Read the single project language setting from DIRECTOR/director_work.json, falling back to example config."""
    for cand in (
        (pathlib.Path(director_dir) / "director_work.json") if director_dir else None,
        pathlib.Path(rules_root) / "director_work.example.json",
    ):
        if cand is None or not cand.is_file():
            continue
        try:
            data = json.loads(cand.read_text(encoding="utf-8-sig"))
        except (OSError, ValueError):
            continue
        lang = data.get("language") if isinstance(data, dict) else None
        if isinstance(lang, dict) and isinstance(lang.get("label"), str) and lang["label"].strip():
            user = str(lang.get("user") or "zh-Hant-TW").strip()
            return {"user": user, "label": lang["label"].strip()}
    return {"user": "zh-Hant-TW", "label": "繁體中文（台灣用語）"}


def _norm_path_key(path_str):
    return _COMMON.norm_path_key(path_str)


@contextlib.contextmanager
def file_lock(lock_path, wait_s=15.0, stale_s=30.0):
    lp = pathlib.Path(lock_path)
    lp.parent.mkdir(parents=True, exist_ok=True)
    token = f"{os.getpid()}:{time.time_ns()}:{random.randint(100000, 999999)}\n"
    end = time.monotonic() + wait_s
    while True:
        try:
            fd = os.open(str(lp), os.O_CREAT | os.O_EXCL | os.O_WRONLY)
            try:
                os.write(fd, token.encode("ascii"))
            finally:
                os.close(fd)
            break
        except (FileExistsError, PermissionError):
            try:
                if lp.exists() and time.time() - lp.stat().st_mtime > stale_s:
                    lp.unlink(missing_ok=True)
                    continue
            except OSError:
                pass
            if time.monotonic() >= end:
                raise RuntimeError(
                    f"timed out waiting for lock {lp.as_posix()} after {wait_s:g}s; "
                    "verify no other agy_setup process is running, then re-run"
                )
            time.sleep(0.015 + random.random() * 0.025)
    try:
        yield
    finally:
        try:
            if lp.is_file() and lp.read_text(encoding="ascii", errors="replace") == token:
                lp.unlink(missing_ok=True)
        except OSError:
            pass


def git_dir(repo):
    return _COMMON.git_dir(repo)


def git_common_dir(repo):
    info = _COMMON.find_repo(repo)
    return info.common_dir if info is not None else None


def git_exclude_file(repo):
    return _COMMON.exclude_file(repo)


def primary_repo_root(repo):
    rp = pathlib.Path(repo).resolve()
    cd = git_common_dir(rp)
    if cd is not None and cd.name == ".git":
        return cd.parent.resolve()
    return rp


def q(path_like):
    s = pathlib.Path(path_like).resolve().as_posix()
    if re.fullmatch(r"[A-Za-z0-9_./:{}-]+", s):
        return s
    return f'"{s}"' if os.name == "nt" else shlex.quote(s)


def _is_valid_rules_root(root):
    p = pathlib.Path(root)
    return (
        (p / "templates" / "RESUME_STATE.md").is_file()
        and (p / "tools" / "install.py").is_file()
        and (p / "adapters" / "antigravity" / "plugin" / "director-work" / "plugin.json").is_file()
    )


def resolve_rules_root(rules_arg, explicit_rules):
    if explicit_rules:
        cand = pathlib.Path(rules_arg).resolve()
        if _is_valid_rules_root(cand):
            return cand, None
        return None, f"--rules {cand.as_posix()} is missing templates/RESUME_STATE.md, tools/install.py, or adapters/antigravity/plugin/"

    candidates = [pathlib.Path(rules_arg).resolve(), HERE.parent.parent]
    manifest = HERE / ADAPTER_MANIFEST_NAME
    if manifest.is_file():
        try:
            mdata = json.loads(manifest.read_text(encoding="utf-8-sig"))
            if isinstance(mdata, dict) and isinstance(mdata.get("rules_root"), str):
                candidates.append(pathlib.Path(mdata["rules_root"]))
        except (OSError, ValueError):
            pass
    for probe_dir in (HERE.parent, HERE.parent.parent):
        st_f = probe_dir / "DIRECTOR_STATE.md"
        if st_f.is_file():
            m = re.search(r"^[ \t]*RULES_PATH[ \t]*:[ \t]*(.+)$", st_f.read_text(encoding="utf-8-sig", errors="replace"), re.M)
            if m and m.group(1).strip():
                candidates.append(pathlib.Path(m.group(1).strip()))

    seen = set()
    for c in candidates:
        key = _norm_path_key(c)
        if key in seen:
            continue
        seen.add(key)
        if _is_valid_rules_root(c):
            return c.resolve(), None
    return None, (
        f"cannot locate agy-DIRECTOR-WORKER rules root from {HERE.as_posix()}; pass --rules <AGYDW_REPO>"
    )


def director_owner_info(director_dir):
    d = pathlib.Path(director_dir)
    info = {"project_repo": None, "project_git_common_dir": None, "rules_path": None}
    cfg_p = d / "director_work.json"
    if cfg_p.is_file():
        try:
            cfg = json.loads(cfg_p.read_text(encoding="utf-8-sig"))
            if isinstance(cfg, dict):
                if isinstance(cfg.get("project_git_common_dir"), str) and cfg["project_git_common_dir"].strip():
                    info["project_git_common_dir"] = cfg["project_git_common_dir"].strip()
                if isinstance(cfg.get("director_worktree"), str) and cfg["director_worktree"].strip():
                    info["project_repo"] = cfg["director_worktree"].strip()
        except (OSError, ValueError):
            pass
    st_p = d / "DIRECTOR_STATE.md"
    if st_p.is_file():
        st = st_p.read_text(encoding="utf-8-sig", errors="replace")
        m_repo = re.search(r"^[ \t]*PROJECT_REPO[ \t]*:[ \t]*(.+)$", st, re.M)
        if m_repo and m_repo.group(1).strip() and not info["project_repo"]:
            info["project_repo"] = m_repo.group(1).strip()
        m_rules = re.search(r"^[ \t]*RULES_PATH[ \t]*:[ \t]*(.+)$", st, re.M)
        if m_rules and m_rules.group(1).strip():
            info["rules_path"] = m_rules.group(1).strip()
    return info


def director_matches_repo(director_dir, repo):
    info = director_owner_info(director_dir)
    owner_cd, owner_repo = info["project_git_common_dir"], info["project_repo"]
    if not owner_cd and not owner_repo:
        return True, None
    rp = pathlib.Path(repo).resolve()
    repo_key = _norm_path_key(rp)
    primary_key = _norm_path_key(primary_repo_root(rp))
    repo_cd = git_common_dir(rp)
    repo_cd_key = _norm_path_key(repo_cd) if repo_cd is not None else None
    if owner_cd and repo_cd_key:
        if _norm_path_key(owner_cd) == repo_cd_key:
            return True, None
        return False, owner_repo or owner_cd
    if owner_repo:
        if _norm_path_key(owner_repo) in (repo_key, primary_key):
            return True, None
        owner_p = pathlib.Path(owner_repo)
        if owner_p.is_dir() and repo_cd_key:
            owner_live_cd = git_common_dir(owner_p)
            if owner_live_cd is not None and _norm_path_key(owner_live_cd) == repo_cd_key:
                return True, None
        return False, owner_repo
    return True, None


def default_director_dir(repo):
    """R3: Per-project DIRECTOR/ lives directly inside `<PRIMARY_REPO>/DIRECTOR`."""
    return primary_repo_root(repo) / "DIRECTOR"


def compute_dir_hashes(src_dir):
    root = pathlib.Path(src_dir)
    hashes = {}
    for p in sorted(root.rglob("*")):
        if not p.is_file():
            continue
        rel = p.relative_to(root)
        if "__pycache__" in rel.parts or "fixtures" in rel.parts or rel.name in (ADAPTER_MANIFEST_NAME, "INSTALL_MANIFEST.json") or p.suffix == ".pyc":
            continue
        hashes[rel.as_posix()] = hashlib.sha256(p.read_bytes()).hexdigest()
    return hashes


def adapter_matches_manifest(folder, version_str, expected_hashes):
    d = pathlib.Path(folder)
    mp = d / ADAPTER_MANIFEST_NAME
    if not d.is_dir() or not mp.is_file():
        return False, "missing"
    try:
        mdata = json.loads(mp.read_text(encoding="utf-8-sig"))
        old_ver = str(mdata.get("version") or "unknown")
    except (OSError, ValueError):
        return False, "corrupt"
    if old_ver != version_str:
        return False, old_ver
    for rel_name, want_sha in expected_hashes.items():
        fp = d / rel_name
        if not fp.is_file() or hashlib.sha256(fp.read_bytes()).hexdigest() != want_sha:
            return False, old_ver
    return True, old_ver


def deploy_adapter_dir(target_dir, src_dir, rules_root, expected_hashes, ver):
    """Install/upgrade `DIRECTOR/adapters/antigravity/` via staging + backup swap + SHA-256 verify."""
    dst = pathlib.Path(target_dir)
    src = pathlib.Path(src_dir)
    dst.parent.mkdir(parents=True, exist_ok=True)
    staging = dst.parent / f".adapter_staging_{os.getpid()}_{random.randint(1000, 9999)}"
    if staging.exists():
        shutil.rmtree(staging)
    shutil.copytree(src, staging, ignore=shutil.ignore_patterns("__pycache__", "*.pyc", "fixtures", ADAPTER_MANIFEST_NAME))
    for rel_name, want_sha in expected_hashes.items():
        sf = staging / rel_name
        if not sf.is_file() or hashlib.sha256(sf.read_bytes()).hexdigest() != want_sha:
            shutil.rmtree(staging, ignore_errors=True)
            raise RuntimeError(f"staged adapter integrity check failed for {rel_name}")
    manifest = {
        "schema_version": 1,
        "version": ver,
        "rules_root": pathlib.Path(rules_root).resolve().as_posix(),
        "installed_at": datetime.datetime.now(datetime.timezone.utc).isoformat(timespec="seconds"),
        "files": expected_hashes,
    }
    _COMMON.write_json_atomic(staging / ADAPTER_MANIFEST_NAME, manifest)
    backup = None
    if dst.exists():
        ts = datetime.datetime.now(datetime.timezone.utc).strftime("%Y%m%dT%H%M%SZ")
        backup = dst.parent / f".adapter_backup_{ts}_{os.getpid()}"
        os.replace(dst, backup)
    try:
        os.replace(staging, dst)
    except OSError:
        if backup and backup.exists() and not dst.exists():
            os.replace(backup, dst)
        shutil.rmtree(staging, ignore_errors=True)
        raise
    if backup and backup.exists():
        shutil.rmtree(backup, ignore_errors=True)


def run_base_install(rules_root, tools_target, execute=False):
    """Delegate base `tools/` installation to frozen `tools/install.py`."""
    inst = pathlib.Path(rules_root) / "tools" / "install.py"
    cmd = [sys.executable, "-B", "-I", "-X", "utf8", str(inst), "install", "--to", str(tools_target), "--rules", str(rules_root)]
    if execute:
        cmd.append("--execute")
    proc = subprocess.run(cmd, capture_output=True, text=True, encoding="utf-8", errors="replace", timeout=300)
    return proc.returncode, proc.stdout, proc.stderr


def build_sessions_config(sessions_path, register_directors, revoke_sessions, protected_dirs=()):
    if sessions_path.exists():
        try:
            data = json.loads(sessions_path.read_text(encoding="utf-8-sig"))
        except (OSError, ValueError) as exc:
            raise ValueError(f"cannot parse existing {sessions_path.as_posix()}: {exc}") from exc
        if not isinstance(data, dict) or data.get("schema_version") != 1:
            raise ValueError(f"existing {sessions_path.as_posix()} must be schema_version=1 JSON object")
        merged = dict(data)
        merged.setdefault("default", "worker")
        sess_map = dict(data.get("sessions") or {})
        changed = False
    else:
        merged = {
            "schema_version": 1,
            "about": "agydw per-session role map (managed by agy_setup.py)",
            "default": "worker",
            "sessions": {},
            "protected": [],
        }
        sess_map = {}
        changed = True

    prot_list = list(merged.get("protected") or [])
    existing_keys = {_norm_path_key(g) for g in prot_list if isinstance(g, str)}
    for pd in protected_dirs or ():
        if not pd:
            continue
        p_glob = pathlib.Path(pd).resolve().as_posix().rstrip("/") + "/**"
        if _norm_path_key(p_glob) not in existing_keys:
            prot_list.append(p_glob)
            existing_keys.add(_norm_path_key(p_glob))
            changed = True
    if merged.get("protected") != prot_list:
        merged["protected"] = prot_list

    for cid in register_directors or []:
        cid_s = cid.strip()
        if not cid_s:
            continue
        want = {"profile": "director", "name": "Director"}
        if sess_map.get(cid_s) != want and sess_map.get(cid_s) != "director":
            sess_map[cid_s] = want
            changed = True
    for cid in revoke_sessions or []:
        cid_s = cid.strip()
        if cid_s in sess_map:
            del sess_map[cid_s]
            changed = True
    merged["sessions"] = sess_map
    return merged, changed


def _flag_passed(argv_list, *names):
    for arg in argv_list:
        for nm in names:
            if arg == nm or arg.startswith(nm + "="):
                return True
    return False


def _read_agydw_section(director_dir):
    cfg_p = pathlib.Path(director_dir) / "director_work.json"
    if not cfg_p.is_file():
        return {}
    try:
        cfg = json.loads(cfg_p.read_text(encoding="utf-8-sig"))
        sec = cfg.get("agydw") if isinstance(cfg, dict) else None
        return dict(sec) if isinstance(sec, dict) else {}
    except (OSError, ValueError):
        return {}


def load_persisted_options(director_dir, hooks_file, repo, dir_active):
    state_p = pathlib.Path(director_dir) / SETUP_STATE_NAME
    if state_p.is_file():
        try:
            data = json.loads(state_p.read_text(encoding="utf-8-sig"))
            if isinstance(data, dict):
                return data
        except (OSError, ValueError):
            pass
    sec = _read_agydw_section(director_dir)
    out = {}
    if sec.get("guard_mode") in ("remind", "ask", "block"):
        out["guard_mode"] = sec["guard_mode"]
    for bk in (
        "enforce_resume", "overwrite_utf8", "beginner",
        "lang_hook", "stop_gate", "round_guard", "danger_guard",
        "usage_line", "pause_hook", "rules_load_log", "director_no_edit", "runtime_guard",
    ):
        if isinstance(sec.get(bk), bool):
            out[bk] = sec[bk]
    return out


_RUNTIME_BOOL_FLAGS = (
    ("lang_hook", "--lang-hook", "--no-lang-hook"),
    ("stop_gate", "--stop-gate", "--no-stop-gate"),
    ("round_guard", "--round-guard", "--no-round-guard"),
    ("danger_guard", "--danger-guard", "--no-danger-guard"),
    ("usage_line", "--usage-line", "--no-usage-line"),
    ("pause_hook", "--pause-hook", "--no-pause-hook"),
    ("rules_load_log", "--rules-load-log", "--no-rules-load-log"),
    ("director_no_edit", "--director-no-edit", "--no-director-no-edit"),
)
_BEGINNER_SAFE_RUNTIME_FLAGS = ("lang_hook", "stop_gate", "rules_load_log")


def resolve_effective_args(a, argv_list, saved):
    eff = argparse.Namespace(**vars(a))
    if saved:
        if not _flag_passed(argv_list, "--guard-mode") and saved.get("guard_mode") in ("remind", "ask", "block"):
            eff.guard_mode = saved["guard_mode"]
        if not _flag_passed(argv_list, "--profile") and saved.get("profile") in ("worker", "director"):
            eff.profile = saved["profile"]
        if not _flag_passed(argv_list, "--enforce-resume", "--no-enforce-resume") and "enforce_resume" in saved:
            eff.enforce_resume = bool(saved["enforce_resume"])
        if not _flag_passed(argv_list, "--overwrite-utf8", "--no-overwrite-utf8") and "overwrite_utf8" in saved:
            eff.overwrite_utf8 = bool(saved["overwrite_utf8"])
        if not _flag_passed(argv_list, "--beginner", "--general") and "beginner" in saved:
            eff.beginner = bool(saved["beginner"])
        if not _flag_passed(argv_list, "--no-copy-tools", "--copy-tools") and "no_copy_tools" in saved:
            eff.no_copy_tools = bool(saved["no_copy_tools"])
        if not _flag_passed(argv_list, "--exclude-agents", "--no-exclude-agents") and "exclude_agents" in saved:
            eff.exclude_agents = bool(saved["exclude_agents"])
        if not _flag_passed(argv_list, "--rules-file", "--no-rules") and "install_rules" in saved:
            eff.install_rules = bool(saved["install_rules"])
        if not _flag_passed(argv_list, "--split-agents-md", "--no-split-agents-md") and "split_agents_md" in saved:
            eff.split_agents_md = bool(saved["split_agents_md"])
        if not _flag_passed(argv_list, "--runtime-guard", "--no-runtime-guard") and "runtime_guard" in saved:
            eff.runtime_guard = bool(saved["runtime_guard"])
        for attr, flag_on, flag_off in _RUNTIME_BOOL_FLAGS:
            if not _flag_passed(argv_list, flag_on, flag_off) and attr in saved:
                setattr(eff, attr, bool(saved[attr]))
        for attr, flag in (
            ("audit_log", "--audit-log"), ("resume_file", "--resume-file"),
            ("bridge_state", "--bridge-state"), ("sessions", "--sessions"),
        ):
            if not _flag_passed(argv_list, flag) and saved.get(attr):
                setattr(eff, attr, saved[attr])
        if not _flag_passed(argv_list, "--protect") and isinstance(saved.get("protect"), list):
            eff.protect = list(saved["protect"])

    if _flag_passed(argv_list, "--no-runtime-guard"):
        for attr, flag_on, _ in _RUNTIME_BOOL_FLAGS:
            if not _flag_passed(argv_list, flag_on):
                setattr(eff, attr, False)

    # Switching into --beginner clears general-only guards unless explicitly passed in argv
    if _flag_passed(argv_list, "--beginner") and not (saved and saved.get("beginner")):
        for attr, flag_on, _ in _RUNTIME_BOOL_FLAGS:
            if attr not in _BEGINNER_SAFE_RUNTIME_FLAGS and not _flag_passed(argv_list, flag_on):
                setattr(eff, attr, False)

    if getattr(eff, "runtime_guard", False):
        targets = _BEGINNER_SAFE_RUNTIME_FLAGS if getattr(eff, "beginner", False) else [x[0] for x in _RUNTIME_BOOL_FLAGS]
        for attr, _, flag_off in _RUNTIME_BOOL_FLAGS:
            if attr in targets and not _flag_passed(argv_list, flag_off):
                setattr(eff, attr, True)
    return eff


def build_hooks_config(args, adapter_dir, tools_dir, director_dir):
    py = q(sys.executable)
    if os.name == "nt" and py.startswith('"'):
        py = f"call {py}"
    adir = pathlib.Path(adapter_dir)
    tdir = pathlib.Path(tools_dir)

    spec_hook = q(adir / "spec_gate_hook.py")
    guard = q(adir / "agy_guard.py")
    rules_json = q(tdir / "guard_rules.json")
    bridge = q(adir / "agy_hook_bridge.py")

    brief_path = q(director_dir / "BRIEF.md") if director_dir else q(pathlib.Path(args.repo) / "DIRECTOR" / "BRIEF.md")
    dir_q = q(director_dir) if director_dir else q(pathlib.Path(args.repo) / "DIRECTOR")
    tools_q = q(tdir)

    state_dir = q(args.bridge_state or (director_dir / ".bridge_state" if director_dir else pathlib.Path(args.repo) / ".agents" / ".bridge_state"))
    resume_path = q(args.resume_file or (director_dir / "RESUME_STATE.md" if director_dir else pathlib.Path(args.repo) / "RESUME_STATE.md"))
    audit_log = q(args.audit_log or (director_dir / "audit" / "{worktree}.jsonl" if director_dir else pathlib.Path(args.repo) / ".agents" / "audit_{worktree}.jsonl"))
    sess_arg = args.sessions or (director_dir / ".sessions.json" if director_dir else None)

    spec_cmd = f"{py} -B -I -X utf8 {spec_hook} --brief {brief_path} --director {dir_q} --tools {tools_q} --audit {audit_log} --bridge-state {state_dir}"

    cfg = {
        "agydw-spec-gate": {
            "PreToolUse": [
                {
                    "matcher": "*",
                    "hooks": [{"type": "command", "command": spec_cmd, "timeout": GUARD_SECONDS}],
                }
            ]
        }
    }

    guard_parts = [f"{py} -B -I -X utf8 {guard} --rules {rules_json} --profile {args.profile} --mode {args.guard_mode}"]
    if getattr(args, "beginner", False):
        guard_parts.append("--hard-only")
    protect_dirs = []
    if director_dir:
        protect_dirs.append(pathlib.Path(director_dir).resolve())
    for extra_p in getattr(args, "protect", None) or []:
        ep = pathlib.Path(extra_p).resolve()
        if all(_norm_path_key(ep) != _norm_path_key(x) for x in protect_dirs):
            protect_dirs.append(ep)
    for pd in protect_dirs:
        guard_parts.append(f"--protect {q(pd)}")
    cfg_raw = (pathlib.Path(director_dir) / "director_work.json") if director_dir else (pathlib.Path(args.repo) / "DIRECTOR" / "director_work.json")
    cfg_q = q(cfg_raw)
    if director_dir:
        guard_parts.append(f"--pause-flag {q(_COMMON.pause_flag(director_dir))}")
    if sess_arg:
        guard_parts.append(f"--sessions {q(sess_arg)}")
    guard_parts.append(f"--audit {audit_log}")
    guard_parts.append(f"--bridge-state {state_dir}")
    if args.overwrite_utf8:
        guard_parts.append("--overwrite-utf8")
    need_guard_cfg = bool(
        getattr(args, "danger_guard", False)
        or getattr(args, "director_no_edit", False)
        or getattr(args, "usage_line", False)
        or getattr(args, "pause_hook", False)
    )
    if need_guard_cfg:
        guard_parts.append(f"--config {cfg_q}")
    if getattr(args, "danger_guard", False):
        guard_parts.append("--b7-pre-tool")
    if getattr(args, "director_no_edit", False):
        guard_parts.append("--director-no-edit")
    if getattr(args, "usage_line", False):
        guard_parts.append("--usage-line")
    if getattr(args, "pause_hook", False):
        guard_parts.append(f"--pause-hook {q(_COMMON.pause_flag(director_dir or pathlib.Path(args.repo) / 'DIRECTOR'))}")
    guard_cmd = " ".join(guard_parts)
    cfg["agydw-guard"] = {
        "PreToolUse": [
            {
                "matcher": "run_command|read_file|view_file|view_file_outline|view_code_item|list_dir|grep_search|find_by_name|write_file|write_to_file|edit_file|replace_file_content|multi_replace_file_content|send_message|post_message|call_mcp_tool|mcp_.*|run_workflow|manage_task|invoke_subagent|swarm",
                "hooks": [{"type": "command", "command": guard_cmd, "timeout": GUARD_SECONDS}],
            }
        ]
    }

    post_unified_cmd = f"{py} -B -I -X utf8 {bridge} post-tool --audit-log {audit_log} --state-dir {state_dir} --inject-scan"
    session_parts = [f"{py} -B -I -X utf8 {bridge} session-start --resume {resume_path} --state-dir {state_dir} --config {cfg_q}"]
    if getattr(args, "rules_load_log", False):
        session_parts.append(f"--repo {q(args.repo)}")
    session_parts.append("--banner")
    session_cmd = " ".join(session_parts)

    pre_inv_parts = [f"{py} -B -I -X utf8 {bridge} pre-invocation --state-dir {state_dir} --resume {resume_path} --config {cfg_q}",
                     # 5.0.0 KI-017: the user's words in the chat record approve the LOCKED brief (agy_approval.py)
                     f"--brief {brief_path} --tools {tools_q}"]
    if sess_arg:
        pre_inv_parts.append(f"--sessions {q(sess_arg)}")
    if getattr(args, "lang_hook", False):
        pre_inv_parts.append("--lang-hook")
    pre_inv_cmd = " ".join(pre_inv_parts)

    stop_parts = [f"{py} -B -I -X utf8 {bridge} stop-check --resume {resume_path} --repo {q(args.repo)} --state-dir {state_dir}"]
    if getattr(args, "lang_hook", False) or getattr(args, "stop_gate", False) or getattr(args, "round_guard", False):
        stop_parts.append(f"--config {cfg_q}")
    if getattr(args, "lang_hook", False):
        stop_parts.append("--lang-hook")
    if getattr(args, "stop_gate", False):
        stop_parts.append("--stop-gate")
    if getattr(args, "round_guard", False):
        stop_parts.append("--round-guard")
    if sess_arg:
        stop_parts.append(f"--sessions {q(sess_arg)}")
    if args.enforce_resume:
        stop_parts.append("--enforce-resume")
    stop_cmd = " ".join(stop_parts)

    cfg["agydw-audit-and-bridge"] = {
        "SessionStart": [{"type": "command", "command": session_cmd, "timeout": OTHER_SECONDS}],
        "PostToolUse": [
            {"matcher": "*", "hooks": [{"type": "command", "command": post_unified_cmd, "timeout": OTHER_SECONDS}]}
        ],
        "PreInvocation": [{"type": "command", "command": pre_inv_cmd, "timeout": OTHER_SECONDS}],
        "Stop": [{"type": "command", "command": stop_cmd, "timeout": OTHER_SECONDS}],
    }
    return cfg


def build_plugins_config(plugin_parent_dir):
    return {"entries": [{"path": pathlib.Path(plugin_parent_dir).resolve().as_posix()}]}


def fill_placeholders(text, rules_root, repo, director_dir, lang=None):
    out = text.replace("<RULES>", rules_root.as_posix()).replace("<REPO>", repo.as_posix())
    if director_dir:
        out = out.replace("<DIRECTOR>", director_dir.as_posix())
    if isinstance(lang, dict):
        if lang.get("label"):
            out = out.replace("<language.label>", str(lang["label"]))
        if lang.get("user"):
            out = out.replace("<language.user>", str(lang["user"]))
    return out


def _director_state_globs(cfg):
    """DIRECTOR/BRIEF.md and the DIRECTOR state files (GATE_RULES.json director_allow) as runtime.roles
    director_may_write globs, so a registered Director can always write its brief and state (KI-015 / DW6)."""
    try:
        gate = json.loads((pathlib.Path(__file__).resolve().parent / "GATE_RULES.json").read_text(encoding="utf-8-sig"))
        pats = [x for x in gate.get("director_allow") or [] if isinstance(x, str)]
    except (OSError, ValueError):
        pats = []
    if "BRIEF.md" not in pats:
        pats = ["BRIEF.md"] + pats
    base = cfg.get("protect_director") if isinstance(cfg.get("protect_director"), str) and cfg["protect_director"].strip() else None
    root = pathlib.Path(base).as_posix().rstrip("/") if base else "**/DIRECTOR"
    return [f"{root}/{x}" for x in pats]


def _seed_runtime_400(cfg, eff=None, force_seed=False):
    """Non-destructively seed 4.0.0 runtime.roles & runtime.rules_load into director_work.json."""
    rt_blk = cfg.get("runtime")
    if not isinstance(rt_blk, dict):
        rt_blk = {}
        cfg["runtime"] = rt_blk
    changed = False
    need_roles = force_seed or (eff is not None and (getattr(eff, "director_no_edit", False) or getattr(eff, "runtime_guard", False) or getattr(eff, "register_director", None)))
    if need_roles:
        roles = rt_blk.get("roles")
        if not isinstance(roles, dict):
            roles = {
                "director_sessions": [],
                "identity_env": "DW_SESSION_ROLE",
                "director_value": "director",
                "write_tools": ["Write", "Edit", "MultiEdit", "NotebookEdit", "apply_patch"],
                "director_may_write": _director_state_globs(cfg),
            }
            rt_blk["roles"] = roles
            changed = True
        else:
            if "director_sessions" not in roles or not isinstance(roles.get("director_sessions"), list):
                roles["director_sessions"] = []
                changed = True
            for rk, rv in (
                ("identity_env", "DW_SESSION_ROLE"),
                ("director_value", "director"),
                ("write_tools", ["Write", "Edit", "MultiEdit", "NotebookEdit", "apply_patch"]),
                ("director_may_write", _director_state_globs(cfg)),
            ):
                if rk not in roles:
                    roles[rk] = rv
                    changed = True
            # The old seed was [] (Director could not write BRIEF.md, workers cannot start before LOCK: interlock).
            if roles.get("director_may_write") == []:
                roles["director_may_write"] = _director_state_globs(cfg)
                changed = True
        ds_list = list(roles.get("director_sessions") or [])
        for cid in (getattr(eff, "register_director", None) or []):
            cid_s = cid.strip()
            if cid_s and cid_s not in ds_list:
                ds_list.append(cid_s)
        for cid in (getattr(eff, "revoke_session", None) or []):
            cid_s = cid.strip()
            if cid_s in ds_list:
                ds_list.remove(cid_s)
        if ds_list != roles.get("director_sessions"):
            roles["director_sessions"] = ds_list
            changed = True

    need_rl = force_seed or (eff is not None and (getattr(eff, "rules_load_log", False) or getattr(eff, "runtime_guard", False)))
    if need_rl:
        rl = rt_blk.get("rules_load")
        if not isinstance(rl, dict):
            rt_blk["rules_load"] = {
                "log": "rules_load.jsonl",
                "sessions_log": "sessions.jsonl",
                "fields": {"session": "session_id", "agent": "agent_id", "file": "file_path"},
                "expect": [],
            }
            changed = True
        else:
            if not rl.get("log"):
                rl["log"] = "rules_load.jsonl"
                changed = True
            if not rl.get("sessions_log"):
                rl["sessions_log"] = "sessions.jsonl"
                changed = True
    return changed


def _agydw_dict(eff):
    out = {
        "guard_mode": eff.guard_mode,
        "enforce_resume": bool(eff.enforce_resume),
        "overwrite_utf8": bool(eff.overwrite_utf8),
        "beginner": bool(getattr(eff, "beginner", False)),
    }
    for attr in ("lang_hook", "stop_gate", "round_guard", "danger_guard", "usage_line", "pause_hook", "rules_load_log", "director_no_edit", "runtime_guard"):
        out[attr] = bool(getattr(eff, attr, False))
    return out


def plan_director_scaffold(director_dir, rules_root, repo, eff=None):
    d = pathlib.Path(director_dir)
    subdirs = [d / sd for sd in ("orders", "reviews", "research", "evidence", "audit")]
    writes = []
    lang = _read_language_settings(d, rules_root)
    tpl_dir = rules_root / "templates"
    for fname in ("RESUME_STATE.md", "PO_PENDING.md", "DECISION_REGISTER.md", "BRIEF.md"):
        src, dst = tpl_dir / fname, d / fname
        if not dst.exists() and src.is_file():
            content = fill_placeholders(src.read_text(encoding="utf-8-sig"), rules_root, repo, d, lang=lang)
            writes.append((dst, content, f"WRITE {dst.as_posix()} (from {src.name})"))

    ver = read_version(rules_root)
    primary = primary_repo_root(repo)
    static_defaults = {
        ".gitignore": "*\n",
        "INDEX.md": (
            f"# DIRECTOR INDEX\n\n"
            f"- 專案：`{primary.name}`\n"
            f"- 回報語言：{lang['label']}\n"
            "- 接手一句話：讀 `DIRECTOR/INDEX.md`，照它接手，不要重問已確認的需求。\n\n"
            "## 核心紀錄\n"
            "- 初衷卡（需求／規格與確認原文）：`BRIEF.md`\n"
            "- 決策與驗收記錄：`DECISION_REGISTER.md`\n"
            "- 目前進度與下一步：`RESUME_STATE.md`\n"
            "- 使用者待決清單：`PO_PENDING.md`\n"
            "- 派工與交接紀錄：`DIRECTOR_LOG.md`\n"
            "- 總監環境狀態：`DIRECTOR_STATE.md`\n"
            "- 防呆與 Hook 清單：`GUARDS.md`\n"
            "- 進行中工作線：`ACTIVE_WORKSTREAMS.md`\n"
        ),
        "DIRECTOR_OPERATING_RULES.md": (
            f"# 本專案總監作業規則\n\n"
            f"- 規則包版本：{ver}（位置：`{rules_root.as_posix()}`）\n"
            f"- 本專案（`{primary.as_posix()}`）既有 `AGENTS.md` / `GEMINI.md` / `.agent/rules/` 與 PO 指示永遠優先。\n"
            f"- 其餘未列事項照 `{rules_root.as_posix()}/docs/` 01 至 13 執行。\n"
        ),
        "DIRECTOR_STATE.md": (
            f"# DIRECTOR_STATE\n\n"
            f"PROJECT_REPO: {primary.as_posix()}\n"
            f"RULES_PATH: {rules_root.as_posix()}\n"
            f"PENDING_METHOD: ask_question + PO_PENDING.md（圖片或成品對照可選 Artifacts / generative_ui；worker 經總監回報）\n"
            f"STAGE: BOOTSTRAP\n"
        ),
        "ACTIVE_WORKSTREAMS.md": "# ACTIVE_WORKSTREAMS\n\n| 名稱 | 模式 | 狀態 | 工單 | RESUME_STATE | 模型 / Effort | 備註 |\n|---|---|---|---|---|---|---|\n",
        "RISK_REGISTER.md": "# RISK_REGISTER\n\n| ID | 風險 | 影響 | 對策 | 負責人 |\n|---|---|---|---|---|\n",
        "DIRECTOR_LOG.md": "# DIRECTOR_LOG\n\n",
        "GUARDS.md": (
            "# GUARDS\n\n| 機制 | 擁有者 | 中斷影響 | 檢查指令 | 重建指令 |\n|---|---|---|---|---|\n"
            "| Spec Gate + Guard (`spec_gate_hook` + `agy_guard` + `agy_hook_bridge`) | 總監 / PO | 失去初衷卡前阻擋與工具層自動防護 | `python -B -I -X utf8 DIRECTOR/adapters/antigravity/agy_doctor.py --repo <REPO> --probe-hooks` | `python -B -I -X utf8 adapters/antigravity/agy_setup.py --repo <REPO> --apply` |\n"
        ),
        "BASELINE_METRICS.md": "# BASELINE_METRICS\n\n基準尚未量測：請跑 `DIRECTOR/adapters/antigravity/agy_usage.py` 與 `DIRECTOR/tools/memory_size_check.py --kind rules`。\n",
    }
    for fname, content in static_defaults.items():
        dst = d / fname
        if not dst.exists():
            writes.append((dst, content, f"WRITE {dst.as_posix()}"))

    cfg_dst = d / "director_work.json"
    cfg_src = rules_root / "director_work.example.json"
    common_d = git_common_dir(repo)
    if not cfg_dst.exists() and cfg_src.is_file():
        cfg = json.loads(cfg_src.read_text(encoding="utf-8-sig"))
        cfg["protect_director"] = d.as_posix()
        cfg["director_worktree"] = primary.as_posix()
        if common_d is not None:
            cfg["project_git_common_dir"] = common_d.as_posix()
        if eff is not None:
            cfg["mode"] = "beginner" if getattr(eff, "beginner", False) else "general"
            cfg["agydw"] = _agydw_dict(eff)
        _seed_runtime_400(cfg, eff=eff, force_seed=True)
        writes.append((cfg_dst, json.dumps(cfg, indent=2, ensure_ascii=False) + "\n", f"WRITE {cfg_dst.as_posix()}"))
    return subdirs, writes


def plan_director_config_migration(director_dir, repo, eff=None):
    cfg_dst = pathlib.Path(director_dir) / "director_work.json"
    if not cfg_dst.is_file():
        return None
    common_d = git_common_dir(repo)
    try:
        cfg = json.loads(cfg_dst.read_text(encoding="utf-8-sig"))
    except (OSError, ValueError):
        return None
    if not isinstance(cfg, dict):
        return None
    changed_fields = []
    if common_d is not None and (not isinstance(cfg.get("project_git_common_dir"), str) or not cfg["project_git_common_dir"].strip()):
        cfg["project_git_common_dir"] = common_d.as_posix()
        changed_fields.append("project_git_common_dir")
    if not isinstance(cfg.get("director_worktree"), str) or not cfg["director_worktree"].strip():
        cfg["director_worktree"] = primary_repo_root(repo).as_posix()
        changed_fields.append("director_worktree")
    if eff is not None:
        want_mode = "beginner" if getattr(eff, "beginner", False) else "general"
        if cfg.get("mode") != want_mode:
            cfg["mode"] = want_mode
            changed_fields.append("mode")
        agydw_cur = cfg.get("agydw") if isinstance(cfg.get("agydw"), dict) else {}
        agydw_next = dict(agydw_cur)
        agydw_next.update(_agydw_dict(eff))
        if agydw_next != cfg.get("agydw"):
            cfg["agydw"] = agydw_next
            changed_fields.append("agydw")
    if _seed_runtime_400(cfg, eff=eff, force_seed=False):
        changed_fields.append("runtime")
    if not changed_fields:
        return None
    return cfg_dst, json.dumps(cfg, indent=2, ensure_ascii=False) + "\n", f"MIGRATE {cfg_dst.as_posix()} (+{', '.join(changed_fields)})"


def plan_director_state_migration(director_dir, rules_root):
    st_dst = pathlib.Path(director_dir) / "DIRECTOR_STATE.md"
    if not st_dst.is_file():
        return None
    txt = st_dst.read_text(encoding="utf-8-sig", errors="replace")
    want = pathlib.Path(rules_root).resolve().as_posix()
    m = re.search(r"^([ \t]*RULES_PATH[ \t]*:[ \t]*)(.+)$", txt, re.M)
    if not m or m.group(2).strip() == want:
        return None
    new_txt = txt[:m.start(2)] + want + txt[m.end(2):]
    return st_dst, new_txt, f"MIGRATE {st_dst.as_posix()} (RULES_PATH)"


def plan_director_index_migration(director_dir, rules_root):
    idx_dst = pathlib.Path(director_dir) / "INDEX.md"
    if not idx_dst.is_file():
        return None
    txt = idx_dst.read_text(encoding="utf-8-sig", errors="replace").replace("\r\n", "\n")
    if re.search(r"回報語言|Report language", txt, re.I):
        return None
    lang = _read_language_settings(director_dir, rules_root)
    line = f"- 回報語言：{lang['label']}"
    m = re.search(r"^(-[ \t]*專案：[^\n]*)$", txt, re.M)
    if m:
        new_txt = txt[:m.end(1)] + "\n" + line + txt[m.end(1):]
    else:
        new_txt = line + "\n" + txt
    return idx_dst, new_txt, f"MIGRATE {idx_dst.as_posix()} (+回報語言)"


def plan_shared_agents_md(agents_path, shared_section_text):
    """Prepend or update DW shared section at top of `<REPO>/AGENTS.md` without deleting existing project content."""
    if not agents_path.is_file():
        return shared_section_text
    existing = agents_path.read_text(encoding="utf-8-sig", errors="replace").replace("\r\n", "\n")
    dw_pat = re.compile(
        r"(?:<!--[^>]*?templates/AGENTS\.md[^>]*?-->\s*\n)?##\s+總監制（Director mode）\b.*?(?=\n##\s+(?!總監制)|\Z)",
        re.S,
    )
    if dw_pat.search(existing):
        updated = dw_pat.sub(shared_section_text.rstrip("\n"), existing, count=1)
        return updated if updated.endswith("\n") else updated + "\n"
    sep = "\n" if existing.strip() else ""
    return shared_section_text.rstrip("\n") + "\n" + sep + existing.lstrip("\n")


def with_users_hooks(entries, old):
    """The new ENTRIES of one event and the hooks in OLD that are not this package's: what the user put into one of our groups stays."""
    kept = []
    for entry in old if isinstance(old, list) else ():
        if isinstance(entry, dict) and isinstance(entry.get("hooks"), list):
            own = [h for h in entry["hooks"] if not OUR_HOOKS.search(json.dumps(h))]
            kept += [dict(entry, hooks=own)] if own else []
        elif not OUR_HOOKS.search(json.dumps(entry)):
            kept.append(entry)
    return json.loads(json.dumps(entries)) + kept


def merge_hooks_config(hooks_file, hooks_obj, re_enable=False, drop_groups=()):
    try:
        existing = json.loads(hooks_file.read_text(encoding="utf-8-sig"))
    except (OSError, ValueError) as exc:
        raise ValueError(f"cannot parse existing {hooks_file.as_posix()}: {exc}") from exc
    if not isinstance(existing, dict):
        raise ValueError(f"existing {hooks_file.as_posix()} must be a JSON object")
    if "hooks" in existing and isinstance(existing.get("hooks"), dict) and "agydw-guard" not in existing and "agydw-spec-gate" not in existing:
        raise ValueError(f"existing {hooks_file.as_posix()} uses Claude-style 'hooks' wrapper; pass --force")
    managed = set(hooks_obj.keys()) | set(drop_groups)
    preserved = [k for k in existing if k not in managed]
    merged = dict(existing)
    for dk in drop_groups:
        if dk not in hooks_obj:
            merged.pop(dk, None)
    for k, v in hooks_obj.items():
        old_grp = existing.get(k)
        grp = dict(old_grp) if isinstance(old_grp, dict) else {}
        if re_enable:
            grp.pop("enabled", None)
        elif isinstance(old_grp, dict) and old_grp.get("enabled") is False:
            grp["enabled"] = False
        for hk_k, hk_v in v.items():
            grp[hk_k] = with_users_hooks(hk_v, grp.get(hk_k))
        merged[k] = grp
    return merged, len(preserved), (merged != existing)


def _is_dw_plugin_entry(ep, old_rules_roots):
    for cand in (ep / "director-work" / "plugin.json", ep / "plugin.json"):
        if cand.is_file():
            try:
                if json.loads(cand.read_text(encoding="utf-8-sig")).get("name") == "director-work":
                    return True
            except (OSError, ValueError):
                pass
    ep_key = _norm_path_key(ep)
    for old_r in old_rules_roots:
        if not old_r:
            continue
        op = pathlib.Path(old_r)
        for psub in (op / "plugin", op / "plugin" / "director-work", op / "adapters" / "antigravity" / "plugin"):
            if ep_key == _norm_path_key(psub):
                return True
    return ep.name == "director-work"


def merge_plugins_config(plugins_file, plugin_parent, repo_path, old_rules_roots=()):
    try:
        existing = json.loads(plugins_file.read_text(encoding="utf-8-sig"))
    except (OSError, ValueError) as exc:
        raise ValueError(f"cannot parse existing {plugins_file.as_posix()}: {exc}") from exc
    if not isinstance(existing, dict) or not isinstance(existing.get("entries", []), list):
        raise ValueError(f"existing {plugins_file.as_posix()} must have an 'entries' array")
    target_str = pathlib.Path(plugin_parent).resolve().as_posix()
    new_entries, preserved, replaced_dw = [], 0, False
    for ent in existing.get("entries", []):
        if isinstance(ent, dict) and isinstance(ent.get("path"), str):
            ep = pathlib.Path(ent["path"])
            if not ep.is_absolute():
                ep = (pathlib.Path(repo_path) / ep).resolve()
            excl = ent.get("exclude") if isinstance(ent.get("exclude"), list) else []
            if "director-work" not in excl and _is_dw_plugin_entry(ep, old_rules_roots):
                if not replaced_dw:
                    upd = dict(ent)
                    upd["path"] = target_str
                    new_entries.append(upd)
                    replaced_dw = True
                continue
        new_entries.append(ent)
        preserved += 1
    if not replaced_dw:
        new_entries.append({"path": target_str})
    merged = dict(existing, entries=new_entries)
    return merged, preserved, (merged != existing), replaced_dw


def validate_target_path_types(repo, director_dir, dir_active, sessions_path, excl, plugin_parent, install_rules):
    rp = pathlib.Path(repo)
    agents_dir = rp / ".agents"
    if agents_dir.exists() and not agents_dir.is_dir():
        return f"path conflict: {agents_dir.as_posix()} exists and is not a directory"
    for fp in (agents_dir / "hooks.json", agents_dir / "plugins.json" if plugin_parent.is_dir() else None):
        if fp is not None and fp.exists() and fp.is_dir():
            return f"path conflict: {fp.as_posix()} exists as a directory"
    if install_rules:
        ag_dir = rp / ".agent"
        ar_dir = ag_dir / "rules"
        rf = ar_dir / "director-work.md"
        for dp in (ag_dir, ar_dir):
            if dp.exists() and not dp.is_dir():
                return f"path conflict: {dp.as_posix()} exists and is not a directory"
        if rf.exists() and rf.is_dir():
            return f"path conflict: {rf.as_posix()} exists as a directory"
    if excl is not None:
        if excl.parent.exists() and not excl.parent.is_dir():
            return f"path conflict: {excl.parent.as_posix()} is not a directory"
        if excl.exists() and excl.is_dir():
            return f"path conflict: {excl.as_posix()} is a directory"
    if dir_active:
        d = pathlib.Path(director_dir)
        if d.exists() and not d.is_dir():
            return f"path conflict: {d.as_posix()} is not a directory"
        for sd in ("orders", "reviews", "research", "evidence", "audit", "tools", "adapters"):
            sub = d / sd
            if sub.exists() and not sub.is_dir():
                return f"path conflict: {sub.as_posix()} is not a directory"
        for fn in (SETUP_STATE_NAME, "director_work.json", "DIRECTOR_STATE.md", "RESUME_STATE.md", "INDEX.md"):
            fp = d / fn
            if fp.exists() and fp.is_dir():
                return f"path conflict: {fp.as_posix()} is a directory"
    if sessions_path:
        sp = pathlib.Path(sessions_path)
        if sp.parent.exists() and not sp.parent.is_dir():
            return f"path conflict: {sp.parent.as_posix()} is not a directory"
        if sp.exists() and sp.is_dir():
            return f"path conflict: {sp.as_posix()} is a directory"
    return None


def _norm_opt_path(val, base_dir=None):
    if not val:
        return None
    s = os.path.expanduser(str(val).strip())
    p = pathlib.Path(s)
    if not p.is_absolute() and base_dir is not None:
        p = pathlib.Path(base_dir) / p
    try:
        return p.resolve().as_posix()
    except (OSError, ValueError):
        return p.as_posix() if hasattr(p, "as_posix") else s.replace("\\", "/")


USER_SNIPPET_PARTS = ("all", "statusline", "hooks")


def _user_gemini_paths(home=None):
    """User-level Antigravity files: (~/.gemini/config/hooks.json, ~/.gemini/antigravity-cli/settings.json)."""
    h = pathlib.Path(home) if home else pathlib.Path(os.path.expanduser("~"))
    g = h / ".gemini"
    return g / "config" / "hooks.json", g / "antigravity-cli" / "settings.json"


def _commands_in(obj):
    out = []
    if isinstance(obj, dict):
        for k, v in obj.items():
            if k == "command" and isinstance(v, str):
                out.append(v)
            else:
                out.extend(_commands_in(v))
    elif isinstance(obj, list):
        for v in obj:
            out.extend(_commands_in(v))
    return out


def _mentions_path(text, path_like):
    want = pathlib.Path(path_like).resolve().as_posix()
    hay = str(text or "").replace("\\", "/")
    if os.name == "nt":
        return want.lower() in hay.lower()
    return want in hay


def _read_json_obj(path):
    """(obj, error). Missing file -> ({}, None); unreadable / not a JSON object -> (None, reason)."""
    if not path.exists():
        return {}, None
    if not path.is_file():
        return None, f"{path.as_posix()} is not a file"
    try:
        obj = json.loads(path.read_text(encoding="utf-8-sig"))
    except (OSError, ValueError) as exc:
        return None, f"cannot parse {path.as_posix()} ({type(exc).__name__}); not touched"
    if not isinstance(obj, dict):
        return None, f"{path.as_posix()} is not a JSON object; not touched"
    return obj, None


def _backup_exact(path, stamp):
    """Copy `path` byte for byte to `<name>.agydw-<stamp>.bak` (exclusive create, fsync, re-read compare)."""
    data = path.read_bytes()
    bak = path.with_name(f"{path.name}.agydw-{stamp}.bak")
    n = 0
    while bak.exists():
        n += 1
        bak = path.with_name(f"{path.name}.agydw-{stamp}-{n}.bak")
    with open(bak, "xb") as fh:
        fh.write(data)
        fh.flush()
        os.fsync(fh.fileno())
    if bak.read_bytes() != data:
        raise OSError(f"backup {bak.as_posix()} does not match {path.as_posix()}")
    return bak


def plan_user_snippet(hooks_obj, cli_status, director_dir, cfg_path, parts="all", home=None):
    """Plan the user-level merge. Only this package's entries for THIS project change; everything else stays.

    Returns (plans, skipped, error). plans: [(path, before_obj, after_obj, managed_keys)];
    skipped: [(part, reason)]; error: reason string when a file cannot be read safely (nothing is written then).
    """
    hooks_path, settings_path = _user_gemini_paths(home)
    plans, skipped = [], []
    if parts in ("all", "hooks"):
        cur, err = _read_json_obj(hooks_path)
        if err:
            return [], [], err
        if isinstance(cur.get("hooks"), dict) and not any(k.startswith("agydw-") for k in cur):
            return [], [], f"{hooks_path.as_posix()} uses a Claude-style 'hooks' wrapper; not touched"
        clash = []
        for k in hooks_obj:
            old = cur.get(k)
            if old is None:
                continue
            if not isinstance(old, dict) or not any(_mentions_path(c, director_dir) for c in _commands_in(old)):
                clash.append(k)
        if clash:
            skipped.append(("hooks", f"{hooks_path.as_posix()} already has {', '.join(clash)} for another project or edited by the user; left as is"))
        else:
            new = dict(cur)
            for k, v in hooks_obj.items():
                old = cur.get(k)
                grp = dict(old) if isinstance(old, dict) else {}
                for hk, hv in v.items():
                    grp[hk] = with_users_hooks(hv, grp.get(hk))
                new[k] = grp
            plans.append((hooks_path, cur, new, tuple(hooks_obj.keys())))
    if parts in ("all", "statusline"):
        cur, err = _read_json_obj(settings_path)
        if err:
            return [], [], err
        old = cur.get("statusLine")
        old_cmd = " ".join(_commands_in(old)) if old is not None else ""
        ours = "agy_usage.py" in old_cmd and "--record-statusline" in old_cmd
        if old is not None and not ours:
            skipped.append(("statusLine", f"{settings_path.as_posix()} already has the user's own statusLine; left as is"))
        elif old is not None and not _mentions_path(old_cmd, cfg_path):
            skipped.append(("statusLine", f"{settings_path.as_posix()} statusLine records quota for another project; left as is"))
        else:
            new = dict(cur)
            new["statusLine"] = json.loads(json.dumps(cli_status["statusLine"]))
            plans.append((settings_path, cur, new, ("statusLine",)))
    return plans, skipped, None


def apply_user_snippet(hooks_obj, cli_status, director_dir, cfg_path, parts="all", apply=False, home=None, stamp=None):
    """--apply-user-snippet: back up, merge only this package's entries, re-read and verify. Returns exit code."""
    plans, skipped, err = plan_user_snippet(hooks_obj, cli_status, director_dir, cfg_path, parts=parts, home=home)
    if err:
        print(f"AGY_USER_SNIPPET: FAILED reason={err}")
        return 1
    for part, why in skipped:
        print(f"AGY_USER_SNIPPET: SKIPPED part={part} reason={why}")
    todo = [p for p in plans if p[1] != p[2]]
    if not apply:
        for path, before, after, _keys in plans:
            verb = "OK" if before == after else ("MERGE" if path.exists() else "WRITE")
            print(f"AGY_USER_SNIPPET: PLAN {verb} {path.as_posix()}")
        print(f"AGY_USER_SNIPPET: DRY_RUN changes={len(todo)} skipped={len(skipped)} (add --apply to write; a backup is made first)")
        return 0
    stamp = stamp or datetime.datetime.now().strftime("%Y%m%d-%H%M%S-%f")
    backups = []
    try:
        for path, _before, _after, _keys in todo:
            if path.exists():
                backups.append(_backup_exact(path, stamp))
    except OSError as exc:
        print(f"AGY_USER_SNIPPET: FAILED reason=backup failed ({exc}); nothing written")
        return 1
    done = []
    for path, before, after, keys in todo:
        try:
            path.parent.mkdir(parents=True, exist_ok=True)
            _COMMON.write_json_atomic(path, after)
            reread = json.loads(path.read_text(encoding="utf-8-sig"))
        except (OSError, ValueError) as exc:
            print(f"AGY_USER_SNIPPET: FAILED reason=write/re-read of {path.as_posix()} failed ({type(exc).__name__}: {exc})")
            return 1
        others_same = {k: v for k, v in reread.items() if k not in keys} == {k: v for k, v in before.items() if k not in keys}
        ours_same = all(reread.get(k) == after.get(k) for k in keys)
        if not (others_same and ours_same):
            print(f"AGY_USER_SNIPPET: FAILED reason=re-read of {path.as_posix()} does not match the plan (backup kept)")
            return 1
        done.append(path)
        print(f"AGY_USER_SNIPPET: WROTE {path.as_posix()} keys={','.join(keys)}")
    bk = ";".join(b.as_posix() for b in backups) or "none"
    print(f"AGY_USER_SNIPPET: APPLIED backup={bk} changed={len(done)} skipped={len(skipped)}")
    return 0


def go_back(old, repo, director, apply):
    """6.0.0 (KI-422): this project uses the version in the rules folder OLD again. Its own agy_setup.py writes the tools and hooks (the
    options are kept in the project), so every hook names a program that version has. The lasting yeses are stopped first, as the base
    rollback does: that version has no such thing. Nothing of the project is deleted; the same line again finishes one that was cut off."""
    setup = old / "adapters" / "antigravity" / "agy_setup.py"
    if not setup.is_file() or old == HERE.parent.parent:
        print(f"AGY_SETUP: FAIL --back-to needs the rules folder of the older version: {old.as_posix()}", file=sys.stderr)
        return 1
    consent = _COMMON.load_base_tool("consent", here=HERE, prefix="_agy_setup_")
    lasting = consent.stop_lasting([director, repo], (old / "VERSION").read_text(encoding="utf-8-sig").strip(), write=apply)
    if lasting:
        print(f"~ {'STOPPED' if apply else 'WOULD_STOP'} {len(lasting)} 條長期同意（紀錄都在）：{'、'.join(lasting)}")
    words = [sys.executable, "-I", "-X", "utf8", str(setup), "--repo", str(repo), "--director", str(director), "--rules", str(old), *(["--apply"] if apply else [])]
    hooks_file = repo / ".agents" / "hooks.json"
    before, _ = _read_json_obj(hooks_file)
    code = subprocess.run(words, stdin=subprocess.DEVNULL).returncode
    after, _ = _read_json_obj(hooks_file)
    if apply and before and after:  # the older setup writes our groups anew, without what the user had put into them
        groups = {g: {e: x + [h for h in with_users_hooks([], before[g].get(e)) if h not in x] if isinstance(x, list) else x for e, x in v.items()}
                  for g, v in after.items() if isinstance(v, dict) and isinstance(before.get(g), dict) and g.startswith("agydw-")}
        if any(after[g] != v for g, v in groups.items()):
            _COMMON.write_json_atomic(hooks_file, {**after, **groups})
            print(f"KEPT 使用者自己加的掛鉤：{hooks_file.as_posix()}")
    return code


def earlier_rules(director, now=None):
    """[{"version", "rules_root"}] of the versions this project had before, the last one first, from the state setup keeps. NOW: the
    version and rules folder being installed, which then is not one of them."""
    state, _ = _read_json_obj(pathlib.Path(director) / SETUP_STATE_NAME)
    rows = [state or {}, *((state or {}).get("earlier") or [])]
    rows = [{k: r[k] for k in ("version", "rules_root")} for r in rows if isinstance(r, dict) and all(isinstance(r.get(k), str) for k in ("version", "rules_root"))]
    return [r for k, r in enumerate(rows) if r not in rows[:k] and r["version"] != (now or {}).get("version")][:5]


def rollback(words):
    """`agy_setup.py rollback --to DIRECTOR --version VERSION [--execute]` (6.0.0 KI-422): the line an upgrade prints (VARIANT.json
    rollback_command). It finds the rules folder that version was installed from and does what --back-to does."""
    ap = argparse.ArgumentParser(prog="agy_setup.py rollback", description=rollback.__doc__)
    ap.add_argument("--to", required=True, help="the DIRECTOR folder")
    ap.add_argument("--version", required=True)
    ap.add_argument("--execute", action="store_true")
    a = ap.parse_args(words)
    director = pathlib.Path(a.to).resolve()
    repo = pathlib.Path(director_owner_info(director)["project_repo"] or director.parent).resolve()
    rows = [r for r in earlier_rules(director) if r["version"] == a.version]
    for row in rows:
        folder = pathlib.Path(row["rules_root"])
        if _is_valid_rules_root(folder) and read_version(folder) == a.version:
            code = go_back(folder.resolve(), repo, director, a.execute)
            print(f"ROLLBACK: {'FAIL' if code else 'DONE' if a.execute else 'DRY_RUN'} version={a.version} from={folder.as_posix()}")
            return code
    was = f"（原本的 {rows[0]['rules_root']} 現在不是那一版）" if rows else ""
    top = HERE.parent.parent.as_posix()
    print(f"ROLLBACK: FAIL 找不到 {a.version} 的規則包資料夾{was}，什麼都沒改。總監先拿到那一版（規則包是 git 庫時："
          f"git -C <規則包> worktree add <新資料夾> v{a.version}），再跑：python -B -I -X utf8 \"{top}/adapters/antigravity/agy_setup.py\" "
          f"--repo \"{repo.as_posix()}\" --director \"{director.as_posix()}\" --back-to <新資料夾> --apply", file=sys.stderr)
    return 1


def main(argv=None):
    if hasattr(sys.stdout, "reconfigure"):
        sys.stdout.reconfigure(encoding="utf-8")
    argv_list = list(argv) if argv is not None else sys.argv[1:]
    if argv_list[:1] == ["rollback"]:
        return rollback(argv_list[1:])
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--repo", required=True, help="target project git repository")
    ap.add_argument("--director", help="DIRECTOR folder path (default: <PRIMARY_REPO>/DIRECTOR)")
    ap.add_argument("--rules", default=str(HERE.parent.parent), help="path to agy-DIRECTOR-WORKER rules repo")
    ap.add_argument("--plugin", help="override plugin parent directory")
    ap.add_argument("--guard-mode", choices=("remind", "ask", "block"), default="remind")
    ap.add_argument("--profile", choices=("worker", "director"), default="worker")
    ap.add_argument("--beginner", action="store_true", help="beginner mode: keep agydw-spec-gate and agydw-guard --hard-only (relax remind/ask)")
    ap.add_argument("--general", dest="beginner", action="store_false", help="general mode: restore full agydw-guard reminders/asks after --beginner")
    ap.add_argument("--register-director", "--director-session", dest="register_director", action="append", default=[])
    ap.add_argument("--revoke-session", action="append", default=[])
    ap.add_argument("--sessions")
    ap.add_argument("--protect", action="append", default=[])
    ap.add_argument("--audit-log")
    ap.add_argument("--resume-file")
    ap.add_argument("--bridge-state")
    ap.add_argument("--enforce-resume", action=argparse.BooleanOptionalAction, default=False)
    ap.add_argument("--overwrite-utf8", action=argparse.BooleanOptionalAction, default=False)
    ap.add_argument("--init-director", action="store_true")
    ap.add_argument("--no-copy-tools", dest="no_copy_tools", action="store_true", default=False)
    ap.add_argument("--copy-tools", dest="no_copy_tools", action="store_false")
    ap.add_argument("--exclude-agents", action=argparse.BooleanOptionalAction, default=True)
    ap.add_argument("--rules-file", dest="install_rules", action="store_true", default=True)
    ap.add_argument("--no-rules", dest="install_rules", action="store_false")
    ap.add_argument("--split-agents-md", action=argparse.BooleanOptionalAction, default=False,
                    help="N10 multi-platform mode: write shared DW section to <REPO>/AGENTS.md and slim @../../AGENTS.md in .agent/rules/director-work.md")
    ap.add_argument("--lang-hook", action=argparse.BooleanOptionalAction, default=False, help="4.0.0 P-LANG: enable PreInvocation prompt remind + Stop lang_check")
    ap.add_argument("--stop-gate", action=argparse.BooleanOptionalAction, default=False, help="4.0.0 N13/N16/N17: enable Stop stop_gate check")
    ap.add_argument("--round-guard", action=argparse.BooleanOptionalAction, default=False, help="4.0.0 R-05: enable Stop round_check --across check")
    ap.add_argument("--danger-guard", action=argparse.BooleanOptionalAction, default=False, help="4.0.0 N7: enable PreToolUse D01-D06 hook_guard checks")
    ap.add_argument("--usage-line", action=argparse.BooleanOptionalAction, default=False, help="4.0.0 N3: enable PreToolUse usage_line warn/stop checks")
    ap.add_argument("--pause-hook", action=argparse.BooleanOptionalAction, default=False, help="4.0.0 N1: enable PreToolUse pause_ctl PAUSE flag check")
    ap.add_argument("--rules-load-log", action=argparse.BooleanOptionalAction, default=False, help="4.0.0 N11: enable SessionStart rules_load logging via doctor.py")
    ap.add_argument("--director-no-edit", action=argparse.BooleanOptionalAction, default=False, help="4.0.0 DW6: block file writes in director sessions")
    ap.add_argument("--runtime-guard", action=argparse.BooleanOptionalAction, default=False, help="4.0.0: enable full runtime guards (in --beginner: only lang/stop/rules-load logs, keeps --hard-only)")
    ap.add_argument("--user-snippet", action="store_true", help="print user-level ~/.gemini/config/hooks.json & CLI statusLine snippets without modifying home files")
    ap.add_argument("--apply-user-snippet", nargs="?", const="all", choices=USER_SNIPPET_PARTS, default=None,
                    help="after the PO agreed in chat: with --apply, back up and merge this package's user-level entries into "
                         "~/.gemini/ (all | statusline | hooks; default all), re-read to verify, print AGY_USER_SNIPPET: APPLIED backup=...")
    ap.add_argument("--back-to", metavar="FOLDER", help="6.0.0: go back to the older version whose rules folder this is: its own setup writes the hooks and tools again")
    ap.add_argument("--enable", action="store_true")
    ap.add_argument("--force", action="store_true")
    ap.add_argument("--apply", action="store_true")
    try:
        a = ap.parse_args(argv_list)
    except SystemExit as stop:
        return 0 if stop.code in (0, None) else 2

    explicit_rules = _flag_passed(argv_list, "--rules")
    repo = pathlib.Path(a.repo).resolve()
    if not repo.is_dir():
        print(f"AGY_SETUP: FAIL repo directory not found: {repo}", file=sys.stderr)
        return 2
    rules_root, rules_err = resolve_rules_root(a.rules, explicit_rules)
    if rules_err:
        print(f"AGY_SETUP: FAIL {rules_err}", file=sys.stderr)
        return 1

    director_dir = pathlib.Path(_norm_opt_path(a.director, base_dir=repo) if a.director else default_director_dir(repo)).resolve()
    own_ok, owner_desc = director_matches_repo(director_dir, repo)
    if not own_ok:
        print(f"AGY_SETUP: FAIL director {director_dir.as_posix()} belongs to {owner_desc}; pass project-specific --director", file=sys.stderr)
        return 1
    if director_dir.parent.exists() and not director_dir.parent.is_dir():
        print(f"AGY_SETUP: FAIL path conflict: {director_dir.parent.as_posix()} is not a directory", file=sys.stderr)
        return 1

    if a.back_to:
        return go_back(pathlib.Path(a.back_to).resolve(), repo, director_dir, a.apply)

    def run_setup_pipeline():
        dir_active = bool(a.director or a.init_director or director_dir.is_dir())
        agents_dir = repo / ".agents"
        hooks_file = agents_dir / "hooks.json"
        plugins_file = agents_dir / "plugins.json"

        saved_opts = load_persisted_options(director_dir, hooks_file, repo, dir_active)
        eff = resolve_effective_args(a, argv_list, saved_opts)
        eff.audit_log = _norm_opt_path(eff.audit_log, base_dir=repo)
        eff.resume_file = _norm_opt_path(eff.resume_file, base_dir=repo)
        eff.bridge_state = _norm_opt_path(eff.bridge_state, base_dir=repo)
        eff.sessions = _norm_opt_path(eff.sessions, base_dir=repo)
        eff.protect = [p for p in (_norm_opt_path(x, base_dir=repo) for x in (eff.protect or [])) if p]

        old_info = director_owner_info(director_dir)
        old_rules_roots = [old_info.get("rules_path")]
        src_adapter = rules_root / "adapters" / "antigravity"
        has_existing_copy = (director_dir / "tools").is_dir() or (director_dir / "adapters" / "antigravity").is_dir()
        explicit_copy = _flag_passed(argv_list, "--copy-tools")
        should_sync_tools = (not eff.no_copy_tools) and dir_active and (a.init_director or has_existing_copy or explicit_copy) and (
            _norm_path_key(rules_root / "tools") != _norm_path_key(director_dir / "tools")
        )
        use_copied_tools = (not eff.no_copy_tools) and (should_sync_tools or has_existing_copy)
        active_tools_dir = (director_dir / "tools") if use_copied_tools else (rules_root / "tools")
        active_adapter_dir = (director_dir / "adapters" / "antigravity") if use_copied_tools else src_adapter
        plugin_parent = pathlib.Path(_norm_opt_path(a.plugin, base_dir=repo)).resolve() if a.plugin else (active_adapter_dir / "plugin")

        sessions_path = pathlib.Path(eff.sessions).resolve() if eff.sessions else (director_dir / ".sessions.json" if dir_active else None)
        protected_globs_dirs = ([director_dir] if dir_active else []) + [pathlib.Path(x) for x in (eff.protect or [])]
        excl = git_exclude_file(repo)

        path_err = validate_target_path_types(repo, director_dir, dir_active, sessions_path, excl, plugin_parent, eff.install_rules)
        if path_err:
            print(f"AGY_SETUP: FAIL {path_err}", file=sys.stderr)
            return 1

        sessions_obj, sessions_changed = (None, False)
        if sessions_path:
            try:
                sessions_obj, sessions_changed = build_sessions_config(
                    sessions_path, a.register_director, a.revoke_session, protected_globs_dirs
                )
            except ValueError as exc:
                print(f"AGY_SETUP: FAIL {exc}", file=sys.stderr)
                return 1

        want_excludes = BASE_LOCAL_EXCLUDES + (AGENTS_LOCAL_EXCLUDES if eff.exclude_agents else ())
        excl_missing, excl_existing = [], ""
        if excl is not None:
            excl_existing = excl.read_text(encoding="utf-8", errors="replace") if excl.is_file() else ""
            have = {line.strip() for line in excl_existing.splitlines()}
            excl_missing = [item for item in want_excludes
                            if not {item, item.rstrip("/"), item.lstrip("/"), item.strip("/")} & have]

        scaffold_dirs, scaffold_writes = ([], [])
        if a.init_director:
            scaffold_dirs, scaffold_writes = plan_director_scaffold(director_dir, rules_root, repo, eff=eff)
        elif (director_dir.is_dir() and not (director_dir / ".gitignore").exists()
              and _norm_path_key(director_dir) == _norm_path_key(default_director_dir(repo))):
            # 5.0.0 (KI-095 sync, base bootstrap_repo): .git/info/exclude stays on this computer only; a project DIRECTOR/
            # made before (or copied back after a fresh clone) also gets DIRECTOR/.gitignore with `*`, so the folder is
            # out of git before setup runs again. An existing DIRECTOR/.gitignore is left as it is.
            own = director_dir / ".gitignore"
            scaffold_writes = [(own, "*\n", f"WRITE {own.as_posix()} (`*`: the folder ignores itself after a fresh clone too)")]
        migration_plan = plan_director_config_migration(director_dir, repo, eff=eff) if dir_active else None
        state_mig_plan = plan_director_state_migration(director_dir, rules_root) if dir_active else None
        index_mig_plan = plan_director_index_migration(director_dir, rules_root) if dir_active else None

        hooks_obj = build_hooks_config(eff, active_adapter_dir, active_tools_dir, director_dir if dir_active else None)
        drop_grps = ()
        if not hooks_file.exists() or a.force:
            hooks_write_data, hooks_should_write, hooks_action = hooks_obj, True, f"WRITE {hooks_file.as_posix()}"
        else:
            try:
                hooks_write_data, n_pres, chg = merge_hooks_config(hooks_file, hooks_obj, re_enable=bool(a.enable), drop_groups=drop_grps)
            except ValueError as exc:
                print(f"AGY_SETUP: FAIL {exc}", file=sys.stderr)
                return 1
            hooks_should_write = chg
            hooks_action = f"{'MERGE' if chg else 'OK'} {hooks_file.as_posix()} (preserved {n_pres} group(s))"

        plugins_obj = build_plugins_config(plugin_parent)
        if not plugins_file.exists() or a.force:
            plugins_write_data, plugins_should_write, plugins_action = plugins_obj, True, f"WRITE {plugins_file.as_posix()} -> {plugin_parent.as_posix()}"
        else:
            try:
                plugins_write_data, n_ent, p_chg, rep_dw = merge_plugins_config(plugins_file, plugin_parent, repo, old_rules_roots)
            except ValueError as exc:
                print(f"AGY_SETUP: FAIL {exc}", file=sys.stderr)
                return 1
            plugins_should_write = p_chg
            verb = "UPGRADE" if rep_dw else ("MERGE" if p_chg else "OK")
            plugins_action = f"{verb} {plugins_file.as_posix()} -> {plugin_parent.as_posix()} (preserved {n_ent} entry/entries)"

        actions, notes = [], []
        if not a.director:
            primary = primary_repo_root(repo)
            old_outside = list(primary.parent.glob(f"DIRECTOR-{primary.name}*"))
            if old_outside and not director_dir.is_dir():
                notes.append(f"NOTE legacy outside folder found ({old_outside[0].as_posix()}); 3.0.0 uses in-repo {director_dir.as_posix()} (copy/archive old records if continuing)")

        if excl is not None and excl_missing:
            actions.append(f"APPEND {excl.as_posix()}: {', '.join(excl_missing)}")
            if a.apply:
                excl.parent.mkdir(parents=True, exist_ok=True)
                prefix = "" if (not excl_existing or excl_existing.endswith("\n")) else "\n"
                with open(excl, "a", encoding="utf-8", newline="\n") as fh:
                    fh.write(prefix + "\n".join(excl_missing) + "\n")
        elif excl is None:
            actions.append(f"NOTE {repo.as_posix()} is not a git repo; skipped .git/info/exclude")

        for sd in scaffold_dirs:
            if not sd.is_dir():
                actions.append(f"CREATE dir {sd.as_posix()}")
                if a.apply:
                    sd.mkdir(parents=True, exist_ok=True)
        for dst, content, label in scaffold_writes:
            actions.append(label)
            if a.apply and dst.name == ".gitignore":
                _ensure_gitignore(dst.parent, content.splitlines())  # C4V A4: the base writer
            elif a.apply:
                _COMMON.write_text_atomic(dst, content)
        for plan in (migration_plan, state_mig_plan, index_mig_plan):
            if plan is not None:
                m_dst, m_txt, m_lbl = plan
                actions.append(m_lbl)
                if a.apply:
                    _COMMON.write_text_atomic(m_dst, m_txt)

        if eff.install_rules:
            rules_sync = _COMMON.load_sibling(HERE, "agy_rules_sync", prefix="_agy_setup_")
            lang = _read_language_settings(director_dir if dir_active else None, rules_root)
            rules_dst = repo / ".agent" / "rules" / "director-work.md"
            agents_dst = repo / "AGENTS.md"
            base_tpl = rules_root / "templates" / "AGENTS.md"
            use_split = bool(getattr(eff, "split_agents_md", False))
            if not use_split and not _flag_passed(argv_list, "--no-split-agents-md") and agents_dst.is_file():
                if "## 總監制（Director mode）" in agents_dst.read_text(encoding="utf-8-sig", errors="replace"):
                    use_split = True
            if use_split and base_tpl.is_file():
                base_txt = rules_sync.read_text(base_tpl)
                shared_sec = rules_sync.fill_rule_placeholders(
                    rules_sync.render_shared_agents_section(base_txt),
                    rules_root, repo, director_dir,
                    lang_user=lang["user"], lang_label=lang["label"],
                )
                want_agents = plan_shared_agents_md(agents_dst, shared_sec)
                cur_agents = agents_dst.read_text(encoding="utf-8-sig", errors="replace").replace("\r\n", "\n") if agents_dst.is_file() else None
                if cur_agents != want_agents:
                    actions.append(f"{'UPDATE' if cur_agents is not None else 'WRITE'} {agents_dst.as_posix()}")
                    if a.apply:
                        _COMMON.write_text_atomic(agents_dst, want_agents)
                else:
                    actions.append(f"OK {agents_dst.as_posix()}")
                want_rules = rules_sync.fill_rule_placeholders(
                    rules_sync.render_split_rules("../../AGENTS.md"),
                    rules_root, repo, director_dir,
                    lang_user=lang["user"], lang_label=lang["label"],
                )
                cur_rules = rules_dst.read_text(encoding="utf-8-sig", errors="replace").replace("\r\n", "\n") if rules_dst.is_file() else None
                if cur_rules != want_rules:
                    actions.append(f"{'UPDATE' if cur_rules is not None else 'WRITE'} {rules_dst.as_posix()}")
                    if a.apply:
                        _COMMON.write_text_atomic(rules_dst, want_rules)
                else:
                    actions.append(f"OK {rules_dst.as_posix()}")
            else:
                rules_src = src_adapter / "rules" / "director-work.md"
                if rules_src.is_file():
                    want_rules = rules_sync.fill_rule_placeholders(
                        rules_src.read_text(encoding="utf-8-sig").replace("\r\n", "\n"),
                        rules_root, repo, director_dir,
                        lang_user=lang["user"], lang_label=lang["label"],
                    )
                    cur_rules = rules_dst.read_text(encoding="utf-8-sig", errors="replace").replace("\r\n", "\n") if rules_dst.is_file() else None
                    if cur_rules != want_rules:
                        actions.append(f"{'UPDATE' if cur_rules is not None else 'WRITE'} {rules_dst.as_posix()}")
                        if a.apply:
                            _COMMON.write_text_atomic(rules_dst, want_rules)
                    else:
                        actions.append(f"OK {rules_dst.as_posix()}")

        ver = read_version(rules_root)
        if should_sync_tools:
            actions.append(f"INSTALL base tools -> {active_tools_dir.as_posix()}")
            if a.apply:
                director_dir.mkdir(parents=True, exist_ok=True)
                rc_inst, out_inst, err_inst = run_base_install(rules_root, active_tools_dir, execute=True)
                if rc_inst != 0:
                    print(f"AGY_SETUP: FAIL tools/install.py exit {rc_inst}: {out_inst.strip()} {err_inst.strip()}", file=sys.stderr)
                    return 1
                # what the upgrade asks the user, the way back, what was not checked; its list of files and Claude Code's settings are not for here
                notes += [line for line in out_inst.splitlines() if line.strip() and not re.match(r"(?:(?:ADD|UPDATE|REMOVE|SAME|LOCAL|NEXT)\b|INSTALL:)", line)]
            exp_adapter = compute_dir_hashes(src_adapter)
            ad_ok, ad_old = adapter_matches_manifest(active_adapter_dir, ver, exp_adapter)
            if not ad_ok:
                actions.append(f"{'COPY' if ad_old == 'missing' else f'UPGRADE ({ad_old}->{ver})'} adapter -> {active_adapter_dir.as_posix()}")
                if a.apply:
                    deploy_adapter_dir(active_adapter_dir, src_adapter, rules_root, exp_adapter, ver)
            else:
                actions.append(f"OK adapter ({ver}) at {active_adapter_dir.as_posix()}")

        if sessions_path:
            if a.apply:
                with file_lock(sessions_path.with_name(sessions_path.name + ".lock")):
                    live_sess, live_chg = build_sessions_config(
                        sessions_path, a.register_director, a.revoke_session, protected_globs_dirs
                    )
                    if live_chg:
                        existed = sessions_path.exists()
                        _COMMON.write_json_atomic(sessions_path, live_sess)
                        actions.append(f"{'MERGE' if existed else 'WRITE'} {sessions_path.as_posix()} (director_sessions={len(live_sess['sessions'])})")
                    else:
                        actions.append(f"OK {sessions_path.as_posix()}")
            else:
                actions.append(f"{'MERGE' if (sessions_changed and sessions_path.exists()) else ('WRITE' if sessions_changed else 'OK')} {sessions_path.as_posix()}")

        actions.append(hooks_action)
        if a.apply and hooks_should_write:
            _COMMON.write_json_atomic(hooks_file, hooks_write_data)
        actions.append(plugins_action)
        if a.apply and plugins_should_write:
            _COMMON.write_json_atomic(plugins_file, plugins_write_data)

        setup_state = {
            "schema_version": 1,
            "guard_mode": eff.guard_mode,
            "profile": eff.profile,
            "beginner": bool(getattr(eff, "beginner", False)),
            "enforce_resume": bool(eff.enforce_resume),
            "overwrite_utf8": bool(eff.overwrite_utf8),
            "no_copy_tools": bool(eff.no_copy_tools),
            "exclude_agents": bool(eff.exclude_agents),
            "install_rules": bool(eff.install_rules),
            "split_agents_md": bool(getattr(eff, "split_agents_md", False)),
            "lang_hook": bool(getattr(eff, "lang_hook", False)),
            "stop_gate": bool(getattr(eff, "stop_gate", False)),
            "round_guard": bool(getattr(eff, "round_guard", False)),
            "danger_guard": bool(getattr(eff, "danger_guard", False)),
            "usage_line": bool(getattr(eff, "usage_line", False)),
            "pause_hook": bool(getattr(eff, "pause_hook", False)),
            "rules_load_log": bool(getattr(eff, "rules_load_log", False)),
            "director_no_edit": bool(getattr(eff, "director_no_edit", False)),
            "runtime_guard": bool(getattr(eff, "runtime_guard", False)),
            "audit_log": eff.audit_log,
            "resume_file": eff.resume_file,
            "bridge_state": eff.bridge_state,
            "sessions": eff.sessions,
            "protect": list(eff.protect or []),
            "active_tools_dir": active_tools_dir.resolve().as_posix(),
            "active_adapter_dir": active_adapter_dir.resolve().as_posix(),
            "rules_root": rules_root.as_posix(),
            "version": ver,
            "earlier": earlier_rules(director_dir, {"version": ver}) if dir_active else [],
        }
        if dir_active and a.apply:
            _COMMON.write_json_atomic(director_dir / SETUP_STATE_NAME, setup_state)

        if dir_active and a.apply:  # 6.0.0 KI-347, KI-374: with --no-copy-tools, or tools in place already, the base install does not run
            try:
                notes += [line for line in _COMMON.load_base_tool("install", here=HERE, prefix="_agy_setup_").request_lines(director_dir / "tools", make=True) if line not in notes]
            except Exception as exc:  # noqa: BLE001 - the install is done; this is only a note
                notes.append(f"~ NOTE REQUESTS.md not made ({type(exc).__name__})")

        for act in actions:
            print(("APPLY " if a.apply else "PLAN  ") + act)
        for n in notes:
            print(n)
        py_cli = q(sys.executable)
        usage_py = q(active_adapter_dir / "agy_usage.py")
        cfg_raw = (director_dir / "director_work.json") if dir_active else (repo / "DIRECTOR" / "director_work.json")
        cli_status = {"statusLine": {"command": f"{py_cli} -B -I -X utf8 {usage_py} --record-statusline --config {q(cfg_raw)}"}}
        if getattr(a, "user_snippet", False):
            print("# USER_SNIPPET: print only. To write it, add --apply-user-snippet --apply once the PO agreed in chat "
                  "(backs up first, merges only this package's entries for this project).")
            print("# 1) User-level ~/.gemini/config/hooks.json (optional fallback):")
            print(json.dumps(hooks_obj, indent=2, ensure_ascii=False))
            print("# 2) Antigravity CLI ~/.gemini/antigravity-cli/settings.json statusLine (for R-13 quota.reset_time):")
            print(json.dumps(cli_status, indent=2, ensure_ascii=False))
        mode_desc = "beginner(hard-only)" if getattr(eff, "beginner", False) else f"general({eff.guard_mode})"
        if getattr(eff, "beginner", False) and _flag_passed(argv_list, "--guard-mode") and eff.guard_mode != "remind":
            # 5.0.0 KI-120 (3.0.0 re-review P2-6): say it instead of dropping the asked mode without a word
            print(f"NOTE --guard-mode {eff.guard_mode} has no effect with --beginner: the beginner guard keeps only the "
                  "hard rules (--hard-only: secrets, credentials, protected files, destructive git) and those always "
                  "block. To block the other rules too, run setup again with --general --guard-mode "
                  f"{eff.guard_mode}.")
        print(f"AGY_SETUP: {'DONE' if a.apply else 'DRY_RUN'} director={director_dir.as_posix()} mode={mode_desc} steps={len(actions)}")
        if a.apply_user_snippet:
            return apply_user_snippet(
                hooks_obj, cli_status, director_dir if dir_active else (repo / "DIRECTOR"), cfg_raw,
                parts=a.apply_user_snippet, apply=bool(a.apply),
            )
        return 0

    if a.apply:
        proj_hash = hashlib.sha256(_norm_path_key(director_dir).encode("utf-8")).hexdigest()[:10]
        with file_lock(director_dir.parent / f".agydw_setup_{proj_hash}.lock"):
            return run_setup_pipeline()
    return run_setup_pipeline()


if __name__ == "__main__":
    sys.exit(main())

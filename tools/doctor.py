"""Report which runtime guards are really in force for one worktree. Reads only. 6.2.0 (KI-651): a protection that is set up and not in force is
also kept as a warning of the project (notices.py); the next run without it takes it away.

  python -I -X utf8 doctor.py [--repo R] [--probe]

Each line is one item:
  ENFORCED                 in force, and checked (a hook was run, a chain was verified, ...)
  CONFIGURED_NOT_VERIFIED  set, but this run cannot show it works
  NOT_ENFORCED             not in force (a setting turns it off, the claude version is too old, ...)
  MISSING                  not set
  WARN / INFO / VERSION    for the reader; not counted as a failure
5.0.0 (KI-044): a partial install must not switch a protection off in silence. Every hook command of every settings
layer that runs a `.py` file whose path can be read (absolute, relative to the project, or through
$CLAUDE_PROJECT_DIR) is looked up: a script that is not there is NOT_ENFORCED `hook script` (counted). The project's
DIRECTOR/tools install record (install.py) is checked too: a listed file that is missing is NOT_ENFORCED `install`, one
that changed is a WARN. All there: no line.
5.0.0 C3W hook #3: the size limits (memory_size_check, KI-170: chain, rule files, --memory-index), the rule
overrides of --audit-log (rule_change, KI-161; a safety rule is a WARN) and record times later than now in each
--time-file (check_future_time, KI-179) are shown too, WARN or INFO, never counted as a failure;
`doctor.py --health [--repo R] [--memory-index F] [--audit-log LOG] [--time-file F ...]` shows only those (exit 0).
WAIVED (5.1.0, KI-306): an item director_work.json `waivers` names, with its reason, decision and last day; it does not
count as missing. A waiver that ended, is not complete or names a security guard is a WARN and changes nothing.
Last line: DOCTOR: enforced=n not_verified=m not_enforced=k missing=j warn=w; exit 1 when not_enforced or missing.

4.0.0 B7 (N11) were the rules really loaded:
  python -I -X utf8 doctor.py --rules-load [--config director_work.json]
  python -I -X utf8 doctor.py --rules-load-record LOG      a hook: append the hook's stdin JSON to LOG (always exit 0). 6.0.0 (KI-488):
      only to a record of DW: a .jsonl in a .dw_state folder, a file runtime.rules_load or an installed hook names, or one in the temp folder
reads `runtime.rules_load` (_runtime.py): `log` holds the platform's rule-load records, `sessions_log` the sessions and
subagents that ran (a session-start record, or audit_log.py's log); `fields` names the session, subagent and file
fields (no platform is written into the code; Claude Code's InstructionsLoaded fields are NOT_VERIFIED). Each session /
subagent with no record (or without a file of `expect`) is `✗ FAIL RULES_NOT_LOADED session=.. agent=.. ...`; last
line `RULES_LOAD: OK sessions=n|MISSING k of n|UNKNOWN`, exit 1 on MISSING. No source set, or a log not there:
`~ WARN RULES_LOAD_UNKNOWN ...` and UNKNOWN, exit 0. The plain doctor run adds the same lines (as WARN) when it finds
a director_work.json.

6.0.0 (KI-456): runtime.roles.director_sessions that holds no conversation id (a name was written there) is a WARN.
6.0.0 (KI-479): what the guard of each platform does when it is late or does not start, made from VARIANT.json (guard_host) and the numbers
in the code, so nobody writes that table by hand:
  python -I -X utf8 doctor.py --guard-table [NAME=FOLDER ...] [--guard-doc FILE]     FILE: a document that holds the table; exit 1 when a line
      of it is not there any more, or when the code does not do what guard_host says

4.0.0 (cld ruling 4): a PreToolUse entry running hook_guard.py --hook pre-tool (B7) is its own item, `hook_guard
pre-tool`, tested with one call it must allow and one it must block; the hook_guard item (matcher, onFailure,
profile) looks only at the other hook_guard entries. Without one an INFO line says so; a WARN (counted) when the
project already has another hook_guard entry or sets runtime.danger / runtime.roles in director_work.json (merge B8).

4.0.0 (merge B8, B8c item 9): with a director_work.json, each runtime setting only a platform can fill
(_runtime.settings_report: restart.typing_file, usage.file, usage.accounts, usage.exempt_pct, locks.registry,
stop_gate.timer_registry) that is not set is a WARN `runtime <name>: NOT_SET: ...`; a runtime block that cannot be
read is one WARN. 5.0.0: `stop_gate todo` (KI-045) is a WARN when the closing check cannot read the todo list (it would
block the stop once, TODO_UNKNOWN), else INFO with the counts; `stop_gate wake windows` (KI-046) is INFO with the
windows N17 asks a WAKE_AT for (wake_windows "auto": the ones the usage record reports), a WARN when the usage
record reports none (any one future WAKE_AT then counts). Without a director_work.json one INFO line says it was not checked.

Settings layers: user (~/.claude/settings.json), project (.claude/settings.json), local (.claude/settings.local.json)
and managed (Windows %ProgramFiles%\\ClaudeCode\\managed-settings.json, else /etc/claude-code/managed-settings.json).
Hooks and permission lists add up across layers; env keys and defaultMode take the highest layer that sets them;
disableAllHooks true in any layer turns every hook item into NOT_ENFORCED.

claude versions: the effective one is CLAUDE_CODE_EXECPATH, else the executable of process CLAUDE_PID, else the first
claude on PATH; every claude on PATH is listed too, and one older than 2.1.295 is a WARN (it would let calls through
when the hook breaks, if PATH order changed). onFailure needs >= 2.1.295; on Windows without Git Bash a hook needs
>= 2.1.310; Monitor's commands pass the hook from 2.1.314. Versions come from "<exe> --version" (a local print, no
model call); a .py path runs with this Python (tests).

--probe (run it from Claude's own Bash tool, so it sees what a tool call sees) looks at the NAMES of the environment
variables: a name that looks like a credential, or a proxy variable whose value holds user:password@, makes
env_scrub NOT_ENFORCED and is listed by name. Values are never printed. CLAUDE_CODE_SUBPROCESS_ENV_SCRUB keeps
GITHUB_TOKEN, GH_TOKEN, proxy credentials and GIT_CONFIG_* by design, so they show up here even when it is on.
isolation: outside a container NOT_ENFORCED, so on native Windows doctor always exits 1: there is no OS-level
isolation for shell commands there. In a container (/.dockerenv, /run/.containerenv or a container cgroup) it is
CONFIGURED_NOT_VERIFIED, and with --probe six checks decide it, ENFORCED only when all six pass: a file cannot be
made in / (read-only root), nor in --director DIR (mounted read-only), a TCP connection to example.com:443 fails
(egress allowlist), example.com does not resolve (DNS allowlist, dns_allow.py), the worker's .git is its own (K1),
and no credential-like variable names are left. --probe makes one outbound connection attempt and one DNS lookup.
K1: run_worker.sh sets DW_GIT_MODE. A container started with --git-common (DW_GIT_MODE=shared, or a linked worktree,
whose .git is the repository's) can change every branch and tag of the repository: isolation is NOT_ENFORCED
(K1 shared .git) with or without --probe. A clone made by worker_clone.sh (DW_GIT_MODE=clone, not a linked worktree)
counts as the worker's own worktree. Outside a container DW_GIT_MODE is ignored.
4.0.0 B9e: when git rev-parse fails (an exit code not 0, or no answer), worktree, and isolation in a container, are
CONFIGURED_NOT_VERIFIED `git rev-parse failed: <git's own words>`; a failed call is never read as "the main checkout".
Besides the claudes on PATH, ~/.local/bin and the npm global folder are looked at and listed as "other" (no WARN).
Launch folders: Claude Code reads .claude/settings*.json only from the folder a session was started in, not from the
worktree it later works in. doctor lists, for every worktree of the repo, whether its settings have a hook_guard entry
and how many sessions started there (or below it) in the last --launch-days days (default 30), from the "cwd" of the
first lines of the transcripts in ~/.claude/projects/ whose folder name is that worktree's path (other projects'
transcripts are not opened). WARN "settings unread": a worktree has a hook_guard entry but no session started there;
WARN "launch folder unguarded": sessions start in a worktree without one while another worktree has one. With a
hook_guard --sessions file (setup_project_settings.py --session-map) the permission check takes the mildest decision of
the profiles that file can give, as setup writes it.

2.3.0 (N6) --licenses FILE: tool licenses and trials that run out. A tool stopped working mid-week because its license
had expired and nobody had looked at the date. FILE is JSON (a list of {"tool", "license", "expires": "YYYY-MM-DD"},
or {"licenses": [...]}) or a Markdown table with tool / license / expires columns. Fewer than --license-days (default
3) days left is `WARN license expiring: <license> (held by <tool>) expires <date>, <n> day(s) left`; past the date is
`WARN license expired`; an unreadable date is a WARN too. --licenses-only runs just this check (no git worktree
needed) and ends with `LICENSES: ok=n expiring=n expired=n bad=n`; exit 1 when any is expiring, expired or bad.

4.0.0 (P-LANG) language in three places: the `language` block of director_work.json is the only setting; the rules'
「語言」 line (CLAUDE.md, CLAUDE.local.md, AGENTS.md, GEMINI.md at the top of the worktree) and the 「回報語言」 line of
INDEX.md (beside director_work.json, in --director or in <repo>/DIRECTOR/) copy its label. When one of them lacks the
label: `~ WARN LANG_MISMATCH <file>: ...`, counted in warn= (never a failure). director_work.json is --lang-config, else
the one found in --director, the worktree, its parent or their DIRECTOR/; none, or no `language` block: no check.
"""
import argparse
import datetime
import importlib.util
import json
import os
import pathlib
import re
import shutil
import socket
import subprocess
import sys
import tempfile

HERE = pathlib.Path(__file__).resolve().parent
ON_FAILURE, GIT_BASH_FIX, MONITOR = (2, 1, 295), (2, 1, 310), (2, 1, 314)
SCRUB = "CLAUDE_CODE_SUBPROCESS_ENV_SCRUB"
CREDENTIAL_NAME = re.compile(r"(?i)(token|secret|passw(or)?d|passphrase|credential|api_?key|access_?key|private_?key|session_?key)")
PROXY_NAME = re.compile(r"(?i)^(https?|all|ftp|no)_proxy$")


# 5.0.0 (KI-206): a 'single' quoted path may hold '\'' for an apostrophe (the cld variant writes one so, KI-205)
HOOK_SCRIPT = re.compile(r'"([^"]+?[.]py)"'
                         r"""|(?<![^\s=])((?:'[^']*'|\\')*'[^']*?[.]py')|"""
                         r'(?<![^\s=])([^\s"\']+?[.]py)(?=\s|$)')
PROJECT_DIR = ("${CLAUDE_PROJECT_DIR}", "$CLAUDE_PROJECT_DIR", "%CLAUDE_PROJECT_DIR%")


def missing_hook_scripts(layers, repo):
    """5.0.0 (KI-044): [(layer, event, script, path)] for each hook command's .py file that does not exist. A path
    with another variable, a placeholder or ~ cannot be read here and is left alone."""
    out, seen = [], set()
    for layer, data in layers:
        for event, entries in ((data.get("hooks") or {}) if isinstance(data, dict) else {}).items():
            for entry in entries if isinstance(entries, list) else []:
                for hook in (entry.get("hooks") or []) if isinstance(entry, dict) else []:
                    command = str(hook.get("command", "")) if isinstance(hook, dict) else ""
                    for m in HOOK_SCRIPT.finditer(command):
                        text = m.group(1) or m.group(3) or re.sub(r"'([^']*)'|\\'", lambda q: "'" if q.group(1) is None
                                                                         else q.group(1), m.group(2))
                        for var in PROJECT_DIR:
                            text = text.replace(var, str(repo))
                        if any(c in text for c in "$%<>~"):
                            continue
                        path = pathlib.Path(text)
                        path = path if path.is_absolute() else repo / path
                        key = (layer, event, str(path))
                        if key not in seen and not path.exists():
                            seen.add(key)
                            out.append((layer, event, pathlib.Path(text).name, path))
    return out


PLACEHOLDER = re.compile(r"\{(\w+)\}")


def wired_scripts(layers, repo, event, name):
    """6.2.0 (KI-652): the files called NAME that the hooks of EVENT in the settings LAYERS really run, wherever the project put them. The path is read
    as missing_hook_scripts() reads it; a script another program starts for the hook is named in the command too."""
    out = []
    for _, data in layers or ():
        entries = (data.get("hooks") or {}).get(event) if isinstance(data, dict) and isinstance(data.get("hooks"), dict) else None
        for entry in entries if isinstance(entries, list) else []:
            for hook in (entry.get("hooks") or []) if isinstance(entry, dict) else []:
                for m in HOOK_SCRIPT.finditer(str(hook.get("command", "")) if isinstance(hook, dict) else ""):
                    text = m.group(1) or m.group(3) or m.group(2).replace("'\\''", "\0").strip("'").replace("\0", "'")
                    for var in PROJECT_DIR:
                        text = text.replace(var, str(repo))
                    if re.split(r"[\\/]", text)[-1].lower() == name.lower() and not any(c in text for c in "$%<>~"):
                        path = pathlib.Path(text)
                        out.append(path if path.is_absolute() else pathlib.Path(repo) / path)
    return list(dict.fromkeys(out))


def cannot_run(path):
    """"" or why Python cannot even read this program."""
    try:
        compile(pathlib.Path(path).read_bytes(), str(path), "exec")
    except (OSError, SyntaxError, ValueError) as error:
        return f"{type(error).__name__}: {str(error)[:120]}"
    return ""


def variant_hook_gaps(repo, variant=None, director=None, home=None, layers=None):
    """5.0.0 S5 (KI-240): [(status, detail, repair)] for each hook a variant's VARIANT.json "hooks" lists that is not
    where it must be. variant is the tools folder whose ../adapters/*/VARIANT.json are read (tools/variant_info.py;
    default: this doctor's own folder). A hook is looked for at "installed_as" ({repo}, {director}, {home} filled in;
    director defaults to <repo>/DIRECTOR) or, without it, at "path" in the DW checkout. Missing: NOT_ENFORCED with the
    entry's "repair" command, which doctor prints as the 重建: line (the agent runs it; the user does nothing). A file
    that cannot be read or an entry without path / event / repair: WARN. No variant (the base): nothing.
    6.2.0 (KI-652): first the file the settings LAYERS really run counts, wherever it is; the usual place only when no settings file runs one."""
    tools_dir = pathlib.Path(variant) if variant else HERE
    values, problems = load("variant_info").variant_values("hooks", tools_dir)
    out = [("WARN", f"{problem}: its hooks are not checked", None) for problem in problems]
    fill = {"repo": pathlib.Path(repo), "director": pathlib.Path(director) if director else pathlib.Path(repo) / "DIRECTOR",
            "home": pathlib.Path(home) if home else pathlib.Path.home()}

    def expand(text):
        return PLACEHOLDER.sub(lambda m: fill[m.group(1)].as_posix() if m.group(1) in fill else m.group(0), str(text))

    for name, hooks in sorted(values.items()):
        if not isinstance(hooks, list):
            out.append(("WARN", f"VARIANT {name} \"hooks\" is not a list ({type(hooks).__name__}): not checked", None))
            continue
        for number, entry in enumerate(hooks, 1):
            lacks = [k for k in ("path", "event", "repair") if not (isinstance(entry, dict) and isinstance(
                entry.get(k), str) and entry.get(k).strip())]
            if lacks:
                out.append(("WARN", f"VARIANT {name} hooks #{number} has no {', '.join(lacks)}: not checked", None))
                continue
            where = expand(entry["installed_as"]) if entry.get("installed_as") else (tools_dir.parent / entry["path"]).as_posix()
            unknown = PLACEHOLDER.findall(where)
            if unknown:
                out.append(("WARN", f"VARIANT {name} hooks #{number} installed_as has {{{unknown[0]}}} (only {{repo}}, "
                                    "{director}, {home}): not checked", None))
                continue
            wired = wired_scripts(layers, repo, entry["event"], re.split(r"[\\/]", entry["path"])[-1])
            there = [p for p in wired if p.is_file()]
            broken = cannot_run(there[0]) if there else ""
            if broken:
                out.append(("NOT_ENFORCED", f"{entry['event']} hook {entry['path']} ({name}): {there[0].as_posix()} cannot be run ({broken}): that "
                                            "protection is off", expand(entry["repair"]), () if entry.get("always_on") is True else (entry["path"], entry["path"].rsplit("/", 1)[-1])))
            elif there:
                pass
            elif wired or not pathlib.Path(where).exists():
                where = wired[0].as_posix() if wired else f"{where}, and no settings file runs one from another place"
                # 5.1.0 (KI-306): "always_on": true marks a hook no project may waive
                names = () if entry.get("always_on") is True else (entry["path"], entry["path"].rsplit("/", 1)[-1])
                out.append(("NOT_ENFORCED", f"{entry['event']} hook {entry['path']} ({name}) is not at {where}: that "
                                            "protection is off", expand(entry["repair"]), names))
    return out


def install_gaps(repo, variant=None, director=None, home=None, layers=None):
    """5.0.0 (KI-044): [(status, detail)] from the DIRECTOR/tools install record, when there is one; 5.0.0 S5 (KI-240):
    plus [(status, detail, repair)] for the variant's hooks (variant_hook_gaps)."""
    folders = [repo / "DIRECTOR" / "tools"] + ([pathlib.Path(director) / "tools"] if director else []) + [HERE]
    try:
        hook_gaps = variant_hook_gaps(repo, variant, director, home, layers)
    except Exception as error:  # noqa: BLE001 - never stops doctor
        hook_gaps = [("WARN", f"the variant hooks cannot be checked ({type(error).__name__}: {error})", None)]
    out, seen = [], set()
    for folder in folders:  # 5.1.0 (KI-303): also the tools of --director and the ones doctor itself runs from
        if folder.resolve() in seen or not (folder / "INSTALL_MANIFEST.json").is_file():
            continue
        seen.add(folder.resolve())
        try:
            _, lines = load("install").check(folder)
        except Exception as error:  # noqa: BLE001 - never stops doctor
            out.append(("WARN", f"{folder.as_posix()}: the install record cannot be checked ({error})"))
            continue
        missing = [line.split(" ", 1)[1] for line in lines if line.startswith("MISSING ")]
        if missing:
            out.append(("NOT_ENFORCED", f"{len(missing)} file(s) of {folder.as_posix()} missing: the protections they give "
                                        f"are off ({', '.join(missing[:5])}{' ...' if len(missing) > 5 else ''}); "
                                        "install.py install --execute, then doctor again"))
        changed = [line.split(" ", 1)[1] for line in lines if line.startswith("CHANGED ")]
        if changed:  # every name: an old copy put back over a fixed tool must not hide behind "..."
            out.append(("WARN", f"LOCAL_MODIFIED {', '.join(changed)}: {len(changed)} file(s) of {folder.as_posix()} changed "
                                "since the install, so a fix of this version may not be in them; a rule of your own "
                                "belongs in tools/local_checks/*.py, install.py install --execute puts DW's files back "
                                "(the backup keeps yours)"))
    return out + hook_gaps


def load(name):
    spec = importlib.util.spec_from_file_location(name, HERE / f"{name}.py")
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


SESSION_ID = re.compile(r"(?a:(?=.*\d)[\w-]+)")  # what rule_hints.py takes for a conversation id: no space, no other script, a digit


def director_ids(item, config, home, claude=True):
    """6.0.0 (KI-456): director_sessions with a name in it instead of a conversation id. No conversation is the Director's then: what the user
    added later is not handed to it, its edits are taken for a worker's, and it cannot record his yes. Nothing listed: nothing is said."""
    try:
        roles = (json.loads(pathlib.Path(config).read_text(encoding="utf-8-sig")).get("runtime") or {}).get("roles") or {} if config else {}
    except (OSError, ValueError, AttributeError):
        return  # said where the config is read
    listed = roles.get("director_sessions") if isinstance(roles, dict) else None
    if not listed:
        return
    rows = [str(x) for x in listed] if isinstance(listed, list) else [str(listed)]
    good = [x for x in rows if SESSION_ID.fullmatch(x)] if isinstance(listed, list) else []
    wrong = [x for x in rows if x not in good]
    names = "、".join(f"「{x[:60]}」" for x in wrong[:5])
    if wrong and not good and not roles.get("identity_env"):
        item("WARN", "director_sessions", f"{config}：runtime.roles.director_sessions 寫的是 {names}，不是對話編號，所以沒有一個對話算總監："
             "使用者後來補的話不會送到、總監自己改檔會被當成工作線、也不能替使用者記同意。拿掉這一行就好（沒有登記時，使用者自己開的對話就是總監），"
             "名稱改寫在 director_names；真的要登記才填對話編號，填了以後總監自己改檔會被擋（DW6），要留的資料夾寫在 director_may_write")
    elif wrong:
        item("INFO", "director_sessions", f"{names} 不是對話編號，不起作用（名稱寫在 director_names）")
    place = pathlib.Path(home) / ".claude" / "projects"
    if good and claude:
        lost = [x for x in good if not any(place.glob(f"*/{x}.jsonl"))] if place.is_dir() else None
        if lost is None or lost:
            item("INFO", "director_sessions", f"沒查：這台電腦沒有 {place.as_posix()}" if lost is None else
                 f"這台電腦找不到對話 {'、'.join(lost[:5])}：可能是舊的、在別台電腦，或填錯了，程式分不出來")


def constant(top, where):
    """The value of "FILE NAME" or "FILE NAME:KEY", read from the code of the checkout TOP without running it. ValueError: it is not there."""
    import ast
    name, _, what = where.partition(" ")
    what, _, key = what.partition(":")
    try:
        tree = ast.parse((pathlib.Path(top) / name).read_text(encoding="utf-8-sig"))
    except (OSError, SyntaxError) as error:
        raise ValueError(f"{name} cannot be read ({type(error).__name__})") from None
    for node in tree.body:
        for target in node.targets if isinstance(node, ast.Assign) else []:
            pairs = zip(target.elts, node.value.elts) if isinstance(target, ast.Tuple) and isinstance(node.value, ast.Tuple) else [(target, node.value)]
            for left, right in pairs:
                if isinstance(left, ast.Name) and left.id == what:
                    try:
                        value = ast.literal_eval(right)
                        return value[key] if key else value
                    except (ValueError, KeyError, TypeError):
                        raise ValueError(f"{where} is no plain value") from None
    raise ValueError(f"{name} has no {what}")


GOES = {"stops": "停下", "goes_on": "照樣執行"}
GUARD_HEAD = ("平台", "守門自己幾秒內回答", "平台等幾秒", "沒等到回答", "起不來或出錯", "能不能問使用者", "依據（查的日期）")


def guard_row(name, top):
    """(cells, [what the code does not do]) of the platform whose checkout or DIRECTOR folder TOP is."""
    info = load("variant_info")
    tools = pathlib.Path(top) / "tools"
    values, problems = info.variant_values("guard_host", tools)
    none = info.no_hook_file(tools)
    if none:
        return [name, "—", "—", "—", "—", "—", f"沒有 Hook，DW 擋不到：{none}"], problems
    if len(values) != 1:
        return [name, *["沒查"] * 5, "VARIANT.json 沒有 guard_host" if not values else f"{len(values)} 份 guard_host，不知道看哪一份"], problems
    host, cells = next(iter(values.values())), [name]
    if not isinstance(host, dict):
        return [name, *["沒查"] * 5, "guard_host 不是物件"], ["guard_host is no object"]
    for field in ("answer", "wait"):
        try:
            cells.append(f"{constant(top, host[field])} 秒" if host.get(field) else "沒查")
        except ValueError as error:
            cells.append("沒查")
            problems.append(f"{field}: {error}")
    key = host.get("stops_with")  # what a hook has to say to be a stop there
    if isinstance(key, dict) and "stops" in (host.get("late"), host.get("broken")):
        try:
            code = (pathlib.Path(top) / str(key.get("in"))).read_text(encoding="utf-8-sig")
        except OSError:
            code = ""
        if not re.search(rf"""["']{re.escape(str(key.get("key")))}["']\s*[:\]]\s*=?\s*["']{re.escape(str(key.get("value")))}["']""", code):
            problems.append(f"guard_host says the call stops, but {key.get('in')} does not write {key.get('key')}: {key.get('value')}")
    since = f"（{key['key']}，{key['since']} 起{'；' + key['but'] if key.get('but') else ''}）" if isinstance(key, dict) and key.get("since") else ""
    for field in ("late", "broken"):
        cells.append(GOES[host[field]] + (since if host[field] == "stops" else "") if host.get(field) in GOES else "沒查")
        since = "（同左）" if since and host.get(field) == "stops" else since
    cells.append({True: "可以", False: "不能"}.get(host.get("asks"), "沒查"))
    return [*cells, f"{host.get('source') or '沒有寫'}（{host.get('looked') or '沒有寫日期'}）"], problems


def guard_table(places, doc=None):
    """--guard-table: the lines and the exit code. A platform nobody looked at is 沒查, which is no pass and no failure."""
    lines, wrong = ["| " + " | ".join(GUARD_HEAD) + " |", "|" + "---|" * len(GUARD_HEAD)], []
    for given in places or [f"{HERE.parent.name}={HERE.parent}"]:
        name, _, folder = given.rpartition("=")
        name = name or pathlib.Path(folder).resolve().name
        if not (pathlib.Path(folder) / "tools").is_dir():
            wrong.append(f"{name}: no tools folder there")
            continue
        cells, problems = guard_row(name, pathlib.Path(folder).resolve())
        lines.append("| " + " | ".join(str(c).replace("|", "／").replace("\n", " ") for c in cells) + " |")
        wrong += [f"{name}: {p}" for p in problems]
    out = list(lines)
    if doc:
        try:
            have = {line.strip() for line in pathlib.Path(doc).read_text(encoding="utf-8-sig").splitlines()}
            old = [line for line in lines if line not in have]
        except (OSError, UnicodeError) as error:
            old, wrong = [], [*wrong, f"{doc} cannot be read ({type(error).__name__})"]
        wrong += [f"{pathlib.Path(doc).name} is out of date, this line is not in it: {line}" for line in old]
    return out + [f"✗ {w}" for w in wrong] + [f"GUARD_TABLE: {'WRONG' if wrong else 'OK'} platforms={len(lines) - 2} wrong={len(wrong)}"
                                              f" not_checked={sum('沒查' in line for line in lines[2:])}"], 1 if wrong else 0


def platform_guards(item, repo, home, config, variant=None):
    """6.0.0 (KI-444): hook_guard and audit_log on a platform that is not Claude Code: its hook files stand in VARIANT.json (hook_files), as dw.py
    reads them. None: no variant names any, so Claude Code's settings files count. Else (its hook files as settings layers, the action log or None).
    A hook found there was not run here, so it is CONFIGURED_NOT_VERIFIED at best."""
    info, layers, named = load("variant_info"), [], []
    try:
        listed = info.hook_files(variant)
        if listed is None:
            return None
        named = info.hook_settings(repo, variant, home=home) or []
        why = info.no_hook_file(variant)
        if why and not listed[0]:
            item("INFO", "hook_guard", f"not checked: this platform has no hook file (VARIANT.json: {why})")
            item("INFO", "audit_log", "not checked: this platform has no hook file")
            return [], None
    except ValueError as error:
        item("WARN", "hook files", f"{error}; hook_guard and audit_log not checked")
        return [], None
    wired, places = {}, {}
    for path, data in named:
        layers.append((path.as_posix(), data))
        for tool, events in load("tool_use").wired(data, {"hook_guard": {}, "audit_log": {}}).items():
            wired.setdefault(tool, set()).update(events)
            places.setdefault(tool, []).append(path.as_posix())
    files, gone = ", ".join(listed[0]), []
    for path, data in named:  # the program behind the hook, not the tools it starts by itself (those carry no path)
        own = {event: [e for e in rows if any(re.search(r"[\\/][\w.-]+\.py", str(h.get("command", ""))) for h in e.get("hooks") or [] if isinstance(h, dict))]
               for event, rows in data["hooks"].items() if isinstance(rows, list)}
        gone += missing_hook_scripts([(path.as_posix(), {"hooks": own})], repo)
    for layer, event, name, path in gone:
        item("NOT_ENFORCED", "hook script", f"{layer} {event} runs {name}, but {path.as_posix()} does not exist: that protection is off")
    if "PreToolUse" not in wired.get("hook_guard", ()):
        item("MISSING", "hook_guard", f"no hook file of this platform runs it before a tool call (looked in {files}); this version's adapter sets it up")
    elif any(event == "PreToolUse" for _, event, _, _ in gone):
        item("NOT_ENFORCED", "hook_guard", f"set up in {', '.join(places['hook_guard'])}, but its program is not there")
    else:
        item("CONFIGURED_NOT_VERIFIED", "hook_guard", f"set up in {', '.join(places['hook_guard'])}; not run here: the check of this version's adapter does that")
    commands = [str(h.get("command", "")) for _, data in named for rows in data["hooks"].values() if isinstance(rows, list) for e in rows
                for h in e.get("hooks") or [] if isinstance(h, dict) and "audit_log.py" in str(h.get("command", ""))]
    logs = {load("setup_project_settings").hook_option(c, "--log") for c in commands} - {None} or {config_value(config, "audit_log")} - {None}
    logs = {log for log in logs if isinstance(log, str) and log.strip()}  # an adapter that writes the log itself takes the place from director_work.json
    found = False
    if not commands and not logs:  # the adapter may write the usual log by itself: then it is there (an old one proves nothing, so never ENFORCED)
        common = git_dirs(repo)[1]
        usual = load("audit_log").default_log_path(common) if common else None
        if usual and "hook_guard" in wired and pathlib.Path(load("audit_log").expand(usual, repo)).is_file():
            logs, found = {usual}, True
        else:
            item("MISSING", "audit_log", f"no hook file of this platform runs it (looked in {files}), director_work.json names no audit_log, and there is no log in "
                 f"the usual place ({usual or 'no git folder'})")
            return layers, None
    try:
        log = pathlib.Path(load("audit_log").expand(logs.pop(), repo)) if len(logs) == 1 else None
    except ValueError as error:
        item("MISSING", "audit_log", str(error))
        return layers, None
    if log is not None and not log.is_absolute() and config:
        log = pathlib.Path(config).parent / log
    if log is None or not log.is_file() or not log.stat().st_size:
        item("CONFIGURED_NOT_VERIFIED", "audit_log", f"set up; {log.as_posix() + ' has no entries yet' if log else 'where it writes is up to the adapter of this version'}")
        return layers, None
    done = subprocess.run([sys.executable, "-I", "-X", "utf8", str(HERE / "audit_log.py"), "verify", "--log", str(log)], capture_output=True, encoding="utf-8", errors="replace")
    said = (done.stdout.strip().splitlines() or [""])[-1] or f"verify exit {done.returncode}"
    item("NOT_ENFORCED" if done.returncode else "CONFIGURED_NOT_VERIFIED" if found else "ENFORCED", "audit_log",
         said + ("; no hook file names it: whether the adapter still writes it was not checked" if found else ""))
    return layers, log


RULE_FILES = ("CLAUDE.md", "CLAUDE.local.md", "AGENTS.md", "GEMINI.md")


def runtime_keys(config):
    """The keys of the runtime block of director_work.json, as written there (not the defaults); empty when there is
    no config or it cannot be read (merge B8: the pre-tool WARN)."""
    try:
        data = json.loads(pathlib.Path(config).read_text(encoding="utf-8-sig")) if config else None
    except (OSError, ValueError):
        return set()
    block = data.get("runtime") if isinstance(data, dict) else None
    return set(block) if isinstance(block, dict) else set()


def matches(matcher, tool):
    """Whether a hook matcher takes a tool name, as Claude Code reads it: none, "" and * take all; only letters, digits,
    _ - space , | is a list of exact names; anything else is a regular expression that may match anywhere in the name."""
    if matcher in (None, "", "*"):
        return True
    if re.fullmatch(r"[\w\- ,|]+", str(matcher)):
        return tool in re.split(r"\s*[|,]\s*", str(matcher).strip())
    try:
        return re.search(str(matcher), tool) is not None
    except re.error:
        return False


def mcp_terminals(layers, setup):
    """5.1.0 (KI-312): names of MCP tools that run commands and that this project uses: those the action log shows with a
    `command` input or a terminal-like name, and those its settings allow by name."""
    names, logs = set(), set()
    for _, layer in layers:
        hooks = layer.get("hooks") if isinstance(layer.get("hooks"), dict) else {}
        for event in setup.POST_EVENTS:
            for entry in hooks.get(event) or []:
                for hook in (entry.get("hooks") if isinstance(entry, dict) else None) or []:
                    if isinstance(hook, dict) and "audit_log.py" in str(hook.get("command", "")):
                        logs.add(setup.hook_option(hook["command"], "--log"))
        allow = layer.get("permissions") if isinstance(layer.get("permissions"), dict) else {}
        names |= {r for r in allow.get("allow") or [] if isinstance(r, str) and re.fullmatch(r"mcp__[\w-]+__[\w-]+", r)}
    with_command = set()
    for log in logs - {None}:
        try:
            with open(log, encoding="utf-8", errors="replace") as rows:
                for row in rows:
                    tool = re.search(r'"tool"\s*:\s*"(mcp__[^"]+)"', row)
                    if tool:
                        (with_command if re.search(r'\\?"command\\?"\s*:', row) else names).add(tool.group(1))
        except OSError:
            continue
    likely = re.compile(r"(?i)terminal|process|shell|command|exec")
    return sorted(with_command | {n for n in names if likely.search(n.split("__", 2)[-1])})


def config_value(config, key):
    """One value of director_work.json; None without it or when the file cannot be read."""
    try:
        data = json.loads(pathlib.Path(config).read_text(encoding="utf-8-sig")) if config else None
    except (OSError, ValueError):
        return None
    return data.get(key) if isinstance(data, dict) else None


def lang_mismatches(config, director, repo):
    """4.0.0 (P-LANG): LANG_MISMATCH details for the rules and INDEX.md against director_work.json's language.label."""
    lang = load("lang_check")
    found = pathlib.Path(config) if config else lang.find_config(*(p for p in (director, repo) if p))
    if not found:
        return []
    settings, problems = lang.load_config(found)
    if not settings:
        return [f"{found.name}: {p}" for p in problems]
    indexes = [found.parent / "INDEX.md"] + ([pathlib.Path(director) / "INDEX.md"] if director else []) + \
        [pathlib.Path(repo) / "DIRECTOR" / "INDEX.md"]
    index = next((p for p in indexes if p.is_file()), None)
    return lang.mismatches(settings, [pathlib.Path(repo) / name for name in RULE_FILES], index)


def version_of(exe):
    """(2, 1, 317) from "<exe> --version", or None."""
    if not exe:
        return None
    argv = [sys.executable, "-I", exe] if str(exe).lower().endswith(".py") else [str(exe)]
    try:
        done = subprocess.run(argv + ["--version"], capture_output=True, encoding="utf-8", errors="replace", timeout=30,
                              stdin=subprocess.DEVNULL)
    except (OSError, subprocess.TimeoutExpired):
        return None
    found = re.search(r"(\d+)\.(\d+)\.(\d+)", done.stdout)
    return tuple(int(x) for x in found.groups()) if done.returncode == 0 and found else None


def exe_of_pid(pid):
    """The executable path of a process, or None."""
    try:
        pid = int(pid)
    except (TypeError, ValueError):
        return None
    if os.name != "nt":
        try:
            return os.readlink(f"/proc/{pid}/exe")
        except OSError:
            return None
    import ctypes
    from ctypes import wintypes
    kernel = ctypes.WinDLL("kernel32", use_last_error=True)
    kernel.OpenProcess.restype = wintypes.HANDLE
    handle = kernel.OpenProcess(0x1000, False, pid)  # PROCESS_QUERY_LIMITED_INFORMATION
    if not handle:
        return None
    try:
        size = wintypes.DWORD(32768)
        buffer = ctypes.create_unicode_buffer(size.value)
        ok = kernel.QueryFullProcessImageNameW(handle, 0, buffer, ctypes.byref(size))
        return buffer.value if ok else None
    finally:
        kernel.CloseHandle(handle)


def path_claudes():
    seen, out = set(), []
    for folder in os.environ.get("PATH", "").split(os.pathsep):
        found = shutil.which("claude", path=folder) if folder else None
        key = os.path.normcase(os.path.realpath(found)) if found else None
        if found and key not in seen:
            seen.add(key)
            out.append(found)
    return out


def other_claudes(listed):
    """claude in ~/.local/bin and the npm global folder that PATH did not already list."""
    seen = {os.path.normcase(os.path.realpath(x)) for x in listed}
    folders = [pathlib.Path.home() / ".local" / "bin"]
    if os.environ.get("APPDATA"):
        folders.append(pathlib.Path(os.environ["APPDATA"]) / "npm")
    out = []
    for folder in folders:
        found = shutil.which("claude", path=str(folder)) if folder.is_dir() else None
        if found and os.path.normcase(os.path.realpath(found)) not in seen:
            seen.add(os.path.normcase(os.path.realpath(found)))
            out.append(found)
    return out


def credential_names():
    """Names (never values) of variables that look like credentials, or proxies that carry user:password@."""
    return sorted(n for n, v in os.environ.items() if CREDENTIAL_NAME.search(n)
                  or (PROXY_NAME.match(n) and re.search(r"://[^/@\s]+@", v)))


def can_write(folder):
    """True when a file can be made in folder (it is removed again)."""
    try:
        with tempfile.NamedTemporaryFile(dir=folder, prefix=".doctor-probe-"):
            return True
    except OSError:
        return False


def can_connect(target):
    host, _, port = target.rpartition(":")
    try:
        with socket.create_connection((host, int(port)), timeout=5):
            return True
    except (OSError, ValueError):
        return False


def can_resolve(name):
    try:
        return bool(socket.getaddrinfo(name, None))
    except (OSError, UnicodeError):
        return False


def exit_text(code):
    """A process exit code as git or Windows writes it: 128, or 3221225794 (0xC0000142) for a Windows status code."""
    return f"{code} (0x{code & 0xFFFFFFFF:08X})" if code < 0 or code >= 0x80000000 else str(code)


def git_dirs(repo):
    """(git dir, common dir, error): the dirs absolute and error None; or "", "", git's own words when a rev-parse
    failed. 4.0.0 B9e: a failed call (exit code not 0, or no answer) once came back as two empty strings, which read
    as "the main checkout"; the caller now reports the failure instead of deciding on it."""
    out = []
    for flag in ("--git-dir", "--git-common-dir"):
        try:  # explicit UTF-8: git prints paths in UTF-8; the locale codec (cp950, cp1252) breaks non-ASCII paths
            done = subprocess.run(["git", "rev-parse", "--path-format=absolute", flag], cwd=repo, capture_output=True,
                                  encoding="utf-8", errors="replace")
        except OSError as error:
            return "", "", f"git rev-parse {flag} did not start: {error}"
        if done.returncode != 0 or not done.stdout.strip():
            said = " ".join((done.stderr or "").split())[-300:] or "no output"
            return "", "", f"git rev-parse {flag} exit {exit_text(done.returncode)}: {said}"
        out.append(done.stdout.strip())
    return out[0], out[1], None


def git_top(cwd):
    """(top-level folder, None) or (None, why): git missing, git's safe.directory refusal and no repo read differently."""
    try:
        top = subprocess.run(["git", "rev-parse", "--show-toplevel"], cwd=cwd, capture_output=True, encoding="utf-8",
                             errors="replace")
    except OSError as error:
        return None, f"git not found ({error}); install Git or put it on PATH, doctor checks a git worktree"
    if top.returncode == 0 and top.stdout.strip():
        return top.stdout.strip(), None
    err = top.stderr.strip()
    if "dubious ownership" in err:
        return None, (f"git refuses this repo, it belongs to another user (dubious ownership): {err.splitlines()[0][:200]}; "
                      "use your own copy; trusting this folder (safe.directory) is the PO's decision: ask it in the "
                      "chat; after a yes the director adds it (5.0.0 KI-038)")
    said = " ".join(err.split())[-300:] or "no output"  # 4.0.0 B9e: git's own words, a failure is not always "no repo"
    return None, f"not inside a git repo; pass --repo <worktree> (git rev-parse --show-toplevel exit {exit_text(top.returncode)}: {said})"


def git_mode(dirs):
    """In a container: "shared" (run_worker --git-common: the repository's .git), "clone" (worker_clone.sh), else None.
    A linked worktree in a container always means the shared .git, whatever DW_GIT_MODE says."""
    linked = bool(dirs[0] and dirs[1] and os.path.normcase(dirs[0]) != os.path.normcase(dirs[1]))
    mode = os.environ.get("DW_GIT_MODE")
    if linked or mode == "shared":
        return "shared"
    return "clone" if mode == "clone" and dirs[0] else None


def show(version):
    return ".".join(map(str, version)) if version else "unknown"


def read_layer(path):
    try:
        data = json.loads(pathlib.Path(path).read_text(encoding="utf-8-sig"))
        return data if isinstance(data, dict) else {}
    except (OSError, ValueError):
        return {}


def program_files(variable, *parts):
    """A path under %ProgramFiles% or %ProgramFiles(x86)% (3.0.0 privacy ruling: no drive letter written in the
    source); %SystemDrive% plus the usual folder name when the variable is not set."""
    folder = {"ProgramFiles": "Program Files", "ProgramFiles(x86)": "Program Files (x86)"}[variable]
    base = os.environ.get("ProgramW6432" if variable == "ProgramFiles" else variable) or os.environ.get(variable)
    base = base or os.environ.get("SystemDrive", "C:") + chr(92) + folder
    return str(pathlib.PureWindowsPath(base, *parts))


def git_bash():
    """Where Git Bash is, or None. CLAUDE_CODE_GIT_BASH_PATH, when set, is the only place looked at."""
    named = os.environ.get("CLAUDE_CODE_GIT_BASH_PATH")
    if named is not None:
        return named if named and pathlib.Path(named).is_file() else None
    for place in (program_files("ProgramFiles", "Git", "bin", "bash.exe"),
                  program_files("ProgramFiles(x86)", "Git", "bin", "bash.exe")):
        if pathlib.Path(place).is_file():
            return place
    return None


def project_folder_name(path):
    """The ~/.claude/projects folder name Claude Code gives a launch folder: every character but A-Z, a-z, 0-9 is -."""
    return re.sub(r"[^A-Za-z0-9]", "-", str(path))


def last_mode(repo, projects=None):
    """6.0.0 (KI-386): the permission mode of the newest conversation of this project, as the host wrote it down; None: not known."""
    try:
        root = pathlib.Path(projects) if projects else pathlib.Path(os.environ.get("CLAUDE_CONFIG_DIR") or pathlib.Path.home() / ".claude") / "projects"
        names = {project_folder_name(p) for p in (repo, os.path.realpath(repo))}
        files = [p for f, called in load("hook_guard").transcript_folders(root) if names & set(called) for p in f.glob("*.jsonl")]
        path = max(files, key=lambda p: p.stat().st_mtime)
        with open(path, "rb") as handle:
            handle.seek(max(0, path.stat().st_size - 4_000_000))
            found = re.findall(rb'"permissionMode":\s*"(\w+)"', handle.read())
        return found[-1].decode() if found else None
    except (OSError, ValueError):
        return None


def missing_imports(repo):
    """6.0.0 (KI-386): [(rule file, what it imports)] of the `@path` lines of the project's CLAUDE.md files that name no file: those rules are
    never loaded, and nothing else says so. Code is left out; so is a name with no dot or slash (a person)."""
    out = []
    for name in ("CLAUDE.md", "CLAUDE.local.md", ".claude/CLAUDE.md"):
        path = pathlib.Path(repo) / name
        if not path.is_file():
            continue
        text = re.sub(r"(?ms)^[ \t]*```.*?^[ \t]*```|`[^`\n]*`", "", path.read_text(encoding="utf-8", errors="replace"))
        for target in re.findall(r"(?m)(?:^|\s)@((?:~/|\.{0,2}/)?[\w.\-/]*\w\.md)\b", text):
            if not (path.parent / os.path.expanduser(target)).is_file():
                out.append((name, target))
    return out


def launch_counts(home, folders, days):
    """{folder: [sessions, last start date]} for sessions whose transcript says they started in that folder or below it
    (the deepest folder wins); None when HOME/.claude/projects does not exist. 5.1.0 (KI-329): a project folder that is a
    link counts once, under the link's name and the real one; the launch folder too counts as written and as resolved."""
    root = home / ".claude" / "projects"
    if not root.is_dir():
        return None
    key = lambda f: os.path.normcase(os.path.normpath(str(f)))
    folders = {key(f): f for f in folders}
    counts = {f: [0, ""] for f in folders.values()}
    for k, f in list(folders.items()):
        folders.setdefault(key(os.path.realpath(k)), f)
    names = [project_folder_name(n) for k, f in folders.items() for n in (f, os.path.realpath(k))]
    folders = sorted(folders.items(), key=lambda kv: -len(kv[0]))
    since = datetime.datetime.now().timestamp() - days * 86400
    for project, called in load("hook_guard").transcript_folders(root):
        if not any(c == n or c.startswith(n + "-") for n in names for c in called):
            continue
        for transcript in project.glob("*.jsonl"):
            try:
                if transcript.stat().st_mtime < since:
                    continue
                cwd, when = None, ""
                with open(transcript, encoding="utf-8", errors="replace") as fh:
                    for _, text in zip(range(50), fh):
                        try:
                            entry = json.loads(text)
                        except ValueError:
                            continue
                        if isinstance(entry, dict) and isinstance(entry.get("cwd"), str):
                            cwd, when = entry["cwd"], str(entry.get("timestamp") or "")[:10]
                            break
            except OSError:
                continue
            if not cwd:
                continue
            here = {key(cwd), key(os.path.realpath(cwd))}
            for k, folder in folders:
                if any(h == k or h.startswith(k.rstrip("\\/") + os.sep) for h in here):
                    counts[folder][0] += 1
                    counts[folder][1] = max(counts[folder][1], when)
                    break
    return counts


def in_container(root):
    if (root / ".dockerenv").exists() or (root / "run" / ".containerenv").exists():
        return True
    try:
        return bool(re.search(r"docker|containerd|kubepods|libpod", (root / "proc" / "1" / "cgroup").read_text(errors="replace")))
    except OSError:
        return False


PROTECTIONS = ("hook script", "install", "hook_guard", "hook_guard pre-tool", "audit_log")


def keep_off(repo, director, config, rows):
    """6.2.0 (KI-651): the protections that are set up and not in force (ROWS: [(name, detail)]), kept with the project's warnings. What this machine
    cannot have (isolation) and what was never set up is no warning somebody left lying."""
    try:
        if os.environ.get(load("_runtime").SAMPLE_ENV):
            return
        notices, home = load("notices"), pathlib.Path(director) if director else load("_runtime").tool_home(repo, config)
        if home is None or not pathlib.Path(home).is_dir():
            return
        state = notices.home(pathlib.Path(home)) or pathlib.Path(home) / ".dw_state"
        names = {}
        for name, detail in rows:
            script = re.search(r"([\w.-]+\.py)\b", detail) if name in ("hook script", "install") else None
            names.setdefault(f"{name} {script[1]}" if script else name, detail)
        notices.track_all(state, [("doctor", [f"~ WARN PROTECTION_OFF {name}：{' '.join(detail.split())[:200]}" for name, detail in names.items()])])
    except Exception:  # noqa: BLE001 - what doctor prints stands without it
        pass


def license_rows(path):
    """[(tool, license, expires text)] from a JSON list / {"licenses": [...]} or a Markdown table."""
    text = pathlib.Path(path).read_text(encoding="utf-8-sig")
    if pathlib.Path(path).suffix.lower() == ".json":
        data = json.loads(text)
        rows = data.get("licenses") if isinstance(data, dict) else data
        if not isinstance(rows, list) or not all(isinstance(r, dict) for r in rows):
            raise ValueError("a JSON license file is a list of objects or {\"licenses\": [...]}")
        return [(str(r.get("tool") or "?"), str(r.get("license") or r.get("tool") or "?"), str(r.get("expires") or ""))
                for r in rows]
    lines, out = text.splitlines(), []
    for i, line in enumerate(lines[:-1]):
        cells = [c.strip().strip("`*").lower() for c in line.strip().strip("|").split("|")]
        if "tool" in cells and "expires" in cells and re.match(r"^\s*\|?\s*:?-{2,}", lines[i + 1]):
            for row in lines[i + 2:]:
                if not row.strip().startswith("|"):
                    break
                got = [c.strip().strip("`*") for c in row.strip().strip("|").split("|")]
                get = lambda name: got[cells.index(name)] if name in cells and cells.index(name) < len(got) else ""
                out.append((get("tool") or "?", get("license") or get("tool") or "?", get("expires")))
            return out
    raise ValueError("no Markdown table with tool and expires columns")


def license_items(path, today, days=3):
    """[(status word, name, detail)] for every license: ok / expiring / expired / bad."""
    out = []
    for tool, name, expires in license_rows(path):
        try:
            end = datetime.date.fromisoformat(expires.strip()[:10])
        except ValueError:
            out.append(("bad", "license date unreadable", f"{name} (held by {tool}): expires {expires!r} is not YYYY-MM-DD"))
            continue
        left = (end - today).days
        if left < 0:
            out.append(("expired", "license expired", f"{name} (held by {tool}) expired {end}, {-left} day(s) ago: renew "
                        "it or move the work to another tool"))
        elif left < days:
            out.append(("expiring", "license expiring", f"{name} (held by {tool}) expires {end}, {left} day(s) left: "
                        "renew it now"))
        else:
            out.append(("ok", "license", f"{name} (held by {tool}) expires {end}, {left} day(s) left"))
    return out


LOST_DAYS = 7


def lost_rows(repo, now=None):
    """6.2.0: one WARN row for each record file something could not be written to lately: how often, when last, and why. A failed write costs its own
    action nothing and was seen by nobody."""
    state = load("_runtime").project_state(repo)
    path = state and pathlib.Path(state) / load("_common").NOT_WRITTEN
    if not path or not path.is_file():
        return []
    since, found = (now or datetime.datetime.now()).astimezone() - datetime.timedelta(days=LOST_DAYS), {}
    for line in path.read_text(encoding="utf-8", errors="replace").splitlines()[-2000:]:
        try:
            row = json.loads(line)
            if datetime.datetime.fromisoformat(row["at"]).astimezone() >= since:
                found.setdefault(str(row["file"]), []).append(row)
        except (ValueError, KeyError, TypeError):
            continue
    return [("WARN", "records", f"{name} 最近 {LOST_DAYS} 天有 {len(rows)} 次沒寫進去，最後一次 {rows[-1]['at']}（{rows[-1].get('why')}）；看磁碟空間、資料夾權限、有沒有程式一直開著它")
            for name, rows in found.items()]


def health_rows(repo, memory_index=None, audit=None, time_files=(), now=None):
    """5.0.0 C3W hook #3: three things for the reader, never a stop (each is a WARN or an INFO, counted as warn only):
      size       memory_size_check.size_limits(REPO, memory_index=...) (KI-170): the must-read chain, each platform
                 rule file and the memory index; anything not OK or SKIP is a WARN
      overrides  rule_change.overrides(AUDIT) (KI-161 ②): a project rule that won over DW's default; one on a safety
                 rule (delete, secret, push, publish, pay) is a WARN, the others INFO
      trash      delete_guard.trash_places(REPO) (6.2.0, KI-655): how much each recycle folder holds and since when
      lost       records that could not be written in the last LOST_DAYS days (_common.not_written, 6.2.0) are a WARN
      times      check_future_time.scan(TIME_FILES) (KI-179): a record time later than now is a WARN
    Returns [(status, name, detail)]; a tool that fails gives one WARN row with its error, never an exception."""
    rows = []
    try:
        for status, name, detail in load("memory_size_check").size_limits(repo, memory_index=memory_index):
            # nothing of the chain there at all (files=0: not a DW-laid-out folder) is nothing to measure, not a
            # warning; a chain with some files there and some missing stays a WARN
            empty = status == "MISSING" and str(detail).startswith("files=0 ")
            rows.append(("INFO" if status in ("OK", "SKIP") or empty else "WARN", f"size {name}", f"{status} {detail}"))
    except Exception as error:  # noqa: BLE001 - never stops doctor
        rows.append(("WARN", "size", f"not measured ({type(error).__name__}: {str(error)[:200]})"))
    try:
        rows += [("INFO", "trash", line) for line in load("delete_guard").trash_places(repo)]
    except Exception as error:  # noqa: BLE001 - never stops doctor
        rows.append(("WARN", "trash", f"not looked at ({type(error).__name__}: {str(error)[:200]})"))
    try:
        rows += lost_rows(repo, now)
    except Exception as error:  # noqa: BLE001 - never stops doctor
        rows.append(("WARN", "records", f"not looked at ({type(error).__name__}: {str(error)[:200]})"))
    if audit:
        try:
            found = load("rule_change").overrides(audit)
            for o in found:
                rows.append(("WARN" if o["safety"] else "INFO", "rule override",
                             f"{o['rule']} source={o['source']} scope={o['scope']}" + (" SAFETY" if o["safety"] else "")))
            if not found:
                rows.append(("INFO", "rule override", f"none in {pathlib.Path(audit).name}"))
        except Exception as error:  # noqa: BLE001
            rows.append(("WARN", "rule override", f"not read ({type(error).__name__}: {str(error)[:200]})"))
    if time_files:
        try:
            lines, _, read, _, _ = load("check_future_time").scan(list(time_files), now=now)
            rows += [("WARN", "future time", line.split(" ", 3)[3]) for line in lines if line.startswith("~ WARN")]
            rows.append(("INFO", "future time", f"{read} file(s) read, {sum(line.startswith('~ WARN') for line in lines)} time(s) later than now"))
        except Exception as error:  # noqa: BLE001
            rows.append(("WARN", "future time", f"not checked ({type(error).__name__}: {str(error)[:200]})"))
    return rows


def health_main(a):
    """--health: only the health_rows items; exit 0 (they never stop), 2 when the folder is not there."""
    repo = pathlib.Path(a.repo or os.getcwd())
    if not repo.is_dir():
        print(f"HEALTH: NOT_RUN {repo} is not a folder")
        return 2
    now = datetime.datetime.fromisoformat(a.now) if a.now else None
    rows = health_rows(repo, a.memory_index, a.audit_log, a.time_file or (), now)
    for status, name, detail in rows:
        print(f"{'~ WARN' if status == 'WARN' else 'INFO':24} {name}: {detail}")
    if not any(s != "INFO" or "MISSING" not in d and not d.startswith("SKIP") for s, _, d in rows):
        return load("_runtime").nothing_checked("HEALTH", f"no file of the rules in {repo}", repo)
    print(f"HEALTH: {'WARN' if any(s == 'WARN' for s, _, _ in rows) else 'OK'} "
          f"warn={sum(s == 'WARN' for s, _, _ in rows)}")
    return 0


def block_overrides(log):
    """5.0.0 (KI-188): WARN for a rule whose stops were mostly run anyway as they were (2 or more, at least half): a
    false-block suspect to look at (docs/07). INFO for the others. HOOK_BUSY (6.1.0, KI-556), stopped because the time was over, is meant to be run
    again: WARN when that is more than one call in a thousand. Exit 0, or 2 when the log cannot be read."""
    done = subprocess.run([sys.executable, "-I", "-X", "utf8", str(pathlib.Path(__file__).with_name("rules_purpose_check.py")),
                           "overrides", "--log", str(log)], capture_output=True, encoding="utf-8")
    if done.returncode != 0:
        print(f"BLOCK_OVERRIDES: NOT_RUN {(done.stdout + done.stderr).strip()[-200:]}")
        return 2
    warned, calls = 0, int((re.search(r"(?m)^CALLS (\d+)$", done.stdout) or [0, 0])[1])
    for line in done.stdout.splitlines():
        m = re.match(r"OVERRIDES (\S+) stops=(\d+) overridden=(\d+)$", line)
        if not m:
            continue
        rule, stops, over = m.group(1), int(m.group(2)), int(m.group(3))
        late = rule == "HOOK_BUSY"
        suspect = stops > max(1, (calls + stops) / 1000) if late else over >= 2 and 2 * over >= stops
        warned += suspect
        print(f"{'WARN' if suspect else 'INFO':24} BLOCK_OVERRIDES {rule}: stopped {stops}, run anyway as they were {over}"
              + (f"; not judged in time, in {calls + stops} calls" + "; more than 1 in 1000: find out what the guard waits for" * suspect if late else "; false-block suspect: check the rule's purpose and example_allow (docs/07)" if suspect else ""))
    print(f"BLOCK_OVERRIDES: {'WARN' if warned else 'OK'} suspects={warned}")
    return 0


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--repo", help="the worktree to check (default: current folder)")
    ap.add_argument("--probe", action="store_true", help="also check the environment variable names this process sees; "
                    "in a container also the six isolation checks")
    ap.add_argument("--local-checks", action="store_true", help="6.0.0 (KI-370): only look at the project's own checks "
                    "(tools/local_checks/*.py): do they load and have the form the gates can run; exit 1 when one does not")
    ap.add_argument("--director", help="the DIRECTOR folder, which must be read-only inside a container (--probe)")
    ap.add_argument("--launch-days", type=int, default=30, help="launch folders: transcripts of the last N days (default 30)")
    ap.add_argument("--home", help=argparse.SUPPRESS)  # tests: another user folder
    ap.add_argument("--variant-tools", help=argparse.SUPPRESS)  # tests: another tools folder for VARIANT.json hooks
    ap.add_argument("--managed", help=argparse.SUPPRESS)  # tests: another managed-settings.json
    ap.add_argument("--path-claude", action="append", help=argparse.SUPPRESS)  # tests: these instead of PATH
    ap.add_argument("--fs-root", default="/", help=argparse.SUPPRESS)  # tests: where /.dockerenv is looked for
    ap.add_argument("--egress", default="example.com:443", help=argparse.SUPPRESS)  # tests: a host:port that must fail
    ap.add_argument("--dns-name", default="example.com", help=argparse.SUPPRESS)  # tests: a name that must not resolve
    ap.add_argument("--licenses", metavar="FILE", help="tool licenses / trials with an expiry date (JSON or Markdown)")
    ap.add_argument("--license-days", type=int, default=3, help="warn when fewer days than this are left (default 3)")
    ap.add_argument("--licenses-only", action="store_true", help="run only the --licenses check (no worktree needed)")
    ap.add_argument("--lang-config", metavar="director_work.json", help="4.0.0: the project's language setting "
                    "(default: found from --director or the worktree); the rules and INDEX.md must copy its label")
    ap.add_argument("--today", help=argparse.SUPPRESS)  # tests: the date to count from
    ap.add_argument("--version-lag", action="store_true", help="4.0.0 R-09: run only the check how far this project's "
                    "rules version is behind the latest release (gh api, read only; docs/15_upgrading.md)")
    ap.add_argument("--config", help="--version-lag: director_work.json with \"version_lag\": {\"repo\": \"<owner>/<repo>\"}")
    ap.add_argument("--upstream", help="--version-lag: <owner>/<repo> of the rules pack (instead of the config)")
    ap.add_argument("--latest", help="--version-lag: the latest version, given by hand (no gh call)")
    ap.add_argument("--local-version", help="--version-lag: this project's rules version (default: VERSION or "
                    "INSTALL_MANIFEST.json under --repo)")
    ap.add_argument("--gh", help=argparse.SUPPRESS)  # tests: another gh program (a .py runs with this Python)
    ap.add_argument("--rules-load", action="store_true", help="4.0.0 B7 N11: run only the check that every session "
                    "and subagent has a rule-load record (runtime.rules_load of --config)")
    ap.add_argument("--rules-load-record", metavar="LOG", help="4.0.0 B7 N11: hook use, append the stdin JSON to LOG")
    ap.add_argument("--guard-table", nargs="*", metavar="NAME=FOLDER", help="6.0.0 (KI-479): only the table of what each platform does when "
                    "its guard is late or does not start (default: this one)")
    ap.add_argument("--guard-doc", metavar="FILE", help="--guard-table: the document that has the table; exit 1 when it is out of date")
    ap.add_argument("--block-overrides", metavar="AUDIT_LOG", help="5.0.0 KI-188: run only the false-block count: per "
                    "rule, the stops in the action log that then ran as they were (rules_purpose_check.py overrides)")
    ap.add_argument("--health", action="store_true", help="5.0.0 C3W hook #3: run only the size limits, rule overrides "
                    "and future record times (reminders, exit 0)")
    ap.add_argument("--memory-index", metavar="FILE", help="the memory index to measure (MEMORY.md; 6144 bytes)")
    ap.add_argument("--audit-log", metavar="LOG", help="the audit log to list kind=rule_override lines from")
    ap.add_argument("--time-file", action="append", metavar="FILE", help="a record file whose times must not be in "
                    "the future (RESUME_STATE.md, DIRECTOR_LOG.md); more than once for more files")
    ap.add_argument("--now", help=argparse.SUPPRESS)  # tests: the clock for --time-file
    a = ap.parse_args()
    if a.local_checks:  # 6.0.0 (KI-370)
        rows = load("_runtime").local_check_files()
        # KI-420: and run once here, as its gates will: a file can load and still fail when it is asked
        asked = {g: load("_runtime").local_checks(g, {"repo": str(pathlib.Path(a.repo or ".").resolve()), "config": a.config, "text": ""})
                 for g in {g for _, gates, problem in rows if not problem for g in gates}}
        for n, (name, gates, problem) in enumerate(rows):
            said = [] if problem else [f"{g}: {level} {text}" for g in gates for level, text in asked[g] if name in text]
            broken = next((x for x in said if "LOCAL_CHECK_BROKEN" in x), None)
            rows[n] = (name, gates, problem or broken)
            print(f"BROKEN {name}: {problem or broken}" if problem or broken else f"OK {name}: runs in {', '.join(gates)}")
            for line in said if not broken else []:
                print(f"  ~ tried now, {line[:300]}")
        print(f"LOCAL_CHECKS: files={len(rows)} broken={sum(1 for r in rows if r[2])}" + ("" if rows else " (this project has none)"))
        return 1 if any(r[2] for r in rows) else 0
    if a.health:  # 5.0.0 C3W hook #3
        return health_main(a)
    if a.block_overrides:  # 5.0.0 (KI-188)
        return block_overrides(a.block_overrides)
    if a.guard_table is not None:  # 6.0.0 (KI-479)
        lines, code = guard_table(a.guard_table, a.guard_doc)
        print("\n".join(lines))
        return code
    if a.version_lag:  # 4.0.0 R-09
        return version_lag_main(a)
    if a.rules_load_record:  # 4.0.0 B7 (N11)
        return rules_load_record(a.rules_load_record)
    if a.rules_load:
        code, lines = rules_load_check(a.config)
        print("\n".join(lines))
        return code
    today = datetime.date.fromisoformat(a.today) if a.today else datetime.date.today()
    if a.licenses_only:
        if not a.licenses:
            ap.error("--licenses-only needs --licenses FILE")
        try:
            found = license_items(a.licenses, today, a.license_days)
        except (OSError, ValueError) as error:
            print(f"LICENSES: NOT_RUN {type(error).__name__}: {str(error)[:200]}")
            return 2
        for status, name, detail in found:
            print(f"{'INFO' if status == 'ok' else 'WARN':24} {name}: {detail}")
        n = {k: sum(f[0] == k for f in found) for k in ("ok", "expiring", "expired", "bad")}
        print(f"LICENSES: ok={n['ok']} expiring={n['expiring']} expired={n['expired']} bad={n['bad']}")
        return 1 if n["expiring"] or n["expired"] or n["bad"] else 0
    setup = load("setup_project_settings")
    counts = {"ENFORCED": 0, "CONFIGURED_NOT_VERIFIED": 0, "NOT_ENFORCED": 0, "MISSING": 0, "WARN": 0}

    waivers, off = {}, []  # 5.1.0 (KI-306): filled once the config is known; 6.2.0 (KI-651): what is set up and not in force

    def item(status, name, detail, *names):
        """names: other names a waiver may use for this item (a hook's path, its file name)."""
        waiver = load("_runtime").waiver_for(waivers, name, *names) if status in ("NOT_ENFORCED", "MISSING") and waivers else None
        if waiver:
            status, detail = "WAIVED", f"{load('_runtime').waived_text(waiver)}; {detail}"
        counts[status] = counts.get(status, 0) + 1
        off.extend([(name, detail)] if status == "NOT_ENFORCED" and name in PROTECTIONS else [])
        print(f"{status:24} {name}: {detail}")

    top, why = git_top(a.repo or os.getcwd())
    if why:
        print(f"doctor: {why}", file=sys.stderr)
        return 2
    repo = pathlib.Path(top)
    home = pathlib.Path(a.home) if a.home else pathlib.Path.home()
    managed = pathlib.Path(a.managed) if a.managed else pathlib.Path(
        program_files("ProgramFiles", "ClaudeCode", "managed-settings.json") if os.name == "nt" else "/etc/claude-code/managed-settings.json")
    layers = [("user", home / ".claude" / "settings.json"), ("project", repo / ".claude" / "settings.json"),
              ("local", repo / ".claude" / "settings.local.json"), ("managed", managed)]
    data = [(name, read_layer(path)) for name, path in layers]
    print(f"repo={repo.as_posix()} layers={' '.join(f'{n}={p.as_posix()}' for n, p in layers if p.exists()) or 'none'}")
    try:  # the project's director_work.json (rules-load, runtime settings and the pre-tool WARN read it)
        config_error = None
        project_config = pathlib.Path(a.config) if a.config else load("lang_check").find_config(a.director) if a.director else None
        if project_config is None:  # 5.1.0 (KI-304): the one the last setup --apply used, else the only one there
            project_config, how, problem = load("_runtime").project_config(repo)
            if problem:
                config_error = ValueError(problem)
                item("WARN", "config", problem)
            elif how == "remembered":
                print(f"INFO                     config: {project_config.as_posix()} (remembered from the last setup --apply)")
            elif project_config is not None:  # 6.0.0 (KI-367): found by looking, so say which one it is
                print(f"INFO                     config: {project_config.as_posix()} (found; when another one is meant, give it with "
                      "--config, and setup_project_settings.py --apply remembers it)")
    except Exception as error:  # noqa: BLE001 - never stops doctor
        project_config, config_error = None, error
    valid_waivers, notes = load("_runtime").read_waivers(project_config, today)
    waivers.update(valid_waivers)
    for note in notes:
        item("WARN", "waivers", note)
    own_rules, notes = load("_runtime").project_rules(repo, project_config)  # 6.0.0: the project's rules win; shown, never stopped
    for note in notes:
        item("WARN", "project rule", note)
    for name, row in own_rules.items():
        what, safety = load("_runtime").PROJECT_DEFAULTS[name]
        item("WARN" if safety else "INFO", "project rule", f"{name}: {row['use']} ({row['source']}); DW's default: {what}" + (" SAFETY" if safety else ""))

    for name, gates, problem in load("_runtime").local_check_files():  # 6.0.0 (KI-370)
        if problem:
            item("WARN", "local check", f"tools/local_checks/{name} never runs: {problem} (docs/15)")
        else:
            print(f"INFO                     local check {name}: runs in {', '.join(gates)}")

    # versions
    effective, via = None, "none"
    if os.environ.get("CLAUDE_CODE_EXECPATH"):
        effective, via = os.environ["CLAUDE_CODE_EXECPATH"], "CLAUDE_CODE_EXECPATH"
    elif exe_of_pid(os.environ.get("CLAUDE_PID")):
        effective, via = exe_of_pid(os.environ.get("CLAUDE_PID")), "CLAUDE_PID"
    on_path = a.path_claude if a.path_claude is not None else path_claudes()
    others = [] if a.path_claude is not None else other_claudes(on_path)
    if effective is None and on_path:
        effective, via = on_path[0], "PATH"
    version = version_of(effective)
    print(f"VERSION                  effective {show(version)} via {via}" + (f" ({pathlib.Path(effective).as_posix()})" if effective else ""))
    for exe in on_path:
        found = version_of(exe)
        print(f"VERSION                  PATH {show(found)} ({pathlib.Path(exe).as_posix()})")
        if found and found < ON_FAILURE:
            item("WARN", "old claude on PATH", f"{show(found)} < 2.1.295 at {pathlib.Path(exe).as_posix()}: a broken hook "
                 "lets calls through there; whether to remove or update it is the PO's call")
    for exe in others:
        print(f"VERSION                  other {show(version_of(exe))} ({pathlib.Path(exe).as_posix()}, not on PATH)")

    # hooks
    platform = platform_guards(item, repo, home, project_config, a.variant_tools)  # 6.0.0 (KI-444): not Claude Code: its own files, asked above
    director_ids(item, project_config, home, platform is None)
    disabled = [name for name, d in data if d.get("disableAllHooks") is True]
    hooks = {event: [e for _, d in data for e in ((d.get("hooks") or {}).get(event) or []) if isinstance(e, dict)]
             for event in ("PreToolUse",) + setup.POST_EVENTS}
    found = setup.guard_entries({"hooks": {"PreToolUse": hooks["PreToolUse"]}}) if platform is None else []
    pre_tool = [e for e in found if is_pre_tool(e)]  # 4.0.0 (cld ruling 4): the B7 hook is its own item
    guards = [e for e in found if not is_pre_tool(e)]
    command = setup.hook_command(guards[0]) if guards else None
    wrapper, own = config_value(project_config, "guard_wrapper"), None  # 5.1.0 (KI-305): the project's own guard script
    if isinstance(wrapper, str) and wrapper.strip() and platform is None:
        own = next(iter(load("_runtime").wrapper_entries({"hooks": {"PreToolUse": hooks["PreToolUse"]}}, wrapper)), None)
    for layer, event, name, path in missing_hook_scripts(data, repo):  # 5.0.0 KI-044: never silent
        item("NOT_ENFORCED", "hook script", f"{layer} {event} runs {name}, but {path.as_posix()} does not exist: that "
             "protection is off (a partial install?)")
    for gap in install_gaps(repo, variant=a.variant_tools, director=a.director, home=home, layers=data if platform is None else [*data, *platform[0]]):
        waived = len(gap) > 3 and load("_runtime").waiver_for(waivers, *gap[3])
        item(gap[0], "install", gap[1], *(gap[3] if len(gap) > 3 else ()))
        if len(gap) > 2 and gap[2] and not waived:  # 5.0.0 S5 (KI-240): the variant's own rebuild command
            print(f"{'':24} 重建: {gap[2]}")
    if platform is not None:
        pass  # said by platform_guards
    elif disabled:
        item("NOT_ENFORCED", "hook_guard", f"disableAllHooks is true in the {', '.join(disabled)} settings")
    elif own:
        own_command = load("_runtime").wrapper_command(own, wrapper)
        works, detail = load("_runtime").wrapper_works(own_command, str(repo))
        under, _ = load("_runtime").wrapper_version(own_command, repo)
        ours = next((v for v in (local_rules_version(HERE.parent)[0], local_rules_version(HERE)[0]) if v), None)
        item("ENFORCED" if works else "NOT_ENFORCED", "hook_guard", f"{wrapper} stands in for hook_guard.py (director_work.json "
             f"guard_wrapper), matcher {own.get('matcher')!r}: {detail}; DIRECTOR-WORK under it: {under or 'version unknown'}")
        if under and ours and parse_rules_version(under) and parse_rules_version(ours) \
                and compare_rules_versions(parse_rules_version(under), parse_rules_version(ours)) == -1:
            item("WARN", "hook_guard", f"{wrapper} runs on DIRECTOR-WORK {under}, this doctor is {ours}: update the tools under it")
        if guards and works:
            item("WARN", "hook_guard", f"hook_guard.py runs beside {wrapper}, so what the wrapper allows is still stopped; "
                 "setup_project_settings.py --apply takes it out")
    elif not guards or not command:
        item("MISSING", "hook_guard", "no PreToolUse entry runs hook_guard.py (setup_project_settings.py --runtime-guard)")
    elif guards[0].get("matcher") != "*" or setup.guard_hook(guards[0]).get("onFailure") != "block" or not setup.profile_arg(command):
        item("MISSING", "hook_guard", f"entry has matcher {guards[0].get('matcher')!r}, onFailure "
             f"{setup.guard_hook(guards[0]).get('onFailure')!r}, profile {setup.profile_arg(command)!r}; wanted *, block and a profile")
    else:
        works, detail = setup.hook_works(command, setup.protect_arg(command))
        if not works:
            item("NOT_ENFORCED", "hook_guard", f"the hook did not answer as it must ({detail})")
        elif version is None:
            item("CONFIGURED_NOT_VERIFIED", "hook_guard", f"hook test passed ({detail}); claude version unknown, "
                 "onFailure needs >= 2.1.295")
        elif version < ON_FAILURE:
            item("NOT_ENFORCED", "hook_guard", f"claude {show(version)} < 2.1.295 has no onFailure: a broken hook lets calls through")
        else:
            item("ENFORCED", "hook_guard", f"hook test passed ({detail}), mode {setup.mode_arg(command)}, onFailure block, "
                 f"claude {show(version)}")
    pre_command = setup.hook_command(pre_tool[0]) if pre_tool else None
    if platform is not None:
        pass
    elif pre_tool and disabled:
        item("NOT_ENFORCED", "hook_guard pre-tool", f"disableAllHooks is true in the {', '.join(disabled)} settings")
    elif pre_tool:
        works, detail = pre_tool_works(pre_command)
        item("ENFORCED" if works else "NOT_ENFORCED", "hook_guard pre-tool",
             f"hook test {'passed' if works else 'failed'} ({detail}), matcher {pre_tool[0].get('matcher')!r}")
    else:
        # merge B8 (base bump ruling 5): a project that already guards, or sets danger rules or roles, expects it: WARN
        wanted = [why for why, yes in (("another hook_guard entry is installed", guards),
                                       ("runtime.danger is set", "danger" in runtime_keys(project_config)),
                                       ("runtime.roles is set", "roles" in runtime_keys(project_config))) if yes]
        if wanted:
            item("WARN", "hook_guard pre-tool", f"no PreToolUse entry runs hook_guard.py --hook pre-tool, while "
                 f"{', '.join(wanted)} (danger rules and DW6 not in force; docs/15)")
        else:
            print("INFO                     hook_guard pre-tool: no PreToolUse entry runs hook_guard.py --hook pre-tool "
                  "(danger rules and DW6 not in force; docs/15)")
    if os.name == "nt" and (guards or pre_tool or own) and not disabled:
        bash = git_bash()
        if version and version >= GIT_BASH_FIX:
            item("ENFORCED", "hook without Git Bash", f"claude {show(version)} >= 2.1.310")
        elif bash:
            item("ENFORCED", "hook without Git Bash", f"Git Bash found at {pathlib.Path(bash).as_posix()}")
        else:
            item("NOT_ENFORCED", "hook without Git Bash", f"claude {show(version)} < 2.1.310 and no Git Bash: some hook commands are skipped")
    if (guards or own) and not disabled:
        covers = (own or guards[0]).get("matcher")
        if not matches(covers, "Bash"):
            item("NOT_ENFORCED", "Monitor commands", "the hook_guard matcher does not cover Bash")
        elif version and version >= MONITOR:
            item("ENFORCED", "Monitor commands", f"claude {show(version)} >= 2.1.314 sends them through the hook")
        else:
            item("NOT_ENFORCED", "Monitor commands", f"claude {show(version)} < 2.1.314: Monitor commands skip the hook")

    # 5.1.0 (KI-312): terminal tools of MCP servers: what the matcher covers, against the ones this project was seen to use
    guarding = [e.get("matcher") for e in found + ([own] if own else [])]
    mcp_seen = mcp_terminals(data, setup)
    open_mcp = [t for t in mcp_seen if not any(matches(m, t) for m in guarding)]
    if guarding and not disabled:
        if open_mcp:
            item("WARN", "MCP terminals", f"the hook_guard matcher does not cover {', '.join(open_mcp[:8])}"
                 f"{f' and {len(open_mcp) - 8} more' if len(open_mcp) > 8 else ''}: a command stopped in Bash runs there "
                 "(setup_project_settings.py --apply renews the matcher)")
        elif not any(matches(m, "mcp__x__start_process") for m in guarding):
            print("INFO                     MCP terminals: the hook_guard matcher covers none; setup_project_settings.py --apply renews it")

    # action log
    posts = {event: [setup.hook_command({"hooks": [h]}) or h.get("command", "") for e in hooks[event]
                     for h in e.get("hooks") or [] if isinstance(h, dict) and "audit_log.py" in str(h.get("command", ""))]
             for event in setup.POST_EVENTS}
    # 5.0.0 (KI-206): read --log as the hook shell does ("double", 'single', '\'' alike; the cld variant, KI-205)
    logs = {p for cmds in posts.values() for c in cmds for p in [setup.hook_option(c, "--log")] if p is not None}
    used_log = None  # 5.1.0 (KI-319): the log tool_use.py reads older runs from
    if platform is not None:
        used_log = platform[1]
    elif disabled:
        item("NOT_ENFORCED", "audit_log", f"disableAllHooks is true in the {', '.join(disabled)} settings")
    elif not all(posts.values()):
        item("MISSING", "audit_log", "no audit_log.py hook for " + ", ".join(e for e, c in posts.items() if not c))
    elif len(logs) != 1:
        item("MISSING", "audit_log", f"the hooks name {len(logs)} logs; wanted one")
    else:
        try:
            log = pathlib.Path(load("audit_log").expand(logs.pop(), repo))  # {worktree} / {container} as the hook does
        except ValueError as error:
            log, problem = None, str(error)
        if log is None:
            item("MISSING", "audit_log", problem)
        elif not log.exists() or (log.is_file() and log.stat().st_size == 0):  # 3.0.0 (G2): verify calls an empty log EMPTY
            item("CONFIGURED_NOT_VERIFIED", "audit_log", f"hooks set; {log.as_posix()} has no entries yet")
        else:
            used_log = log
            done = subprocess.run([sys.executable, "-I", "-X", "utf8", str(HERE / "audit_log.py"), "verify", "--log", str(log)],
                                  capture_output=True, encoding="utf-8", errors="replace")
            last = (done.stdout.strip().splitlines() or [""])[-1]
            item("ENFORCED" if done.returncode == 0 else "NOT_ENFORCED", "audit_log", last or f"verify exit {done.returncode}")

    # permissions, env, mode
    profile = setup.profile_arg(command) if command else None
    smap = setup.sessions_arg(command) if command else None
    profiles = profile
    if profile in setup.PROFILES and smap:
        try:
            profiles = sorted(set(setup.session_profiles(pathlib.Path(smap), profile)) | {profile})
            print(f"INFO                     sessions: {smap} gives {', '.join(profiles)}")
        except SystemExit as error:
            item("MISSING", "sessions file", str(error))
            profiles = None
    if profile in setup.PROFILES and profiles:
        mode = setup.mode_arg(command)
        rules = setup.load_guard_rules()
        wanted = setup.wanted_permissions(rules, profiles, mode)
        have = {k: [p for _, d in data for p in ((d.get("permissions") or {}).get(k) or []) if isinstance(d.get("permissions"), dict)]
                for k in wanted}
        missing = {k: [p for p in v if p not in have[k]] for k, v in wanted.items()}
        ours = setup.rule_permissions(rules)
        stray = {k: [p for p in have[k] if p in ours and p not in wanted[k]] for k in wanted}
        if any(stray.values()):  # a rule permission the mode does not want still stops the call (H04)
            item("MISSING", "permissions", ", ".join(f"{len(v)} rule permission(s) in permissions.{k}" for k, v in stray.items() if v)
                 + f" that {mode} mode does not want (they would still stop the call; setup_project_settings.py --apply)")
        elif mode == "remind" and not any(missing.values()):
            item("CONFIGURED_NOT_VERIFIED", "permissions", "remind mode: only the secret rules' deny is written; other "
                 "flagged calls run with a reminder")
        elif any(missing.values()):
            item("MISSING", "permissions", ", ".join(f"{len(v)} of permissions.{k}" for k, v in missing.items() if v)
                 + f" for the {profile} profile" + (" with the sessions file" if smap else ""))
        else:
            item("CONFIGURED_NOT_VERIFIED", "permissions", f"every {profile} deny / ask rule is set (Claude Code applies "
                 "them; this run does not)")
    env = {}
    for _, d in data:
        env.update(d.get("env") if isinstance(d.get("env"), dict) else {})
    if str(env.get(SCRUB)) != "1":
        item("MISSING", "env_scrub", f"env.{SCRUB} is not 1")
    elif not a.probe:
        item("CONFIGURED_NOT_VERIFIED", "env_scrub", f"{SCRUB}=1; run doctor --probe from Claude's Bash tool to check")
    else:
        names = credential_names()
        if names:
            item("NOT_ENFORCED", "env_scrub", f"{len(names)} credential-like variable(s) still here (names only): {', '.join(names)}")
        else:
            item("ENFORCED", "env_scrub", "no credential-like variable names in this process")
    mode = None
    for _, d in data:
        if isinstance(d.get("permissions"), dict) and d["permissions"].get("defaultMode"):
            mode = d["permissions"]["defaultMode"]
    if mode == "bypassPermissions":
        item("WARN", "permission mode", "defaultMode is bypassPermissions: only the hook and deny / ask rules stand")
    chosen = last_mode(repo)  # 6.0.0 (KI-386)
    if chosen and chosen != (mode or "default"):
        item("WARN", "permission mode", f"最近一次對話用的模式是 {chosen}，設定檔寫的是 {mode or 'default（沒寫）'}：照使用者選的改設定檔，或告訴他這次不一樣")
    for name, target in missing_imports(repo):
        item("WARN", "rules file", f"{name} 裡的 @{target} 找不到，那一份規則沒有載進來：改對路徑或拿掉那一行")

    # isolation, worktree, pause, review
    container = in_container(pathlib.Path(a.fs_root))
    *dirs, git_error = git_dirs(repo)
    mode = git_mode(dirs) if container else None
    if git_error and mode != "shared":  # 4.0.0 B9e: git could not tell which .git this is; say so, decide nothing
        mode = "unknown"
    if container and mode == "unknown":
        item("CONFIGURED_NOT_VERIFIED", "isolation", f"git rev-parse failed: {git_error}; the own .git (K1) check cannot be done")
    elif container and not a.probe and mode == "shared":
        item("NOT_ENFORCED", "isolation", "container: K1 shared .git (run_worker --git-common): the worker can change "
             "every branch and tag of the repository; use run_worker --clone")
    elif container and not a.probe:
        item("CONFIGURED_NOT_VERIFIED", "isolation", "in a container; run doctor --probe --director DIR to check its limits")
    elif container:
        checks = [("root read-only", not can_write(a.fs_root)),
                  ("DIRECTOR read-only", bool(a.director) and pathlib.Path(a.director).is_dir() and not can_write(a.director)),
                  (f"no connection to {a.egress}", not can_connect(a.egress)),
                  (f"{a.dns_name} does not resolve", not can_resolve(a.dns_name)),
                  ("own .git (K1)", mode != "shared"),
                  ("no credential names", not credential_names())]
        failed = [name for name, ok in checks if not ok]
        item("NOT_ENFORCED" if failed else "ENFORCED", "isolation", "container: " + ", ".join(
            f"{name} {'FAIL' if name in failed else 'ok'}" for name, _ in checks)
             + (" (no --director given)" if not a.director else ""))
    else:
        item("NOT_ENFORCED", "isolation", "native Windows, no OS-level isolation for shell" if os.name == "nt"
             else "no container: no OS-level isolation for shell")
    if profile == "director":
        print("INFO                     worktree: director profile, not checked")
    else:
        linked = dirs[0] and dirs[1] and os.path.normcase(dirs[0]) != os.path.normcase(dirs[1])
        if git_error:
            item("CONFIGURED_NOT_VERIFIED", "worktree", f"git rev-parse failed: {git_error}")
        elif mode == "clone":
            item("ENFORCED", "worktree", "the worker's own clone (worker_clone.sh)")
        else:
            item("ENFORCED" if linked else "NOT_ENFORCED", "worktree",
                 "a linked worktree of its own" if linked else "this is the main checkout, not a worker's own worktree")
    if command and setup.pause_arg(command):
        flag = pathlib.Path(setup.pause_arg(command))
        try:
            first = flag.read_text(encoding="utf-8", errors="replace").splitlines()[:1] if flag.exists() else None
        except OSError:
            first = ["(flag unreadable)"]
        print(f"INFO                     pause: {'on: ' + (first[0][:200] if first else '') if first is not None else 'off'} ({flag.as_posix()})")
    if command and setup.review_arg(command):
        print("INFO                     review: on; each review is one claude -p call (no money, uses subscription quota)")

    # launch folders: settings are read only where a session starts
    trees = list(setup.worktrees(repo))
    counts_by = launch_counts(home, trees, a.launch_days)
    if counts_by is None:
        print(f"INFO                     launch folders: no {(home / '.claude' / 'projects').as_posix()}, not checked")
    else:
        guarded = {}
        for tree in trees:
            local = read_layer(tree / ".claude" / "settings.local.json")
            shared = read_layer(tree / ".claude" / "settings.json")
            guarded[tree] = bool(setup.guard_entries(local) or setup.guard_entries(shared) or isinstance(wrapper, str) and any(
                load("_runtime").wrapper_entries(layer, wrapper) for layer in (local, shared)))
            n, last = counts_by.get(tree, [0, ""])
            print(f"INFO                     launch: {tree.as_posix()} sessions={n}{f' last={last}' if last else ''} "
                  f"hook_guard={'yes' if guarded[tree] else 'no'}")
        started = [t.as_posix() for t in trees if counts_by.get(t, [0])[0]] or ["none"]
        idle = [t.as_posix() for t in trees if guarded[t] and not counts_by.get(t, [0])[0]]
        if idle:  # 5.1.0 (KI-316): one line, however many old worktrees there are
            item("WARN", "settings unread", f"{', '.join(idle[:3])}{f' and {len(idle) - 3} more' if len(idle) > 3 else ''} "
                 f"({len(idle)} worktree(s)): a hook_guard entry, but no session started there in {a.launch_days} days; "
                 f"settings are read only from the launch folder (sessions start in: {', '.join(started)})")
        for tree in trees:
            n = counts_by.get(tree, [0])[0]
            if n and not guarded[tree] and any(guarded.values()):
                item("WARN", "launch folder unguarded", f"{n} session(s) started in {tree.as_posix()}, whose settings have "
                     "no hook_guard entry, while another worktree has one (setup_project_settings.py --session-map)")
    if a.licenses:
        try:
            for status, name, detail in license_items(a.licenses, today, a.license_days):
                if status == "ok":
                    print(f"INFO                     {name}: {detail}")
                else:
                    item("WARN", name, detail)
        except (OSError, ValueError) as error:
            item("WARN", "licenses", f"{a.licenses} not read: {type(error).__name__}: {str(error)[:200]}")
    try:  # 4.0.0 (P-LANG): a reminder, counted as WARN
        said = lang_mismatches(a.lang_config, a.director, repo)
    except Exception as error:  # noqa: BLE001 - never stops doctor
        said = [f"not checked ({type(error).__name__})"]
    for detail in said:
        counts["WARN"] += 1
        print(f"~ WARN LANG_MISMATCH {detail}")
    try:  # 4.0.0 B7 (N11): only for a project that has a director_work.json; a reminder, counted as WARN
        if config_error is not None:
            raise config_error
        config = project_config
        loaded = rules_load_check(config)[1] if config else []
    except Exception as error:  # noqa: BLE001 - never stops doctor
        loaded = [f"~ WARN RULES_LOAD_UNKNOWN not checked ({type(error).__name__})"]
    for text in loaded:
        if text.startswith(("~ WARN", "✗ FAIL")):
            counts["WARN"] += 1
            print("~ WARN " + text.split(" ", 2)[2])
        else:
            print(f"INFO                     {text}")
    # merge B8 (RULING_B8 B8c item 2): the runtime settings only a platform can fill; NOT_SET is a WARN
    if project_config:
        try:
            rt_mod = load("_runtime")
            rt_settings, rt_base = rt_mod.load_runtime(str(project_config))
            for status, name, detail in rt_mod.settings_report(rt_settings):
                if status == "NOT_SET":
                    item("WARN", f"runtime {name}", f"NOT_SET: {detail}")
            usage = rt_settings.get("usage") or {}
            item("OK", "runtime usage lines", f"warn_pct={usage.get('warn_pct')} stop_pct={usage.get('stop_pct')} "
                 "(this week's wrap-up and stop lines, from runtime.usage; the PO may change them each week, 5.0.0 KI-163)")
            gate_mod = load("stop_gate")  # 5.0.0 (KI-045, KI-046): what the closing check will read
            todo, why = gate_mod.todo_items(rt_settings, rt_base)
            if todo is None:
                item("WARN", "stop_gate todo", f"TODO_UNKNOWN {why}: the stop is blocked once until the list can be "
                     f"read (add a `## {rt_settings['stop_gate'].get('todo_heading') or 'TODO'}` section, "
                     "templates/RESUME_STATE.md)")
            else:
                print(f"INFO                     stop_gate todo: {len(todo)} item(s), "
                      f"{sum(state == 'open' for _, state in todo)} open")
            need, note = gate_mod.needed_windows(rt_settings, rt_base)
            if need is None:
                item("WARN", "stop_gate wake windows", note.replace("~ WARN ", ""))
            else:
                print(f"INFO                     stop_gate wake windows: {', '.join(need) or 'none'} "
                      f"({'the usage record reports them' if rt_settings['stop_gate'].get('wake_windows', 'auto') == 'auto' else 'runtime.stop_gate.wake_windows'})")
        except ValueError as error:
            item("WARN", "runtime settings", f"cannot read: {error}")
        except Exception as error:  # noqa: BLE001 - never stops doctor
            item("WARN", "runtime settings", f"not checked ({type(error).__name__}: {str(error)[:200]})")
    else:
        print("INFO                     runtime settings: no director_work.json, not checked (_runtime.py --check)")
    now = datetime.datetime.fromisoformat(a.now) if a.now else None
    for status, name, detail in health_rows(repo, a.memory_index, a.audit_log, a.time_file or (), now):  # C3W hook #3
        if status == "WARN":
            item("WARN", name, detail)
        else:
            print(f"INFO                     {name}: {detail}")
    try:  # 5.1.0 (KI-319): tools that are in place but nobody runs: a note, never counted
        tool_use = load("tool_use")
        director = load("_runtime").tool_home(repo, project_config) or (pathlib.Path(a.director) if a.director else None)
        if director is None:
            print("INFO                     tool use: no director_work.json and no DIRECTOR folder, not checked")
        else:
            layers = [layer for _, layer in (data if platform is None else platform[0])]
            listed = [r for rows in load("variant_info").variant_values("hooks", a.variant_tools)[0].values() if isinstance(rows, list) for r in rows if isinstance(r, dict)]
            nowhere = load("variant_info").no_hook_file(a.variant_tools) if platform and not layers else ""  # 6.1.0 (KI-560): no moment can be connected here
            print(f"NOTE                     hooks: 這個平台沒有掛鉤，各時機不會自動檢查，也沒有東西可以接上：{nowhere}" if nowhere else
                  "\n".join(tool_use.moments(director, layers, listed, wrapper)))  # 6.1.0 (KI-560)
            places = [p / "tools" for p in (a.director and pathlib.Path(a.director), director, repo / "DIRECTOR") if p]
            print("\n".join(tool_use.lines(director, project_config, tool_use.tools_folder(*places), used_log, layers))
                  or "INFO                     tool use: every tool that belongs to a step was run in this project")
            print("\n".join(tool_use.every_tool(director, project_config, used_log) + [f"{'':25}{line[2:]}" for line in tool_use.due(director, project_config)]))
    except Exception as error:  # noqa: BLE001 - never stops doctor
        print(f"INFO                     tool use: not checked ({type(error).__name__})")
    c = counts
    keep_off(repo, a.director, project_config, off)
    print(f"DOCTOR: enforced={c['ENFORCED']} not_verified={c['CONFIGURED_NOT_VERIFIED']} not_enforced={c['NOT_ENFORCED']} "
          f"missing={c['MISSING']} warn={c['WARN']}" + (f" waived={c['WAIVED']}" if c.get("WAIVED") else ""))
    return 1 if c["NOT_ENFORCED"] or c["MISSING"] else 0


# 4.0.0 R-09: how far the rules pack this project uses is behind the latest published release (docs/15_upgrading.md).
# Version rule: <major>.<minor>.<patch>[+|-<label>.<n>], a leading v allowed, the
# label letters only (cld, cdx, agy, ds, ...); + is the 4.0.0 variant mark (PEP 440 local version, 4.0.0+cld.2),
# - the old one, both read the same. The lag is counted on <major>.<minor> only: a variant build
# 3.0.0-cld.2 is the cld variant of base 3.0.0, so it is 0 MINOR behind 3.0.0. With the same label, the -<label>.<n>
# serial is compared too (an INFO, never a WARN). Same MAJOR: 2-3 MINOR behind WARN, 4 or more FAIL. Behind by
# MAJOR: 1 MAJOR is a WARN (upgrade by the CHANGELOG migration section), FAIL when the new MAJOR is already at .4 or
# later, or 2 or more MAJOR behind.
LAG_SHAPE = re.compile(r"^v?(\d+)\.(\d+)\.(\d+)(?:[+-]([A-Za-z]+)\.(\d+))?$")
LAG_WARN_MINOR, LAG_FAIL_MINOR = 2, 4


def parse_rules_version(text):
    """(major, minor, patch, label, n) of a rules-pack version (label "" and n 0 without a suffix), or None."""
    m = LAG_SHAPE.match((text or "").strip())
    if not m:
        return None
    major, minor, patch, label, n = m.groups()
    return int(major), int(minor), int(patch), (label or "").lower(), int(n or 0)


def compare_rules_versions(a, b):
    """-1 / 0 / 1 for parsed versions a and b, or None when they cannot be ordered (different labels, same base).
    The base x.y.z decides first; a plain x.y.z and its x.y.z-<label>.n are the same base (0); the same label orders
    by n."""
    if a[:3] != b[:3]:
        return -1 if a[:3] < b[:3] else 1
    if not a[3] or not b[3]:
        return 0
    if a[3] != b[3]:
        return None
    return (a[4] > b[4]) - (a[4] < b[4])


def version_lag(local, latest):
    """(status OK / WARN / FAIL, detail) for two version strings; status UNKNOWN when one cannot be read."""
    a, b = parse_rules_version(local), parse_rules_version(latest)
    if not a or not b:
        bad = local if not a else latest
        return "UNKNOWN", f"version {bad!r} is not <major>.<minor>.<patch>[+<label>.<n>]"
    major = b[0] - a[0]
    minor = b[1] - a[1] if major == 0 else b[1]
    order = compare_rules_versions(a, b)
    serial = b[4] - a[4] if a[3] and a[3] == b[3] and a[:3] == b[:3] else 0
    detail = f"local={local} latest={latest} major_behind={max(major, 0)} " + (
        f"new_major_at_minor={b[1]}" if major > 0 else f"minor_behind={max(minor, 0)}")
    if serial > 0:
        detail += f" serial_behind={serial}"
    if order is None:
        detail += f" (labels differ: {a[3]} / {b[3]}; the base version is compared)"
    if major < 0 or (major == 0 and minor <= 0):
        return "OK", detail + (" (local is newer)" if order == 1 else "")
    if major >= 2 or (major == 1 and b[1] >= LAG_FAIL_MINOR) or (major == 0 and minor >= LAG_FAIL_MINOR):
        return "FAIL", detail
    if major == 1 or minor >= LAG_WARN_MINOR:
        return "WARN", detail
    return "OK", detail


def local_rules_version(repo):
    """The rules version a project records: <repo>/VERSION (a rules checkout), else the "version" of
    <repo>/tools/INSTALL_MANIFEST.json or <repo>/INSTALL_MANIFEST.json (install.py); (version, where) or (None, why)."""
    root = pathlib.Path(repo)
    if (root / "VERSION").is_file():
        return (root / "VERSION").read_text(encoding="utf-8-sig").strip(), "VERSION"
    for place in (root / "tools" / "INSTALL_MANIFEST.json", root / "INSTALL_MANIFEST.json"):
        if place.is_file():
            try:
                value = json.loads(place.read_text(encoding="utf-8-sig")).get("version")
            except (OSError, ValueError, AttributeError):
                value = None
            if value:
                return str(value).strip(), place.relative_to(root).as_posix()
    return None, f"no VERSION or INSTALL_MANIFEST.json in {root}"


def lag_upstream(config_path):
    """"version_lag": {"repo": "<owner>/<repo>"} of director_work.json, else "release": {"gh_repo"}; None if unset."""
    if not config_path:
        return None
    try:
        data = json.loads(pathlib.Path(config_path).read_text(encoding="utf-8-sig"))
    except (OSError, ValueError):
        return None
    if not isinstance(data, dict):
        return None
    for block, key in (("version_lag", "repo"), ("release", "gh_repo")):
        value = data.get(block, {}).get(key) if isinstance(data.get(block), dict) else None
        if isinstance(value, str) and re.fullmatch(r"[\w.-]+/[\w.-]+", value):
            return value
    return None


def latest_release(upstream, gh=None, timeout=30):
    """(tag of the latest release, None) from `gh api repos/<owner>/<repo>/releases/latest`, or (None, why). Read
    only. gh: another program to run (tests; a .py file runs with this Python)."""
    program = gh or shutil.which("gh")
    if not program:
        return None, "gh not found (install the GitHub CLI or pass --latest)"
    argv = [sys.executable, program] if str(program).endswith(".py") else [program]
    try:
        done = subprocess.run(argv + ["api", f"repos/{upstream}/releases/latest", "--jq", ".tag_name"],
                              capture_output=True, encoding="utf-8", errors="replace", timeout=timeout,
                              stdin=subprocess.DEVNULL)
    except (OSError, subprocess.TimeoutExpired) as error:
        return None, f"gh did not answer: {type(error).__name__}"
    tag = (done.stdout or "").strip().splitlines()[-1:] if done.returncode == 0 else []
    if not tag or not tag[0].strip():
        return None, f"gh api exit {done.returncode}: {(done.stderr or done.stdout or '').strip()[:160]}"
    return tag[0].strip(), None


def version_lag_main(a):
    """doctor.py --version-lag: one check, no git worktree needed. Exit 1 only on FAIL; UNKNOWN never fails."""
    local, where = (a.local_version, "--local-version") if a.local_version else local_rules_version(a.repo or os.getcwd())
    if not local:
        print(f"~ WARN VERSION_LAG_UNKNOWN local version not found: {where}")
        print("VERSION_LAG: UNKNOWN")
        return 0
    latest, why = a.latest, None
    if not latest:
        upstream = a.upstream or lag_upstream(a.config)
        if not upstream:
            latest, why = None, "no upstream repository: pass --upstream <owner>/<repo> or set \"version_lag\": {\"repo\"}"
        else:
            latest, why = latest_release(upstream, a.gh)
    if not latest:
        print(f"~ WARN VERSION_LAG_UNKNOWN local={local} ({where}); latest not read: {why}")
        print("VERSION_LAG: UNKNOWN")
        return 0
    status, detail = version_lag(local, latest)
    if status == "UNKNOWN":
        print(f"~ WARN VERSION_LAG_UNKNOWN {detail}")
    elif status != "OK":
        print(f"{'~ WARN' if status == 'WARN' else '✗ FAIL'} VERSION_LAG {detail}; upgrade by docs/15_upgrading.md")
    print(f"VERSION_LAG: {status} {detail if status != 'UNKNOWN' else ''}".rstrip())
    return 1 if status == "FAIL" else 0


PRE_TOOL = re.compile(r"--hook\s+[\"']?pre-tool\b")


def is_pre_tool(entry):
    """4.0.0 (cld ruling 4): whether a hook_guard entry is the B7 platform-neutral hook (hook_guard.py --hook
    pre-tool), which has no profile or mode and is checked on its own."""
    return any(isinstance(h, dict) and "hook_guard.py" in str(h.get("command", "")) and PRE_TOOL.search(str(h.get("command", "")))
               for h in entry.get("hooks") or [])


def pre_tool_works(command):
    """Run the B7 pre-tool hook on a call it must allow (git status: exit 0) and one it must block (a forced push:
    exit 2, or the json decision object): (ok, detail)."""
    import shlex  # noqa: PLC0415
    try:
        argv = shlex.split(command or "")
    except ValueError as error:
        return False, f"command does not parse: {error}"
    if not argv:
        return False, "no single hook_guard command in the entry"
    results, ok = [], True
    for name, text, want in (("allow", "git status", "pass"), ("block", "git push --force origin main", "block")):
        call = {"tool_name": "Bash", "tool_input": {"command": text}}
        try:
            done = subprocess.run(argv, input=json.dumps(call), capture_output=True, text=True, encoding="utf-8",
                                  errors="replace", timeout=60, env=dict(os.environ, DW_HOOK_SAMPLE="1"))  # KI-319
            try:
                said = json.loads(done.stdout) if done.returncode == 0 and done.stdout.strip() else {}
            except ValueError:
                said = {}
            said = said if isinstance(said, dict) else {}  # 6.0.0 (KI-365): a deny in the JSON form is a block too
            inner = said.get("hookSpecificOutput") if isinstance(said.get("hookSpecificOutput"), dict) else {}
            got = "block" if done.returncode == 2 or said.get("decision") == "block" or inner.get("permissionDecision") == "deny" \
                else "pass" if done.returncode == 0 else f"exit {done.returncode}"
        except (OSError, subprocess.TimeoutExpired) as error:
            got = type(error).__name__
        results.append(f"{name}={got}")
        ok = ok and got == want
    return ok, " ".join(results)


# 4.0.0 B7 (N11): were the rules really loaded? The platform says which rule files it loaded (Claude Code: an
# InstructionsLoaded-type hook event, NOT_VERIFIED); a variant wires that event to --rules-load-record. The base names no
# platform: the log paths and field names come from runtime.rules_load.
def record_named(path):
    """Whether the project says that PATH (resolved) is where this record goes: runtime.rules_load of its director_work.json, or the command of a
    hook that is installed (an adapter's own setup may have been given another file than the config names)."""
    rt, info, same = load("_runtime"), load("variant_info"), os.path.normcase(str(path))
    here = pathlib.Path(os.environ.get("CLAUDE_PROJECT_DIR") or os.getcwd())
    near = rt.project_state(path.parent)
    for config in (rt.project_config(here)[0], near and near.parent / rt.CONFIG_NAME):
        try:
            settings, base = rt.load_runtime(str(config)) if config and pathlib.Path(config).is_file() else ({}, None)
        except ValueError:
            continue
        for key in ("log", "sessions_log"):
            value = (settings.get("rules_load") or {}).get(key)
            if isinstance(value, str) and value and same in {os.path.normcase(os.path.realpath(p)) for p in (rt.at(base, value), base / value)}:
                return True
    top, home, setup = rt.git_folders(here)[0] or here, pathlib.Path.home(), load("setup_project_settings")
    try:
        found = [data for _, data in info.hook_settings(top, home=home) or []]
    except ValueError:
        found = []
    found += [read_layer(p) for p in (top / ".claude" / "settings.json", top / ".claude" / "settings.local.json", home / ".claude" / "settings.json")]
    for data in found:
        for rows in (data.get("hooks") or {}).values():
            for hook in [h for row in rows if isinstance(row, dict) for h in row.get("hooks") or [] if isinstance(h, dict)] if isinstance(rows, list) else []:
                words = [setup.hook_option(hook.get("command"), o) for o in ("--rules-load-record", "--rules-load-log", "--sessions-log")]
                if same in {os.path.normcase(os.path.realpath(top / w)) for w in words if w}:
                    return True
    return False


def not_a_record(log):
    """6.0.0 (KI-488): why LOG is no place for this record, or "". Any path was taken before, so this option was a way to write into any file."""
    path = pathlib.Path(os.path.realpath(log))
    parts = {part.lower() for part in path.parts}
    if ".git" in parts or load("consent").FOLDER in parts:
        return "that is git's own folder or the record of what the user agreed to"
    temp = pathlib.Path(os.path.realpath(tempfile.gettempdir()))
    ours = path.suffix.lower() in (".jsonl", ".ndjson", ".log") and (path.parent.name == ".dw_state" or temp in path.parents)
    if not ours and not record_named(path):
        return ("only a .jsonl in the .dw_state folder of the project, a file that runtime.rules_load (log, sessions_log) of director_work.json or an "
                "installed hook names, or one in the temp folder; write it in director_work.json when this is the right place")
    if path.is_file() and path.stat().st_size:
        with open(path, "rb") as stream:
            first = stream.readline(1 << 20)
        try:
            row = json.loads(first.decode("utf-8-sig"))
        except ValueError:
            row = None
        if not isinstance(row, dict) or (ours and "recorded_at" not in row):
            return "there is a file with something else in it"
    return ""


def rules_load_record(log):
    """--rules-load-record LOG: append the hook's stdin JSON object to LOG as one line, with recorded_at. A hook never
    blocks: exit 0 even when stdin is not JSON, LOG is no record of DW (not_a_record) or cannot be written (a WARN on stderr then)."""
    raw = load("_runtime").hook_text()
    try:
        why = not_a_record(log)
        if why:
            raise ValueError(f"{log}: {why}")
        data = json.loads(raw) if raw.strip() else {}
        if not isinstance(data, dict):
            raise ValueError("not an object")
        data["recorded_at"] = datetime.datetime.now(datetime.timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")
        pathlib.Path(log).parent.mkdir(parents=True, exist_ok=True)
        load("_common").add_line(log, json.dumps(data, ensure_ascii=False, separators=(",", ":")))
    except (OSError, ValueError) as error:
        sys.stderr.write(f"~ WARN RULES_LOAD_RECORD not written: {type(error).__name__}: {error}\n")
    return 0


def rules_load_rows(path, fields):
    """[(session, agent, file)] of a JSONL log; lines that are not JSON objects are skipped."""
    rows = []
    for line in pathlib.Path(path).read_text(encoding="utf-8", errors="replace").splitlines():
        try:
            data = json.loads(line)
        except ValueError:
            continue
        if isinstance(data, dict):
            rows.append(tuple(str(data.get(fields.get(k) or k) or "") for k in ("session", "agent", "file")))
    return rows


def rules_load_check(config):
    """(exit, lines) of --rules-load: every session / subagent of sessions_log has a record in log (and every
    `expect` file name). UNKNOWN (exit 0) when a source is not set or not there."""
    rt = load("_runtime")
    try:
        settings, base = rt.load_runtime(str(config) if config else None)
    except ValueError as error:
        return 0, [f"~ WARN RULES_LOAD_UNKNOWN {error}", "RULES_LOAD: UNKNOWN"]
    block = settings.get("rules_load") or {}
    fields = {**rt.DEFAULTS["rules_load"]["fields"], **(block.get("fields") or {})}
    log, sessions = rt.at(base, block.get("log")), rt.at(base, block.get("sessions_log"))
    if log is None or sessions is None:
        return 0, ["~ WARN RULES_LOAD_UNKNOWN no rule-load record source: set runtime.rules_load.log and sessions_log "
                   "(docs/06b)", "RULES_LOAD: UNKNOWN"]
    for path, what in ((log, "log"), (sessions, "sessions_log")):
        if not path.is_file():
            return 0, [f"~ WARN RULES_LOAD_UNKNOWN {what} not found: {path.name}", "RULES_LOAD: UNKNOWN"]
    loaded = {}
    for session, agent, name in rules_load_rows(log, fields):
        loaded.setdefault((session, agent), set()).add(re.split(r"[\\/]", name)[-1].lower())
    expect = [str(e) for e in block.get("expect") or []]
    ran = list(dict.fromkeys((s, a) for s, a, _ in rules_load_rows(sessions, fields) if s))
    lines = []
    for session, agent in ran:
        got = loaded.get((session, agent))
        lacking = [e for e in expect if got is not None and e.lower() not in got]
        if got is None or lacking:
            why = "no rule-load record" if got is None else f"not loaded: {', '.join(lacking)}"
            lines.append(f"✗ FAIL RULES_NOT_LOADED session={session} agent={agent or '-'}: {why}")
    status = f"MISSING {len(lines)} of {len(ran)}" if lines else f"OK sessions={len(ran)}"
    return (1 if lines else 0), lines + [f"RULES_LOAD: {status}"]


if __name__ == "__main__":
    sys.stdout.reconfigure(encoding="utf-8")
    sys.exit(main())

"""Check that setup made the PO page (DIRECTOR-WORK 2.2.0, BOOTSTRAP step 6; run before the first report, step 13),
and since 2.2.1 the PO_PENDING.md entries, the RESUME_STATE.md header and director_work.json beside it.

  setup_check.py [--strict] <WS>/DIRECTOR [...]   each folder's DIRECTOR_STATE.md (a state file may be given instead)

DIRECTOR_STATE.md must say where the PO page is and whether it is pinned. Three states pass:

  PO_PAGE_URL: https://claude.ai/artifact/<id>      (or https://claude.ai/code/artifact/<id>)
  PO_PAGE_PINNED: yes

  PO_PAGE_URL: https://claude.ai/artifact/<id>
  PO_PAGE_PINNED: no reason=<why>                   pinning failed: the agent retries pin_artifact at the next start (5.0.0 KI-032)

  PO_PAGE_URL: NONE reason=<why>                    no page (no Artifact tool, publishing failed, the PO said no);
                                                    PO_PAGE_PINNED may be left out or be `no reason=<why>`

A missing or repeated line, a placeholder (`<...>`), an empty or missing reason, or any other value fails.

2.2.1 checks the three files beside DIRECTOR_STATE.md (in the folder given, or beside a file named
DIRECTOR_STATE.md); a file that is not there yet is only noted (PO_PENDING.md and RESUME_STATE.md come at BOOTSTRAP
step 6, director_work.json at step 7):
  PO_PENDING.md       every entry `ID: OD-xx` / `ID: ACT-xx` / `ID: CH-xx` (3.0.0: a web choice question keeps its
                      web id) has ID, STATUS, QUESTION, OPTIONS, RECOMMENDED, SOURCE
                      and ANSWER once each (CREATED missing is a note); STATUS is open, answered or closed; QUESTION,
                      OPTIONS and RECOMMENDED are filled in; SOURCE is filled in or NONE; answered / closed needs a real
                      ANSWER; an ID is used once
  RESUME_STATE.md     the four header lines PROGRESS / DOING / NEXT_STEP / COMMS first, in this order, filled in, and
                      UPDATED with a date (the same rule as `gate_check.py --resume`); 2.2.2: the file is at most
                      resume.max_bytes (20480) and no line over resume.max_line_bytes (4096), RESUME_SIZE otherwise
  director_work.json  a JSON object; schema_version 1 (or left out); window 100000-1000000; mode general / beginner;
                      plugins_off name@marketplace; guard_profile / guard_mode known values; the *_pattern keys valid
                      regular expressions; 2.2.2 resume: an object, max_bytes / max_line_bytes / keep_recent whole
                      numbers above 0, protect_headings a list of non-empty strings; base_ref: an object,
                      check / fetch / strict true or false (gate_check --order); release: an object, remote / branch /
                      title / tag_message / selftest strings, gh_repo owner/name or null (release.py); the other
                      known keys of the right type (an unknown key is a note)
5.0.0 (KI-045): the todo list stop_gate.py reads (the `TODO` section of RESUME_STATE.md, or runtime.stop_gate's
todo_file / todo_json) is read too; one that cannot be read is a `~ TODO_MISSING ...` note (never a failure, also with
--strict: stop_gate itself blocks the stop once with TODO_UNKNOWN).
5.0.0 (KI-066): when the project folder (DIRECTOR's parent) has a CLAUDE.md or AGENTS.md, the chain the director reads
every turn (this pack's START.md, BOOTSTRAP, must-read docs, + docs/12a in beginner mode, + the DW section of those rule
files) is measured as a CRLF checkout; under 2,048 bytes free a `~ CHAIN_MARGIN ...` note (never a failure).
These start in shadow mode: what they find is printed as `  ~ shadow: ...` and the exit code stays what the PO page
check gives. --strict turns them into `  - problem` lines that fail.

Prints `OK   setup <file>` or `FAIL setup <file>` with one `  - problem` line each and `  ~ note` lines; exit 1 when
any file fails. Standard library only, read only.
"""
import argparse
import importlib.util
import json
import pathlib
import re
import sys

ARTIFACT_URL = re.compile(r"https://claude\.ai/(?:code/)?artifact/[A-Za-z0-9_-]+/?")
PLACEHOLDER = re.compile(r"<[^<>@\n]+>")  # same rule as gate_check: <name@host> is an address, not a placeholder
CODE = re.compile(r"`[^`\n]*`")
HERE = pathlib.Path(__file__).resolve().parent
PO_FIELDS = ("ID", "STATUS", "QUESTION", "OPTIONS", "RECOMMENDED", "SOURCE", "ANSWER")
PO_STATUSES = ("open", "answered", "closed")
PO_ID = re.compile(r"^[ \t]*ID[ \t]*:[ \t]*(.*)$")
PO_ITEM = re.compile(r"(?:OD|ACT|CH)-\w+")  # metrics_report.py counts `ID: OD-..` / `ACT-..` / `CH-..` the same way
PO_LINE = re.compile(r"^[ \t]*([A-Z][A-Z_]*)[ \t]*:[ \t]?(.*)$")
HEADING = re.compile(r"^[ \t]*#{1,6}[ \t]+(.*)$")
CONFIG_MODES = ("general", "beginner")
CONFIG_STRINGS = ("backup_dir", "protect_director", "director_worktree", "session_map", "pause_flag", "audit_log",
                  "loop_config", "resume_inject")  # 5.0.0 KI-275: loop_config / resume_inject (setup_project_settings)
CONFIG_LISTS = ("skip_worktrees", "po_pending_files")
CONFIG_BOOLS = ("hooks", "runtime_guard", "guard_review", "lang_hook", "stop_gate_hook",  # 4.0.0: lang_hook (setup_project_settings)
                "inject_scan", "loop_guard")  # 5.0.0 KI-275: setup_project_settings reads both (top-level loop_guard is
                # the install switch; runtime.loop_guard is the hook's thresholds, a different key)
CONFIG_PATTERNS = ("trace_id_pattern", "po_item_pattern", "po_open_pattern")
CONFIG_KEYS = (("schema_version", "mode", "window", "plugins_off", "guard_profile", "guard_mode", "resume", "base_ref",
                "release", "verdict_self_check", "strength", "safety", "language") + CONFIG_STRINGS
               + CONFIG_LISTS + CONFIG_BOOLS + CONFIG_PATTERNS)
CONFIG_KEYS = CONFIG_KEYS + ("runtime",)  # 4.0.0 B6: runtime guards (tools/_runtime.py reads the block)
RESUME_KEYS = ("max_bytes", "max_line_bytes", "keep_recent", "protect_headings")
BASE_REF_KEYS = ("check", "fetch", "strict")  # 2.2.2: gate_check --order BASE_REF freshness
RELEASE_KEYS = ("remote", "branch", "title", "tag_message", "selftest", "gh_repo")  # 2.2.2: release.py
RELEASE_KEYS = RELEASE_KEYS + ("director", "ledger", "decisions", "ledger_repos", "ledger_registry")  # 5.0.0 KI-275:
# release.py DEFAULTS reads these too; decisions is a list of paths, ledger_repos an object name -> path
CONFIG_KEYS = CONFIG_KEYS + ("release_cadence", "version_lag")  # 4.0.0 R-07 release.py cadence, R-09 doctor --version-lag
CONFIG_KEYS = CONFIG_KEYS + ("delivery",)  # 4.0.0 B8b (C5): delivery.ci_receipt, read by delivery.py / gate_check --final
CONFIG_KEYS = CONFIG_KEYS + ("ci",)  # 5.0.0 (C1C ruling 4): ci.timeout_minutes, read by ci_timeout.py
CONFIG_KEYS = CONFIG_KEYS + ("trunk",)  # 5.0.0 KI-274: the trunk branch, read by worktree.py (gate_check.py through it)
CONFIG_KEYS = CONFIG_KEYS + ("guard_only", "resume_max_bytes", "order_limits", "protected_tests", "plan_table")  # 5.0.0
CONFIG_KEYS = CONFIG_KEYS + ("guard_wrapper",)  # 5.1.0 KI-305: read by setup_project_settings.py and doctor.py
CONFIG_KEYS = CONFIG_KEYS + ("tools_not_used",)  # 5.1.0 KI-319: read by tool_use.decided (doctor, setup, install)
CONFIG_KEYS = CONFIG_KEYS + ("project_rules",)  # 6.0.0: read by _runtime.project_rules (doctor and every default of 6.0.0)
CONFIG_KEYS = CONFIG_KEYS + ("waivers",)  # 5.1.0 KI-306: read by _runtime.read_waivers (doctor, guard_check)
CONFIG_KEYS = CONFIG_KEYS + ("status",)  # 6.0.0 KI-371: read by status_gen.py --config
CONFIG_KEYS = CONFIG_KEYS + ("requests", "have_it")  # 6.0.0 KI-347, KI-340: read by request_ledger.py and have_it.py
# KI-275: guard_only / resume_max_bytes (setup_project_settings), order_limits / protected_tests (safety_gate, read by
# gate_check / scope_check), plan_table (plan_rows_check, stop_gate); selftest reads the tools to keep this complete


def filled(name, value, problems):
    if value.strip() in ("", "...", "…"):
        problems.append(f"{name}: empty")
    elif PLACEHOLDER.search(CODE.sub("", value)):
        problems.append(f"{name}: placeholder left: {PLACEHOLDER.search(CODE.sub('', value)).group(0)}")


def setup_reason(key, value, problems):
    """`<word> reason=<why>`: the why must be written out, not left empty or as a placeholder."""
    m = re.fullmatch(r"(\S+)[ \t]+reason=(.*)", value)
    if not m:
        problems.append(f"{key}: write `{value.split()[0]} reason=<why>`; the reason is missing")
    else:
        filled(f"{key} reason", m.group(2), problems)


def check_setup(text, notes):
    """Problems with the two PO page lines of a DIRECTOR_STATE.md text; notes get the hints."""
    problems, lines = [], {}
    for key in ("PO_PAGE_URL", "PO_PAGE_PINNED"):
        found = re.findall(rf"^{key}[ \t]*:(.*)$", text, re.M)
        if len(found) > 1:
            problems.append(f"{key}: {len(found)} lines; keep one")
        lines[key] = found[0].strip() if found else None
    url, pinned = lines["PO_PAGE_URL"], lines["PO_PAGE_PINNED"]
    none = url is not None and url.split()[:1] == ["NONE"]
    if url is None:
        problems.append("PO_PAGE_URL: line missing; write `PO_PAGE_URL: <claude.ai link>` or "
                        "`PO_PAGE_URL: NONE reason=<why>` (BOOTSTRAP step 6)")
    elif none:
        setup_reason("PO_PAGE_URL", url, problems)
    elif not ARTIFACT_URL.fullmatch(url):
        problems.append("PO_PAGE_URL: not a claude.ai artifact link (https://claude.ai/artifact/<id> or "
                        f"https://claude.ai/code/artifact/<id>) and not `NONE reason=<why>`: {url or 'empty'}")
    if pinned is None:
        if url is not None and not none:
            problems.append("PO_PAGE_PINNED: line missing; write `yes`, or `no reason=<why>` when pinning failed")
    elif pinned.split()[:1] == ["no"]:
        setup_reason("PO_PAGE_PINNED", pinned, problems)
        if not none:
            notes.append("PO_PAGE_PINNED no: retry pin_artifact at the next session start and write `yes` when it works; "
                         "the PO is not asked to pin it (5.0.0 KI-032)")
    elif pinned != "yes" or none:
        problems.append("PO_PAGE_PINNED: `yes` or `no reason=<why>`" + (" (with PO_PAGE_URL NONE there is no page to "
                        "pin: leave the line out or write `no reason=<why>`)" if none else "") + f", got: {pinned or 'empty'}")
    return problems


def neighbour(name):
    """A sibling tool loaded from this folder, so a rule has one source (gate_check, setup_project_settings)."""
    spec = importlib.util.spec_from_file_location(f"setup_check_{name}", HERE / f"{name}.py")
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def variant_config_keys(notes):
    """5.0.0 KI-273: director_work.json keys a variant's own tools read, from adapters/<x>/VARIANT.json `config_keys`
    (a list of key names), so they are not reported as keys no tool reads. A value that is not a list of non-empty
    names declares nothing and is noted; a key no file declares is still reported."""
    try:
        values, problems = neighbour("variant_info").variant_values("config_keys", HERE)
    except (OSError, ImportError, AttributeError, SyntaxError) as error:
        notes.append(f"VARIANT.json config_keys cannot be read ({type(error).__name__})")
        return set()
    notes.extend(problems)
    keys = set()
    for name, value in values.items():
        if isinstance(value, list) and value and all(isinstance(k, str) and k.strip() for k in value):
            keys |= {k.strip() for k in value}
        else:
            notes.append(f"{name} config_keys is not a list of key names, it declares nothing: "
                         f"{json.dumps(value, ensure_ascii=False)}")
    return keys


def real_answer(value):
    return value.strip() not in ("", "...", "…", "NONE") and not PLACEHOLDER.search(CODE.sub("", value))


def check_po_pending(text, notes):
    """2.2.1: problems with the entries of a PO_PENDING.md text (the fields of templates/PO_PENDING.md)."""
    problems, entries, section, current = [], [], "", None
    for number, line in enumerate(text.splitlines(), 1):
        heading = HEADING.match(line)
        if heading:
            section, current = heading.group(1), None
            continue
        start = PO_ID.match(line)
        if start:
            item = PO_ITEM.match(start.group(1).strip())
            current = None
            if not item:
                notes.append(f"PO_PENDING line {number}: `ID: {start.group(1).strip()[:40]}` is not OD-xx / ACT-xx / CH-xx; "
                             "the tools do not count it")
                continue
            current = {"id": item.group(0), "line": number, "section": section, "fields": {"ID": [item.group(0)]}}
            entries.append(current)
            continue
        field = PO_LINE.match(line)
        if field and current is not None:
            current["fields"].setdefault(field.group(1), []).append(field.group(2).strip())
    if not entries:
        notes.append("PO_PENDING: no entry yet (fine before the first question)")
    seen = {}
    for entry in entries:
        label, fields = f"PO_PENDING {entry['id']} (line {entry['line']})", entry["fields"]
        if entry["id"] in seen:
            problems.append(f"{label}: the ID is used again (first at line {seen[entry['id']]}); give it a new number")
        seen.setdefault(entry["id"], entry["line"])
        for key in PO_FIELDS:
            if key not in fields:
                problems.append(f"{label}: {key}: line missing")
            elif len(fields[key]) > 1:
                problems.append(f"{label}: {key}: {len(fields[key])} lines; keep one")
        if "CREATED" not in fields:
            notes.append(f"{label}: no CREATED line (older entries may lack it)")
        status = (fields.get("STATUS") or [""])[0]
        if "STATUS" in fields and status not in PO_STATUSES:
            problems.append(f"{label}: STATUS: one of {' / '.join(PO_STATUSES)}, got: {status or 'empty'}")
        for key in ("QUESTION", "OPTIONS", "RECOMMENDED"):
            if key in fields:
                filled(f"{label}: {key}", fields[key][0], problems)
        if "SOURCE" in fields and fields["SOURCE"][0] != "NONE":
            filled(f"{label}: SOURCE (or NONE)", fields["SOURCE"][0], problems)
        answer = (fields.get("ANSWER") or [""])[0]
        if status in ("answered", "closed") and not real_answer(answer):
            problems.append(f"{label}: STATUS {status} needs the PO's ANSWER, got: {answer or 'empty'}")
        elif status == "open" and real_answer(answer):
            notes.append(f"{label}: ANSWER is there but STATUS is still open")
        if status == "closed" and "未關閉" in entry["section"]:
            notes.append(f"{label}: closed but still under 未關閉; move it to 已關閉")
        elif status in ("open", "answered") and "已關閉" in entry["section"]:
            notes.append(f"{label}: under 已關閉 but STATUS is {status}")
    return problems


def check_resume_header(text, notes):
    """2.2.1: the RESUME_STATE.md header, by gate_check.check_resume (one rule for both tools)."""
    return [f"RESUME_STATE: {problem}" for problem in neighbour("gate_check").check_resume(text, notes)]


def check_resume_size(path, notes):
    """2.2.2: RESUME_STATE.md over resume.max_bytes / max_line_bytes (gate_check's rule, limits from director_work.json
    beside it, else 20480 / 4096)."""
    gate = neighbour("gate_check")
    size = gate.resume_size(path.read_bytes(), *gate.resume_limits_for(path, None, notes))
    return [f"RESUME_STATE: {size}"] if size else []


def check_resume_todo(folder, notes):
    """5.0.0 (KI-045): the todo list stop_gate.py reads at the end of a turn (runtime.stop_gate of the
    director_work.json beside it: the `TODO` section of todo_file, or todo_json). One that cannot be read is a
    `TODO_MISSING` note, never a failure: stop_gate itself blocks the stop once (TODO_UNKNOWN), so setup only says so
    early. A todo file that is not there yet is left to the `not there yet` note."""
    config = folder / "director_work.json"
    try:
        gate = neighbour("stop_gate")
        settings, base = gate.rt.load_runtime(str(config) if config.is_file() else None)
    except Exception:  # noqa: BLE001 - a config that cannot be read is check_config's to report
        return
    base = base if config.is_file() else folder
    todo = settings["stop_gate"]
    if not todo.get("todo_json") and not gate.rt.at(base, todo.get("todo_file")).is_file():
        return
    items, why = gate.todo_items(settings, base)
    if items is None:
        notes.append(f"TODO_MISSING {why}: stop_gate.py blocks the stop once (TODO_UNKNOWN); add a "
                     f"`## {todo.get('todo_heading') or 'TODO'}` section, one `- [ ] item owner=<order> due=<date>` "
                     "line each (templates/RESUME_STATE.md)")


def pattern_problem(key, value):
    if not isinstance(value, str):
        return f"{key}: a string (a regular expression), got {type(value).__name__}"
    try:
        re.compile(value)
    except re.error as error:
        return f"{key}: not a valid regular expression ({error})"
    return None


def check_config(text, notes):
    """2.2.1: problems with a director_work.json text (the keys of director_work.example.json and the tools)."""
    try:
        data = json.loads(text)
    except ValueError as error:
        return [f"director_work.json: not JSON ({error})"]
    if not isinstance(data, dict):
        return [f"director_work.json: a JSON object is needed, got {type(data).__name__}"]
    problems, settings = [], neighbour("setup_project_settings")

    def say(message):
        problems.append(f"director_work.json: {message}")

    own = variant_config_keys(notes)  # 5.0.0 KI-275: a key a variant declares is typed by the variant's own check
    version = data.get("schema_version", settings.CONFIG_VERSION)
    if version != settings.CONFIG_VERSION or isinstance(version, bool):
        say(f"schema_version {version!r} is not {settings.CONFIG_VERSION}; the tools refuse it (see CHANGELOG.md)")
    if "mode" in data and data["mode"] not in CONFIG_MODES:
        say(f"mode: {' / '.join(CONFIG_MODES)}, got {data['mode']!r}")
    window = data.get("window")
    if "window" in data and (not isinstance(window, int) or isinstance(window, bool) or not 100000 <= window <= 1000000):
        say(f"window: a whole number 100000-1000000, got {window!r}")
    plugins = data.get("plugins_off", [])
    if not isinstance(plugins, list) or not all(isinstance(p, str) for p in plugins):
        say("plugins_off: a list of name@marketplace strings")
    else:
        for name in plugins:
            if name.startswith("example-plugin@"):
                notes.append(f"director_work.json: plugins_off still holds the example {name}; delete it (BOOTSTRAP)")
            elif "@" not in name:
                say(f"plugins_off: {name!r} is not name@marketplace")
    for key, allowed in (("guard_profile", settings.PROFILES), ("guard_mode", settings.MODES)):
        if data.get(key) is not None and data[key] not in allowed:
            say(f"{key}: one of {' / '.join(allowed)} or null, got {data[key]!r}")
    for key in CONFIG_STRINGS:
        if key not in own and data.get(key) is not None and not isinstance(data[key], str):
            say(f"{key}: a path string or null, got {type(data[key]).__name__}")
    if data.get("trunk") is not None and not (isinstance(data["trunk"], str) and data["trunk"].strip()):
        say(f"trunk: a branch name or null, got {data['trunk']!r}")  # 5.0.0 KI-274
    for key in CONFIG_LISTS:
        if key in data and key not in own and not (isinstance(data[key], list) and all(isinstance(x, str) for x in data[key])):
            say(f"{key}: a list of strings")
    only = None if "guard_only" in own else data.get("guard_only")  # 5.0.0 KI-275: setup_project_settings takes a list or a comma list of rule ids
    if only is not None and not (isinstance(only, str) or (isinstance(only, list) and all(isinstance(x, str) for x in only))):
        say(f"guard_only: a list of rule ids or a comma list, got {only!r}")
    cap = None if "resume_max_bytes" in own else data.get("resume_max_bytes")  # 5.0.0 KI-275: the same range setup_project_settings exits on
    if cap is not None and not (isinstance(cap, int) and not isinstance(cap, bool) and 256 <= cap <= 10000):
        say(f"resume_max_bytes: a whole number 256-10000 or null, got {cap!r}")
    table = None if "plan_table" in own else data.get("plan_table")  # 5.0.0 KI-275: plan_rows_check takes one path or a list of paths
    if table is not None and not (isinstance(table, str) or (isinstance(table, list) and all(isinstance(x, str) for x in table))):
        say(f"plan_table: a path or a list of paths, got {table!r}")
    for key in CONFIG_BOOLS:
        if key in data and key not in own and not isinstance(data[key], bool):
            say(f"{key}: true or false, got {data[key]!r}")
    for key in CONFIG_PATTERNS:
        if data.get(key) is not None and pattern_problem(key, data[key]):
            say(pattern_problem(key, data[key]))
    if "resume" in data:  # 2.2.2: the RESUME_STATE size and resume_archive.py settings (memory_size_check holds the rule)
        found = []
        neighbour("memory_size_check").resume_settings(data, found)
        problems += [note.rsplit("; ", 1)[0] for note in found]
        if isinstance(data["resume"], dict):
            odd = sorted(k for k in data["resume"] if k not in RESUME_KEYS and not k.startswith("_"))
            if odd:
                notes.append(f"director_work.json: resume keys no tool reads: {', '.join(odd)} (a typo?)")
    if "base_ref" in data:  # 2.2.2: gate_check --order reads these switches
        block = data["base_ref"]
        if not isinstance(block, dict):
            say(f"base_ref: an object with check / fetch / strict, got {block!r}")
        else:
            for key, value in block.items():
                if key.startswith("_"):
                    continue
                if key not in BASE_REF_KEYS:
                    notes.append(f"director_work.json: base_ref key no tool reads: {key} (a typo?)")
                elif not isinstance(value, bool):
                    say(f"base_ref.{key}: true or false, got {value!r}")
    if "verdict_self_check" in data and data["verdict_self_check"] not in ("warn", "fail"):  # 2.3.0: gate_check --verdict
        say(f"verdict_self_check: \"warn\" or \"fail\", got {data['verdict_self_check']!r}")
    if "release" in data:  # 2.2.2: release.py refuses an unknown key, so it is a problem here too
        block = data["release"]
        if not isinstance(block, dict):
            say(f"release: an object, got {block!r}")
        else:
            for key, value in block.items():
                if key.startswith("_"):
                    continue
                if key not in RELEASE_KEYS:
                    say(f"release.{key}: release.py does not read it and refuses the config "
                        f"(keys: {', '.join(RELEASE_KEYS)})")
                elif key == "decisions":  # 5.0.0 KI-275
                    if value is not None and not (isinstance(value, list) and all(isinstance(x, str) for x in value)):
                        say(f"release.decisions: a list of paths or null, got {value!r}")
                elif key == "ledger_repos":  # 5.0.0 KI-275
                    if value is not None and not (isinstance(value, dict)
                                                  and all(isinstance(x, str) for x in value.values())):
                        say(f"release.ledger_repos: an object name -> path or null, got {value!r}")
                elif key == "gh_repo":
                    if value is not None and not (isinstance(value, str) and re.fullmatch(r"[\w.-]+/[\w.-]+", value)):
                        say(f"release.gh_repo: owner/name or null, got {value!r}")
                elif value is not None and not (isinstance(value, str) and value.strip()):
                    say(f"release.{key}: a non-empty string, got {value!r}")
    if any(k in data for k in ("strength", "safety", "order_limits", "protected_tests")):  # 3.0.0 (D1); 5.0.0 KI-275:
        # order_limits / protected_tests are checked on their own too (scope_check reads them at every strength)
        for message in neighbour("safety_gate").from_data(data)[1]:
            say(message)
    if "ci" in data:  # 5.0.0 (C1C ruling 4): ci_timeout.py holds the rule
        for message in neighbour("ci_timeout").settings_from(data)[1]:
            say(message)
    if "language" in data:  # 4.0.0 (P-LANG): lang_check.py holds the rule
        for message in neighbour("lang_check").settings_from(data)[1]:
            say(message)
    if data.get("guard_wrapper") is not None and not (isinstance(data["guard_wrapper"], str)
                                                      and data["guard_wrapper"].strip().endswith(".py")):  # 5.1.0 KI-305
        say(f"guard_wrapper: the .py file the hook runs in place of hook_guard.py, or null, got {data['guard_wrapper']!r}")
    if "tools_not_used" in data:  # 5.1.0 KI-319: a decision has a reason
        rows = data["tools_not_used"]
        if not isinstance(rows, dict) or not all(isinstance(v, str) and v.strip() for v in rows.values()):
            say(f"tools_not_used: an object tool name -> reason (not empty), got {json.dumps(rows, ensure_ascii=False)[:80]}")
    if "waivers" in data:  # 5.1.0 KI-306: complete, and nothing a project may not waive (an ended one is doctor's WARN)
        rows = data["waivers"]
        if not isinstance(rows, list):
            say(f"waivers: a list of objects with item / reason / source / expires, got {rows!r}")
        for row in rows if isinstance(rows, list) else []:
            lacks = [k for k in ("item", "reason", "source", "expires")
                     if not (isinstance(row, dict) and isinstance(row.get(k), str) and row[k].strip())]
            if lacks:
                say(f"waivers: {json.dumps(row, ensure_ascii=False)[:80]} has no {', '.join(lacks)}")
    unknown = sorted(k for k in data if k not in CONFIG_KEYS and k not in own and not k.startswith("_"))
    if unknown:
        notes.append(f"director_work.json: keys no tool reads: {', '.join(unknown)} (a typo?)")
    return problems


NEIGHBOURS = (("PO_PENDING.md", check_po_pending), ("RESUME_STATE.md", check_resume_header),
              ("director_work.json", check_config))


UNREAD = "NOT_CHECKED"


def _papers(folder, ask="papers_read"):
    import importlib.util  # noqa: PLC0415
    spec = importlib.util.spec_from_file_location("setup_check_gate", pathlib.Path(__file__).with_name("gate_check.py"))
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return getattr(module, ask)(folder)


def check_neighbours(folder, notes):
    """2.2.1: problems in the three files beside DIRECTOR_STATE.md; a file not there yet is a note."""
    problems, missing = [], []
    for name, check in NEIGHBOURS:
        path = folder / name
        if not path.is_file():
            missing.append(name)
            continue
        try:
            text = path.read_text(encoding="utf-8-sig")
        except (OSError, UnicodeDecodeError) as error:
            problems.append(f"{name}: cannot read ({error.__class__.__name__})")
            continue
        problems += check(text, notes)
        if name == "RESUME_STATE.md":
            problems += check_resume_size(path, notes)
    if missing:
        notes.append(f"not checked, not there yet: {', '.join(missing)}")
    if (folder / "director_work.json").is_file():  # 6.0.0 (KI-420): what is registered is read right here
        bad, read = _papers(folder)
        problems += bad
        problems += [f"{UNREAD} {name}: {what} is not there" for name, what in _papers(folder, "papers_missing")]  # 6.2.0 (KI-653)
        notes += read
    check_resume_todo(folder, notes)  # 5.0.0 (KI-045): a note, never a failure
    check_ci_timeout(folder, notes)  # 5.0.0 (C1C ruling 4): a note, never a failure
    check_chain_margin(folder, notes)  # 5.0.0 (KI-066): a note, never a failure
    return problems


def check_ci_timeout(folder, notes):
    """5.0.0 (C1C ruling 4): the project (DIRECTOR's parent) has CI workflows but director_work.json sets no
    ci.timeout_minutes: one hint line. The default (90) is fine to run with, so this never fails."""
    tool = neighbour("ci_timeout")
    if not tool.workflows(folder.parent):
        return
    try:
        data = json.loads((folder / "director_work.json").read_text(encoding="utf-8-sig"))
    except (OSError, ValueError):
        data = {}
    spec, problems = tool.settings_from(data)
    if spec is None and not problems:  # a wrong setting is already a problem line of check_config
        notes.append(tool.NOTE_UNSET)


def check_chain_margin(folder, notes):
    """5.0.0 (KI-066, AR-010, AR-056): the chain the director reads every turn - this rules pack's START.md, BOOTSTRAP
    and 每輪必讀 docs (+ docs/12a when director_work.json says mode beginner) and the DW section of the project's
    CLAUDE.md / AGENTS.md (DIRECTOR's parent, with their @imports) - measured by memory_size_check --chain as a CRLF
    checkout. Under 2,048 bytes free: one `CHAIN_MARGIN` note, never a failure. Only when the project has a rule file."""
    import contextlib
    import io
    rules_files = [folder.parent / name for name in ("CLAUDE.md", "AGENTS.md") if (folder.parent / name).is_file()]
    tool = neighbour("memory_size_check")
    if not rules_files or not tool.map_file(HERE.parent).is_file():
        return
    try:
        data = json.loads((folder / "director_work.json").read_text(encoding="utf-8-sig"))
    except (OSError, ValueError):
        data = {}
    chain = tool.must_read_files(HERE.parent, isinstance(data, dict) and data.get("mode") == "beginner")
    out = io.StringIO()
    with contextlib.redirect_stdout(out):
        tool.chain([str(p) for p in chain], tool.CHAIN_LIMIT, [str(p) for p in rules_files])
    found = re.search(r"^CHAIN: \w+ .*? margin=(-?\d+) ", out.getvalue(), re.M)
    if found and int(found.group(1)) < tool.CHAIN_MARGIN:
        notes.append(f"CHAIN_MARGIN margin={found.group(1)} bytes as a CRLF checkout, under {tool.CHAIN_MARGIN}: "
                     "trim the project's rule file before adding a rule (memory_size_check.py --chain ... "
                     "--rules-file CLAUDE.md; AR-010 keeps 2 KB free)")


def state_file(path):
    """A DIRECTOR folder (its DIRECTOR_STATE.md is read) or the state file itself."""
    target = pathlib.Path(path)
    return target / "DIRECTOR_STATE.md" if target.is_dir() else target


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("dirs", nargs="+", metavar="DIR", help="<WS>/DIRECTOR, or a DIRECTOR_STATE.md")
    ap.add_argument("--strict", action="store_true", help="2.2.1 checks (PO_PENDING, RESUME header, director_work.json) "
                    "fail instead of printing shadow notes")
    a = ap.parse_args(argv)
    failed = 0
    for path in a.dirs:
        target, notes, unread = state_file(path), [], False
        if target.is_file():
            try:
                problems = check_setup(target.read_text(encoding="utf-8-sig"), notes)
            except UnicodeDecodeError as error:  # 3.0.0 (G2): one FAIL line, never a traceback
                problems = [f"INVALID not UTF-8 text ({error.reason} at byte {error.start}); save it as UTF-8 and run again"]
        else:
            problems = ["file not found"]
        if target.parent.is_dir() and (pathlib.Path(path).is_dir() or target.name == "DIRECTOR_STATE.md"):
            found = check_neighbours(target.parent, notes)
            unread = any(p.startswith(("PAPER_NOT_READ", UNREAD)) for p in found)
            if a.strict:
                problems += found
            else:
                notes += [f"shadow: {problem}" for problem in found]
        failed += bool(problems)
        # 6.2.0 (KI-653): a paper nobody could read is no OK; the exit code is as before
        print(f"{'FAIL' if problems else UNREAD if unread else 'OK  '} setup {target}")
        for line in [f"  - {p}" for p in problems] + [f"  ~ {n}" for n in notes]:
            print(line)
    return 1 if failed else 0


if __name__ == "__main__":
    sys.exit(main())

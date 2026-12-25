"""5.0.0 S5 (batch 3, L3): read one key from every adapters/<x>/VARIANT.json beside the tools folder.

  python -I -X utf8 variant_info.py KEY [--tools-dir DIR]

variant_values(key, tools_dir=None) -> (values, problems)
  values    {"adapters/<x>/VARIANT.json": value} for each file that has the key (files without it are not listed)
  problems  ["VARIANT <path> cannot be read (<error type>)", ...] for a file that cannot be read or is not a JSON object
Same folder rules as safety_gate.variant_default: reinstall backup folders (".bak-" in the name, or a name ending in
".bak") are skipped. Standard library only. The command line prints the values as JSON and each problem on its own
line (stderr); exit 1 when there is a problem, else 0.

6.0.0: "hook_files" names the files in which this platform keeps its hooks. dw.py, migrate_check.py and install.py read them here;
without the field they read Claude Code's settings files.
  "hook_files": {"files": [".codex/hooks.json", "~/.codex/hooks.json"],
                 "runs": {"cdx_hook.py": {"PreToolUse": ["hook_guard", "inject_scan"], "Stop": ["stop_gate"]}}}
  files  from the project's top folder, or from the home folder with ~/; JSON as Claude Code writes it ({"hooks": {EVENT: [...]}}) or one
         such object under each name ({NAME: {EVENT: [...]}})
  runs   optional: the base tools a hook program of the platform starts by itself, by event; they count only while the file runs that program
  "hook_files": {"none": "WHY"}    this platform has no hook file: nothing is looked for, and the health check says that it was not (6.0.0)

6.0.0: "compact_window" says that this platform has no setting for when a conversation is compacted; an upgrade then does not ask the user about it (migrate_check.py).
  "compact_window": {"none": "WHY"}    any other value, or no reason, says nothing: the question stays

6.0.0: "consent_command" names the command that records the user's yes on this platform; without it the texts name tools/consent.py.
  "consent_command": "adapters/codex/cdx_consent.py"     or with fixed words after it: "adapters/other/run.py consent"
  The file, from the folder above tools/, takes what consent.py takes (messages, grant, read, show ...). hook_guard.py holds it to the
  same rule: a worker records nothing with it.

6.0.0: "rollback_command" names the command that takes this platform back to the version before, its own part and the tools; without it an upgrade
prints `install.py rollback`, which takes back the tools only.
  "rollback_command": "adapters/other/setup.py rollback"
  The file takes what the printed line adds: --to "the folder above tools/" --version VERSION --execute.

6.0.0: "setup_command" names the command that puts this platform's own part of the new version in place (its hooks, its copies); an upgrade prints
it as the last NEXT line, after the settings of the base. Without it only the base's line is printed.
  "setup_command": "adapters/other/setup.py apply"
  The file takes what the printed line adds: --repo "the project" --tools "its DIRECTOR/tools".

6.0.0: "read_and_go" names the checks of this platform that stop at words, for _runtime.py director_read(NAME, ...): {"NAME": "what it is"}.
"""
import argparse
import json
import pathlib
import re
import sys

VARIANT_FILE = "VARIANT.json"


def _is_backup(folder_name):
    return ".bak-" in folder_name or folder_name.endswith(".bak")


def variant_values(key, tools_dir=None):
    """({"adapters/<x>/VARIANT.json": value}, [problem, ...]) for `key` across adapters/*/VARIANT.json."""
    folder = pathlib.Path(tools_dir) if tools_dir else pathlib.Path(__file__).resolve().parent
    values, problems = {}, []
    for path in sorted(folder.parent.glob("adapters/*/" + VARIANT_FILE)):
        if _is_backup(path.parent.name):
            continue
        name = path.relative_to(folder.parent).as_posix()
        try:
            data = json.loads(path.read_text(encoding="utf-8-sig"))
        except (OSError, UnicodeError, ValueError) as error:
            problems.append(f"VARIANT {name} cannot be read ({type(error).__name__})")
            continue
        if not isinstance(data, dict):
            problems.append(f"VARIANT {name} cannot be read (not a JSON object: {type(data).__name__})")
            continue
        if key in data:
            values[name] = data[key]
    return values, problems


def adapter_folders(top):
    """The platform folders adapters/* of a checkout or a project, sorted, without those a reinstall kept as a backup."""
    return [p for p in sorted(pathlib.Path(top).glob("adapters/*")) if p.is_dir() and not _is_backup(p.name)]


def adapter_files(top, pattern):
    """The files adapters/*/PATTERN in those folders."""
    return [p for folder in adapter_folders(top) for p in sorted(folder.glob(pattern))]


def without(key, tools_dir=None):
    """Why this platform does not have what the field KEY is about (KEY: {"none": WHY}), or "": it has it, or nothing is said about it."""
    values = variant_values(key, tools_dir)[0].values()
    said = [v["none"].strip() for v in values if isinstance(v, dict) and set(v) == {"none"} and isinstance(v["none"], str)]
    return "；".join(said) if len(said) == len(values) and all(said) else ""


def no_hook_file(tools_dir=None):
    return without("hook_files", tools_dir)


def hook_files(tools_dir=None):
    """(files, runs) of the field "hook_files", or None when no variant has it; no files: see no_hook_file(). ValueError: it is there and has another shape."""
    values, problems = variant_values("hook_files", tools_dir)
    files, runs = [], {}
    for name, value in values.items():
        if isinstance(value, dict) and set(value) == {"none"} and isinstance(value["none"], str) and value["none"].strip():
            continue
        rows, own = (value.get("files"), value.get("runs", {})) if isinstance(value, dict) else (None, None)
        if not (isinstance(rows, list) and rows and all(isinstance(f, str) and f.strip() for f in rows) and isinstance(own, dict) and all(
                isinstance(events, dict) and all(isinstance(tools, list) and all(isinstance(t, str) for t in tools) for tools in events.values()) for events in own.values())):
            raise ValueError(f'{name}: hook_files is written {{"files": [PATH, ...], "runs": {{PROGRAM.py: {{EVENT: [TOOL, ...]}}}}}}, or {{"none": "WHY"}} for a platform without one')
        files += [f for f in rows if f not in files]
        runs.update(own)
    if problems:
        raise ValueError("; ".join(problems))
    return (files, runs) if values else None


def own_command(key, tools_dir=None):
    """[full path of the file, fixed word, ...] of a field that names a command, or None when no variant has it. ValueError: it cannot be used."""
    folder = pathlib.Path(tools_dir) if tools_dir else pathlib.Path(__file__).resolve().parent
    for name, value in variant_values(key, folder)[0].items():
        words = value.split() if isinstance(value, str) else []
        if not words or not re.fullmatch(r"adapters/[\w./-]+\.py", words[0]) or ".." in words[0] or not (folder.parent / words[0]).is_file() or not all(
                re.fullmatch(r"[\w-]+", w) for w in words[1:]):
            raise ValueError(f'{name}: {key} is written "adapters/NAME/FILE.py", a file that is there, with plain words after it if it needs them')
        return [str(folder.parent / words[0]), *words[1:]]
    return None


def consent_command(tools_dir=None):
    return own_command("consent_command", tools_dir)


def hook_settings(repo, tools_dir=None, user=True, home=None):
    """[(path, its hooks as Claude Code's settings hold them)] of the platform's hook files that can be read, the tools its programs start added;
    None when no variant names such files. user: those in the home folder (home) too. For looking only: never write this back."""
    named = hook_files(tools_dir)
    if named is None:
        return None
    out = []
    for name in named[0]:
        at_home = name.startswith("~/")
        path = pathlib.Path(home or pathlib.Path.home()) / name[2:] if at_home else pathlib.Path(repo) / name
        try:
            data = json.loads(path.read_text(encoding="utf-8-sig")) if user or not at_home else None
        except (OSError, ValueError):
            continue
        if not isinstance(data, dict):
            continue
        hooks = {}
        for events in [data["hooks"]] if isinstance(data.get("hooks"), dict) else [v for v in data.values() if isinstance(v, dict)]:
            for event, entries in events.items():
                hooks.setdefault(event, []).extend(e for e in entries if isinstance(e, dict)) if isinstance(entries, list) else None
        for program, events in named[1].items():
            for event, tools in events.items():
                if program in json.dumps(hooks.get(event, []), ensure_ascii=False):
                    hooks[event].append({"hooks": [{"type": "command", "command": t if ".py" in t else f"{t}.py"} for t in tools]})
        out.append((path, dict(data, hooks=hooks)))
    return out


def main(argv=None):
    parser = argparse.ArgumentParser(description="read one key from every adapters/<x>/VARIANT.json")
    parser.add_argument("key")
    parser.add_argument("--tools-dir", default=None)
    args = parser.parse_args(argv)
    values, problems = variant_values(args.key, args.tools_dir)
    print(json.dumps(values, ensure_ascii=False, indent=1, sort_keys=True))
    for problem in problems:
        print(problem, file=sys.stderr)
    return 1 if problems else 0


if __name__ == "__main__":
    sys.exit(main())

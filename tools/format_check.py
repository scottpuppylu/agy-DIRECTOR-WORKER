"""Format definitions and fixed samples for the checkers themselves (4.0.0 B7, N5: a checker is checked first).

  python -I -X utf8 tools/format_check.py config FILE [--engine auto|stdlib|external]
  python -I -X utf8 tools/format_check.py report FILE [--engine ...]
  python -I -X utf8 tools/format_check.py dispatch FILE [--engine ...]
  python -I -X utf8 tools/format_check.py samples [--dir tools/samples] [--only ID ...]

config    director_work.json against tools/schemas/director_work.schema.json
report    a TASK REPORT, read into one object (every `KEY: value` line, as gate_check.py reads it, plus HEAD from the
          header line), against tools/schemas/task_report.schema.json
dispatch  every DISPATCH line of a log (DIRECTOR_LOG.md) against tools/schemas/dispatch_record.schema.json; a line that
          starts like a DISPATCH record and does not parse is a problem too
          Output: `  - <where> <path>: <problem>` lines, last line `FORMAT: OK|FAIL <kind> <file> engine=<e>`;
          exit 0, 1 on a problem, 2 for an unreadable file or a bad argument.
engine    stdlib (the small validator below: type, enum, const, required, properties, items, minimum, maximum,
          minLength, pattern) or external (the check-jsonschema program on PATH, given the object as a JSON file);
          auto (default) takes check-jsonschema when it is on PATH, otherwise stdlib. Nothing is installed.
samples   runs every case of tools/samples/MANIFEST.json: the good sample must give good_exit (default 0) and the bad
          sample bad_exit (default 1), each with its `says` text in the output when one is given. Each run copies the
          sample, the case's `files` and its `good_files` / `bad_files` (a name, or ["stored name", "name in the
          temp folder"] for a file the repo must not hold under its real name) into a fresh temp folder and runs the tool
          there with this Python (-I -X utf8): `{sample}` in args is the copied sample, `{dir}` the temp folder,
          `{text}` the sample's text; "stdin": true feeds the sample on stdin. Lines
          `SAMPLE OK|FAIL <id> good|bad exit=<n>`, last line `SAMPLES: PASS n/n` (exit 0) or `SAMPLES: FAIL k of n`
          (exit 1).
Standard library only; reads only (samples: the tools write only inside the temp folders, removed afterwards).
"""
import argparse
import importlib.util
import json
import os
import pathlib
import re
import shutil
import subprocess
import sys
import tempfile

HERE = pathlib.Path(__file__).resolve().parent
SCHEMAS = HERE / "schemas"
KINDS = {"config": "director_work.schema.json", "report": "task_report.schema.json",
         "dispatch": "dispatch_record.schema.json"}
TYPES = {"object": dict, "array": list, "string": str, "boolean": bool, "null": type(None)}
DISPATCH_START = re.compile(r"^(?:[^|`]*\|[ \t]*)?DISPATCH\b")
KEY_VALUE = re.compile(r"\b(class|effort|model|lang|ACK_BY)\s*=\s*([^\s|]+)", re.I)


def sibling(name):
    spec = importlib.util.spec_from_file_location(f"fc_{name}", HERE / f"{name}.py")
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def type_ok(value, name):
    if name == "integer":
        return isinstance(value, int) and not isinstance(value, bool)
    if name == "number":
        return isinstance(value, (int, float)) and not isinstance(value, bool)
    return isinstance(value, TYPES[name])


def validate(value, schema, path="$"):
    """Problems of value against schema (the subset named in the docstring), as `<path>: <why>` strings."""
    out = []
    if "const" in schema and value != schema["const"]:
        return [f"{path}: must be {schema['const']!r}, got {value!r}"]
    if "enum" in schema and value not in schema["enum"]:
        return [f"{path}: one of {', '.join(map(str, schema['enum']))}, got {value!r}"]
    if "type" in schema:
        names = schema["type"] if isinstance(schema["type"], list) else [schema["type"]]
        if not any(type_ok(value, n) for n in names):
            return [f"{path}: must be {' or '.join(names)}, got {type(value).__name__} {value!r}"[:200]]
    if isinstance(value, (int, float)) and not isinstance(value, bool):
        if "minimum" in schema and value < schema["minimum"]:
            out.append(f"{path}: {value} is below {schema['minimum']}")
        if "maximum" in schema and value > schema["maximum"]:
            out.append(f"{path}: {value} is above {schema['maximum']}")
    if isinstance(value, str):
        if len(value) < schema.get("minLength", 0):
            out.append(f"{path}: empty or too short")
        if "pattern" in schema and not re.search(schema["pattern"], value):
            out.append(f"{path}: {value!r} does not match {schema['pattern']}")
    if isinstance(value, dict):
        for key in schema.get("required", []):
            if key not in value:
                out.append(f"{path}.{key}: missing")
        for key, sub in schema.get("properties", {}).items():
            if key in value:
                out += validate(value[key], sub, f"{path}.{key}")
    if isinstance(value, list) and "items" in schema:
        for n, item in enumerate(value):
            out += validate(item, schema["items"], f"{path}[{n}]")
    return out


def report_object(text):
    """A TASK REPORT as one object: gate_check.report_fields plus HEAD (the last HEAD value the report writes)."""
    gate = sibling("gate_check")
    data = {k: v.strip() for k, v in gate.report_fields(text).items()}
    heads = gate.report_head_values(text)
    if heads:
        data["HEAD"] = heads[-1]
    return data


def dispatch_objects(text):
    """[(line number, object or None, raw line)] for every line that starts like a DISPATCH record."""
    out = []
    for n, line in enumerate(text.splitlines(), 1):
        if not DISPATCH_START.match(line):
            continue
        body = line.split("DISPATCH", 1)[1]
        words = body.split()
        if not words:
            out.append((n, None, line))
            continue
        item = {"order": re.sub(r"\.md$", "", words[0])}
        rev = re.search(r"\brev=(\S+)", body)
        sha = re.search(r"\bsha=(\S+)", body)
        if rev:
            item["rev"] = int(rev.group(1)) if rev.group(1).isdigit() else rev.group(1)
        if sha:
            item["sha"] = sha.group(1)
        for key, value in KEY_VALUE.findall(body.partition("|")[2]):
            item[key.lower()] = value
        out.append((n, item, line))
    return out


def external(instance, schema_path):
    """(problems, ran): check-jsonschema on a temp JSON copy of instance; ran False when it is not on PATH."""
    program = shutil.which("check-jsonschema")
    if program is None:
        return [], False
    handle, name = tempfile.mkstemp(prefix="dw-format-", suffix=".json")
    try:
        with os.fdopen(handle, "w", encoding="utf-8") as stream:
            json.dump(instance, stream)
        done = subprocess.run([program, "--schemafile", str(schema_path), name], capture_output=True, text=True,
                              encoding="utf-8", errors="replace")
        if done.returncode == 0:
            return [], True
        lines = [line.strip() for line in (done.stdout + done.stderr).splitlines() if line.strip()]
        return [f"$: check-jsonschema: {line}" for line in lines[:8]] or ["$: check-jsonschema failed"], True
    finally:
        pathlib.Path(name).unlink(missing_ok=True)  # the tool's own temp file


def check(kind, path, engine="auto"):
    """(exit, lines) for one file of a kind."""
    try:
        text = pathlib.Path(path).read_text(encoding="utf-8-sig")
        schema_path = SCHEMAS / KINDS[kind]
        schema = json.loads(schema_path.read_text(encoding="utf-8-sig"))  # 5.0.0 KI-105: BOM ok
    except (OSError, ValueError) as error:
        return 2, [f"FORMAT: FAIL {kind} {path} input: {type(error).__name__}: {error}"]
    problems, objects = [], []
    if kind == "config":
        try:
            objects.append(("", json.loads(text)))
        except ValueError as error:
            problems.append(f"$: not JSON ({error})")
    elif kind == "report":
        objects.append(("", report_object(text)))
    else:
        records = dispatch_objects(text)
        if not records:
            problems.append("$: no DISPATCH line")
        for n, item, line in records:
            if item is None:
                problems.append(f"line {n} $: a DISPATCH line with no order: {line.strip()[:80]}")
            else:
                objects.append((f"line {n} ", item))
    used = "stdlib"
    for where, item in objects:
        found, ran = ([], False) if engine == "stdlib" else external(item, schema_path)
        if engine == "external" and not ran:
            return 2, [f"FORMAT: FAIL {kind} {path} input: --engine external needs check-jsonschema on PATH"]
        if ran:
            used = "check-jsonschema"
        else:
            found = validate(item, schema)
        problems += [where + p for p in found]
    lines = [f"  - {p}" for p in problems]
    lines.append(f"FORMAT: {'FAIL' if problems else 'OK'} {kind} {path} engine={used}")
    return (1 if problems else 0), lines


def run_samples(folder, only=None):
    """(exit, lines) for the cases of folder/MANIFEST.json."""
    folder = pathlib.Path(folder).resolve()
    try:
        manifest = json.loads((folder / "MANIFEST.json").read_text(encoding="utf-8-sig"))  # 5.0.0 KI-105: BOM ok
        cases = manifest["cases"]
    except (OSError, ValueError, KeyError, TypeError) as error:
        return 2, [f"SAMPLES: FAIL input: MANIFEST.json: {type(error).__name__}: {error}"]
    lines, failed, total = [], 0, 0
    for case in cases:
        if only and case.get("id") not in only:
            continue
        for side in ("good", "bad"):
            total += 1
            want = case.get(f"{side}_exit", 0 if side == "good" else 1)
            says = case.get(f"{side}_says")
            with tempfile.TemporaryDirectory(prefix="dw-samples-") as work:
                work = pathlib.Path(work)
                for name in [case[side], *case.get("files", []), *case.get(f"{side}_files", [])]:
                    source, target = name if isinstance(name, list) else (name, pathlib.Path(name).name)
                    shutil.copyfile(folder / source, work / target)
                sample = work / pathlib.Path(case[side]).name
                text = sample.read_text(encoding="utf-8").strip()
                args = [a.replace("{sample}", str(sample)).replace("{dir}", str(work)).replace("{text}", text)
                        for a in case.get("args", [])]
                feed = sample.read_bytes() if case.get("stdin") else None
                done = subprocess.run([sys.executable, "-I", "-X", "utf8", str(HERE / case["tool"]), *args], cwd=work,
                                      input=feed, capture_output=True)
            out = (done.stdout + done.stderr).decode("utf-8", "replace")
            good = done.returncode == want and (not says or says in out)
            failed += not good
            line = f"SAMPLE {'OK' if good else 'FAIL'} {case['id']} {side} exit={done.returncode}"
            if not good:
                line += f" (want exit {want}{' with ' + repr(says) if says else ''}): {out.strip()[-200:]!r}"
            lines.append(line)
    lines.append(f"SAMPLES: PASS {total}/{total}" if not failed else f"SAMPLES: FAIL {failed} of {total}")
    return (1 if failed else 0), lines


def main(argv=None):
    sys.stdout.reconfigure(encoding="utf-8")
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    ap.add_argument("kind", choices=(*KINDS, "samples"))
    ap.add_argument("file", nargs="?")
    ap.add_argument("--engine", choices=("auto", "stdlib", "external"), default="auto")
    ap.add_argument("--dir", default=str(HERE / "samples"), help="samples: the folder with MANIFEST.json")
    ap.add_argument("--only", nargs="+", help="samples: run only these case ids")
    a = ap.parse_args(argv)
    if a.kind == "samples":
        code, lines = run_samples(a.dir, a.only)
    elif not a.file:
        print(f"FORMAT: FAIL input: {a.kind} needs a FILE")
        return 2
    else:
        code, lines = check(a.kind, a.file, a.engine)
    print("\n".join(lines))
    return code


if __name__ == "__main__":
    sys.exit(main())

"""The format of director_work.json, and fixed samples for the checkers themselves (4.0.0 B7, N5: a checker is checked first).

  python -I -X utf8 tools/format_check.py config FILE
  python -I -X utf8 tools/format_check.py samples [--dir tools/samples] [--only ID ...]

config    director_work.json against tools/schemas/director_work.schema.json. Output: `  - <path>: <problem>` lines, last line
          `FORMAT: OK|FAIL config <file>`; exit 0, 1 on a problem, 2 for an unreadable file or a bad argument.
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
import pathlib
import shutil
import subprocess
import sys
import tempfile

HERE = pathlib.Path(__file__).resolve().parent
SCHEMA = HERE / "schemas" / "director_work.schema.json"
_SPEC = importlib.util.spec_from_file_location("dw_format_common", HERE / "_common.py")
_COMMON = importlib.util.module_from_spec(_SPEC)
_SPEC.loader.exec_module(_COMMON)
validate = _COMMON.schema_problems


def check(path):
    """(exit, lines) for one director_work.json."""
    try:
        text = pathlib.Path(path).read_text(encoding="utf-8-sig")
        schema = json.loads(SCHEMA.read_text(encoding="utf-8-sig"))  # 5.0.0 KI-105: BOM ok
    except (OSError, ValueError) as error:
        return 2, [f"FORMAT: FAIL config {path} input: {type(error).__name__}: {error}"]
    try:
        problems = validate(json.loads(text), schema)
    except ValueError as error:
        problems = [f"$: not JSON ({error})"]
    return (1 if problems else 0), [*(f"  - {p}" for p in problems), f"FORMAT: {'FAIL' if problems else 'OK'} config {path}"]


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
    ap.add_argument("kind", choices=("config", "samples"))
    ap.add_argument("file", nargs="?")
    ap.add_argument("--dir", default=str(HERE / "samples"), help="samples: the folder with MANIFEST.json")
    ap.add_argument("--only", nargs="+", help="samples: run only these case ids")
    a = ap.parse_args(argv)
    if a.kind == "samples":
        code, lines = run_samples(a.dir, a.only)
    elif not a.file:
        print(f"FORMAT: FAIL input: {a.kind} needs a FILE")
        return 2
    else:
        code, lines = check(a.file)
    print("\n".join(lines))
    return code


if __name__ == "__main__":
    sys.exit(main())

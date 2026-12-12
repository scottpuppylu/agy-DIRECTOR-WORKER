"""5.0.0 S5 (batch 3, L3): read one key from every adapters/<x>/VARIANT.json beside the tools folder.

  python -I -X utf8 variant_info.py KEY [--tools-dir DIR]

variant_values(key, tools_dir=None) -> (values, problems)
  values    {"adapters/<x>/VARIANT.json": value} for each file that has the key (files without it are not listed)
  problems  ["VARIANT <path> cannot be read (<error type>)", ...] for a file that cannot be read or is not a JSON object
Same folder rules as safety_gate.variant_default: reinstall backup folders (".bak-" in the name, or a name ending in
".bak") are skipped. Standard library only. The command line prints the values as JSON and each problem on its own
line (stderr); exit 1 when there is a problem, else 0.
"""
import argparse
import json
import pathlib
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

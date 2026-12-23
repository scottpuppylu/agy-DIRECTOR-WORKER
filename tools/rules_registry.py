"""The rules registry: how each normative sentence is put into practice (5.0.0 S7, DISPATCH_BATCH3 3.2).

  python -I -X utf8 rules_registry.py check [--repo DIR] [--changed-since REV]

The base keeps tools/RULES_REGISTRY.json, each variant adapters/<x>/RULES_REGISTRY.json (like REGRESSIONS.json):

  {"schema": "dw-rules-registry/1", "about": "...",
   "rules": [{"id": "H-176", "layer": "base", "source": "docs/07_quality_gates.md#設定改動",
              "sentence": "one sentence", "form": "hint", "enforced_by": ["tools/rule_hints.py:for_event", "test_..."],
              "purpose": "...", "trigger": "...", "added": "5.0.0", "changed": "5.0.0"}]}

Every row: id (unique over the base and every variant), layer (base in the base file, the variant's code in an
adapter file), source (file#anchor), sentence, form, enforced_by (`file:function` or a test name; at least one, except
for standard, judgment and text), added (a version). form is one of block / ask (stops or asks), remind (a hook
reminder), hint (an S10 reminder), check (a tool's FAIL or WARN), test (only a test keeps it), standard (5.0.0 KI-162:
kept by a template or schema file the work is written into; adds `standard`, a file of the checkout, #anchor allowed),
text (written down only; guard_check.py reports it), judgment (not machine-checked on purpose). hint and remind add
purpose and trigger; check adds purpose and severity (FAIL / WARN); judgment and text add judgment_reason, judgment
also verify (5.0.0 KI-187, R-7: the situation to run with and without the rule and what to look at). changed
(optional) is the version that last changed it. R-6 order for a new rule: delete it if nothing needs it, else a check,
else a standard, else judgment; text is what is left over, and guard_check.py lists it.

A block / ask row keeps its purpose, why-not-only-remind, three counter-examples and legal exit where they already are
(guard_rules.json, a module's BLOCK_RULES); the row only names the same id, and that id must be found there
(rules_purpose_check.py reads the same tables), else RULE_NO_PURPOSE. 5.0.0 C4B B1: the tables also include the
BLOCK_RULES of the modules each adapters/<x>/VARIANT.json lists in block_rule_modules (as id, as path:id and as
module-name:id), so a variant registers its own block rows; such a table must be whole (purpose, why_not_remind, an
allowed way: exit / allowed / way_out, and 3 or more negatives unless it never blocks), else the row is
RULE_NO_PURPOSE naming what the table lacks. An enforced_by `file:function` must name a file
of the checkout that defines that function, and a test name a function of a self-test suite (tools/selftest.py,
adapters/*/selftest*.py), else RULE_FIELD.

--changed-since REV also asks rule_change.py (S6) which normative sentences were added or changed since REV: each
must be registered (a row whose source is that file and whose sentence or id it holds, or a row whose anchor is the
sentence's anchor), else RULE_UNREGISTERED. The legal exit for a sentence that is not a rule is to end it with
「（說明）」, which rule_change.py skips. Without --changed-since only the registry itself is checked.

Rule ids (5.0.0 KI-192): tools/RULE_IDS.json is the one id registry of the base and every variant (--ids FILE reads
another copy; without one in the checkout the copy beside this tool is used). G-numbers (its base.pattern) belong to the
base. Ids read: the base's guard_rules.json and every tools/*.py BLOCK_RULES; per adapters/<x>/ folder, the BLOCK_RULES
ids of its .py files and every G-number string in them (self-tests left out). RULE_ID_COLLISION: a variant uses a
G-number the base does not define (it takes the base's number space; the next base rule of that number collides, as
G53 did), or an id the collisions list says means another rule there, or a base id starts with a variant's prefix.
RULE_ID_PREFIX: a variant's own BLOCK_RULES id does not start with its prefix, or the folder has no prefix while it
declares an id of its own; two prefixes overlap. The legal exit is the rename the message names (a variant using a
base G-number for the same base rule is fine).

Problems: RULE_SCHEMA, RULE_FIELD, RULE_DUPLICATE, RULE_NO_PURPOSE, RULE_UNREGISTERED, RULE_ID_SCHEMA,
RULE_ID_COLLISION, RULE_ID_PREFIX, one line each. Exit 0 pass, 1 a problem, 2 cannot run (no registry at all, an
unreadable repo, an unknown REV).
"""
import argparse
import ast
import importlib.util
import json
import pathlib
import re
import sys

TOOLS = pathlib.Path(__file__).resolve().parent
SCHEMA = "dw-rules-registry/1"
FORMS = ("block", "ask", "remind", "hint", "check", "test", "standard", "text", "judgment")
REQUIRED = ("id", "layer", "source", "sentence", "form", "enforced_by", "added")
EXTRA = {"hint": ("purpose", "trigger"), "remind": ("purpose", "trigger"), "check": ("purpose", "severity"),
         "standard": ("standard",), "judgment": ("judgment_reason", "verify"), "text": ("judgment_reason",)}
NO_TOOL = ("standard", "text", "judgment")  # forms that may have an empty enforced_by
VERSION = re.compile(r"^\d+\.\d+\.\d+([-+][0-9A-Za-z.+-]+)?$")
FUNC_REF = re.compile(r"^(?P<file>[^:\s]+\.(py|ps1|sh|js|ts)):(?P<func>[A-Za-z_][A-Za-z0-9_.]*)$")
TEST_NAME = re.compile(r"^test_[A-Za-z0-9_]+$")
BASE_FILE = ("tools", "RULES_REGISTRY.json")
IDS_FILE = ("tools", "RULE_IDS.json")
IDS_SCHEMA = "dw-rule-ids/1"


class CannotRun(Exception):
    """exit 2"""


def _load(name, folder=TOOLS):
    spec = importlib.util.spec_from_file_location(f"dw_rr_{name}_{abs(hash(str(folder)))}", pathlib.Path(folder) / f"{name}.py")
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def registry_files(repo):
    repo = pathlib.Path(repo)
    base = repo.joinpath(*BASE_FILE)
    return [base] + sorted((repo / "adapters").glob("*/RULES_REGISTRY.json"))


def _label(path, repo):
    try:
        return pathlib.Path(path).resolve().relative_to(pathlib.Path(repo).resolve()).as_posix()
    except ValueError:
        return pathlib.Path(path).as_posix()


def load(repo):
    """(rows, problems): every row of the base and adapter registries (each row gets _file and _layer_expected)."""
    repo = pathlib.Path(repo)
    rows, problems = [], []
    files = registry_files(repo)
    if not files[0].is_file() and len(files) == 1:
        raise CannotRun(f"no {'/'.join(BASE_FILE)} in {repo}")
    for path in files:
        if not path.is_file():
            continue
        label = _label(path, repo)
        try:
            data = json.loads(path.read_text(encoding="utf-8-sig"))
        except (OSError, ValueError) as error:
            problems.append(f"RULE_SCHEMA {label}: not readable JSON ({error})")
            continue
        if not isinstance(data, dict) or data.get("schema") != SCHEMA or not isinstance(data.get("rules"), list):
            problems.append(f"RULE_SCHEMA {label}: not a {SCHEMA} registry with a rules list")
            continue
        layer = "base" if path == files[0] else path.parent.name
        for n, row in enumerate(data["rules"]):
            if not isinstance(row, dict):
                problems.append(f"RULE_SCHEMA {label} row {n}: not an object")
                continue
            rows.append(dict(row, _file=label, _adapter=None if layer == "base" else layer))
    return rows, problems


def _text(value):
    return isinstance(value, str) and value.strip() != ""


def variant_purposes(repo):
    """5.0.0 C4B B1: {id: [what its table lacks]} for the BLOCK_RULES of the modules in adapters/<x>/VARIANT.json
    block_rule_modules, read the way rules_purpose_check.py reads them (that tool, beside this one, loads them); each
    entry as id, as <path>:id and as <module name>:id. A module that cannot be read gives no ids (its rows are then
    RULE_NO_PURPOSE; rules_purpose_check.py check names the module)."""
    try:
        checker = _load("rules_purpose_check")
        modules, _ = checker.variant_modules(pathlib.Path(repo) / "tools")
        ways = tuple(getattr(checker, "VARIANT_WAYS", ("exit", "allowed", "way_out")))
    except Exception:  # noqa: BLE001 - no variant table read: the rows say RULE_NO_PURPOSE
        return {}
    found = {}
    for rel, module in modules:
        table = getattr(module, "BLOCK_RULES", None)
        for entry in table if isinstance(table, list) else []:
            if not isinstance(entry, dict) or not _text(entry.get("id")):
                continue
            lacks = [key for key in ("purpose", "why_not_remind") if not _text(entry.get(key))]
            if not any(_text(entry.get(key)) for key in ways):
                lacks.append(f"an allowed way ({' / '.join(ways)})")
            negatives = entry.get("negatives") if isinstance(entry.get("negatives"), list) else []
            if len(negatives) < 3 and "never blocks" not in str(entry.get("why_not_remind", "")):
                lacks.append(f"3 counter-examples (has {len(negatives)})")
            rid = str(entry["id"])
            for key in (rid, f"{rel}:{rid}", f"{pathlib.PurePath(rel).stem}:{rid}"):
                found[key] = [f"the purpose table of {rel}"] + lacks if lacks else []
    return found


def purpose_ids(repo):
    """Every id whose purpose table rules_purpose_check.py reads: guard_rules.json rules and each module's BLOCK_RULES
    (as id and as module:id), and since 5.0.0 C4B B1 the variants' block_rule_modules (variant_purposes). A dict:
    id -> what its table lacks (empty: whole); the base tables are checked by rules_purpose_check.py itself."""
    tools = pathlib.Path(repo) / "tools"
    ids = set()
    try:
        data = json.loads((tools / "guard_rules.json").read_text(encoding="utf-8-sig"))
        ids |= {str(r.get("id")) for r in data.get("rules", []) if isinstance(r, dict)}
    except (OSError, ValueError, AttributeError):
        pass
    modules = ()
    if (tools / "rules_purpose_check.py").is_file():
        source = (tools / "rules_purpose_check.py").read_text(encoding="utf-8", errors="replace")
        found = re.search(r"^MODULES\s*=\s*\(([^)]*)\)", source, re.M)
        modules = re.findall(r"\"([A-Za-z0-9_]+)\"", found.group(1)) if found else ()
    for name in modules:
        path = tools / f"{name}.py"
        if not path.is_file():
            continue
        text = path.read_text(encoding="utf-8", errors="replace")
        block = re.search(r"^BLOCK_RULES\s*=\s*\[(.*?)^\]", text, re.M | re.S)
        for rid in re.findall(r"[\"']id[\"']\s*:\s*[\"']([^\"']+)[\"']", block.group(1) if block else ""):
            ids |= {rid, f"{name}:{rid}"}
    found = variant_purposes(repo)
    found.update({rid: [] for rid in ids})  # a base id keeps its base table
    return found


def _defined(repo, rel, func):
    path = pathlib.Path(repo) / rel
    if not path.is_file():
        return False
    name = func.split(".")[-1]
    text = path.read_text(encoding="utf-8", errors="replace")
    return re.search(rf"^\s*(async\s+)?def\s+{re.escape(name)}\s*\(|^\s*class\s+{re.escape(name)}\b|"
                     rf"^function\s+{re.escape(name)}\b|^{re.escape(name)}\s*\(\)\s*\{{", text, re.M) is not None


def suite_tests(repo):
    repo = pathlib.Path(repo)
    names = set()
    for path in [repo / "tools" / "selftest.py"] + sorted(repo.glob("tools/selftests/test_*.py")) + sorted((repo / "adapters").glob("*/selftest*.py")):
        if path.is_file():
            # KI-272: unittest class methods (indented, maybe async) count too, as in known_issues_check (KI-269)
            names |= set(re.findall(r"^[ \t]*(?:async[ \t]+)?def (test_[A-Za-z0-9_]+)\s*\(", path.read_text(encoding="utf-8", errors="replace"), re.M))
    return names


def row_problems(row, repo, purposes, tests):
    rid = row.get("id")
    where = f"{row.get('_file')} {rid if _text(rid) else '(no id)'}"
    out = []
    for key in REQUIRED:
        if key not in row:
            out.append(f"RULE_FIELD {where}: no {key}")
    form = row.get("form")
    if "form" in row and form not in FORMS:
        out.append(f"RULE_FIELD {where}: form {form!r} is not one of {', '.join(FORMS)}")
    for key in ("id", "sentence"):
        if key in row and not _text(row.get(key)):
            out.append(f"RULE_FIELD {where}: {key} is empty")
    layer = row.get("layer")
    if "layer" in row:
        want = row.get("_adapter")
        if want is None and layer != "base":
            out.append(f"RULE_FIELD {where}: layer {layer!r} in the base registry (base)")
        elif want is not None and (not _text(layer) or layer == "base"):
            out.append(f"RULE_FIELD {where}: layer {layer!r} in a variant registry (the variant's code)")
    source = row.get("source")
    if "source" in row and not (isinstance(source, str) and re.match(r"^[^#\s][^#]*#\S.*$", source)):
        out.append(f"RULE_FIELD {where}: source {source!r} is not file#anchor")
    for key in ("added", "changed"):
        if key in row and not (isinstance(row[key], str) and VERSION.match(row[key])):
            out.append(f"RULE_FIELD {where}: {key} {row.get(key)!r} is not a version")
    enforced = row.get("enforced_by")
    if "enforced_by" in row:
        if not isinstance(enforced, list) or not all(_text(x) for x in enforced):
            out.append(f"RULE_FIELD {where}: enforced_by is not a list of names")
        elif not enforced and form not in NO_TOOL:
            out.append(f"RULE_FIELD {where}: enforced_by is empty (only standard, judgment and text may have none)")
        else:
            for ref in enforced:
                func = FUNC_REF.match(ref)
                if func:
                    if not _defined(repo, func.group("file"), func.group("func")):
                        out.append(f"RULE_FIELD {where}: enforced_by {ref} not found in the checkout")
                elif TEST_NAME.match(ref):
                    if ref not in tests:
                        out.append(f"RULE_FIELD {where}: enforced_by {ref} is not a test of any self-test suite")
                else:
                    out.append(f"RULE_FIELD {where}: enforced_by {ref!r} is neither file:function nor test_name")
    for key in EXTRA.get(form, ()):
        if not _text(row.get(key)):
            out.append(f"RULE_FIELD {where}: form {form} needs {key}")
    if form == "standard" and _text(row.get("standard")):  # 5.0.0 KI-162 R-6: the standard file must exist
        rel = str(row["standard"]).partition("#")[0].strip()
        if not rel or not (pathlib.Path(repo) / rel).is_file():
            out.append(f"RULE_FIELD {where}: standard {row['standard']!r} is not a file of the checkout")
    if form == "check" and _text(row.get("severity")) and row["severity"] not in ("FAIL", "WARN"):
        out.append(f"RULE_FIELD {where}: severity {row['severity']!r} is not FAIL or WARN")
    if form in ("block", "ask") and _text(rid) and rid not in purposes:
        out.append(f"RULE_NO_PURPOSE {where}: a {form} row whose id is in no purpose table (guard_rules.json, "
                   "BLOCK_RULES, a VARIANT.json block_rule_modules module); write the purpose, why not only remind, "
                   "3 counter-examples and the exit there")
    elif form in ("block", "ask") and _text(rid) and purposes.get(rid):  # 5.0.0 C4B B1: a variant table not whole
        table, *lacks = purposes[rid]
        out.append(f"RULE_NO_PURPOSE {where}: {table} lacks {', '.join(lacks)}; a {form} rule needs its purpose, "
                   "why not only remind, 3 counter-examples and the exit")
    return out


def registered(change, rows):
    """True when a row covers this changed sentence (same file and its id or sentence in it, or the same anchor)."""
    file, anchor, sentence = change.get("file", ""), change.get("anchor", ""), change.get("sentence", "")
    squash = lambda s: re.sub(r"\s+", "", str(s))  # noqa: E731
    for row in rows:
        source = str(row.get("source", ""))
        rfile, _, ranchor = source.partition("#")
        if rfile != file:
            continue
        if _text(row.get("id")) and re.search(rf"(?<![\w-]){re.escape(row['id'])}(?![\w-])", sentence):
            return True
        if _text(row.get("sentence")) and (squash(row["sentence"]) in squash(sentence) or squash(sentence) in squash(row["sentence"])):
            return True
        if ranchor and anchor and squash(ranchor) == squash(anchor):
            return True
    return False


def _block_rule_ids(text):
    block = re.search(r"^BLOCK_RULES\s*=\s*\[(.*?)^\]", text, re.M | re.S)
    return set(re.findall(r"[\"']id[\"']\s*:\s*[\"']([^\"']+)[\"']", block.group(1) if block else ""))


def base_rule_ids(repo):
    """Every rule id the base defines: guard_rules.json and the BLOCK_RULES of every tools/*.py."""
    tools = pathlib.Path(repo) / "tools"
    ids = set()
    try:
        data = json.loads((tools / "guard_rules.json").read_text(encoding="utf-8-sig"))
        ids |= {str(r.get("id")) for r in data.get("rules", []) if isinstance(r, dict) and r.get("id")}
    except (OSError, ValueError, AttributeError):
        pass
    for path in sorted(tools.glob("*.py")):
        if not path.name.startswith("selftest"):
            ids |= _block_rule_ids(path.read_text(encoding="utf-8", errors="replace"))
    return ids


def variant_rule_ids(folder, pattern):
    """(declared BLOCK_RULES ids, G-number strings used) of one adapters/<x>/ folder; self-tests left out."""
    declared, used = set(), set()
    for path in sorted(pathlib.Path(folder).glob("*.py")):
        if path.name.startswith("selftest"):
            continue
        text = path.read_text(encoding="utf-8", errors="replace")
        declared |= _block_rule_ids(text)
        try:
            tree = ast.parse(text)
        except (SyntaxError, ValueError):
            continue
        used |= {n.value for n in ast.walk(tree)
                 if isinstance(n, ast.Constant) and isinstance(n.value, str) and pattern.match(n.value)}
    return declared, used


def load_ids(repo, ids_path=None):
    """(registry dict or None, problems) of the rule-id registry."""
    path = pathlib.Path(ids_path) if ids_path else pathlib.Path(repo).joinpath(*IDS_FILE)
    if not ids_path and not path.is_file():
        path = TOOLS / IDS_FILE[1]
    if not path.is_file():
        return None, ([f"RULE_ID_SCHEMA {path.as_posix()}: no such file"] if ids_path else [])
    try:
        data = json.loads(path.read_text(encoding="utf-8-sig"))
        if data.get("schema") != IDS_SCHEMA:
            raise ValueError(f"schema is not {IDS_SCHEMA}")
        re.compile(data["base"]["pattern"])
        if not all(isinstance(v, dict) and _text(v.get("prefix")) for v in data["variants"].values()):
            raise ValueError("every variant needs a prefix")
        if not all(isinstance(c, dict) and _text(c.get("id")) and _text(c.get("variant"))
                   for c in data.get("collisions", [])):
            raise ValueError("every collision needs id and variant")
    except (OSError, ValueError, KeyError, TypeError, AttributeError, re.error) as error:
        return None, [f"RULE_ID_SCHEMA {_label(path, repo)}: {error}"]
    return data, []


def id_problems(repo, ids_path=None):
    """KI-192: rule ids of the base and the variants in this checkout against the one id registry."""
    data, problems = load_ids(repo, ids_path)
    if data is None:
        return problems
    pattern = re.compile(data["base"]["pattern"])
    prefixes = {name: v["prefix"] for name, v in data["variants"].items()}
    names = sorted(prefixes)
    for i, a in enumerate(names):
        for b in names[i + 1:]:
            if prefixes[a].startswith(prefixes[b]) or prefixes[b].startswith(prefixes[a]):
                problems.append(f"RULE_ID_PREFIX {a}/{b}: prefixes '{prefixes[a]}' and '{prefixes[b]}' overlap; give "
                                "one of them another prefix in RULE_IDS.json")
    base_ids = base_rule_ids(repo)
    for rid in sorted(base_ids):
        owner = next((n for n in names if rid.startswith(prefixes[n])), None)
        if owner:
            problems.append(f"RULE_ID_COLLISION base {rid}: starts with the {owner} prefix '{prefixes[owner]}'; "
                            "a base rule takes a base id (a G-number or a name of its own)")
    known = {(c["id"], c["variant"]): c for c in data.get("collisions", [])}
    for folder in sorted(p for p in (pathlib.Path(repo) / "adapters").glob("*") if p.is_dir()):
        name = folder.name
        declared, used = variant_rule_ids(folder, pattern)
        prefix = prefixes.get(name)
        own = sorted(r for r in declared if not pattern.match(r) and r not in base_ids)
        for rid in own:
            if prefix is None:
                problems.append(f"RULE_ID_PREFIX adapters/{name} {rid}: the folder has no prefix in RULE_IDS.json; add "
                                "one (variants.<folder>.prefix) and name its own rules with it")
            elif not rid.startswith(prefix):
                problems.append(f"RULE_ID_PREFIX adapters/{name} {rid}: a rule of its own takes the prefix "
                                f"'{prefix}' (rename it, e.g. {prefix}{'' if prefix.endswith('_') else '_'}{rid})")
        for rid in sorted((declared | used) & {r for r in declared | used if pattern.match(r)}):
            hint = f"{prefix}{rid[1:]}" if prefix else "<prefix><number>"
            if (rid, name) in known:
                c = known[(rid, name)]
                problems.append(f"RULE_ID_COLLISION adapters/{name} {rid}: means another rule there "
                                f"({c.get('variant_rule', '?')}) than in the base ({c.get('base_rule', '?')}); rename "
                                f"it to {c.get('rename_to') or hint}")
            elif rid not in base_ids:
                problems.append(f"RULE_ID_COLLISION adapters/{name} {rid}: a G-number the base does not define; the "
                                f"next base rule of that number collides (as G53 did); rename it to {hint}, or use "
                                "it only for the same base rule once the base defines it")
    return problems


COUNTS = {"rows": 0, "sentences": 0}


def check(repo, changed_since=None, ids_path=None):
    """Problems of the registries; with changed_since also the added / changed sentences nobody registered."""
    rows, problems = load(repo)
    problems += id_problems(repo, ids_path)
    COUNTS.update(rows=len(rows), sentences=0)  # 5.0.0 C3W R-1: the verdict line says how much was read
    purposes, tests = purpose_ids(repo), suite_tests(repo)
    seen = {}
    for row in rows:
        problems += row_problems(row, repo, purposes, tests)
        rid = row.get("id")
        if _text(rid):
            if rid in seen:
                problems.append(f"RULE_DUPLICATE {rid}: in {seen[rid]} and {row.get('_file')}")
            else:
                seen[rid] = row.get("_file")
    if changed_since:
        change = _load("rule_change", pathlib.Path(repo) / "tools" if (pathlib.Path(repo) / "tools" / "rule_change.py").is_file() else TOOLS)
        try:
            found = change.changes(repo, since=changed_since)
        except change.CannotRun as error:
            raise CannotRun(str(error)) from None
        for item in found:
            if item.get("kind") != "rule" or item.get("status") == "removed":
                continue
            COUNTS["sentences"] += 1
            if not registered(item, rows):
                problems.append(f"RULE_UNREGISTERED {item['file']}#{item.get('anchor') or '-'}: {item['status']} "
                                f"\"{item['sentence'][:80]}\" (add a registry row, or end it with 「（說明）」 if it is "
                                "not a rule)")
    return problems


def main(argv=None):
    sys.stdout.reconfigure(encoding="utf-8", errors="backslashreplace")
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    sub = ap.add_subparsers(dest="cmd", required=True)
    p = sub.add_parser("check", help="check the registries (and with --changed-since the new sentences)")
    p.add_argument("--repo", default=".")
    p.add_argument("--changed-since", metavar="REV")
    p.add_argument("--ids", metavar="FILE", help="the rule-id registry to use (default tools/RULE_IDS.json)")
    a = ap.parse_args(argv)
    try:
        problems = check(a.repo, a.changed_since, a.ids)
    except CannotRun as error:
        print(f"NOT_RUN {error}")
        return 2
    problems, said = _load("_runtime").director_read("rule_row", pathlib.Path(a.repo).resolve(), problems, r"^RULE_UNREGISTERED ")  # KI-404
    for line in problems + [f"~ {x}" for x in said]:
        print(line)
    since = f" sentences={COUNTS['sentences']}" if a.changed_since else ""
    if not COUNTS["rows"] and not problems:  # 5.0.0 C3W R-1: a registry of no row is not a pass
        print(f"RULES_REGISTRY: EMPTY rows=0{since} (not a pass)")
        return 1
    print(f"RULES_REGISTRY: {'FAIL' if problems else 'PASS'} rows={COUNTS['rows']}{since} problems={len(problems)}")
    return 1 if problems else 0


if __name__ == "__main__":
    sys.exit(main())

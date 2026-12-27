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

6.0.0 (KI-485): what a stop goes by. A row that stops (form block / ask, or check with severity FAIL), and every id of a purpose table once the
file has a `stops` map, says `basis`: fact (a file, a field that is filled or not, a hash, an exit code, a number, git, the syntax of a
command), verbatim (the exact words are in a record), read (the Director read the text and kept one line why), or words (the program guesses
what a text means). words is only allowed with a way out in `read_exit`: the name of a check in consent.py READ_AND_GO (the text goes to the
Director, his one line lets it go), or `mark:<text>`, the mark with a reason that whoever read it writes on the line itself. `basis_on`: what it looks at; `other_languages`: "same", or what is different when the project writes in
another language (nobody can say "same" for words). The row holds them, or `stops`: {"<id>": {...}} beside `rules`; a stop that is in no
purpose table is written there as "<tool>:<code>" with `code`: ["tools/x.py:function"]. RULE_NO_BASIS: missing or not one of these;
RULE_WORDS_NO_EXIT: words with no such way out; RULE_BASIS_WORDS: it says fact or verbatim, and the function named in `code` / enforced_by
matches words of a language; name them in `field_words` when they are only DW's own field names, marks or headings (a format, the same in every
language). Asked of a row added or changed in 6.0.0 or later, and of any row that carries a basis; an older registry is left as it is.

--changed-since REV also asks rule_change.py (S6) which sentences of the rule files were added or changed since REV: each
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

proof (6.0.0 KI-467, optional): what a comparison with and without the rule showed (selftests/ARMS.md):
  "proof": {"result": "helps|no_difference|hurts|safety|no_conclusion", "date": "YYYY-MM-DD", "model": "...", "run": "<folder>", "next": "..."}
A row without it is untested: a fact, never a problem. `no_difference` and `hurts` need `next` (改寫、縮短，或留著的原因); "never used" is no
result. RULE_PROOF problems otherwise. With at least one proof, check prints a line that counts the judgment rows by result.
States adapted from garrytan/gstack docs/cut-skills.md; `model` and `date` from nicobailon/skill-diet (both MIT, see NOTICE).

Problems: RULE_PROOF, RULE_SCHEMA, RULE_FIELD, RULE_DUPLICATE, RULE_NO_PURPOSE, RULE_NO_BASIS, RULE_WORDS_NO_EXIT, RULE_BASIS_WORDS, RULE_UNREGISTERED,
RULE_ID_SCHEMA, RULE_ID_COLLISION, RULE_ID_PREFIX, one line each. Exit 0 pass, 1 a problem, 2 cannot run (no registry at all, an
unreadable repo, an unknown REV).
"""
import argparse
import ast
import collections
import importlib.util
import json
import os
import pathlib
import re
import sys

TOOLS = pathlib.Path(__file__).resolve().parent
SCHEMA = "dw-rules-registry/1"
FORMS = ("block", "ask", "remind", "hint", "check", "test", "standard", "text", "judgment")
REQUIRED = ("id", "layer", "source", "sentence", "form", "enforced_by", "added")
EXTRA = {"hint": ("purpose", "trigger"), "remind": ("purpose", "trigger"), "check": ("purpose", "severity"),
         "standard": ("standard",), "judgment": ("judgment_reason", "verify"), "text": ("judgment_reason",)}
BASES = ("fact", "verbatim", "read", "words")  # 6.0.0 (KI-485): what a stop goes by
BASIS_FROM = (6, 0, 0)
A_LANGUAGE = re.compile(r"[\u3040-\u30ff\u3400-\u9fff]")  # DW writes its word lists in Chinese first; a list with none of it is not seen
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
    return [base] + _load("variant_info").adapter_files(repo, "RULES_REGISTRY.json")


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
    for path in [repo / "tools" / "selftest.py"] + sorted(repo.glob("tools/selftests/test_*.py")) + _load("variant_info").adapter_files(repo, "selftest*.py"):
        if path.is_file():
            # KI-272: unittest class methods (indented, maybe async) count too, as in known_issues_check (KI-269)
            names |= set(re.findall(r"^[ \t]*(?:async[ \t]+)?def (test_[A-Za-z0-9_]+)\s*\(", path.read_text(encoding="utf-8", errors="replace"), re.M))
    return names


PROOF_RESULTS = ("helps", "no_difference", "hurts", "safety", "no_conclusion")


def proof_problems(row):
    proof, where = row.get("proof"), row.get("id")
    if proof is None:
        return []
    if not isinstance(proof, dict) or proof.get("result") not in PROOF_RESULTS:
        return [f"RULE_PROOF {where}: result is not one of {', '.join(PROOF_RESULTS)} (a rule nobody tried has no proof field)"]
    out = [f"RULE_PROOF {where}: no {key}" for key in ("date", "model", "run") if not (isinstance(proof.get(key), str) and proof[key].strip())]
    if isinstance(proof.get("date"), str) and not re.fullmatch(r"\d{4}-\d\d-\d\d", proof["date"]):
        out.append(f"RULE_PROOF {where}: date {proof['date']!r} is not YYYY-MM-DD")
    if proof["result"] in ("no_difference", "hurts") and not (isinstance(proof.get("next"), str) and proof["next"].strip()):
        out.append(f"RULE_PROOF {where}: {proof['result']} without `next` (改寫、縮短，或留著的原因)")
    return out


def model_now():
    """The model of this conversation, as its own record names it, or None."""
    try:
        talk = _load("consent").transcript_of(os.environ.get("CLAUDE_CODE_SESSION_ID"))
        return [c["model"] for c in _load("transcript_reader").usage_calls(talk) if c.get("model") and not (c.get("meta") or {}).get("sidechain")][-1]
    except Exception:  # noqa: BLE001 - no conversation, or a platform that does not say
        return None


def proof_line(rows, model=None):
    """6.0.0 (KI-467): how many judgment rules anybody has tried. 6.1.0: and which of the proofs are of another model than MODEL: to be tried again."""
    count = collections.Counter(r["proof"].get("result") if isinstance(r.get("proof"), dict) else "untested" for r in rows if r.get("form") == "judgment")
    old = [str(r.get("id")) for r in rows if isinstance(r.get("proof"), dict) and r["proof"].get("model") != model]
    return (f"RULE_PROOF judgment={sum(count.values())} " + " ".join(f"{k}={count[k]}" for k in (*PROOF_RESULTS, "untested") if count[k])
            + (f"；現在用 {model}，別的模型試過的要重試：{'、'.join(old)}" if model and old else "" if model else "；不知道現在用哪個模型，證明過期沒有沒查"))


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
    out += proof_problems(row)
    return out


def read_exits(repo):
    """The names of the checks whose words the Director may let go (consent.py READ_AND_GO, a variant's read_and_go)."""
    path = pathlib.Path(repo) / "tools" / "consent.py"
    try:
        consent = _load("consent", path.parent if path.is_file() else TOOLS)
        return set(consent.words_checks())
    except Exception:  # noqa: BLE001 - a table nobody can read offers no way out
        return set()


def _source(repo, rel):
    try:
        return (pathlib.Path(repo) / rel).read_text(encoding="utf-8-sig", errors="replace")
    except OSError:
        return ""


def language_words(repo, ref):
    """The word lists of a language that the function REF (`file:function`) matches a text with: the patterns it names or writes itself."""
    rel, _, func = ref.partition(":")
    try:
        tree = ast.parse(_source(repo, rel))
    except (SyntaxError, ValueError):
        return []
    text = lambda node: "".join(c.value for c in ast.walk(node) if isinstance(c, ast.Constant) and isinstance(c.value, str))  # noqa: E731
    named = {t.id: text(n.value) for n in tree.body if isinstance(n, ast.Assign) for t in n.targets
             if isinstance(t, ast.Name) and isinstance(n.value, ast.Call) and getattr(n.value.func, "attr", "") == "compile"}
    found = []
    for node in ast.walk(tree):
        if not isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef, ast.ClassDef)) or node.name != func.split(".")[-1]:
            continue
        for part in ast.walk(node):
            if isinstance(part, ast.Name) and part.id in named:
                found.append((part.id, named[part.id]))
            elif isinstance(part, ast.Call) and getattr(getattr(part.func, "value", None), "id", "") == "re" and part.args:
                found.append((text(part.args[0])[:40], text(part.args[0])))
    return list(dict.fromkeys(name for name, words in found if A_LANGUAGE.search(words)))


def basis_problems(where, row, repo, exits, refs=()):
    """6.0.0 (KI-485): what is missing or wrong in what ROW says it stops by."""
    basis, out = row.get("basis"), []
    if basis not in BASES:
        return [f"RULE_NO_BASIS {where}: basis {basis!r} is not one of {', '.join(BASES)}; a stop says what it goes by. Look for a fact first (a file, a "
                "field, a hash, an exit code); a text goes to the Director to read; else only remind"]
    out += [f"RULE_NO_BASIS {where}: {key} is empty" for key in ("basis_on", "other_languages") if not _text(row.get(key))]
    way = str(row.get("read_exit") or "")
    marked = way.startswith("mark:") and len(way) > 5 and any(way[5:].strip() in _source(repo, ref.partition(":")[0]) for ref in refs)
    if basis == "words" and way not in exits and not marked:
        out.append(f"RULE_WORDS_NO_EXIT {where}: it stops at what words seem to mean, and read_exit {row.get('read_exit')!r} is no check of consent.py "
                   "READ_AND_GO (nor `mark:<the line with a reason>` that its own code reads); go by a fact, let the Director read it and say one line (read_exit), or only remind")
    if basis == "words" and str(row.get("other_languages")).strip().lower() == "same":
        out.append(f"RULE_NO_BASIS {where}: words are not the same in another language; other_languages says what is missed there")
    if basis in ("fact", "verbatim") and not _text(row.get("field_words")):
        for ref in refs:
            words = language_words(repo, ref)
            if words:
                out.append(f"RULE_BASIS_WORDS {where}: basis {basis}, but {ref} matches words of a language ({', '.join(words[:3])}); it is `words`, or "
                           "field_words says which of DW's own field names or marks they are")
    return out


def _version(row):
    found = [tuple(map(int, re.findall(r"\d+", str(row.get(k)))[:3])) for k in ("added", "changed") if VERSION.match(str(row.get(k)))]
    return max(found, default=(0, 0, 0))


def all_basis_problems(repo, rows, purposes):
    """RULE_NO_BASIS, RULE_WORDS_NO_EXIT and RULE_BASIS_WORDS of the rows that stop and of each registry's `stops`."""
    out, exits, stops = [], None, {}
    for path in registry_files(repo):
        try:
            table = json.loads(path.read_text(encoding="utf-8-sig")).get("stops")
        except (OSError, ValueError, AttributeError):
            continue
        label = _label(path, repo)
        if table is not None and not (isinstance(table, dict) and all(isinstance(v, dict) for v in table.values())):
            out.append(f"RULE_SCHEMA {label}: stops is not a map of id to what it stops by")
            continue
        stops[label] = table
    exits = read_exits(repo) if any(stops.values()) or any("basis" in r or _version(r) >= BASIS_FROM for r in rows) else set()
    for row in rows:
        halts = row.get("form") in ("block", "ask") or row.get("form") == "check" and row.get("severity") == "FAIL"
        said = {**((stops.get(row.get("_file")) or {}).get(row.get("id")) or {}), **row}
        if halts and ("basis" in said or _version(row) >= BASIS_FROM):
            refs = [r for r in row.get("enforced_by") or [] if isinstance(r, str) and FUNC_REF.match(r)]
            out += basis_problems(f"{row['_file']} {row.get('id')}", said, repo, exits, refs)
    known = {row.get("id") for row in rows}
    for label, table in stops.items():
        for rid, said in (table or {}).items():
            code = said.get("code") if isinstance(said.get("code"), list) else []
            for ref in code:
                hit = FUNC_REF.match(str(ref))
                if not hit or not _defined(repo, hit["file"], hit["func"]):
                    out.append(f"RULE_FIELD {label} stops {rid}: code {ref} not found in the checkout")
            if rid not in purposes and rid not in known and not code:
                out.append(f"RULE_FIELD {label} stops {rid}: no purpose table and no row has this id; a stop of its own names its `code`")
            if rid not in known:
                out += basis_problems(f"{label} stops {rid}", said, repo, exits, code)
    base = "/".join(BASE_FILE)
    if stops.get(base):  # every rule of the base that can stop a call or a file
        own = {rid for rid in purposes if ":" not in rid} & (base_rule_ids(repo) | known)
        out += [f"RULE_NO_BASIS {base} {rid}: a rule that stops and is not in `stops`; say what it goes by" for rid in sorted(own - set(stops[base]) - known)]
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
    for folder in _load("variant_info").adapter_folders(repo):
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


# ---- 6.1.0 (KI-529): the words of the rules in one file, and a subject for every part ----

TEXTS, REGISTRY = "tools/RULES_TEXT.jsonl", "/".join(BASE_FILE)
CLAUSE = re.compile(r"\s*(?:[-*+]|\d+[.)]|\|)\s*\S")


def plain_words(line):
    """A line of a document as words: no list sign, no bold marks, no comment; a link is its text."""
    line = re.sub(r"<!--.*?-->|<br\s*/?>", " ", line)
    line = re.sub(r"!?\[([^\]]*)\]\([^)]*\)", r"\1", line)
    line = re.sub(r"^\s*(?:[-*+]|\d+[.)])\s+(?:\[[ xX]\]\s*)?", "", line)
    return re.sub(r"\s+", " ", line.replace("**", "").strip().strip("|").replace("|", "｜")).strip()


def text_files(repo):
    return [*sorted((repo / "docs").glob("*.md")), *(p for p in (repo / "PURPOSE.md", repo / "BOOTSTRAP.md") if p.is_file())]


def sections(path):
    """[(line number, heading, clause or None)]: every heading of a document (clause None) and every clause below it, code blocks left out."""
    out, title, fence = [], "", False
    for n, line in enumerate(path.read_text(encoding="utf-8-sig").splitlines(), 1):
        if line.lstrip().startswith("```"):
            fence = not fence
        elif fence:
            continue
        elif re.match(r"#{1,4}\s", line):
            title = line.lstrip("#").strip()
            out.append((n, title, None))
        elif not re.fullmatch(r"[\s|:-]*", line) and not line.lstrip().startswith("<!--"):
            words = plain_words(line)
            if len(words) >= (12 if CLAUSE.match(line) else 30):
                out.append((n, title, words))
    return out


def readme_words(repo):
    """{tool: what tools/README.md says it does}, its first sentences."""
    out = {}
    for line in (repo / "tools" / "README.md").read_text(encoding="utf-8-sig").splitlines():
        found = re.match(r"\|\s*`(\w+)\.py[^`]*`(?:[^|`]|`[^`]*`)*\|\s*((?:[^|`]|`[^`]*`)+)\|", line)  # a | inside `code` ends no cell
        if found and found[1] not in out:
            words = plain_words(re.sub(r"^\d+\.\d+\.\d+ `--[^。]*。", "", found[2].strip()))  # an option that came later is not what the tool is
            out[found[1]] = words if len(words) <= 220 else words[:219] + "…"
    return out


def text_rows(repo):
    """The rows of RULES_TEXT.jsonl: [where, heading, rule id, words] of the documents, the registered rules, the tools and the templates."""
    repo, rows, at = pathlib.Path(repo), [], {}
    for path in text_files(repo):
        rel = path.relative_to(repo).as_posix()
        for n, title, words in sections(path):
            if words:
                rows.append([f"{rel}:{n}", title, "", words])
                at.setdefault(rel, []).append(rows[-1])
    pairs = lambda text: {text[n:n + 2] for n in range(len(text) - 1)}  # noqa: E731
    for rule in json.loads((repo / REGISTRY).read_text(encoding="utf-8-sig"))["rules"]:
        place, _, title = str(rule["source"]).partition("#")
        mine, words = pairs(rule["sentence"]), plain_words(rule["sentence"])
        same = max(at.get(place, []), key=lambda r: len(mine & pairs(r[3])), default=None)
        if same and not same[2] and len(mine & pairs(same[3])) >= 0.7 * len(mine):
            same[2] = rule["id"]  # the sentence as the document has it
        else:
            rows.append([place, title, rule["id"], words])
    says, table = readme_words(repo), json.loads((repo / "tools" / "TOOL_WHEN.json").read_text(encoding="utf-8-sig"))["tools"]
    for name in sorted(table):
        path = repo / "tools" / f"{name}.py"
        words = says.get(name)
        if not words and path.is_file():
            words = plain_words(((ast.get_docstring(ast.parse(path.read_text(encoding="utf-8-sig"))) or "").strip().splitlines() or [name])[0])
        rows.append([f"tools/{name}.py", "工具", "", words or name])
    for rel in sorted(p.relative_to(repo).as_posix() for p in (repo / "templates").rglob("*") if p.is_file()):
        text = (repo / rel).read_text(encoding="utf-8-sig", errors="replace")
        heads = [plain_words(h) for h in re.findall(r"(?m)^#{1,3}\s+(.+)$", text)][:4] if rel.endswith(".md") else [plain_words(text[:160])]
        rows.append([rel, "範本", "", "；".join(h for h in heads if h)[:200] or rel])
        rows += [[f"{rel}:{n}", title, "", words] for n, title, words in files_within(repo / rel)]
    return rows


def files_within(path):
    """[(line, file name, words)] of a template that holds several files, each under a heading with its name (KI-529: the list of ideas was there and no
    question found it)."""
    lines, out = path.read_text(encoding="utf-8-sig", errors="replace").splitlines() if path.suffix == ".md" else [], []
    at = [(n, m) for n, line in enumerate(lines) for m in [re.match(r"##\s+([\w.-]+\.(?:md|jsonl?|html|txt|ya?ml)\b.*)", line)] if m]
    for n, m in at:
        body = " ".join(line.strip(" |#") for line in lines[n + 1:n + 9] if line.strip(" |#`-") and not line.startswith(("```", "## ")))
        out.append((n + 1, re.match(r"[\w.-]+", m[1])[0], plain_words(f"範本 {m[1]}：{body}")[:220]))
    return out


def texts_old(repo):
    """What stands in RULES_TEXT.jsonl is what the documents say now. [] where the pack itself is not (a project)."""
    path = pathlib.Path(repo) / TEXTS
    return [f"RULES_TEXT_OLD {TEXTS} 和文件現在的內容不一樣：跑 python -I -X utf8 tools/rules_registry.py texts --write"] if path.is_file() and path.read_text(
        encoding="utf-8") != as_lines(text_rows(repo)) else []


def as_lines(rows):
    return "".join(json.dumps(row, ensure_ascii=False, separators=(",", ":")) + "\n" for row in rows)


def write_texts(repo):
    rows = text_rows(repo)
    (pathlib.Path(repo) / TEXTS).write_bytes(as_lines(rows).encode("utf-8"))
    return len(rows)


REMINDER = re.compile(r"[\"'(](H-\d+[A-Z]?)[\"']|HINT (H-\d+[A-Z]?)")
MOMENT = re.compile(r"\b(?:SessionStart|UserPromptSubmit|PreToolUse|PostToolUse|Stop)\b")


def unsaid_moments(repo):
    """6.1.0 (KI-540): the reminders (H-...) that a program says to a model and that the list at the head of rule_hints.py does not give a moment for."""
    tools = pathlib.Path(repo) / "tools"
    if not (tools / "rule_hints.py").is_file():
        return []
    listed, now = set(), []
    for line in (ast.get_docstring(ast.parse((tools / "rule_hints.py").read_text(encoding="utf-8-sig")), clean=False) or "").splitlines():
        head = re.match(r"  ((?:H-\w+|[A-Z][A-Z_]+)(?:, [A-Z][\w-]+)*) +\d+ ", line)
        now = head[1].split(", ") if head else now if line.startswith("     ") else []
        listed |= set(now) if MOMENT.search(line) else set()
    said = {name: path.name for path in sorted(tools.glob("*.py")) if path.name not in ("selftest.py", "hints.py", "rules_registry.py")
            for pair in REMINDER.findall(path.read_text(encoding="utf-8-sig", errors="replace")) for name in pair if name}
    return [f"REMINDER_NO_MOMENT {name}（{at}）：在 rule_hints.py 開頭那張表寫它什麼時候說；能在動手前知道的就在動手前說" for name, at in said.items() if name not in listed]


def check(repo, changed_since=None, ids_path=None, model=None):
    """Problems of the registries; with changed_since also the added / changed sentences nobody registered."""
    rows, problems = load(repo)
    problems += id_problems(repo, ids_path)
    problems += unsaid_moments(repo) + texts_old(repo)
    COUNTS.update(rows=len(rows), sentences=0)  # 5.0.0 C3W R-1: the verdict line says how much was read
    COUNTS["proof"] = proof_line(rows, model or model_now()) if any("proof" in row for row in rows) else ""  # nobody tried any: nothing to say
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
    problems += all_basis_problems(repo, rows, purposes)  # 6.0.0 (KI-485)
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
    p.add_argument("--model", help="the model in use: proofs of another one are named (default: the one of this conversation)")
    p = sub.add_parser("texts", help="6.1.0: whether tools/RULES_TEXT.jsonl says what the documents say")
    p.add_argument("--repo", default=".")
    p.add_argument("--write", action="store_true", help="write RULES_TEXT.jsonl anew from the documents")
    a = ap.parse_args(argv)
    if a.cmd == "texts":
        if a.write:
            print(f"~ {TEXTS}: {write_texts(a.repo)} rows")
        problems = texts_old(a.repo)
        print("\n".join([*problems, f"RULES_TEXT: {'FAIL' if problems else 'PASS'} problems={len(problems)}"]))
        return 1 if problems else 0
    try:
        problems = check(a.repo, a.changed_since, a.ids, a.model)
    except CannotRun as error:
        print(f"NOT_RUN {error}")
        return 2
    problems, said = _load("_runtime").director_read("rule_row", pathlib.Path(a.repo).resolve(), problems, r"^RULE_UNREGISTERED ")  # KI-404
    for line in problems + [f"~ {x}" for x in said] + ([COUNTS["proof"]] if COUNTS.get("proof") else []):
        print(line)
    since = f" sentences={COUNTS['sentences']}" if a.changed_since else ""
    if not COUNTS["rows"] and not problems:  # 5.0.0 C3W R-1: a registry of no row is not a pass
        print(f"RULES_REGISTRY: EMPTY rows=0{since} (not a pass)")
        return 1
    print(f"RULES_REGISTRY: {'FAIL' if problems else 'PASS'} rows={COUNTS['rows']}{since} problems={len(problems)}")
    return 1 if problems else 0


if __name__ == "__main__":
    sys.exit(_load("_runtime").within(main))

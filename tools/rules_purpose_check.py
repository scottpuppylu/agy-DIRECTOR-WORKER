#!/usr/bin/env python3
"""No false blocks (5.0.0, KI-156 / KI-188): every check that can stop a call says why, and normal work passes.

  rules_purpose_check.py check [--rules guard_rules.json] [--tools-dir DIR]
      Each rule of guard_rules.json that denies or asks needs "purpose", "why_not_remind" and 3 or more example_allow;
      each example_allow must pass every check below under both profiles. Each BLOCK_RULES entry of hook_guard.py,
      stop_gate.py, dispatch_check.py, safety_gate.py and delete_guard.py needs purpose, why_not_remind and (unless it
      only reminds) 3 or more negatives, each run through that file's own probe (hook_guard: its rules, its built-in
      checks, the runtime danger rules, the pause allow list and the director write check). 5.0.0 KI-251: so does
      each module a variant lists in its adapters/<x>/VARIANT.json `block_rule_modules` (paths from the repo root, read
      with variant_info.variant_values beside --tools-dir, default this folder); a variant entry also names its
      allowed way (exit, allowed or way_out), a `refines` must name a rule of the rules file (hook_guard.first), and
      the module needs false_block_probe(rule_id, negative). Prints nothing when all is well; otherwise one
      `FAIL ...` line per problem and exit 1.
  rules_purpose_check.py replay --calls FILE.jsonl [--rules F] [--profile worker|director] [--summary]
      Every hook input of a normal-work record (one JSON object per line: tool_name, tool_input, optional cwd, and
      "expect": "block" for a call that must be stopped) through every check above. A stop of an unmarked call prints
      `FALSE_BLOCK line N <check> <tool>`, a marked call that passes `MISSED line N <tool>`; either is exit 1. Prints
      nothing when all is well (--summary adds one count line).
  rules_purpose_check.py order ORDER.md [--rules F]
      6.0.0: the examples of the order's 不誤擋 section that name a command in `backticks`, each judged by every check above; the command
      itself never runs. `FALSE_BLOCK example n` is exit 1; an example with no command is NOT_CHECKED (the Director reads it). dw.py done runs it.
  rules_purpose_check.py corpus --transcript FILE.jsonl|FOLDER [...] --out FILE.jsonl
      The tool calls of Claude Code transcripts (a folder: every *.jsonl under it) as hook inputs with no content: only
      the tool name and its command, path, pattern or url. File contents, edit strings, prompts, tool results and
      chat text are not kept; inside what is kept the home folder becomes ~, a here-document body becomes
      <content not kept>, and tokens, passwords and e-mail addresses are masked (secret_mask.py). The corpus stays on
      this machine (C1A ruling 4): an --out inside a git work tree is refused (exit 2). Then `replay --calls` it.
      tools/samples/normal_work_calls.jsonl is written by hand.
  rules_purpose_check.py overrides --log AUDIT.jsonl | --block-log BLOCKS.jsonl
      --log (audit_log.py / hook_guard --audit): per rule, the stops and how many ran anyway as they were: an ask or a
      remind followed by a result with the same tool_use_id, or a deny followed later by a result of the same tool
      and input. Many overrides mark a false-block suspect: `OVERRIDES <rule> stops=n overridden=n`.
      --block-log (hook_guard --block-log): stops per rule and decision only (it has no content to compare).
  rules_purpose_check.py latency [--runs N] [--rules F]
      Wall time of one hook_guard.py run (start to exit) for typical calls: `LATENCY <call> runs=N median=..ms
      p95=..ms max=..ms` (KI-107). Python's own start-up is most of it.
Exit 0 pass, 1 a problem found, 2 usage.

Prior art (5.0.0 survey, see the version report): OPA `opa test` keeps allow and deny cases beside each policy (pattern
used: counter-examples next to the rule); destructive_command_guard replays real command history against its rules
and logs decisions only (pattern used: replay and the content-free block log). Neither is adopted as code: both
need another runtime (Rego / Rust) and neither reads guard_rules.json.
"""
import argparse
import importlib.util
import json
import os
import pathlib
import re
import statistics
import subprocess
import sys
import tempfile
import time

TOOLS = pathlib.Path(__file__).resolve().parent
MODULES = ("hook_guard", "stop_gate", "dispatch_check", "safety_gate", "delete_guard", "pack_check",
           "gate_check", "rule_copies")  # 5.0.0: the last three (KI-172..175)
PROFILES = ("worker", "director")
KEEP_FIELDS = ("command", "file_path", "notebook_path", "path", "pattern", "glob", "url")
_cache = {}


def load(name):
    if name not in _cache:
        spec = importlib.util.spec_from_file_location(f"rpc_{name}", TOOLS / f"{name}.py")
        module = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(module)
        _cache[name] = module
    return _cache[name]


class Hook:
    """hook_guard's checks of one call, without running the hook process."""

    def __init__(self, rules_path):
        self.hg = load("hook_guard")
        self.rules_path = str(rules_path)
        self.data = self.hg.load_rules(self.rules_path)
        rt = self.hg.load_runtime()
        settings = rt.load_runtime(None)[0]
        self.danger, _ = self.hg.danger_rules(settings.get("danger") or {})
        self.roles = settings.get("roles") or {}
        self.home = self.hg.rule_path(str(pathlib.Path.home()), None)

    def stops(self, call, profile="worker"):
        """The ids of every check that would stop CALL (deny or ask), in a stable order. 5.0.0 KI-228: an error inside
        the checks stops the call in the hook (HOOK_ERROR), so it counts as a stop here too."""
        try:
            return self._stops(call, profile)
        except Exception:  # noqa: BLE001 - the hook denies or asks on it (hook_guard.hook_error)
            return ["HOOK_ERROR"]

    def _stops(self, call, profile):
        hg, out = self.hg, []
        out += [rid for decision, rid, _ in hg.decide(self.data, profile, call, self.rules_path) if decision in ("deny", "ask")]
        tool_input = call.get("tool_input") if isinstance(call.get("tool_input"), dict) else {}
        command = tool_input.get("command")
        if call.get("tool_name") in hg.SHELL_TOOLS and isinstance(command, str):
            if hg.reason(command, "powershell" if call.get("tool_name") == "PowerShell" else "bash"):
                out.append("builtin")
        lines, written, cwd, gits = hg.call_facts(call, self.roles.get("write_tools") or [])
        hit = hg.danger_hit(self.danger, lines, written, cwd, self.home)
        if hit:
            out.append(hit["id"])
        return out

    def paused_stop(self, call, profile="worker"):
        return not self.hg.pause_verdict(call, self.data, profile)  # 5.0.0 KI-213: the verdict both pause paths use

    def director_stop(self, call):
        lines, written, cwd, gits = self.hg.call_facts(call, self.roles.get("write_tools") or [])
        return bool(self.hg.director_write(self.roles, written, gits, cwd, self.home))


def in_no_project(probe, *args):
    """PROBE run in an empty folder: an example that quotes the user is no question about this project, and leaves no record in it (KI-521)."""
    here = os.getcwd()
    with tempfile.TemporaryDirectory(ignore_cleanup_errors=True) if sys.version_info >= (3, 10) else tempfile.TemporaryDirectory() as empty:
        os.chdir(empty)
        try:
            return probe(*args)
        finally:
            os.chdir(here)


def as_call(item):
    """[tool, text] of a BLOCK_RULES negative as a hook input."""
    tool, text = item
    if tool in ("Bash", "PowerShell", "Monitor"):
        return {"tool_name": tool, "tool_input": {"command": text}}
    return {"tool_name": tool, "tool_input": {"file_path": text}}


def as_list(value):
    return value if isinstance(value, list) else [value]


VARIANT_WAYS = ("exit", "allowed", "way_out")  # the allowed-way field names variants use (agy exit, cdx way_out)


def variant_modules(tools_dir=None):
    """5.0.0 KI-251: ([(label, module)], problems) for every module listed in a variant's VARIANT.json
    `block_rule_modules` (DISPATCH_BATCH3 3.1), read with variant_info.variant_values beside TOOLS_DIR (default this
    folder); paths are from the repo root (the folder above TOOLS_DIR). A VARIANT.json that cannot be read, a value
    that is not a list of paths, a path outside the repo or missing, and a module that cannot be loaded are FAIL."""
    folder = pathlib.Path(tools_dir) if tools_dir else TOOLS
    values, read_problems = load("variant_info").variant_values("block_rule_modules", folder)
    problems = [f"FAIL {line}" for line in read_problems]
    root = folder.resolve().parent
    found = []
    for variant, paths in sorted(values.items()):
        if not isinstance(paths, list) or not all(isinstance(item, str) and item.strip() for item in paths):
            problems.append(f"FAIL {variant}: block_rule_modules must be a list of .py paths from the repo root")
            continue
        for rel in paths:
            path = pathlib.Path(os.path.realpath(root / rel))
            if root not in path.parents or path.suffix != ".py":
                problems.append(f"FAIL {variant}: block_rule_modules {rel!r} is not a .py file inside the repo")
                continue
            if not path.is_file():
                problems.append(f"FAIL {variant}: block_rule_modules {rel!r} not found")
                continue
            try:
                spec = importlib.util.spec_from_file_location(f"rpc_variant_{len(found)}_{path.stem}", path)
                module = importlib.util.module_from_spec(spec)
                spec.loader.exec_module(module)
            except Exception as error:  # noqa: BLE001 - any error loading a variant module is that module's FAIL
                problems.append(f"FAIL {rel}: cannot be loaded ({type(error).__name__})")
                continue
            found.append((rel, module))
    return found, problems


def variant_problems(rules, tools_dir=None):
    """5.0.0 KI-251: the FAIL lines for the variant modules (variant_modules): the base BLOCK_RULES fields, an allowed
    way, a known `refines` and 3 or more negatives that the module's own false_block_probe lets through."""
    modules, problems = variant_modules(tools_dir)
    known = {r.get("id") for r in rules}
    for rel, module in modules:
        table = getattr(module, "BLOCK_RULES", None)
        if not isinstance(table, list):
            problems.append(f"FAIL {rel}: no BLOCK_RULES table (purpose, why_not_remind, negatives per check)")
            continue
        probe = getattr(module, "false_block_probe", None)
        if not callable(probe):
            problems.append(f"FAIL {rel}: no false_block_probe(rule_id, negative)")
        for entry in table:
            if not isinstance(entry, dict):
                problems.append(f"FAIL {rel}: a BLOCK_RULES entry is not an object")
                continue
            rid = f"{rel}:{entry.get('id')}"
            for key in ("purpose", "why_not_remind"):
                if not (isinstance(entry.get(key), str) and entry[key].strip()):
                    problems.append(f"FAIL {rid}: no {key}")
            if not any(isinstance(entry.get(key), str) and entry[key].strip() for key in VARIANT_WAYS):
                problems.append(f"FAIL {rid}: no allowed way ({' / '.join(VARIANT_WAYS)})")
            if "refines" in entry and entry["refines"] not in known:
                problems.append(f"FAIL {rid}: refines {entry['refines']!r} is not a rule of the rules file")
            negatives = entry.get("negatives") or []
            reminds_only = "never blocks" in str(entry.get("why_not_remind", ""))
            if len(negatives) < 3 and not reminds_only:
                problems.append(f"FAIL {rid}: {len(negatives)} negatives; a blocking check needs 3 or more")
            if not callable(probe):
                continue
            for item in negatives:
                try:
                    stopped = in_no_project(probe, entry.get("id"), item)
                except Exception as error:  # noqa: BLE001 - a probe that fails cannot show the negative passes
                    problems.append(f"FAIL {rid}: false_block_probe failed ({type(error).__name__})")
                    break
                if stopped:
                    shown = item if isinstance(item, str) else " ".join(map(str, item))
                    problems.append(f"FAIL {rid}: negative {shown[:60]!r} is stopped by {entry.get('id')}")
    return problems


def check(rules_path, tools_dir=None):
    problems = []
    hook = Hook(rules_path)
    for rule in hook.data["rules"]:
        rid = rule["id"]
        blocks = any(rule["decision"].get(p) in ("deny", "ask") for p in PROFILES)
        if not blocks:
            continue
        for key in ("purpose", "why_not_remind"):
            if not (isinstance(rule.get(key), str) and rule[key].strip()):
                problems.append(f"FAIL {rid}: no {key} (what the rule is for / why a reminder is not enough)")
        negatives = as_list(rule.get("example_allow") or [])
        if len(negatives) < 3:
            problems.append(f"FAIL {rid}: {len(negatives)} example_allow; a blocking rule needs 3 or more near-boundary "
                            "calls it must let through")
        for n, call in enumerate(negatives):
            for profile in PROFILES:
                got = hook.stops(call, profile)
                if got:
                    problems.append(f"FAIL {rid}: example_allow {n} is stopped by {', '.join(got)} [{profile}]")
    for name in MODULES:
        module = load(name)
        table = getattr(module, "BLOCK_RULES", None)
        if not isinstance(table, list):
            problems.append(f"FAIL {name}.py: no BLOCK_RULES table (purpose, why_not_remind, negatives per check)")
            continue
        for entry in table:
            rid = f"{name}:{entry.get('id')}"
            for key in ("purpose", "why_not_remind"):
                if not (isinstance(entry.get(key), str) and entry[key].strip()):
                    problems.append(f"FAIL {rid}: no {key}")
            negatives = entry.get("negatives") or []
            reminds_only = "never blocks" in str(entry.get("why_not_remind", ""))
            if len(negatives) < 3 and not reminds_only:
                problems.append(f"FAIL {rid}: {len(negatives)} negatives; a blocking check needs 3 or more")
            for item in negatives:
                if name == "hook_guard":
                    call = as_call(item)
                    if entry["id"] == "PAUSE":
                        stopped = ["PAUSE"] if hook.paused_stop(call) else []
                    elif entry["id"] == "DW6":
                        stopped = ["DW6"] if hook.director_stop(call) else []
                    else:
                        stopped = hook.stops(call, "worker")
                else:
                    stopped = [entry["id"]] if in_no_project(module.false_block_probe, entry["id"], item) else []
                if stopped:
                    shown = item if isinstance(item, str) else " ".join(map(str, item))
                    problems.append(f"FAIL {rid}: negative {shown[:60]!r} is stopped by {', '.join(stopped)}")
    problems += variant_problems(hook.data["rules"], tools_dir)  # 5.0.0 KI-251
    for line in problems:
        print(line)
    return 1 if problems else 0


def read_jsonl(path):
    for n, line in enumerate(pathlib.Path(path).read_text(encoding="utf-8-sig").splitlines(), 1):
        if line.strip():
            yield n, json.loads(line)


def replay(calls, rules_path, profile, summary):
    hook = Hook(rules_path)
    problems, count, marked = [], 0, 0
    for n, call in read_jsonl(calls):
        count += 1
        expect = call.pop("expect", None)
        marked += expect == "block"
        got = hook.stops(call, profile)
        if got and expect != "block":
            problems.append(f"FALSE_BLOCK line {n} {','.join(got)} {call.get('tool_name')}")
        elif not got and expect == "block":
            problems.append(f"MISSED line {n} {call.get('tool_name')}")
    for line in problems:
        print(line)
    if not count:  # 5.0.0 C3W (R-1, KI-208 widened): a replay of no call is not a pass
        print("REPLAY: EMPTY calls=0 (no tool call in the log; not a pass)")
        return 1
    if summary:
        print(f"REPLAY: {'FAIL' if problems else 'OK'} calls={count} must_block={marked} problems={len(problems)}")
    return 1 if problems else 0


def order_examples(order, rules_path):
    """Exit code: 1 when a check would stop an example the order says must go through, 3 when there is nothing to judge."""
    dispatch = load("dispatch_check")
    text = pathlib.Path(order).read_text(encoding="utf-8-sig")
    head = dispatch.FB_HEADING.search(text)
    if not head:
        return load("_runtime").nothing_checked("FALSE_BLOCK_EXAMPLES", "工單沒有「不誤擋」段")
    body = re.split(r"^#{1,6}[ \t]", text[head.end():], maxsplit=1, flags=re.M)[0]
    rows = [m.group(0) + body[m.end():].split("\n", 1)[0] for m in dispatch.FB_ITEM.finditer(body)]
    rows = [r.strip() for r in rows if not dispatch.FB_PURPOSE.match(r) and not dispatch.FB_WHY.match(r)]
    hook, stopped, unread = Hook(rules_path), 0, []
    for n, row in enumerate(rows, 1):
        commands = re.findall(r"`([^`]+)`", row)
        if not commands:
            unread.append(str(n))
        for command in commands:
            got = hook.stops({"tool_name": "Bash", "tool_input": {"command": command}})
            stopped += bool(got)
            if got:
                print(f"FALSE_BLOCK example {n} {','.join(got)}: {command[:120]}")
    if unread:
        print(f"NOT_CHECKED FALSE_BLOCK_EXAMPLES: 第 {'、'.join(unread)} 個例子沒有用反引號寫指令，由總監自己試")
    if len(unread) == len(rows):
        return load("_runtime").nothing_checked("FALSE_BLOCK_EXAMPLES", "沒有一個例子寫了指令")
    print(f"FALSE_BLOCK_EXAMPLES: {'FAIL' if stopped else 'OK'} examples={len(rows)} stopped={stopped}")
    return 1 if stopped else 0


HEREDOC = re.compile(r"(<<-?[ \t]*(['\"]?)([A-Za-z_][\w-]*)\2[^\n]*\n)(.*?)(^[ \t]*\3[ \t]*$)", re.S | re.M)
EMAIL = re.compile(r"[A-Za-z0-9._%+-]+@[A-Za-z0-9-]+(?:\.[A-Za-z0-9-]+)*\.[A-Za-z]{2,}")


def scrub(value, home):
    """A kept field with no content: the home folder as ~, here-document bodies, secrets and e-mail addresses gone."""
    text = str(value)
    for form in {home, home.replace("/", "\\")}:
        if form:
            text = re.sub(re.escape(form), "~", text, flags=re.I)
    text = HEREDOC.sub(lambda m: m.group(1) + "<content not kept>\n" + m.group(5), text)
    text = load("secret_mask").mask(text)[0]
    return EMAIL.sub("<email>", text)


def work_tree(path):
    """The git work tree a path would land in (None when it is outside any repo)."""
    for folder in [path.parent, *path.parent.parents]:
        if (folder / ".git").exists():
            return folder
    return None


def transcript_files(items):
    for item in items:
        path = pathlib.Path(item)
        yield from sorted(path.rglob("*.jsonl")) if path.is_dir() else [path]


def corpus(transcripts, out):
    home = pathlib.Path.home().as_posix()
    repo = work_tree(pathlib.Path(out).resolve())
    if repo:
        print(f"FAIL corpus: --out is inside the git work tree {repo.as_posix()}; the corpus stays on this machine "
              "outside any repo (C1A ruling 4). Write it to a scratch or cache folder instead.")
        return 2
    rows, files, bad = [], 0, 0
    for path in transcript_files(transcripts):
        files += 1
        try:
            entries = list(read_jsonl(path))
        except ValueError:  # a transcript cut off mid-line while it was written: count it and go on
            bad += 1
            continue
        for _, entry in entries:
            message = entry.get("message") if isinstance(entry, dict) else None
            content = message.get("content") if isinstance(message, dict) else None
            for block in content if isinstance(content, list) else []:
                if isinstance(block, dict) and block.get("type") == "tool_use" and isinstance(block.get("input"), dict):
                    kept = {k: scrub(v, home) for k, v in block["input"].items() if k in KEEP_FIELDS and isinstance(v, str)}
                    rows.append({"tool_name": block.get("name"), "tool_input": kept})
    pathlib.Path(out).write_text("".join(json.dumps(r, ensure_ascii=False) + "\n" for r in rows), encoding="utf-8")
    print(f"CORPUS: transcripts={files} unreadable={bad} calls={len(rows)} out={pathlib.Path(out).as_posix()}")
    return 0


def overrides(log, block_log):
    stops, over = {}, {}
    if block_log:
        for _, entry in read_jsonl(block_log):
            key = (entry.get("rule") or "?", entry.get("decision") or "?")
            stops[key] = stops.get(key, 0) + 1
        for (rule, decision), n in sorted(stops.items()):
            print(f"STOPS {rule} decision={decision} n={n}")
        return 0
    entries = [e for _, e in read_jsonl(log) if isinstance(e, dict)]
    for k, entry in enumerate(entries):
        if entry.get("kind") != "decision":
            continue
        decision = (entry.get("result") or {}).get("status")
        if decision not in ("deny", "ask", "remind"):
            continue
        rule = str(entry.get("rule") or "?").split()[0]
        stops[rule] = stops.get(rule, 0) + 1
        later = [e for e in entries[k + 1:] if e.get("kind") in ("result", "failure")]
        if decision == "deny":
            ran = any(e.get("tool") == entry.get("tool") and e.get("input") == entry.get("input") for e in later)
        else:
            ran = bool(entry.get("tool_use_id")) and any(e.get("tool_use_id") == entry.get("tool_use_id") for e in later)
        over[rule] = over.get(rule, 0) + ran
    print(f"CALLS {sum(e.get('kind') in ('result', 'failure') for e in entries)}")
    for rule in sorted(stops):
        print(f"OVERRIDES {rule} stops={stops[rule]} overridden={over.get(rule, 0)}")
    return 0


LATENCY_CALLS = {"bash git status": {"tool_name": "Bash", "tool_input": {"command": "git status"}},
                 "bash pipeline": {"tool_name": "Bash", "tool_input": {"command": "git log --oneline -5 | head -3"}},
                 "read file": {"tool_name": "Read", "tool_input": {"file_path": "README.md"}},
                 "write file": {"tool_name": "Write", "tool_input": {"file_path": "notes/a.md", "content": "x"}},
                 "denied rm": {"tool_name": "Bash", "tool_input": {"command": "rm -rf build"}}}


def latency(runs, rules_path):
    for name, call in LATENCY_CALLS.items():
        times = []
        for _ in range(runs):
            start = time.perf_counter()
            subprocess.run([sys.executable, "-I", "-X", "utf8", str(TOOLS / "hook_guard.py"), "--mode", "block",
                            "--rules", str(rules_path), "--profile", "worker"], input=json.dumps(call),
                           capture_output=True, encoding="utf-8")
            times.append((time.perf_counter() - start) * 1000)
        times.sort()
        p95 = times[min(len(times) - 1, int(round(0.95 * (len(times) - 1))))]
        print(f"LATENCY {name} runs={runs} median={statistics.median(times):.0f}ms p95={p95:.0f}ms max={times[-1]:.0f}ms")
    return 0


def main(argv=None):
    if hasattr(sys.stdout, "reconfigure"):
        sys.stdout.reconfigure(encoding="utf-8", errors="replace")
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0], formatter_class=argparse.RawDescriptionHelpFormatter,
                                 epilog=__doc__)
    sub = ap.add_subparsers(dest="mode", required=True)
    for name in ("check", "replay", "latency", "order"):
        p = sub.add_parser(name)
        p.add_argument("--rules", default=str(TOOLS / "guard_rules.json"))
    sub.choices["check"].add_argument("--tools-dir", default=None)  # 5.0.0 KI-251: where adapters/ is looked for
    sub.choices["replay"].add_argument("--calls", required=True)
    sub.choices["replay"].add_argument("--profile", choices=PROFILES, default="worker")
    sub.choices["replay"].add_argument("--summary", action="store_true")
    sub.choices["latency"].add_argument("--runs", type=int, default=5)
    sub.choices["order"].add_argument("order")
    p = sub.add_parser("corpus")
    p.add_argument("--transcript", nargs="+", required=True)
    p.add_argument("--out", required=True)
    p = sub.add_parser("overrides")
    group = p.add_mutually_exclusive_group(required=True)
    group.add_argument("--log")
    group.add_argument("--block-log")
    a = ap.parse_args(argv)
    try:
        if a.mode == "check":
            return check(a.rules, a.tools_dir)
        if a.mode == "replay":
            return replay(a.calls, a.rules, a.profile, a.summary)
        if a.mode == "order":
            return order_examples(a.order, a.rules)
        if a.mode == "corpus":
            return corpus(a.transcript, a.out)
        if a.mode == "overrides":
            return overrides(a.log, a.block_log)
        return latency(max(1, a.runs), a.rules)
    except (OSError, ValueError) as error:
        print(f"FAIL input: {type(error).__name__}: {error}")
        return 2
    except Exception as error:  # hook_guard.RulesError: the rules file itself is bad (a blank purpose, a bad regex)
        if type(error).__name__ != "RulesError":
            raise
        print(f"FAIL rules: {error}")
        return 1


if __name__ == "__main__":
    sys.exit(main())

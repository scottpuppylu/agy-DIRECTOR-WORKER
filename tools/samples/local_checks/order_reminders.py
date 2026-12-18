"""An optional sample for tools/local_checks/ (5.1.0, KI-335): two reminders about orders not dispatched yet.

Off until the project copies it: samples/local_checks/order_reminders.py -> local_checks/order_reminders.py, both in the
tools/ folder of the project (DIRECTOR/tools/). No install ever touches local_checks/. To leave one rule out, delete its
name from RULES; to take it out, delete the copy. Both only remind (WARN), at the end of a turn.

What DW checks by itself is not repeated here:
  gate_check.py --order       an order with RESEARCH_CLASS = NEEDS_RESEARCH lists its candidates (C0, KI-155)
  dispatch_check.py --order   an order that changes one of DW's own blocking files has a 不誤擋 section (KI-156)
These are the two cases DW leaves to the project:
  candidates   an order marked ROUTINE (no C0 needed) whose goal says it makes something new, and that names no
               existing one: no C0 section and no `現成候選: ...` line (`現成候選: N/A <reason>` is an answer)
  false_block  an order that changes the project's own checks (a file under local_checks/, the guard_wrapper of
               director_work.json) with no 不誤擋 section and no `誤擋: N/A <reason>` line
"""
import importlib.util
import json
import pathlib
import re
import time

GATES = ("stop_gate",)
RULES = ("candidates", "false_block")
RECENT_HOURS = 24  # an order nobody touched for a day is not what this turn was about
MAKES = re.compile(r"新增|自製|自己做|從零|做一(?:個|套|份)|建立|製作|重寫|\b(?:build|create|write|make) (?:a|an|our own|new)\b", re.I)
NAMED = re.compile(r"^[ \t]*(?:[-*][ \t]*)?(?:現成候選|EXISTING_CANDIDATES)[ \t]*[:：=][ \t]*[^\s<]", re.M | re.I)
TOOLS = pathlib.Path(__file__).resolve().parent.parent


def tool(name):
    spec = importlib.util.spec_from_file_location(f"dw_local_{name}", TOOLS / f"{name}.py")
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def goal(text):
    """The title and the bold goal line of an order (templates/WORK_ORDER.md)."""
    return " ".join(line for line in text.splitlines()[:6] if line.startswith(("#", "**")))


def check(gate, context):
    director = pathlib.Path(context["config"]).resolve().parent if context.get("config") else \
        pathlib.Path(context["repo"]) / "DIRECTOR"
    orders = [p for p in sorted((director / "orders").glob("*.md")) if time.time() - p.stat().st_mtime < RECENT_HOURS * 3600]
    if not orders:
        return []
    gates, prior, dispatch = tool("gate_check"), tool("prior_art_check"), tool("dispatch_check")
    log, config = director / "DIRECTOR_LOG.md", director / "director_work.json"
    lines = log.read_text(encoding="utf-8-sig").splitlines() if log.is_file() else []
    sent = {hit[1].upper() for hit in map(gates.DISPATCH.fullmatch, lines) if hit}
    wrapper = json.loads(config.read_text(encoding="utf-8-sig")).get("guard_wrapper") if config.is_file() else None
    out = []
    for path in orders:
        text = path.read_text(encoding="utf-8-sig", errors="replace")
        if {name.upper() for name in gates.order_ids(text, path)} & sent:
            continue
        if "candidates" in RULES and prior.header_value(text, "RESEARCH_CLASS") == "ROUTINE" and MAKES.search(goal(text)) \
                and not prior.c0_section(text) and not NAMED.search(text):
            out.append(("WARN", f"ORDER_CANDIDATES {path.name}: it makes something new and names no existing one; add "
                        "`現成候選: <名稱、連結或檔案>` or `現成候選: N/A <原因>`"))
        own = [p for p in dispatch.scope_paths(text) if "local_checks/" in p.replace("\\", "/")
               or wrapper and pathlib.PurePath(p).name == pathlib.PurePath(wrapper).name]
        if "false_block" in RULES and own and not dispatch.FB_NA.search(text) and not dispatch.FB_HEADING.search(text):
            out.append(("WARN", f"ORDER_FALSE_BLOCK {path.name}: it changes the project's own check ({', '.join(own)}); say "
                        "what it must still let through (a `## 不誤擋` section, 3 examples) or `誤擋: N/A <原因>`"))
    return out

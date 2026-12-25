"""Plan-table orphan rows (5.0.0, KI-152, WO-410-05): a row of a plan or status table may not end at "unknown".

  python tools/plan_rows_check.py PLAN.md [MORE.md ...]
  python tools/plan_rows_check.py --config director_work.json      (the table(s) named by `plan_table`)

A table row that says ❓, 狀態不明, 沒工單, 沒人追 or 等 PO is a row with nowhere to go unless the same row names where it
goes: a work order (WO-...), a decision (DD-..., PO-..., L0-...) or evidence (an http(s) address or a file such as
report.md). Such a row fails PLAN_ORPHAN_ROW. 等 PO is kept for what only the user can give: their identity, an account,
a key or password, a payment, or a taste / art call; any other 等 PO row writes how the agent checks it itself
(`自驗: <how>`) and fails PLAN_WAIT_OWNER_NO_REASON without one. A 等 PO row with its reason needs no work order (the
user is where it goes); `自驗: <how>` also counts as a place for the other words. With two plan files or more, one is the master and
every other one says so in a line naming it (`以 <master file name> 為準`, or `MASTER = <name>`), or PLAN_NOT_ONE.

Whatever language the table is in (6.0.0, KI-485): in a table with a column for who does it (負責, owner) and one for when to look again (叫醒,
wake, CHECK_BY), a row with both cells empty, no place and no done mark (✅ ✔ ☑ [x]) fails PLAN_ROW_NOBODY. Rows of other tables that name no place
are listed, never failed: what a word says in a language nobody taught this program is for the Director to read. A row he has read goes with one
line why (consent.py READ_AND_GO, plan_words); a changed row is read again.

Not checked (never blocked): words in prose outside a table, the header row of a table, anything inside a ``` block,
a word quoted in 「」 or a `code span` (a rule naming the word, not a row's status).
Exit 1 when a file fails, 0 otherwise; a `--config` without `plan_table` prints NOT_CONFIGURED and exits 0.
Module use (stop_gate): problems(text, label) and check_files(paths) return the `✗` lines.
"""
import argparse
import json
import pathlib
import re
import sys

# the stop words of WO-410-05 (lesson 23 of the reorg study); 等PO / 等 PO / 等待 PO all count; 乾等 PO names the bad habit itself
STOP = re.compile(r"❓|狀態不明|沒工單|沒人追|(?<!乾)等待?[ \t]*PO(?![A-Za-z])")
WAIT_OWNER = re.compile(r"(?<!乾)等待?[ \t]*PO(?![A-Za-z])")
# where a row goes: a work order, a decision, or evidence (an address or a file a reader can open)
WHERE = re.compile(r"\bWO-[A-Za-z0-9][\w.-]*|\b(?:DD|PO|L0)-[A-Za-z0-9][\w.-]*|https?://\S+"
                   r"|[\w./\\-]+\.(?:md|json|jsonl|log|txt|csv|png|jpe?g|gif|mp4|zip|html?|py|yaml|yml)\b")
# what only the user can give (WO-410-05): identity, account, key / password, payment, a taste call
OWNER_ONLY = re.compile(r"身分|身份|帳號|帳戶|登入|金鑰|密碼|權杖|token|付款|付費|購買|品味|美術|驗收|ART_PASS|簽核", re.I)
SELF_CHECK = re.compile(r"自驗[ \t]*[:：][ \t]*\S")
OWNER_COLUMN = re.compile(r"[\s*`]*(?:負責(?:人|的人)?|owner)[\s*`]*", re.I)
WAKE_COLUMN = re.compile(r"[\s*`]*(?:叫醒(?:時機|時間)?|何時再看|wake(?:_at)?|check_by)[\s*`]*", re.I)
DONE_MARK = re.compile(r"[✅✔☑]|\[[xX]\]")
FENCE = re.compile(r"^[ \t]*```.*?^[ \t]*```[^\n]*$", re.M | re.S)
QUOTED = re.compile(r"`[^`\n]*`|「[^」\n]*」")  # a word quoted is a mention (a rule naming it), not the row's status
MASTER = re.compile(r"以[ \t]*`?([^`\s]+?)`?[ \t]*為準|^[ \t]*MASTER[ \t]*=[ \t]*`?([^`\s]+)`?", re.M)


def table_rows(text):
    """(line number, row text) of every data row of every Markdown table, outside ``` blocks: the first row of a
    table is its header and the |---| row its rule; both are skipped."""
    blanked = FENCE.sub(lambda m: "\n" * m.group(0).count("\n"), text)
    rows, inside = [], False
    for n, line in enumerate(blanked.splitlines(), 1):
        if not line.strip().startswith("|"):
            inside = False
            continue
        if not inside:
            inside = True  # the header row
            continue
        if re.fullmatch(r"[\s|:\-]*", line):
            continue
        rows.append((n, line.strip()))
    return rows


def cells_of(row):
    return [c.strip() for c in row.strip().strip("|").split("|")]


def followed(text):
    """{line number: (how many of the owner cell and the wake cell are filled, row)} of the tables that have both columns."""
    blanked = FENCE.sub(lambda m: "\n" * m.group(0).count("\n"), text)
    rows, header, out = dict(table_rows(text)), None, {}
    for n, line in enumerate(blanked.splitlines(), 1):
        if not line.strip().startswith("|"):
            header = None
        elif header is None:
            names = cells_of(line)
            header = [next((i for i, c in enumerate(names) if rx.fullmatch(c)), None) for rx in (OWNER_COLUMN, WAKE_COLUMN)]
        elif n in rows and None not in header:
            cells = cells_of(line)
            out[n] = (sum(bool(i < len(cells) and re.search(r"\w", cells[i])) for i in header), line.strip())
    return out


def nobody(text):
    """[(line number, row)] of the rows with nothing in both cells, no place and no done mark."""
    return [(n, row) for n, (filled, row) in followed(text).items() if not filled and re.search(r"\w", row) and not WHERE.search(row) and not DONE_MARK.search(row)]


def problems(text, label):
    """The `✗` lines for one plan file's text."""
    found, held = [], {n for n, (filled, _) in followed(text).items() if filled == 2}  # somebody has it and there is a day to look again
    for n, row in table_rows(text):
        said = QUOTED.sub(" ", row)
        stop = STOP.search(said)
        if not stop:
            continue
        short = row if len(row) <= 160 else row[:157] + "..."
        if WAIT_OWNER.search(said) and not OWNER_ONLY.search(row) and not SELF_CHECK.search(row):
            found.append(f"✗ PLAN_WAIT_OWNER_NO_REASON {label}:{n}: 等 PO is for the user's identity, an account, a key, "
                         f"a payment or a taste call; say which, or write `自驗: <how the agent checks it>`: {short}")
            continue
        if n in held:
            said = said.replace("沒人追", " ")  # the two cells say otherwise; not knowing how it stands still needs a place
        other = STOP.search(WAIT_OWNER.sub(" ", said))  # a 等 PO with its reason goes to the user; other words still need a place
        if other and not WHERE.search(STOP.sub(" ", row)) and not SELF_CHECK.search(row):
            found.append(f"✗ PLAN_ORPHAN_ROW {label}:{n}: says {other.group(0)} with nowhere to go; write on the same "
                         f"row its work order (WO-...), decision (DD-... / PO-...) or evidence file / address: {short}")
    said = {m[1] for line in found for m in [re.search(r":(\d+): ", line)] if m}
    found += [f"✗ PLAN_ROW_NOBODY {label}:{n}: 負責和叫醒兩格都空著，也沒有寫工單、決定或證據檔：寫誰做、什麼時候再看；做完的打 ✅：{row[:160]}"
              for n, row in nobody(text) if str(n) not in said]
    return found


def read_by_director(name, found, offer=True):
    """(what is still wrong, notes): the rows the Director has read and gave a reason for are done with (KI-485)."""
    if not any(re.search(ROW_CODES, line) for line in found):
        return found, []
    try:
        import importlib.util  # noqa: PLC0415
        spec = importlib.util.spec_from_file_location("dw_runtime", pathlib.Path(__file__).with_name("_runtime.py"))
        runtime = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(runtime)
        return runtime.director_read("plan_words", pathlib.Path(name).resolve().parent, found, ROW_CODES, offer=offer)
    except Exception:  # noqa: BLE001 - nothing can be looked up: nothing is let go
        return found, []


ROW_CODES = r"PLAN_(?:ORPHAN_ROW|WAIT_OWNER_NO_REASON|ROW_NOBODY) "


def check_files(paths, read=True):
    """{path: [✗ lines]} for the plan files; with two or more, the ones after the first name the first as master. read: without the rows the
    Director has read."""
    result = {}
    master = pathlib.Path(paths[0]).name if paths else None
    for i, name in enumerate(paths):
        path = pathlib.Path(name)
        try:
            text = path.read_text(encoding="utf-8-sig", errors="replace")
        except OSError as error:
            result[str(name)] = [f"✗ PLAN_UNREADABLE {name}: {type(error).__name__}"]
            continue
        found = problems(text, path.name)
        found = read_by_director(path, found, offer=False)[0] if read else found
        if i and not any(master in (m.group(1) or m.group(2) or "") for m in MASTER.finditer(text)):
            found.append(f"✗ PLAN_NOT_ONE {path.name}: {master} is the master plan; write a line `以 {master} 為準` "
                         "here (one plan table decides; WO-410-05)")
        result[str(name)] = found
    return result


def configured(config):
    """The plan table path(s) a director_work.json names in `plan_table` (relative to its folder), or []."""
    data = json.loads(pathlib.Path(config).read_text(encoding="utf-8-sig"))
    value = data.get("plan_table") if isinstance(data, dict) else None
    names = [value] if isinstance(value, str) else [v for v in value or [] if isinstance(v, str)]
    base = pathlib.Path(config).resolve().parent
    return [str(p if p.is_absolute() else base / p) for p in map(pathlib.Path, names)]


def main(argv=None):
    if hasattr(sys.stdout, "reconfigure"):
        sys.stdout.reconfigure(encoding="utf-8")
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("plans", nargs="*", metavar="PLAN.md", help="plan / status tables; the first is the master")
    ap.add_argument("--config", help="director_work.json: check the tables its `plan_table` names")
    a = ap.parse_args(argv)
    paths = list(a.plans)
    if a.config:
        try:
            paths += configured(a.config)
        except (OSError, ValueError) as error:
            print(f"FAIL {a.config}\n  ✗ config unreadable: {type(error).__name__}")
            return 1
        if not paths:
            print(f"NOT_CONFIGURED {a.config}: no `plan_table`; nothing checked")
            return 0
    if not paths:
        ap.error("name a plan file or --config")
    failed = False
    for name, found in check_files(paths, read=False).items():
        try:  # 5.0.0 C3W (R-1, KI-208 widened): a verdict says how much it read; 0 rows read is not a pass
            rows = len(table_rows(pathlib.Path(name).read_text(encoding="utf-8-sig", errors="replace")))
        except OSError:
            rows = 0
        found, told = read_by_director(name, found)
        empty = not found and not rows
        failed = failed or bool(found) or empty
        print(f"EMPTY {name} rows=0: no table row to check (not a pass)" if empty
              else f"{'FAIL' if found else 'OK'} {name} rows={rows}")
        for line in found:
            print(f"  {line}")
        for line in told:
            print(f"  ~ {line}")
        if rows:
            bare = [str(n) for n, row in table_rows(pathlib.Path(name).read_text(encoding="utf-8-sig", errors="replace")) if not WHERE.search(row)]
            if bare:  # KI-404: a fact, whatever words the row uses for 沒人做
                print(f"  ~ PLAN_ROW_NO_PLACE {len(bare)} 列沒有寫工單、決定或證據檔（第 {'、'.join(bare[:10])} 行{'…' if len(bare) > 10 else ''}）：沒做完的，確認有人在做")
    return 1 if failed else 0


if __name__ == "__main__":
    sys.exit(main())

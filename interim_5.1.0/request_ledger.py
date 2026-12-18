"""5.1.0 interim check (KI-347, KI-348): a request that was made, accepted and still not in what the user really gets.

Copy it to DIRECTOR/tools/local_checks/request_ledger.py (no install ever touches that folder). It only reminds (WARN);
it never blocks. It runs at the end of a turn (stop_gate) and before a dispatch (dispatch_check).

It reads DIRECTOR/REQUESTS.md, one table row per request of the user:
  | 編號 | 要求 | 在成品裡怎麼看到 | 狀態 | 證據 | 負責人 | 期限 |
  狀態 is 未生效, 已生效 or 不做. 證據: what was seen in the delivered version (已生效), or the reason (不做).
What it says:
  REQUESTS_NONE        no ledger, or a ledger without one readable row: nothing was checked, which is not a pass
  REQUEST_INCOMPLETE   a row without its 7 cells, or 未生效 without a way to see it, an owner or a date YYYY-MM-DD
  REQUEST_OVERDUE      未生效 and the date is past
  REQUEST_NO_EVIDENCE  已生效 or 不做 with an empty 證據
It cannot see a request nobody wrote down, nor whether the evidence is true: both stay the director's work.
"""
import datetime
import pathlib
import re

STATES = ("未生效", "已生效", "不做")
SHOWN = 5  # ids named per line; the rest is a number
EMPTY = re.compile(r"[\s\-—–?？]*|TODO|TBD|待補|無", re.I)


def blank(cell):
    return bool(EMPTY.fullmatch(cell))


def rows(text):
    """The cells of each table row below the header; `\\|` is a bar inside a cell."""
    out = []
    for line in text.splitlines():
        line = line.strip()
        if not line.startswith("|"):
            continue
        cells = [c.strip().replace("\\|", "|") for c in re.split(r"(?<!\\)\|", line.strip("|"))]
        if cells[0] == "編號" or all(re.fullmatch(r":?-+:?", c) for c in cells):
            continue
        out.append(cells)
    return out


def problems(text, today):
    """{code: [ids]} of one ledger."""
    found = {}
    for cells in rows(text):
        name = cells[0] or "（沒有編號）"
        if len(cells) != 7 or cells[3] not in STATES or blank(cells[1]):
            found.setdefault("REQUEST_INCOMPLETE", []).append(name)
            continue
        _, _, seen, state, proof, owner, due = cells
        if state != "未生效":
            if blank(proof):
                found.setdefault("REQUEST_NO_EVIDENCE", []).append(name)
            continue
        try:
            date = datetime.datetime.strptime(due, "%Y-%m-%d").date()
        except ValueError:
            date = None
        if date is None or blank(seen) or blank(owner):
            found.setdefault("REQUEST_INCOMPLETE", []).append(name)
        elif date < today:
            found.setdefault("REQUEST_OVERDUE", []).append(name)
    return found


SAYS = {
    "REQUEST_INCOMPLETE": "這幾列缺欄位：要有 7 欄，狀態只能寫 未生效／已生效／不做；未生效要寫在成品裡怎麼看到、負責人和期限",
    "REQUEST_OVERDUE": "這幾個要求過期了還沒生效：今天處理，或告訴使用者原因並改期限",
    "REQUEST_NO_EVIDENCE": "這幾列沒有證據：已生效要寫在哪一版看到什麼，不做要寫原因",
}


def check(gate, context):
    director = pathlib.Path(context["config"]).resolve().parent if context.get("config") else \
        pathlib.Path(context["repo"]) / "DIRECTOR"
    ledger = director / "REQUESTS.md"
    text = ledger.read_text(encoding="utf-8-sig") if ledger.is_file() else ""
    if not rows(text):
        return [("WARN", "REQUESTS_NONE DIRECTOR/REQUESTS.md 沒有任何一列，等於還沒檢查：把使用者提過的要求記進去")]
    out = []
    for code, names in problems(text, datetime.date.today()).items():
        more = f" 等 {len(names)} 列" if len(names) > SHOWN else ""
        out.append(("WARN", f"{code} {'、'.join(names[:SHOWN])}{more}：{SAYS[code]}"))
    return out

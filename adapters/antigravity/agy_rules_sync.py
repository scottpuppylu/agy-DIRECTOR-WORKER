#!/usr/bin/env python3
"""Generate `.agent/rules/director-work.md` from the single-source base `templates/AGENTS.md` (5.1.0+agy.12, N10).

`agydw` keeps shared governance rules in the base `templates/AGENTS.md` without using Node/npm `ruler`:
- Antigravity requires YAML frontmatter (`trigger: always_on`) at the top of `.agent/rules/*.md` or silently ignores it.
- Antigravity natively loads `<REPO>/AGENTS.md` cumulatively alongside `.agent/rules/*.md` (`rules.md` docs), so
  duplicating `AGENTS.md` via `ruler` would double-load rules unless split.
- `agy_rules_sync.py` runs deterministically with stdlib-only `python -B -I -X utf8` and preserves the 24 KB must-read
  budget (`memory_size_check.py --chain --rules-file`).

Usage:
  python -B -I -X utf8 adapters/antigravity/agy_rules_sync.py [--check]
  python -B -I -X utf8 adapters/antigravity/agy_rules_sync.py --write
"""
import argparse
import hashlib
import os
import pathlib
import re
import sys

HERE = pathlib.Path(__file__).resolve().parent
BASE_TEMPLATE = HERE.parent.parent / "templates" / "AGENTS.md"
OUT_RULE = HERE / "rules" / "director-work.md"

FRONTMATTER = (
    "---\n"
    "trigger: always_on\n"
    'description: "DIRECTOR-WORK (agydw) shared + Antigravity workspace rules"\n'
    "---"
)
GENERATED_NOTE = (
    "<!-- 由 adapters/antigravity/agy_rules_sync.py 從基板 templates/AGENTS.md 產生，不要手改"
    "（基板改了就重跑 --write）。把 <...> 換掉後刪除本行。 -->"
)
SHARED_NOTE = (
    "<!-- 由 adapters/antigravity/agy_rules_sync.py 從基板 templates/AGENTS.md 產生，貼在專案根目錄 AGENTS.md 最上方"
    "（原內容一字不刪）。把 <...> 換掉後刪除本行。 -->"
)
CHANGES = (
    # 5.0.0 C2W: the base KI-066 slimming (06f874b) moved the URL into brackets after `<RULES>`
    ("（https://github.com/scottpuppylu/DIRECTOR-WORK）",
     "（https://github.com/scottpuppylu/agy-DIRECTOR-WORKER）"),
)
AGY_BLOCK = (
    "- **Antigravity 專屬**：總監資料夾在專案內 `DIRECTOR/`（已排除不進 git）；初衷卡過 "
    "`DIRECTOR/tools/spec_gate.py` 前不寫產品碼、不建分支、不派動手子代理；使用者在對話確認卡對，"
    "總監抄原話改 LOCKED，hook 從對話紀錄自動核准，不叫使用者開終端機或手動操作；待決優先用 "
    "`ask_question` 同步記進 `DIRECTOR/PO_PENDING.md`；Python 工具加 `-B -I -X utf8`；細節見 "
    "`<RULES>/adapters/antigravity/README.md`。"
)
AGY_BLOCK_MAX = 500
DW_SHARED_HEADING = "## 總監制（Director mode）"
DW_SPLIT_HEADING = "## 總監制（Director mode）：Antigravity"


class Invalid(Exception):
    pass


def read_text(path):
    try:
        return pathlib.Path(path).read_bytes().decode("utf-8-sig").replace("\r\n", "\n")
    except (OSError, UnicodeDecodeError) as error:
        raise Invalid(f"cannot read {path}: {error}") from None


def _write_text_atomic(path, text):
    p = pathlib.Path(path)
    p.parent.mkdir(parents=True, exist_ok=True)
    tmp = p.parent / f".dw-{p.name}.{os.getpid()}.tmp"
    with open(tmp, "w", encoding="utf-8", newline="\n") as fh:
        fh.write(text)
    os.replace(tmp, p)


def _extract_shared_body(base_text):
    lines = base_text.split("\n")
    if not lines or not lines[0].startswith("<!--"):
        raise Invalid("the base template does not start with its <!-- paste note --> line")
    body = "\n".join(lines[1:]).strip("\n")
    for old, new in CHANGES:
        cnt = body.count(old)
        if cnt != 1:
            raise Invalid(f"base text {old!r} is in templates/AGENTS.md {cnt} times, not once")
        body = body.replace(old, new)
    if len(AGY_BLOCK.encode("utf-8")) > AGY_BLOCK_MAX:
        raise Invalid(f"AGY_BLOCK is {len(AGY_BLOCK.encode('utf-8'))} bytes, over {AGY_BLOCK_MAX}")
    return body


def render_combined(base_text):
    """Render combined `.agent/rules/director-work.md` template from base `templates/AGENTS.md`."""
    body = _extract_shared_body(base_text)
    return f"{FRONTMATTER}\n{GENERATED_NOTE}\n{body}\n{AGY_BLOCK}\n"


def render_shared_agents_section(base_text):
    """Render plain-Markdown shared section for `<REPO>/AGENTS.md` (no YAML frontmatter per Antigravity docs)."""
    body = _extract_shared_body(base_text)
    return f"{SHARED_NOTE}\n{body}\n"


def render_split_rules(agents_rel="../../AGENTS.md"):
    """Render slim `.agent/rules/director-work.md` importing `<REPO>/AGENTS.md` (N10 multi-platform mode)."""
    return (
        f"{FRONTMATTER}\n"
        f"{DW_SPLIT_HEADING}\n\n"
        f"@{agents_rel}\n\n"
        f"{AGY_BLOCK}\n"
    )


def has_always_on_frontmatter(text):
    """Verify `.agent/rules/*.md` has closed YAML frontmatter declaring `trigger: always_on`."""
    norm = (text or "").lstrip("\ufeff").replace("\r\n", "\n")
    lines = norm.split("\n")
    if not lines or lines[0].strip() != "---":
        return False
    found_trigger = False
    for line in lines[1:]:
        stripped = line.strip()
        if stripped == "---":
            return found_trigger
        if re.match(r"^trigger\s*:\s*always_on\s*(?:#.*)?$", stripped):
            found_trigger = True
    return False


def fill_rule_placeholders(text, rules_root, repo, director_dir=None, lang_user=None, lang_label=None):
    """Substitute `<RULES>`, `<REPO>`, `<DIRECTOR>`, and language placeholders."""
    out = (text or "").replace("<RULES>", pathlib.Path(rules_root).as_posix())
    out = out.replace("<REPO>", pathlib.Path(repo).as_posix())
    if director_dir is not None:
        out = out.replace("<DIRECTOR>", pathlib.Path(director_dir).as_posix())
    if lang_label:
        out = out.replace("<language.label>", str(lang_label))
    if lang_user:
        out = out.replace("<language.user>", str(lang_user))
    return out


def main(argv=None):
    if hasattr(sys.stdout, "reconfigure"):
        sys.stdout.reconfigure(encoding="utf-8", errors="replace")
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--base", default=str(BASE_TEMPLATE), help="base template (default: templates/AGENTS.md)")
    ap.add_argument("--out", default=str(OUT_RULE), help="output rule file (default: adapters/antigravity/rules/director-work.md)")
    mode = ap.add_mutually_exclusive_group()
    mode.add_argument("--check", action="store_true", help="compare only (default)")
    mode.add_argument("--write", action="store_true", help="write the generated rule file atomically")
    try:
        a = ap.parse_args(argv)
    except SystemExit as stop:
        return 0 if stop.code in (0, None) else 2

    try:
        base_text = read_text(a.base)
        rendered = render_combined(base_text)
    except Invalid as error:
        print(f"INVALID {error}")
        print("AGY_RULES_SYNC: INVALID")
        return 2

    sizes = (
        f"bytes={len(rendered.encode('utf-8'))} agy_bytes={len(AGY_BLOCK.encode('utf-8'))} "
        f"base_sha256={hashlib.sha256(base_text.encode('utf-8')).hexdigest()[:12]}"
    )
    out_path = pathlib.Path(a.out)
    if a.write:
        try:
            _write_text_atomic(out_path, rendered)
        except OSError as error:
            print(f"INVALID cannot write {out_path}: {error}")
            print("AGY_RULES_SYNC: INVALID")
            return 2
        print(f"AGY_RULES_SYNC: WRITTEN {sizes}")
        return 0

    try:
        current = read_text(out_path) if out_path.is_file() else None
    except Invalid as error:
        print(f"INVALID {error}")
        print("AGY_RULES_SYNC: INVALID")
        return 2

    if current != rendered:
        print(f"DIFF {out_path.name} is out of sync with {pathlib.Path(a.base).name}: run agy_rules_sync.py --write")
        print(f"AGY_RULES_SYNC: DIFF {sizes}")
        return 1
    print(f"AGY_RULES_SYNC: OK {sizes}")
    return 0


if __name__ == "__main__":
    sys.exit(main())

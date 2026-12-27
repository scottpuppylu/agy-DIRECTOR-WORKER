#!/usr/bin/env python3
"""Check that a DW series README has every section it must have (3.0.0, PO 11-28: "most READMEs are incomplete, with
no word on the base or the other versions"; SPEC_VARIANTS_300 section 1-9).

  python -I -X utf8 tools/readme_check.py [--repo DIR]                  # README.md of the working tree
  python -I -X utf8 tools/readme_check.py --repo DIR --rev HEAD         # README.md of one commit (release.py uses this)
  python -I -X utf8 tools/readme_check.py --kind base|variant ...       # default: variant when BASE_VERSION exists

What it checks (a `## ` heading inside a ``` block does not count):
  both kinds  a `# ` title and some text before the first `## ` (what this is, for which platform, how to start);
              `## 所屬系列` whose table has a row for each repo of the series (SERIES below), each row with a
              https://github.com/ address and a version such as `4.0.0+cld.1` (4.0.0 B8a; the old `3.0.0-cld.1`
              is read too); the sections 跨變體借用 / 換手提示詞 / 版號規則 / CHANGELOG / 致謝（Credits）.
              跨變體借用 is its table (做法 | 原本出自哪版 | 現在用哪版 | 怎麼處理) or 無
  variant     also the base version from BASE_VERSION and a frozen base commit (7-40 hex, in backticks) in 所屬系列,
              and the sections 新增 / 沿用上游 / 拿掉（NOT_PORTED） / 安裝.
  6.1.0 (KI-527): from version 6.1.0 on (VERSION of the base, BASE_VERSION of a variant), or when START.md is there, the README is
  for people, in two languages, and START.md is what an AI reads. The words of a heading are free; what is checked is the form:
              README.md and README.en.md have the places PLACES (`<a id="...">`), each with something under it, in the same order, and as
              many headings, pictures and code blocks as each other; the first code block is the start prompt: it names one repo of the
              series and START.md; the place `versions` has a row for each repo with its address and its release (a link to releases/latest or a version);
              every picture and link in the repo is there and a picture has alternative text; pictures keep to PICTURE_KB / PAGE_KB (what one reader loads);
              the start prompt stands before every picture and every folded part; before the place `pro` neither the text nor the words in
              the pictures use a word of the trade (TRADE; the start prompt may) (KI-537);
              templates/readme/claims.json: every sentence it lists (or what `claims` of README_REPO.json puts there: a platform that keeps the
              promise in another way names its own tests) is on the page and its tests are registered, and every benefit and every
              part for professionals has a line there (KI-537);
              START.md begins with the section of templates/readme/choose.md, word for word (so it is the same in the five repos);
              the pages and pictures are what readme_build.py makes from templates/readme/;
              the sections for people who maintain a repo (HOME: 跨變體借用, 版號規則, for a variant also the base version and commit, 新增,
              沿用上游, 拿掉) are in docs/15_upgrading.md (base) or VARIANT_SYNC.md (variant).
A section with nothing to say says 無; a section that is missing, or a heading with nothing under it, fails.
The heading names are matched from the start, so `## 新增（只有這個變體有）` is the 新增 section.

Prints `MISSING <section>`, `EMPTY <section>` or `BAD <section>: <why>` per problem, then
`README_CHECK: PASS|FAIL|INVALID kind=<kind> ...`. Exit 0 pass, 1 a problem, 2 cannot run (no README.md, not a git
checkout with --rev, an unknown --rev). A caller that gets no exit code, or no PASS line, counts it as FAIL.
"""
import argparse
import importlib.util
import io
import json
import pathlib
import re
import subprocess
import sys
import tarfile

SERIES = ("DIRECTOR-WORK", "cld-DIRECTOR-WORKER", "dsh-DIRECTOR-WORKER", "cdx-DIRECTOR-WORKER", "agy-DIRECTOR-WORKER")
ADAPTERS = ("claude", "codex", "deepseek", "antigravity")  # adapters/<name>/REGRESSIONS.json: the tests a platform adds
SERIES_SECTION = "所屬系列"
SHARED_SECTIONS = ("跨變體借用", "換手提示詞", "版號規則", "CHANGELOG", "致謝")  # base and variant (audit 300 section 4)
VARIANT_SECTIONS = ("新增", "沿用上游", "拿掉", "跨變體借用", "安裝", "換手提示詞", "版號規則", "CHANGELOG", "致謝")
BORROW_HEADER = "| 做法 | 原本出自哪版 | 現在用哪版 | 怎麼處理 |"
VERSION_SHAPE = re.compile(r"`\d+\.\d+\.\d+(?:[+-][a-z]+\.\d+)?`")  # 4.0.0 B8a: +<label>.<n>, old -<label>.<n>
SHA_SHAPE = re.compile(r"`[0-9a-f]{7,40}`")
# 6.1.0 (KI-527)
PLACES = ("start", "work", "benefits", "compare", "who", "versions", "steps", "faq", "pro", "handover", "credits")  # KI-537: people first, professionals after `pro`
HOME = {"base": ("docs/15_upgrading.md", ("跨變體借用", "版號規則")),
        "variant": ("VARIANT_SYNC.md", (SERIES_SECTION, "新增", "沿用上游", "拿掉", "跨變體借用", "版號規則"))}
PICTURE_KB, PAGE_KB, PROMPT_LINES = 40, 200, 12  # PAGE_KB: what one reader loads (one of the four files of each picture)
# KI-537: words of the trade that do not stand before `pro`, for people who never wrote code. It looks at which words are used, never at what a
# sentence means. The start prompt, code and addresses are left out
TRADE = re.compile(r"(?<![A-Za-z])(?:hooks?|repos?|repository|repositories|commits?|committed|git|tokens?|CI|push(?:e[sd])?|branch(?:es)?|worktrees?|"
                   r"subagents?|sessions?|API|JSON|CLI|SHA)(?![A-Za-z])|掛鉤|版本庫|推送|分支|提交|基板|終端機|子代理|對話階段")
PLACE = re.compile(r'<a id="([\w-]+)"></a>')
BLOCK = re.compile(r"(?ms)^```[^\n]*\n(.*?)^```")
LINK = re.compile(r'(?:\]\(|\b(?:src|srcset|href)=")([^)"\s]+)')


class Invalid(Exception):
    pass


def read(repo, rev, name):
    """Text of one file, or None when it does not exist (working tree, or `git show <rev>:<name>`)."""
    if rev is None:
        path = pathlib.Path(repo) / name
        if not path.is_file():
            return None
        try:
            return path.read_bytes().decode("utf-8-sig").replace("\r\n", "\n")
        except (OSError, UnicodeDecodeError) as error:
            raise Invalid(f"cannot read {name}: {error}")
    def said(proc):  # 4.0.0 B9e: the exit code and the end of git's own stderr
        text = proc.stderr.decode("utf-8", "replace") if isinstance(proc.stderr, bytes) else (proc.stderr or "")
        return f"exit {proc.returncode}: {' '.join(text.split())[-300:] or 'no output'}"

    try:
        proc = subprocess.run(["git", "-C", str(repo), "rev-parse", "--verify", "--quiet", f"{rev}^{{commit}}"],
                              capture_output=True, text=True)
        if proc.returncode != 0:
            raise Invalid(f"{rev} is not a commit of {repo} (git rev-parse {said(proc)})")
        # 4.0.0 B9e: ls-tree tells "not in the commit" (empty) from "git failed" (an error, never None: a failed
        # read of BASE_VERSION made a variant README be checked as the base)
        listed = subprocess.run(["git", "-C", str(repo), "ls-tree", "-z", rev, "--", name], capture_output=True)
        if listed.returncode != 0:
            raise Invalid(f"git ls-tree {rev} -- {name} failed ({said(listed)})")
        if not listed.stdout.strip(b"\0"):
            return None
        proc = subprocess.run(["git", "-C", str(repo), "show", f"{rev}:{name}"], capture_output=True)
    except OSError as error:
        raise Invalid(f"git cannot run: {error}")
    if proc.returncode != 0:
        raise Invalid(f"git show {rev}:{name} failed ({said(proc)})")
    try:
        return proc.stdout.decode("utf-8-sig").replace("\r\n", "\n")
    except UnicodeDecodeError as error:
        raise Invalid(f"{name} at {rev} is not UTF-8: {error}")


def sections(text):
    """(intro, {heading: body}) - headings are the `## ` lines outside ``` blocks."""
    intro, found, current, fence = [], {}, None, False
    for line in text.split("\n"):
        if line.lstrip().startswith("```"):
            fence = not fence
        if not fence and line.startswith("## "):
            current = line[3:].strip()
            found.setdefault(current, [])
            continue
        (intro if current is None else found[current]).append(line)
    return "\n".join(intro), {k: "\n".join(v) for k, v in found.items()}


def find(found, name):
    return next((k for k in found if k.startswith(name)), None)


def problems_of(text, kind, base_version):
    problems = []
    intro, found = sections(text)
    lines = [l for l in intro.split("\n") if l.strip()]
    if not lines or not lines[0].startswith("# "):
        problems.append("MISSING title: the first line is a `# ` title")
    elif len(lines) < 2:
        problems.append("EMPTY intro: say what this is, for which platform, and how to start, before the first `## `")
    wanted = (SERIES_SECTION,) + (VARIANT_SECTIONS if kind == "variant" else SHARED_SECTIONS)
    for name in wanted:
        heading = find(found, name)
        if heading is None:
            problems.append(f"MISSING {name}")
        elif not found[heading].strip():
            problems.append(f"EMPTY {name}: write 無 when there is nothing to say")
    heading = find(found, SERIES_SECTION)
    if heading is not None and found[heading].strip():
        body = found[heading]
        rows = [l for l in body.split("\n") if l.lstrip().startswith("|")]
        for repo in SERIES:
            row = next((r for r in rows if re.search(r"(?<![A-Za-z0-9-])" + re.escape(repo) + r"(?![A-Za-z0-9-])", r)),
                       None)
            if row is None:
                problems.append(f"BAD {SERIES_SECTION}: no table row for {repo}")
            elif "https://github.com/" not in row or not VERSION_SHAPE.search(row):
                problems.append(f"BAD {SERIES_SECTION}: the {repo} row needs its https://github.com/ address and a "
                                f"version in backticks")
        if kind == "variant":
            if base_version and f"`{base_version}`" not in body:
                problems.append(f"BAD {SERIES_SECTION}: the base version `{base_version}` (BASE_VERSION) is not named")
            if not SHA_SHAPE.search(body):
                problems.append(f"BAD {SERIES_SECTION}: no frozen base commit (7-40 hex in backticks)")
    heading = find(found, "跨變體借用")
    if heading is not None and found[heading].strip():
        body = found[heading].strip()
        if BORROW_HEADER not in body and not body.startswith("無"):
            problems.append(f"BAD 跨變體借用: the table `{BORROW_HEADER}` or 無")
    return problems


def names_repo(repo):
    return r"github\.com/[\w.-]+/" + re.escape(repo) + r"(?![\w-])"


def page_problems(name, text, get):
    """6.1.0 (KI-527): what is wrong with one page, looked at alone."""
    problems, bare = [], BLOCK.sub("", text)
    parts = PLACE.split(text)
    under = {parts[i]: parts[i + 1] for i in range(1, len(parts), 2)}
    for place in PLACES:
        if place not in under:
            problems.append(f'MISSING {name}: the place <a id="{place}"></a>')
        elif not re.sub(r"(?m)^#+ .*$", "", under[place]).strip():
            problems.append(f"EMPTY {name}: nothing under {place}")
    blocks = BLOCK.findall(text)
    prompt = blocks[0] if blocks else ""
    if sum(bool(re.search(names_repo(repo), prompt)) for repo in SERIES) != 1 or "START.md" not in prompt:
        problems.append(f"BAD {name}: the first code block is not the start prompt (it names one repo of the series and START.md)")
    elif len(prompt.splitlines()) > PROMPT_LINES:
        problems.append(f"BAD {name}: the start prompt has {len(prompt.splitlines())} lines, more than {PROMPT_LINES}")
    if "versions" in under:
        rows = [line for line in under["versions"].split("\n") if line.lstrip().startswith("|")]
        for repo in SERIES:
            row = next((r for r in rows if re.search(names_repo(repo) + r"\)?", r)), "")
            if not row or not (VERSION_SHAPE.search(row) or re.search(names_repo(repo) + r"/releases/latest\b", row)):
                problems.append(f"BAD {name}: under versions, {repo} has no row with its address and its release")
    if "](START.md)" not in bare:
        problems.append(f"BAD {name}: no link to START.md (an older start prompt sends the AI here)")
    at = [m.start() for m in (re.search(r"(?m)^```", text), re.search(r"<img\b|<picture\b|!\[", text), re.search(r"<details\b", text)) if m]
    if at and at[0] != min(at):  # KI-537: found without scrolling past a picture and without opening anything
        problems.append(f"BAD {name}: the start prompt is not before every picture and every folded part")
    size = {}
    for target in sorted({t for t in LINK.findall(bare) if not re.match(r"[a-z]+:|//", t)}):
        path, _, spot = target.partition("#")
        if not path:
            if spot not in under:
                problems.append(f"BAD {name}: a link to #{spot}, and no such place")
            continue
        there = get(path)
        if there is None:
            problems.append(f"BAD {name}: {path} is not there")
        elif path.endswith(".svg"):
            kind = "-".join(path[:-4].rsplit("-", 2)[-2:])
            size[kind] = size.get(kind, 0) + len(there.encode("utf-8"))
            if len(there.encode("utf-8")) > PICTURE_KB * 1024:
                problems.append(f"BAD {path}: over {PICTURE_KB} KB")
    if size and max(size.values()) > PAGE_KB * 1024:
        problems.append(f"BAD {name}: its pictures are {max(size.values()) // 1024} KB together, over {PAGE_KB}")
    if "pro" in under:
        front = text[:text.index('<a id="pro"></a>')]
        drawn = {t: get(t) or "" for t in LINK.findall(BLOCK.sub("", front)) if t.endswith("-wide-light.svg")}
        shown = {name: re.sub(r"`[^`\n]*`|\]\([^)]*\)|<(?!img)[^>]*>|\b(?:src|srcset|href)=\"[^\"]*\"|\{\{\w+\}\}", " ", BLOCK.sub("", front))}
        shown.update((path, " ".join(re.findall(r">([^<>]+)<", re.sub(r"(?s)<style>.*?</style>", "", svg)))) for path, svg in drawn.items())
        for where, words in shown.items():
            found = sorted({m.group(0) for m in TRADE.finditer(words)})
            if found:
                problems.append(f"BAD {where}: before the part for professionals it says {', '.join(found)}: say it in everyday words")
    if re.search(r"!\[\s*\]\(", bare) or any(not re.search(r'\balt="[^"]*[^"\s]', tag) for tag in re.findall(r"<img\b[^>]*>", bare)):
        problems.append(f"BAD {name}: a picture without alternative text")
    return problems


def claim_problems(get):
    """KI-537: templates/readme/claims.json says for each part of the Chinese page which registered test holds what it promises."""
    claims, tests, text = get("templates/readme/claims.json"), get("tools/REGRESSIONS.json"), get("README.md") or ""
    if claims is None or tests is None:
        return ["MISSING templates/readme/claims.json or tools/REGRESSIONS.json: nothing says which test holds a promise of the page"]
    claims, known, problems = json.loads(claims), {t["name"] for t in json.loads(tests)["tests"]}, []
    text = re.sub(r"\]\([^)]*\)|[\[`*]", "", text)
    own = json.loads(get("README_REPO.json") or "{}").get("claims", {})
    problems += [f"BAD README_REPO.json claims: claims.json has no {says!r}" for says in own if says not in {one["says"] for one in claims["claims"]}]
    for adapter in ADAPTERS if own else ():
        known |= {t["name"] for t in json.loads(get(f"adapters/{adapter}/REGRESSIONS.json") or '{"tests": []}')["tests"]}
    for one in claims["claims"]:
        if one["says"] in own:
            one = {"says": own[one["says"]][0], "tests": own[one["says"]][1:]}
        if one["says"] not in text:
            problems.append(f"BAD claims.json: the page does not say {one['says']!r} any more")
        problems += [f"BAD claims.json: {test} is not a registered test ({one['says'][:20]})" for test in one["tests"] if test not in known]
        if not one["tests"]:
            problems.append(f"BAD claims.json: no test for {one['says']!r}")
    covered = {one["part"] for one in claims["claims"]} | set(claims["no_promise"])
    parts = [f"benefit {n}" for n in re.findall(r"(?m)^### (\d+)\. ", text.split('<a id="compare">')[0])] + re.findall(r'<a id="(p\d+)">', text)
    problems += [f"BAD claims.json: {part} has no line: name the test of what it promises, or say under no_promise why there is none" for part in parts if part not in covered]
    return problems


def two_page_problems(get, kind, base_version, made=None):
    """6.1.0 (KI-527): README.md, README.en.md and START.md together. made: what readme_build.py gives ({path: text}), or why not (text)."""
    pages = {name: get(name) for name in ("README.md", "README.en.md")}
    problems = [f"MISSING {name}" for name in (*pages, "START.md") if get(name) is None]
    for name, text in pages.items():
        if text is not None:
            problems += page_problems(name, text, get)
    if None not in pages.values():
        for what, count in (("places, in this order", PLACE.findall), ("## headings", lambda t: len(re.findall(r"(?m)^## ", BLOCK.sub("", t)))),
                            ("### headings", lambda t: len(re.findall(r"(?m)^### ", BLOCK.sub("", t)))),
                            ("pictures", lambda t: len(re.findall(r"<img\b|!\[", t))), ("code blocks", lambda t: len(BLOCK.findall(t)))):
            here, there = (count(text) for text in pages.values())
            if here != there:
                problems.append(f"BAD README.en.md: not the same {what} as README.md ({there} and {here})")
    problems += claim_problems(get)
    choose = get("templates/readme/choose.md")
    found = sections(get("START.md") or "")[1]
    first = next(iter(found), "")
    if choose is None or f"## {first}\n{found.get(first, '')}".strip() != choose.strip():
        problems.append("BAD START.md: its first section is not templates/readme/choose.md word for word")
    home, wanted = HOME[kind]
    found = sections(get(home) or "")[1]
    for name in wanted:
        heading = find(found, name)
        if heading is None or not found[heading].strip():
            problems.append(f"{'MISSING' if heading is None else 'EMPTY'} {home}: {name} (write 無 when there is nothing to say)")
    borrowed = found.get(find(found, "跨變體借用") or "", "").strip()
    if borrowed and BORROW_HEADER not in borrowed and not borrowed.startswith("無"):
        problems.append(f"BAD {home}: 跨變體借用 is the table `{BORROW_HEADER}` or 無")
    series = found.get(find(found, SERIES_SECTION) or "", "")
    if kind == "variant" and series.strip():
        if base_version and f"`{base_version}`" not in series:
            problems.append(f"BAD {home}: the base version `{base_version}` (BASE_VERSION) is not named")
        if not SHA_SHAPE.search(series):
            problems.append(f"BAD {home}: no frozen base commit (7-40 hex in backticks)")
    if made is not None:
        stale = [name for name, text in made.items() if get(name) != text] if isinstance(made, dict) else [made]
        problems += [f"BAD {name}: not what tools/readme_build.py makes (run it with --write)" for name in stale[:5]]
        problems += [f"BAD ... and {len(stale) - 5} more"] if len(stale) > 5 else []
    return problems


def made_by_template(repo, rev, get):
    """{path: text} of readme_build.py, or the reason it cannot say (text)."""
    folder = "templates/readme/figures"
    if rev is None:
        names = [p.name for p in (pathlib.Path(repo) / folder).glob("*.svg")]
    else:
        listed = subprocess.run(["git", "-C", str(repo), "ls-tree", "--name-only", rev, "--", folder + "/"], capture_output=True, text=True)
        names = [line.rsplit("/", 1)[-1] for line in listed.stdout.splitlines() if line.endswith(".svg")]
    spec = importlib.util.spec_from_file_location("dw_readme_build", pathlib.Path(__file__).resolve().parent / "readme_build.py")
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    try:
        return module.render(get, names)
    except (OSError, ValueError, KeyError, TypeError, AttributeError) as error:
        return f"templates/readme ({type(error).__name__}: {error})"


def at_once(repo, rev):
    """{path: text} of a commit, read by one git call instead of three for each of some hundred files; read() is asked for what is not in it."""
    packed = subprocess.run(["git", "-C", str(repo), "archive", "--format=tar", rev], capture_output=True)
    if packed.returncode != 0:
        return {}
    with tarfile.open(fileobj=io.BytesIO(packed.stdout)) as tar:
        return {m.name: tar.extractfile(m).read().decode("utf-8-sig", "replace").replace("\r\n", "\n")
                for m in tar if m.isfile() and m.name.endswith((".md", ".svg", ".json"))}


def new_form(version, start):
    numbers = re.match(r"(\d+)\.(\d+)", version or "")
    return start is not None or bool(numbers) and (int(numbers.group(1)), int(numbers.group(2))) >= (6, 1)


def check(repo, rev=None, kind=None):
    """(kind, problems); raises Invalid when there is nothing to check."""
    text = read(repo, rev, "README.md")
    if text is None:
        raise Invalid("no README.md" + (f" at {rev}" if rev else f" in {repo}"))
    base_version = read(repo, rev, "BASE_VERSION")
    kind = kind or ("variant" if base_version is not None else "base")
    if new_form(base_version if base_version is not None else read(repo, rev, "VERSION"), read(repo, rev, "START.md")):
        seen = {} if rev is None else at_once(repo, rev)

        def get(name):
            if name not in seen:
                seen[name] = read(repo, rev, name)
            return seen[name]
        return kind, two_page_problems(get, kind, (base_version or "").strip(), made_by_template(repo, rev, get))
    return kind, problems_of(text, kind, (base_version or "").strip())


def main(argv=None):
    sys.stdout.reconfigure(encoding="utf-8")
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--repo", default=".", help="the checkout (default: current folder)")
    ap.add_argument("--rev", help="check README.md of this commit instead of the working tree")
    ap.add_argument("--kind", choices=("base", "variant"), help="default: variant when BASE_VERSION exists")
    a = ap.parse_args(argv)
    try:
        kind, problems = check(a.repo, a.rev, a.kind)
    except Invalid as error:
        print(f"README_CHECK: INVALID {error}")
        return 2
    for problem in problems:
        print(problem)
    where = f"rev {a.rev}" if a.rev else "working tree"
    if problems:
        print(f"README_CHECK: FAIL kind={kind} problems={len(problems)} ({where})")
        return 1
    print(f"README_CHECK: PASS kind={kind} ({where})")
    return 0


if __name__ == "__main__":
    sys.exit(main())

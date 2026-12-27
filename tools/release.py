"""Release this repository in one pass (2.2.2, ported from the DeepSeek port's ds.3): fetch, compare with the remote
branch, check VERSION / CHANGELOG / tag order, run the selftest, scan what is about to go public, then push the
branch, tag it and create the GitHub Release.

  python -I -X utf8 tools/release.py [--repo DIR] [--merge] [--execute] [--config FILE] [--version X]

Default is a dry run: it fetches (a fetch only updates remote-tracking refs) and runs every check, then prints the
remote steps it would take. Nothing on the remote changes without --execute.
A release is made from a commit, never the working tree: VERSION and CHANGELOG.md are read from HEAD
(`git show HEAD:VERSION`), and a tracked file that is modified or staged stops every run, dry run too, with the next
step to take (2.2.2: a VERSION edited but not committed used to pass the dry run).

Steps, in order; each prints `STEP <name>: OK | FAIL | SKIP | PLAN ...`, and a FAIL stops with a `NEXT:` line:
  fetch      git fetch <remote> --tags (no --prune-tags: local tags are left alone)
  worktree   no tracked file is modified or staged (untracked files are not released and do not count)
  state      HEAD against <remote>/<branch>: UP_TO_DATE, AHEAD n, BEHIND n or DIVERGED ahead n / behind n.
             BEHIND (nothing new to release) stops. DIVERGED stops unless --merge: then the dry run predicts conflicts
             with `git merge-tree`, and --execute makes branch release/<version> from <remote>/<branch>, merges HEAD
             into it with --no-ff and stops on a conflict, listing the conflicted files (resolve, commit, run again
             from that branch)
  version    VERSION at HEAD equals the first `## ` heading of CHANGELOG.md at HEAD; tag v<version> is not on the
             remote yet, or already points at HEAD (a rerun); <version> sorts above every remote tag of the same shape
             (<major>.<minor>.<patch>[+<label>.<n>]) - 2.2.0-x.2 after 2.2.1-x.1 fails. 3.0.0 (series plan 6.9-3):
             the upstream version and the -<label>.<n> serial are compared as one pair. 3.0.0 B14 (SPEC 1-8): the
             serial continues the previous version of the same label and never goes back to 1: after v2.2.1-x.2 only
             -x.3 is accepted (2.2.2-x.3 or 2.2.1-x.3), 2.2.2-x.1 and 2.2.2-x.4 stop. The first tag of a label
             takes any serial; a rerun (tag already at HEAD) is not checked again. 4.0.0 B8a: the variant mark is
             PEP 440's +<label>.<n> (4.0.0+cld.2); the old -<label>.<n> is still read and released with a
             `~ WARN VERSION_MARK` line, ordered x.y.z-<label>.n < x.y.z < x.y.z+<label>.n, and one serial runs on
             across both marks (after v4.0.0-x.2 comes 4.0.0+x.3). Once a label has a + tag on the remote, its old
             mark stops (no going back). 5.0.0 (KI-157, AR-008): a new major version (its major above the one of
             the highest older `## ` heading or remote tag) changes what old work orders and settings can rely on, so
             its CHANGELOG section needs a `### 從 <old major>.x 升級` part (or `### Upgrading from <old major>.x`;
             text after the words is fine) with text under it; missing or empty stops. A minor, patch or label bump
             and a first release need no such part. 5.0.0 C2W (KI-195): a date in the heading of <version>
             (`## 5.0.0 — 2026-12-12`, `## 1.1.0（2026-11-14）`) must be the release day (today), so a section
             written ahead of the release cannot go out with the day it was written; a rerun (tag at HEAD) is not
             checked again. A heading without a date is not stopped here
  ledger     5.0.0 (KI-001, KI-006): when a known-issues ledger exists (--ledger, "ledger" in the config relative to
             the repo, else <director>/KNOWN_ISSUES.md), known_issues_check.py --require-clear must pass on it
             (commits looked up in the repo): every row done with evidence; an open, reset-to-open or deferred row
             stops (KI_NOT_CLEAR, a release carries no known problem forward). The 延後 part of the version's
             CHANGELOG section at HEAD must match the ledger (`known_issues_check.py --changelog-deferred` prints
             it). No ledger: SKIP; 6.0.0 (KI-423): a repo that ships tools/known_issues_check.py, or a ledger named by
             --ledger or the config, stops instead, and so does a KI the version's CHANGELOG section starts a line with
             that has no row. A check tool or a release tag the previous release had stops the same way when it is
             gone: SKIP is only for a repo that never had it. 5.0.0 C4B T1: --decisions FILE (repeatable, or "decisions" in the config: a path
             or a list, relative to the repo) is passed on: a 不做 / 延後 row whose decision is 有效 in a decision
             table of FILE (RULING_410_PLAN.md's 決定表) is decided and does not stop; a decision that is not there or
             not 有效, or no decision ID, still stops. A FILE that is missing or has no decision table stops.
             5.0.0 C4B T2 (KI-268): evidence is looked up in this repo (the base layer) and in each --ledger-repo
             LAYER=DIR (repeatable; else "ledger_repos" in the config: {"cld": DIR} or ["cld=DIR"], relative to the
             repo), so a variant row's commits, red/green and self-test names (adapters/<x>/selftest*.py) are found;
             --ledger-registry FILE (else "ledger_registry", relative to the repo) adds the test names a
             REGRESSIONS.json lists. A value without LAYER=, the base layer named again, a folder or registry that
             is not there stops
  readme     3.0.0 (PO 11-28): when HEAD tracks tools/readme_check.py (a DIRECTOR-WORK series repo), README.md of
             HEAD has every section of the series (readme_check.py --rev HEAD: 所屬系列 for the base, all of SPEC
             section 1-9 for a variant). Only exit 0 with the line `README_CHECK: PASS` passes: no exit code (it
             could not start, it timed out), another exit code or no PASS line stops. Other repos: SKIP
  size       5.0.0 C3L4 (KI-170): when HEAD tracks tools/memory_size_check.py, its size_limits() on the checkout:
             the must-read chain (START.md, BOOTSTRAP.md, its map's 每輪必讀 docs and the DW section of each
             platform rule file the checkout holds: CLAUDE.md, AGENTS.md, .agent/rules/*.md) is at most 24 KB, and each
             such rule file is at most 200 lines. Over, missing or unreadable stops. Other repos: SKIP. doctor.py
             gets the same function (the memory index, 3k tokens, too)
  rules      5.0.0 C3W hook #2 (KI-161 ③): when HEAD tracks tools/rule_change.py and the previous release (the next
             version heading of CHANGELOG.md, as for regress) has a tag v<previous> in the repo, `rule_change.py
             changelog --since v<previous> --version <version>` must exit 0: every DW rule file changed since then is
             named in the section, which holds the 對齊初衷 line. Exit 1 stops. No tool or no previous tag: SKIP
  manual     5.0.0 C3W hook #2 (KI-040): when HEAD tracks tools/manual_step_scan.py, it scans README.md, README.en.md, START.md, docs/,
             templates/, tools/README.md and tools/guard_rules.json of the checkout; any MANUAL_STEP hit (a technical
             step handed to the user) stops. Other repos: SKIP
  selftest   the selftest command exits 0 (default `python -I -X utf8 tools/selftest.py --jobs 6`). 6.0.1 (KI-508): that default, in a repo with
             tools/regress_all.py, is taken from the green round of this commit on GitHub, as in regress; none: it stops; --tests-here runs it here
  regress    5.0.0 C2W (KI-004): when HEAD tracks tools/regress_all.py, `regress_all.py --new --count 3 --since <the
             previous version>` must end `REGRESS: PASS`: every registered test added after the previous release
             passes 3 runs in a row, each a fresh process (FLAKY or FAIL stops). The previous version is the next
             version heading of CHANGELOG.md under <version> (none: 0.0.0, every test is new), so the tests of the
             version being released still count as new although VERSION already says it. Other repos: SKIP. 6.0.0 (KI-492): the same runs
             seen green on GitHub for this very commit (cloud_regress) count; when that cannot be seen, it says what would run on
             this computer and stops, dry run too; --tests-here runs them here (KI-502)
  scan       <remote>/<branch>..HEAD, everything that goes public: paths (DIRECTOR/, CLAUDE.local.md,
             .claude/settings.local.json, Claude session transcripts), added lines and commit messages (the rules and
             the allow file of tools/privacy_scan.py, 3.0.0 B9: drive paths, user folders /Users/<name> \\Users\\<name>
             /home/<name>, emails, token formats, code names, the owner's account name, private words; plus
             key = value secrets with a real-looking value) and commit author / committer emails. A noreply or
             *.invalid address is public by design only in commit messages (Co-Authored-By trailers) and author /
             committer fields. gitleaks runs too when it is on PATH (not required)
  attribution 5.0.0 C3L4 (KI-128): every non-merge commit going out names its AI tool in a trailer:
             `Co-Authored-By: <tool> <address>` or `AI-Tool: <tool>`; `AI-Tool: none` for a person alone.
             Binding from the commit that brought this step into the repo's tools/release.py; older commits
             (and repos without it) are WARN only. A commit naming none stops
  privacy    3.0.0 (privacy ruling): tools/privacy_scan.py reads every file and path of HEAD, not only the change:
             drive-letter paths, user folders, emails, token formats, the owner's other code names and account name,
             words from privacy_banned.local.txt. An allowed hit needs an entry with its reason in
             tools/privacy_allow.txt. Any hit, or an allow file it cannot read, stops before anything is pushed
  lang       4.0.0 (P-LANG): lang_check.py on docs/*.md and templates/*.md of HEAD, against the config's "language"
             (default zh-Hant-TW): a file that is to a large part in another script is a
             `~` line and `STEP lang: WARN`. Never stops
  plain      4.0.0 (P-PLAIN), dry run only: `lang_check.py --plain` on the 「PO 版」 part of the CHANGELOG section (a
             heading with PO 版 or 給 PO inside it): `~` lines and `STEP plain: WARN`; no such part is WARN too. Never stops
  requests   6.0.0 (KI-342, KI-347): request_ledger.py on <director>/REQUESTS.md against the commit that goes out: a request
             whose commit is not in it, a switch that is off and nobody decided, a result nobody decided, an item of a list of
             put-off work with no end. `~` lines. What has no result (request_ledger.NO_RESULT: no owner, past its date, nobody
             decided, never read) stops a version for the user; a test version (1.2.0-beta.1, -alpha, -rc, -dev, -test) is only
             told, `STEP requests: WARN`. For a version for the user the checks of the table (檢查 `...`) run too, when HEAD is that
             commit and nothing is uncommitted: one that fails stops; one that cannot run, or that passes without its change
             too (tried in a temporary folder), is told (KI-465). No DIRECTOR folder with work handed out: SKIP
  delivery   3.0.0 B3 (C2 hard line, from cdx_release): when <director>/evidence/DELIVERY.json exists (default
             DIRECTOR/ of the repo, --director or "director" in the config), `delivery.py check --delivered <the
             checked commit>` must exit 0 with `DELIVERY_CHECK: PASS`: the commit about to be pushed is the delivered,
             verified one (a commit made after the record is HEAD_MOVED). No exit code or no PASS line stops. No
             record: SKIP (nothing binds this release to a delivery)
  push       git push <remote> <checked commit>:refs/heads/<branch> (never --force), then ls-remote must equal it.
             3.0.0 B3: the commit is the one HEAD was when the checks started (after the state step), never what HEAD
             is at push time (a commit made during the selftest stops: HEAD moved during the checks); right before
             the push ls-remote runs again and anything other than the remote the checks saw (or the commit itself,
             a rerun) stops: the remote moved after verification
  tag        git tag -a v<version> on the checked commit, git push <remote> refs/tags/v<version> (one tag, never
             --tags), then ls-remote must show the tag peeled to it. 3.0.0 B3: with --execute, before the tag and again
             before the release, ls-remote <branch> must still be the checked commit
  release    gh release create v<version> --verify-tag --latest, notes = the CHANGELOG section of <version>, title from
             the config (a test version: --prerelease, and describe is SKIP); then gh release view must show the release
  describe   3.0.0 B5 (from dshdw 2.4.0-ds.6): the GitHub repository description names the new version: every
             version in it (<major>.<minor>.<patch>[+|-<label>.<n>], with or without a leading v) becomes <version>,
             through gh repo edit --description, then gh repo view must show it. A description with no version is left
             alone (SKIP: add one by hand); one that already says <version> is SKIP; no gh on this machine is SKIP
             (put the version in the description by hand)
6.0.0 (KI-500, KI-502): with --execute the last four steps are first gone through without changing anything (rehearse): no gh, no access, a
local tag elsewhere, a git without a name for the tag stop before the push, not between the push and the release.
A rerun after a failure skips what is already done (branch already at HEAD, tag already at HEAD, release present).

Config: the optional "release" object of director_work.json (--config), keys remote, branch, title ({version} is
filled in), tag_message, selftest (a command line), gh_repo (owner/name; default from the remote URL), director (3.0.0
B3: the DIRECTOR folder, relative to the repo; default DIRECTOR), ledger (5.0.0: the known-issues ledger, relative to
the repo; default <director>/KNOWN_ISSUES.md), decisions (5.0.0 C4B T1: decision files for the ledger step, a path or
a list, relative to the repo), ledger_repos (C4B T2: the variant checkouts of the ledger step, {"LAYER": DIR} or
["LAYER=DIR"], relative to the repo), ledger_registry (C4B T2: a REGRESSIONS.json for it, relative to the repo).
Missing keys use the defaults above.

Ends with `RELEASE: DRY_RUN|DONE|FAIL ...`. Exit codes: 0 dry run clean or release done, 1 a step failed, 2 cannot run.
Standard library plus git; gh only for the release step.
"""
import argparse
import contextlib
import importlib.util
import io
import json
import os
import pathlib
import re
import shlex
import shutil
import subprocess
import sys
import tempfile

HERE = pathlib.Path(__file__).resolve().parent
_SPEC = importlib.util.spec_from_file_location("dw_common", HERE / "_common.py")
common = importlib.util.module_from_spec(_SPEC)
_SPEC.loader.exec_module(common)
README_TIMEOUT = 120  # seconds; readme_check reads two files, a hang is a FAIL, never a pass
DELIVERY_TIMEOUT = 300  # seconds; delivery.py check hashes the delivered files, a hang is a FAIL, never a pass
DEFAULTS = {"remote": "origin", "branch": "main", "title": "DIRECTOR-WORK {version}",
            "tag_message": "DIRECTOR-WORK {version}", "selftest": "python -I -X utf8 tools/selftest.py --jobs 6", "gh_repo": None,
            "director": "DIRECTOR", "ledger": None, "decisions": None, "ledger_repos": None, "ledger_registry": None}
PRIVATE_PATHS = [(re.compile(r"(^|/)DIRECTOR/"), "a DIRECTOR/ file (project state, never public)"),
                 (re.compile(r"(^|/)CLAUDE\.local\.md$"), "CLAUDE.local.md (local instructions)"),
                 (re.compile(r"(^|/)\.claude/settings\.local\.json$"), ".claude/settings.local.json (local settings)"),
                 (re.compile(r"(^|/)privacy_banned\.local\.txt$"), "privacy_banned.local.txt (the private word list; "
                                                                   "5.0.0 KI-090)"),
                 (re.compile(r"(^|/)\.claude/projects/|(^|/)[0-9a-f]{8}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{12}"
                             r"\.jsonl$"), "a Claude session transcript")]
REAL_VALUE = re.compile(r"^[A-Za-z0-9/+_=.-]{12,}$")
# 5.0.0 C3L4 (KI-128): a commit trailer that names the AI tool (or `AI-Tool: none`: a person alone)
ATTRIBUTION = re.compile(r"^(?:Co-Authored-By|AI-Tool)[ \t]*:[ \t]*\S", re.I | re.M)


class Stop(Exception):
    """A step failed; message is the reason, next_step what to do about it."""
    def __init__(self, message, next_step):
        super().__init__(message)
        self.next_step = next_step


def run(args, repo, check=False, input_text=None):
    proc = subprocess.run([str(a) for a in args], cwd=str(repo), capture_output=True, text=True, encoding="utf-8",
                          errors="replace", input=input_text)
    if check and proc.returncode != 0:
        raise RuntimeError(f"{' '.join(map(str, args))}: {(proc.stderr or proc.stdout).strip()[:400]}")
    return proc


def git(repo, *args, check=True):
    proc = run(["git", *args], repo)
    if check and proc.returncode != 0:
        raise RuntimeError(f"git {' '.join(args)}: {(proc.stderr or proc.stdout).strip()[:400]}")
    return proc.stdout.strip() if check else proc


def own_issues(text, version):
    """6.0.0 (KI-423): the KI-<n> the bullet lines of VERSION's CHANGELOG section start with."""
    part = re.search(r"^## +v?" + re.escape(version) + r"(?![\w.+-])[^\n]*\n(.*?)(?=^## |\Z)", text, re.M | re.S)
    heads = re.findall(r"^\s*[-*]\s+((?:KI-\d+[、,，\s]*)+)", part.group(1), re.M) if part else []
    return sorted({i for head in heads for i in re.findall(r"KI-\d+", head)})


def version_key(text):
    """(major, minor, patch, rank, label, n) or None (4.0.0 B8a: _common.version_key). A plain x.y.z sorts after its
    own x.y.z-label.n (the old mark) and before x.y.z+label.n (the PEP 440 mark)."""
    return common.version_key(text)


def changelog_top(text):
    """(version of the first `## ` heading, its section text without the heading)."""
    lines = text.splitlines()
    for i, line in enumerate(lines):
        if line.startswith("## "):
            m = re.match(r"##\s+v?(\S+?)(?:[（(\s]|$)", line)
            body = []
            for other in lines[i + 1:]:
                if other.startswith("## "):
                    break
                body.append(other)
            return (m.group(1) if m else ""), "\n".join(body).strip() + "\n"
    return None, ""


def changelog_dates(text):
    """5.0.0 C2W (KI-195): (version, date or None) of every `## ` heading in order; the date is the first
    YYYY-MM-DD in the heading line."""
    out = []
    for line in (text or "").splitlines():
        if line.startswith("## "):
            m = re.match(r"##\s+v?(\S+?)(?:[（(\s]|$)", line)
            day = re.search(r"(?<!\d)(\d{4}-\d{2}-\d{2})(?!\d)", line)
            out.append(((m.group(1) if m else ""), day.group(1) if day else None))
    return out


UPGRADE_PART = r"^###\s+(?:從\s*v?{old}\.x\s*升級|upgrading\s+from\s+v?{old}\.x)"


def changelog_versions(text):
    """The versions of every `## ` heading of a CHANGELOG, top first."""
    return [m.group(1) for m in re.finditer(r"^##\s+v?(\S+?)(?:[（(\s]|$)", text, re.M)]


def major_upgrade_problem(changelog, version, tags=()):
    """5.0.0 (KI-157, AR-008): (message, next step) when <version> is a new major version and its CHANGELOG
    section has no `### 從 <old>.x 升級` part with text under it; None otherwise. The old major is the one of the
    highest older version: a `## ` heading below the top or a remote tag."""
    key = version_key(version)
    if not key:
        return None
    older = [v for v in changelog_versions(changelog)[1:] + list(tags) if version_key(v) and version_key(v) < key and not common.test_version(v)]
    if not older:
        return None
    previous = max(older, key=version_key)
    old = version_key(previous)[0]
    if old >= key[0]:
        return None
    _, section = changelog_top(changelog)
    part, found = False, False
    for line in section.splitlines():
        if line.startswith("### "):
            part = bool(re.match(UPGRADE_PART.format(old=old), line, re.I))
            found = found or part
            continue
        if part and line.strip():
            return None
    want = f"### 從 {old}.x 升級"
    step = (f"write under `{want}` what an old work order or setting must change to run on {key[0]}.x, commit, and "
            "run again")
    if found:
        return f"{version} is a new major version (after {previous}) and its `{want}` part is empty (KI-157)", step
    return (f"{version} is a new major version (after {previous}) but its CHANGELOG section has no `{want}` part "
            "(KI-157, AR-008)", step)


def load_config(path):
    config = dict(DEFAULTS)
    if path:
        data = json.loads(pathlib.Path(path).read_text(encoding="utf-8-sig"))
        block = data.get("release") or {}
        if not isinstance(block, dict):
            raise ValueError("\"release\" in the config is not an object")
        unknown = sorted(set(block) - set(DEFAULTS) - {"_comment"})
        if unknown:
            raise ValueError(f"\"release\" has keys this tool does not read: {', '.join(unknown)}")
        config.update({k: v for k, v in block.items() if k in DEFAULTS and v is not None})
    return config


DESCRIBED_VERSION = re.compile(r"(?<![\w.])(v?)\d+\.\d+\.\d+(?:[+-][A-Za-z]+\.\d+)?(?![\w.+-])")


def described(description, version):
    """The repository description with every version in it replaced by `version` (a leading v is kept), or None when
    it holds no version (3.0.0 B5, from dshdw 2.4.0-ds.6)."""
    if not DESCRIBED_VERSION.search(description or ""):
        return None
    return DESCRIBED_VERSION.sub(lambda m: m.group(1) + version, description)


def gh_repo_from_url(url):
    m = re.search(r"github\.com[:/]+([^/\s]+)/([^/\s]+?)(?:\.git)?/?$", url or "")
    return f"{m.group(1)}/{m.group(2)}" if m else None


def secret_module():
    spec = importlib.util.spec_from_file_location("secret_mask", HERE / "secret_mask.py")
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def privacy_module():
    spec = importlib.util.spec_from_file_location("privacy_scan", HERE / "privacy_scan.py")
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def email_allowed(address):
    local, _, domain = address.lower().partition("@")
    return "noreply" in local or domain.endswith("users.noreply.github.com") or domain.endswith(".invalid") \
        or domain == "invalid"


def line_findings(text, secrets, privacy, rules, allows, trailer=False):
    """What in one added line (or, trailer=True, one commit message line) must not go public: [(kind, shown)].
    3.0.0 B9: the rules and allow entries of privacy_scan.py (one rule set; shown masked, a token only by its kind),
    plus key = value secrets. In a commit message a noreply / *.invalid address is a trailer, public by design."""
    found = []
    for rule, matched in privacy.line_hits(text, rules, allows):
        if trailer and rule == "email" and email_allowed(matched):
            continue
        if rule == "token":
            kind = next((k for k, p in secrets.PATTERNS if p.search(matched)), "token")
            found.append((kind, f"[{kind}]"))
        else:
            found.append((rule, privacy.mask(rule, matched)))
    for kind, pattern in secrets.KEEP_PREFIX:
        if kind != "assignment":
            continue
        for m in pattern.finditer(text):
            value = m.group(2).strip("\"'\\")
            if REAL_VALUE.match(value) and re.search(r"\d", value) and re.search(r"[A-Za-z]", value):
                found.append(("secret_assignment", "[secret value]"))
    return found


def scan(repo, base, head):
    """Problems in base..head, each `<where>: <what>`; and notes. base None (5.0.0 KI-091, a first release): every
    file of head against the empty tree and every commit reachable from head."""
    span = f"{base}..{head}" if base else head
    diff_base = base or empty_tree(repo)
    problems, notes = [], []
    secrets = secret_module()
    privacy = privacy_module()
    try:  # 3.0.0 B9: privacy_scan.py's rules and the allow file of the commit being released
        rules, allows = privacy.rules_and_allows(repo, privacy.allow_text_of(repo, head))
    except privacy.Invalid as error:
        return [f"privacy rules cannot load: {error}"], notes, 0
    email_rule = [("email", privacy.RULES["email"])]
    names = git(repo, "diff", "--name-only", "--no-renames", "--diff-filter=ACMR", diff_base, head).splitlines()
    for name in names:
        for pattern, what in PRIVATE_PATHS:
            if pattern.search(name):
                problems.append(f"{name}: {what}")
    # 4.0.0 B9e: check=True; a diff git could not make had no added line, so the privacy scan of the change found nothing
    diff = run(["git", "-c", "core.quotepath=false", "diff", "--no-color", "--no-ext-diff", "-U0", diff_base, head], repo,
               check=True)
    current, number = "?", 0
    for raw in diff.stdout.splitlines():
        if raw.startswith("+++ "):
            current = raw[6:] if raw.startswith("+++ b/") else raw[4:]
            continue
        hunk = re.match(r"@@ -\d+(?:,\d+)? \+(\d+)", raw)
        if hunk:
            number = int(hunk.group(1))
            continue
        if raw.startswith("+") and not raw.startswith("+++"):
            text = raw[1:]
            if current == privacy.ALLOW_PATH:  # as privacy_scan reads it: an entry's pattern is not a leak, its reason is read
                text = text.rpartition(" | ")[2]
            for kind, shown in line_findings(text, secrets, privacy, rules, allows):
                problems.append(f"{current}:{number}: {kind} {shown}")
            number += 1
    log = git(repo, "log", "--format=%H%x1f%an <%ae>%x1f%cn <%ce>%x1f%B%x1e", span)
    for record in filter(None, (r.strip() for r in log.split("\x1e"))):
        sha, author, committer, body = (record.split("\x1f") + ["", "", ""])[:4]
        for who, value in (("author", author), ("committer", committer)):
            for _, address in privacy.line_hits(value, email_rule, allows):
                if not email_allowed(address):
                    problems.append(f"commit {sha[:10]} {who}: email {privacy.mask('email', address)}")
        for line in body.splitlines():
            for kind, shown in line_findings(line, secrets, privacy, rules, allows, trailer=True):
                problems.append(f"commit {sha[:10]} message: {kind} {shown}")
    if shutil.which("gitleaks"):
        proc = run(["gitleaks", "detect", "--source", ".", "--no-banner", "--redact",
                    f"--log-opts={span}"], repo)
        if proc.returncode == 1:
            problems.append("gitleaks found a leak (run it again without --redact locally to see where)")
        elif proc.returncode != 0:
            notes.append(f"gitleaks did not run cleanly (exit {proc.returncode}); its result is not counted")
        else:
            notes.append("gitleaks: no leaks")
    else:
        notes.append("gitleaks is not on PATH; only this tool's own patterns ran")
    return problems, notes, len(names)


def empty_tree(repo):
    """The empty tree of this repository's hash (git hash-object -t tree on no input)."""
    return run(["git", "hash-object", "-t", "tree", "--stdin"], repo, check=True, input_text="").stdout.strip()


class Release:
    def __init__(self, repo, config, execute, merge, version, director=None, first=False):
        self.repo, self.config, self.execute, self.merge, self.version = repo, config, execute, merge, version
        self.tests_here = self.rehearsing = False
        self.first = first  # 5.0.0 (KI-091): --first-release, the remote has no such branch yet
        self.decisions = []  # 5.0.0 C4B T1: --decisions files for the ledger step (main sets them)
        self.ledger_repo_args, self.ledger_registry_arg = [], None  # 5.0.0 C4B T2: --ledger-repo / --ledger-registry
        self.first_release = False  # set by state() when the remote branch really is missing
        self.remote, self.branch = config["remote"], config["branch"]
        self.upstream = f"{self.remote}/{self.branch}"
        self.planned = []
        self.director = pathlib.Path(director) if director else repo / config["director"]
        self.target = self.verified_remote = None  # 3.0.0 B3: set by pin() right after the state step
        self.releasing = None  # the version check_version() read
        self.known = {}  # 6.0.0 (KI-472): what git said of a commit; a commit does not change, HEAD, a branch and the remote do
        self.today = None  # 5.0.0 C2W (KI-195): the release day for the heading date (tests: --release-day), else today

    def pin(self):
        """3.0.0 B3: the commit every later check runs on, and the remote branch they were checked against."""
        self.target = self.head()
        self.verified_remote = None if self.first_release else git(self.repo, "rev-parse", self.upstream)

    def step(self, name, status, detail=""):
        print(f"STEP {name}: {status}" + (f" {detail}" if detail else ""))

    def head(self):
        return git(self.repo, "rev-parse", "HEAD")

    def fetch(self):
        proc = git(self.repo, "fetch", self.remote, "--tags", check=False)
        if proc.returncode != 0:
            raise Stop(f"git fetch {self.remote} failed: {(proc.stderr or proc.stdout).strip()[:300]}",
                       "check the network and the remote, then run again; without a fetch the remote state is unknown")
        self.step("fetch", "OK", f"{self.remote} (remote-tracking refs and tags only)")

    def state(self):
        if git(self.repo, "rev-parse", "--verify", "-q", self.upstream, check=False).returncode != 0:
            if not self.first:
                raise Stop(f"{self.upstream} does not exist after the fetch",
                           f"check --config remote / branch; for the first release into a remote that has no "
                           f"{self.branch} yet, run again with --first-release")
            remote_sha = self.remote_branch_sha()
            if remote_sha:
                raise Stop(f"--first-release, but ls-remote shows {self.remote} {self.branch} at {remote_sha[:10]}",
                           f"fetch again and release without --first-release")
            self.first_release = True
            self.step("state", "OK", f"FIRST_RELEASE {self.remote} has no {self.branch}: the push creates it with "
                      f"HEAD ({self.head()[:10]}); every file and commit of HEAD is scanned")
            return "first"
        if self.first:
            raise Stop(f"--first-release, but {self.upstream} exists: this is not a first release",
                       "run again without --first-release")
        counts = git(self.repo, "rev-list", "--left-right", "--count", f"{self.upstream}...HEAD").split()
        behind, ahead = int(counts[0]), int(counts[1])
        current = git(self.repo, "rev-parse", "--abbrev-ref", "HEAD")
        where = f"HEAD ({current} {self.head()[:10]}) vs {self.upstream} ({git(self.repo, 'rev-parse', self.upstream)[:10]})"
        if behind == 0 and ahead == 0:
            self.step("state", "OK", f"UP_TO_DATE {where}: nothing new to push; tag and release still run")
            return "up_to_date"
        if behind and not ahead:
            raise Stop(f"BEHIND {behind} {where}: the remote has commits this branch does not, and nothing new here",
                       f"git merge --ff-only {self.upstream}, then add the release commits and run again")
        if ahead and not behind:
            self.step("state", "OK", f"AHEAD {ahead} {where}: a fast-forward push")
            return "ahead"
        detail = f"DIVERGED ahead {ahead} / behind {behind} {where}"
        if not self.merge:
            raise Stop(detail, f"run again with --merge (makes release/<version> from {self.upstream} and merges "
                               f"HEAD into it with --no-ff), or merge by hand")
        if not self.execute:
            proc = git(self.repo, "merge-tree", "--write-tree", "--name-only", "--no-messages", self.upstream, "HEAD",
                       check=False)
            if proc.returncode == 1:
                files = [f for f in proc.stdout.splitlines()[1:] if f.strip()]
                self.step("state", "PLAN", f"{detail}; --execute would merge into release/<version> and stop on "
                          f"{len(files)} conflicted file(s): {', '.join(files)}")
            elif proc.returncode == 0:
                self.step("state", "PLAN", f"{detail}; --execute would merge into release/<version> with no conflicts")
            else:
                self.step("state", "PLAN", f"{detail}; could not predict conflicts ({proc.stderr.strip()[:200]})")
            print("  ~ the checks below run on HEAD before the merge; --execute runs them again on the merge")
            return "diverged"
        return self.do_merge(detail)

    def do_merge(self, detail):
        version = self.read_version()
        target = f"release/{version}"
        if git(self.repo, "rev-parse", "--verify", "-q", f"refs/heads/{target}", check=False).returncode == 0:
            raise Stop(f"{detail}; branch {target} already exists",
                       f"switch to {target} and run again from there, or delete it if it is stale")
        source = git(self.repo, "rev-parse", "--abbrev-ref", "HEAD")
        source_ref = source if source != "HEAD" else self.head()
        git(self.repo, "switch", "-c", target, self.upstream)
        proc = git(self.repo, "merge", "--no-ff", "--no-edit", "-m", f"Merge {source_ref} into {self.branch} for v{version}",
                   source_ref, check=False)
        if proc.returncode != 0:
            files = git(self.repo, "diff", "--name-only", "--diff-filter=U").splitlines()
            raise Stop(f"{detail}; merge into {target} has {len(files)} conflicted file(s): {', '.join(files) or '?'}",
                       f"you are on {target} with the merge in progress: resolve those files, git add them, "
                       f"git commit, then run release.py again from {target}")
        self.step("state", "OK", f"{detail}; merged into {target} ({self.head()[:10]})")
        return "merged"

    def has(self, name):
        """Whether the commit being released has this file. Every step asked git again (6.0.0, KI-472): once pin() has set the commit, its list
        of files is read once. Never for what may move meanwhile: push(), still_target() and tag_step() ask git and the remote themselves."""
        if not self.target:
            return bool(git(self.repo, "ls-tree", "--name-only", "HEAD", "--", name))
        files = self.known.get(self.target)
        if files is None:
            files = self.known[self.target] = set(git(self.repo, "ls-tree", "-r", "-z", "--name-only", "--full-tree", self.target).split("\0"))
        return name in files

    def at_head(self, name):
        """A file's text as committed at HEAD (never the working tree), or None when HEAD has no such file. 4.0.0 B9e:
        a git that fails is a RuntimeError with git's own words, never "HEAD has no such file"."""
        if ("text", name) in self.known:
            return self.known["text", name]
        if not self.has(name):
            return None
        proc = git(self.repo, "show", f"{self.target or 'HEAD'}:{name}", check=False)
        if proc.returncode != 0:
            raise RuntimeError(f"git show HEAD:{name}: {(proc.stderr or proc.stdout).strip()[:400] or 'no output'}")
        text = proc.stdout.lstrip("\ufeff")
        if self.target:
            self.known["text", name] = text
        return text

    def read_version(self):
        if self.version:
            return self.version
        text = self.at_head("VERSION")
        if text is None:
            raise Stop("no VERSION file at HEAD", "write the version into VERSION and commit it, or pass --version")
        return text.strip()

    def check_version(self):
        version = self.read_version()
        key = version_key(version)
        if not key:
            raise Stop(f"version {version!r} is not <major>.<minor>.<patch>[+<label>.<n>]", "fix VERSION (a test version is 1.2.0-beta.1 or 1.2.0-rc.1)")
        sep, test = common.parse_version(version)[3], common.test_version(version)
        if sep == "+" and key[4].lower() in common.TEST_LABELS:
            raise Stop(f"{version}: behind the + stands the platform (+cld.1), and a version with a + goes to the users",
                       f"a test version is {key[0]}.{key[1]}.{key[2]}-{key[4]}.{key[5]}: set VERSION and the CHANGELOG top to it and commit")
        changelog = self.at_head("CHANGELOG.md")
        top, section = changelog_top(changelog) if changelog is not None else (None, "")
        if top != version:
            raise Stop(f"VERSION is {version} but the first CHANGELOG.md heading at HEAD is {top or 'missing'}",
                       "put the new version's section on top of CHANGELOG.md (or fix VERSION) and commit it")
        if not section.strip():
            raise Stop(f"the CHANGELOG section of {version} is empty", "write the release notes")
        self.notes = section
        tag = f"v{version}"
        remote_tags = {}
        for line in git(self.repo, "ls-remote", "--tags", self.remote).splitlines():
            sha, _, ref = line.partition("\t")
            name = ref.replace("refs/tags/", "")
            if name.endswith("^{}"):
                remote_tags[name[:-3]] = sha
            else:
                remote_tags.setdefault(name, sha)
        self.tag, self.tag_done = tag, False
        if tag in remote_tags:
            if remote_tags[tag] == self.head():
                self.tag_done = True
            else:
                raise Stop(f"tag {tag} is already on the remote at {remote_tags[tag][:10]}, not HEAD {self.head()[:10]}",
                           "pick a new version (VERSION and CHANGELOG); a pushed tag is never moved")
        higher = sorted((name for name in remote_tags if name != tag and version_key(name)
                         and version_key(name) >= key), key=version_key)
        if higher:
            raise Stop(f"{tag} does not sort above the remote tag(s) {', '.join(higher)}",
                       f"use a version above {higher[-1]} (for example bump the base version, not only the -label.n)")
        problem = major_upgrade_problem(changelog, version, remote_tags)  # 5.0.0 (KI-157)
        if problem:
            raise Stop(*problem)
        # 5.0.0 C2W (KI-195): the section is written before the release day; its date must not be left behind
        import datetime
        today = self.today or datetime.date.today().isoformat()
        dated = changelog_dates(changelog)[0][1]
        if dated and dated != today and not self.tag_done:
            raise Stop(f"the CHANGELOG heading of {version} is dated {dated}, not the release day {today}",
                       f"change the date in the `## {version}` heading of CHANGELOG.md to {today}, commit, run again")
        # 3.0.0 (series plan 6.9-3, the DeepSeek port's rule): the whole (upstream version, -label.N) pair must sort
        # above every remote tag (the check above) and the tag must be new.
        # 3.0.0 B14 (SPEC 1-8, PO 11-28): and the serial continues the previous tag of the same label, never back to 1
        if key[4] and not self.tag_done:
            same = sorted((name for name in remote_tags if name != tag and version_key(name)
                           and version_key(name)[4] == key[4]
                           and (not test or version_key(name)[:4] == key[:4])), key=version_key)  # a test version counts from 1 in each version
            if same and key[5] != version_key(same[-1])[5] + 1:
                want = version_key(same[-1])[5] + 1
                raise Stop(f"{tag}: the {sep}{key[4]}.N serial continues the previous version {same[-1]}: the next one is "
                           f"{sep}{key[4]}.{want}, not {sep}{key[4]}.{key[5]} (SPEC 1-8: the serial never goes back to 1 "
                           "and skips no number)",
                           f"set VERSION and the CHANGELOG top to {key[0]}.{key[1]}.{key[2]}{sep}{key[4]}.{want} and commit")
            # 4.0.0 B8a: once the label has a + tag, the old - mark is not used again
            moved = [name for name in same if common.parse_version(name)[3] == "+"]
            if sep == "-" and moved:
                raise Stop(f"{tag}: the label {key[4]} already uses the +<label>.<n> mark on the remote ({moved[-1]}); "
                           "the old -<label>.<n> mark is not used again",
                           f"set VERSION and the CHANGELOG top to {key[0]}.{key[1]}.{key[2]}+{key[4]}.{key[5]} and commit")
        if sep == "-" and not test and not self.tag_done:  # 5.0.0 (KI-092): stops; 4.0.0 B8a only warned, and old marks kept going out
            raise Stop(f"{version} uses the old -<label>.<n> mark (not PEP 440: pip and packaging read 4.0.0-cld.3 as a "
                       "post-release of 4.0.0, so it sorts wrong against 4.0.0+cld.3)",
                       f"set VERSION and the CHANGELOG top to {key[0]}.{key[1]}.{key[2]}+{key[4]}.{key[5]} and commit "
                       "(docs/15_upgrading.md); a tag already on the remote at HEAD is only re-checked, not stopped")
        others = [name for name in remote_tags if not version_key(name)]
        self.step("version", "OK", f"{version} = CHANGELOG top; {tag} " + ("already at HEAD (rerun)" if self.tag_done
                  else "is new") + f"; above {len(remote_tags) - len(others) - (1 if self.tag_done else 0)} remote tag(s)"
                  + (f"; {len(others)} tag(s) of another shape not compared" if others else ""))
        return version

    def ledger(self, version, path=None):
        """5.0.0 (KI-001, KI-006): the known-issues ledger passes known_issues_check.py --require-clear (every row done
        with evidence: a release carries no known problem forward), and the CHANGELOG 延後 part of this version
        matches it (generated from the ledger, never written by hand)."""
        path_named = bool(path or self.config.get("ledger"))
        if path:
            path = pathlib.Path(path)
        elif self.config.get("ledger"):
            path = self.repo / self.config["ledger"]
        else:
            path = self.director / "KNOWN_ISSUES.md"
        ships = self.has("tools/known_issues_check.py")
        if not path.is_file() and (ships or path_named):  # 6.0.0 (KI-423): what a release needs and nobody finds stops it
            raise Stop(f"the known-issues ledger {path.name} is not there ({path.as_posix()}): nobody knows what is still open",
                       "write it (templates/KNOWN_ISSUES.md: every problem of this version, its owner, red and green commit), or name it: --ledger "
                       "FILE, or \"ledger\" in the config")
        if not path.is_file():
            self.lost("tools/known_issues_check.py")
            self.step("ledger", "SKIP", f"no known-issues ledger ({path.name}): nothing to compare the 延後 part with")
            return
        spec = importlib.util.spec_from_file_location("dw_known_issues_check", HERE / "known_issues_check.py")
        tool = importlib.util.module_from_spec(spec)
        repos, registry = self.ledger_repos(), self.ledger_registry()  # C4B T2 (KI-268)
        try:
            spec.loader.exec_module(tool)
            problems, _, counts, rows = tool.check_ledger(path, repos, [path.parent.parent], registry=registry,
                                                           adopted="")  # 5.1.0 (KI-333): every row
            files = self.decision_files()
            known = tool.read_decisions(files) if files else None  # C4B T1: the legal exit
            clear, _ = tool.require_clear(rows, repos, known)  # --require-clear (KI-001, KI-158)
            problems = problems + clear
            if ships:  # 6.0.0 (KI-423): the ledger is the one of this version
                there = {row["id"] for row in rows}
                problems += [f"KI_NOT_IN_LEDGER {i}: the {version} section of CHANGELOG.md starts a line with it, {path.name} has no such row"
                             for i in own_issues(self.at_head("CHANGELOG.md") or "", version) if i not in there]
        except (OSError, UnicodeDecodeError, ValueError) as error:
            raise Stop(f"the known-issues ledger {path.name} cannot be checked: {error}",
                       f"run python -I tools/known_issues_check.py \"{path}\" and fix it")
        for line in problems[:40]:
            print(f"  - {line}")
        if problems:
            raise Stop(f"known_issues_check: {len(problems)} problem(s) in {path.name}",
                       f"fix every line above (python -I tools/known_issues_check.py \"{path}\"), then run again")
        bad, _, left, listed = tool.check_changelog(rows, self.at_head("CHANGELOG.md") or "", version)
        for line in bad[:40]:
            print(f"  - {line}")
        if bad:
            raise Stop(f"the 延後 part of the {version} CHANGELOG section does not match the ledger ({len(bad)} problem(s))",
                       f"replace it with the output of python -I tools/known_issues_check.py \"{path}\" "
                       "--changelog-deferred, commit, and run again")
        decided = tool.decided_rows(rows, known)
        self.step("ledger", "OK", f"KNOWN_ISSUES: PASS rows={counts['rows']} open=0 reset=0 (every row done"
                                  + (f" or decided: {len(decided)} by a valid decision, "
                                     + ", ".join(f"{i} {d}" for i, _, d in decided) if decided else "")
                                  + f"); 延後 matches ({left} open)"
                                  + (f"; repos {', '.join(repos)}" if len(repos) > 1 else "")
                                  + (f"; registry {pathlib.Path(registry).name}" if registry else ""))

    def ledger_repos(self):
        """5.0.0 C4B T2 (KI-268): {layer: folder} for the ledger step: this repo as the base layer, plus --ledger-repo
        LAYER=DIR (relative to the current folder), else "ledger_repos" in the config (relative to the repo)."""
        if self.ledger_repo_args:
            named, root = self.ledger_repo_args, pathlib.Path.cwd()
        else:
            named, root = self.config.get("ledger_repos") or {}, self.repo
        if not isinstance(named, (dict, list)):
            raise Stop("\"ledger_repos\" in the config is not an object or a list",
                       "write it as {\"cld\": \"../cld\"} or [\"cld=../cld\"]")
        pairs = list(named.items()) if isinstance(named, dict) else \
            [str(v).split("=", 1) if "=" in str(v) else ("", str(v)) for v in named]
        repos = {"base": str(self.repo)}
        for layer, folder in pairs:
            layer = str(layer).strip().lower()
            if not re.fullmatch(r"[a-z][\w\-]*", layer) or layer in ("base", "基板", "全部", "all"):
                raise Stop(f"ledger repo {folder!r}: give it as LAYER=DIR with a variant layer (cld, agy, cdx, dsh, "
                           "...); the base layer is this repo",
                           "fix --ledger-repo / \"ledger_repos\" in the config")
            where = (root / str(folder)).resolve()
            if not where.is_dir():
                raise Stop(f"ledger repo {layer}={folder}: {where} is not a folder",
                           "check out that variant there or fix --ledger-repo / \"ledger_repos\"")
            repos[layer] = str(where)
        return repos

    def ledger_registry(self):
        """5.0.0 C4B T2 (KI-268): the REGRESSIONS.json of the ledger step: --ledger-registry, else "ledger_registry" in
        the config (relative to the repo), else None."""
        if self.ledger_registry_arg:
            where = pathlib.Path(self.ledger_registry_arg)
        elif self.config.get("ledger_registry"):
            where = self.repo / self.config["ledger_registry"]
        else:
            return None
        if not where.is_file():
            raise Stop(f"ledger registry {where} is not a file", "fix --ledger-registry / \"ledger_registry\"")
        return str(where)

    def decision_files(self):
        """5.0.0 C4B T1: the decision files of the ledger step: --decisions, else "decisions" in the config (relative
        to the repo)."""
        if self.decisions:
            return [pathlib.Path(p) for p in self.decisions]
        named = self.config.get("decisions") or []
        return [self.repo / p for p in ([named] if isinstance(named, str) else named)]

    def check_worktree(self):
        dirty = run(["git", "-c", "core.quotepath=false", "status", "--porcelain", "--untracked-files=no"], self.repo)
        if dirty.returncode != 0:
            raise RuntimeError(f"git status: {(dirty.stderr or dirty.stdout).strip()[:400]}")
        names = [line[3:] for line in dirty.stdout.splitlines() if line.strip()]
        if names:
            said = ""
            if "VERSION" in names and not self.version:
                work = (self.repo / "VERSION").read_text(encoding="utf-8-sig").strip() if (self.repo / "VERSION").is_file() else "gone"
                said = f"; VERSION in the working tree is {work}, at HEAD {(self.at_head('VERSION') or 'missing').strip()}"
            raise Stop(f"tracked files are modified or staged: {', '.join(names[:5])}"
                       + (f" and {len(names) - 5} more" if len(names) > 5 else "") + said,
                       "git add and git commit them (or git restore them), then run release.py again; a release is made "
                       "from HEAD, never the working tree")
        self.step("worktree", "OK", "no tracked file modified or staged (untracked files are not released)")

    def readme(self):
        """3.0.0 (PO 11-28): a series README has every section; no exit code or no PASS line is FAIL."""
        # 4.0.0 B9e: ls-tree, so a git that fails stops the release (RuntimeError) instead of skipping the README gate
        if not self.has("tools/readme_check.py"):
            self.lost("tools/readme_check.py")
            self.step("readme", "SKIP", "HEAD has no tools/readme_check.py: not a DIRECTOR-WORK series repo")
            return
        command = [sys.executable, "-I", "-X", "utf8", str(HERE / "readme_check.py"), "--repo", str(self.repo),
                   "--rev", "HEAD"]
        try:
            proc = subprocess.run(command, cwd=str(self.repo), capture_output=True, text=True, encoding="utf-8",
                                  errors="replace", timeout=README_TIMEOUT)
            code, lines = proc.returncode, [l for l in (proc.stdout or "").splitlines() if l.strip()]
        except (OSError, subprocess.TimeoutExpired) as error:
            code, lines = None, [f"{type(error).__name__}: {error}"]
        verdict = lines[-1] if lines else ""
        if code != 0 or not verdict.startswith("README_CHECK: PASS"):
            for line in lines[:-1][:40]:
                print(f"  - {line}")
            raise Stop(f"readme_check: exit {'none' if code is None else code}, {verdict or 'no README_CHECK line'}",
                       "add the missing README sections (a section with nothing to say says 無; templates/"
                       "VARIANT_README.md lists them), commit, run again")
        self.step("readme", "OK", verdict)

    def size(self):
        """5.0.0 C3L4 (KI-170): memory_size_check.size_limits on the checkout (the worktree step made it equal HEAD):
        the must-read chain (24 KB) and each platform rule file it holds (200 lines). Anything not OK stops."""
        if not self.has("tools/memory_size_check.py"):
            self.lost("tools/memory_size_check.py")
            self.step("size", "SKIP", "HEAD has no tools/memory_size_check.py: no size limits to measure")
            return
        spec = importlib.util.spec_from_file_location("dw_memory_size_check", HERE / "memory_size_check.py")
        module = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(module)
        rows = module.size_limits(self.repo)
        bad = [row for row in rows if row[0] not in ("OK", "SKIP")]
        if bad:
            for status, name, detail in bad:
                print(f"  - {status} {name}: {detail}")
            raise Stop(f"size limits: {len(bad)} not OK ({', '.join(sorted({name for _, name, _ in bad}))})",
                       "trim the chain or the rule file (one rule in, one rule out; move detail to an on-demand doc), "
                       "commit, run again (memory_size_check.py --must-read . --rules-file <rule file> shows the sizes)")
        self.step("size", "OK", "; ".join(f"{name} {detail}" for _, name, detail in rows))

    def selftest(self):
        command = shlex.split(self.config["selftest"], posix=os.name != "nt") if self.config["selftest"] else []
        if command and command[0] in ("python", "python3", "py"):
            command[0] = sys.executable
        if not command:
            raise Stop("no selftest command", "set \"release\": {\"selftest\": \"...\"} in the config")
        # 5.1.0 (KI-331). Purpose: a release is backed by the full self-test, never by --quick / --changed / --only.
        # Not stopped: the full run, also with skipped groups; a project's own test program, whatever its options and
        # words; a partial run outside the release. Way out: run the full self-test (the default command).
        partial = next((arg for arg in command if re.match(r"--(?:quick|changed|near|only|install-only|part|without-git)(?:=|$)", arg)), None) \
            if any(re.search(r"(?:^|[\\/])(?:tools[\\/]selftest|adapters[\\/]\w+[\\/]selftest\w*)\.py$", arg)
                   for arg in command) else None
        if partial:
            raise Stop(f"the selftest command runs only a part ({partial}): not release evidence",
                       f"set \"release\": {{\"selftest\": \"{DEFAULTS['selftest']}\"}} (the full run)")
        # 6.0.1 (KI-508): DW's own whole self-test, of the repo that carries it, is what GitHub ran for this commit; any other command runs here, as before
        if command[0] == sys.executable and re.fullmatch(r"(?:-\S+ |utf8 )*(?:\./)?tools/selftest\.py(?: --jobs[ =]\d+)?", " ".join(command[1:]).replace("\\", "/")) \
                and (self.repo / "tools" / "regress_all.py").is_file():
            seen, why = self.cloud_selftest()
            if seen:
                self.step("selftest", "OK", seen)
                return
            if not self.tests_here:
                raise Stop(f"GitHub shows no green round of {(self.target or self.head())[:10]} with the whole self-test ({why}): it would run on this computer",
                           "wait for a green selftest.yml round of this commit (a candidate/ branch starts one) and run again; or add --tests-here to run it on this computer")
        proc = run(command, self.repo)
        last = [l for l in (proc.stdout or "").splitlines() if l.strip()]
        if proc.returncode != 0:
            raise Stop(f"selftest exit {proc.returncode}: {last[-1] if last else (proc.stderr or '').strip()[:300]}",
                       "fix the failing test and run again")
        if last and re.match(r"selftest: .*(?:NOT_RELEASE_EVIDENCE|INSTALL_ONLY|; only=\d+ group)", last[-1]):
            raise Stop(f"the selftest command ran only a part: {last[-1]}", "run the full self-test: no --quick / --changed / "
                       "--only, and in the rule pack's repo, not in an installed copy")
        self.step("selftest", "OK", last[-1] if last else f"exit 0 ({' '.join(command)})")

    def regress(self, version):
        """5.0.0 C2W (KI-004): the tests added after the previous release pass 3 runs in a row (regress_all --new)."""
        if not self.has("tools/regress_all.py"):
            self.lost("tools/regress_all.py")
            self.step("regress", "SKIP", "HEAD has no tools/regress_all.py: no regression registry")
            return
        heads = [v for v, _ in changelog_dates(self.at_head("CHANGELOG.md") or "") if version_key(v)]
        older = [v for v in heads[1:] if version_key(v) < version_key(version)]
        since = older[0] if older else "0.0.0"
        seen = self.cloud_regress()
        if seen:
            self.step("regress", "OK", f"{seen} (tests added after {since})")
            return
        many = self.new_tests(since)
        if many != 0 and not self.tests_here:  # 6.0.0 (KI-502): nobody expects a release to keep this computer busy for hours
            raise Stop(f"GitHub shows no green round of {(self.target or self.head())[:10]} with the new tests: 3 runs of {'the' if many is None else many} new test(s) "
                       f"(added after {since}) would run on this computer",
                       "wait for a green selftest.yml round of this commit (a candidate/ branch starts one) and run again; or add --tests-here to run them on this computer")
        command = [sys.executable, "-I", "-X", "utf8", str(HERE / "regress_all.py"), "--repo", str(self.repo), "--new", "--jobs", "3", "--timeout", "7200",
                   "--count", "3", "--since", since]
        proc = run(command, self.repo)
        lines = [l for l in (proc.stdout or "").splitlines() if l.strip()]
        verdict = next((l for l in reversed(lines) if l.startswith("REGRESS:")), "")
        if proc.returncode != 0 or not verdict.startswith("REGRESS: PASS"):
            for line in [l for l in lines if l.startswith(("RUN ", "FAIL", "  - ", "REPEAT:"))][:40]:
                print(f"  - {line}")
            raise Stop(f"regress_all --new --since {since}: exit {proc.returncode}, "
                       f"{verdict or (proc.stderr or '').strip()[-300:] or 'no REGRESS line'}",
                       "fix the failing test; a test that differs between runs is flaky: register it in "
                       "FLAKY_REGISTER.md and find the cause (docs/07), never rerun until it passes; commit, run again")
        self.step("regress", "OK", f"{verdict} (tests added after {since}, 3 runs each)")

    def new_tests(self, since):
        """How many registered tests are newer than that version; None when that cannot be told."""
        try:
            spec = importlib.util.spec_from_file_location("dw_regress_all_release", HERE / "regress_all.py")
            regress = importlib.util.module_from_spec(spec)
            spec.loader.exec_module(regress)
            return len(regress.new_here(self.repo, since=since)[1])
        except (Exception, SystemExit):  # noqa: BLE001 - not told is not zero
            return None

    def cloud_round(self):
        """6.0.0 (KI-492): (number, jobs, address) of the newest finished round of selftest.yml for this very commit when it is green, or (None, why, None).
        GitHub is asked once for all steps (KI-508). The workflow file of the commit must run every new test 2 more times (its whole self-test is the first).
        A round that has not ended says nothing (KI-502): the push to main starts a second one, and while it waited the tests ran here for hours.
        Anything that cannot be read or is red is no proof."""
        if ("cloud", self.target) not in self.known:
            self.known["cloud", self.target] = self.ask_cloud()
        return self.known["cloud", self.target]

    def ask_cloud(self):
        flow = self.at_head(".github/workflows/selftest.yml") or ""
        counts = [int(n) for n in re.findall(r"^[^#\n]*regress_all\.py --new --count (\d+)", flow, re.M)]
        gh = shutil.which("gh")
        if not counts or min(counts) < 2 or not gh or not self.target:
            return None, "no gh here" if not gh else "its selftest.yml does not run the new tests again", None
        try:
            name = self.config["gh_repo"] or gh_repo_from_url(git(self.repo, "remote", "get-url", self.remote))
            if not name:
                return None, "the remote is not on GitHub", None
            asked = run([gh, "run", "list", "-R", name, "-c", self.target, "-w", "selftest.yml", "-L", "20", "--json", "databaseId,status,conclusion,headSha"], self.repo)
            if asked.returncode != 0:
                return None, "gh could not list the rounds", None
            ended = [r for r in json.loads(asked.stdout) if r["headSha"] == self.target and r["status"] == "completed"]
            if not ended:
                return None, "no round of this commit has ended", None
            newest = max(ended, key=lambda r: r["databaseId"])
            if newest["conclusion"] != "success":
                return None, f"run {newest['databaseId']}, the newest that ended, is {newest['conclusion']}", None
            asked = run([gh, "run", "view", str(newest["databaseId"]), "-R", name, "--json", "jobs"], self.repo)
            if asked.returncode != 0:
                return None, "gh could not show the round", None
            return newest["databaseId"], json.loads(asked.stdout)["jobs"], f"https://github.com/{name}/actions/runs/{newest['databaseId']}"
        except (KeyError, OSError, RuntimeError, TypeError, ValueError) as error:
            return None, f"the answer of GitHub could not be read ({type(error).__name__})", None

    def cloud_regress(self):
        """What GitHub says of the new tests of this commit, or None: the steps that ran them again are in its round and green, or the one that names the
        green round of these very files (KI-499)."""
        number, jobs, _ = self.cloud_round()
        try:
            ends = [s["conclusion"] for j in jobs for s in j["steps"] if "new tests" in s["name"] and s["conclusion"] != "skipped"] if number else []
        except (KeyError, TypeError):
            return None
        return f"GitHub run {number} of this commit is green, new tests run again in {len(ends)} jobs" if ends and set(ends) == {"success"} else None

    def cloud_selftest(self):
        """6.0.1 (KI-508): (what GitHub says of the whole self-test of this commit, or None; why). Its round is green and has the job that counted what the
        plan chose, or the self-test on Windows and on Linux, each with and without git, or the step that names the green round of these very files."""
        number, jobs, address = self.cloud_round()
        if not number:
            return None, jobs
        try:
            green = {j["name"].split(" (")[0] for j in jobs if j["conclusion"] == "success"}
            shown = any(s["name"].startswith("new tests, shown by round") and s["conclusion"] == "success" for j in jobs for s in j["steps"])
        except (KeyError, TypeError, AttributeError):
            green, shown = set(), False
        if shown or "counted" in green or green >= {"selftest", "selftest-linux", "selftest-without-git", "selftest-linux-without-git"}:
            return f"GitHub run {number} of this commit is green: {address}", ""
        return None, f"run {number} ran only a part"

    def kept(self, version):
        """6.0.0 KI-407: everything the previous release offered is still there, or tools/KEPT.json says where it went and why."""
        since, tag = self.previous_version(version), None
        for rev in (f"v{since}", since) if since else ():
            if run(["git", "rev-parse", "--verify", "--quiet", f"{rev}^{{commit}}"], self.repo).returncode == 0:
                tag = tag or rev
        checks = self.has("tools/regress_all.py")
        if not checks:
            self.lost("tools/regress_all.py")
        if tag is None and since and checks:
            self.no_tag(since)
        if tag is None or not checks:
            self.step("kept", "SKIP", f"no tag of the previous release ({since or 'none'}) or no tools/regress_all.py: nothing to compare with")
            return
        proc = run([sys.executable, "-I", "-X", "utf8", str(HERE / "regress_all.py"), "--repo", str(self.repo), "--kept", tag], self.repo)
        lines = [l for l in (proc.stdout or "").splitlines() if l.strip()]
        if proc.returncode != 0 or not lines or not lines[0].startswith("KEPT: PASS"):
            for line in [l for l in lines if l.startswith("  FAIL ")][:40]:
                print(f"  - {line.strip()}")
            raise Stop(f"since {tag} something got lost: {lines[0] if lines else (proc.stderr or '').strip()[-300:] or 'no KEPT line'}",
                       "bring it back, or write in tools/KEPT.json where it went (to) or what it does now and why (now, because); "
                       f"commit, run again. The whole list: regress_all.py --kept {tag}")
        if not re.search(r"\bnot_proven=0\b", lines[0]):
            for line in [l for l in lines if "NOT_PROVEN" in l][:40]:
                print(f"  - {line.strip()}")
            raise Stop(f"since {tag} something that used to stop only reminds now, and nobody has shown that the agent gets it: {lines[0]}",
                       "show it (a test that finds the reminder in what the agent was given), take not_proven out of tools/KEPT.json, commit, run again")
        self.step("kept", "OK", lines[0])

    def lost(self, tool):
        """6.0.0 (KI-423): a check of the previous release that HEAD no longer has stops the release; one it never had is a SKIP."""
        since = self.previous_version(self.releasing) if getattr(self, "releasing", None) else None
        for rev in (f"v{since}", since) if since else ():
            if ("release", rev) not in self.known:
                asked = run(["git", "ls-tree", "-r", "-z", "--name-only", "--full-tree", rev], self.repo)
                self.known["release", rev] = set(asked.stdout.split("\0")) if asked.returncode == 0 else set()
            if tool in self.known["release", rev]:
                raise Stop(f"{tool} was in {rev} and is not in HEAD: its check cannot run, and a check that did not run is no pass",
                           f"bring it back (git checkout {rev} -- {tool}), commit, run again")

    def no_tag(self, since):
        raise Stop(f"no tag of the previous release {since} in this checkout: nothing to compare with, so nobody knows what got lost",
                   f"git fetch {self.remote} --tags, or tag that commit v{since}; then run again")

    def previous_version(self, version):
        """The next version heading of CHANGELOG.md at HEAD under VERSION (the regress step's rule), or None."""
        heads = [v for v, _ in changelog_dates(self.at_head("CHANGELOG.md") or "") if version_key(v)]
        older = [v for v in heads[1:] if version_key(v) < version_key(version)]
        return older[0] if older else None

    def rule_changes(self, version):
        """5.0.0 C3W hook #2 (KI-161 ③): DW rules changed since the previous release are named in the CHANGELOG
        section of VERSION with its 對齊初衷 line (rule_change.py changelog). Exit 1 stops; no tool or no previous
        release tag in the repo: SKIP."""
        if not self.has("tools/rule_change.py"):
            self.lost("tools/rule_change.py")
            self.step("rules", "SKIP", "HEAD has no tools/rule_change.py: no rule-change check")
            return
        since = self.previous_version(version)
        rev = next((r for r in (f"v{since}", since) if since and run(["git", "rev-parse", "--verify", "--quiet",
                                                                      f"{r}^{{commit}}"], self.repo).returncode == 0),
                   None)
        if rev is None:
            if since:
                self.no_tag(since)
            self.step("rules", "SKIP", f"no tag of the previous release ({since or 'none'}): nothing to compare with")
            return
        command = [sys.executable, "-I", "-X", "utf8", str(HERE / "rule_change.py"), "changelog", "--repo",
                   str(self.repo), "--since", rev, "--version", version]
        proc = run(command, self.repo)
        lines = [l for l in (proc.stdout or "").splitlines() if l.strip()]
        if proc.returncode != 0:
            for line in lines[:40]:
                print(f"  - {line}")
            raise Stop(f"rule_change changelog --since {rev}: exit {proc.returncode}, "
                       f"{len(lines) or 'no'} problem line(s) {(proc.stderr or '').strip()[-200:]}".rstrip(),
                       f"name each changed rule file in the {version} section of CHANGELOG.md and add its 對齊初衷 "
                       "line (the PURPOSE five questions), commit, run again")
        for line in [x for x in lines if x.startswith("~ ")]:  # KI-404: what the Director let go, and what he should read
            print(f"  {line}")
        self.step("rules", "OK", f"DW rule changes since {rev} are named in the {version} section")

    def manual_steps(self):
        """5.0.0 C3W hook #2 (KI-040, L4 ruling): manual_step_scan.py on the pack of the checkout (README, docs/,
        templates/, tools/README.md, guard_rules.json); any hit (a step handed to the user) stops."""
        if not self.has("tools/manual_step_scan.py"):
            self.lost("tools/manual_step_scan.py")
            self.step("manual", "SKIP", "HEAD has no tools/manual_step_scan.py: no manual-step scan")
            return
        paths = [p for p in ("README.md", "README.en.md", "START.md", "docs", "templates", "tools/README.md", "tools/guard_rules.json")
                 if (self.repo / p).exists()]
        if not paths:  # the scan's own default would read the pack beside the tools folder, not this repo
            self.step("manual", "SKIP", "the checkout has none of README.md, docs/, templates/, tools/README.md")
            return
        proc = run([sys.executable, "-I", "-X", "utf8", str(HERE / "manual_step_scan.py"), *paths, "--summary"],
                   self.repo)
        lines = [l for l in (proc.stdout or "").splitlines() if l.strip()]
        verdict = next((l for l in reversed(lines) if l.startswith("MANUAL_SCAN:")), "")
        if verdict.startswith("MANUAL_SCAN: EMPTY"):  # 5.0.0 R-1: nothing scanned is said as such, not as OK
            self.step("manual", "SKIP", verdict)
            return
        if proc.returncode != 0 or not verdict.startswith("MANUAL_SCAN: OK"):
            for line in [l for l in lines if l.startswith("MANUAL_STEP ")][:40]:
                print(f"  - {line}")
            raise Stop(f"manual_step_scan: exit {proc.returncode}, {verdict or 'no MANUAL_SCAN line'}",
                       "let a tool or the agent do each step above instead of the user (P-06), commit, run again")
        self.step("manual", "OK", verdict)

    def scan(self):
        base = None if self.first_release else self.upstream
        span = "every commit of HEAD (first release)" if base is None else f"{self.upstream}..HEAD"
        problems, notes, files = scan(self.repo, base, "HEAD")
        for note in notes:
            print(f"  ~ {note}")
        if problems:
            for problem in problems[:40]:
                print(f"  - {problem}")
            if len(problems) > 40:
                print(f"  - ... and {len(problems) - 40} more")
            raise Stop(f"{len(problems)} item(s) must not go public ({span})",
                       "remove them from the commits (amend or a new commit that deletes them is not enough for "
                       "history: rewrite the unpushed commits), then run again")
        self.step("scan", "OK", f"{span}: {files} changed file(s), commits, authors: nothing private")

    def attribution(self):
        """5.0.0 C3L4 (KI-128): every commit going out says which AI tool made it - a trailer
        `Co-Authored-By: <tool> <address>` or `AI-Tool: <tool>`, or `AI-Tool: none` for a commit a person wrote alone.
        Binding from the commit that brought this step into the repo (its own tools/release.py) onwards; older commits
        and repos without such a commit are listed as WARN only, so history made before the rule never stops a
        release. Merge commits are not checked."""
        base = self.upstream if not self.first_release else None
        span = "every commit of HEAD (first release)" if base is None else f"{self.upstream}..HEAD"
        added = git(self.repo, "log", "--format=%H", "--reverse", "-S", "def attribution(self):", "HEAD", "--",
                    "tools/release.py").split()
        bound = set(git(self.repo, "rev-list", "--no-merges", "HEAD", "--not",
                        *git(self.repo, "rev-list", "--parents", "-n", "1", added[0]).split()[1:]).split()) if added else set()
        log = git(self.repo, "log", "--no-merges", "--format=%H%x1f%s%x1f%B%x1e", "HEAD" if base is None else f"{base}..HEAD")
        missing, older, total = [], [], 0
        for record in [r for r in log.split("\x1e") if r.strip()]:
            sha, subject, body = (record.strip("\n").split("\x1f") + ["", ""])[:3]
            total += 1
            if not ATTRIBUTION.search(body):
                (missing if sha in bound else older).append(f"{sha[:10]} {subject[:80]}")
        for line in older[:20]:
            print(f"  ~ WARN no AI tool named (before this rule): {line}")
        if missing:
            for line in missing[:40]:
                print(f"  - NO_AI_TOOL {line}")
            raise Stop(f"{len(missing)} commit(s) name no AI tool ({span})",
                       "add a trailer to each of those unpushed commits: `Co-Authored-By: <tool> <address>` or "
                       "`AI-Tool: <tool>`; a commit a person wrote alone gets `AI-Tool: none` (the last one: git commit "
                       "--amend --trailer \"AI-Tool: ...\"; older ones: git rebase <upstream> -x \"git commit --amend "
                       "--no-edit --trailer 'AI-Tool: ...'\"), then run again")
        self.step("attribution", "OK", f"{span}: {total - len(older)} of {total} commit(s) name an AI tool"
                  + (f"; {len(older)} from before this rule: WARN only" if older else ""))

    def privacy(self):
        """3.0.0 privacy ruling: the whole tree of HEAD (privacy_scan.py), not only base..HEAD; any hit stops."""
        module = privacy_module()
        try:
            hits, files, binary = module.scan(self.repo, "HEAD")
        except module.Invalid as error:
            raise Stop(f"privacy_scan cannot run: {error}",
                       "fix it (every entry of tools/privacy_allow.txt needs `<rule>: <regex> | <reason>`), commit, "
                       "run again")
        if hits:
            for rule, name, number, shown in hits[:40]:
                print(f"  - HIT {rule} {name}:{number} {shown}")
            if len(hits) > 40:
                print(f"  - ... and {len(hits) - 40} more")
            raise Stop(f"privacy_scan: {len(hits)} hit(s) in the files of HEAD",
                       "replace them (a workspace path is written <WS>); only a public name of this series or a test "
                       "mail domain may get an allow entry with its reason in tools/privacy_allow.txt; commit, run again")
        self.step("privacy", "OK", f"privacy_scan: {files} file(s) of HEAD, nothing private ({binary} binary skipped)")

    def lang(self, config_path=None):
        """4.0.0 (P-LANG): the rule pack's own docs/*.md and templates/*.md of HEAD in its language (lang_check.py;
        the config's `language`, else zh-Hant-TW). Only WARN lines, never a stop."""
        spec = importlib.util.spec_from_file_location("dw_lang_check", HERE / "lang_check.py")
        module = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(module)
        settings = None
        if config_path:
            settings = module.load_config(config_path)[0]
        settings = settings or module.default_settings()
        names = [n for n in git(self.repo, "ls-tree", "-r", "--name-only", "HEAD", "--", "docs", "templates").splitlines()
                 if n.endswith(".md")]
        drifted = []
        for name in names:
            shown = run(["git", "show", f"HEAD:{name}"], self.repo)
            if shown.returncode != 0:
                continue
            result = module.analyze(shown.stdout, settings)
            if result.get("drift"):
                drifted.append(name)
                for line in result["lines"]:
                    if line.startswith("~ WARN "):
                        print(f"  ~ {name}: {line[2:]}")
        detail = (f"{len(names)} file(s) of docs/ and templates/ checked against {settings['user']}"
                  + "; never stops")
        self.step("lang", "WARN" if drifted else "OK", (f"{len(drifted)} file(s) not in {settings['label']}; "
                                                         if drifted else "") + detail)

    def plain(self, config_path=None):
        """4.0.0 (P-PLAIN): plain-words reminders on the PO version of the release notes. Only WARN lines, never a stop."""
        spec = importlib.util.spec_from_file_location("dw_lang_check", HERE / "lang_check.py")
        module = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(module)
        settings = (module.load_config(config_path)[0] if config_path else None) or module.default_settings()
        notes = module.plain_notes(self.notes or "", settings, "CHANGELOG.md", glossary_from=self.repo)
        if not module.po_part(self.notes or "").strip():
            self.step("plain", "WARN", "the CHANGELOG section has no 「PO 版」 part (a heading with PO 版 or 給 PO): write one first, for a reader who does not program; never stops")
            return
        for note in notes:
            print(f"  ~ {note[len('WARN '):]}")
        self.step("plain", "WARN" if notes else "OK", f"{len(notes)} plain-words reminder(s) on the PO version of the "
                  "release notes (lang_check.py --plain); never stops")

    def requests(self, config_path=None):
        """6.0.0 (KI-342, KI-347): request_ledger.py on the project, against the commit that goes out. What the user asked for or somebody
        put off and has no result stops the version he gets; a test version is told."""
        final = not common.test_version(self.releasing or "")
        spec = importlib.util.spec_from_file_location("dw_request_ledger", HERE / "request_ledger.py")
        module = importlib.util.module_from_spec(spec)
        try:
            spec.loader.exec_module(module)
            if not (self.director / "REQUESTS.md").is_file() and (not self.director.is_dir() or module.scope.fresh(self.director)):
                self.step("requests", "SKIP", f"no {self.director.name}/REQUESTS.md and no work handed out there")
                return
            config = config_path or self.director / "director_work.json"
            found = module.look(self.director, config if pathlib.Path(config).is_file() else None, self.repo, self.target,
                                run=final, prove=final)  # KI-465: the checks run on the commit that goes out, for the version the user gets
        except Exception as error:  # noqa: BLE001 - said; what was not looked at is no pass
            if final:
                raise Stop(f"what the user asked for was not checked ({type(error).__name__}: {error})",
                           f"run python -I tools/request_ledger.py check --director \"{self.director}\" and fix what it says")
            self.step("requests", "WARN", f"not checked ({type(error).__name__}: {error})")
            return
        for line in found["lines"] + found["scope"]:
            print(f"  ~ {line}")
        spec = importlib.util.spec_from_file_location("dw_release_gate", HERE / "gate_check.py")
        gate = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(gate)
        older = bool(found["stops"]) and not gate.unread_blocks(self.director)  # no order for DW 6 yet: told, as gate_check.py tells it
        if final and found["stops"] and not older:
            raise Stop(f"requests or put-off work with no result: {', '.join(found['stops'])}",
                       "give each a result (done and what shows it / not done and why / who and the version, order or day that wakes it), or "
                       "release a test version (1.2.0-beta.1)")
        now, before, kept = module.said_again_times(self.director, self.repo, getattr(self, "tag", None))  # 6.1.0 (KI-542): so that he sees whether it gets less
        if kept and getattr(self, "notes", None) and "重講" not in self.notes:
            self.notes = self.notes.rstrip() + f"\n\n使用者重講同一件事的次數：這一版 {now} 次，上一版 {before} 次。\n"
        self.step("requests", "WARN" if found["warnings"] else "OK", f"{found['rows']} request(s) of the user, {found['warnings']} "
                  f"kind(s) of open point against {self.target[:12]}")

    def delivery(self):
        """3.0.0 B3 (C2 hard line, from cdx_release): the commit about to be pushed is the delivered, verified one."""
        record = self.director / "evidence" / "DELIVERY.json"
        if not record.is_file():
            self.step("delivery", "SKIP", f"no {self.director.name}/evidence/DELIVERY.json: no delivery record binds "
                      "this release")
            return
        command = [sys.executable, "-I", "-X", "utf8", str(HERE / "delivery.py"), "check", "--director",
                   str(self.director), "--repo", str(self.repo), "--delivered", self.target]
        try:
            proc = subprocess.run(command, cwd=str(self.repo), capture_output=True, text=True, encoding="utf-8",
                                  errors="replace", timeout=DELIVERY_TIMEOUT)
            code, lines = proc.returncode, [l for l in (proc.stdout or "").splitlines() if l.strip()]
        except (OSError, subprocess.TimeoutExpired) as error:
            code, lines = None, [f"{type(error).__name__}: {error}"]
        verdict = lines[-1] if lines else ""
        if code != 0 or not verdict.startswith("DELIVERY_CHECK: PASS"):
            for line in lines[:-1][:40]:
                print(f"  - {line}")
            raise Stop(f"delivery check: exit {'none' if code is None else code}, {verdict or 'no DELIVERY_CHECK line'}",
                       f"push only the delivered, verified commit: release from it, or verify {self.target[:12]} "
                       "(gate verdict, delivery.py record, judgments) and run again")
        self.step("delivery", "OK", f"{verdict}; {self.target[:12]} is the delivered commit")

    def push(self):
        head = self.target or self.head()
        if self.head() != head:  # 3.0.0 B3: what the checks saw is what goes out
            raise Stop(f"HEAD moved during the checks: it is {self.head()[:10]}, the checks ran on {head[:10]}",
                       "run release.py again: the new commit has not been checked")
        remote_sha = self.remote_branch_sha()
        if self.first_release and remote_sha not in (None, head):  # 5.0.0 (KI-091): created by someone meanwhile
            raise Stop(f"the remote {self.branch} appeared after verification at {remote_sha[:10]}; the checks saw none",
                       "run release.py again without --first-release; never --force")
        if self.verified_remote and remote_sha not in (self.verified_remote, head):
            raise Stop(f"the remote {self.branch} moved after verification: ls-remote is "
                       f"{(remote_sha or 'nothing')[:10]}, the checks saw {self.verified_remote[:10]}",
                       "run release.py again (it fetches, checks and scans the new range); never --force")
        if remote_sha == head:
            self.step("push", "SKIP", f"{self.remote} {self.branch} is already {head[:10]}")
            return
        if not self.execute:
            self.planned.append(f"git push {self.remote} {head[:12]}:refs/heads/{self.branch}  (the checked commit, "
                                f"HEAD; fast-forward, no --force)")
            return
        proc = git(self.repo, "push", self.remote, f"{head}:refs/heads/{self.branch}", check=False)
        if proc.returncode != 0:
            raise Stop(f"push rejected: {(proc.stderr or proc.stdout).strip()[-300:]}",
                       "someone pushed meanwhile: run release.py again (it fetches and compares again); never --force")
        if self.remote_branch_sha() != head:
            raise Stop(f"after the push ls-remote {self.branch} is {self.remote_branch_sha()}, not {head}",
                       "look at the remote by hand before going on")
        self.step("push", "OK", f"ls-remote {self.branch} = {head}")

    def rehearse(self, version):
        """6.0.0 (KI-502): the steps that change something outside, gone through without changing it: what can stop one of them stops here."""
        keep, self.execute, self.rehearsing, self.planned = self.planned, False, True, []
        try:
            with contextlib.redirect_stdout(io.StringIO()):
                for step in (self.push, lambda: self.tag_step(version), lambda: self.release_step(version), lambda: self.describe_step(version)):
                    step()
        finally:
            self.execute, self.rehearsing, self.planned = True, False, keep

    def remote_branch_sha(self):
        out = git(self.repo, "ls-remote", self.remote, f"refs/heads/{self.branch}")
        return out.split("\t")[0] if out else None

    def still_target(self, before):
        """3.0.0 B3 (from cdx_release): with --execute, the remote branch is still the checked commit."""
        if self.execute and self.target and self.remote_branch_sha() != self.target:
            raise Stop(f"the remote {self.branch} changed before the {before}: ls-remote is "
                       f"{(self.remote_branch_sha() or 'nothing')[:10]}, not {self.target[:10]}",
                       f"look at the remote by hand; tag and release only the checked commit")

    def tag_step(self, version):
        head = self.target or self.head()
        if self.tag_done:
            self.step("tag", "SKIP", f"{self.tag} is already on the remote at HEAD")
            return
        message = self.config["tag_message"].format(version=version)
        local = git(self.repo, "rev-parse", "-q", "--verify", f"refs/tags/{self.tag}^{{commit}}", check=False)
        if local.returncode == 0 and local.stdout.strip() != head:
            raise Stop(f"a local tag {self.tag} points at {local.stdout.strip()[:10]}, not the checked commit {head[:10]}",
                       f"look at it (git show {self.tag}); delete the local one only if it is a mistake")
        named = run(["git", "var", "GIT_COMMITTER_IDENT"], self.repo)
        if local.returncode != 0 and named.returncode != 0:  # 6.0.0 (KI-500): the branch was public before git said so
            raise Stop("git has no name and email here, and the tag needs them", "git config user.name and git config user.email in this repo, run again")
        if not self.execute:
            self.planned.append(f"git tag -a {self.tag} -m {message!r} {head[:10]}; git push {self.remote} refs/tags/{self.tag}")
            return
        if local.returncode != 0:
            git(self.repo, "tag", "-a", self.tag, "-m", message, head)
        proc = git(self.repo, "push", self.remote, f"refs/tags/{self.tag}", check=False)
        if proc.returncode != 0:
            raise Stop(f"tag push failed: {(proc.stderr or proc.stdout).strip()[-300:]}", "run again; never --force")
        peeled = git(self.repo, "ls-remote", "--tags", self.remote, f"refs/tags/{self.tag}^{{}}")
        if not peeled or peeled.split("\t")[0] != head:
            raise Stop(f"ls-remote does not show {self.tag} peeled to {head[:10]}: {peeled or 'nothing'}",
                       "look at the remote tags by hand")
        self.step("tag", "OK", f"{self.tag}^{{}} = {head}")

    def release_step(self, version):
        repo_name = self.config["gh_repo"] or gh_repo_from_url(git(self.repo, "remote", "get-url", self.remote))
        title = self.config["title"].format(version=version)
        gh = shutil.which("gh")
        kind = ["--prerelease"] if common.test_version(version) else ["--latest"]  # 6.0.0: a test version is never the latest one
        if not self.execute and not self.rehearsing and not (repo_name and gh):
            self.planned.append(f"gh release create {self.tag} -R {repo_name or '<owner/name: set release.gh_repo>'} "
                                f"--title {title!r} --notes-file <CHANGELOG section> {kind[0]} --verify-tag"
                                + ("" if gh else "  (gh is not on PATH: --execute will stop here)"))
            return
        if not repo_name:
            raise Stop("cannot tell the GitHub repository from the remote URL", "set \"release\": {\"gh_repo\": ...}")
        if not gh:
            raise Stop("gh (GitHub CLI) is not on PATH", "install gh and gh auth login, then run again")
        view = run([gh, "release", "view", self.tag, "-R", repo_name, "--json", "url,tagName,isDraft"], self.repo)
        if view.returncode == 0:
            self.step("release", "SKIP", f"already there: {json.loads(view.stdout).get('url')}")
            return
        if not self.execute:
            self.planned.append(f"gh release create {self.tag} -R {repo_name} --title {title!r} --notes-file <CHANGELOG "
                                f"section, {len(self.notes.splitlines())} lines> {kind[0]} --verify-tag")
            return
        with tempfile.NamedTemporaryFile("w", suffix=".md", delete=False, encoding="utf-8") as handle:
            handle.write(self.notes)
            notes_file = handle.name
        try:
            proc = run([gh, "release", "create", self.tag, "-R", repo_name, "--title", title, "--notes-file", notes_file,
                        *kind, "--verify-tag"], self.repo)
        finally:
            os.unlink(notes_file)
        if proc.returncode != 0:
            raise Stop(f"gh release create failed: {(proc.stderr or proc.stdout).strip()[-300:]}",
                       "fix the cause (gh auth status, tag on the remote) and run again; branch and tag are kept")
        view = run([gh, "release", "view", self.tag, "-R", repo_name, "--json", "url,tagName,isDraft"], self.repo)
        if view.returncode != 0:
            raise Stop("gh release view cannot see the new release", f"look at https://github.com/{repo_name}/releases")
        data = json.loads(view.stdout)
        self.step("release", "OK", f"{data.get('url')} (draft={data.get('isDraft')})")

    def describe_step(self, version):
        """3.0.0 B5 (from dshdw 2.4.0-ds.6): the repository description shows the released version."""
        if common.test_version(version):
            self.step("describe", "SKIP", f"{version} is a test version: the description keeps the version users get")
            return
        repo_name = self.config["gh_repo"] or gh_repo_from_url(git(self.repo, "remote", "get-url", self.remote))
        gh = shutil.which("gh")
        if not gh:  # the Director's decision: no gh here is SKIP, never a stop after the release
            if self.execute:
                self.step("describe", "SKIP", f"gh is not on PATH; put {version} in the repository description by hand")
            else:
                self.planned.append(f"gh repo edit {repo_name or '<owner/name>'} --description <version -> {version}>"
                                    "  (gh is not on PATH: SKIP, by hand)")
            return
        if not repo_name:
            if not self.execute:
                self.planned.append(f"gh repo edit <owner/name> --description <version -> {version}>")
                return
            raise Stop("cannot update the repository description: cannot tell the GitHub repository from the remote URL",
                       f"set \"release\": {{\"gh_repo\": ...}}, or put {version} in the description by hand")
        view = run([gh, "repo", "view", repo_name, "--json", "description"], self.repo)
        if view.returncode != 0:
            raise Stop(f"gh repo view failed: {(view.stderr or view.stdout).strip()[-300:]}",
                       f"check gh auth status, or put {version} in the description by hand")
        current = json.loads(view.stdout).get("description") or ""
        wanted = described(current, version)
        if wanted is None:
            self.step("describe", "SKIP", f"the description names no version; add {version} by hand if it should")
            return
        if wanted == current:
            self.step("describe", "SKIP", f"the description already says {version}")
            return
        if not self.execute:
            self.planned.append(f"gh repo edit {repo_name} --description {wanted!r}  (was {current!r})")
            return
        proc = run([gh, "repo", "edit", repo_name, "--description", wanted], self.repo)
        if proc.returncode != 0:
            raise Stop(f"gh repo edit failed: {(proc.stderr or proc.stdout).strip()[-300:]}",
                       f"put {version} in the description by hand; branch, tag and release are kept")
        after = run([gh, "repo", "view", repo_name, "--json", "description"], self.repo)
        shown = json.loads(after.stdout).get("description") if after.returncode == 0 else None
        if shown != wanted:
            raise Stop(f"after gh repo edit the description is {shown!r}, not {wanted!r}", "look at the repository page")
        self.step("describe", "OK", repr(wanted))


def main(argv=None):
    common.use_work_temp()
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--repo", default=".", help="the repository to release (default: current folder)")
    ap.add_argument("--config", help="director_work.json with an optional \"release\" object")
    ap.add_argument("--version", help="the version to release (default: the VERSION file)")
    ap.add_argument("--merge", action="store_true", help="when HEAD and the remote branch diverged, merge into release/<version>")
    ap.add_argument("--execute", action="store_true", help="change the remote (default: dry run)")
    ap.add_argument("--tests-here", action="store_true", help="6.0.0 (KI-502): when GitHub shows no green round of this commit, run the self-test and the new tests "
                                                               "3 times on this computer (it can take hours); without it the release stops there")
    ap.add_argument("--first-release", action="store_true",
                    help="5.0.0: the remote has no such branch yet; the push creates it and every commit of HEAD is "
                         "scanned (without it a missing remote branch stops)")
    ap.add_argument("--director", help="the DIRECTOR folder whose evidence/DELIVERY.json binds the release "
                                       "(default: <repo>/DIRECTOR, or \"director\" in the config)")
    ap.add_argument("--decisions", action="append", default=[], metavar="FILE",
                    help="5.0.0 C4B T1: a decision file (RULING_410_PLAN.md): a 不做 / 延後 ledger row whose decision "
                         "is 有效 there does not stop the ledger step (default: \"decisions\" in the config)")
    ap.add_argument("--ledger-repo", action="append", default=[], metavar="LAYER=DIR",
                    help="5.0.0 C4B T2: a variant checkout the ledger step looks evidence up in (repeatable; default: "
                         "\"ledger_repos\" in the config)")
    ap.add_argument("--ledger-registry", metavar="FILE",
                    help="5.0.0 C4B T2: a REGRESSIONS.json whose test names the ledger step counts as found")
    ap.add_argument("--ledger", help="5.0.0: the known-issues ledger (default: \"ledger\" in the config, else "
                                     "<director>/KNOWN_ISSUES.md); no ledger: the ledger step is SKIP, or stops in a repo that ships known_issues_check.py (KI-423)")
    ap.add_argument("--reason", help="4.0.0 R-07: why this release cannot wait for the milestone; needed once "
                                     "release_cadence.per_day_warn (default 2) version tags were made today")
    ap.add_argument("--today", help=argparse.SUPPRESS)  # tests: the day whose release tags are counted (4.0.0 R-07)
    ap.add_argument("--release-day", help=argparse.SUPPRESS)  # tests: the release day of the heading date (KI-195)
    sys.stdout.reconfigure(encoding="utf-8")  # before parse_args: --help has non-ASCII text (test_help_any_console_230)
    a = ap.parse_args(argv)
    repo = pathlib.Path(a.repo).resolve()
    try:
        config = load_config(a.config)
    except (OSError, ValueError) as error:
        print(f"RELEASE: NOT_RUN config: {error}")
        return 2
    if run(["git", "rev-parse", "--git-dir"], repo).returncode != 0:
        print(f"RELEASE: NOT_RUN {repo} is not a git repository")
        return 2
    job = Release(repo, config, a.execute, a.merge, a.version, a.director, a.first_release)
    job.today = a.release_day
    job.tests_here = a.tests_here
    job.decisions = a.decisions  # 5.0.0 C4B T1
    job.ledger_repo_args, job.ledger_registry_arg = a.ledger_repo, a.ledger_registry  # 5.0.0 C4B T2
    mode = "EXECUTE" if a.execute else "DRY_RUN"
    print(f"RELEASE {mode} repo={repo} remote={job.remote} branch={job.branch}")
    try:
        job.fetch()
        job.check_worktree()
        state = job.state()
        job.pin()
        version = job.releasing = job.check_version()
        job.ledger(version, a.ledger)  # 5.0.0 (KI-001, KI-006)
        cadence_step(job, a.config, a.reason, a.today)  # 4.0.0 R-07
        job.readme()
        job.size()  # 5.0.0 C3L4 (KI-170)
        job.rule_changes(version)  # 5.0.0 C3W hook #2 (KI-161)
        job.manual_steps()  # 5.0.0 C3W hook #2 (KI-040)
        job.regress(version)  # 5.0.0 C2W (KI-004)
        job.selftest()  # 6.0.0 (KI-502): after regress, which can stop at once; this takes its time
        job.scan()
        job.attribution()  # 5.0.0 C3L4 (KI-128)
        job.privacy()
        job.lang(a.config)  # 4.0.0 (P-LANG): WARN only
        if not a.execute:
            job.plain(a.config)  # 4.0.0 (P-PLAIN): WARN only, dry run
        job.requests(a.config)  # 6.0.0 (KI-342, KI-347)
        job.delivery()
        if state == "diverged" and not a.execute:
            job.planned.insert(0, f"git switch -c release/{version} {job.upstream}; git merge --no-ff <current branch>")
            job.planned.append(f"git push {job.remote} HEAD:refs/heads/{job.branch}  (the merge, fast-forward)")
            job.planned.append(f"git tag -a {job.tag} on the merge; git push {job.remote} refs/tags/{job.tag}")
            job.planned.append(f"gh release create {job.tag} --verify-tag {'--prerelease' if common.test_version(version) else '--latest'}")
            job.planned.append(f"gh repo edit --description <version -> {version}>")
        else:
            if a.execute:
                job.rehearse(version)
            job.push()
            job.still_target("tag")
            job.tag_step(version)
            job.still_target("release")
            job.release_step(version)
            job.describe_step(version)
    except Stop as stop:
        print(f"STEP FAIL: {stop}\nNEXT: {stop.next_step}\nRELEASE: FAIL")
        return 1
    except RuntimeError as error:
        print(f"STEP FAIL: {error}\nNEXT: read the git message above and run again\nRELEASE: FAIL")
        return 1
    if not a.execute:
        for line in job.planned:
            print(f"PLAN {line}")
        print(f"RELEASE: DRY_RUN {len(job.planned)} remote step(s) planned; run with --execute to do them")
        return 0
    for line in check_at_lines(f"release-v{version}"):  # 5.0.0 C3W (L5, KI-176): review a release after 24 h and 7 d
        print(f"LOG {line}  (write into DIRECTOR_LOG.md; CHECKED release-v{version} after the review)")
    print(f"RELEASE: DONE v{version} at {job.head()}")
    return 0


def check_at_lines(item):
    """rule_hints.check_at_lines of this install (empty when it is not there or fails: the release is done)."""
    try:
        import importlib.util  # noqa: PLC0415
        spec = importlib.util.spec_from_file_location("dw_rule_hints_release",
                                                      pathlib.Path(__file__).with_name("rule_hints.py"))
        module = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(module)
        return module.check_at_lines(item)
    except Exception:  # noqa: BLE001
        return []


# 4.0.0 R-07 (PO DW4): releases go out by milestone (the order's `RELEASE: milestone | hotfix | none`). Every release
# starts CI, so many releases a day pile up CI time and failures. After `release_cadence.per_day_warn` (config, default
# 2) version tags created today, the next release prints `~ WARN RELEASE_CADENCE`, and --execute stops unless --reason
# says why (the director writes the same reason in DIRECTOR_LOG); a dry run prints `STEP cadence: PLAN` and goes on.
# A rerun of a release already tagged at HEAD is not counted.
CADENCE_DEFAULT = 2


def cadence_limit(config_path):
    """release_cadence.per_day_warn from the config (4.0.0 R-07); a bad value stops (Stop), never a silent default."""
    if not config_path:
        return CADENCE_DEFAULT
    try:
        data = json.loads(pathlib.Path(config_path).read_text(encoding="utf-8-sig"))
    except (OSError, ValueError) as error:
        raise Stop(f"release_cadence: cannot read {config_path}: {error}", "fix the config file")
    block = data.get("release_cadence", {}) if isinstance(data, dict) else {}
    value = block.get("per_day_warn", CADENCE_DEFAULT) if isinstance(block, dict) else None
    if not isinstance(value, int) or isinstance(value, bool) or value < 1:
        raise Stop(f"release_cadence.per_day_warn: a whole number of at least 1, got {value!r}",
                   "fix \"release_cadence\": {\"per_day_warn\": 2} in the config")
    return value


def tags_on(repo, day, skip=()):
    """Version tags (<major>.<minor>.<patch>[-<label>.<n>]) of this clone created on `day`, local date: the tagger
    date of an annotated tag, the commit date of a lightweight one. After the fetch step the remote's tags are here."""
    import datetime
    out = []
    for line in git(repo, "for-each-ref", "refs/tags", "--format=%(refname:short)\t%(creatordate:unix)").splitlines():
        name, _, stamp = line.partition("\t")
        if name in skip or not version_key(name) or not stamp.strip().isdigit():
            continue
        if datetime.date.fromtimestamp(int(stamp)) == day:
            out.append(name)
    return sorted(out, key=version_key)


def cadence_step(job, config_path, reason, today=None):
    """4.0.0 R-07 (PO DW4): with the default limit 2, the third release of one day needs --reason, else it stops."""
    import datetime
    if job.tag_done:
        job.step("cadence", "SKIP", f"{job.tag} is already at HEAD (rerun, not a new release)")
        return
    limit = cadence_limit(config_path)
    day = datetime.date.fromisoformat(today) if today else datetime.date.today()
    done = tags_on(job.repo, day, skip=(job.tag,))
    if len(done) < limit:
        job.step("cadence", "OK", f"{len(done)} release tag(s) on {day}, {limit} a day need no reason")
        return
    print(f"~ WARN RELEASE_CADENCE {len(done)} release tag(s) on {day} already ({', '.join(done)}); "
          f"{job.tag} would be release {len(done) + 1} of the day")
    why = (reason or "").strip()
    if not why and not job.execute:  # a dry run is a rehearsal, not a release: it says what --execute will do
        job.step("cadence", "PLAN", f"--execute stops here without --reason (release {len(done) + 1} of {day}, "
                 f"limit {limit} a day)")
        return
    if not why:
        raise Stop(f"RELEASE_CADENCE: release {len(done) + 1} of {day} needs a reason (limit {limit} a day, "
                   "release_cadence.per_day_warn); releases go out by milestone (RELEASE: milestone | hotfix | none)",
                   "wait for the milestone, or write why in DIRECTOR_LOG.md and run again with --reason \"<why>\"")
    job.step("cadence", "OK", f"release {len(done) + 1} of {day}, reason: {why[:200]} (write it in DIRECTOR_LOG.md too)")


if __name__ == "__main__":
    spec = importlib.util.spec_from_file_location("dw_release_runtime", HERE / "_runtime.py")
    runtime = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(runtime)
    sys.exit(runtime.within(main))

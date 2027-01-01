"""Check the format of a RESUME_STATE, work order, task report or gate verdict, so a rule fails in a script instead of
relying on the model remembering it.

Prints OK / FAIL per file with one line per problem; exit 1 when anything fails. Only reads, except `--snapshot`,
which writes one snapshot file.
Passing means the file follows the format and the rules below. It does not mean the work is correct: reviewing the
evidence and the product is still the Director's job (docs/02, docs/07).

  --resume   the four header lines come first, in order, filled in; UPDATED holds a date.
             2.2.2 (shadow): a file over resume.max_bytes (default 20480) or with a line over resume.max_line_bytes
             (default 4096) gets `~ shadow: RESUME_SIZE <bytes> ... ~<tokens> tokens, longest line <n>: <bytes>`; the
             exit code stays the same, --strict makes it fail. The limits come from --config director_work.json, else
             a director_work.json beside the file, else the defaults (memory_size_check.py holds the rule)
  --order    required fields filled in; SCOPE / FORBIDDEN are concrete path lists; acceptance rows are concrete;
             an optional `CHECKS:` list holds one `- AC-n: ["program", "arg"]` line (JSON array of strings) per AUTO
             criterion: the check the Director approves, locked by the dispatch hash. A Strict order with an AUTO
             criterion and no check is noted. An optional `REQUIRED_CHANGES:` list (globs the work must change, read
             by scope_check.py) must lie inside SCOPE and outside FORBIDDEN, or the order cannot be done.
             2.2.2: BASE_REF freshness. The BASE_REF commit is compared with its remote branch after a git fetch in
             --repo (default: the order's folder): a commit that is missing or behind prints `~ WARN BASE_REF ...`,
             --strict-base makes it fail. A fetch that fails, or a folder that is not a git checkout, says it did not
             compare (never a silent pass). Switches: "base_ref" {"check", "fetch", "strict"} in --config, else the
             director_work.json in the order's folder or the one above it
             4.0.0 (P-RESEARCH, R-04): `RESEARCH_CLASS = ROUTINE | NEEDS_RESEARCH` (missing reads as NEEDS_RESEARCH).
             A NEEDS_RESEARCH order needs its C0 survey: a `## C0` section, or `PRIOR_ART = <file>` (relative to the
             order, from templates/PRIOR_ART.md), with at least 3 candidate rows: `✗ NO_PRIOR_ART` /
             `✗ PRIOR_ART_TOO_THIN`. They fail an order with `DW_RULES = 4.0.0` (or later) and, with --strict, any
             order; an order without DW_RULES (written before 4.0.0) gets `~ WARN` instead, until a `DW4_GRACE_END` line
             in DIRECTOR_LOG.md (5.0.0 KI-129): then it fails `✗ DW_RULES_MISSING` (fix: prior_art_check.py add-header).
             5.0.0 (S8, KI-155): these checks live in tools/prior_art_check.py (also `prior_art_check.py check`); one
             candidate at least has an outside http(s) link (`✗ C0_NO_EXTERNAL`), or the C0 says `C0: NONE_FOUND` with
             its search log or `C0: N/A <reason>`; 授權 is needed only for an adopted / recommended candidate. Empty fields, a 判定 outside
             the vocabulary and a C0 that adopts nothing without `BORROWED_FROM:` are notes (with --strict: problems).
             A ROUTINE order whose SCOPE names files that are not there yet gets `~ WARN RESEARCH_CLASS_SUSPECT`.
             4.0.0 G-21 (a warning only): when DECISION_REGISTER.md (in the order's folder or one of the two above
             it) has rows marked 原則, `PRINCIPLE_CHECK = ...` must name each: `~ WARN PRINCIPLE_CHECK_MISSING`.
  --report   required fields filled in; RESULT in the vocabulary; PASS is refused with NOT_RUN tests or a scope violation.
             4.0.0 B7 (N13, BREAKING): RESULT PASS also needs real output: a file the report names that exists (from
             the report's folder or the current folder: a log, an evidence record, a screenshot) or a ``` block of
             command output (a block holding the report's own RESULT line does not count). Neither: ERROR
             `RESULT PASS with no real output`. Paged content (L-400-02): a PASS report that shows a page that is not
             the last (`has_more: true`, a non-empty `next_cursor` / `next_offset` / `next_page`, `page 1 of 3`,
             `第 1 頁／共 3 頁`) and no `PAGES: n/n` line is an ERROR too.
  --test-request
             every field of templates/TEST_REQUEST.md filled; BUILD_GB, CACHE_GB and WRITE_GB in GiB, not GB;
             CAPTURE `<sets> x <images> x <MiB> = <GiB>` (or NONE) adds up; WRITE_GB covers BUILD_GB + CAPTURE +
             CACHE_GB (L-030, L-031); DURATION `<sets> x <measured minutes per set, timeouts included> = <minutes>`
             adds up and fits the limit on the TEST REQUEST line (L-033)
  --verdict  verdict and next step in the vocabulary; status split by aspect; stop state written. With --match, the
             verdict's `ORDER: <file> REVISION n` line must name a matched order at its REVISION; with --candidate, its
             `CANDIDATE_HEAD:` must be that commit (exactly for Strict). A missing line fails Strict and is noted otherwise
  --match REPORT ORDER
             the report's ACCEPTANCE table against the order, one row per AC: no AC missing or added; each status
             allowed for its type (a worker cannot write PASS on a REVIEW or PO criterion); PASS needs evidence;
             RESULT PASS with no FAIL / BLOCKED / UNVERIFIED row; ORDER_SHA256 equals the order's hash now.
             Either table fails on a duplicate AC row, a duplicate column name or a row whose cell count differs
             from the header's; a `|` inside backticks or written `\\|` does not split a cell
  --evidence-dir DIR
             with --match: an AUTO row marked PASS must name in 證據 an evidence_record.py file (.json) in DIR whose
             command exited 0, with no artifact missing, recorded at the HEAD the report names. A file without the
             record's fields and types (schema, label, command, cwd, started, finished, exit_code, timed_out, git,
             artifacts) is not evidence; one without `schema` is read as legacy. A legacy record, a record without
             git HEAD, uncommitted changes or a label naming another AC fail a Strict order and are noted otherwise.
             The report's HEAD must be 7 to 40 hex digits: Strict fails, Standard and --report note it. When the order
             has CHECKS, a record's command must be the approved one for its AC: Strict fails, Standard notes it.
             A record's `order` field (`evidence_record.py run --order`) must name this order at its REVISION and
             hash, unless --dispatch-log has the whole line `EVIDENCE_EQUIVALENT <WO-ID> rev=<old> sha=<old hash>
             to rev=<new>` (read like a DISPATCH line). A record without one gets a WARN at REVISION 1; from
             REVISION 2 it fails Strict and is noted otherwise.
             The records are read, not rerun: only `evidence_record.py verify --rerun --order ...` runs a check again
  --dispatch-log LOG
             with --match: the order's hash now must equal the one the Director logged at dispatch, as a line
             `DISPATCH <WO-ID> rev=<n> sha=<64 hex>` in LOG (the last line for an order wins; the ID is the order's
             title or file name), and rev must be the order's REVISION. The line is the whole line, optionally after
             a `<date> |` column and before a `| <basis>` column; a DISPATCH quoted in a note, indented, after `>` or
             inside a ``` / ~~~ fence is not one. No line for the order fails in every governance mode. The title's
             ID and the file name's ID must agree, and the report's ORDER line must name this order.
             Without this flag the hash is only compared with the order as it is now, which a worker can rewrite.
  --candidate SHA
             with --match or --verdict: the commit under review, 40 hex digits, which the Director reads with
             `git rev-parse <worker branch>`. The report's HEAD must be it (a prefix is enough outside Strict) and every
             evidence record must be recorded at it (exactly for Strict).
  Strict binds the review to one commit: a Strict --match fails without --candidate, without --dispatch-log, without
             --evidence-dir when an AUTO row is PASS, or when the report's HEAD is not all 40 hex digits.
             The report's `ORDER: <file> REVISION n` line must name the order's REVISION; without a revision Strict
             fails and Standard notes it.
  --report-skeleton ORDER [--repo DIR] [--evidence-dir DIR] [--out FILE]
             3.0.0 B8 (from dshdw 2.2.2-ds.3): print a TASK REPORT for ORDER with what the order fixes filled in
             (TASK_ID, worker, MODEL (EFFORT), BASE, ORDER line, ORDER_SHA256, the WORKTREE line, one ACCEPTANCE row
             per AC with the statuses its type allows) and `<...>` for the rest, then the commands that finish the
             job: evidence_record.py run per CHECKS line, scope_check.py --candidate, --match. --out writes the
             skeleton to a new file (an existing one is refused) and prints only the commands. An unfilled
             skeleton fails --report (placeholder left).
             5.0.0 KI-216: it also writes PO_ACCEPTANCE, RESEARCH (N/A for a ROUTINE order, the C0 section or the
             PRIOR_ART file when the order has one), REFERENCES_TRIED, BLOCKED_BY_GUARD and REVIEW_PACK; one of these
             still holding the skeleton's own placeholder fails --report (NONE or N/A answers it). The template
             fields written only when they apply are named in a note before the commands.
  --hash FILE  print the SHA-256 that ORDER_SHA256 compares (line endings counted as LF) and the DISPATCH line to log.
             3.0.0 (R6, hard line): for a work order the DISPATCH line comes only when tools/spec_gate.py passes for
             its brief (--brief, else BRIEF.md in the order's folder, its DIRECTOR/, or above an orders/ folder); else
             `FAIL SPEC_GATE`, exit 1 (5.1.0, KI-313: one `SPEC_GATE: OFF` line when the user switched the gate off)
  --preflight REPORT ORDER
             before moving a review made with an older version to this one: list, one `LACKS` line each, what the
             report, order, evidence and dispatch log lack for a Strict review now (a HEAD that is not 40 hex digits, a
             report ORDER line without REVISION, an order without a DISPATCH line for its REVISION, AUTO criteria
             without CHECKS, evidence records without a supported schema, a full git HEAD or `git.dirty` false).
             With --repo, a short HEAD is resolved there to the full commit (when it is unique). Takes
             --evidence-dir and --dispatch-log; what they would show is NOT_CHECKED without them. Exit 1 when
             anything is lacking. Only reads, like every check here.

2.1 (shadow: these only add `~` notes and never change the exit code; an order without the new fields passes as before):
  --brief BRIEF.md
             alone: print the brief's `BRIEF_REVISION = n` and `BRIEF_FINGERPRINTS_V1 = {"B-2": "<sha256>"}` lines for an
             order to pin. A row's fingerprint is sha256 of UTF-8 `brief-row-v1\n` + the compact JSON array
             [ID, 類別, 內容, 怎麼算做到] of the 編號 table row (cells read by split_cells, ID without ** or backticks).
             With --order / --match / --preflight: `~ BRIEF_STALE <WO> <B> <AC-1,AC-2 | WHOLE_ORDER>` when a pinned row
             changed or is gone (舊條件驗過，新條件待重驗 / 需求已取消), `~ BRIEF_UNCONFIRMED` (依據未確認) for a row listed
             twice or not 4 cells wide, an order without pins that traces brief rows, or a traced row it did not pin. With
             --dispatch-log, the latest whole line `BRIEF_LOCKED rev=<n> sha=<64 hex> snapshot=<path>` (path from the log's
             folder) is the basis: a brief that is not it is compared through the locked snapshot (a draft is not the basis).
  --snapshot DIR
             with --brief (狀態 LOCKED, 版次 a number): write DIR/<版次>-<sha>.md atomically (temp file in DIR, fsync,
             rename; an identical file is kept) and print the BRIEF_LOCKED line to log. With --hash ORDER: keep the order
             as DIR/<WO-ID>-rev<n>-<sha>.md for --order-history. 5.0.0 KI-219: the brief's snapshot also goes into
             DIR/HASHES/ (one <file>.sha256 per file), and nothing is written while spec_gate check would say
             APPROVAL_BROKEN for DIR. The check, the snapshot and the hash are one step under spec_gate's history lock
             (HISTORY_BUSY when another approval is writing DIR).
  --order-history DIR
             with --match: evidence carried over by EVIDENCE_EQUIVALENT is compared with the fingerprints the old order
             (found in DIR by its hash) pinned; a changed condition is `~ BRIEF_STALE`, no old order `~ BRIEF_UNCONFIRMED`.
  --po-acceptance PO_ACCEPTANCE.json
             the PO's acceptance records (schema po-acceptance-v1: candidate_id, commit, entry, entry_sha256,
             manifest_sha256, offered_message_ref, reply_ref, outcome seen / changes / accepted / null, replied_at,
             excerpt); a record missing a binding is `~ UNBOUND_PO_REPLY`. With --candidate the commit must be it.
             3.0.0 (G2): a file that is empty or not JSON is FAIL (`INVALID PO_ACCEPTANCE file`), not a note.
             2.2 (F09): the product is checked too, from --artifact-root (default: the record file's folder): the
             entry must be a file inside it, with entry_sha256 when the record has it; an optional `manifest` path
             must hash to manifest_sha256. A missing or changed file, an entry outside the root, or one reply_ref used
             for two different products is UNBOUND_PO_REPLY. A record whose entry or manifest could not be hashed is
             `PO 回覆 <outcome>，成品待核對` (what was not checked), never 已驗收.
  EVIDENCE_RERUN (2.2, F08): `evidence_record.py verify --rerun` prints, after an OK rerun, the whole line
             `EVIDENCE_RERUN <WO-ID> <AC> candidate=<40 hex> result=ok record=<file>` for the Director to log
             (with --brief / --order-history it ends ` brief=ok|stale|unconfirmed`; stale and unconfirmed lines are
             not counted as a Director rerun);
             trace_report reads it as 總監重跑過.
  A verdict may carry `ORDER_SHA256:` and `REPORT_SHA256:` (gate_check.py --hash of each file); with --match a
             mismatch is `~ VERDICT_RECORD`.

The hash only detects a changed order after the fact; it cannot stop anyone from editing it. An evidence record shows
a command ran and passed, not that it tests the right thing.
Lines starting with `~` are notes for the newer format (v0.10): they never fail a file.

2.2.4, 2.2.5 (B4: code is locked after the verdict; FAIL by default, --warn prints WARN and exits 0):
  --after-verdict VERDICT [VERDICT ...] --repo DIR [--orders DIR]
             commits made after the last gate verdict. Of the verdicts' `CANDIDATE_HEAD:` commits (resolved in --repo),
             the last is the one the others lead to (else the newest commit date). Each commit from it to HEAD that
             changes a file that is not a document prints `~ FAIL LATE_COMMIT <sha> <subject>: <files>`: the verdict
             judged the candidate, so changed code needs a new GATE_VERDICT whose CANDIDATE_HEAD is the new commit
             (2.2.5: inside the order's SCOPE too). A document is a file under a DIRECTOR/ or docs/ folder or a .md /
             .rst / .txt file; commits that only change documents pass. A verdict whose candidate is a commit that is
             no longer in HEAD's history (the branch was rewritten after the verdict) prints `~ FAIL REWRITTEN`. The
             order (`ORDER:` file, looked up in --orders, the verdict's folder and ../orders) is named in the title.
             A candidate that cannot be resolved says it did not compare (NOT_CHECKED, never a silent pass). Only reads
             (git rev-parse / rev-list / diff / merge-base).

2.2.5 (B3, gate order; B5, final acceptance):
  --sequence ORDER [ORDER ...] --dispatch-log DIRECTOR_LOG.md --repo DIR
             for each Standard / Strict order (Direct is skipped):
             - the plan approval must come before the worker's first action. The approval is the order's earliest
               whole line `PLAN_APPROVED <WO-ID> ...` in the log, else its earliest DISPATCH line; its time is the
               line's `<date time [zone]> |` column, else the nearest dated heading or dated line above it. The first
               action is the earliest commit on any ref (author time) whose subject starts with the order's ID
               (`WO-12: ...`, the commit convention). Approval later than that commit fails (an approval written
               after the work began); no approval line at all fails. A log time without a zone is read in the
               commit's zone. No commit, or no time for the approval, is a NOT_CHECKED note.
             - its own spec review: a whole line `SPEC_REVIEW <WO-ID> tokens=.. issues=.. adopted=..` in the log, else
               a reviews/*SPEC_REVIEW* file whose name holds the ID (ported from the DeepSeek port's ds.4 B4). None
               fails; a line without the three fields is noted.
             - the reviews come from other sessions: the spec review's session (`session=<id>` on its line, or
               `SESSION_ID:` in its file) must differ from the author's (`session=` on the DISPATCH line, or
               `SESSION_ID:` in the order), and the gate verdict's `SESSION_ID:` (a *VERDICT* file holding the ID)
               from the task report's (a *TASK_REPORT* file holding the ID). The same id fails; a missing id is
               `~ WARN SESSION` (not shown either way).
  --final DIR
             final acceptance of the DIRECTOR folder DIR (or a folder holding DIRECTOR/): FAIL without end-to-end
             evidence, a non-empty file in evidence/E2E/ (the lead ran the spec's scenarios once through the product's
             public entry point). 3.0.0 (D2, from dshdw 2.6.0-ds.7, a hard line): the run must have ended, and ended
             well. Each record is read as UTF-8 text (one that is not: FAIL, keep only text logs there); a record with
             a non-zero exit code (`EXIT_CODE: 1`, `exit=1`, `Command exited with code 1`) or a line starting with
             FAIL, FAILED, ERROR: or a Python traceback FAILs; and at least one record must show an explicit completed
             outcome, `EXIT_CODE: 0` (or `exit=0`) or `RESULT: PASS` (RESULT / STATUS / VERDICT, PASS / OK / SUCCESS),
             else `E2E_INCOMPLETE`. An old failed record left in evidence/E2E/ keeps blocking: move it out (to
             evidence/E2E_old/, say) after the fixed run. --warn does not soften these. Notes (never fail): an E2E
             record without an `ENTRY_POINT:` line, a
             DECISION_REGISTER.md table of DD rows without a 驗收案例 column, and each DD row (not SUPERSEDED) whose
             驗收案例 cell is empty: `~ WARN DD_CASE`. 4.0.0 G-17 (warnings only): a restrictive rule of KIND
             TASTE_OR_PHASE without REVIEW_AT `~ WARN RESTRICTION_NO_REVIEW`; a RESEARCH_CONSOLIDATION*.md with no
             被規則排除的選項 section `~ WARN RESEARCH_EXCLUDED_MISSING`. G-19 (warnings only): a TODO row 被取代 with
             no TODO-<n> of the table in its last column `~ WARN TODO_SUPERSEDED_DANGLING`, one 取消 with no reason
             `~ WARN TODO_CANCEL_NO_REASON`, an open one waiting on a TODO that is gone, 被取代 or 取消
             `~ WARN TODO_TRIGGER_DEAD`; and worktree.py unlisted on --repo (default the checkout holding DIR,
             trunk from --config "trunk"): `~ WARN UNMERGED_NOT_IN_TODO` / `UNMERGED_UNKNOWN`, nothing outside git.
             G-20: a section F row (CARRY-<n>) with a 不搬理由 and no PO 已知 `~ WARN CARRY_PO_UNTOLD`; B9b: both
             搬到 TODO and 不搬理由 empty `~ WARN CARRY_DROPPED`, a 搬到 TODO naming no TODO-<n> of section D
             `~ WARN CARRY_DANGLING`. G-21: when
             the register has rows marked 原則, an open PO_PENDING.md item with a RECOMMENDED value and no
             `PRINCIPLE_CHECK:` `~ WARN PRINCIPLE_CHECK_MISSING`.
             3.0.0 B12 (from agy 2.6.0-agy.5): `--skip-old-e2e` leaves out the E2E records whose `CANDIDATE:`
             names a commit other than DELIVERY.json's candidate (one `~ E2E_SKIPPED` note each; all of them old: FAIL,
             no record for the delivered commit). Off by default: without it an old record still counts and blocks.
             3.0.0 (C2 hard line, C4): also tools/delivery.py check of DIR's evidence/DELIVERY.json (no record is
             NO_DELIVERY): the delivered commit is the verified candidate and the delivered files are unchanged
             (against --repo, default the checkout holding DIR), every condition is judged in every environment.
             5.0.0 (KI-001, KI-002): DIRECTOR/KNOWN_ISSUES.md present: known_issues_check.py runs on it (commits
             looked up in --repo; the owner order's files from DIRECTOR/PLAN.md) and each of its FAIL lines is a
             `KNOWN_ISSUES ...` problem (no owner, done without evidence, won't do without a decision, an evidence
             commit off target). DIRECTOR/PLAN.md present: plan_check.py runs on it (with the ledger and
             DIRECTOR/ANTI_REPEAT_INDEX.md when present) and each FAIL is a `PLAN ...` problem (an item without an
             AR stance, a supersede without a reason, an open problem dropped, research coverage missing); a
             DIRECTOR/PLAN.md with no item table (an older plan) is a note, not a problem.

2.3.0 (N2, feasibility before a fix set or a frozen gate):
  --feasibility RECORD [RECORD ...]
             before a fix set opens, or a gate's numbers are frozen, a CPU feasibility search must have run. The record
             holds `FEASIBILITY:` (what it is for), `FEASIBLE_COUNT:` (solutions found; 0 fails: do not open the set),
             `SCRIPT:` and `RESULT:` (paths from the record's folder that must exist; a JSON RESULT with
             "feasible_count" must agree) and, for a gate, `THRESHOLDS:` lines `- <name>: <value> source=<video|mocap|
             measurement|dataset>:<what>`. A threshold without a real-world source fails unless it is marked
             `reference`; then it is listed `~ REFERENCE` (a reference number, not a gate). No record fails.
  --verdict, self-check line: a PASS / PASS_WITH_WARNINGS / CONDITIONAL_PASS verdict names at least one check its
             writer ran (`- `<command>` exit=<n> at=<HH:MM>`, written by ran_line.py). Severity from the project
             config key "verdict_self_check": "warn" (default in 2.3.x: a `~ WARN SELF_CHECK` note, exit code
             unchanged) or "fail" (the verdict fails). Config: --config, else director_work.json in the verdict's
             folder or the one above it.

3.0.0 (D1, safety gates; tools/safety_gate.py holds the rules, merged from dshdw ds.7 and agydw):
  --order / --match of a Standard / Strict order (Direct is not gated) also run the safety gates of the strength in
             director_work.json ("strength": light | standard | strict, default standard; --config, else the file in
             the order's folder or the one above it). light: none; standard: tests_first; strict: tests_first,
             plan_gate, spec_review_for_standard, stop_after_rounds 1, prefer_auto. tests_first: the order carries
             TESTS_LOCKED (`- <path> sha256=<64>`, the path may hold spaces and be quoted, or `- NONE  # why`) and a
             locked test whose hash changed fails; with --match --candidate the test is read from the candidate commit
             in --repo (default the current folder). spec_review_for_standard: --match needs the order's SPEC_REVIEW
             (--dispatch-log, else DIRECTOR_LOG.md of the order's DIRECTOR folder, else a reviews/*SPEC_REVIEW* file).
             plan_gate: --match with --dispatch-log needs `PLAN_APPROVED <WO> sha=<plan hash>`. A worker may not
             loosen them: strength light or a switch looser than its strength fails unless a PO_PENDING entry naming
             it is answered; a value of the wrong type or an unreadable director_work.json fails.

4.0.0 (P-LANG): --report / --verdict / --resume / --match (the report) / --preflight (the report) also run
  lang_check.py when --config, or a director_work.json beside the file, one folder up or in their DIRECTOR/, has a
  `language` block: a `~ WARN LANG_DRIFT ...` note only (much of the text is in another script); the result and exit code never change.
  4.0.0 (P-PLAIN): the part the PO reads (a file that starts with <!-- dw: po-message -->, else the sections under a
  heading with 給 PO or PO 版) also gets `lang_check.py --plain`'s `WARN PLAIN_*` notes; again never a failure.

4.0.0 (B4 quality):
  --final    also needs a domain review (R-01, DW2): a DOMAIN_REVIEW*.md (templates/DOMAIN_REVIEW.md) in DIR, DIR/reviews/
             or DIR/evidence/ naming the delivered candidate (DELIVERY.json), the snapshot it read with its sha256 (a
             changed file: DOMAIN_REVIEW_SNAPSHOT_CHANGED), a reviewer model other than the author's
             (DOMAIN_REVIEW_SELF; HUMAN for a person), a reviewer who does not answer to the author
             (DOMAIN_REVIEW_NOT_INDEPENDENT) and VERDICT = PASS. None at all: `✗ NO_DOMAIN_REVIEW`, unless
             DECISION_REGISTER.md has a row saying DOMAIN_REVIEW 不適用 (or N/A). CHEAP_CHECKS lists the cheap
             checks that passed before the review (L-400-03): missing is `~ WARN DOMAIN_REVIEW_NO_CHEAP_CHECKS`, a
             failed one (exit=1.., FAIL) is `✗ DOMAIN_REVIEW_BEFORE_CHEAP_CHECKS`. A project with no order of
             DW_RULES = 4.0.0 or later gets WARN notes instead. --warn does not soften it.
             With DIR/FROZEN_LIST.md (templates/FROZEN_LIST.md) it notes each frozen item never verified
             (`~ WARN FROZEN_UNVERIFIED`) and the list's format problems; frozen_check.py gives the exit code
             (R-03, DW5).
  --order    an order with DW_RULES = 4.0.0 or later (R-02, L-400-22, L-400-07): each AC names 測試層級, 測試類型,
             預期來源 (an oracle from vocabulary.json oracle_sources) and 參考樣本; the number of a 效能 row carries its unit;
             CONTINUES_ROUNDS_OF is filled. Missing or wrong: `~ WARN AC_FIELDS` / AC_LEVEL / AC_TEST_TYPE /
             AC_ORACLE / AC_NO_REFERENCE / AC_UNITLESS / ROUNDS_CARRY_MISSING, all SELF: ORACLE_SELF_ONLY (a
             PROPERTY counts as INDEPENDENT only with its source: PROPERTY（規格第 3 條） or a 參考樣本);
             --strict turns each into `✗` except AC_UNITLESS, which stays WARN. An older order is not checked.

Bringing in a project that already has files in another format:
  --warn          print WARN instead of FAIL and exit 0, so old files do not block work
  --since DATE    SKIP files dated before DATE (YYYY-MM-DD): ISSUED_BY of an order, UPDATED of a RESUME_STATE, the
                  first date in a report or verdict. A file with no such date cannot be placed, so it is also SKIPped,
                  marked UNDATED and counted on its own in the last line; run without --since to check it.
The fixed words come from vocabulary.json next to this file.
"""
import argparse
import datetime
import hashlib
import importlib.util
import json
import os
import pathlib
import re
import sys

_SPEC = importlib.util.spec_from_file_location("dw_common", pathlib.Path(__file__).with_name("_common.py"))
_COMMON = importlib.util.module_from_spec(_SPEC)
_SPEC.loader.exec_module(_COMMON)
load_common = lambda: _COMMON  # noqa: E731 - atomic writes, trash (4.0.0 N6, N7)
parse_list, split_cells, not_utf8 = _COMMON.parse_list, _COMMON.split_cells, _COMMON.not_utf8
VOCAB = json.loads((pathlib.Path(__file__).resolve().parent / "vocabulary.json").read_text(encoding="utf-8"))
RESUME_HEADER = tuple(VOCAB["resume_header"])
ORDER_FIELDS = ("ISSUED_BY", "PRIMARY_WORKER", "MODEL / EFFORT", "FALLBACK", "GOVERNANCE", "BASE_REF")
GOVERNANCE = tuple(VOCAB["governance"])
REPORT_FIELDS = ("RESULT", "ENGINEERING", "PRODUCT", "DONE", "TESTS", "SCOPE_CHECK", "EVIDENCE", "UNVERIFIED",
                 "KNOWN_ISSUES", "NEXT")
REPORT_RESULTS = tuple(VOCAB["report_results"])
VERDICTS = tuple(VOCAB["verdicts"])
NEXT_STEPS = tuple(VOCAB["next_steps"])
AC_STATUSES = VOCAB["ac_worker_statuses"]  # type -> the statuses a worker may write in the report
UNFINISHED = ("FAIL", "BLOCKED", "UNVERIFIED")
COLUMNS = {"類型": "type", "type": "type", "要求": "requirement", "req": "requirement", "驗證方法": "how verified",
           "how": "how verified", "預期": "expected", "expected": "expected", "實際": "actual", "actual": "actual",
           "證據": "evidence", "evidence": "evidence", "狀態": "status", "status": "status",
           "追溯": "traces", "traces": "traces"}
LEGACY_COLUMNS = ["requirement", "how verified", "expected", "actual", "evidence", "status"]
DATE = re.compile(r"\d{4}-\d{2}-\d{2}")
DATED_BY = {"order": r"^\s*ISSUED_BY\s*=.*?(\d{4}-\d{2}-\d{2})", "resume": r"^UPDATED\s*:.*?(\d{4}-\d{2}-\d{2})"}
PLACEHOLDER = re.compile(r"<[^<>@\n]+>")  # <name@host> is an address, not a placeholder
CODE = re.compile(r"`[^`\n]*`")  # <...> inside a code span is format text, not a placeholder
EVIDENCE_FILE = re.compile(r"[\w.-]+\.json\b")
SHA = re.compile(r"[0-9a-fA-F]{7,40}")
# a DISPATCH event is a whole line: optionally the log's `<date [time] [zone]> |` column first, then the event, then
# optionally `| <basis>`; the same words inside another line (a NOTE, backticks, a `>` quote) are data, not an event
LOG_DATE = r"(?:\d{4}-\d{2}-\d{2}(?:[ T]\d{1,2}:\d{2}(?::\d{2})?)?(?:[ \t]*(?:[+-]\d{2}:?\d{2}|Z))?[ \t]*\|[ \t]*)?"
DISPATCH = re.compile(LOG_DATE + r"DISPATCH[ \t]+([^\s|`]+?)(?:\.md)?[ \t]+rev=(\d+)[ \t]+sha=([0-9a-fA-F]{64})[ \t]*(?:\|[^`]*)?")
# the Director's ruling that evidence recorded for an older revision still holds: a whole line, read like DISPATCH
EQUIVALENT = re.compile(LOG_DATE + r"EVIDENCE_EQUIVALENT[ \t]+([^\s|`]+?)(?:\.md)?[ \t]+rev=(\d+)[ \t]+"
                        r"sha=([0-9a-fA-F]{64})[ \t]+to[ \t]+rev=(\d+)[ \t]*(?:\|[^`]*)?")
FENCE = re.compile(r" {0,3}(`{3,}|~{3,})(.*)")
ORDER_ID = re.compile(r"[A-Za-z]+-\d+")
TOO_BROAD = ("*", "**", "**/*", ".", "./", "/")
# 4.0.0 (P-RESEARCH, R-04): before new work, a C0 survey of how others do it and what is already built
# 5.0.0 S8: the C0 survey lives in tools/prior_art_check.py (users' projects run it on its own); loaded by path, as
# -I does not import from the tool's folder. --order still applies it through prior_art_problems() below.
def _load_prior_art():
    import importlib.util
    spec = importlib.util.spec_from_file_location("dw_prior_art_check",
                                                  pathlib.Path(__file__).with_name("prior_art_check.py"))
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


PRIOR_ART = _load_prior_art()


def _load_runtime():
    import importlib.util
    spec = importlib.util.spec_from_file_location("dw_runtime", pathlib.Path(__file__).with_name("_runtime.py"))
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


RUNTIME = _load_runtime()
RESEARCH_CLASSES, PRIOR_ART_FIELDS = PRIOR_ART.RESEARCH_CLASSES, PRIOR_ART.PRIOR_ART_FIELDS
PRIOR_ART_VERDICTS, PRIOR_ART_ADOPTED = PRIOR_ART.PRIOR_ART_VERDICTS, PRIOR_ART.PRIOR_ART_ADOPTED
PRIOR_ART_MIN = 3  # candidates a C0 lists at least
RULES_FROM = (4, 0, 0)  # an order with DW_RULES at or above this is held to the C0 rule; an older one only warned
C0_HEAD = PRIOR_ART.C0_HEAD
header_value, rules_version, c0_section = PRIOR_ART.header_value, PRIOR_ART.rules_version, PRIOR_ART.c0_section
prior_art_table, prior_art_notes, _StrictNotes = PRIOR_ART.prior_art_table, PRIOR_ART.prior_art_notes, PRIOR_ART.StrictNotes


def blank(value):
    return value.strip() in ("", "...", "…")


UNFILLED = re.compile(r"(?i)\s*(?:TBD|TODO)\s*")  # the whole cell: a marker for "not written yet", like `...`
# 6.1.0 (KI-515): what somebody else can look up or compare, in any language: a number, `code`, quoted words, a file or path, an option, a comparison
NAMED = r"[\w-]+\.[A-Za-z]\w*|[\w.-]+(?:[/\\][\w.-]+){2,}|[\w.-]+[/\\](?![\w.-])|[A-Za-z][A-Za-z0-9]*_[A-Za-z0-9_]+"  # a name with an extension, two separators or one at its end; a name in code
SEEN = re.compile(r"""\d|`[^`]+`|「[^」]+」|『[^』]+』|«[^»]+»|"[^"]+"|“[^”]+”|(?<!\S)--?[A-Za-z]|[<>=≤≥＜＞＝]|""" + NAMED)
RUNS = re.compile(r"(?<!\S)--?[A-Za-z]|`[^`\s]+[ \t][^`]*`|`[\w-]+`|[\w-]+\.(?:py|sh|ps1|bat|cmd|exe|js|mjs|cjs|ts|rb|pl)\b")  # a command: its exit code can be compared
WAY = re.compile(RUNS.pattern + r"|`[^`]+`|" + NAMED)
ROWS_FROM = (6, 1, 0)  # an order written for these rules: a row with no type is AUTO
PLACE_WAYS = "寫檔名、資料夾（後面加 `/`）或 glob；說明寫在 ` #` 後面；名字真的長這樣就用反引號包起來，沒有就寫 `- NONE`"


def row_lacks(ac, row, checks, file=None):
    """6.1.0 (KI-515): what an AUTO row lacks to be told passed or not. A command in CHECKS (its own, or the one it names) settles it, whatever the cells say; the one who takes the order reads
    what they mean (work_rules.md). Without one 怎麼驗 holds a command or a file, and 預期 something to compare with; PASS and OK are the exit code of a
    command. Which words are vague is not guessed. FILE: what the order makes, for the example."""
    if ac in checks or any(other in checks for other in re.findall(r"CHECKS[ \t]+(AC-[\w-]+)", row.get("how verified", ""))):
        return []
    how, wanted, lacks = row.get("how verified", ""), row.get("expected", ""), []
    if how.strip() and not WAY.search(how):
        named = re.search(NAMED, row.get("requirement", ""))
        named = named[0] if named else file
        lacks.append(f"「怎麼驗」沒有指令也沒有檔案，寫「看 `{named}`」" if named and not RUNS.search(named) else f"「怎麼驗」沒有指令也沒有檔案，在 CHECKS: 下加一行 `- {ac}: [\"python\", \"-I\", \"-m\", \"unittest\"]`")
    if wanted.strip() and not SEEN.search(re.sub(r"\bAC-[\w-]+", "", wanted)) and not (wanted.strip(" `") in ("PASS", "OK") and RUNS.search(how)):
        lacks.append("「預期」沒有可對照的東西，" + ("改成 `exit 0`" if RUNS.search(how) else "寫數字或原字，例如 `缺 0 項`"))
    return lacks


def was_sent(path, text, data):
    """Was this very order sent out: its latest DISPATCH line in the DIRECTOR_LOG.md beside its folder has its hash as it is now."""
    ids = order_ids(text, path)
    for folder in list(pathlib.Path(path).resolve().parents)[:2]:
        sent = [m.group(3).lower() for m in map(DISPATCH.fullmatch, log_lines(read_or_none(folder / "DIRECTOR_LOG.md") or "")) if m and m.group(1) in ids]
        if sent:
            return sent[-1] == order_hash(data)
    return False


def names_place(item, text, roots):
    """6.1.0 (KI-515): whether a list entry names a file, a folder or a glob. Seen from its shape and the disk, never from its words: written in
    backticks, with a separator, a wildcard or an extension, there on the disk (the code may be one folder down), or used as a folder elsewhere in the order."""
    if unset(item) or re.search(rf"(?m)^[ \t]*-[ \t]+`{re.escape(item)}`", text):
        return True
    bare = sibling_tool("scope_check").without_note(item).strip()
    if re.search(r"(?:\.\w+|[/*])$" if re.search(r"\s", bare) else r"[/*?]|\.\w", bare):
        return True
    return any(on_disk(root, bare) for root in roots) or re.search(rf"(?<![\w./\\-]){re.escape(bare)}[/\\]\w", text) is not None


def on_disk(root, bare):
    """BARE is there in ROOT; one name also in a folder of it: the code often has a folder of its own beside DIRECTOR."""
    try:
        return (root / bare).exists() or re.fullmatch(r"[\w.-]+", bare) is not None and any((child / bare).exists() for child in root.iterdir() if child.is_dir())
    except OSError:  # a folder that may not be read says nothing
        return False


def opens_a_folder(item, roots):
    """6.1.0 (KI-515): whether a SCOPE entry lets more than the one file it names be changed, as scope_check.py matches it: a wildcard, a folder, or a
    name without an extension that is not a file here."""
    bare = sibling_tool("scope_check").without_note(item).strip().lstrip("/")
    if unset(item) or re.search(r"[*?]|/$", bare) or any(os.path.isdir(root / bare) for root in roots):
        return not unset(item)
    return not re.search(r"\.\w+$", bare) and not any(os.path.isfile(root / bare) for root in roots)


def paths_below(items, roots):
    """A few paths that are there below the folders of ITEMS, to choose from."""
    found = []
    for item in items:
        bare = sibling_tool("scope_check").without_note(item).strip().lstrip("/")
        base = re.split(r"[*?]", bare)[0].rpartition("/")[0] if re.search(r"[*?]", bare) else bare.rstrip("/")
        folder = next((root / base for root in roots if base and os.path.isdir(root / base)), None)
        try:
            names = sorted(n for n in os.listdir(folder) if n[0] not in "._")[:4] if folder else []
        except OSError:  # a folder that may not be read offers nothing
            names = []
        found += [f"{base}/{n}" + ("/" if os.path.isdir(folder / n) else "") for n in names]
    return list(dict.fromkeys(found))[:8]


def check_forbidden(items, text, problems, notes, roots):
    """6.1.0 (KI-515): the FORBIDDEN entries that name no place, all at once. What SCOPE does not list is outside anyway (scope_check.py), so where
    SCOPE is single files one is only said; below a folder of SCOPE, or in a shared checkout (files of others are not checked there), it would protect
    nothing, so it stops the order. Two fixed forms hold no path:
    `ACTION: <what is not done>` (the worker says it back, work_rules.md) and `OUTSIDE_SCOPE`."""
    about = [item for item in items if sibling_tool("scope_check").names_files(item)]
    if any(re.fullmatch(r"ACTION[ \t]*[:：][ \t]*", item) for item in items):
        problems.append("FORBIDDEN: ACTION: 後面是空的；寫 `- ACTION: 不做的事`")
    folders = [item for item in parse_list(text, "SCOPE") or [] if opens_a_folder(item, roots)]
    vague = [item for item in about if not blank(item) and not PLACEHOLDER.search(CODE.sub("", item)) and not names_place(item, text, roots)]
    unknown = [item for item in vague if not_looked_up(item, text, roots)]
    notes += [f"NOT_CHECKED FORBIDDEN: {item}: 這台電腦沒有這張單的專案，查不到是不是資料夾" for item in unknown]
    vague = [item for item in vague if item not in unknown]
    if vague and (folders or sibling_tool("scope_check").shared_mode(text, False)):
        inside = paths_below(folders, roots)
        problems.append(f"FORBIDDEN: vague entry: {'、'.join(vague)}（看不出是哪個檔或資料夾，程式擋不到。每一項改成一種：要保護的檔寫路徑，"
                        f"例如 `- {inside[0] if inside else 'src/pay/**'}`；不是檔案、是不做的事，寫 `- ACTION: {vague[0]}`；SCOPE 以外全部就寫 `- OUTSIDE_SCOPE`。"
                        + (f"SCOPE 底下有：{'、'.join(inside)}。" if inside else "") + "名字真的長這樣就用反引號包起來）")
    else:
        notes += [f"FORBIDDEN: {item}: 指不出是哪個檔，程式不照這一項擋；沒列在 SCOPE 的檔照樣算越界" for item in vague]


def not_looked_up(item, text, roots):
    """One file name's worth of characters, and nothing the order names is on this disk: the project is not here, so whether it is a folder is not known."""
    named = [n for n in re.findall(r"(?m)^[ \t]*-[ \t]+`?([\w./\\-]+)", text) if n.strip("./\\")]
    return re.fullmatch(r"[\w.-]+", item, re.A) and not UNFILLED.fullmatch(item) and not any((root / n).exists() for root in roots for n in named)


def order_roots(path, text, repo=None):
    """Where a name in an order can be looked up: --repo, its WORKTREE, this folder and the folders above the order (never a whole drive)."""
    tree = header_value(text, "WORKTREE")
    found = [pathlib.Path(p) for p in (repo, tree and tree.strip("` ")) if p] + [pathlib.Path.cwd(), *list(pathlib.Path(path).resolve().parents)[:5]]
    # os.path.realpath here and below: the value is from a file, and Path.resolve() of an older Python 3.9 on Windows stops at `<` or `*` (WinError 123)
    return [p for p in found if os.path.dirname(os.path.realpath(p)) != os.path.realpath(p)]


def filled(name, value, problems):
    if blank(value):
        problems.append(f"{name}: empty")
    elif PLACEHOLDER.search(CODE.sub("", value)):
        problems.append(f"{name}: placeholder left: {PLACEHOLDER.search(CODE.sub('', value)).group(0)}")
    else:
        return True
    return False


def comment_notes(text, notes):
    """An item cut at ` #` may be a name that holds ` #` (S02): say what was kept, and how to keep the rest. Only when a
    character follows the `#` (`a #1.txt`); `# text`, with a space, is read as an ordinary comment."""
    for key in ("SCOPE", "FORBIDDEN", "REQUIRED_CHANGES", "CHECKS"):
        m = re.search(rf"^[ \t]*{key}[ \t]*[:：][ \t]*\n((?:[ \t]*-[ \t]+.*\n?)*)", text, re.M)
        for line in (m.group(1).splitlines() if m else []):
            item = re.match(r"\s*-\s+(.*)", line).group(1)
            if re.search(r"\s+#\S", item) and not re.fullmatch(r"`([^`]+)`(?:\s+#.*)?\s*", item):
                kept = re.split(r"\s+#", item)[0].strip()
                notes.append(f"{key}: `{item.strip()}` is read as `{kept}` (` #` starts a "
                             "comment); if ` #` is part of the name, write the item in backticks")


def check_paths(key, text, problems, notes, roots=()):
    items = parse_list(text, key)
    if items is None:
        problems.append(f"{key}: missing (a `{key}:` line followed by `- glob` lines)")
    elif not items:
        problems.append(f"{key}: no entries (write `- NONE` when nothing applies)")
    else:
        if key == "FORBIDDEN":
            check_forbidden(items, text, problems, notes, roots)
        for item in items:
            if not filled(key, item, problems):
                continue
            if key != "FORBIDDEN" and not names_place(item, text, roots):
                notes.append(f"NOT_CHECKED {key}: {item}: 這台電腦沒有這張單的專案，查不到是不是資料夾") if not_looked_up(item, text, roots) else problems.append(
                    f"{key}: vague entry: {item}（看不出是哪個檔或資料夾；{PLACE_WAYS}）")
            if item in TOO_BROAD:
                problems.append(f"{key}: too broad: {item}")
            elif item.startswith(("/", "..")) or re.match(r"[A-Za-z]:", item):
                problems.append(f"{key}: must be relative to the repo root: {item}")


def ac_table(text, problems=None):
    """{AC id: {column: cell}} from the table rows that start with AC-<n>, columns named by the table's header row.
    A header without known names falls back to the old order: requirement, how verified, expected, ...
    With a problems list, records a duplicate AC row, a duplicate column name and a row whose cell count differs
    from its header's; without one (older callers) it only parses, keeping the first row of a duplicate."""
    header, rows, width = None, {}, None
    for line in text.splitlines():
        if not line.lstrip().startswith("|"):
            continue
        cells = split_cells(line)
        if cells[0] == "ID":
            header = [COLUMNS.get(cell, cell) for cell in cells[1:]]
            width = len(cells)
            seen = set()
            for name in header:
                if name in seen and problems is not None:
                    problems.append(f"acceptance: column {name} appears twice in the header")
                seen.add(name)
        elif re.fullmatch(r"AC-[\w-]+", cells[0]):
            if problems is not None:
                if cells[0] in rows:
                    problems.append(f"{cells[0]}: listed twice; one row per AC")
                if width is not None and len(cells) != width:
                    problems.append(f"{cells[0]}: {len(cells)} cells, the header has {width}")
            if cells[0] in rows:
                continue
            names = header if header and set(header) & set(COLUMNS.values()) else LEGACY_COLUMNS
            rows[cells[0]] = dict(zip(names, cells[1:]))
    return rows


def order_hash(data):
    return hashlib.sha256(data.replace(b"\r\n", b"\n")).hexdigest()


def order_identity(text, path=None):
    """(names a dispatch line may call this order, problem or None). The names are the first word of its title, its
    file name without .md and that name's leading `WO-n` ID. The problem: the title and the file name give two IDs."""
    title = re.search(r"^#\s+(\S+)", text, re.M)
    title = title.group(1) if title else None
    stem = pathlib.Path(path).stem if path is not None else None
    file_id, title_id = (ORDER_ID.match(name) if name else None for name in (stem, title))
    ids = []
    for name in (title, stem, file_id.group(0) if file_id else None):
        if name and name not in ids:
            ids.append(name)
    problem = None
    if file_id and title_id and file_id.group(0).upper() != title_id.group(0).upper():
        problem = (f"order: the title names {title_id.group(0)}, the file name {pathlib.Path(path).name} names "
                   f"{file_id.group(0)}; one order has one ID")
    return ids, problem


def order_ids(text, path=None):
    """The names a dispatch line may call this order (see order_identity)."""
    return order_identity(text, path)[0]


def order_key(ids):
    """The `WO-n` ID among an order's names (the first one that is only an ID), else its first name, else None."""
    return next((name for name in ids if ORDER_ID.fullmatch(name)), ids[0] if ids else None)


def id_prefixes(names):
    """The leading `WO-n` IDs of names, upper-case."""
    return {m.group(0).upper() for m in (ORDER_ID.match(name) for name in names) if m}


def order_revision(text):
    m = re.search(r"^[ \t]*REVISION[ \t]*=[ \t]*(\d+)", text, re.M)
    return m.group(1) if m else "1"


def order_line(text):
    """(rest of the line, revision or None) of a report's or verdict's `ORDER: WO-file.md REVISION n` line;
    None when there is no ORDER: line. `rev=n` and `REVISION: n` are read too."""
    line = re.search(r"^\s*ORDER\s*:\s*(.+)$", text, re.M)
    if not line:
        return None
    rev = re.search(r"(?:REVISION|\brev)\s*[=:]?\s*(\d+)", line.group(1), re.I)
    return line.group(1), (int(rev.group(1)) if rev else None)


def order_checks(text, problems=None):
    """{AC id: command} from the order's `CHECKS:` list, one `- AC-1: ["program", "arg", ...]` line per AUTO criterion
    (a JSON array of strings, run without a shell); None when the order has no CHECKS. With a problems list, records a
    line that is not in that form and an AC listed twice (the first line wins)."""
    items = parse_list(text, "CHECKS")
    if items is None:
        return None
    checks = {}
    for item in items:
        m = re.fullmatch(r"(AC-[\w-]+)\s*:\s*(.+)", item)
        try:
            command = json.loads(m.group(2)) if m else None
        except ValueError:
            command = None
        if not (isinstance(command, list) and command and all(isinstance(part, str) for part in command)
                and command[0].strip()):
            if problems is not None:
                problems.append(f'CHECKS: `{item}` is not `AC-n: ["program", "arg", ...]` (a JSON array of strings; '
                                "a ` #` starts a comment, so a command cannot hold one)")
            continue
        if m.group(1) in checks:
            if problems is not None:
                problems.append(f"CHECKS: {m.group(1)} listed twice; one approved check per AC")
            continue
        checks[m.group(1)] = command
    return checks


def log_lines(text):
    """The lines of a log that may be events: every line outside a ``` or ~~~ fence, right-stripped. An event must
    then match its pattern as a whole line, so the same words quoted inside another line, after `>` or indented
    are data."""
    fence = None
    for line in text.splitlines():
        mark = FENCE.match(line)
        if mark and fence is None:
            fence = mark.group(1)
            continue
        if fence is not None:
            if mark and mark.group(1)[0] == fence[0] and len(mark.group(1)) >= len(fence) and not mark.group(2).strip():
                fence = None
            continue
        yield line.rstrip()


def dispatch_records(text):
    """{order id: (rev, sha)} from DISPATCH event lines, in log order (a later line for an id moves it to the end, so
    the last item for any of an order's names is its latest dispatch). An event is a whole line,
    `DISPATCH <WO-ID> rev=<n> sha=<64 hex>`, optionally after the log's `<date> |` column and before a `| basis`
    column. The same words quoted inside another line, an indented line and lines inside a ``` or ~~~ fence are data."""
    records = {}
    for line in log_lines(text):
        m = DISPATCH.fullmatch(line)
        if m:
            records.pop(m.group(1), None)
            records[m.group(1)] = (m.group(2), m.group(3).lower())
    return records


def equivalent_records(text):
    """[(order id, old rev, old sha, new rev)] from whole `EVIDENCE_EQUIVALENT <WO-ID> rev=<old> sha=<64 hex> to
    rev=<new>` lines, read by the same rules as DISPATCH lines (log_lines): the Director's ruling that evidence
    recorded for the old revision still answers the new one (G03b)."""
    return [(m.group(1), int(m.group(2)), m.group(3).lower(), int(m.group(4)))
            for m in (EQUIVALENT.fullmatch(line) for line in log_lines(text)) if m]


# 2.1 (題1 P-1/P-4, 題4 P-2): the BRIEF's rows, what an order pinned of them, and the PO's reviews. Shadow: all of it
# only adds notes; a file without the new fields reads as before.
BRIEF_ROW_TAG = "brief-row-v1\n"
UNCONFIRMED = "依據未確認"
BRIEF_LOCKED = re.compile(LOG_DATE + r"BRIEF_LOCKED[ \t]+rev=(\d+)[ \t]+sha=([0-9a-fA-F]{64})(?:[ \t]+snapshot=([^\s|`]+))?"
                          r"[ \t]*(?:\|[^`]*)?")
PO_REVIEW = re.compile(LOG_DATE + r"PO_PRODUCT_REVIEW[ \t]+([A-Za-z]+-\d+)((?:[ \t]+[a-z_]+=[^\s|`]+)+)[ \t]*(?:\|[^`]*)?")
PO_OUTCOMES = {"seen": "seen", "changes": "changes", "accepted": "accepted", "看過": "seen", "要求修改": "changes",
               "接受": "accepted"}
PO_ACCEPTANCE_SCHEMA = "po-acceptance-v1"
RERUN = re.compile(LOG_DATE + r"EVIDENCE_RERUN[ \t]+([A-Za-z]+-\d+)[ \t]+(AC-\d+)[ \t]+candidate=([0-9a-fA-F]{40})[ \t]+"
                   r"result=ok(?:[ \t]+record=[^\s|`]+)?(?:[ \t]+brief=(ok|stale|unconfirmed))?[ \t]*(?:\|[^`]*)?")
HEX64 = re.compile(r"[0-9a-f]{64}")


def id_prefix(name):
    m = re.match(r"[A-Za-z]+", name)
    return m.group(0).upper() if m else ""


def id_sort(name):
    m = re.fullmatch(r"([A-Za-z]+)-(\d+)", name)
    return (m.group(1).upper(), int(m.group(2))) if m else (name, 0)


def brief_table(text):
    """({ID: [ID, 類別, 內容, 怎麼算做到]}, {ambiguous IDs}, problem or None) from the BRIEF's table whose header's first
    cell is 編號 (lines inside a ``` / ~~~ fence are examples, not rows). An ID may be written in ** or backticks. A row
    listed twice, or a row or header that is not 4 cells wide, makes its ID ambiguous: it gets no fingerprint
    (依據未確認). problem: the brief has no such table."""
    rows, ambiguous, width, found = {}, set(), None, False
    for line in log_lines(text):
        if not line.lstrip().startswith("|"):
            width = None
            continue
        cells = split_cells(line)
        if cells[0] == "編號" or len(cells) == 4 and re.match(r"ID\b", cells[0]):  # 6.1.0 (KI-515): the fixed key; the name beside it is the user's
            width, found = len(cells), True
            continue
        ident = re.fullmatch(r"\*{0,2}`?([A-Za-z]+-\d+)`?\*{0,2}", cells[0]) if width is not None else None
        if not ident:
            continue
        name = ident.group(1)
        if name in rows or name in ambiguous or width != 4 or len(cells) != 4:
            rows.pop(name, None)
            ambiguous.add(name)
            continue
        rows[name] = [name] + cells[1:]
    return rows, ambiguous, (None if found else "no table whose header starts with 編號 (or ID, four columns)")


def brief_fingerprint(row):
    """sha256 of UTF-8 `brief-row-v1\n` + the row as a compact JSON array [ID, 類別, 內容, 怎麼算做到] (ensure_ascii off,
    separators `,` and `:`). Line endings, the spaces around a cell and the 版次 do not change it; a change to any of
    the four cells does."""
    data = BRIEF_ROW_TAG + json.dumps(list(row), ensure_ascii=False, separators=(",", ":"))
    return hashlib.sha256(data.encode("utf-8")).hexdigest()


def brief_revision(text):
    m = re.search(r"^\s*[-*]?\s*版次\s*[:：]\s*(\d+)", load_common().own_names(text, "brief"), re.M)
    return int(m.group(1)) if m else None


def brief_is_locked(text):
    return bool(re.search(r"^\s*[-*]?\s*狀態\s*[:：]\s*LOCKED\b", load_common().own_names(text, "brief"), re.M))


def brief_locks(text):
    """[(rev, sha, snapshot path or None)] from whole `BRIEF_LOCKED rev=<n> sha=<64 hex> [snapshot=<path>]` lines, read
    like DISPATCH lines; the last one is the brief the PO locked."""
    return [(int(m.group(1)), m.group(2).lower(), m.group(3))
            for m in (BRIEF_LOCKED.fullmatch(line) for line in log_lines(text)) if m]


def load_brief(path, log_text=None, log_path=None, notes=None):
    """The brief to compare orders with: {"rows", "ambiguous", "problem", "revision", "label", "sha"}. With a log that
    has BRIEF_LOCKED lines, a brief that is not the latest locked one is replaced by that lock's snapshot (a draft is
    not the basis) when the snapshot is there with the logged hash; otherwise the brief is read and noted as
    依據待確認."""
    notes = notes if notes is not None else []
    data = pathlib.Path(path).read_bytes()
    text, label, sha = data.decode("utf-8-sig", errors="replace"), str(path), order_hash(data)
    locks = brief_locks(log_text) if log_text else []
    trusted = bool(locks) and locks[-1][1] == sha
    if locks and locks[-1][1] != sha:
        rev, locked, snap = locks[-1]
        snap_path = pathlib.Path(log_path).parent / snap if snap and log_path else None
        if snap_path and snap_path.is_file() and order_hash(snap_path.read_bytes()) == locked:
            notes.append(f"BRIEF: {path} is not the latest BRIEF_LOCKED (rev={rev} sha={locked[:12]}); a draft is not the "
                         f"basis: compared with the locked snapshot {snap}")
            text, label, sha = snap_path.read_bytes().decode("utf-8-sig", errors="replace"), snap, locked
            trusted = True
        else:
            notes.append(f"BRIEF_UNCONFIRMED: {path} is not the latest BRIEF_LOCKED (rev={rev} sha={locked[:12]}) and its "
                         f"snapshot {snap or '(none named)'} is missing or changed: 依據待確認")
    elif log_text is not None and not locks:
        notes.append("BRIEF: the log has no BRIEF_LOCKED line, so which brief the PO locked is 依據待確認 "
                     "(`gate_check.py --brief BRIEF.md --snapshot DIRECTOR/brief-history` prints it)")
    if not brief_is_locked(text):
        notes.append(f"BRIEF: {label} does not say 狀態：LOCKED; a draft is 依據待確認")
        trusted = False
    rows, ambiguous, problem = brief_table(text)
    # trusted (2.2, F08): the rows read are the latest BRIEF_LOCKED brief and say LOCKED; anything else is unconfirmed
    return {"rows": rows, "ambiguous": ambiguous, "problem": problem, "revision": brief_revision(text), "label": label,
            "sha": sha, "trusted": trusted}


def order_brief(text, notes=None):
    """(BRIEF_REVISION or None, {B: fingerprint} or None) of an order. A value in another form is noted and read as
    absent (shadow: never a problem). The fingerprints are a JSON object on the `BRIEF_FINGERPRINTS_V1 =` line; a
    trailing ` # comment` is allowed."""
    revision = pins = None
    rev = re.search(r"^[ \t]*BRIEF_REVISION[ \t]*=[ \t]*(\S*)", text, re.M)
    if rev and rev.group(1).isdigit():
        revision = int(rev.group(1))
    elif rev and notes is not None:
        notes.append(f"BRIEF_REVISION: not a number ({rev.group(1) or 'empty'}); read as absent")
    line = re.search(r"^[ \t]*BRIEF_FINGERPRINTS_V1[ \t]*=[ \t]*(.*)$", text, re.M)
    if line:
        m = re.search(r"\{.*\}", line.group(1))
        try:
            value = json.loads(m.group(0)) if m else None
        except ValueError:
            value = None
        if isinstance(value, dict) and all(isinstance(k, str) and isinstance(v, str) and HEX64.fullmatch(v)
                                           for k, v in value.items()):
            pins = value
        elif notes is not None:
            notes.append('BRIEF_FINGERPRINTS_V1: not a JSON object {"B-2": "<64 lower-case hex>"}; read as absent')
    return revision, pins


def order_traces(text):
    """(IDs on the TRACES_TO line, {AC: IDs of its 追溯 cell} or None when the AC table has no 追溯 column)."""
    line = re.search(r"^[ \t]*TRACES_TO[ \t]*=[ \t]*(.*)$", text, re.M)
    traced = ORDER_ID.findall(re.split(r"\s+#", line.group(1))[0]) if line else []
    rows = ac_table(text)
    per_ac = ({ac: ORDER_ID.findall(row.get("traces", "")) for ac, row in rows.items()}
              if any("traces" in row for row in rows.values()) else None)
    return traced, per_ac


def brief_domain(brief, extra=()):
    """The ID prefixes that are brief rows: those of the brief's rows, else of extra (an order's pins), else B."""
    names = (set(brief["rows"]) | brief["ambiguous"]) if brief else set()
    return {id_prefix(n) for n in names} or {id_prefix(n) for n in extra} or {"B"}


def brief_acs(b, per_ac):
    acs = [ac for ac, ids in (per_ac or {}).items() if b in ids]
    return ",".join(acs) if acs else "WHOLE_ORDER"


def brief_notes(order_text, order_path, brief, notes):
    """Shadow notes for one order against the brief: BRIEF_STALE for a pinned row that changed or is gone,
    BRIEF_UNCONFIRMED (依據未確認) for an ambiguous row, an order with no pins that traces brief rows, and a traced
    row without a pin. A raised 版次 with the rows unchanged is no note."""
    key = order_key(order_ids(order_text, order_path)) or "<WO-ID>"
    revision, pins = order_brief(order_text, notes)
    traced, per_ac = order_traces(order_text)
    rows, ambiguous, domain = brief["rows"], brief["ambiguous"], brief_domain(brief, pins or ())
    wanted = [b for b in dict.fromkeys(traced + [i for ids in (per_ac or {}).values() for i in ids])
              if id_prefix(b) in domain]
    if pins is None:
        if wanted:
            notes.append(f"BRIEF_UNCONFIRMED {key} {','.join(sorted(wanted, key=id_sort))}: {UNCONFIRMED}: the order has "
                         "no BRIEF_FINGERPRINTS_V1, so a changed brief row is not detected (`gate_check.py --brief "
                         "BRIEF.md` prints the lines to add)")
        return
    for b in sorted(set(wanted) | set(pins), key=id_sort):
        acs = brief_acs(b, per_ac)
        if b in ambiguous:
            notes.append(f"BRIEF_UNCONFIRMED {key} {b}: {UNCONFIRMED}: {brief['label']} lists {b} twice or not as 4 cells")
        elif b not in pins:
            notes.append(f"BRIEF_UNCONFIRMED {key} {b}: {UNCONFIRMED}: the order traces {b} but BRIEF_FINGERPRINTS_V1 "
                         "has no fingerprint for it")
        elif b not in rows:
            notes.append(f"BRIEF_STALE {key} {b} {acs}: {b} is no longer in {brief['label']}: 需求已取消，待調整範圍")
        elif brief_fingerprint(rows[b]) != pins[b]:
            same = revision is not None and revision == brief["revision"]
            notes.append(f"BRIEF_STALE {key} {b} {acs}: the brief row changed since the order pinned it (BRIEF_REVISION "
                         f"{revision if revision is not None else '?'}, brief 版次 "
                         f"{brief['revision'] if brief['revision'] is not None else '?'})"
                         + ("; 同版內容有變: the 版次 was not raised" if same else "") + ": 舊條件驗過，新條件待重驗")


def find_order_snapshot(folder, sha):
    """The file in folder whose order_hash is sha, or None."""
    for path in sorted(pathlib.Path(folder).iterdir()) if folder and pathlib.Path(folder).is_dir() else []:
        if path.is_file() and order_hash(path.read_bytes()) == sha:
            return path
    return None


def carried_notes(ac, name, bound, binding, notes):
    """Evidence carried over by EVIDENCE_EQUIVALENT (F-4): the brief rows this AC traced in the old order (found by its
    hash in --order-history) against the brief now (or the new order's pins without --brief)."""
    key = order_key(binding["ids"]) or "<WO-ID>"
    brief, history = binding.get("brief"), binding.get("history")
    old = find_order_snapshot(history, bound["sha"])
    if old is None:
        notes.append(f"BRIEF_UNCONFIRMED {key} {ac}: {name} is carried over from REVISION {bound['rev']} by "
                     f"EVIDENCE_EQUIVALENT, but the order it was recorded for (sha {bound['sha'][:12]}) is not in "
                     + (f"--order-history {history}" if history else "an --order-history folder")
                     + ", so its brief condition is not compared: 沿用依據未確認")
        return
    old_text = old.read_bytes().decode("utf-8-sig", errors="replace")
    _, old_pins = order_brief(old_text)
    traced, per_ac = order_traces(old_text)
    pinned = binding.get("pinned") or {}
    domain = brief_domain(brief, set(old_pins or ()) | set(pinned))
    for b in [b for b in (per_ac.get(ac, []) if per_ac is not None else traced) if id_prefix(b) in domain]:
        was = (old_pins or {}).get(b)
        now = (brief_fingerprint(brief["rows"][b]) if b in brief["rows"] else None) if brief else pinned.get(b)
        if was is None:
            notes.append(f"BRIEF_UNCONFIRMED {key} {b} {ac}: {name} is carried over from REVISION {bound['rev']}, whose "
                         f"order ({old.name}) pinned no fingerprint for {b}: 沿用依據未確認")
        elif now != was:
            notes.append(f"BRIEF_STALE {key} {b} {ac}: {name} was recorded for REVISION {bound['rev']} under the old "
                         f"condition of {b} and carried over by EVIDENCE_EQUIVALENT: 舊條件驗過，新條件待重驗")


def write_snapshot(data, folder, name):
    """(path, written) of folder/name holding data, written atomically: a temp file in the same folder, fsync, then a
    rename over the name. A file already there with the same hash is kept, so a retry writes nothing."""
    import importlib.util
    target = pathlib.Path(folder) / name
    if target.is_file() and order_hash(target.read_bytes()) == order_hash(data):
        return target, False
    spec = importlib.util.spec_from_file_location("dw_common", pathlib.Path(__file__).with_name("_common.py"))
    common = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(common)
    return common.write_bytes_atomic(target, data), True  # 3.0.0 G1: the shared atomic write


# ---- 6.0.0 (KI-477): what a new revision of an order asks less of ----
# Ideas: OpenSpec src/core/specs-apply.ts @ 4f1cfc7b (MIT, Copyright (c) 2025 FISSION AI INC), a rewrite names the cases it drops; SpecGuard, a
# requirement that is proven in a weaker way is a finding of its own. The program is our own.
BOUND = re.compile(r"(?P<le><=|≤|<|＜)[ \t]*(?P<a>\d[\d,]*(?:\.\d+)?)|(?P<ge>>=|≥|(?<![-=])>|＞)[ \t]*(?P<b>\d[\d,]*(?:\.\d+)?)")


def looser_bounds(old, new):
    """[(old limit, new limit)] of the comparisons in a cell (≤ ≥ < >) that let more through now. Only when both have the same limits in the same
    order; else, and for a limit written in words, the cell is shown old beside new and nothing says which is looser (6.1.0, KI-515)."""
    def read(text):
        rows = []
        for m in BOUND.finditer(text or ""):
            rows.append((bool(m["le"]), float((m["a"] or m["b"]).replace(",", "")), m[0].strip()))
        return rows
    before, after = read(old), read(new)
    if [row[0] for row in before] != [row[0] for row in after]:
        return []
    return [(b[2], a[2]) for b, a in zip(before, after) if (a[1] > b[1] if b[0] else a[1] < b[1])]


def ac_loosened(old, new):
    """([(AC, what it asks less)], [AC that is only worded differently, with each cell old → new]) of two revisions of an order. It reads columns, kinds and limits, never
    what a sentence means. An AC that only got another number is there."""
    before, after = ac_table(old), ac_table(new)
    checks, now = order_checks(old) or {}, order_checks(new) or {}
    core = lambda row: tuple(" ".join((row.get(k) or "").split()) for k in ("requirement", "how verified", "expected"))  # noqa: E731
    there, less, words = {core(row) for row in after.values()}, [], []
    for name, row in before.items():
        got = after.get(name)
        if got is None or core(got) != core(row) and core(row) in there:
            if core(row) not in there:
                less.append((name, "整條不見了：" + (row.get("requirement") or "")[:60]))
            continue
        kinds, found = [(r.get("type") or "").strip().upper() for r in (row, got)], len(less)
        if kinds[0] == "AUTO" and kinds[1] not in ("AUTO", ""):
            less.append((name, f"原本程式檢查，改成 {kinds[1][:20]}"))
        elif name in checks and name not in now and order_checks(new) is not None:
            less.append((name, "CHECKS 裡的檢查指令拿掉了"))
        for key, word in (("requirement", "要求"), ("how verified", "驗證方法"), ("expected", "預期")):
            a, b = (row.get(key) or "").strip(" -—"), (got.get(key) or "").strip(" -—")
            if a and not b:
                less.append((name, f"{word}空掉了（原本：{a[:40]}）"))
            less += [(name, f"{word}放寬：{x} → {y}") for x, y in looser_bounds(a, b)]
        if len(less) == found and (core(got) != core(row) or checks.get(name) != now.get(name) and name in now):
            cells = [f"「{(row.get(k) or '').strip()[:60]}」→「{(got.get(k) or '').strip()[:60]}」" for k in ("requirement", "how verified", "expected")
                     if " ".join((row.get(k) or "").split()) != " ".join((got.get(k) or "").split())]
            words.append(f"{name} {'，'.join(cells)}".strip())
    return less, words


def sent_before(text, path, data, folders):
    """(revision, text or None) of the version of this order that went out last and was another one than this, from the dispatch log beside it;
    None when none did. The text comes from the copies kept when it was looked at, else from git."""
    import subprocess  # noqa: PLC0415
    path = pathlib.Path(path).resolve()
    director = RUNTIME.tool_home(path.parent) or (path.parent.parent if path.parent.name == "orders" else path.parent)
    try:
        log = (pathlib.Path(director) / "DIRECTOR_LOG.md").read_text(encoding="utf-8-sig", errors="replace")
    except OSError:
        return None
    names, here, last = {n.upper() for n in order_ids(text, path)}, order_hash(data), None
    for m in re.finditer(r"^(?:[^|`\n]*\|[ \t]*)?DISPATCH[ \t]+([^\s|`]+?)(?:\.md)?[ \t]+rev=(\d+)[ \t]+sha=([0-9a-fA-F]{64})", log, re.M):
        if m[1].upper() in names and m[3].lower() != here:
            last = m[2], m[3].lower()
    if not last:
        return None
    for folder in folders:
        for file in pathlib.Path(folder).glob(f"*-{last[1]}.md") if folder and pathlib.Path(folder).is_dir() else ():
            return last[0], file.read_bytes().decode("utf-8-sig", errors="replace")

    def git(*args):
        done = subprocess.run(["git", "-C", str(path.parent), *args], capture_output=True, timeout=20, stdin=subprocess.DEVNULL)
        return done.stdout if done.returncode == 0 else b""
    try:
        for commit in git("log", "-40", "--format=%H", "--", path.name).decode().split():
            was = git("show", f"{commit}:./{path.name}")
            if was and order_hash(was) == last[1]:
                return last[0], was.decode("utf-8-sig", errors="replace")
    except (OSError, subprocess.SubprocessError):
        pass
    return last[0], None


def asks_less(text, path, data, snapshot=None):
    """The lines that say what this order asks less than the version that went out before; a reminder. A copy of what is looked at stays in the
    project's .dw_state/orders_sent (nobody has to keep one), so that the next revision has something to be compared with."""
    try:
        path = pathlib.Path(path).resolve()
        name, state = order_key(order_ids(text, path)) or path.stem, RUNTIME.project_state(path.parent)
        kept = state / "orders_sent" if state else None
        found = sent_before(text, path, data, [kept, snapshot, path.parent.parent / "order-history", path.parent / "order-history"])
        if kept:
            RUNTIME.ready_state_dir(state)
            write_snapshot(data, kept, f"{name}-rev{order_revision(text)}-{order_hash(data)}.md")
            mine = sorted(kept.glob(f"{name}-rev*.md"), key=lambda p: p.stat().st_mtime)
            for old in mine[:-20]:
                old.unlink()
        if not found:
            return []
        if found[1] is None:
            return [f"~ NOTE NOT_CHECKED 和上一次派出的 rev={found[0]} 比驗收條件：找不到那一版的原文（6.0.0 起會自動留一份）"]
        less, words = ac_loosened(found[1], text)
        ledger, said = sibling_tool("request_ledger"), ""
        base = pathlib.Path(RUNTIME.tool_home(path.parent) or path.parent.parent)
        for paper in ("DIRECTOR_LOG.md", "REQUESTS.md", "DECISION_REGISTER.md"):
            said += (base / paper).read_text(encoding="utf-8-sig", errors="replace") + "\n" if (base / paper).is_file() else ""
        told, out = ledger.looked_keys(said), []
        for ac, what in less:
            key = ledger.mark_of(name, ac, what)
            out += [f"~ WARN AC_LOOSER k{key} {name} {ac}（和派出的 rev={found[0]} 比）{what}"] if key not in told else []
        if out:
            out.append("    使用者要的或有理由的，在 DIRECTOR_LOG.md 寫「看過 k… 一句原因」就不再列；不是的補回去（只提醒，不擋）")
        return out + ([f"~ NOTE {name} 改寫過、程式看不出有沒有變鬆，自己對一次：{'、'.join(words[:12])}{f' 等 {len(words)} 條' if len(words) > 12 else ''}"] if words else [])
    except Exception as error:  # noqa: BLE001 - a reminder that cannot be made never stops a dispatch
        return [f"~ NOTE NOT_CHECKED 和上一次派出的版本比驗收條件：查的時候出錯（{type(error).__name__}）"]


def is_order(text, path=None):
    """A work order: it has the fixed block's `GOVERNANCE =` line (a report or a verdict has none), or (review P2-8:
    a hand-written order without that line) it sits in an orders/ folder, or its file name starts with `WO-<n>` and
    does not name a report, verdict, review, test request or resume file."""
    if re.search(r"^[ \t]*GOVERNANCE[ \t]*=", text, re.M):
        return True
    if path is None:
        return False
    path = pathlib.Path(path)
    if path.resolve().parent.name.lower() == "orders":
        return True
    return bool(re.match(r"WO-\d+(?!\d)", path.name, re.I)) and not re.search(
        r"REPORT|VERDICT|REVIEW|REQUEST|RESUME", path.name.upper())


def find_brief(order_path, brief=None):
    """The brief an order serves: --brief, else BRIEF.md in the order's folder, in DIRECTOR/ beside the order, or, for
    an order in an orders/ folder only, in the folder above (DIRECTOR/orders/ -> DIRECTOR/BRIEF.md). Any other folder
    above is not looked at: a brief of some other project higher up must not open this order's gate."""
    if brief:
        return pathlib.Path(brief)
    folder = pathlib.Path(order_path).resolve().parent
    above = folder.name.lower() == "orders"
    for place in (folder / "BRIEF.md", folder / "DIRECTOR" / "BRIEF.md") + ((folder.parent / "BRIEF.md",) if above else ()):
        if place.is_file():
            return place
    return folder.parent / "BRIEF.md" if above else folder / "BRIEF.md"


def director_of(order_path):
    """(DIRECTOR folder, found) of an order, by find_brief's rules (5.0.0 KI-089): DIRECTOR/orders/<WO>.md -> DIRECTOR;
    an order in a folder named DIRECTOR or holding DIRECTOR_LOG.md -> that folder; a folder with DIRECTOR/ beside the
    order -> that DIRECTOR. Before, the folder two levels up was taken whatever it was, so an order kept in DIRECTOR/
    itself read the log, the reviews and the evidence folder of the folder above. Not found: the order's own folder
    and found False, which the caller says out loud."""
    folder = pathlib.Path(order_path).resolve().parent
    if folder.name.lower() == "orders":
        return folder.parent, True
    if folder.name.upper() == "DIRECTOR" or (folder / "DIRECTOR_LOG.md").is_file():
        return folder, True
    if (folder / "DIRECTOR").is_dir():
        return folder / "DIRECTOR", True
    return folder, False


def load_spec_gate():
    import importlib.util
    spec = importlib.util.spec_from_file_location("dw_spec_gate", pathlib.Path(__file__).with_name("spec_gate.py"))
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def spec_gate_failed(order_path, brief=None):
    """3.0.0 (R6, C1): True when the spec gate does not pass for the order's brief; prints why, indented. A hard line:
    --warn does not soften it, and no brief at all fails. 5.1.0 (KI-313): when the user switched the gate off, one
    SPEC_GATE: OFF line instead (spec_gate.switched_off)."""
    lines, spec, card = [], load_spec_gate(), find_brief(order_path, brief)
    code = spec.run(card, out=lines.append)
    off = spec.switched_off(card, lines, [director_of(order_path)[0]]) if code else None
    if off:
        print(f"  {off}")
        return False
    if code:
        print("  FAIL SPEC_GATE: no DISPATCH line until the spec passes (tools/spec_gate.py)")
        print("\n".join("  " + line for line in lines))
    for line in lines:  # 5.0.0 C1A ruling 11: an approval without a transcript is a warning, not a failure
        if not code and line.strip().startswith("~ UNVERIFIED"):
            print(f"  WARN SPEC_GATE {line.strip()[2:]}")
    return bool(code)


def print_brief(path, folder=None, spec=None):
    """Print the brief's BRIEF_REVISION and BRIEF_FINGERPRINTS_V1 lines; with folder, write its snapshot and print the
    BRIEF_LOCKED line. True when the brief has no 編號 table."""
    data = pathlib.Path(path).read_bytes()
    text, sha = data.decode("utf-8-sig", errors="replace"), order_hash(data)
    rows, ambiguous, problem = brief_table(text)
    if problem:
        print(f"FAIL brief {path}\n  - {problem}")
        return True
    revision = brief_revision(text)
    print(f"BRIEF {path}: 版次 {revision if revision is not None else '?'}, {len(rows)} row(s), sha {sha}")
    print(f"  BRIEF_REVISION = {revision if revision is not None else '<版次>'}")
    print("  BRIEF_FINGERPRINTS_V1 = " + json.dumps({b: brief_fingerprint(rows[b]) for b in sorted(rows, key=id_sort)},
                                                  ensure_ascii=False))
    for b in sorted(ambiguous, key=id_sort):
        print(f"  ~ BRIEF_UNCONFIRMED {b}: {UNCONFIRMED}: listed twice or not as 4 cells; no fingerprint")
    if folder:
        target, written = write_snapshot(data, folder, f"{revision}-{sha}.md")
        print(f"  SNAPSHOT {target} ({'written' if written else 'already there, kept'})")
        if not (spec or load_spec_gate()).record_hashes(folder, [target.name]):  # 5.0.0 KI-219: brief-history/HASHES/
            print("  ~ HASHES/ 讀不出來，這次寫的快照沒有記進去；spec_gate check 會判 APPROVAL_BROKEN")
        print(f"  BRIEF_LOCKED rev={revision} sha={sha} snapshot={pathlib.Path(folder).name}/{target.name}")
    return False


def po_reviews(text):
    """The PO's product reviews in the Director's log, whole lines read like DISPATCH: `PO_PRODUCT_REVIEW <WO-ID>
    candidate=<7-40 hex> outcome=seen|changes|accepted [ref=<message>] [manifest=<64 hex>] [brief=B-2:<64 hex>,...]`
    (看過 / 要求修改 / 接受 read as the three outcomes). [{"order", "candidate", "outcome", "ref", "manifest", "brief",
    "problem", "line"}]; problem names what does not bind, or is None."""
    found = []
    for line in log_lines(text):
        m = PO_REVIEW.fullmatch(line)
        if not m:
            continue
        tokens = dict(token.split("=", 1) for token in m.group(2).split())
        brief, problem = {}, []
        for part in filter(None, tokens.get("brief", "").split(",")):
            b, _, fp = part.partition(":")
            if ORDER_ID.fullmatch(b) and HEX64.fullmatch(fp.lower()):
                brief[b] = fp.lower()
            else:
                problem.append(f"brief={part} is not B-n:<64 hex>")
        candidate = tokens.get("candidate", "").lower()
        if not re.fullmatch(r"[0-9a-f]{7,40}", candidate):
            problem.append("candidate= is not a commit (7 to 40 hex digits)")
        outcome = PO_OUTCOMES.get(tokens.get("outcome", ""))
        if outcome is None:
            problem.append("outcome= is not seen / changes / accepted")
        manifest = tokens.get("manifest", "").lower() or None
        if manifest is not None and not HEX64.fullmatch(manifest):
            problem.append("manifest= is not 64 hex digits")
        found.append({"order": m.group(1), "candidate": candidate, "outcome": outcome, "ref": tokens.get("ref"),
                      "manifest": manifest, "brief": brief, "problem": "; ".join(problem) or None, "line": line.strip()})
    return found


def rerun_records(text, held=None):
    """2.2 (F08): {(WO-ID, AC): [candidate, ...]} from whole `EVIDENCE_RERUN` lines: the Director reran the approved
    check of that AC on that candidate (evidence_record.py verify --rerun) and it passed. A line with brief=stale or
    brief=unconfirmed (the rerun's brief comparison, same as --match's) is not counted; held, when given, gets
    {(WO-ID, AC): [(candidate, state), ...]} for those lines."""
    found = {}
    for m in (RERUN.fullmatch(line) for line in log_lines(text)):
        if m and m.group(4) in (None, "ok"):
            found.setdefault((m.group(1), m.group(2)), []).append(m.group(3).lower())
        elif m and held is not None:
            held.setdefault((m.group(1), m.group(2)), []).append((m.group(3).lower(), m.group(4)))
    return found


def acceptance_identity(record):
    """The product a PO_ACCEPTANCE record is about: (candidate_id, commit, entry, entry_sha256, manifest_sha256).
    Any value that is not text is kept as its JSON text, so a malformed record never raises here."""
    def get(key):
        value = record.get(key)
        if not isinstance(value, str):
            return None if value is None else json.dumps(value, sort_keys=True, ensure_ascii=False)
        return value if key in ("candidate_id", "entry") else value.lower()
    return tuple(get(key) for key in ("candidate_id", "commit", "entry", "entry_sha256", "manifest_sha256"))


def acceptance_product(record, root):
    """2.2 (F09): (problems, unchecked) of the product files a bound record names, from root. problems: the entry is
    not a file inside root, or a file's hash is not the recorded one. unchecked: what could not be compared."""
    problems, unchecked = [], []
    root = pathlib.Path(root).resolve()
    for key, digest_key, needed in (("entry", "entry_sha256", True), ("manifest", "manifest_sha256", False)):
        name = record.get(key)
        if name is None and not needed:
            unchecked.append("manifest 沒列路徑（只有 manifest_sha256），沒核對")
            continue
        if not (isinstance(name, str) and name.strip()):
            problems.append(f"{key} is not a path")
            continue
        path = pathlib.Path(os.path.realpath(root / name))
        if path != root and root not in path.parents:
            problems.append(f"{key} {name} is outside the product folder {root}")
        elif not path.is_file():
            problems.append(f"{key} {name} not found under {root}")
        elif record.get(digest_key) is None:
            unchecked.append(f"{key} 沒有 {digest_key}，內容沒核對")
        elif hashlib.sha256(path.read_bytes()).hexdigest() != str(record[digest_key]).lower():
            problems.append(f"{key} {name} does not hash to {digest_key} {str(record[digest_key])[:12]}: the product changed")
    return problems, unchecked


def shared_replies(records):
    """2.2 (F09): reply_ref -> the products that use it, for a reply used for two different products. Only records
    that pass acceptance_problems() count: a malformed one is already UNBOUND_PO_REPLY on its own."""
    used = {}
    for record in records:
        if (isinstance(record, dict) and isinstance(record.get("reply_ref"), str) and record["reply_ref"].strip()
                and not acceptance_problems(record)):
            used.setdefault(record["reply_ref"], set()).add(acceptance_identity(record))
    return {ref: ids for ref, ids in used.items() if len(ids) > 1}


def acceptance_records(text):
    """(records, problem) of a PO_ACCEPTANCE.json: one object, a list of them, or {"records": [...]}."""
    try:
        data = json.loads(text)
    except ValueError as error:
        return [], f"not JSON ({error})"
    if isinstance(data, dict) and isinstance(data.get("records"), list):
        data = data["records"]
    if isinstance(data, dict):
        data = [data]
    return (data, None) if isinstance(data, list) else ([], "not a JSON object or list")


def acceptance_problems(record, candidate=None):
    """What keeps one PO_ACCEPTANCE record from binding the PO's reply to one product: candidate ID, commit (40 hex),
    entry file, manifest SHA-256 and the message it was offered in; an outcome needs the reply's message too."""
    if not isinstance(record, dict):
        return ["not a JSON object"]
    out = []
    if record.get("schema") != PO_ACCEPTANCE_SCHEMA:
        out.append(f"schema is {json.dumps(record.get('schema'), ensure_ascii=False)}, not {PO_ACCEPTANCE_SCHEMA}")
    for key in ("candidate_id", "entry", "offered_message_ref"):
        if not (isinstance(record.get(key), str) and record[key].strip()):
            out.append(f"{key} missing")
    commit = record.get("commit")
    if not (isinstance(commit, str) and re.fullmatch(r"[0-9a-fA-F]{40}", commit)):
        out.append("commit is not 40 hex digits")
    elif candidate and commit.lower() != candidate:
        out.append(f"commit {commit[:12]} is not the --candidate {candidate[:12]}")
    for key, needed in (("manifest_sha256", True), ("entry_sha256", False)):
        value = record.get(key)
        if (value is not None or needed) and not (isinstance(value, str) and HEX64.fullmatch(value.lower())):
            out.append(f"{key} is not 64 hex digits")
    outcome = record.get("outcome")
    if outcome is not None and not (isinstance(outcome, str) and outcome in PO_OUTCOMES):
        out.append("outcome is not seen / changes / accepted / null")
    elif outcome is not None and not (isinstance(record.get("reply_ref"), str) and record["reply_ref"].strip()):
        out.append("an outcome without reply_ref: the PO's reply is not bound to a message")
    return out


def check_po_acceptance(text, notes, candidate=None, root=None):
    """PO_ACCEPTANCE.json (題4 P-2), notes only: each record bound, or UNBOUND_PO_REPLY with what it lacks. A file with
    no record to read (empty, not JSON) is a problem (3.0.0 G2): nothing was checked.
    root (2.2, F09): the folder the entry and manifest paths are read from; None skips the product check."""
    records, problem = acceptance_records(text)
    if problem:  # 3.0.0 (G2): no record could be read, so nothing was checked; that is never OK
        return [f"INVALID PO_ACCEPTANCE file: {problem}; no record read"]
    if not records:
        notes.append("PO_ACCEPTANCE: no record")
    shared = shared_replies(records)
    for n, record in enumerate(records, 1):
        tag = record.get("candidate_id") if isinstance(record, dict) and isinstance(record.get("candidate_id"), str) \
            and record["candidate_id"].strip() else f"#{n}"
        bad = acceptance_problems(record, candidate)
        unchecked = []
        if not bad and root is not None:
            more, unchecked = acceptance_product(record, root)
            bad += more
        if not bad and isinstance(record.get("reply_ref"), str) and record["reply_ref"] in shared:
            bad.append(f"reply_ref {record['reply_ref']} is used for {len(shared[record['reply_ref']])} different products; "
                       "one reply binds one product")
        if bad:
            notes.append(f"UNBOUND_PO_REPLY {tag}: {'; '.join(bad)}")
        else:
            outcome = PO_OUTCOMES.get(record.get("outcome") or "")
            state = {"seen": "看過", "changes": "看過，要求再改", "accepted": "已驗收"}.get(outcome, "已送出，還沒回覆")
            if unchecked or root is None:
                state = (f"PO 回覆 {outcome}，成品待核對（" + ("；".join(unchecked) or "沒核對入口檔") + "）") if outcome \
                    else state + "（成品待核對）"
            notes.append(f"PO_ACCEPTANCE {tag}: {record['commit'][:12]} {record['entry']}: {state} "
                         f"({record.get('reply_ref') or record['offered_message_ref']})")
    return []


def verdict_record_notes(text, order_path, report_path, notes):
    """A verdict's optional `ORDER_SHA256:` / `REPORT_SHA256:` lines against the --match order and report now."""
    for key, path, what in (("ORDER_SHA256", order_path, "order"), ("REPORT_SHA256", report_path, "report")):
        m = re.search(rf"^\s*{key}\s*[:=]\s*(\S*)", text, re.M)
        if not m:
            continue
        value = m.group(1).strip("`").lower()
        if path is None or not pathlib.Path(path).is_file():
            notes.append(f"VERDICT_RECORD: {key} given, but no --match {what} to compare it with")
            continue
        now = order_hash(pathlib.Path(path).read_bytes())
        if not HEX64.fullmatch(value):
            notes.append(f"VERDICT_RECORD: {key} is not 64 hex digits: {value or 'empty'}")
        elif value != now:
            notes.append(f"VERDICT_RECORD: {key} {value[:12]} is not the {what}'s hash now ({now[:12]}); the verdict "
                         f"judged another {what}")


def order_binding(data, path=None):
    """(binding, problem): what `evidence_record.py run --order` writes into a record's `order` field, {"id", "rev",
    "sha", "path"}. sha is order_hash of the file's bytes, the hash `--hash` prints for the DISPATCH line, so a record
    and a dispatch name an order the same way (G03b). problem: the order has no ID, or its title and file name differ."""
    text = data.decode("utf-8-sig", errors="replace")
    ids, problem = order_identity(text, path)
    if problem or not ids:
        return None, problem or "order: no title or file name to take its ID from"
    return {"id": order_key(ids), "rev": int(order_revision(text)), "sha": order_hash(data),
            "path": str(pathlib.Path(path).resolve()) if path is not None else None}, None


def dispatch_for(dispatch, ids):
    """(name, (rev, sha)) of the latest DISPATCH line for any of an order's names, or None."""
    hits = [(name, value) for name, value in dispatch.items() if name in ids]
    return hits[-1] if hits else None


def check_dispatch(order_text, order_path, now, dispatch, log_name, problems, notes):
    """The order's hash now against the hash the Director logged when dispatching it. Given a log, an order with no
    DISPATCH line fails in every governance: GOVERNANCE, REVISION and the ID are the order's own claim until its hash
    equals a dispatched one, so a worker cannot lower the mode or rename the order to skip the check."""
    ids = order_ids(order_text, order_path)
    hit = dispatch_for(dispatch, ids)
    if hit is None:
        line = f"DISPATCH {order_key(ids) or '<WO-ID>'} rev={order_revision(order_text)} sha={now}"
        problems.append(f"DISPATCH: no line for {' / '.join(ids) or order_path} in {log_name}; an order the log does not "
                        f"show as dispatched is not reviewed against it (the Director logs `{line}` when dispatching)")
        return
    name, (rev, sha) = hit
    if rev != order_revision(order_text):
        problems.append(f"DISPATCH: the latest line for {name} logs rev={rev}, the order is at REVISION "
                        f"{order_revision(order_text)}; log a DISPATCH line for this revision when dispatching it")
    if sha != now:
        problems.append(f"DISPATCH: the order's hash now ({now[:12]}) is not the one logged at dispatch "
                        f"({sha[:12]}, {name} rev={rev}); the order changed after dispatch: compare its 變更紀錄, "
                        "and treat the report's ORDER_SHA256 as matching a changed order")


def check_resume(text, notes):
    problems = []
    head = [line for line in text.splitlines() if line.strip()][:4]
    for n, key in enumerate(RESUME_HEADER):
        m = re.fullmatch(rf"{key}\s*:\s*(.*)", head[n]) if n < len(head) else None
        if not m:
            problems.append(f"line {n + 1} of the header must be `{key}: ...`")
        else:
            filled(key, m.group(1), problems)
    updated = re.search(r"^UPDATED\s*:\s*(.*)$", text, re.M)
    if not updated or not re.search(r"\d{4}-\d{2}-\d{2}", updated.group(1)):
        problems.append("UPDATED: missing or without a date (read it from `date`)")
    return problems


def size_tool():
    """memory_size_check.py from this folder: one source for the size rule (2.2.2)."""
    import importlib.util
    spec = importlib.util.spec_from_file_location("gate_check_memory_size",
                                                  pathlib.Path(__file__).resolve().parent / "memory_size_check.py")
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def resume_size(raw, max_bytes=None, max_line_bytes=None):
    """2.2.2: `RESUME_SIZE ...` when a RESUME_STATE's bytes are over the limits (default 20480 bytes, lines 4096 bytes:
    docs/06; every resume reads the whole file), else None. Shadow unless --strict."""
    tool = size_tool()
    default_bytes, default_line = tool.LIMITS["resume"]
    max_bytes = default_bytes if max_bytes is None else max_bytes
    max_line_bytes = default_line if max_line_bytes is None else max_line_bytes
    facts = tool.measure(raw)
    over = tool.over_limits(facts, max_bytes, max_line_bytes)
    if not over:
        return None
    return (f"RESUME_SIZE {facts['bytes']} bytes (limit {max_bytes}), ~{facts['tokens']} tokens, longest line "
            f"{facts['longest_line']}: {facts['longest_bytes']} bytes (limit {max_line_bytes}); over: {', '.join(over)}; "
            "move old sections word for word to RESUME_HISTORY_<YYYYMMDD>.md beside it: resume_archive.py, dry-run "
            "first (docs/06)")


def resume_limits_for(path, config, notes):
    """The limits for one RESUME_STATE: --config, else director_work.json beside the file, else the defaults."""
    found = pathlib.Path(config) if config else pathlib.Path(path).resolve().parent / "director_work.json"
    if not config and not found.is_file():
        return None, None
    return size_tool().config_limits(found, notes)


def check_order(text, notes, roots=(), sent=False):
    problems = []
    for key in ORDER_FIELDS:
        m = re.search(rf"^\s*{re.escape(key)}\s*=\s*(.*)$", text, re.M)
        if not m:
            problems.append(f"{key}: missing")
        elif filled(key, m.group(1), problems) and key == "GOVERNANCE" and m.group(1).strip() not in GOVERNANCE:
            problems.append(f"GOVERNANCE: must be one of {', '.join(GOVERNANCE)}")
    check_paths("SCOPE", text, problems, notes, roots)
    check_paths("FORBIDDEN", text, problems, notes, roots)
    comment_notes(text, notes)
    required_changes(text, problems, notes, roots)
    rows = ac_table(text, problems)
    if not rows:
        problems.append("acceptance: no AC-<n> row")
    for ac, row in rows.items():
        for name in ("requirement", "how verified", "expected"):
            cell = row.get(name, "")
            if filled(f"{ac} {name}", cell, problems) and UNFILLED.fullmatch(cell):
                problems.append(f"{ac} {name}: not written yet: {cell.strip()}")
        if "type" in row and row["type"] not in AC_STATUSES:
            problems.append(f"{ac} 類型: must be one of {', '.join(AC_STATUSES)}, got: {row['type'] or 'empty'}")
    sample = next(iter(rows.values()), {})
    if rows and "type" not in sample:
        notes.append(f"acceptance: no 類型 column; give each AC one of {' / '.join(AC_STATUSES)}")
    if {"actual", "evidence", "status"} & sample.keys():
        notes.append("acceptance: 實際 / 證據 / 狀態 belong in the TASK REPORT's ACCEPTANCE table, not in the order")
    new = (rules_version(text) or (0,)) >= ROWS_FROM
    if sent and not new:  # 6.1.0 (KI-515): approved under older rules and not changed since: work that is under way does not stop at an upgrade
        vague = [p for p in problems if ": vague entry: " in p]
        problems = [p for p in problems if p not in vague]
        notes += ["這張在舊版已經派出、內容沒變，照當時的規則，不重驗驗收列和檔名"] + vague
    checks = order_checks(text, problems)
    for ac in sorted(checks or {}):
        kind = rows.get(ac, {}).get("type") or "AUTO"
        if ac not in rows:
            problems.append(f"CHECKS: {ac} is not an acceptance criterion of this order")
        elif kind != "AUTO" and kind in AC_STATUSES:  # a type outside the vocabulary is reported above
            problems.append(f"CHECKS: {ac} is {kind}; only an AUTO criterion has a check to rerun")
    if new or not sent:
        made = re.search(r"(?m)^REQUIRED_CHANGES:[ \t]*\n-[ \t]+`?([^\s`]+\.\w+)", text)
        short = {ac: row_lacks(ac, row, checks or {}, made and made[1]) for ac, row in rows.items() if row.get("type", "AUTO" if new else "") == "AUTO"}
        for ac, lacks in short.items():
            if lacks:
                problems.append(f"{ac}: 判不出過不過：{'；'.join(lacks)}；要人看的，類型改成 REVIEW")
        for ac, row in rows.items():  # an older form without types: the three cells together
            if "type" not in row and not new and ac not in (checks or {}) and not SEEN.search(" ".join(row.get(name, "") for name in ("requirement", "how verified", "expected"))):
                problems.append(f"{ac}: 判不出過不過：三格都沒有查得到的東西；加「類型」欄，或在 CHECKS: 下加一行 `- {ac}: [\"python\", \"-I\", \"-m\", \"unittest\"]`")
    if RUNTIME.order_level(text)[0] == "Strict":
        unchecked = [ac for ac, row in rows.items() if (row.get("type") or "AUTO") == "AUTO" and ac not in (checks or {})]
        if unchecked:
            notes.append(f"CHECKS: Strict order without an approved check for AUTO {', '.join(unchecked)}; add "
                         '`CHECKS:` with `- AC-n: ["program", "arg"]` so `evidence_record.py verify --rerun --order` '
                         "runs the check the Director approved")
    revision = re.search(r"^[ \t]*REVISION[ \t]*=[ \t]*(\S*)", text, re.M)
    if not revision:
        notes.append("REVISION: missing; start at 1 and log every later change under 變更紀錄")
    elif not revision.group(1).isdigit():
        problems.append(f"REVISION: must be a number, got: {revision.group(1) or 'empty'}")
    else:
        for n in range(2, int(revision.group(1)) + 1):
            if not re.search(rf"^\|\s*{n}\s*\|", text, re.M):
                problems.append(f"REVISION {revision.group(1)}: 變更紀錄 has no row for revision {n}")
    if not re.search(r"^\s*TRACES_TO\s*=", text, re.M):
        notes.append("TRACES_TO: missing; name the requirement or decision IDs this order serves, or NONE")
    for key in ("DELIVERABLES", "STOP_RULES"):
        m = re.search(rf"{key}\s*[:：=]\s*(.*)", text)
        if not m:
            problems.append(f"{key}: missing")
        else:
            filled(key, m.group(1), problems)
    return problems + thought_problems(text)


NEW_FORM = (6, 0, 0)  # an order written for these rules or later has the six parts and the 想過 line; an older one is not asked for them
THOUGHT = re.compile(r"^[ \t]*(?:[-*][ \t]+)?(?:\*\*)?(?:想過|THOUGHT)(?:\*\*)?[ \t]*[:：=][ \t]*(.*(?:\n(?![ \t]*(?:$|\||#|\*\*\d|---)).+)*)", re.M)
NO_WORDS = re.compile(r"[\s\-—–.。?？…]*|TODO|TBD|待補|待確認|未定|無|沒有|不用|不需要|x|n/?a|none", re.I)
KNOWN = "新的工作線寫外面有沒有現成的（用什麼做、怎麼做、怎麼驗），小修改寫「不用查：原因」"  # KI-569: word for word in templates/WORK_ORDER.md and docs/02
SIX_PARTS = {1: "為什麼做", 3: "已經知道什麼", 5: "怎麼看成品"}  # 2, 4 and 6 are held by the acceptance table, SCOPE / FORBIDDEN and STOP_RULES


def no_words(value):
    """Nothing is said there: empty, only <placeholders>, or one of the words that stand for nothing."""
    return NO_WORDS.fullmatch(PLACEHOLDER.sub("", re.sub(r"<!--.*?-->", "", value, flags=re.S)).strip(" \t\r\n，,;；。*`")) is not None


def thought_problems(text):
    """6.0.0 (KI-398, KI-384): what an order for DW 6 leaves blank of the parts no other check holds: 想過 (what was compared, why this way, what
    else has the same problem), why, what is known, how the result is looked at, and why each file of the index is to be read. Whether the
    words are good is the Director's to judge; here only that there are any."""
    if (rules_version(text) or (0,)) < NEW_FORM:
        return []
    problems, thought = [], THOUGHT.search(text)
    if thought is None or no_words(thought.group(1)):
        problems.append("想過: " + ("missing" if thought is None else "empty") + "（寫比過哪些做法、為什麼選這個、同樣的問題還有哪些；他直接給了做法就寫「照他說的：<原話>」；只跑驗證就寫「不用，只跑驗證」；改錯字這種小東西不用開工單）")
    for number, name in SIX_PARTS.items():
        part = re.search(rf"^\*\*{number}\.[^\n]*\*\*[ \t]*\n(.*?)(?=^\*\*\d\.|^---|^#|\Z)", text, re.M | re.S)
        said = [l for l in part.group(1).splitlines() if not THOUGHT.match(l) and not l.lstrip().startswith("|")] if part else []
        rows = [l for l in part.group(1).splitlines() if l.lstrip().startswith("|")][2:] if part else []
        if part and no_words("\n".join(said)) and all(no_words(c) for l in rows for c in split_cells(l)):
            problems.append(f"第 {number} 欄 {name}: empty（{KNOWN if number == 3 else '真的沒有就寫「沒有，因為…」'}）")
    for key in ("ISSUED_BY", "PRIMARY_WORKER", "MODEL / EFFORT", "FALLBACK", "BASE_REF"):
        said = (order_value(text, key) or "").strip()
        if said and re.fullmatch(r"(?i)TODO|TBD|待補|待確認|未定|x|[-—?？]+", said):
            problems.append(f"{key}: {said} says nothing yet")
    index = re.search(r"^\|[^\n]*這張要用的重點[^\n]*\n\|[-| :\t]+\n((?:\|[^\n]*\n?)*)", text, re.M)
    for row in index.group(1).splitlines() if index else []:
        cells = split_cells(row)
        if len(cells) >= 3 and not no_words(cells[0]) and no_words(cells[2]):
            problems.append(f"資料索引 {cells[0].strip()}: 沒寫這張要用它的哪個重點")
    return problems


def prior_art_problems(text, order_path, strict, notes):
    """4.0.0 (P-RESEARCH, R-04), 5.0.0 (S8, KI-155, KI-129): the C0 survey of one order, checked by
    tools/prior_art_check.py (survey: NO_PRIOR_ART, PRIOR_ART_TOO_THIN, C0_NO_EXTERNAL, the NONE_FOUND / N/A outs).
    Held for an order with DW_RULES = 4.0.0 or later, with --strict, or once DIRECTOR_LOG.md has DW4_GRACE_END
    (then an order without DW_RULES also fails DW_RULES_MISSING); an older order in the grace only gets WARN notes."""
    over = PRIOR_ART.grace_over(order_path)
    held, unclear = PRIOR_ART.rules_held(text, order_path)
    enforced = strict or held or over
    notes += [unclear] if unclear and not enforced else []
    problems = PRIOR_ART.rules_header_problems(text, order_path, over)
    return PRIOR_ART.survey(text, order_path, enforced, PRIOR_ART_MIN, problems, notes, problems if strict else None)


def report_fields(text):
    fields, key = {}, None
    for line in text.splitlines():
        m = re.match(r"\s*([A-Z][A-Z_]+)(?:（[^）]*）)?\s*:\s*(.*)$", line)
        if m:
            key = m.group(1)
            fields[key] = m.group(2)
        elif key and not line.startswith(("```", "#")):
            fields[key] += " " + line.strip()
    return fields


OUTPUT_FENCE = re.compile(r"^[ \t]*```[^\n]*\n(.*?)^[ \t]*```", re.M | re.S)
FILE_WORD = re.compile(r"(?:[A-Za-z]:[\\/])?[\w.~\-][\w.~\-\\/]*\.[A-Za-z0-9]{1,8}\b")
SHOT = re.compile(r"\.(png|jpe?g|gif|webp|bmp)$", re.I)


PAGED = re.compile(r"\bhas_more\W{0,3}\s*[:=]\s*true\b|\bnext_(?:cursor|offset|page)\W{0,3}\s*[:=]\s*"
                   r"(?!null\b|none\b|nil\b|\"\"|''|0\b|-\s*$)[\"']?\w|"
                   r"\bpage\s+1\s+of\s+(?:[2-9]|\d{2,})\b|第\s*1\s*頁\s*[／/]\s*共\s*(?:[2-9]|\d{2,})\s*頁", re.I | re.M)
ALL_PAGES = re.compile(r"\bPAGES:\s*(\d+)\s*/\s*\1\b", re.I)


def unread_pages(text):
    """4.0.0 B7 (L-400-02): the line with the first sign of paged content read only part way, or None when `PAGES: n/n` says every page was read.
    The signs are what programs print; a sentence about something else that holds one goes once the Director read it (`report_words`)."""
    hit = None if ALL_PAGES.search(text) else PAGED.search(text)
    return hit and text[text.rfind("\n", 0, hit.start()) + 1:].partition("\n")[0].strip()


def real_output(text, folder=None):
    """4.0.0 B7 (N13): the real output a report names: [(kind, what)] with kind output_block, screenshot or file. A
    file counts when it exists from the report's folder, the current folder or as an absolute path. 5.0.0 (KI-112):
    the current folder counts only inside the report's workspace (stop_gate.output_roots of its DIRECTOR folder, else
    of the report's folder): a file of the same name in an unrelated checkout is not this report's output."""
    found = []
    for block in OUTPUT_FENCE.finditer(text):
        body = block.group(1)
        if body.strip() and not re.search(r"^[ \t]*RESULT[ \t]*:", body, re.M):
            found.append(("output_block", body.strip().splitlines()[0][:60]))
    bases = [pathlib.Path(folder)] if folder else [pathlib.Path.cwd()]
    if folder:  # 5.0.0 (KI-112, B9c ruling 2): the current folder only inside the workspace, by stop_gate's own rule
        home, known = director_of(pathlib.Path(folder) / "report.md")
        up = pathlib.Path(folder).resolve().parent
        if not known and up.name.upper() == "DIRECTOR":  # DIRECTOR/reports/<report>.md
            home = up
        bases += [b for b in sibling_tool("stop_gate").output_roots(home) if b not in bases]
    for word in sorted(set(FILE_WORD.findall(text))):
        path = pathlib.Path(word.strip(".").replace("\\", "/"))
        try:
            hit = path.is_file() if path.is_absolute() else any((b / path).is_file() for b in bases)
        except (OSError, ValueError):
            hit = False
        if hit:
            found.append(("screenshot" if SHOT.search(word) else "file", word))
    return found


def check_report(text, notes, folder=None):
    problems = []
    fields = report_fields(text)
    if "TASK_ID" not in text or "HEAD" not in text:
        problems.append("TASK_ID / HEAD: missing")
    for key in REPORT_FIELDS:
        if key not in fields:
            problems.append(f"{key}: missing")
        else:
            filled(key, fields[key], problems)
    problems += skeleton_left(fields)
    result = fields.get("RESULT", "").strip()
    if result and result not in REPORT_RESULTS:
        problems.append(f"RESULT: must be exactly one of {', '.join(REPORT_RESULTS)}, got: {result}")
    scope = re.sub(r"^SCOPE_CHECK:\s*", "", fields.get("SCOPE_CHECK", "").strip())  # the pasted last line keeps its prefix
    if scope and not scope.startswith(("PASS", "VIOLATION", "NOT_RUN")) and not blank(scope):
        problems.append("SCOPE_CHECK: must start with PASS, VIOLATION or NOT_RUN (the last line of scope_check.py)")
    if fields.get("EVIDENCE", "").strip() == "NONE":
        problems.append("EVIDENCE: a bare NONE needs a reason: `NONE: why`")
    if result == "PASS":
        if "NOT_RUN" in fields.get("TESTS", ""):
            problems.append("RESULT PASS with NOT_RUN in TESTS: a skipped test is not a pass")
        if scope.startswith("VIOLATION"):
            problems.append("RESULT PASS with a scope violation")
        if scope.startswith("NOT_RUN"):
            problems.append("RESULT PASS with SCOPE_CHECK NOT_RUN: the scope was not checked")
        if not real_output(text, folder):
            problems.append("RESULT PASS with no real output (4.0.0 N13): name a file that exists (log, evidence "
                            "record, screenshot) or paste the command output in a ``` block")
        paged = unread_pages(text)
        if paged:
            problems.append(f"RESULT PASS on paged content read part way ({paged!r}, L-400-02): read to the last page "
                            "and write `PAGES: n/n`")
    check_head(text, problems, notes)
    check_header_once(text, problems)
    if not ac_table(text, problems):
        notes.append("ACCEPTANCE: no table; give each AC of the order its own row and check it with --match")
    return problems


def report_head_values(text):
    """Every value a report writes as HEAD, in order: the value after `HEAD:`, or its place in
    `TASK_ID / ... / HEAD / WORKTREE_CLEAN: ... / <value> / yes` (counted from the right, so a branch name with slashes
    does not shift it)."""
    found = []
    for line in text.splitlines():
        keys, sep, values = line.partition(":")
        names = [key.strip() for key in keys.split("/")]
        if sep and "HEAD" in names:
            parts = [value.strip() for value in values.split("/")]
            back = len(names) - names.index("HEAD")
            if len(parts) >= back:
                found.append(parts[-back])
    return found


def report_head_value(text):
    """The first value a report writes as HEAD; None when no line names HEAD."""
    values = report_head_values(text)
    return values[0] if values else None


HEADER_ONCE = ("ORDER", "ORDER_SHA256", "RESULT")


def check_header_once(text, problems):
    """A report names its commit, order, order hash and result once (G02b): a second line could say something else."""
    heads = report_head_values(text)
    if len(heads) > 1:
        problems.append(f"HEAD: the report names HEAD {len(heads)} times ({', '.join(v[:12] or 'empty' for v in heads)}); "
                        "write it once")
    for key in HEADER_ONCE:
        lines = re.findall(rf"^[ \t]*{key}[ \t]*:", text, re.M)
        if len(lines) > 1:
            problems.append(f"{key}: the report has {len(lines)} {key}: lines; write it once")


def report_head(text):
    """The commit a report names, lower-case, or None when the HEAD value is not 7 to 40 hex digits."""
    value = report_head_value(text)
    return value.lower() if value and SHA.fullmatch(value) else None


def check_head(text, problems, notes, strict=False):
    """HEAD must be a commit hash (7 to 40 hex digits): a problem for a Strict order, otherwise a note."""
    value = report_head_value(text)
    if value is not None and not SHA.fullmatch(value):
        (problems if strict else notes).append(f"HEAD: {value or 'empty'} is not a commit hash (7 to 40 hex digits)")
    return value


def required_changes(text, problems, notes=None, roots=()):
    """An optional REQUIRED_CHANGES list must be concrete and lie inside SCOPE and outside FORBIDDEN."""
    required = parse_list(text, "REQUIRED_CHANGES")
    if required is None:
        return
    check_paths("REQUIRED_CHANGES", text, problems, [] if notes is None else notes, roots)
    import importlib.util
    spec = importlib.util.spec_from_file_location("scope_check", pathlib.Path(__file__).resolve().parent / "scope_check.py")
    scope_check = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(scope_check)
    scope = [scope_check.glob_regex(g) for g in parse_list(text, "SCOPE") or [] if g != "NONE"]
    forbidden = [(g, scope_check.glob_regex(g)) for g in parse_list(text, "FORBIDDEN") or [] if scope_check.names_files(g)]
    for item in required:
        path = scope_check.without_note(item).lstrip("/")
        rule = next((g for g, rx in forbidden if rx.fullmatch(path)), None)
        if rule:
            problems.append(f"REQUIRED_CHANGES: {item} is FORBIDDEN ({rule}); the order cannot be done")
        elif item != "NONE" and not any(rx.fullmatch(path) for rx in scope):
            problems.append(f"REQUIRED_CHANGES: {item} is outside SCOPE; the order cannot be done")


def evidence_module():
    """evidence_record.py next to this file, for its record checks."""
    import importlib.util
    path = pathlib.Path(__file__).resolve().parent / "evidence_record.py"
    spec = importlib.util.spec_from_file_location("evidence_record", path)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def check_binding(ac, name, record, binding, problems, notes, strict):
    """The record's `order` field (evidence_record.py run --order) against the order now (G03b). binding: {"ids", "rev",
    "sha", "path", "equivalent"} of the order and the log's EVIDENCE_EQUIVALENT lines. A bound record must be for this
    order at this revision and hash, or an EVIDENCE_EQUIVALENT line must carry it over. An unbound record is accepted
    with a warning at REVISION 1; from REVISION 2 it may answer an earlier revision, which fails Strict."""
    bound, rev, now, ids = record.get("order"), binding["rev"], binding["sha"], binding["ids"]
    key, fix = order_key(ids) or "<WO-ID>", f"evidence_record.py run --order \"{binding['path'] or '<order>'}\""
    out = problems if strict else notes
    if bound is None:
        if rev == 1:
            notes.append(f"{ac}: {name}: WARN evidence not bound to the order (recorded without --order); "
                         "from the next MAJOR version `evidence_record.py run --order` is required")
        else:
            out.append(f"{ac}: {name}: not bound to an order revision and the order is at REVISION {rev}, so it may "
                       f"answer an earlier one; " + ("Strict: " if strict else "") + f"record again with `{fix}`")
        return
    same_order = bound["id"] in ids or bool(id_prefixes([bound["id"]]) & id_prefixes(ids))
    if not same_order:
        out.append(f"{ac}: {name}: recorded for order {bound['id']}, this order is {key}; record again with `{fix}`")
        return
    if (bound["rev"], bound["sha"]) == (rev, now):
        return
    carried = any((eid in ids or id_prefixes([eid]) & id_prefixes(ids)) and (old_rev, old_sha, new_rev) == (bound["rev"], bound["sha"], rev)
                  for eid, old_rev, old_sha, new_rev in binding["equivalent"])
    if not carried:
        out.append(f"{ac}: {name}: recorded for {bound['id']} REVISION {bound['rev']} (sha {bound['sha'][:12]}), the order "
                   f"is REVISION {rev} (sha {now[:12]}); record again with `{fix}`, or the Director logs the whole line "
                   f"`EVIDENCE_EQUIVALENT {key} rev={bound['rev']} sha={bound['sha']} to rev={rev}`")
    elif binding.get("history") or binding.get("brief"):  # 2.1: the keys evidence_record.py's binding does not have
        carried_notes(ac, name, bound, binding, notes)


def check_evidence(ac, evidence, folder, head, problems, notes, strict=False, candidate=None, approved=None, binding=None):
    """An AUTO row marked PASS against the evidence_record.py files its 證據 cell names.
    strict: uncommitted changes, a label naming another AC, a legacy record, a record without git HEAD and a command
    other than the approved one fail instead of being noted. candidate: the commit under review; the record's HEAD is
    compared with it instead of the report's (exactly for a Strict order, as a prefix otherwise). approved: the order's
    CHECKS command for this AC, or None. binding: the order's identity for check_binding, or None."""
    names = EVIDENCE_FILE.findall(evidence)
    if not names:
        problems.append(f"{ac}: PASS names no evidence_record file (.json) in 證據")
        return
    ev = evidence_module()
    for name in names:
        try:
            record = json.loads((pathlib.Path(folder) / name).read_text(encoding="utf-8-sig"))
        except (OSError, ValueError):
            problems.append(f"{ac}: {name} is not an evidence_record file in {folder}")
            continue
        bad = ev.record_problems(record)
        if bad:
            more = f" (+{len(bad) - 1} more)" if len(bad) > 1 else ""
            problems.append(f"{ac}: {name} is not an evidence_record file: {bad[0]}{more}")
            continue
        if "schema" not in record:
            (problems if strict else notes).append(
                f"{ac}: {name}: legacy record without `schema`; "
                + ("Strict: record again with evidence_record.py run" if strict else "only command, exit_code and artifacts checked"))
        elif record["schema"] not in ev.SCHEMAS:
            (problems if strict else notes).append(
                f"{ac}: {name}: schema {record['schema']} is not one this tool reads ({', '.join(map(str, ev.SCHEMAS))})"
                + ("; Strict: record again with this evidence_record.py" if strict else ""))
        code, git = record["exit_code"], record.get("git") or {}
        if code != 0 or record.get("timed_out"):
            problems.append(f"{ac}: {name}: the command exited {code}{' (timed out)' if record.get('timed_out') else ''}")
        lost = [item.get("path") for item in record.get("artifacts", []) if item.get("sha256") is None]
        if lost:
            problems.append(f"{ac}: {name}: artifact missing when recorded: {lost[0]}")
        recorded = (git.get("head") or "").lower()
        if candidate and recorded:
            if not (recorded == candidate if strict else candidate.startswith(recorded)):
                problems.append(f"{ac}: {name}: recorded at HEAD {recorded[:12]}, the candidate is {candidate[:12]}; "
                                "record again at the candidate commit")
        elif head and recorded and not (recorded.startswith(head) or head.startswith(recorded)):
            problems.append(f"{ac}: {name}: recorded at HEAD {recorded[:12]}, the report says {head[:12]}; "
                            "record again after the last commit")
        elif not recorded and (strict or head or candidate):
            (problems if strict else notes).append(
                f"{ac}: {name}: recorded with no git HEAD; " + ("Strict: record again inside the worktree" if strict
                                                                 else "not compared with the report's"))
        if record.get("log_error"):  # 2.2 (F15): the full output log the run was asked to keep is incomplete
            (problems if strict else notes).append(
                f"{ac}: {name}: its --log was not written in full ({str(record['log_error'])[:80]}); the record is incomplete"
                + ("; Strict: record again" if strict else ""))
        if git.get("dirty"):
            (problems if strict else notes).append(
                f"{ac}: {name}: recorded with uncommitted changes" + ("; Strict: commit, then record again" if strict else ""))
        elif strict and "schema" in record and git.get("dirty") is not False:
            problems.append(f"{ac}: {name}: git.dirty is {json.dumps(git.get('dirty'))}, not false: the record does not say "
                            "the worktree was clean; Strict: record again inside the worktree")
        for item in record.get("artifacts", []):
            if item.get("sha256") is None:
                continue
            path = pathlib.Path(item["path"])
            if not path.is_absolute() and not record.get("cwd"):
                notes.append(f"{ac}: {name}: artifact {item['path']} not hashed again: the record has no cwd to find it from")
                continue
            now_hash = ev.hash_artifact(path if path.is_absolute() else pathlib.Path(record["cwd"], path))["sha256"]
            if now_hash != item["sha256"]:
                (problems if strict else notes).append(
                    f"{ac}: {name}: artifact {'gone' if now_hash is None else 'changed'} since it was recorded: {item['path']}"
                    + ("; Strict: the record's hash is not what is on disk" if strict else ""))
        if approved is not None and record["command"] != approved:
            (problems if strict else notes).append(
                f"{ac}: {name}: its command is not the order's approved check (CHECKS {ac}); "
                + ("Strict: record again with exactly that command" if strict else "record again with that command"))
        label = record.get("label")
        if label is not None and ac not in re.split(r"[\s,;/+]+", str(label)):
            (problems if strict else notes).append(
                f"{ac}: {name}: its label is {label}, not {ac}" + ("; Strict: record once per AC, or label both" if strict else ""))
        if binding is not None:
            check_binding(ac, name, record, binding, problems, notes, strict)


def check_match(report, order, notes, evidence_dir=None, dispatch=None, order_path=None, log_name=None, candidate=None,
                equivalent=None, brief=None, history=None):
    """The report's ACCEPTANCE rows against the order's acceptance criteria and its hash.
    dispatch: the records of --dispatch-log (None when the flag is absent), order_path: the order file's path,
    candidate: the commit under review (40 hex digits, lower-case) from --candidate, or None, equivalent: the
    EVIDENCE_EQUIVALENT lines of --dispatch-log, brief: load_brief of --brief, history: the --order-history folder
    (both only add notes on carried-over evidence)."""
    problems = []
    empty = re.findall(r"^[ \t]*(?:[-*][ \t]+)?([A-Z][A-Z_ /]{2,40}?)[ \t]*[:：=][ \t]*(?:TODO|TBD|待補|待確認|未定|[xX]|[-—]+)[ \t]*$",
                       report if isinstance(report, str) else report.decode("utf-8-sig", "replace"), re.M)
    if empty:  # 6.0.0: a word that stands for nothing is an empty field; a note, the Director reads it
        notes.append(f"WARN REPORT_SAYS_NOTHING: {', '.join(empty[:8])}: 整格只有「待確認」「x」「-」這類字，等於沒寫")
    order_text = order.decode("utf-8-sig")
    binding = {"ids": order_ids(order_text, order_path), "rev": int(order_revision(order_text)), "sha": order_hash(order),
               "path": str(order_path) if order_path is not None else None, "equivalent": equivalent or [],
               "brief": brief, "history": history, "pinned": order_brief(order_text)[1]}
    order_problems = []
    wanted, got = ac_table(order_text, order_problems), ac_table(report, problems)
    checks = order_checks(order_text, order_problems) or {}
    problems.extend(f"order: {p}" for p in order_problems)
    level, unclear = RUNTIME.order_level(order_text, order_path)  # 6.0.0 (KI-411): a level nobody can read is not a lax one
    strict = level == "Strict"
    if unclear:
        notes.append(unclear)
    head_value = check_head(report, problems, notes, strict)
    check_header_once(report, problems)
    hashlike = head_value.lower() if head_value and SHA.fullmatch(head_value) else None
    if strict and (head_value is None or hashlike) and not (hashlike and len(hashlike) == 40):
        problems.append(f"HEAD: a Strict report names the full commit (40 hex digits), got {hashlike or 'none'}")
    if strict and not candidate:
        problems.append("CANDIDATE: a Strict match needs --candidate <40 hex digits> (`git rev-parse <worker branch>`)")
    if candidate and hashlike and not candidate.startswith(hashlike):
        problems.append(f"HEAD: the report names {hashlike[:12]}, the candidate is {candidate[:12]}; "
                        "the report was not written for the commit under review")
    head = report_head(report) if evidence_dir else None
    if evidence_dir and not head and not candidate:
        notes.append("HEAD: the report names no commit hash" + ("" if head_value is None else " (see above)")
                     + "; evidence HEAD not compared")
    if not wanted:
        problems.append("order: no AC-<n> row")
    for ac, spec in wanted.items():
        kind = spec.get("type", "")
        if not kind:
            notes.append(f"{ac}: the order gives no 類型; checked as AUTO")
            kind = "AUTO"
        row = got.get(ac)
        if row is None:
            problems.append(f"{ac}: in the order but not in the report's ACCEPTANCE table")
            continue
        if kind not in AC_STATUSES:
            problems.append(f"{ac}: the order's 類型 {kind} is not one of {', '.join(AC_STATUSES)}")
            continue
        status, evidence = row.get("status", ""), row.get("evidence", "")
        if status not in AC_STATUSES[kind]:
            hint = {"REVIEW": "; a reviewer, then the Director, judges it", "PO": "; only the PO judges it"}.get(kind, "")
            problems.append(f"{ac} ({kind}): status must be one of {' / '.join(AC_STATUSES[kind])}, got: {status or 'empty'}{hint}")
        if status == "PASS" and (blank(evidence) or evidence.upper().startswith("NONE")):
            problems.append(f"{ac}: PASS without evidence")
        elif status == "PASS" and kind == "AUTO" and evidence_dir:
            check_evidence(ac, evidence, evidence_dir, head, problems, notes, strict, candidate, checks.get(ac), binding)
        if status in ("PASS", "FAIL") and blank(row.get("actual", "")):
            problems.append(f"{ac}: {status} with 實際 empty")
    for ac in sorted(got.keys() - wanted.keys()):
        problems.append(f"{ac}: in the report but not in the order")
    auto_pass = [ac for ac, spec in wanted.items() if spec.get("type", "AUTO") in ("AUTO", "")
                 and got.get(ac, {}).get("status", "") == "PASS"]
    if strict and auto_pass and not evidence_dir:
        problems.append(f"EVIDENCE: Strict order checked without --evidence-dir; the records of AUTO PASS rows "
                        f"{', '.join(auto_pass)} were not read")
    elif auto_pass and not evidence_dir:
        notes.append(f"NOT_CHECKED EVIDENCE: 沒有給 --evidence-dir，{'、'.join(auto_pass)} 的證據沒有讀")
    if report_fields(report).get("RESULT", "").strip() == "PASS":
        open_rows = sorted(ac for ac, row in got.items() if row.get("status", "") in UNFINISHED)
        if open_rows:
            problems.append(f"RESULT PASS with {' / '.join(UNFINISHED)} rows: {', '.join(open_rows)}")
    named, wanted_rev = order_line(report), int(order_revision(order_text))
    if named is None or named[1] is None:
        (problems if strict else notes).append(
            f"ORDER: the report names no order revision; write `ORDER: {pathlib.Path(order_path).name if order_path else 'WO-file.md'} "
            f"REVISION {wanted_rev}`")
    elif named[1] != wanted_rev:
        problems.append(f"ORDER: the report is for REVISION {named[1]}, the order is at REVISION {wanted_rev}; "
                        "the report answers an older or newer order")
    ids, identity = order_identity(order_text, order_path)
    if identity:
        problems.append(identity)
    named_ids, order_id_set = id_prefixes([named[0].strip()] if named else []), id_prefixes(ids)
    if named_ids and order_id_set and not named_ids & order_id_set:
        problems.append(f"ORDER: the report names {named[0].split()[0]}, the order is {order_key(ids)}; "
                        "the report answers another order")
    claimed = re.search(r"^\s*ORDER_SHA256\s*[:=]\s*([0-9a-fA-F]{64})\b", report, re.M)
    now = order_hash(order)
    if not claimed:
        problems.append("ORDER_SHA256: missing (64 hex digits from `gate_check.py --hash ORDER`)")
    elif claimed.group(1).lower() != now:
        problems.append(f"ORDER_SHA256: the order is not the one the worker hashed ({claimed.group(1)[:12]} != {now[:12]}); "
                        "compare it with its 變更紀錄 and the hash logged at dispatch")
    if dispatch is not None:
        check_dispatch(order_text, order_path, now, dispatch, log_name, problems, notes)
    elif strict:
        problems.append("DISPATCH: Strict order checked without --dispatch-log; the hash was only compared with the order as it is now")
    return problems


def resolve_commit(repo, short):
    """The full commit a short hash names in repo, or None when it is unknown or ambiguous."""
    import subprocess
    try:
        done = subprocess.run(["git", "-C", str(repo), "-c", "core.useReplaceRefs=false", "rev-parse", "--verify",
                               "--quiet", f"{short}^{{commit}}"], capture_output=True, text=True, timeout=60)
    except (OSError, subprocess.TimeoutExpired):
        return None
    full = done.stdout.strip().lower()
    return full if done.returncode == 0 and re.fullmatch(r"[0-9a-f]{40}", full) else None


def preflight(report, order, order_path, evidence_dir=None, dispatch=None, log_name=None, repo=None):
    """(lacks, not checked): what an older report, order, evidence and dispatch log lack for a Strict review now (M01-M03),
    each with the step that supplies it. Only reads."""
    lacks, unchecked = [], []
    order_text = order.decode("utf-8-sig")
    wanted, got = ac_table(order_text) or {}, ac_table(report) or {}
    rev = order_revision(order_text)
    heads = report_head_values(report)
    value = heads[0] if heads else None
    if value is None:
        lacks.append("HEAD: the report names no commit; the worker writes `HEAD: <40 hex digits>` (git rev-parse HEAD)")
    elif not re.fullmatch(r"[0-9a-fA-F]{40}", value):
        full = resolve_commit(repo, value) if repo and SHA.fullmatch(value) else None
        if full:
            lacks.append(f"HEAD: the report names {value}; in {repo} that is {full}: write the full commit in the report "
                         "(keep the old report for the record)")
        else:
            lacks.append(f"HEAD: the report names {value or 'empty'}, not 40 hex digits; "
                         + ("it does not name one commit in " + str(repo) + ": the worker resubmits" if repo else
                            "resolve it with `git rev-parse <short>` in a trusted checkout (--repo), or the worker resubmits"))
    named = order_line(report)
    if named is None or named[1] is None:
        lacks.append(f"ORDER: the report names no revision; write `ORDER: {pathlib.Path(order_path).name} REVISION {rev}`")
    elif str(named[1]) != rev:
        lacks.append(f"ORDER: the report is for REVISION {named[1]}, the order is at REVISION {rev}; the worker reports "
                     "on this revision")
    if dispatch is None:
        unchecked.append("DISPATCH: no --dispatch-log")
    else:
        hit = dispatch_for(dispatch, order_ids(order_text, order_path))
        now = order_hash(order)
        if hit is None or hit[1] != (rev, now):
            ids = order_ids(order_text, order_path)
            lacks.append(f"DISPATCH: {log_name} has no `DISPATCH {order_key(ids) or '<WO-ID>'} rev={rev} sha={now[:12]}...` "
                         "line for the order as it is; the Director logs it (gate_check.py --hash) when dispatching "
                         "this revision" + (f" (latest is rev={hit[1][0]} sha={hit[1][1][:12]})" if hit else ""))
    auto = [ac for ac, spec in wanted.items() if spec.get("type", "AUTO") in ("AUTO", "")]
    checks = order_checks(order_text) or {}
    without = [ac for ac in auto if ac not in checks]
    if without:
        lacks.append(f"CHECKS: no approved check for AUTO {', '.join(without)}; for `evidence_record.py verify --rerun` "
                     "the Director writes CHECKS, raises REVISION, logs a new DISPATCH and the worker records again "
                     "(--match without CHECKS still works)")
    files = sorted({name for ac in auto if got.get(ac, {}).get("status") == "PASS"
                    for name in EVIDENCE_FILE.findall(got[ac].get("evidence", ""))})
    if not evidence_dir:
        unchecked.append(f"EVIDENCE: no --evidence-dir ({len(files)} record(s) named by AUTO PASS rows)")
        return lacks, unchecked
    ev = evidence_module()
    for name in files:
        try:
            record = json.loads((pathlib.Path(evidence_dir) / name).read_text(encoding="utf-8-sig"))
        except (OSError, ValueError):
            lacks.append(f"EVIDENCE {name}: not readable in {evidence_dir}; record again at the candidate")
            continue
        bad = ev.record_problems(record)
        git = record.get("git") if isinstance(record, dict) and isinstance(record.get("git"), dict) else {}
        missing = []
        if bad:
            missing.append(f"not an evidence record ({bad[0]})")
        elif "schema" not in record:
            missing.append("no `schema` (legacy record)")
        elif record["schema"] not in ev.SCHEMAS:
            missing.append(f"schema {record['schema']} is not one this version reads")
        head = str(git.get("head") or "")
        if not bad and not re.fullmatch(r"[0-9a-fA-F]{40}", head):
            missing.append(f"git.head is {head or 'missing'}, not 40 hex digits")
        if not bad and git.get("dirty") is not False:
            missing.append(f"git.dirty is {json.dumps(git.get('dirty'))}, not false")
        if not bad and rev != "1" and record.get("order") is None:
            missing.append(f"no `order` binding and the order is at REVISION {rev} (run --order)")
        if missing:
            lacks.append(f"EVIDENCE {name}: {'; '.join(missing)}; record again with this evidence_record.py run (or verify "
                         "--rerun) at the candidate; keep the old file with a closed review as it was")
    return lacks, unchecked


def is_document(path):
    """2.2.4: a file under a DIRECTOR/ folder, or a .md / .rst / .txt file. 2.2.5 (B4): or under a top-level docs/."""
    parts = path.replace("\\", "/").split("/")
    return "DIRECTOR" in parts[:-1] or parts[0] == "docs" and len(parts) > 1 \
        or parts[-1].lower().endswith((".md", ".rst", ".txt"))


def verdict_order(verdict, text, orders_dir=None):
    """2.2.4: the order file a verdict's `ORDER:` line names, from orders_dir, the verdict's folder or ../orders."""
    named = order_line(text)
    if not named or not named[0].split():
        return None
    name = named[0].split()[0].strip("`")
    folder = pathlib.Path(verdict).resolve().parent
    for where in ([pathlib.Path(orders_dir)] if orders_dir else []) + [folder, folder.parent / "orders"]:
        if (where / name).is_file():
            return where / name
    return None


def ack_by(path):
    """6.0.0 (KI-386): when to look whether the worker answered, so nobody has to write it: `ack_hours` of director_work.json (6) from now.
    It is the hour of a look, no promise of a date; dispatch_check.py --overdue and the closing check read it."""
    hours = 6
    try:
        found = sibling_tool("lang_check").find_config(path)
        given = json.loads(found.read_text(encoding="utf-8-sig")).get("ack_hours") if found else None
        hours = given if isinstance(given, (int, float)) and not isinstance(given, bool) and 0 < given <= 720 else hours
    except (OSError, ValueError, AttributeError):
        pass
    return (datetime.datetime.now().astimezone() + datetime.timedelta(hours=hours)).isoformat(timespec="minutes")


def after_verdict(verdicts, repo, orders_dir=None, strict=True):
    """2.2.4, 2.2.5 (B4): commits after the last verdict's candidate that change files that are not documents (code
    needs a new verdict for the new candidate), and verdicts whose candidate is no longer in HEAD's history (rewritten).
    strict=False (--warn) prints WARN. Returns (lines to print, number of late or rewritten found, files not found)."""
    lines, missing, found = [], [], []
    for path in verdicts:
        if not pathlib.Path(path).is_file():
            missing.append(path)
            lines.append(f"FAIL after-verdict {path}\n  - file not found")
            continue
        text = pathlib.Path(path).read_text(encoding="utf-8-sig")
        head = re.search(r"^\s*CANDIDATE_HEAD\s*[:=]\s*(\S*)", text, re.M)
        value = head.group(1).strip("`").lower() if head else ""
        full = resolve_commit(repo, value) if re.fullmatch(r"[0-9a-f]{7,40}", value) else None
        if full:
            found.append((full, path, text))
        else:
            lines.append(f"  ~ NOT_CHECKED {path}: CANDIDATE_HEAD {value or '(none)'} is not a commit in {repo}")
    if not found:
        if verdicts and not missing:
            lines.insert(0, f"NOT_CHECKED after-verdict: no verdict candidate resolves in {repo}; not compared")
        return lines, 0, missing

    def leads_to(a, b):
        return a == b or base_git(repo, "merge-base", "--is-ancestor", a, b)[0] == 0
    word = "FAIL" if strict else "WARN"
    code, out = base_git(repo, "rev-parse", "--verify", "--quiet", "HEAD^{commit}")
    head_sha = out.lower() if code == 0 else ""
    rewritten = []  # 2.2.5 (B4): the verdict's commit is no longer on the branch
    if head_sha:
        for full, path, text in found:
            if not leads_to(full, head_sha):
                subject = base_git(repo, "log", "-1", "--format=%s", full)[1]
                rewritten.append(f"  ~ {word} REWRITTEN {path}: CANDIDATE_HEAD {full[:12]} ({subject}) is not in the "
                                 f"history of HEAD {head_sha[:12]}; the branch was rewritten after the verdict (or HEAD "
                                 "is another branch): judge the new commit again")
        kept = [f for f in found if leads_to(f[0], head_sha)]
        if rewritten and not kept:
            return ([f"{word} AFTER_VERDICT: no verdict candidate is in the history of HEAD {head_sha[:12]}"]
                    + rewritten + lines, len(rewritten), missing)
        found = kept or found
    last = next((f for f in found if all(leads_to(o[0], f[0]) for o in found)), None)
    how = "the others lead to it"
    if last is None:
        last = max(found, key=lambda f: int((base_git(repo, "log", "-1", "--format=%ct", f[0])[1] or "0").split()[0]))
        how = "newest commit date; the candidates are on different lines"
    candidate, path, text = last
    order = verdict_order(path, text, orders_dir)
    title = (f"AFTER_VERDICT {path} candidate {candidate[:12]} ({how}); order "
             + (f"{order.name}" if order else "not found") + "; every non-document file counts (SCOPE too)")
    head = f"{word} {title}" if rewritten else None
    if not head_sha:
        return [f"NOT_CHECKED {title}", f"  ~ NOT_CHECKED HEAD is not a commit in {repo}"] + lines, 0, missing
    if head_sha == candidate:
        return [head or f"OK   {title}", "  ~ HEAD is the candidate; no commit after the verdict"] + rewritten + lines, \
            len(rewritten), missing
    code, out = base_git(repo, "rev-list", "--reverse", "--parents", f"{candidate}..{head_sha}")
    if code:  # 4.0.0 B9e: a git that failed listed nothing; never "no commit after the verdict" (that was OK)
        return ([f"{word} {title}", f"  ~ {word} NOT_CHECKED git rev-list {candidate[:12]}..{head_sha[:12]} failed "
                 f"(exit {exit_text(code)}): {' '.join(out.split())[-300:] or 'no output'}"] + rewritten + lines,
                len(rewritten) + 1, missing)
    late = []
    for row in (out.split("\n") if out else []):
        commit, *parents = row.split()
        code, names = base_git(repo, "-c", "core.quotePath=false", "diff", "--name-only", "--no-renames",
                               parents[0] if parents else "4b825dc642cb6eb9a060e54bf8d69288fbee4904", commit)
        if code:  # 4.0.0 B9e: git's error words are not file names
            late.append(f"  ~ {word} NOT_CHECKED {commit[:12]}: git diff failed (exit {exit_text(code)}): "
                        f"{' '.join(names.split())[-300:] or 'no output'}")
            continue
        code_files = [n for n in names.split("\n") if n and not is_document(n)]
        if code_files:
            subject = base_git(repo, "log", "-1", "--format=%s", commit)[1]
            late.append(f"  ~ {word} LATE_COMMIT {commit[:12]} {subject}: "
                        + ", ".join(code_files[:8]) + (f" (+{len(code_files) - 8} more)" if len(code_files) > 8 else ""))
    count = len(out.split("\n")) if code == 0 and out else 0
    found_any = len(late) + len(rewritten)
    lead = f"{word} " if found_any else "OK   "
    return ([f"{lead}{title}: HEAD {head_sha[:12]} is {count} commit(s) later, {len(late)} change files that are not "
             "documents" + ("; a code change needs a new GATE_VERDICT for the new candidate" if late else "")
             + ("" if strict else "; --warn, exit unchanged")] + late + rewritten + lines, found_any, missing)


# 2.2.5 (B3): events read like DISPATCH (a whole line, outside fences), optionally after a `<date> |` column and an
# `EVENT |` column, before a `| note` column.
EVENT_COLUMN = r"(?:[A-Z][A-Z_]*[ \t]*\|[ \t]*)?"
PLAN_APPROVED = re.compile(LOG_DATE + EVENT_COLUMN + r"PLAN_APPROVED[ \t]+([^\s|`]+?)(?:\.md)?(?:[ \t]+([^|`]*))?(?:\|[^`]*)?")
DISPATCH_EVENT = re.compile(LOG_DATE + EVENT_COLUMN + r"DISPATCH[ \t]+([^\s|`]+?)(?:\.md)?[ \t]+(rev=\d+[ \t]+sha=[0-9a-fA-F]{64})"
                            r"[ \t]*(?:\|[^`]*)?")
SPEC_REVIEW_EVENT = re.compile(LOG_DATE + EVENT_COLUMN + r"SPEC_REVIEW[ \t]+([^\s|`]+?)(?:\.md)?(?:[ \t]+([^|`]*))?(?:\|[^`]*)?")
LOG_TIME = re.compile(r"#*[ \t]*(\d{4})-(\d{2})-(\d{2})[ T](\d{1,2}):(\d{2})(?::(\d{2}))?"
                      r"(?:[ \t]*(?:([+-])(\d{2}):?(\d{2})|(Z)))?")
SESSION = re.compile(r"(?:^[ \t]*SESSION_ID[ \t]*[:=][ \t]*|\bsession=)`?([A-Za-z0-9][\w.:-]*)", re.M)
REVIEW_FIELDS = ("tokens=", "issues=", "adopted=")


def log_time(line):
    """The time a log line or heading starts with (naive when it gives no zone), else None."""
    import datetime
    m = LOG_TIME.match(line)
    if not m:
        return None
    year, month, day, hour, minute, second, sign, zone_h, zone_m, zulu = m.groups()
    try:
        when = datetime.datetime(int(year), int(month), int(day), int(hour), int(minute), int(second or 0))
    except ValueError:
        return None
    if zulu:
        return when.replace(tzinfo=datetime.timezone.utc)
    if sign:
        shift = datetime.timedelta(hours=int(zone_h), minutes=int(zone_m))
        return when.replace(tzinfo=datetime.timezone(shift if sign == "+" else -shift))
    return when


def timed_events(text, pattern):
    """[(id, time or None, how, match)] of the whole-line events in log order. A line without a time of its own takes
    the time of the nearest dated heading or dated line above it. The log is append-only, so a line is not older than
    the dated lines above it: a line dated earlier than the latest dated line above it (headings aside) gets that
    later time. how says where the time came from ("" for the line's own)."""
    out, above, latest = [], None, None
    for line in log_lines(text):
        own = log_time(line)
        m = pattern.fullmatch(line)
        if m:
            when, how = (own, "") if own else (above, " (from the dated heading or line above it)")
            if when is not None and latest is not None and when.replace(tzinfo=None) < latest.replace(tzinfo=None):
                how = (f" (the line says {when:%H:%M} but comes below a line dated {latest:%Y-%m-%d %H:%M}; an "
                       "append-only log line is not older than the lines above it)")
                when = latest.replace(tzinfo=when.tzinfo or latest.tzinfo)
            out.append((m.group(1), when, how, m))
        if own:
            above = own
            if not line.lstrip().startswith("#") and (latest is None
                                                      or own.replace(tzinfo=None) > latest.replace(tzinfo=None)):
                latest = own
    return out


def named_id(ids):
    """A regex for any of the order IDs as a whole word (WO-1 does not match WO-10)."""
    return re.compile("|".join(rf"(?<![A-Za-z0-9]){re.escape(i)}(?![0-9])" for i in sorted(ids)), re.I)


def first_commit(repo, ids):
    """(author time, sha, subject) of the earliest commit on any ref whose subject starts with one of ids, else None.
    Raises RuntimeError when git cannot list the commits."""
    import datetime
    code, out = base_git(repo, "log", "--all", "--format=%H%x09%aI%x09%s")
    if code:
        raise RuntimeError(out.splitlines()[-1][:200] if out else f"git log exit {code}")
    starts = re.compile(r"[\[(]?(?:" + named_id(ids).pattern + ")", re.I)
    best = None
    for row in out.splitlines():
        sha, _, rest = row.partition("\t")
        when, _, subject = rest.partition("\t")
        if starts.match(subject.strip()):
            try:
                # git writes a UTC time as ...Z; fromisoformat takes Z only from Python 3.11 on
                at = datetime.datetime.fromisoformat(re.sub(r"Z$", "+00:00", when.strip()))
            except ValueError:
                continue
            if best is None or at < best[0]:
                best = (at, sha, subject.strip())
    return best


def session_in(text):
    m = SESSION.search(text or "")
    return m.group(1) if m else None


def files_naming(folder, ids, word):
    """The .md files under folder (not .git) whose name holds word and one of the order IDs."""
    rx = named_id(ids)
    try:
        return sorted(p for p in folder.rglob("*.md") if ".git" not in p.parts and word in p.name.upper()
                      and rx.search(p.name))
    except OSError:
        return []


def read_or_none(path):
    try:
        return path.read_text(encoding="utf-8-sig")
    except (OSError, UnicodeError):
        return None


def spec_review_problems(order_text, ids, log_text, log_path, folder, notes):
    """The order's own spec review: a whole `SPEC_REVIEW <WO-ID> tokens=.. issues=.. adopted=..` line in log_text, else a
    reviews/*SPEC_REVIEW* file under folder whose name holds the ID (ported from the DeepSeek port's ds.4 B4). Returns
    (problems, reviews, review files). Shared by --sequence and (3.0.0 D1) the --match spec-review gate."""
    label = "/".join(sorted(ids))
    reviews = [e for e in timed_events(log_text or "", SPEC_REVIEW_EVENT) if id_prefixes([e[0]]) & ids]
    review_files = files_naming(pathlib.Path(folder), ids, "SPEC_REVIEW") if folder else []
    problems = []
    if reviews:
        rest = reviews[-1][3].group(2) or ""
        lacking = [f for f in REVIEW_FIELDS if f not in rest]
        if lacking:
            notes.append(f"SPEC_REVIEW {label}: the log line lacks {' '.join(lacking)}")
    elif review_files:
        notes.append(f"SPEC_REVIEW {label}: no log line; review file {review_files[-1].name}")
    else:
        problems.append(f"SPEC_REVIEW: no `SPEC_REVIEW {label} tokens=... issues=... adopted=...` line in "
                        f"{log_path or 'any log'} and no reviews/*SPEC_REVIEW* file naming it; every Standard / Strict "
                        "order needs its own")
    return problems, reviews, review_files


def safety_module():
    """3.0.0 (D1): tools/safety_gate.py, loaded by path (-I does not import from the tool's folder)."""
    import importlib.util
    spec = importlib.util.spec_from_file_location("dw_safety_gate", pathlib.Path(__file__).with_name("safety_gate.py"))
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def safety_problems(kind, order_text, order_path, repo, config_path, log_text, log_path, candidate, notes):
    """3.0.0 (D1): the safety gates of one Standard / Strict order for --order or --match (see safety_gate.py)."""
    safety = safety_module()
    if safety.governance(order_text, order_path) not in safety.GOVERNED:
        return []
    config, problems = safety.load_config(order_path, config_path)
    gates = [key for key in safety.SWITCHES if safety.on(config, key)]
    if config["strength"] != safety.DEFAULT_STRENGTH or config["_set"]:  # the default (standard, nothing set) is quiet
        notes.append(f"SAFETY strength {config['strength']} ({'director_work.json' if config['_path'] else 'default'}): "
                     f"{', '.join(gates) or 'no gate on'}")
    problems += safety.order_problems(order_text, repo, config, notes, candidate if kind == "match" else None, order_path)
    if kind != "match":
        return problems
    ids = id_prefixes(order_ids(order_text, order_path)) or {pathlib.Path(order_path).stem.upper()}
    director = director_of(order_path)[0]
    if log_text is None and (director / "DIRECTOR_LOG.md").is_file():
        log_path = (director / "DIRECTOR_LOG.md").as_posix()
        log_text = read_or_none(director / "DIRECTOR_LOG.md")
    if safety.on(config, "spec_review_for_standard"):
        folder = (pathlib.Path(log_path).resolve().parent if log_path else director) / "reviews"
        problems += spec_review_problems(order_text, ids, log_text, log_path, folder, notes)[0]
    if safety.on(config, "plan_gate") and log_text is not None:
        approved = [e[3].group(2) or "" for e in timed_events(log_text, PLAN_APPROVED) if id_prefixes([e[0]]) & ids]
        problems += safety.plan_problems(order_text, sorted(ids), approved, repo)
    return problems


PROTECTED_FIELD = re.compile(r"^[ \t]*PROTECTED_CHANGED[ \t]*[:：][ \t]*(.*)$", re.M)
PROTECTED_NONE = ("NONE", "無", "没有", "沒有", "-")


def protected_report_problems(report_text, order_text, order_path, repo, config_path, candidate, notes):
    """3.0.0 B4 (from agydw / dshdw ds.4 B5): the report's `PROTECTED_CHANGED:` line names each protected test file
    the work changed (TESTS_LOCKED, director_work.json "protected_tests"), or NONE / 無, and --match holds it against
    git: 無 while a protected file changed FAILs; a changed file the line leaves out FAILs; existing content changed in
    a protected file FAILs (it may only grow). An order that protects nothing: not checked."""
    import importlib.util
    spec = importlib.util.spec_from_file_location("scope_check", pathlib.Path(__file__).resolve().parent / "scope_check.py")
    scope = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(scope)
    config, config_problems = scope.safety.load_config(order_path, config_path)
    try:
        summary = scope.protected_summary(repo, order_text, order_path, config, candidate=candidate)
    except (RuntimeError, OSError, ValueError) as error:
        notes.append(f"PROTECTED_CHANGED: not compared with git ({error}); pass --repo (and --candidate)")
        return []
    if summary is None:
        return []
    changed, broken = summary
    problems = [f"PROTECTED: {path}: {why}" for path, why in broken]
    m = PROTECTED_FIELD.search(report_text)
    if not m:
        notes.append("PROTECTED_CHANGED: missing in the report; write each protected test file the work changed "
                     "(scope_check.py prints the line), or NONE" + (f"; git shows: {', '.join(changed)}" if changed else ""))
        return problems
    value = re.split(r"\s+#", m.group(1))[0].strip()
    listed = [] if value.strip("`").strip() in PROTECTED_NONE or value.upper().startswith("NONE") else \
        [item.strip().strip("`").replace("\\", "/") for item in re.split(r"[,，、;；\s]+", value) if item.strip().strip("`")]
    if not listed and changed:
        problems.append(f"PROTECTED_CHANGED: the report says {value or 'nothing'}, but git shows protected test files "
                        f"changed: {', '.join(changed)}")
    else:
        left_out = [path for path in changed if path not in listed]
        if left_out:
            problems.append(f"PROTECTED_CHANGED: changed protected test files the report leaves out: {', '.join(left_out)}")
        extra = [path for path in listed if path not in changed]
        if extra:
            notes.append(f"PROTECTED_CHANGED: the report lists files git shows unchanged: {', '.join(extra)}")
    return problems


def sequence_problems(order_text, order_path, log_text, log_path, repo, notes):
    """2.2.5 (B3) for one Standard / Strict order: approval before the first commit, its own spec review, reviews from
    another session. Returns the problems; notes get NOT_CHECKED and WARN lines."""
    problems = []
    ids = id_prefixes(order_ids(order_text, order_path)) or {pathlib.Path(order_path).stem.upper()}
    label = "/".join(sorted(ids))
    mine = lambda events: [e for e in events if id_prefixes([e[0]]) & ids]  # noqa: E731
    approvals = mine(timed_events(log_text, PLAN_APPROVED))
    kind = "PLAN_APPROVED"
    if not approvals:
        approvals, kind = mine(timed_events(log_text, DISPATCH_EVENT)), "DISPATCH"
    try:
        first = first_commit(repo, ids)
    except RuntimeError as error:
        first = None
        notes.append(f"NOT_CHECKED first action: git log in {repo} failed ({error})")
    if not approvals:
        problems.append(f"PLAN_APPROVED: no `PLAN_APPROVED {label} ...` or `DISPATCH {label} rev=.. sha=..` line in "
                        f"{log_path}; the work has no approval on record")
    elif first is None:
        notes.append(f"NOT_CHECKED gate order: no commit subject starts with {label}; the first action was not found")
    else:
        timed = [e for e in approvals if e[1] is not None]
        if not timed:
            notes.append(f"NOT_CHECKED gate order: the {kind} line for {label} has no time and no dated heading above it")
        else:
            at, sha, subject = first
            name, when, how, _ = min(timed, key=lambda e: e[1].replace(tzinfo=e[1].tzinfo or at.tzinfo))
            approved = when if when.tzinfo else when.replace(tzinfo=at.tzinfo)
            shown = approved.strftime("%Y-%m-%d %H:%M %z") + how
            if approved > at:
                problems.append(f"GATE_ORDER: {kind} {name} at {shown} is later than the worker's first commit "
                                f"{sha[:10]} at {at.isoformat()} `{subject[:80]}`; the approval was written after the "
                                "work began")
            else:
                notes.append(f"gate order: {kind} {name} at {shown}, first commit {sha[:10]} at {at.isoformat()}")
    # its own spec review (shared with the 3.0.0 D1 --match gate)
    found, reviews, review_files = spec_review_problems(order_text, ids, log_text, log_path,
                                                        pathlib.Path(log_path).resolve().parent / "reviews", notes)
    problems += found
    reviewer = session_in(reviews[-1][3].group(0)) if reviews else None
    if reviewer is None and review_files:
        reviewer = session_in(read_or_none(review_files[-1]))
    dispatches = mine(timed_events(log_text, DISPATCH_EVENT))
    author = session_in(order_text) or next((session_in(e[3].group(0)) for e in reversed(dispatches)
                                             if session_in(e[3].group(0))), None)
    folder = pathlib.Path(log_path).resolve().parent
    verdicts = files_naming(folder, ids, "VERDICT")
    reports = files_naming(folder, ids, "TASK_REPORT")
    pairs = [("SPEC_REVIEW", reviewer, "the order's author", author, bool(reviews or review_files))]
    if verdicts:
        pairs.append(("GATE_VERDICT", session_in(read_or_none(verdicts[-1])), "the task report's",
                      session_in(read_or_none(reports[-1])) if reports else None, True))
    for what, theirs, whose, own, present in pairs:
        if not present:
            continue
        if theirs and own and theirs == own:
            problems.append(f"SESSION: the {what} for {label} came from session {theirs}, the same as {whose}; a review "
                            "must come from another session")
        elif not (theirs and own):
            lacking = [name for name, value in (("the reviewer", theirs), (whose, own)) if not value]
            notes.append(f"WARN SESSION: {what} {label}: no session id for {' and '.join(lacking)}; not shown that the "
                         "review came from another session")
    return problems


E2E_ENTRY = re.compile(r"^[ \t]*ENTRY_POINT[ \t]*[:=][ \t]*\S", re.M)
# 3.0.0 (D2, from dshdw 2.6.0-ds.7): how an end-to-end record says how its run ended
E2E_EXIT = re.compile(r"^[ \t]*EXIT_CODE[ \t]*[:=][ \t]*(-?\d+)\b|\bexit[ \t]*=[ \t]*(-?\d+)\b"
                      r"|\bCommand exited with code[ \t]+(-?\d+)\b", re.I | re.M)
# 3.0.0 B2 (from agy.6 2df3483): a RESULT / STATUS / VERDICT line that says FAIL, FAILED, ERROR, BLOCKED or PARTIAL,
# and a count of failed tests ("3 failed"), are failure markers too; before, `RESULT: FAIL` beside `EXIT_CODE: 0` passed
# 5.0.0 (KI-088): the count only on a test runner's summary line, anchored at the line start: pytest
# "=== 1 failed, 2 passed ===", "2 passed, 1 failed in 0.3s", jest / vitest "Tests: 1 failed, 3 passed". Anywhere in a
# line it also caught "passed=3 failed=0" (the 3) and prose such as "上一輪 2 failed，這輪已修".
E2E_FAIL_MARKER = re.compile(r"^[ \t]*(?:FAILED\b|FAIL\b|ERROR:|Traceback \(most recent call last\):"
                             r"|(?i:(?:RESULT|STATUS|VERDICT)[ \t]*[:=][ \t]*(?:FAIL|FAILED|ERROR|BLOCKED|PARTIAL)\b)"
                             r"|(?:=+[ \t]*)?(?:(?i:Tests|Test Suites|Test Files|Specs)[ \t]*:?[ \t]*)?"
                             r"(?:\d+[ \t]+[A-Za-z]+[ \t]*,[ \t]*)*(?P<count>[1-9]\d*[ \t]+(?i:failed)\b))", re.M)
E2E_PASS_MARKER = re.compile(r"^[ \t]*(?:RESULT|STATUS|VERDICT)[ \t]*[:=][ \t]*(?:PASS|OK|SUCCESS)\b", re.I | re.M)


def e2e_outcome(text):
    """3.0.0 (D2): (problems, completed) of one end-to-end record: every non-zero exit code and the first failure
    marker are problems; completed when there is none and the record shows exit 0 or a PASS line."""
    codes = [int(next(g for g in found.groups() if g is not None)) for found in E2E_EXIT.finditer(text)]
    problems = [f"recorded non-zero exit code ({code})" for code in dict.fromkeys(c for c in codes if c != 0)]
    marker = E2E_FAIL_MARKER.search(text)
    if marker:
        line = text.count("\n", 0, marker.start()) + 1
        what = "has a count of failed tests" if marker.group("count") else "starts with a failure marker"
        problems.append(f"line {line} {what} ({(marker.group('count') or marker.group(0)).strip()})")
    return problems, not problems and (0 in codes or bool(E2E_PASS_MARKER.search(text)))


FEAS_FIELD = re.compile(r"^[ \t]*(FEASIBILITY|FEASIBLE_COUNT|SCRIPT|RESULT)[ \t]*[:=][ \t]*(.*?)[ \t]*$", re.M)
FEAS_THRESHOLD = re.compile(r"^[ \t]*[-*][ \t]+(?P<name>[^:\n]+?)[ \t]*:[ \t]*(?P<rest>.+?)[ \t]*$")
FEAS_SOURCE = re.compile(r"\bsource[ \t]*=[ \t]*(?P<kind>video|mocap|measurement|dataset)[ \t]*:[ \t]*(?P<what>\S.*)$", re.I)
FEAS_REFERENCE = re.compile(r"(?:^|\s)(?:reference|參考)(?:\s|$)", re.I)


def feasibility_problems(path, notes):
    """2.3.0 (N2): a feasibility record, written before a fix set opens or a gate threshold is frozen.

    FEASIBILITY: <the fix set or gate it is for>
    FEASIBLE_COUNT: <how many solutions the CPU search found; 0 = none: do not open the set>
    SCRIPT: <the search script, a path>
    RESULT: <its output, a path; a JSON with "feasible_count" must agree>
    THRESHOLDS:
    - <name>: <value> source=<video|mocap|measurement|dataset>:<what was measured>
    - <name>: <value> reference        (no real-world source: a reference number, never a gate)
    """
    record = pathlib.Path(path)
    text = read_or_none(record) if record.is_file() else None
    if text is None:
        return [f"no feasibility record ({path} not found or not UTF-8 text): run the CPU feasibility search first and "
                "write FEASIBILITY / FEASIBLE_COUNT / SCRIPT / RESULT"]
    fields = {m.group(1): m.group(2) for m in FEAS_FIELD.finditer(text)}
    problems = [f"{key}: missing or empty" for key in ("FEASIBILITY", "FEASIBLE_COUNT", "SCRIPT", "RESULT")
                if blank(fields.get(key, "")) or PLACEHOLDER.search(fields.get(key, "") or "")]
    count = None
    if "FEASIBLE_COUNT" in fields and not blank(fields["FEASIBLE_COUNT"]):
        try:
            count = int(fields["FEASIBLE_COUNT"].split()[0])
        except ValueError:
            problems.append(f"FEASIBLE_COUNT: {fields['FEASIBLE_COUNT']!r} is not a whole number")
        else:
            if count <= 0:
                problems.append("FEASIBLE_COUNT 0: the search found no solution inside these limits; do not open the "
                                "fix set (change the limits, the method or the design first)")
    for key in ("SCRIPT", "RESULT"):
        value = (fields.get(key) or "").strip().strip("`")
        if blank(value) or PLACEHOLDER.search(value):
            continue
        target = pathlib.Path(value) if pathlib.Path(value).is_absolute() else record.parent / value
        if not target.is_file():
            problems.append(f"{key}: {value} not found (relative to the record's folder)")
        elif key == "RESULT" and target.suffix.lower() == ".json" and count is not None:
            try:
                data = json.loads(target.read_text(encoding="utf-8-sig"))
            except (OSError, ValueError):
                notes.append(f"NOT_CHECKED RESULT {value}: not readable JSON")
                continue
            got = data.get("feasible_count") if isinstance(data, dict) else None
            if got is not None and got != count:
                problems.append(f"FEASIBLE_COUNT {count} but {value} says feasible_count {got}")
    lines = text.splitlines()
    start = next((i for i, line in enumerate(lines) if re.match(r"^[ \t]*THRESHOLDS[ \t]*:", line)), None)
    gates = 0
    if start is None:
        notes.append("THRESHOLDS: none listed (a record for a fix set alone; a frozen gate lists its numbers here)")
        return problems
    for line in lines[start + 1:]:
        if not line.strip():
            continue
        row = FEAS_THRESHOLD.match(line)
        if not row:
            break
        name, rest = row.group("name").strip(), row.group("rest")
        if FEAS_SOURCE.search(rest):
            gates += 1
        elif FEAS_REFERENCE.search(rest):
            notes.append(f"REFERENCE {name}: no real-world source; a reference number, not a gate")
        else:
            problems.append(f"threshold {name}: no real-world source; write source=video:<clip and frame> / "
                            "mocap:<take> / measurement:<what> / dataset:<name>, or mark it `reference` (then it is "
                            "not a gate)")
    notes.append(f"THRESHOLDS: {gates} gate number(s) with a real-world source")
    return problems


def final_problems(folder, notes, skip=()):
    """2.2.5 (B5): final acceptance of a DIRECTOR folder (or a folder holding DIRECTOR/). skip (3.0.0 B12): relative
    names of E2E records left out (--skip-old-e2e: runs of another candidate)."""
    base = pathlib.Path(folder)
    if not (base / "evidence").is_dir() and (base / "DIRECTOR").is_dir():
        base = base / "DIRECTOR"
    problems = []
    e2e = base / "evidence" / "E2E"
    records = sorted(p for p in e2e.rglob("*") if p.is_file() and p.stat().st_size > 0) if e2e.is_dir() else []
    if skip:
        records = [p for p in records if p.relative_to(e2e).as_posix() not in skip]
        if not records:
            problems.append(f"E2E: every record in {e2e} ran another candidate (--skip-old-e2e left out "
                            f"{len(skip)}); run the spec's scenarios on the delivered commit and keep the output there")
    if not records and not skip:
        problems.append(f"E2E: no end-to-end evidence in {e2e}; before the final verdict the lead runs the spec's "
                        "scenarios once through the product's public entry point and keeps the output there")
    else:
        texts = [(p, read_or_none(p)) for p in records]
        if not any(E2E_ENTRY.search(text or "") for _, text in texts):
            notes.append(f"WARN E2E: no record in {e2e} names its `ENTRY_POINT:` (the one public entry point it ran)")
        completed = 0
        for path, text in texts:  # 3.0.0 (D2): the run ended, and ended well
            name = path.relative_to(e2e).as_posix()
            if text is None:
                problems.append(f"E2E: {name} is not UTF-8 text (or cannot be read): its outcome cannot be checked; "
                                "keep only text logs in evidence/E2E/")
                continue
            found, done = e2e_outcome(text)
            problems += [f"E2E: {name} {problem}" for problem in found]
            completed += done
        if not completed:
            problems.append(f"E2E_INCOMPLETE: no record in {e2e} shows an explicit completed outcome (a line "
                            "`EXIT_CODE: 0` or `RESULT: PASS`); a run that did not finish is not done")
    research_notes_400(base, notes)  # 4.0.0 G-17: options a rule kept out of a research consolidation
    register = base / "DECISION_REGISTER.md"
    text = read_or_none(register) if register.is_file() else None
    if text is None:
        notes.append(f"NOT_CHECKED DD cases: {register} not found")
        return problems
    column, no_column, empty = None, 0, []
    for line in text.splitlines():
        if not line.lstrip().startswith("|"):
            column = None if not line.strip() else column
            continue
        cells = split_cells(line)
        if cells and cells[0] == "ID":
            column = next((i for i, c in enumerate(cells) if "驗收案例" in c), -1)
            continue
        if not cells or not re.fullmatch(r"\**DD-\d+\**", cells[0]) or any("SUPERSEDED" in c for c in cells):
            continue
        if column is None or column < 0:
            no_column += 1
        elif column >= len(cells) or blank(cells[column]) or cells[column].strip() in ("-", "—", "無"):
            empty.append(cells[0].strip("*"))
    if no_column:
        notes.append(f"WARN DD_CASE: {no_column} DD row(s) in {register.name} are in a table without a 驗收案例 column")
    if empty:
        notes.append(f"WARN DD_CASE: {', '.join(empty[:12])}" + (f" (+{len(empty) - 12} more)" if len(empty) > 12 else "")
                     + " have no 驗收案例 (an end-to-end case with exact expected numbers)")
    decision_notes_400(text, register.name, notes)  # 4.0.0 R-14: PO 原話 column, SCOPE_EXTENDED, IDs, old ODs
    return problems



def delivery_problems(folder, repo, notes, skip_old_e2e=False, config=None):
    """3.0.0 (C2 hard line, C4): tools/delivery.py check of the folder's evidence/DELIVERY.json: the delivered commit is
    the verified candidate, the delivered files are unchanged, every condition is judged in every environment."""
    import importlib.util
    base = pathlib.Path(folder)
    if not (base / "evidence").is_dir() and (base / "DIRECTOR").is_dir():
        base = base / "DIRECTOR"
    spec = importlib.util.spec_from_file_location("dw_delivery", pathlib.Path(__file__).with_name("delivery.py"))
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    problems, more = module.check_delivery(base, repo, skip_old_e2e=skip_old_e2e, config=config)  # config: B8b C5
    notes += more
    return problems


def old_e2e_records(folder):
    """3.0.0 B12: delivery.py's list of E2E records that ran another candidate (for --skip-old-e2e)."""
    import importlib.util
    base = pathlib.Path(folder)
    if not (base / "evidence").is_dir() and (base / "DIRECTOR").is_dir():
        base = base / "DIRECTOR"
    spec = importlib.util.spec_from_file_location("dw_delivery", pathlib.Path(__file__).with_name("delivery.py"))
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module.old_e2e_records(base)


# 2.3.0: a PASS-type verdict names at least one check its writer ran: the command and its result, as ran_line.py writes
# them (`- `<command>` exit=<n> at=<HH:MM>`); a placeholder command does not count.
SELF_CHECK_VERDICTS = ("PASS", "PASS_WITH_WARNINGS", "CONDITIONAL_PASS")
SELF_CHECKED = re.compile(r"^\s*-\s*`(?![^`]*<[^`]*>)[^`]+`\s+exit=\d+\s+at=\d\d:\d\d", re.M)


SELF_CHECK_LEVELS = ("warn", "fail")
SELF_CHECK_DEFAULT = "warn"  # 2.3.x default; projects opt into "fail" (it may become the default in 3.0)
SELF_CHECK_MESSAGE = ("evidence I checked myself: a PASS verdict needs at least one line `- `<command>` exit=<n> "
                      "at=<HH:MM>` (written by ran_line.py) for a check its writer ran; a worker's word is not one")


def self_check_level(verdict_path, config_path, notes):
    """2.3.0: "verdict_self_check" ("warn" or "fail") from --config, else director_work.json in the verdict's folder
    or the one above it; default "warn". A bad value or an unreadable file is a note and keeps the default."""
    folder = pathlib.Path(verdict_path).resolve().parent
    found = [pathlib.Path(config_path)] if config_path else [f / "director_work.json" for f in (folder, folder.parent)]
    path = next((f for f in found if f.is_file()), None)
    if path is None:
        return SELF_CHECK_DEFAULT
    try:
        data = json.loads(path.read_text(encoding="utf-8-sig"))
    except (OSError, ValueError) as error:
        notes.append(f"{path.name}: cannot read ({error}); verdict_self_check {SELF_CHECK_DEFAULT} used")
        return SELF_CHECK_DEFAULT
    value = data.get("verdict_self_check", SELF_CHECK_DEFAULT) if isinstance(data, dict) else SELF_CHECK_DEFAULT
    if value not in SELF_CHECK_LEVELS:
        notes.append(f"{path.name} verdict_self_check: \"warn\" or \"fail\", got {value!r}; {SELF_CHECK_DEFAULT} used")
        return SELF_CHECK_DEFAULT
    return value


# 5.0.0 (KI-172, KI-173, KI-174): the review and delivery flow, checked on reports and verdicts
NEGATED = r"(?:不|未|沒|無|免|待|勿|非|no|not|without|pending)\W{0,3}\S{0,6}\s*$"
SELF_ACCEPT = re.compile(r"ART_PASS|已驗收|驗收通過|通過驗收|(?i:(?:\bPO accepted\b|\baccepted by the PO\b))")
CSG_ANSWER = re.compile(r"^\s*\|\s*(10|[1-9])\s*\|.*\|\s*(OK|WRONG|看不到)\s*\|?\s*$", re.M)
BLOCK_RULES = [
    {"id": "REVIEW_INVALID", "purpose": "a visual verdict rests on a pack that passed pack_check and on a reviewer "
     "proved blind (transcript_audit.py blind)", "why_not_remind": "a verdict without them reads as a real review; the "
     "PO is shown a result nobody can trust", "negatives": [
         "## A\nPASS\n工程 OK 成品 OK PO 驗收 PENDING_PO\n下一步: MERGE\n",
         "REVIEW_PACK: NONE\n## A\nPASS\n",
         "REVIEW_PACK: review/pack_a\nPACK_CHECK: PASS images=12 findings=0 unique=12\n"
         "BLIND_AUDIT: PASS calls=20 outside=0 tools=Glob,Read\n",
         "這次只改程式，不需要盲審。\n"]},
    {"id": "REVIEW_REPORT_FIELDS", "purpose": "a report on a visual delivery carries the 10-question common-sense "
     "table, the known defects first, what the PO found first and any failure of the review system itself",
     "why_not_remind": "these four are exactly what went missing when the PO found the defects first",
     "negatives": [
         "RESULT: PASS\nTESTS: 12/12\n",
         "REVIEW_PACK: n/a\nRESULT: PASS\n",
         "KNOWN_DEFECTS: NONE\nREVIEW_PACK: pack_a\nRESULT: PARTIAL\nCOMMON_SENSE_GATE:\n"
         + "".join(f"| {n} | q | OK |\n" for n in range(1, 11)) + "PO_FOUND_MISSES: NONE\nREVIEW_SYSTEM_FAILURES: NONE\n",
         "不用盲審：只改說明文字。\nRESULT: PASS\n"]},
    # 5.0.0 C2A (C1A rulings 5 and 28): these two only warn; under --strict they fail.
    {"id": "SELF_ACCEPTANCE", "purpose": "a report or verdict that says ART_PASS / 已驗收 names the PO's acceptance: a "
     "`PO_ACCEPTANCE:` line with the date and where the PO's own words are (or a PO_ACCEPTANCE.json record). 6.0.0 (KI-383): "
     "and what the line names is there: the file and line, or an accepted record bound to a product and a reply",
     "why_not_remind": "a warning is the default; --strict (asked for by the run) makes it fail, because a self-declared "
     "acceptance shown to the PO reads as the PO's own decision",
     "negatives": [
         "RESULT: PASS\nART_PASS 不由 worker 宣告；成品尚未驗收。\n",
         "RESULT: PASS\nPO_ACCEPTANCE: 2026-12-11 DIRECTOR_LOG.md#L120 「可以，這版收」\nART_PASS（PO）\n",
         "RESULT: PASS\nPO_ACCEPTANCE: evidence/po_acceptance.json\n已驗收\n",
         "RESULT: PARTIAL\n建議 PO 驗收；ART_PASS 保留給 PO。\n"]},
    {"id": "DOWNSTREAM_SYNC", "purpose": "a report on a P0 / P1 fix in a project with DOWNSTREAMS says whether the "
     "downstream copies got the fix", "why_not_remind": "a warning is the default; --strict makes it fail, because a P0 "
     "fixed upstream and not in the copies came back as the same crash downstream",
     "negatives": [
         "RESULT: PASS\nDONE: P1 fix\nDOWNSTREAM_SYNC: repo-game pending\n",
         "RESULT: PASS\nDONE: docs only\n",
         "RESULT: PASS\nDONE: P1 fix\nDOWNSTREAM_SYNC: n/a\n"]},
    # 5.0.0 C2A2 (KI-216): only the skeleton's own placeholder text counts, so no other answer can be stopped
    {"id": "SKELETON_PLACEHOLDER", "purpose": "a report made from --report-skeleton answers the 5.0.0 fields the "
     "skeleton writes (PO_ACCEPTANCE, RESEARCH, REFERENCES_TRIED, BLOCKED_BY_GUARD, REVIEW_PACK); NONE or N/A is an "
     "answer", "why_not_remind": "--report is the one step that catches an unfilled skeleton; a placeholder left in "
     "BLOCKED_BY_GUARD or PO_ACCEPTANCE is filed as the record and reads as a question nobody answered",
     "negatives": [
         "RESULT: PASS\nTESTS: 3/3\n",
         "PO_ACCEPTANCE: NONE\nRESEARCH: N/A（ROUTINE）\nREFERENCES_TRIED: NONE\nBLOCKED_BY_GUARD: NONE\n"
         "REVIEW_PACK: NONE\n",
         "REFERENCES_TRIED: 試過 <canvas> 截圖和 `<video>` 標籤，都不行\n",
         "BLOCKED_BY_GUARD: G50 擋了 cat <檔>；Allowed 的寫法試過，要總監決定\n"]},
    {"id": "ORDER_SAYS_NOTHING", "purpose": "an order for DW 6 says why, what was compared, what is known and how the result is looked at "
     "(KI-398, KI-384): whoever does it never heard the user", "why_not_remind": "after it has gone out the work is done to the letter of an "
     "empty line, and the user finds out from the result", "allowed": "write it; `照他說的：<原話>` when he said how, `不用，只跑驗證` for a check; "
     "a small thing needs no order; an order for older rules is not asked",
     "negatives": [
         "DW_RULES = 6.0.0\n想過：照他說的：「草換成短一點的」\n",
         "DW_RULES = 6.0.0\n想過：不用，只跑驗證\n",
         "DW_RULES = 6.0.0\n想過：無障礙和一般兩種都比過，選一般\n",
         "DW_RULES = 5.1.0\n把右外野的燈補亮。\n"]},
]


def field_value(text, key):
    m = re.search(rf"^{key}\s*[:：][ \t]*(.*)$", text, re.M)
    return m.group(1).strip() if m else None


def unset(value):
    return value is None or re.fullmatch(r"(?i)(?:none|n/?a|-|無|沒有)?|<.*>", value.strip()) is not None


def not_negated(text, m):
    before = text[max(0, m.start() - 12):m.start()].split("\n")[-1]
    after = text[m.end():m.end() + 12].split("\n")[0]
    return not re.search(NEGATED, before, re.I) and not re.search(r"<[^>\n]*$", before) and not re.match(
        r"\W{0,3}(?:不由|不得|不能|不可|留給|保留給|只有\s*PO|由\s*PO|待|(?i:is (?:the PO's|reserved)|pending|stays with))", after)


def review_pack_named(text):
    return not unset(field_value(text, "REVIEW_PACK"))


def csg_answers(text, folder):
    """The answered question numbers of the common-sense table: inline rows or the file COMMON_SENSE_GATE names."""
    value = field_value(text, "COMMON_SENSE_GATE") or ""
    found = set(n for n, _ in CSG_ANSWER.findall(text))
    path = pathlib.Path(value.split()[0]) if value.split() else None
    if path is not None and folder is not None and not path.is_absolute():
        path = pathlib.Path(folder) / path
    if path is not None and path.suffix.lower() in (".md", ".txt") and path.is_file():
        found |= set(n for n, _ in CSG_ANSWER.findall(path.read_text(encoding="utf-8-sig")))
    return found


def downstreams_named(folder):
    for base in [pathlib.Path(folder), *pathlib.Path(folder).parents][:4]:
        state = base / "DIRECTOR_STATE.md"
        if state.is_file():
            text = state.read_text(encoding="utf-8-sig")
            m = re.search(r"^DOWNSTREAMS\s*[:：][ \t]*(.*)$((?:\n[ \t]*-.*)*)", text, re.M)
            return bool(m) and not (unset(m.group(1)) and not m.group(2).strip())
    return False


PO_DATE = re.compile(r"\b20\d\d[-/.](?:0?[1-9]|1[0-2])[-/.](?:0?[1-9]|[12]\d|3[01])\b")


def po_acceptance_named(value):
    """Whether a `PO_ACCEPTANCE:` value names the PO's acceptance (C1A ruling 5): a PO_ACCEPTANCE.json record, or a
    date and where the PO's own words are (a file, a message id or the quoted words). PENDING / 待 PO, and the
    template's own `<...>` placeholder, are no record."""
    if unset(value) or re.match(r"(?i)\s*(?:pending|待|尚未|未)", value) or re.search(r"<[^<>\n]*>", value):
        return False
    if re.search(r"\S+\.json\b", value):
        return True
    rest = re.sub(r"(?i)\bPO\b|[,，;；:：()（）]", " ", PO_DATE.sub(" ", value))
    return bool(PO_DATE.search(value)) and len("".join(rest.split())) >= 3


def says_accepted(record):
    return not acceptance_problems(record) and PO_OUTCOMES.get(record.get("outcome")) == "accepted"


def of_this_product(record, text, unsaid=False):
    """An acceptance RECORD is of the product report TEXT hands over: the same CANDIDATE_ID, else the same commit. A report that names neither: UNSAID."""
    ident, head = field_value(text, "CANDIDATE_ID"), report_head(text)
    if not unset(ident):
        return record.get("candidate_id") == ident.split()[0]
    return unsaid if head is None else str(record.get("commit")).lower().startswith(head)


def lacks_record(text, line, folder):
    """6.1.0 (KI-534): what is missing for LINE, which says something is accepted, or None: its record is there. Another order named in the line: an accepted
    PO_PRODUCT_REVIEW line of it in the Director's log. Else the product of this report: an accepted record of it in a PO_ACCEPTANCE*.json."""
    own = re.search(r"\bTASK_ID\b.*?:\s*(\S+)", text)
    others = {i for i in ORDER_ID.findall(line) if not i.startswith("AC-")} - ({own.group(1)} if own else set())
    folders, place = [], None if folder is None else pathlib.Path(folder).resolve()
    while place is not None and not (folders and RUNTIME.wide(place)):  # this project's: up to its top, and not what lies on the whole disk (KI-521)
        folders += [place / extra for extra in ("", "DIRECTOR", "evidence", "DIRECTOR/evidence")]
        place = None if (place / ".git").exists() else place.parent
    if others:
        logs = [p / "DIRECTOR_LOG.md" for p in folders if (p / "DIRECTOR_LOG.md").is_file()]
        done = {r["order"] for p in logs[:1] for r in po_reviews(p.read_text(encoding="utf-8-sig", errors="replace")) if r["outcome"] == "accepted" and not r["problem"]}
        left = sorted(others - done)
        return f"no accepted `PO_PRODUCT_REVIEW {left[0]} ...` line in DIRECTOR_LOG.md（缺 {'、'.join(left)} 的驗收紀錄）" if left else None
    for path in (p for f in folders if f.is_dir() for p in sorted(f.glob("*.json")) if p.name.upper().startswith("PO_ACCEPTANCE")):
        if any(says_accepted(r) and of_this_product(r, text) for r in acceptance_records(path.read_text(encoding="utf-8-sig", errors="replace"))[0]):
            return None
    which = field_value(text, "CANDIDATE_ID") or (report_head(text) or "")[:12] or (own.group(1) if own else "這份成品")
    return f"no accepted record of {which} in a PO_ACCEPTANCE.json（缺這一份的驗收紀錄）"


SOURCE_FILE = re.compile(r"([\w./\\~-]+\.(?:md|txt|jsonl?|log))(?:\s*(?:#\s*L?|:|第)\s*(\d+))?")


def acceptance_gap(value, folder, report=""):
    """6.0.0 (KI-383): why the record a `PO_ACCEPTANCE:` value names does not show the PO's acceptance, or None. Read from
    the record itself: a json holds an accepted record bound to a product and to the PO's reply; a file (and its line) is
    there. No claim (empty, NONE, pending, a placeholder) is no gap; without FOLDER the files are not looked up."""
    if unset(value) or re.match(r"(?i)\s*(?:pending|待|尚未|未)", value) or re.search(r"<[^<>\n]*>", value):
        return None
    if not po_acceptance_named(value):
        return "gives no date and source of the PO's words"
    named = SOURCE_FILE.search(value)
    if named is None or folder is None:
        return None
    near = [pathlib.Path(folder), *pathlib.Path(folder).parents][:5]
    places = [p / extra / named.group(1) for p in (*near, pathlib.Path.cwd()) for extra in ("", "DIRECTOR")]
    path = next((p for p in places if p.is_file()), None)
    if path is None:
        return f"names {named.group(1)}, which is not there"
    said = path.read_text(encoding="utf-8-sig", errors="replace")
    if path.suffix.lower() == ".json":
        records, problem = acceptance_records(said)
        lacks = [acceptance_problems(r) or ([] if PO_OUTCOMES.get(r.get("outcome")) == "accepted" else ["outcome is not accepted"])
                 for r in records]
        if all(lacks):
            return f"names {named.group(1)}, which holds no accepted record ({problem or '; '.join(lacks[0] if lacks else ['no record'])})"
        return None if any(not gaps and of_this_product(r, report, True) for r, gaps in zip(records, lacks)) else \
            f"names {named.group(1)}, whose accepted record is of another product than this report's CANDIDATE_ID / HEAD"
    lines, number = said.splitlines(), int(named.group(2) or 0)
    if number and not (number <= len(lines) and lines[number - 1].strip()):
        return f"names line {number} of {named.group(1)}, where nothing is written"
    return None


def review_flow_problems(kind, text, folder, notes, strict=False):
    """5.0.0: REVIEW_INVALID for a visual verdict without PACK_CHECK / BLIND_AUDIT PASS (KI-172), the four report
    fields of a visual delivery (KI-172), WARN SELF_ACCEPTANCE (KI-173) and WARN DOWNSTREAM_SYNC (KI-174); with
    STRICT (C1A ruling 28) the last two fail."""
    problems = []
    out, tag = (problems, "") if strict else (notes, "WARN ")
    visual = review_pack_named(text)
    ran = [key for key in ("PACK_CHECK", "BLIND_AUDIT") if not unset(field_value(text, key))]
    if ran and not visual:  # 6.1.0 (KI-515): seen from the fields of a review that ran, not from words that name one
        notes.append(f"WARN REVIEW_PACK the text has {' and '.join(ran)} but no REVIEW_PACK: line, so the review checks did not run (KI-172)")
    if visual and kind == "verdict":
        for key, tool in (("PACK_CHECK", "pack_check.py check PACK"), ("BLIND_AUDIT", "transcript_audit.py blind")):
            if not re.search(rf"^\s*{key}:\s*PASS\b", text, re.M):
                problems.append(f"REVIEW_INVALID: no `{key}: PASS` line ({tool}); a visual verdict needs it (KI-172)")
    if visual and kind == "report":
        answered = csg_answers(text, folder)
        if len(answered) < 10:
            problems.append(f"COMMON_SENSE_GATE: {len(answered)}/10 questions answered OK / WRONG / 看不到 (docs/07 §3; "
                            "KI-172)")
        for key in ("KNOWN_DEFECTS", "PO_FOUND_MISSES", "REVIEW_SYSTEM_FAILURES"):
            if field_value(text, key) is None or not field_value(text, key):
                problems.append(f"{key}: missing (a visual delivery report needs it; NONE when there is none; KI-172)")
        known, result = re.search(r"^KNOWN_DEFECTS\s*[:：]", text, re.M), re.search(r"^RESULT\s*[:：]", text, re.M)
        if known and result and known.start() > result.start():
            problems.append("KNOWN_DEFECTS: must come before RESULT (known defects are the first thing the PO reads)")
        failed = re.search(r"REVIEW_INVALID|BLIND_AUDIT:\s*(?:FAIL|NOT_RUN)|PACK_CHECK:\s*(?:FAIL|NOT_RUN)", text)
        if failed and unset(field_value(text, "REVIEW_SYSTEM_FAILURES")):
            problems.append("REVIEW_SYSTEM_FAILURES: the report shows a failed review check but says NONE; say what "
                            "failed (KI-172)")
    accept = field_value(text, "PO_ACCEPTANCE")
    gap = acceptance_gap(accept, folder, text)
    lines = [] if gap or po_acceptance_named(accept) else [text[text.rfind("\n", 0, m.start()) + 1:].partition("\n")[0] for m in SELF_ACCEPT.finditer(text) if not_negated(text, m)]
    worded = next(filter(None, (lacks_record(text, line, folder) for line in lines)), None)  # 6.1.0 (KI-534): the record decides, the words only start the look
    if gap or worded:  # 6.0.0 (KI-383): the words with no record as before, and a record that leads nowhere
        said = f"`PO_ACCEPTANCE: {accept[:60]}` {gap}" if gap else \
            f"ART_PASS / 已驗收 written with no `PO_ACCEPTANCE:` line and {worded}"
        out.append(f"{tag}SELF_ACCEPTANCE {said}; final acceptance is the PO's (KI-173)."
                   " Allowed: `PO_ACCEPTANCE: <date> <where the PO's words are>` (e.g. "
                   "`PO_ACCEPTANCE: 2026-12-11 DIRECTOR_LOG.md#L120 「可以，收」`) or the PO_ACCEPTANCE.json path; "
                   "before the PO answers write 建議 PO 驗收")
    if not gap and po_acceptance_named(accept) and not re.search(r"\S+\.json\b", accept):
        # 6.0.0 (KI-408): a record is there; what its words mean is read by the Director, once
        consent = safety_module().consent_tool()
        row, asked = consent.ask_to_read(folder or pathlib.Path.cwd(), "PO_ACCEPTANCE：使用者對這份成品的回答", accept)
        if asked or not consent.agreed(row):
            notes.append(f"WARN PO_DECISION {asked or '總監讀過，不是驗收：' + consent.cell_line(row) + '。' + consent.ASK_AGAIN}")
    if kind == "report" and folder is not None and field_value(text, "DOWNSTREAM_SYNC") is None and \
            re.search(r"\bP[01]\b", text) and downstreams_named(folder):
        out.append(f"{tag}DOWNSTREAM_SYNC DIRECTOR_STATE.md lists DOWNSTREAMS and this report touches a P0 / P1 but "
                   "has no line for it (KI-174). Allowed: `DOWNSTREAM_SYNC: <repo> pending | done | n/a`")
    return problems


def false_block_probe(rule_id, negative):
    """True when the check RULE_ID would stop NEGATIVE (a verdict or report text)."""
    if rule_id == "SKELETON_PLACEHOLDER":
        return bool(skeleton_left(report_fields(negative)))
    kind = {"REVIEW_INVALID": "verdict"}.get(rule_id, "report")
    if rule_id in ("SELF_ACCEPTANCE", "DOWNSTREAM_SYNC"):
        return any(p.startswith(rule_id) for p in review_flow_problems(kind, negative, None, [], strict=True))
    return bool(review_flow_problems(kind, negative, None, []))


ASPECTS = list(VOCAB["own_names"]["verdict"].items())[:3]


def check_verdict(text, notes, self_check=SELF_CHECK_DEFAULT):
    problems, text = [], load_common().own_names(text, "verdict")  # 6.1.0 (KI-515): the fixed keys of vocabulary.json, in any language
    section = re.search(r"^##\s*A\b.*?$(.*?)(?=^##\s|\Z)", text, re.M | re.S)
    lines = [line.strip() for line in section.group(1).splitlines() if line.strip()] if section else []
    if not lines or lines[0] not in VERDICTS:
        problems.append(f"verdict: the first line of section A must be exactly one of {', '.join(VERDICTS)}")
    if not any(all(re.search(rf"{name}|(?<!\w){key}(?!\w)", line) for key, name in ASPECTS) for line in lines):
        problems.append("status by aspect: one line must cover 工程, 成品 and PO 驗收 (or " + ", ".join(key for key, _ in ASPECTS) + ")")
    step = next((line for line in lines if line.startswith("下一步")), None)
    value = re.split(r"[:：]", step, maxsplit=1)[-1].strip() if step else ""
    if value not in NEXT_STEPS:
        problems.append(f"下一步 (or NEXT_STEP): must be exactly one of {', '.join(NEXT_STEPS)}")
    stop = re.search(r"^##\s*F\b.*?$(.*?)(?=^##\s|\Z)", text, re.M | re.S)
    if not stop or blank(stop.group(1)):
        problems.append("section F (stop state): missing or empty")
    if lines and lines[0] in SELF_CHECK_VERDICTS and not SELF_CHECKED.search(text):
        if self_check == "fail":
            problems.append(SELF_CHECK_MESSAGE)
        else:
            notes.append("WARN SELF_CHECK " + SELF_CHECK_MESSAGE + " (verdict_self_check: warn; set \"fail\" to enforce)")
    if re.search(r"^- 少了什麼[:：][ \t]*(?:<[^\n]*>)?[ \t\r]*$", text, re.M):  # KI-478: only a form that asks; an older verdict has no such line
        notes.append("WARN MISSING_NOT_SAID 「少了什麼」（MISSING）還空著：寫該有卻沒有的，也想使用者還沒說到的；沒有寫 NONE")
    return problems


def verdict_binding(text, orders, candidate, notes, reports=None):
    """With --match or --candidate: the verdict must answer a --match order at its REVISION and judge the candidate.
    orders: [(order text, order path)] of the --match pairs; candidate: 40 hex digits, lower-case, or None; reports:
    {str(order path): report path} of the pairs, for the verdict's optional REPORT_SHA256 (notes only)."""
    problems, named = [], order_line(text)
    named_ids = id_prefixes([named[0].strip()]) if named else set()
    hits = [(t, p) for t, p in orders if named_ids & id_prefixes(order_ids(t, p))]
    if not hits and not named_ids and len(orders) == 1:
        hits = orders
    strict = any(RUNTIME.order_level(t, p)[0] == "Strict" for t, p in (hits or orders))
    if orders and not named_ids:
        (problems if strict else notes).append(
            "ORDER: the verdict names no order; write `ORDER: <order file> REVISION n` at the top")
    elif orders and not hits:
        problems.append(f"ORDER: the verdict names {named[0].split()[0]}, which is none of the --match orders; "
                        "the verdict judges another order")
    for order_text, order_path in hits[:1]:
        wanted = int(order_revision(order_text))
        if named is None or named[1] is None:
            (problems if strict else notes).append(f"ORDER: the verdict names no REVISION; the order is at REVISION {wanted}")
        elif named[1] != wanted:
            problems.append(f"ORDER: the verdict is for REVISION {named[1]}, the order is at REVISION {wanted}; "
                            "the verdict judges an older or newer order")
        verdict_record_notes(text, order_path, (reports or {}).get(str(order_path)), notes)
    if candidate:
        head = re.search(r"^\s*CANDIDATE_HEAD\s*[:=]\s*(\S*)", text, re.M)
        value = head.group(1).strip("`").lower() if head else ""
        if not value:
            (problems if strict else notes).append(
                f"CANDIDATE_HEAD: the verdict names no commit; write `CANDIDATE_HEAD: {candidate}`")
        elif not re.fullmatch(r"[0-9a-f]{7,40}", value):
            problems.append(f"CANDIDATE_HEAD: not a commit hash (7 to 40 hex digits): {value}")
        elif not (value == candidate if strict else candidate.startswith(value)):
            problems.append(f"CANDIDATE_HEAD: the verdict is for {value[:12]}, the candidate is {candidate[:12]}; "
                            "the verdict judged another commit")
    return problems


TR_FIELDS = ("TEST REQUEST", "FROM", "PURPOSE", "MIN_SCOPE", "TIER", "CHANGES", "SWITCHES", "EXCLUSIVE_MIN", "NORMAL_MIN",
             "BUILD_GB", "CAPTURE", "CACHE_GB", "WRITE_GB", "DURATION", "TIER0_DONE")
NUMBER = r"(\d+(?:\.\d+)?)"
TIMES = r"\s*[x×*]\s*"


def tr_fields(text):
    fields = {}
    for line in text.splitlines():
        m = re.match(r"\s*([A-Z][A-Z0-9_ ]*[A-Z0-9_])\s*:\s*(.*)$", line)
        if m:
            fields[m.group(1)] = m.group(2).strip()
    return fields


def check_test_request(text, notes):
    """The TEST REQUEST fields (templates/TEST_REQUEST.md): all filled, the disk estimate in GiB covering build,
    capture and cache (L-030, L-031), the duration counted as sets x measured minutes with timeouts (L-033)."""
    problems, fields = [], tr_fields(text)
    for key in TR_FIELDS:
        if key not in fields:
            problems.append(f"{key}: missing")
        else:
            filled(key, fields[key], problems)
    gib = {}
    for key in ("BUILD_GB", "CACHE_GB", "WRITE_GB"):
        value = fields.get(key, "")
        if re.search(r"\bGB\b", value):
            problems.append(f"{key}: write GiB (2^30 bytes), not decimal GB (L-031)")
        m = re.match(NUMBER, value)
        if m:
            gib[key] = float(m.group(1))
        elif value and not PLACEHOLDER.search(value):
            problems.append(f"{key}: a number of GiB, got: {value}")
    capture = fields.get("CAPTURE", "")
    m = re.match(NUMBER + TIMES + NUMBER + TIMES + NUMBER + r"\s*(?:MiB|MB)?\s*=\s*" + NUMBER, capture)
    if capture.upper().startswith("NONE"):
        gib["CAPTURE"] = 0.0
    elif m:
        sets, images, mib, total = (float(x) for x in m.groups())
        if abs(sets * images * mib / 1024 - total) > max(0.05, 0.05 * total):
            problems.append(f"CAPTURE: {sets:g} x {images:g} x {mib:g} MiB is {sets * images * mib / 1024:.2f} GiB, "
                            f"not {total:g}")
        gib["CAPTURE"] = total
    elif capture and not PLACEHOLDER.search(capture):
        problems.append("CAPTURE: `<sets> x <images per set> x <MiB per image> = <GiB>`, or NONE")
    if len(gib) == 4 and gib["WRITE_GB"] + 0.05 < gib["BUILD_GB"] + gib["CAPTURE"] + gib["CACHE_GB"]:
        problems.append(f"WRITE_GB: {gib['WRITE_GB']:g} GiB is less than BUILD_GB + CAPTURE + CACHE_GB = "
                        f"{gib['BUILD_GB'] + gib['CAPTURE'] + gib['CACHE_GB']:g} GiB (L-030)")
    duration = fields.get("DURATION", "")
    m = re.match(NUMBER + TIMES + NUMBER + r"\s*(?:min|分鐘)?\s*=\s*" + NUMBER, duration)
    if m:
        sets, each, total = (float(x) for x in m.groups())
        if abs(sets * each - total) > 1:
            problems.append(f"DURATION: {sets:g} x {each:g} is {sets * each:g} minutes, not {total:g}")
        cap = re.findall(r"\d+", fields.get("TEST REQUEST", ""))
        if cap and float(cap[-1]) < total:
            problems.append(f"TEST REQUEST: the limit {cap[-1]} minutes is below DURATION {total:g}")
    elif duration and not PLACEHOLDER.search(duration):
        problems.append("DURATION: `<sets> x <measured minutes per set, timeouts included> = <minutes>` (L-033)")
    return problems


CHECKS = {"resume": check_resume, "order": check_order, "report": check_report, "verdict": check_verdict,
          "test-request": check_test_request, "po-acceptance": check_po_acceptance,
          "po-message": lambda text, notes: sibling_tool("request_ledger").handover_problems(text)}  # 6.0.0 (KI-399, KI-400)


def dated(kind, text):
    """The date a file says it was written, or None."""
    m = re.search(DATED_BY[kind], text, re.M) if kind in DATED_BY else DATE.search(text)
    return m.group(m.lastindex or 0) if m else None


BASE_DEFAULTS = {"check": True, "fetch": True, "strict": False}
BASE_SHA = re.compile(r"(?:(?P<ref>[\w./-]+)\s*@\s*)?\b(?P<sha>[0-9a-fA-F]{7,40})\b")
BRACKETED = re.compile(r"[（(][^（()）]*[)）]")


LANG_KINDS = ("report", "verdict", "resume", "match")  # 4.0.0 (P-LANG): texts people read; only notes


def lang_notes(text, path, config_path, notes):
    """4.0.0 (P-LANG): a `WARN LANG_DRIFT` note when much of the text is in another script than the project's
    language. Only when --config, or a director_work.json beside the file, one folder up or in their DIRECTOR/, has a
    `language` block; never a problem, never a changed exit code."""
    import importlib.util
    try:
        spec = importlib.util.spec_from_file_location("dw_lang_check", pathlib.Path(__file__).with_name("lang_check.py"))
        lang = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(lang)
        found = pathlib.Path(config_path) if config_path else lang.find_config(path)
        settings = lang.load_config(found)[0] if found else None
        if settings:
            notes += lang.warn_notes(text, settings)
            notes += lang.plain_notes(text, settings, glossary_from=path)  # 4.0.0 (P-PLAIN): the PO part only
    except Exception as error:  # noqa: BLE001 - a reminder must never break the gate
        notes.append(f"NOT_CHECKED LANG: {type(error).__name__}")


def base_config(order_path, config_path, notes):
    """2.2.2: the "base_ref" switches: --config, else director_work.json in the order's folder or the one above it
    (DIRECTOR/orders/WO.md -> DIRECTOR/director_work.json). A switch that is not true / false is a note, default kept."""
    config = dict(BASE_DEFAULTS)
    folder = pathlib.Path(order_path).resolve().parent
    found = [pathlib.Path(config_path)] if config_path else [f / "director_work.json" for f in (folder, folder.parent)]
    path = next((f for f in found if f.is_file()), None)
    if path is None:
        return config
    try:
        data = json.loads(path.read_text(encoding="utf-8-sig"))
    except (OSError, ValueError) as error:
        notes.append(f"{path.name}: cannot read ({error}); base_ref defaults used")
        return config
    block = data.get("base_ref") if isinstance(data, dict) else None
    if block is None:
        return config
    if not isinstance(block, dict):
        notes.append(f"{path.name} base_ref: an object with check / fetch / strict, got {block!r}; defaults used")
        return config
    for key, value in block.items():
        if key.startswith("_"):
            continue
        if key not in BASE_DEFAULTS:
            notes.append(f"{path.name} base_ref.{key}: not a key this check reads (check, fetch, strict)")
        elif not isinstance(value, bool):
            notes.append(f"{path.name} base_ref.{key}: true or false, got {value!r}; {str(BASE_DEFAULTS[key]).lower()} used")
        else:
            config[key] = value
    return config


LONG_PATH_QUOTED = re.compile(r"""['"]([^'"\n]+)['"]""")
LONG_PATH_BARE = re.compile(r"(\S+): Filename too long")
WINDOWS_PATH_MAX = 259  # MAX_PATH 260 with the closing NUL


def long_path(message, root):
    """2.2.5 (B11): one clear line for git's `Filename too long`: which path, how long, how much over, what to do.
    None when the message is about something else."""
    line = next((row for row in (message or "").splitlines() if "Filename too long" in row), None)
    if line is None:
        return None
    quoted = LONG_PATH_QUOTED.findall(line)
    bare = LONG_PATH_BARE.search(line)
    name = (next((q for q in quoted if "/" in q or "\\" in q), quoted[0]) if quoted else bare.group(1) if bare else "")
    name = name.strip()
    base = str(root).rstrip("/\\")
    full = name if not name or os.path.isabs(name) else base + "/" + name
    size = len(full)
    over = (f"{size} characters, {size - WINDOWS_PATH_MAX} over the {WINDOWS_PATH_MAX} Windows allows"
            if size > WINDOWS_PATH_MAX else f"{size} characters")
    return (f"path too long for git on Windows: {full or root} ({over}); use a shorter origin / worktree folder "
            "(for example <WS>/<name> on a short path) or `git config core.longpaths true` in that repository")


def exit_text(code):
    """4.0.0 B9e: an exit code as git or Windows writes it: 128, or 3221225794 (0xC0000142) for a Windows status code."""
    return f"{code} (0x{code & 0xFFFFFFFF:08X})" if code < 0 or code >= 0x80000000 else str(code)


def base_git(repo, *args, timeout=120):
    import subprocess
    try:
        proc = subprocess.run(["git", "-C", str(repo), *args], capture_output=True, text=True, encoding="utf-8",
                              errors="replace", timeout=timeout)
    except (OSError, subprocess.TimeoutExpired) as error:
        return 1, str(error)
    out = (proc.stdout if proc.returncode == 0 else (proc.stderr or proc.stdout)).strip()
    return proc.returncode, (long_path(out, repo) or out) if proc.returncode else out


def base_ref_problems(order_text, repo, config, notes, fetched):
    """2.2.2 (ported from the DeepSeek port's ds.3): is the order's BASE_REF commit still the tip of its remote branch?
    A commit that is missing or behind is a `WARN BASE_REF` note, a problem with --strict-base ("strict"). A fetch
    that fails, or a folder that is not a git checkout, says it did not compare: never a silent pass.
    fetched caches one fetch per repository and remote for the whole run."""
    if not config["check"]:
        return []
    m = re.search(r"^[ \t]*BASE_REF[ \t]*=[ \t]*(.*)$", order_text, re.M)
    value = re.split(r"\s+#", m.group(1))[0].strip() if m else ""  # a trailing ` # comment` is not the ref
    value = BRACKETED.sub(" ", value).strip()  # 2.2.5 (B10): `origin/main @ abc1234（v2.2.4）`: brackets are a comment
    found = BASE_SHA.search(value)
    if not found:  # no commit named (e.g. `main @ <placeholder>`): nothing to compare, and no note (older orders unchanged)
        return []
    problems = []

    def warn(message):
        (problems if config["strict"] else notes).append(("" if config["strict"] else "WARN ") + "BASE_REF: " + message)
        return problems

    sha, ref = found.group("sha").lower(), found.group("ref") or ""
    code, top = base_git(repo, "rev-parse", "--show-toplevel")
    if code:
        return warn(f"not compared with the remote: {repo} is not a git checkout (give --repo <project checkout>)")
    code, remotes = base_git(repo, "remote")
    if code:  # 4.0.0 B9e: say git failed, not "the repository has no remote"
        return warn(f"not compared with the remote: git remote failed (exit {exit_text(code)}): "
                    f"{' '.join(remotes.split())[-300:] or 'no output'}")
    remotes = remotes.split()
    remote, branch = None, None
    if "/" in ref and ref.split("/", 1)[0] in remotes:
        remote, branch = ref.split("/", 1)
    elif remotes:
        remote = "origin" if "origin" in remotes else remotes[0]
        branch = ref if ref and "/" not in ref else None
    if not remote:
        return warn("not compared with the remote: the repository has no remote")
    if config["fetch"]:
        key = (top, remote)
        if key not in fetched:
            fetched[key] = base_git(repo, "fetch", "--quiet", remote)
        code, message = fetched[key]
        if code:
            return warn(f"not compared with the remote: git fetch {remote} failed "
                        f"({message.splitlines()[-1][:200] if message else code})")
    else:
        notes.append(f"BASE_REF: compared with the local copy of {remote} (\"base_ref\": {{\"fetch\": false}}); not fetched")
    if not branch:
        code, head = base_git(repo, "symbolic-ref", "--short", f"refs/remotes/{remote}/HEAD")
        branch = head.split("/", 1)[1] if not code and "/" in head else "main"
    tip_ref = f"{remote}/{branch}"
    code, tip = base_git(repo, "rev-parse", "--verify", "-q", tip_ref + "^{commit}")
    if code:
        return warn(f"not compared with the remote: {tip_ref} does not exist")
    code, full = base_git(repo, "rev-parse", "--verify", "-q", sha + "^{commit}")
    if code:
        return warn(f"commit {sha} does not exist in {top}" + (" (even after fetching)" if config["fetch"] else ""))
    if full == tip:
        notes.append(f"BASE_REF {sha} = {tip_ref} ({'fetched now' if config['fetch'] else 'local copy'})")
        return []
    code, behind = base_git(repo, "rev-list", "--count", f"{full}..{tip}")
    code2, ahead = base_git(repo, "rev-list", "--count", f"{tip}..{full}")
    if code or code2:  # 4.0.0 B9e: a count git could not make is not 0 behind ("not stale")
        said = behind if code else ahead
        return warn(f"not compared with the remote: git rev-list --count failed (exit {exit_text(code or code2)}): "
                    f"{' '.join(said.split())[-300:] or 'no output'}")
    behind, ahead = int(behind or 0), int(ahead or 0)
    if behind:
        return warn(f"{sha} is {behind} commit(s) behind {tip_ref} ({tip[:10]})" + (f" and {ahead} ahead" if ahead else "")
                    + f"; start the work from {tip_ref} (git fetch, then a branch from it) or write in the order why not")
    notes.append(f"BASE_REF {sha} is {ahead} commit(s) ahead of {tip_ref} (not pushed yet); not stale")
    return []


def order_value(text, key):
    """The value of an order's `KEY = value` header line, or None (3.0.0 B8)."""
    m = re.search(rf"^[ \t]*{re.escape(key)}[ \t]*=[ \t]*(.+?)[ \t]*$", text, re.M)
    return m.group(1) if m else None


def python_word(os_name=os.name):
    """The Python command a worker types (4.0.0 B8g): `python` on Windows (the python.org installer and the Store put
    `python` on PATH, not always `python3`), `python3` elsewhere (PEP 394; Ubuntu and Debian have no `python` unless a
    package adds it). Not sys.executable: the printed commands are for a person to copy on any machine."""
    return "python" if os_name == "nt" else "python3"


def shell_quote(part):
    """A command part as a worker types it in pwsh or bash: quoted when it holds anything but plain path characters."""
    part = str(part)
    return part if re.fullmatch(r"[\w./:=@+,-]+", part) else '"' + part.replace('"', '\\"') + '"'


def skeleton_worktree_line(root):
    """The report's WORKTREE line from tools/worktree.py (git folders), so it is never typed by hand (3.0.0 B8)."""
    import importlib.util
    try:
        spec = importlib.util.spec_from_file_location("dw_worktree_for_gate", pathlib.Path(__file__).with_name("worktree.py"))
        module = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(module)
        line = module.worktree_line(root)
    except (OSError, ImportError, AttributeError) as error:
        line, root = None, f"{root}; {error}"
    return line or f"WORKTREE: <跑 worktree.py status <checkout> 貼上：{root}>"


# 5.0.0 C2A2 (KI-216): the templates/TASK_REPORT.md fields the skeleton writes beyond REPORT_FIELDS, each with the
# placeholder it gets (NONE or N/A answers one that does not apply), and the template fields it leaves out, each
# written only in a case the order does not fix. selftest checks that every template field is in one or the other.
SKELETON_FIELDS = {
    "BETTER_WAY": "<NONE 或一個一行：- BW-1 做法｜好在哪｜代價>",
    "DECIDED_FOR_PO": "<NONE 或你自己選的做法，和怎麼改回去>",
    "SIBLINGS_CHECKED": "<NONE 或同類查了哪些、有沒有一樣的問題（修錯或改既有的東西時）>",
    "PO_ACCEPTANCE": "<NONE 或 日期 + PO 原話出處（檔名#行、訊息編號或原話），或 PO_ACCEPTANCE.json 路徑>",
    "RESEARCH": "<C0 檔路徑或「工單 C0 節」；ROUTINE 寫 N/A>",
    "REFERENCES_TRIED": "<NONE 或試過的外部做法和結果（回報做不到、GAP 時必填）>",
    "BLOCKED_BY_GUARD": "<NONE 或被擋的規則 ID、那一步、Allowed 的寫法試了沒有、要總監決定什麼>",
    "REVIEW_PACK": "<NONE 或盲審包資料夾；有寫就照 templates/TASK_REPORT.md 補 PACK_CHECK、BLIND_AUDIT、KNOWN_DEFECTS、"
                   "COMMON_SENSE_GATE、PO_FOUND_MISSES、REVIEW_SYSTEM_FAILURES>",
}
SKELETON_LEAVES_OUT = {
    "KNOWN_DEFECTS": "成品類交件（寫 REVIEW_PACK 時）",
    "KEPT": "改外觀、換版面或搬動既有的東西（只提醒，templates/work_order/goals.md）",
    "CANDIDATE_ID": "同一個 commit 有兩份以上成品",
    "PROTECTED_CHANGED": "有保護的測試檔（scope_check.py 印這一行）",
    "AUDIT_RANGE": "有裝動作紀錄（選用）",
    "SESSION_ID": "有裝動作紀錄（選用）",
    "COMMON_SENSE_GATE": "寫 REVIEW_PACK 時",
    "PACK_CHECK": "寫 REVIEW_PACK 時",
    "BLIND_AUDIT": "寫 REVIEW_PACK 時",
    "PO_FOUND_MISSES": "寫 REVIEW_PACK 時",
    "REVIEW_SYSTEM_FAILURES": "寫 REVIEW_PACK 時",
    "DOWNSTREAM_SYNC": "有 DOWNSTREAMS 清單又修了 P0／P1",
    "RESEARCH_COST": "有外部研究",
    "CONCLUSION_CLASS": "有研究結論",
    "BORROWED": "RESEARCH 不是 N/A（有 C0）時寫抄誰表（5.0.0 KI-155，只提醒）",
}


def skeleton_line(key, value=None):
    return f"{key}: {value or SKELETON_FIELDS[key]}"


def skeleton_left(fields):
    """KI-216: `KEY: placeholder left` for each SKELETON_FIELDS field still holding the skeleton's own placeholder
    (other <...> text is the worker's answer)."""
    return [f"{key}: placeholder left: {mark}; Allowed: `{key}: NONE` (N/A for RESEARCH) or the answer"
            for key, mark in SKELETON_FIELDS.items() if mark in fields.get(key, "")]


def skeleton_research(text):
    """The RESEARCH value the order fixes (KI-216): N/A for a ROUTINE order, its PRIOR_ART file, its C0 section."""
    if header_value(text, "RESEARCH_CLASS") == "ROUTINE":
        return "N/A（ROUTINE）"
    prior = header_value(text, "PRIOR_ART")
    if prior and not blank(prior) and not PLACEHOLDER.search(CODE.sub("", prior)):
        return prior.strip("`")
    return "工單 C0 節" if c0_section(text) is not None else None


def report_skeleton(order_path, repo=None, evidence_dir=None):
    """(skeleton, commands) for `--report-skeleton` (3.0.0 B8, from dshdw 2.2.2-ds.3): a TASK REPORT with everything the
    order already fixes filled in (TASK_ID, worker, MODEL (EFFORT), BASE, ORDER line, ORDER_SHA256, the WORKTREE line,
    one TESTS line and one ACCEPTANCE row per AC with the statuses its type allows, RESEARCH when the order says
    ROUTINE or has its C0) and `<...>` where the worker writes, the 5.0.0 fields of SKELETON_FIELDS included (KI-216);
    and the commands that finish the job (evidence_record.py run per CHECKS line, scope_check.py --candidate,
    gate_check.py --match), after a note naming the template fields written only when they apply. A worker no longer
    reads this tool's source to learn the format. Left unfilled, it fails --report (placeholder left). Nothing is
    written but the --out file."""
    path = pathlib.Path(order_path)
    data = path.read_bytes()
    text = data.decode("utf-8-sig", errors="replace")
    digest = order_hash(data)
    ids, _ = order_identity(text, path)
    wo = order_key(ids) or path.stem
    acs = ac_table(text)
    checks = order_checks(text) or {}
    worker = order_value(text, "PRIMARY_WORKER") or ""
    named = re.search(r"「([^」]+)」", worker)
    worker = named.group(1) if named and not PLACEHOLDER.search(named.group(1)) else "<worker 名稱>"
    model = order_value(text, "MODEL / EFFORT") or ""
    model_parts = [part.strip() for part in re.split(r"[（(]", model)[0].split("/")]
    model = (f"{model_parts[0]} (EFFORT {model_parts[1]})" if len(model_parts) > 1 and model_parts[0] and model_parts[1]
             and not PLACEHOLDER.search(model) else "<MODEL (EFFORT ...)>")
    base = BASE_SHA.search(re.split(r"\s+#", order_value(text, "BASE_REF") or "")[0])
    base = base.group("sha") if base else "<BASE commit>"
    branch, head, clean = "<分支>", "<HEAD 40 位>", "<yes|no>"
    checkout = pathlib.Path(repo or ".")
    code, out = base_git(checkout, "rev-parse", "--abbrev-ref", "HEAD")
    if code == 0 and out and out != "HEAD":
        branch = out
    strict = RUNTIME.order_level(text)[0] == "Strict"
    revision = order_revision(text)
    lines = [
        "# TASK REPORT",
        "",
        "```text",
        f"<一句話結論：{wo} 完成／未完成什麼>",
        f"TASK_ID / WORKER / MODEL / BRANCH / BASE / HEAD / WORKTREE_CLEAN: {wo} / {worker} / {model} / {branch} / "
        f"{base} / {head} / {clean}",
        skeleton_worktree_line(checkout),
        f"ORDER: {path.name} REVISION {revision if revision is not None else '<n>'}",
        f"ORDER_SHA256: {digest}",
        skeleton_line("PO_ACCEPTANCE"),
        "RESULT: <PASS | PARTIAL | BLOCKED | FAIL>",
        "  ENGINEERING: <改了什麼、commit、檔數>",
        "  PRODUCT（成品）: <行為對上規格／驗收的哪幾條>",
        "  PERFORMANCE: <或 N/A：原因>",
        "  STABILITY: <既有功能有沒有動到>",
        "DONE:",
        "- <完成項目，附證據路徑>",
        skeleton_line("SIBLINGS_CHECKED"),
        skeleton_line("DECIDED_FOR_PO"),
        "TESTS:",
    ]
    for ac in acs:
        lines.append(f"- {ac} `{' '.join(map(shell_quote, checks[ac]))}`：<結果>" if ac in checks
                     else f"- {ac} <怎麼驗、結果>")
    lines += [
        "SCOPE_CHECK: <貼 scope_check.py 的最後一行>",
        "EVIDENCE: <evidence_record 的 .json 路徑，逗號分隔；沒有寫 NONE: 原因>",
        "RAN:",
        "- `<實際跑過的指令，一行一個>` exit=<N> at=<HH:MM>",
        "ACCEPTANCE:",
        "| ID | 實際 | 證據 | 狀態 |",
        "|---|---|---|---|",
    ]
    for ac, row in acs.items():
        kind = (row.get("type") or "AUTO").strip().upper()
        allowed = " / ".join(AC_STATUSES.get(kind, AC_STATUSES["AUTO"]))
        proof = "<evidence .json 檔名>" if kind == "AUTO" else "<證據路徑>"
        lines.append(f"| {ac} | <實際結果> | {proof} | <{allowed}> |")
    lines += [
        "UNVERIFIED: <NONE 或沒驗到的項目>",
        "KNOWN_ISSUES: <NONE 或已知問題>",
        "FAILED_ATTEMPTS: <NONE 或試過失敗的方法>",
        skeleton_line("RESEARCH", skeleton_research(text)),
        skeleton_line("REFERENCES_TRIED"),
        skeleton_line("BLOCKED_BY_GUARD"),
        "PACKS: NONE",
        skeleton_line("REVIEW_PACK"),
        "DECISIONS_NEEDED: <NONE 或要總監決定的事>",
        skeleton_line("BETTER_WAY"),
        "NEXT: <下一步>",
        "```",
        "",
    ]
    director, found = director_of(path)
    evidence = pathlib.Path(evidence_dir).resolve() if evidence_dir else director / "evidence"
    tools = pathlib.Path(__file__).resolve().parent
    py = f"{python_word()} -I -X utf8"
    cwd = shell_quote(checkout.resolve().as_posix())
    order = shell_quote(path.resolve().as_posix())
    out_dir = shell_quote(evidence.as_posix())
    commands = [f"# {wo}: run these after the last commit (tick every task before that commit, so the evidence "
                "is recorded at the HEAD the report names)",
                "# add when it applies (templates/TASK_REPORT.md): "
                + "; ".join(f"{key} ({why})" for key, why in SKELETON_LEAVES_OUT.items())]
    if not found and not evidence_dir:
        commands.append(f"# NOTE: no DIRECTOR folder found for this order (not in orders/ or DIRECTOR/, no DIRECTOR_LOG.md "
                        f"beside it); the paths below use the order's own folder {director.as_posix()}: pass "
                        "--evidence-dir to use another")
    work_dir = re.split(r"\s+#", order_value(text, "WORK_DIR") or "")[0].strip()
    if work_dir and not PLACEHOLDER.search(work_dir) and work_dir.upper() != "NONE":
        tmp = (pathlib.Path(work_dir) / "tmp").as_posix()  # docs/02: temp files stay in WORK_DIR/tmp (worktree.py temp)
        commands.append(f"# TEMP first: PowerShell $env:TEMP='{tmp}'; $env:TMP='{tmp}'; $env:TMPDIR='{tmp}'  |  "
                        f"bash export TEMP='{tmp}' TMP='{tmp}' TMPDIR='{tmp}'")
    for ac in acs:
        if ac in checks:
            commands.append(f"{py} {shell_quote((tools / 'evidence_record.py').as_posix())} run --out-dir {out_dir} "
                            f"--order {order} --cwd {cwd} --label {ac} -- " + " ".join(map(shell_quote, checks[ac])))
    commands.append(f"{py} {shell_quote((tools / 'scope_check.py').as_posix())} --order {order} --repo {cwd} "
                    "--candidate <git rev-parse HEAD>")
    report = shell_quote((director / "reports" / f"{wo}_TASK_REPORT.md").as_posix())
    commands.append(f"{py} {shell_quote((tools / 'gate_check.py').as_posix())} --match {report} {order} "
                    f"--evidence-dir {out_dir} --repo {cwd}"
                    + (" --candidate <git rev-parse HEAD> --dispatch-log <DIRECTOR_LOG.md>" if strict else ""))
    return "\n".join(lines), commands


# 4.0.0 (R-01, DW2): before a release, someone independent of the author checks the work against its domain. IEEE 1012
# names two kinds of independence: technical (a different model or different data) and managerial (the reviewer does
# not answer to the author). A model rates its own output higher (self-preference, arXiv 2404.13076), so a review by
# the author's own model is not one.
DOMAIN_REVIEW_FIELDS = ("CANDIDATE", "SNAPSHOT", "REVIEWER", "REVIEWER_MODEL", "AUTHOR", "AUTHOR_MODEL", "MANAGED_BY",
                        "VERDICT")
DOMAIN_REVIEW_WAIVER = re.compile(r"^[ \t]*\|.*DOMAIN_REVIEW.*(?:不適用|\bN/?A\b|not applicable)", re.M | re.I)
DOMAIN_REVIEW_HUMAN = "HUMAN"  # REVIEWER_MODEL of a person: technically independent of any model


def director_base(folder):
    """The DIRECTOR folder: folder itself, or its DIRECTOR/ when folder holds one and has no evidence/ of its own."""
    base = pathlib.Path(folder)
    return base / "DIRECTOR" if not (base / "evidence").is_dir() and (base / "DIRECTOR").is_dir() else base


def project_rules(base):
    """4.0.0: the highest DW_RULES of the orders in base/orders, or None when no order says it (an older project)."""
    orders = base / "orders"
    found = [rules_version(read_or_none(p) or "") for p in sorted(orders.glob("*.md"))] if orders.is_dir() else []
    found = [v for v in found if v]
    return max(found) if found else None


def domain_review_fields(text, folder, notes, label):
    """4.0.0 (R-01): what is wrong with one DOMAIN_REVIEW file (templates/DOMAIN_REVIEW.md): an empty field, a snapshot
    whose sha256 is missing or no longer matches, the author's own model as reviewer, a reviewer who answers to the
    author, a VERDICT other than PASS."""
    found = []
    values = {}
    for key in DOMAIN_REVIEW_FIELDS:
        value = header_value(text, key)
        if value is None:
            found.append(f"{key}: missing")
        elif blank(value) or PLACEHOLDER.search(CODE.sub("", value)):
            found.append(f"{key}: empty or a placeholder")
        else:
            values[key] = value.strip("`")
    snapshot = values.get("SNAPSHOT", "")
    digest = re.search(r"sha256[=:]\s*([0-9a-fA-F]{64})\b", snapshot)
    if snapshot and not digest:
        found.append("SNAPSHOT: write `<file> sha256=<64 hex>` (the exact file the reviewer read)")
    elif digest:
        name = snapshot.split()[0]
        path = pathlib.Path(name) if pathlib.Path(name).is_absolute() else folder / name
        if path.is_file():
            if hashlib.sha256(path.read_bytes()).hexdigest() != digest.group(1).lower():
                found.append(f"DOMAIN_REVIEW_SNAPSHOT_CHANGED: {name} is not the file the review read (sha256 differs)")
        else:
            notes.append(f"NOT_CHECKED DOMAIN_REVIEW {label}: snapshot {name} not found beside the review")
    same = lambda a, b: a.casefold().split() == b.casefold().split()  # noqa: E731
    reviewer, author = values.get("REVIEWER_MODEL"), values.get("AUTHOR_MODEL")
    if reviewer and author and same(reviewer, author) and reviewer.upper() != DOMAIN_REVIEW_HUMAN:
        found.append(f"DOMAIN_REVIEW_SELF: REVIEWER_MODEL is the AUTHOR_MODEL ({reviewer}); a model favours its own "
                     "output, so the review needs a different model, a person (HUMAN) or different data")
    if values.get("MANAGED_BY") and values.get("AUTHOR") and same(values["MANAGED_BY"], values["AUTHOR"]):
        found.append(f"DOMAIN_REVIEW_NOT_INDEPENDENT: MANAGED_BY is the AUTHOR ({values['AUTHOR']}); the reviewer must "
                     "not answer to the one reviewed")
    if values.get("REVIEWER") and values.get("AUTHOR") and same(values["REVIEWER"], values["AUTHOR"]):
        found.append(f"DOMAIN_REVIEW_SELF: REVIEWER is the AUTHOR ({values['AUTHOR']})")
    if values.get("VERDICT") and values["VERDICT"].split()[0].upper() != "PASS":
        found.append(f"DOMAIN_REVIEW_NOT_PASS: VERDICT is {values['VERDICT']}; fix and review again before the release")
    cheap = header_value(text, "CHEAP_CHECKS")  # 4.0.0 (L-400-03): the cheap checks pass first, then the costly review
    if cheap is None or blank(cheap) or PLACEHOLDER.search(CODE.sub("", cheap)):
        notes.append(f"WARN DOMAIN_REVIEW_NO_CHEAP_CHECKS {label}: write CHEAP_CHECKS = <command> exit=0 ... (the "
                     "tests and numbers that passed before this review was asked for)")
    elif re.search(r"\b[Ee][Xx][Ii][Tt]\s*=\s*[1-9]|\bFAIL\b(?!\s*[=:]\s*0\b)", cheap):  # FAIL=0 is a count
        found.append("DOMAIN_REVIEW_BEFORE_CHEAP_CHECKS: CHEAP_CHECKS shows a check that failed; pass the cheap checks "
                     "first, then ask for the costly review")
    return found, values.get("CANDIDATE", "")


def domain_review_problems(folder, notes):
    """4.0.0 (R-01, DW2): gate_check --final needs a passing DOMAIN_REVIEW*.md (in DIRECTOR/, DIRECTOR/reviews/ or
    DIRECTOR/evidence/) for the delivered candidate, unless DECISION_REGISTER.md has a `DOMAIN_REVIEW 不適用` row.
    A project with an order of DW_RULES = 4.0.0 or later fails (✗ NO_DOMAIN_REVIEW ...); an older one gets WARN notes."""
    base = director_base(folder)
    enforced = (project_rules(base) or (0,)) >= RULES_FROM
    problems = []

    def flag(message):
        if enforced:
            problems.append("✗ " + message)
        else:
            notes.append("WARN " + message + " (no order with DW_RULES = 4.0.0: a warning only)")

    folders = [base, base / "reviews", base / "evidence"]
    reviews = sorted({p for d in folders if d.is_dir() for p in d.glob("DOMAIN_REVIEW*.md") if p.is_file()})
    if not reviews:
        register = read_or_none(base / "DECISION_REGISTER.md") if (base / "DECISION_REGISTER.md").is_file() else None
        if register and DOMAIN_REVIEW_WAIVER.search(register):
            notes.append("DOMAIN_REVIEW waived: DECISION_REGISTER.md has a DOMAIN_REVIEW 不適用 row")
            return problems
        flag("NO_DOMAIN_REVIEW: no DOMAIN_REVIEW*.md in DIRECTOR/, DIRECTOR/reviews/ or DIRECTOR/evidence/; before a "
             "release someone independent of the author checks the work against its domain (templates/DOMAIN_REVIEW.md), "
             "or DECISION_REGISTER.md records `DOMAIN_REVIEW 不適用` and why")
        return problems
    delivery = read_or_none(base / "evidence" / "DELIVERY.json") if (base / "evidence" / "DELIVERY.json").is_file() else None
    try:
        delivered = str(json.loads(delivery).get("candidate") or "").lower() if delivery else ""
    except (ValueError, AttributeError):
        delivered = ""
    results = []
    for path in reviews:
        text = read_or_none(path)
        if text is None:
            results.append((path, ["not UTF-8 text (or cannot be read)"]))
            continue
        found, named = domain_review_fields(text, path.parent, notes, path.name)
        named = named.lower()
        if delivered and named and not (len(named) >= 7 and (delivered.startswith(named) or named.startswith(delivered))):
            notes.append(f"DOMAIN_REVIEW {path.name}: reviews {named[:12]}, not the delivered candidate "
                         f"{delivered[:12]}; not counted")
            continue
        results.append((path, found))
    if not results:
        flag(f"DOMAIN_REVIEW_STALE: no DOMAIN_REVIEW names the delivered candidate {delivered[:12]}; review the version "
             "that is delivered")
    elif all(found for _, found in results):
        for path, found in results:
            for item in found:
                flag(f"DOMAIN_REVIEW {path.name}: {item}")
    return problems


# 4.0.0 B8b (L-400-04): the coordinator's own work is reviewed like anyone else's. When the delivered order's
# PRIMARY_WORKER (or the verdict's AUTHOR:) is the coordinator, no review record of it - the gate verdict, a
# DOMAIN_REVIEW - may be written by the coordinator or by someone who answers to the coordinator (MANAGED_BY). The PO
# is independent of everyone. Who the coordinator is: DW's own role names, the orders' ISSUED_BY, and
# runtime.roles.director_names / director_sessions of director_work.json; 6.1.0 (KI-515): the whole name, not a word inside one. Explanation: docs/07_quality_gates.md 5b.
COORDINATOR_NAMES = ("總監", "協調者", "director", "coordinator")
OWNER_NAMES = ("PO", "product owner", "產品負責人")
SIGNED_LINE = re.compile(r"^\s*\d{4}-\d{2}-\d{2}[ T]\d{1,2}:\d{2}\S*\s+(.+?)\s*$")
COORDINATOR_NEXT = ("next step: ask someone who does not answer to the coordinator (the PO, or a reviewer the PO "
                    "manages) to review it, and write REVIEWER: <who> and MANAGED_BY: <whom they answer to> in the "
                    "verdict (docs/07_quality_gates.md 5b)")


def person(value):
    """A name as written in a record, without session, brackets, quotes, a <placeholder> or a trailing date."""
    value = re.sub(r"<[^>]*>", "", str(value or ""))
    value = re.split(r"\s+\d{4}-\d{2}-\d{2}", value)[0]
    value = re.sub(r"^\s*session\s*", "", value, flags=re.I)
    return re.sub(r"[「」『』`\"'*]", "", value).strip()


def named_as(name, aliases):
    """Does the name say one of the aliases (the user's)? ASCII aliases match whole words, any case; others match inside the name."""
    name = person(name).casefold()
    for alias in aliases:
        alias = person(alias).casefold()
        if not alias or not name:
            continue
        if re.fullmatch(r"[\x00-\x7f]+", alias):
            if re.search(rf"(?<![a-z0-9_]){re.escape(alias)}(?![a-z0-9_])", name):
                return True
        elif alias in name:
            return True
    return False


def whole_name(name):
    """The name as it is compared: without the note in brackets, in one case."""
    return person(re.sub(r"[（(][^（）()]*[）)]", "", str(name or ""))).casefold()


def same_name(name, names):
    """Is it one of the names, whole (`總監（Claude B）` is 總監; `Art Director Chen` is not director), or DW's role name with a letter or number (`總監 B`)?"""
    name = whole_name(name)
    return bool(name) and (name in {whole_name(n) for n in names}
                           or any(re.fullmatch(rf"{re.escape(role)}\s*[a-z0-9]{{1,2}}", name) is not None for role in COORDINATOR_NAMES if role in names))


def coordinator_aliases(base, config, notes):
    """The names the coordinator goes by: built-in, every order's ISSUED_BY, and runtime.roles.director_names /
    director_sessions of --config, else director_work.json in the DIRECTOR folder or the one above it."""
    names = list(COORDINATOR_NAMES)
    orders = base / "orders"
    for path in sorted(orders.glob("*.md")) if orders.is_dir() else []:
        issued = person(order_value(read_or_none(path) or "", "ISSUED_BY") or "")
        if issued:
            names.append(issued)
    found = [pathlib.Path(config)] if config else [f / "director_work.json" for f in (base, base.parent)]
    path = next((f for f in found if f.is_file()), None)
    if path is not None:
        try:
            data = json.loads(path.read_text(encoding="utf-8-sig"))
            roles = (data.get("runtime") or {}).get("roles") or {}
            for key in ("director_names", "director_sessions"):
                names += [str(n) for n in roles.get(key) or [] if str(n).strip()]
        except (OSError, ValueError, AttributeError) as error:
            notes.append(f"COORDINATOR names: {path.name} cannot be read ({error}); built-in names and ISSUED_BY used")
    return names


def verdict_people(text):
    """(author, reviewer, managed_by) of a gate verdict: AUTHOR: / REVIEWER: / MANAGED_BY: lines; the reviewer
    defaults to the name after the time on the signed second line (templates/GATE_VERDICT.md)."""
    def line(key):
        m = re.search(rf"^[ \t]*{key}[ \t]*[:=][ \t]*(.+?)[ \t]*$", text, re.M)
        return person(m.group(1)) if m and person(m.group(1)) else None
    reviewer = line("REVIEWER")
    if reviewer is None:
        lines = text.splitlines()
        signed = SIGNED_LINE.match(lines[1]) if len(lines) > 1 else None
        reviewer = person(signed.group(1)) if signed else None
    return line("AUTHOR"), reviewer or None, line("MANAGED_BY")


def coordinator_review_problems(folder, notes, config=None):
    """4.0.0 B8b (L-400-04): gate_check --final fails (✗ COORDINATOR_...) when the coordinator's own work was reviewed by
    the coordinator or by someone who answers to the coordinator. An order with DW_RULES = 4.0.0 or later fails;
    an older project gets WARN notes."""
    base = director_base(folder)
    problems, enforced = [], (project_rules(base) or (0,)) >= RULES_FROM

    def flag(message):
        if enforced:
            problems.append(f"✗ {message}; {COORDINATOR_NEXT}")
        else:
            notes.append(f"WARN {message} (no order with DW_RULES = 4.0.0: a warning only)")

    record = base / "evidence" / "DELIVERY.json"
    try:
        data = json.loads(read_or_none(record) or "{}") if record.is_file() else {}
    except ValueError:
        data = {}
        notes.append("NOT_CHECKED COORDINATOR review: DELIVERY.json cannot be read")  # 6.0.0 (KI-411)
    data = data if isinstance(data, dict) else {}
    order, delivered = str(data.get("order") or ""), str(data.get("candidate") or "").lower()
    coordinators = coordinator_aliases(base, config, notes)
    owners = list(OWNER_NAMES)
    read = {}

    def is_coordinator(name):
        """A name that only holds the coordinator's (`Claude 總監`, `Art Director Chen`) may be either: it counts as the coordinator, as before 6.1.0, until
        the Director kept one line that it is somebody else."""
        if not name or named_as(whole_name(name), owners):
            return False
        if not same_name(name, coordinators) and name not in read:
            read[name] = named_as(name, coordinators)
            if read[name]:
                left, said = RUNTIME.director_read("who_it_is", base, [f"{name} 不是總監，是另一個人"])
                read[name] = bool(left)
                notes.append(f"COORDINATOR name {name}: 名字裡有總監的名字，當成總監。是別人的話：{said[0].partition('一句就放行：')[2] or said[0]}" if left else said[0])
        return read.get(name, True)
    if len(coordinators) == len(COORDINATOR_NAMES):
        notes.append("NOT_CHECKED COORDINATOR names: no order says ISSUED_BY and director_work.json has no runtime.roles.director_names, so only "
                     f"{' / '.join(COORDINATOR_NAMES)} count as the coordinator")
    checked = 0
    if order:
        rx = re.compile(re.escape(order) + r"(?!\d)", re.I)
        orders = sorted(p for p in (base / "orders").glob("*.md") if rx.search(p.name)) \
            if (base / "orders").is_dir() else []
        if len(orders) != 1:
            notes.append(f"NOT_CHECKED COORDINATOR review: {len(orders)} order files match {order}, wanted one")
        author = person(order_value(read_or_none(orders[0]) or "", "PRIMARY_WORKER") or "") if len(orders) == 1 else ""
        verdict = base / str(data.get("verdict") or "") if data.get("verdict") else None
        if verdict is None or not verdict.is_file():
            found = [v for v in base.rglob("*.md") if "VERDICT" in v.name.upper() and rx.search(v.name)]
            verdict = max(found, key=lambda v: (v.stat().st_mtime, v.name)) if found else None
        said_author, reviewer, managed = verdict_people(read_or_none(verdict) or "") if verdict else (None,) * 3
        mine = [a for a in (author, said_author) if a and is_coordinator(a)]
        if mine and verdict is None:
            checked += 1
            flag(f"COORDINATOR_NOT_REVIEWED {order}: the work is the coordinator's own ({mine[0]}) and has no gate "
                 "verdict")
        elif mine:
            checked += 1
            name = verdict.name
            if reviewer is None:
                flag(f"COORDINATOR_REVIEWER_UNKNOWN {name}: the work is the coordinator's own ({mine[0]}); the "
                     "verdict names no reviewer (REVIEWER: or the signed second line)")
            elif is_coordinator(reviewer) or same_name(reviewer, mine):
                flag(f"COORDINATOR_SELF_REVIEW {name}: the work is the coordinator's own ({mine[0]}) and the verdict "
                     f"is signed by {reviewer}")
            elif named_as(reviewer, owners):
                pass  # the PO answers to no one in the project
            elif managed is None:
                flag(f"COORDINATOR_REVIEW_NO_MANAGER {name}: the work is the coordinator's own ({mine[0]}); write "
                     f"MANAGED_BY: <whom {reviewer} answers to>")
            elif is_coordinator(managed) or same_name(managed, mine):
                flag(f"COORDINATOR_REVIEW_NOT_INDEPENDENT {name}: the reviewer {reviewer} answers to {managed}, the "
                     "coordinator whose work it is")
    folders = [base, base / "reviews", base / "evidence"]
    for path in sorted({r for d in folders if d.is_dir() for r in d.glob("DOMAIN_REVIEW*.md") if r.is_file()}):
        text = read_or_none(path) or ""
        named = (header_value(text, "CANDIDATE") or "").strip("`").lower()
        same = len(named) >= 7 and (delivered.startswith(named) or named.startswith(delivered))
        if named and delivered and not same:
            continue  # another candidate: domain_review_problems says so
        author, reviewer, managed = (person(header_value(text, k) or "") for k in ("AUTHOR", "REVIEWER", "MANAGED_BY"))
        if not is_coordinator(author):
            continue
        checked += 1
        if reviewer and (is_coordinator(reviewer) or same_name(reviewer, [author])):
            flag(f"COORDINATOR_SELF_REVIEW {path.name}: AUTHOR {author} is the coordinator and so is REVIEWER "
                 f"{reviewer}")
        elif reviewer and not named_as(reviewer, owners) and managed and is_coordinator(managed):
            flag(f"COORDINATOR_REVIEW_NOT_INDEPENDENT {path.name}: AUTHOR {author} is the coordinator and the reviewer "
                 f"answers to {managed}")
    if checked:
        notes.append(f"COORDINATOR review: {checked} record(s) of the coordinator's own work checked")
    return problems


# 4.0.0 (R-02, L-400-22, L-400-07): the acceptance table of an order with DW_RULES = 4.0.0 says, per AC, which test level
# and test type it is, where its expected value comes from (an oracle independent of the program, or SELF: the
# program's own output copied back), and for visual or real-data checks which reference sample it is compared with.
AC_LEVELS = tuple(VOCAB["ac_levels"])  # 單元 / 整合 / 系統 / 驗收
AC_TEST_TYPES = tuple(VOCAB["ac_test_types"])  # 功能 / 效能 / 視覺 / ...
ORACLE_SOURCES = VOCAB["oracle_sources"]  # source -> INDEPENDENT | SELF (the mapping is the Director's)
# A PROPERTY oracle is independent only when it says where the property comes from: PROPERTY（規格第 3 條）,
# PROPERTY: docs/domain.md, or a 參考樣本 in its row; with no source it counts as SELF (Director ruling, 2026-12-04).
ORACLE_NEEDS_SOURCE = frozenset(VOCAB.get("oracle_needs_source", ()))
ORACLE_CITED = re.compile(r"([A-Za-z_]+)\s*(?:[（(]([^）)]*)[）)]|[:：]\s*([^,，、+]*))")
AC_FIELD_ALIASES = {"level": ("測試層級", "驗證層", "level", "test level", "layer"),
                    "test type": ("測試類型", "test type"),
                    "oracle": ("預期來源", "oracle"),
                    "reference sample": ("參考樣本", "reference sample", "reference"),
                    "unit": ("單位", "unit", "units")}
AC_FIELD_NAMES = {"level": "測試層級", "test type": "測試類型", "oracle": "預期來源", "reference sample": "參考樣本"}
AC_LEVEL_WORDS = {"unit": "單元", "integration": "整合", "system": "系統", "acceptance": "驗收"}
AC_TYPE_WORDS = {"functional": "功能", "performance": "效能", "visual": "視覺", "security": "安全",
                 "compatibility": "相容", "usability": "可用性", "reliability": "穩定"}
AC_BARE_NUMBER = re.compile(r"(?<![\w.\-/:#])\d+(?:[.,]\d+)?(?=\s*(?:$|[,，、;；。)）]))")  # a number with nothing written after it


def ac_field_value(row, field):
    """The cell of row under one of field's header names (case-insensitive), or None when no such column."""
    names = {name.casefold() for name in AC_FIELD_ALIASES[field]}
    for key, cell in row.items():
        if str(key).strip().casefold() in names:
            return cell.strip()
    return None


def oracle_names(cell):
    """(names, cited) of a 預期來源 cell: its oracle words upper-cased, and the set of those written with a source
    after them, PROPERTY（規格第 3 條） or PROPERTY: docs/domain.md (an empty or <placeholder> source is no source)."""
    cited = set()

    def bare(m):
        source = (m.group(2) if m.group(2) is not None else m.group(3) or "").strip()
        if source and not blank(source) and not PLACEHOLDER.search(CODE.sub("", source)):
            cited.add(m.group(1).upper())
        return m.group(1) + " "
    words = re.split(r"[\s,/+、，]+", ORACLE_CITED.sub(bare, cell or ""))
    return [w.upper() for w in words if w], cited


def ac_fields_problems(text, strict, notes, order_path=None):
    """4.0.0 (R-02): WARN notes (`✗` problems under --strict, except AC_UNITLESS) for an order with DW_RULES = 4.0.0 or later whose
    acceptance table lacks 測試層級 / 測試類型 / 預期來源 / 參考樣本, leaves one empty or outside the vocabulary,
    has only SELF oracles (ORACLE_SELF_ONLY), a visual or real-data AC without a reference sample, or a performance
    number with no unit (AC_UNITLESS); also a missing CONTINUES_ROUNDS_OF line. An older order is not checked."""
    if not PRIOR_ART.rules_held(text, order_path)[0]:
        return []
    problems = []
    sink = _StrictNotes(problems) if strict else notes
    value = header_value(text, "CONTINUES_ROUNDS_OF")
    if value is None or blank(value) or PLACEHOLDER.search(CODE.sub("", value)):
        sink.append("WARN ROUNDS_CARRY_MISSING: CONTINUES_ROUNDS_OF is " + ("missing" if value is None else "empty")
                    + "; a follow-up order names the defects whose fix rounds it continues, any other order writes NONE "
                    "(round_check.py --across)")
    rows = ac_table(text)
    if not rows:
        return problems
    sample = next(iter(rows.values()))
    missing = [AC_FIELD_NAMES[f] for f in AC_FIELD_NAMES if ac_field_value(sample, f) is None]
    if missing:
        sink.append(f"WARN AC_FIELDS: the acceptance table has no column {', '.join(missing)} "
                    "(templates/WORK_ORDER.md E; docs/02)")
    sources = []
    for ac, row in rows.items():
        empty = [AC_FIELD_NAMES[f] for f in ("level", "test type", "oracle")
                 if ac_field_value(row, f) is not None and (blank(ac_field_value(row, f))
                                                           or PLACEHOLDER.search(CODE.sub("", ac_field_value(row, f))))]
        if empty:
            sink.append(f"WARN AC_FIELDS {ac}: {', '.join(empty)} empty")
        level = ac_field_value(row, "level")
        if level and "測試層級" not in empty and AC_LEVEL_WORDS.get(level.casefold(), level) not in AC_LEVELS:
            sink.append(f"WARN AC_LEVEL {ac}: 測試層級 is {level}, not one of {' / '.join(AC_LEVELS)}")
        kind = ac_field_value(row, "test type")
        kind = AC_TYPE_WORDS.get(kind.casefold(), kind) if kind else kind
        if kind and "測試類型" not in empty and kind not in AC_TEST_TYPES:
            sink.append(f"WARN AC_TEST_TYPE {ac}: 測試類型 is {kind}, not one of {' / '.join(AC_TEST_TYPES)}")
        oracle = ac_field_value(row, "oracle")
        named, cited = oracle_names(oracle) if "預期來源" not in empty else ([], set())
        unknown = [w for w in named if w not in ORACLE_SOURCES]
        if unknown:
            sink.append(f"WARN AC_ORACLE {ac}: 預期來源 {', '.join(unknown)} is not one of {' / '.join(ORACLE_SOURCES)}")
        reference = ac_field_value(row, "reference sample")
        has_reference = bool(reference) and not blank(reference) and reference not in ("—", "-", "NONE") and not             PLACEHOLDER.search(CODE.sub("", reference))
        sources += ["SELF" if w in ORACLE_NEEDS_SOURCE and w not in cited and not has_reference else ORACLE_SOURCES[w]
                    for w in named if w in ORACLE_SOURCES]
        if (kind == "視覺" or {"REAL_DATA", "REFERENCE_IMPL"} & set(named)) and (
                not reference or blank(reference) or reference in ("—", "-", "NONE")
                or PLACEHOLDER.search(CODE.sub("", reference))):
            sink.append(f"WARN AC_NO_REFERENCE {ac}: a visual or real-data check names no 參考樣本 (the reference image, "
                        "data file or implementation it is compared with)")
        unit = ac_field_value(row, "unit")
        bare = AC_BARE_NUMBER.search(CODE.sub("", row.get("expected", ""))) if kind == "效能" and (not unit or blank(unit)) else None
        if bare:  # a WARN even under --strict; 6.1.0 (KI-515): only a performance row, whose number is a measure; what follows a number is not judged
            notes.append(f"WARN AC_UNITLESS {ac}: a performance row whose 預期 has the number {bare.group(0)} and nothing after it; write the unit next "
                         "to it (ms, %, MB) or fill a 單位 column")
    if sources and all(s == "SELF" for s in sources):
        sink.append("WARN ORACLE_SELF_ONLY: every 預期來源 is SELF (the program's own output copied back); at least one "
                    "AC needs an independent oracle (SPEC, LITERATURE, HAND_CALC, REAL_DATA, REFERENCE_IMPL, or a "
                    "PROPERTY that names its source: PROPERTY（規格第 3 條） or a 參考樣本; without one it counts as SELF)")
    return problems


def frozen_notes(folder, notes):
    """4.0.0 (R-03, DW5): with DIRECTOR/FROZEN_LIST.md present, --final prints frozen_check.py's findings as notes:
    `~ WARN FROZEN_UNVERIFIED` per item never verified, and a note for each format problem (run frozen_check.py for
    the exit code). Frozen is "must not change by accident", not "verified correct"."""
    base = director_base(folder)
    path = RUNTIME.registered("frozen_file", base)
    if path is None or not path.is_file():
        if path is not None and RUNTIME.project_rule("frozen_file", str(base)):
            notes.append(f"NOT_CHECKED {path.name}：登記的凍結清單找不到，沒有查")
        return
    import importlib.util
    spec = importlib.util.spec_from_file_location("dw_frozen_check", pathlib.Path(__file__).with_name("frozen_check.py"))
    frozen = importlib.util.module_from_spec(spec)
    try:
        spec.loader.exec_module(frozen)
        problems, warnings, _ = frozen.check_list(path)
    except (OSError, UnicodeDecodeError, ValueError, ImportError) as error:
        notes.append(f"WARN FROZEN_LIST: {path.name} not checked ({type(error).__name__}); run frozen_check.py")
        return
    notes.extend(warnings)
    notes.extend(f"WARN FROZEN_LIST {problem} (frozen_check.py fails on it)" for problem in problems)


def sibling_tool(name):
    """A tool next to this one (tools/<name>.py), loaded as a module."""
    import importlib.util
    spec = importlib.util.spec_from_file_location(f"dw_{name}", pathlib.Path(__file__).with_name(f"{name}.py"))
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def future_time_problems(text, now=None):
    """5.0.0 C3W (KI-179 + WO-60 P-20, lessons 16, 93, 120): a record time in a RESUME_STATE later than now (10 minutes
    slack) fails `FUTURE_TIMESTAMP`: times are read from the clock. What counts as a record time, and the legal exit
    (a plan word or （未來）/(future) on the line; in a record field such as UPDATED: only the mark), are check_future_time.py's.
    DW_NOW (ISO, for tests) sets now."""
    now = now or os.environ.get("DW_NOW")
    now = (datetime.datetime.fromisoformat(now) if isinstance(now, str) else now) or datetime.datetime.now()
    now = now if now.tzinfo else now.astimezone()
    said = lambda line, stamp: (f"FUTURE_TIMESTAMP line {line}: {stamp} is later than now "  # noqa: E731
                                f"{now.isoformat(timespec='minutes')}; read the time from the clock (`date`); a time meant to "
                                "be later says （未來） on its line")
    checker = sibling_tool("check_future_time")
    return [said(*row) for row in sorted({r[:2] for fields in (False, True) for r in checker.future_stamps(text, now, fields=fields)})]


# 6.0.0 (KI-420): the papers --final reads, the project rule that names another file (or says it has none), and what is in it
PAPERS = {"known_issues_file": ("KNOWN_ISSUES.md", "已知問題總表"), "anti_repeat_file": ("ANTI_REPEAT_INDEX.md", "防重犯索引"),
          "plan_file": ("PLAN.md", "計畫"), "requests_file": ("REQUESTS.md", "要求清單"), "frozen_file": ("FROZEN_LIST.md", "凍結清單")}
PAPERS_FROM = (6, 0, 0)


def paper(base, rule, problems, notes):
    """The file, or None. Not there is NOT_CHECKED, never silence: a problem in a project with an order of DW_RULES 6.0.0 or later,
    a note in an older one; a plan is only missed when the project names one. A project that has none says so with its project rule."""
    name, what = PAPERS[rule]
    own = RUNTIME.project_rule(rule, str(base)) or {}
    if own.get("use", "").lower() == "off":
        notes.append(f"沒有{what}：專案寫明不用（{own['source']}）")
        return None
    tried = [base / own["use"], base.parent / own["use"]] if own else [base / name]
    found = next((p for p in tried if p.is_file()), None)
    if found is None:
        if rule == "plan_file" and not own:
            notes.append(f"沒有 {name}：這個專案沒有寫計畫，沒有東西要查")
            return None
        needed = bool(own) or unread_blocks(base)
        (problems if needed else notes).append(
            f"NOT_CHECKED {name}：找不到{what}（{'、'.join(p.as_posix() for p in tried)}），沒有查，不算通過。放在別處就在 director_work.json 的 "
            f"project_rules 寫 {rule} 和檔案路徑；還沒有，就從 templates/{name} 建一份空表" + ("" if needed else "（只提醒）"))
    return found


def papers_read(base):
    """6.0.0 (KI-420): ([what was registered or is there and gives nothing], [what was read]) of PAPERS, each file read right now with the
    reader the checks use: a file in another format is there and still says nothing. `--papers DIRECTOR` prints it."""
    bad, read = [], []
    for rule, (_, what) in PAPERS.items():
        path = RUNTIME.registered(rule, base)
        own = RUNTIME.project_rule(rule, str(base))
        if path is None or not (own or path.is_file()):
            continue
        name = f"{what} {path.name}"
        try:
            text = path.read_text(encoding="utf-8-sig")
            if rule == "known_issues_file":
                known, rule_line = sibling_tool("known_issues_check"), r"(?m)^[ \t]*\|.*\n[ \t]*\|[-:| \t]+$"
                rows = len(known.read_rows(text))  # a table with DW's columns and no row yet is only empty, as the install makes it
                other = bool(re.search(rule_line + r"\n[ \t]*\|", text)) or not known.ledger_tables(text) and bool(re.search(rule_line, text))
            elif rule == "requests_file":
                rows, other = len(sibling_tool("request_ledger").request_rows(text)), bool(text.strip()) and path.name != PAPERS[rule][0]
            elif rule == "frozen_file":
                rows, other = sibling_tool("frozen_check").check_list(path)[2]["rows"], 0
            elif rule == "anti_repeat_file":
                rows, other = sibling_tool("plan_check").index_count(text)
            else:
                rows, other = sibling_tool("plan_check").check_plan(path, None, None, roots=[base.parent])[2]["items"], 0
        except (OSError, UnicodeDecodeError, ValueError, ImportError) as error:
            bad.append(f"PAPER_NOT_READ {name}：讀不出來（{error if type(error) is ValueError else type(error).__name__}）；登記了也等於沒查")
            continue
        if rows:
            read.append(f"PAPER_READ {name}：讀到 {rows} 筆")
        elif other:
            bad.append(f"PAPER_NOT_READ {name}：檔案在，表格也在，一筆都讀不到；欄位照 templates/{PAPERS[rule][0]}，登記了也等於沒查")
        else:
            read.append(f"PAPER_READ {name}：還是空的")
    return bad, read


def papers_missing(base):
    """[(file name, what it is)] of PAPERS that ought to be there and are not: the project has orders of DW 6 (paper()). One it names itself is a
    problem of papers_read() already."""
    problems, out = [], []
    for rule, (name, what) in PAPERS.items():
        if RUNTIME.project_rule(rule, str(base)):
            continue
        before = len(problems)
        paper(pathlib.Path(base), rule, problems, [])
        out += [(RUNTIME.registered(rule, base).name, what)] if len(problems) > before else []
    return out


def papers_left(base):
    """6.2.0 (KI-653): [`CODE file：why`] of the papers nobody can check now, for the project's lists (notices.py): there and not readable, or not there."""
    bad, gone = papers_read(pathlib.Path(base))[0], papers_missing(base)
    fix = "指到讀得懂的檔（project_rules 的 use），或關掉並寫替代的檢查（instead、evidence）"
    return [f"{line}。{fix}" for line in bad] + \
        ([f"PAPER_MISSING {'、'.join(name for name, _ in gone)}：{'、'.join(what for _, what in gone)}該有卻找不到，等於沒查。從 templates/ 建一份，{fix}"] if gone else [])


KEPT_LINE = re.compile(r"^[ \t]*(?:[-*][ \t]+)?(?:\*\*)?(?:KEPT|原本有的)(?:（[^）\n]*）)?(?:\*\*)?[ \t]*[:：=][ \t]*([^\n]*(?:\n(?![ \t]*$|[ \t]*[A-Z][A-Z_ /]{2,40}?[:：=]|\*\*\d|---|```|#).+)*)", re.M)
NOT_NEEDED = re.compile(r"(?i)(?:N/?A|不用|不適用)(?![A-Za-z])")
STYLES = (".css", ".scss", ".sass", ".less", ".uss")
PAGES = (".html", ".htm", ".vue", ".svelte", ".jsx", ".tsx", ".astro", ".xaml", ".uxml")
PICTURES = (".png", ".jpg", ".jpeg", ".webp", ".gif", ".avif", ".svg", ".ico")


def said_kept(text):
    """What a report's KEPT line, or an order's 原本有的 line, says; None when it is not there or says nothing."""
    found = KEPT_LINE.search(re.sub(r"<!--.*?-->", "", text, flags=re.S))
    said = found.group(1).strip() if found else ""
    return None if no_words(said) and not NOT_NEEDED.match(said) or said.startswith("（改外觀") else said  # the last: the line of templates/TASK_REPORT.md as it came


def looks_changed(path, before, after):
    """Can this change of one file take something away from what the user sees? before / after: its bytes (after None: it is gone). Not when nothing
    changed, only words between the tags did, or lines without any style only came in; a style sheet or a picture counts with any change."""
    if after is None or path.lower().endswith(PICTURES):
        return before != after
    old, new = (data.decode("utf-8", "replace").replace("\r\n", "\n") for data in (before, after))
    if path.lower().endswith(PAGES):
        old, new = (re.sub(r"(?<!=)>([^<>{}]*)<", lambda m: ">" + "T" * bool(m[1].strip()) + "\n" * m[1].count("\n") + "<", text) for text in (old, new))
    if old == new:
        return False
    rest = iter(new.splitlines())
    came_in = "\n".join(set(new.splitlines()) - set(old.splitlines()))  # a line that comes in can hide what is there
    return path.lower().endswith(STYLES) or not all(line in rest for line in old.splitlines()) or bool(re.search(r"<style|style=|\bhidden\b|\.css\b", came_in))


def kept_warning(report, order, order_path, repo, candidate=None):
    """KI-459: the line that reminds of what was there before, or None. The order changes something the user already sees: it says so itself
    (`原本有的：`), or the files it changed were there at its BASE_REF and are pages, styles or pictures (any file, when one of its acceptance rows is of
    the type 視覺). The report then needs a KEPT line. Files and the order's own fields are read, no wording. Never a failure."""
    if said_kept(report) is not None:
        return None
    listed = said_kept(order)
    if listed is not None and NOT_NEEDED.match(listed):
        return None
    ask = ("報告沒有 KEPT：這張單改了使用者已經看得到的東西{}。把原本有的逐項對過（保留、改、拿掉＋誰說的），新舊並排，每一種彈出視窗都打開看，"
           "確認使用者真的看得到；全新的、整個換掉的或只改文字，寫 KEPT: N/A 原因（只提醒，templates/work_order/goals.md）")
    name = pathlib.Path(order_path).name
    if listed is not None:
        return f"~ WARN KEPT_MISSING {name}: " + ask.format("（工單列了「原本有的」）")
    rows = ac_table(order) or {}
    visual = any(AC_TYPE_WORDS.get((v := ac_field_value(row, "test type") or "").casefold(), v) == "視覺" for row in rows.values())
    changed, wrong = [], None
    for at in dict.fromkeys((candidate, None)):  # what was handed in; the files as they stand when that shows nothing
        try:
            changed = seen_changes(repo, order, order_path, at, visual)
            wrong = None
        except (OSError, RuntimeError, ValueError) as error:
            wrong = wrong or error
        if changed:
            break
    if wrong is not None and not changed:
        return f"~ NOT_CHECKED KEPT {name}: 查不出這張單改了哪些原本就有的檔（{str(wrong)[:120]}），所以不知道要不要寫 KEPT" if visual else None
    if not changed:
        return None
    return f"~ WARN KEPT_MISSING {name}: " + ask.format("：" + "、".join(changed[:3]) + (f" 等 {len(changed)} 個檔" if len(changed) > 3 else ""))


def seen_changes(repo, order, order_path, candidate, visual):
    """The files of the order's SCOPE that were there at its BASE_REF, that the user sees, and that changed in a way that can take something away."""
    tool = sibling_tool("scope_check")
    root, since, commit, paths = tool.order_files(repo, order, order_path, candidate)
    scope = [tool.glob_regex(g) for g in tool.parse_list(order, "SCOPE") or [] if g != "NONE"]
    there, out = set(tool.git(root, "ls-tree", "-r", "--name-only", "-z", since).split("\0")), []
    for path in sorted(p for p in paths if p in there and (visual or p.lower().endswith(PAGES + STYLES + PICTURES))
                       and (not scope or any(rx.fullmatch(p) for rx in scope))):
        code, before = base_git_bytes(root, since, path)
        now = pathlib.Path(root) / path
        gone, after = base_git_bytes(root, commit, path) if commit else (0, now.read_bytes()) if now.is_file() else (1, b"")
        if code == 0 and looks_changed(path, before, None if gone else after):
            out.append(path)
    return out


def base_git_bytes(root, commit, path):
    """(exit code, the bytes of one file in a commit)."""
    import subprocess
    done = subprocess.run(["git", "-C", str(root), "show", f"{commit}:{path}"], capture_output=True, stdin=subprocess.DEVNULL, timeout=60)
    return done.returncode, done.stdout


def trap_notes(order, repo, candidate):
    """6.0.0 (KI-405): the project's list of known traps against the files this order changed, at every hand-in: nobody has to remember to run it."""
    base = pathlib.Path(order).resolve().parent.parent
    lists = [p for p in (base / "KNOWN_TRAPS.md", base.parent / "KNOWN_TRAPS.md", pathlib.Path(repo) / "KNOWN_TRAPS.md") if p.is_file()]
    if not lists:
        return []
    tool = sibling_tool("trap_export")
    try:
        files = tool.of_order(order, repo, candidate)
        hits = tool.scan(tool.load(lists[0])[0], files)
    except (OSError, UnicodeDecodeError, ValueError, RuntimeError) as error:
        return [f"NOT_CHECKED {lists[0].name}：陷阱清單沒掃成（{type(error).__name__}：{error}），不算通過"]
    return [f"WARN TRAP {ident} {f.as_posix()}" + (f":{n}" if n else "") + f"：踩過的陷阱又出現（{lists[0].name}）" for ident, f, n in hits[:20]] \
        or [f"{lists[0].name}：掃了 {len(files)} 個改過的檔，沒有踩過的陷阱"]


def no_result_problems(folder, config, notes):
    """6.0.0 (KI-342): a request, a result or a put-off item with no end does not go to the user as finished. In a project whose orders are
    older than DW 6 it is a note; the lines that name each one are printed by the request ledger itself."""
    base = director_base(folder)
    try:
        ledger = sibling_tool("request_ledger")
        if ledger.home_of(base) is None or "request_ledger" in sibling_tool("tool_use").decided(config or base / "director_work.json"):
            return []
        stops = ledger.look(base, config)["stops"]
    except Exception as error:  # noqa: BLE001 - what was not looked at is said, never a pass
        stops = [f"NOT_CHECKED {type(error).__name__}"]
    if not stops:
        return []
    line = f"NO_RESULT {'、'.join(stops)}：還有沒結果的要求、成果或之後再做的事，不能當成做完交給使用者；逐項看下面的行（tools/request_ledger.py check）"
    if unread_blocks(base):
        return [line]
    notes.append(line + "（舊專案，只提醒）")
    return []


def unread_blocks(base):
    return (project_rules(base) or (0,)) >= PAPERS_FROM


def handover_check(folder, notes):
    """6.0.0 (KI-399, KI-400): the newest message to the user (<!-- dw: po-message -->) has the three parts, every decision taken for him
    with the words that undo it, and no date without a source. In a project whose orders are older than DW 6 it is a note."""
    base, ledger = director_base(folder), sibling_tool("request_ledger")
    found = ledger.messages_to_po(base)
    if found:
        since = datetime.date.fromtimestamp(found[-2].stat().st_mtime) if len(found) > 1 else None
        lacks = [f"{found[-1].name}: {p}" for p in ledger.handover_problems(ledger.read(found[-1]), base, since)]
    else:
        lacks = ["PO_HANDOVER 找不到給使用者的交件訊息（第一行 <!-- dw: po-message -->）：`request_ledger.py handover` 印草稿，存進 DIRECTOR/ 再改"]
    if unread_blocks(base):
        return lacks
    notes += [f"{p}（舊專案，只提醒）" for p in lacks]
    return []


def anti_repeat_problems(folder, notes):
    """6.0.0 (KI-420): the anti-repeat index is there and can be read; how many entries it has is said."""
    base, problems = director_base(folder), []
    path = paper(base, "anti_repeat_file", problems, notes)
    if path is None:
        return problems
    try:
        count, unread = sibling_tool("plan_check").index_count(path.read_text(encoding="utf-8-sig"))
    except (OSError, UnicodeDecodeError, ImportError) as error:
        return [f"NOT_CHECKED {path.name}：讀不出來（{type(error).__name__}），沒有查，不算通過"]
    if unread and not count:
        (problems if unread_blocks(base) else notes).append(
            f"NOT_CHECKED {path.name}：表格有 {unread} 列，沒有一列以 AR-<數字> 開頭，一條都沒讀到，不算通過。照 templates/ANTI_REPEAT_INDEX.md 的欄位寫")
    else:
        notes.append(f"{path.name}：共 {count} 條舊結論")
    return problems


def known_issues_problems(folder, repo, notes):
    """5.0.0 (KI-001): with DIRECTOR/KNOWN_ISSUES.md present, --final runs known_issues_check.py on it (the commits in
    --repo, the owner order's files from DIRECTOR/PLAN.md when present) and its FAIL lines FAIL the final check:
    no owner, done without evidence, a won't-do without a decision, an evidence commit off target. Its WARN lines
    are notes."""
    base = director_base(folder)
    absent = []
    path = paper(base, "known_issues_file", absent, notes)
    if path is None:
        return absent
    plan = base / "PLAN.md"
    try:
        tool = sibling_tool("known_issues_check")
        problems, warnings, _, _ = tool.check_ledger(path, {"base": repo} if repo else {}, [base.parent],
                                                      plan if plan.is_file() else None)
    except (OSError, UnicodeDecodeError, ValueError, ImportError, json.JSONDecodeError) as error:
        return [f"KNOWN_ISSUES: {path.name} cannot be checked ({error if type(error) is ValueError else type(error).__name__}); "
                "run known_issues_check.py"]
    notes.extend(warnings)
    return [f"KNOWN_ISSUES {p}" for p in problems]


def plan_problems(folder, notes):
    """5.0.0 (KI-002): with DIRECTOR/PLAN.md present, --final runs plan_check.py on it (the ledger and
    DIRECTOR/ANTI_REPEAT_INDEX.md when present; research files relative to the project): an item without an AR
    stance, a supersede without a reason, an open known issue dropped, research coverage missing or naming files
    that are not there FAIL the final check. A plan with no item table is a note in a project of before DW 6 (an older plan)."""
    base, absent = director_base(folder), []
    path = paper(base, "plan_file", absent, notes)
    if path is None:
        return absent
    ledger, index = (paper(base, rule, [], []) or base / PAPERS[rule][0] for rule in ("known_issues_file", "anti_repeat_file"))
    try:
        tool = sibling_tool("plan_check")
        problems, warnings, _ = tool.check_plan(path, ledger if ledger.is_file() else None,
                                                index if index.is_file() else None, roots=[base.parent])
    except ValueError as error:
        said = f"NOT_CHECKED PLAN {path.name} not checked: {error}"
        if unread_blocks(base):
            return [said]
        notes.append(said)
        return []
    except (OSError, UnicodeDecodeError, ImportError) as error:
        return [f"PLAN: {path.name} cannot be checked ({type(error).__name__}); run plan_check.py"]
    notes.extend(warnings)
    return [f"PLAN {p}" for p in problems]


def main():
    sys.stdout.reconfigure(encoding="utf-8")  # before parse_args: --help prints during parsing
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    for kind in CHECKS:
        ap.add_argument(f"--{kind}", nargs="+", default=[], metavar="FILE")
    ap.add_argument("--match", nargs=2, action="append", default=[], metavar=("REPORT", "ORDER"))
    ap.add_argument("--papers", metavar="DIRECTOR", help="6.0.0 (KI-420): read the registered known-issue list, anti-repeat index and plan now, and say how "
                    "many entries each gives; exit 1 when one gives nothing")
    ap.add_argument("--evidence-dir", metavar="DIR", help="with --match: AUTO PASS rows need a passing evidence record here")
    ap.add_argument("--dispatch-log", metavar="LOG", help="with --match: the order's hash must equal its DISPATCH line here")
    ap.add_argument("--candidate", metavar="SHA", help="with --match: the commit under review, 40 hex digits (git rev-parse <branch>)")
    ap.add_argument("--hash", nargs="+", default=[], metavar="FILE", help="print the hash ORDER_SHA256 compares and the DISPATCH line")
    ap.add_argument("--preflight", nargs=2, action="append", default=[], metavar=("REPORT", "ORDER"),
                    help="list what an older review lacks for a Strict review now (LACKS lines)")
    ap.add_argument("--repo", metavar="DIR", help="with --preflight: a trusted checkout to resolve a short HEAD in; "
                    "2.2.2 with --order: the project checkout the BASE_REF is fetched and compared in (default: the "
                    "order's folder)")
    ap.add_argument("--brief", metavar="BRIEF", help="the brief's fingerprints; with --order / --match / --preflight: "
                    "BRIEF_STALE notes (shadow)")
    ap.add_argument("--snapshot", metavar="DIR", help="with --brief or --hash: keep a snapshot in DIR (atomic write)")
    ap.add_argument("--order-history", metavar="DIR", help="with --match: old orders, found by hash, for carried-over evidence")
    ap.add_argument("--artifact-root", metavar="DIR", help="with --po-acceptance: the folder the entry and manifest paths "
                    "are read from (default: the record file's folder)")
    ap.add_argument("--after-verdict", nargs="+", default=[], metavar="VERDICT", help="2.2.4, 2.2.5: with --repo, FAIL "
                    "for commits after the last verdict's candidate that change files that are not documents, and for "
                    "a candidate no longer in HEAD's history (--warn: WARN, exit 0)")
    ap.add_argument("--orders", metavar="DIR", help="2.2.4: with --after-verdict, the folder the verdict's ORDER file is in")
    ap.add_argument("--sequence", nargs="+", default=[], metavar="ORDER", help="2.2.5: with --dispatch-log and --repo, "
                    "approval before the first commit, a spec review per order, reviews from another session")
    ap.add_argument("--final", metavar="DIR", help="2.2.5: final acceptance of a DIRECTOR folder: evidence/E2E/ and the "
                    "DD 驗收案例 column")
    ap.add_argument("--skip-old-e2e", action="store_true", help="3.0.0 B12: with --final, leave out E2E records whose "
                    "CANDIDATE: is another commit than DELIVERY.json's (default: they count and block)")
    ap.add_argument("--feasibility", nargs="+", default=[], metavar="RECORD", help="2.3.0: the feasibility record a fix "
                    "set or a frozen gate needs (FEASIBLE_COUNT, SCRIPT, RESULT; each threshold with a real-world source "
                    "or marked reference)")
    ap.add_argument("--strict", action="store_true", help="2.2.2: with --resume, RESUME_SIZE fails instead of a shadow note; "
                    "with --after-verdict, the default since 2.2.5 (kept for old commands); 4.0.0 with --order, "
                    "NO_PRIOR_ART / PRIOR_ART_TOO_THIN fail also for an order without DW_RULES = 4.0.0 (5.0.0: also after the "
                    "DW4_GRACE_END line of DIRECTOR_LOG.md, without --strict); 5.0.0 with "
                    "--report / --verdict, SELF_ACCEPTANCE and DOWNSTREAM_SYNC fail instead of WARN")
    ap.add_argument("--config", metavar="director_work.json", help="2.2.2: with --resume, read resume.max_bytes / "
                    "resume.max_line_bytes (default: director_work.json beside the RESUME_STATE, else 20480 / 4096); "
                    "with --order, read base_ref.check / fetch / strict; with --verdict (2.3.0), read verdict_self_check "
                    "(warn | fail; default: director_work.json in the verdict's folder or the one above, else warn); "
                    "4.0.0 B8b with --final, read runtime.roles.director_names / director_sessions (L-400-04), "
                    "delivery.ci_receipt (C5) and trunk (G-19)")
    ap.add_argument("--strict-base", action="store_true", help="2.2.2: with --order, a BASE_REF commit that is missing "
                    "or behind its remote branch, or a fetch that fails, fails (default: a WARN note)")
    ap.add_argument("--report-skeleton", metavar="ORDER", help="3.0.0 B8: print a TASK REPORT skeleton for ORDER "
                    "(order fields, hash, WORKTREE line and one ACCEPTANCE row per AC filled in) and the commands that "
                    "finish the job; with --repo (the worker's checkout) and --evidence-dir")
    ap.add_argument("--out", metavar="FILE", help="with --report-skeleton: write the skeleton to FILE (refused when FILE "
                    "exists) and print only the commands")
    ap.add_argument("--warn", action="store_true", help="report problems as WARN and exit 0")
    ap.add_argument("--since", metavar="YYYY-MM-DD", help="skip files dated before this day")
    a = ap.parse_args()
    sys.stdout.reconfigure(encoding="utf-8")
    if a.papers:  # 6.0.0 (KI-420)
        bad, read = papers_read(pathlib.Path(a.papers))
        gone = papers_missing(a.papers)  # 6.2.0 (KI-653): one that is not there was not looked at, so this is no OK; the exit code is as before
        print("\n".join([f"✗ {x}" for x in bad] + [f"~ {x}" for x in read] + [f"~ NOT_CHECKED {name}：該有的{what}不在" for name, what in gone]
                        + [f"PAPERS: {'FAIL' if bad else 'NOT_CHECKED' if gone else 'OK' if read else 'NOT_CHECKED none of them is there'} read={len(read)} unread={len(bad)}{f' missing={len(gone)}' if gone else ''}"]))
        return 1 if bad else 0 if read else 3
    if a.skip_old_e2e and not a.final:  # 3.0.0 B12
        ap.error("--skip-old-e2e works with --final")
    jobs = [(kind, path) for kind in CHECKS for path in getattr(a, kind.replace("-", "_"))] + [("match", pair) for pair in a.match]
    if a.snapshot and not (a.brief or a.hash):
        ap.error("--snapshot works with --brief or --hash")
    if a.brief and not pathlib.Path(a.brief).is_file():
        ap.error(f"--brief: file not found: {a.brief}")
    if a.brief and a.snapshot:
        brief_text = pathlib.Path(a.brief).read_text(encoding="utf-8-sig")
        if not brief_is_locked(brief_text) or brief_revision(brief_text) is None:
            ap.error("--brief with --snapshot: the brief must say 狀態：LOCKED and 版次：<number>; a draft is not snapshotted")
        unmet = load_spec_gate().still_open(brief_text, a.snapshot)[0]  # 3.0.0 (R6): only a complete, confirmed spec is locked
        if unmet:
            ap.error("--brief with --snapshot: the spec gate does not pass: " + "; ".join(code for code, _ in unmet)
                     + " (tools/spec_gate.py check)")
        stale = load_spec_gate().reapprove_problem(pathlib.Path(a.brief).read_bytes(), a.snapshot)  # review P1-1
        if stale:
            ap.error("--brief with --snapshot: " + stale)
        blocked = load_spec_gate().approve_blocked(a.snapshot, brief_revision(brief_text),  # 5.0.0 KI-219
                                                   order_hash(pathlib.Path(a.brief).read_bytes()))
        if blocked:
            ap.error("--brief with --snapshot: " + blocked)
    if a.order_history and not a.match:
        ap.error("--order-history works with --match")
    if a.order_history and not pathlib.Path(a.order_history).is_dir():
        ap.error(f"--order-history: folder not found: {a.order_history}")
    if a.out and not a.report_skeleton:
        ap.error("--out works with --report-skeleton")
    if a.report_skeleton:  # 3.0.0 B8
        if jobs or a.hash or a.brief or a.preflight or a.after_verdict or a.sequence or a.final or a.feasibility:
            ap.error("--report-skeleton runs alone (with --repo, --evidence-dir and --out)")
        if not pathlib.Path(a.report_skeleton).is_file():
            ap.error(f"--report-skeleton: file not found: {a.report_skeleton}")
        if a.evidence_dir and not pathlib.Path(a.evidence_dir).is_dir():
            ap.error(f"--evidence-dir: folder not found: {a.evidence_dir}")
        skeleton, commands = report_skeleton(a.report_skeleton, a.repo, a.evidence_dir)
        if a.out:
            target = pathlib.Path(a.out)
            if target.exists():
                print(f"FAIL report-skeleton {target}\n  - the file exists; not overwritten")
                return 1
            try:
                load_common().write_text_atomic(target, skeleton, newline=None, exclusive=True)
            except FileExistsError:
                print(f"FAIL report-skeleton {target}\n  - the file exists; not overwritten")
                return 1
            print(f"SKELETON {target} (fill every <...>, then run the last command)")
        else:
            print(skeleton)
            print("=== COMMANDS (not part of the report) ===")
        print("\n".join(commands))
        return 0
    missing = [path for path in a.hash if not pathlib.Path(path).is_file()]
    for path in a.hash:
        if path in missing:
            print(f"FAIL hash {path}\n  - file not found")
            continue
        data = pathlib.Path(path).read_bytes()
        text, digest = data.decode("utf-8-sig", errors="replace"), order_hash(data)
        ids, identity = order_identity(text, path)
        print(f"{digest}  {path}")
        if is_order(text, path) and spec_gate_failed(path, a.brief):  # 3.0.0 (R6): no DISPATCH line before the spec passes
            missing.append(path)
        else:
            print(f"  DISPATCH {order_key(ids) or pathlib.Path(path).stem} rev={order_revision(text)} sha={digest} | ACK_BY={ack_by(path)}")
        if identity:
            print(f"  - {identity}")
        if is_order(text, path):  # 6.0.0 (KI-477)
            print("".join(f"{line}\n" for line in asks_less(text, path, data, a.snapshot)), end="")
        if a.snapshot:
            name = f"{order_key(ids) or pathlib.Path(path).stem}-rev{order_revision(text)}-{digest}.md"
            target, written = write_snapshot(data, a.snapshot, name)
            print(f"  SNAPSHOT {target} ({'written' if written else 'already there, kept'})")
    if a.brief and a.snapshot:  # 5.0.0 C3W (L2, KI-232): the approval check, the snapshot and HASHES/ are one step
        spec = load_spec_gate()
        try:
            with spec.history_lock(a.snapshot):
                blocked = spec.approve_blocked(a.snapshot, brief_revision(brief_text),
                                               order_hash(pathlib.Path(a.brief).read_bytes()))
                if blocked:
                    ap.error("--brief with --snapshot: " + blocked)
                brief_failed = print_brief(a.brief, a.snapshot, spec)
        except TimeoutError as error:
            print(f"FAIL brief {a.brief}\n  - HISTORY_BUSY: 另一個核准正在寫 {a.snapshot}（{error}）；等它寫完再跑一次")
            brief_failed = True
    else:
        brief_failed = print_brief(a.brief) if a.brief and not (jobs or a.preflight) else False
    late_failed = 0
    if a.after_verdict or a.orders:
        if not a.after_verdict:
            ap.error("--orders works with --after-verdict")
        if not a.repo or not pathlib.Path(a.repo).is_dir():
            ap.error("--after-verdict needs --repo DIR, the checkout the commits are in")
        if a.orders and not pathlib.Path(a.orders).is_dir():
            ap.error(f"--orders: folder not found: {a.orders}")
        lines, late, late_missing = after_verdict(a.after_verdict, a.repo, a.orders, not a.warn)
        print("\n".join(lines))
        late_failed = len(late_missing) + (0 if a.warn else late)
    if a.sequence:  # 2.2.5 (B3)
        if not a.dispatch_log or not pathlib.Path(a.dispatch_log).is_file():
            ap.error("--sequence needs --dispatch-log DIRECTOR_LOG.md (an existing file)")
        if not a.repo or not pathlib.Path(a.repo).is_dir():
            ap.error("--sequence needs --repo DIR, the checkout the worker commits are in")
        sequence_log = pathlib.Path(a.dispatch_log).read_text(encoding="utf-8-sig")
        for path in a.sequence:
            notes, text = [], read_or_none(pathlib.Path(path)) if pathlib.Path(path).is_file() else None
            mode, unclear = RUNTIME.order_level(text or "", path)
            notes += [unclear] if unclear else []
            if text is None:
                problems = ["file not found (or not UTF-8 text)"]
            elif mode not in ("Standard", "Strict"):
                print(f"SKIP sequence {path} (GOVERNANCE {mode or 'not readable'}: only Standard / Strict)" + (f"\n  ~ {unclear}" if unclear else ""))
                continue
            else:
                problems = sequence_problems(text, path, sequence_log, a.dispatch_log, a.repo, notes)
            late_failed += bool(problems) and not a.warn
            print(f"{('WARN' if a.warn else 'FAIL') if problems else 'OK  '} sequence {path}"
                  + (f" (GOVERNANCE {mode})" if mode else ""))
            for line in [f"  - {p}" for p in problems] + [f"  ~ {n}" for n in notes]:
                print(line)
    if a.final:  # 2.2.5 (B5)
        if not pathlib.Path(a.final).is_dir():
            ap.error(f"--final: folder not found: {a.final}")
        notes = []
        skip = old_e2e_records(a.final) if a.skip_old_e2e else set()  # 3.0.0 B12
        problems = final_problems(a.final, notes, skip) \
            + delivery_problems(a.final, a.repo, notes, a.skip_old_e2e, a.config)  # 3.0.0 (C2, C4); B8b C5
        problems += domain_review_problems(a.final, notes)  # 4.0.0 (R-01, DW2)
        problems += coordinator_review_problems(a.final, notes, a.config)  # 4.0.0 B8b (L-400-04)
        problems += known_issues_problems(a.final, a.repo, notes)  # 5.0.0 (KI-001)
        problems += plan_problems(a.final, notes)  # 5.0.0 (KI-002)
        problems += anti_repeat_problems(a.final, notes)  # 6.0.0 (KI-420)
        frozen_notes(a.final, notes)  # 4.0.0 (R-03, DW5): notes only
        unlisted_notes_400(a.final, a.repo, a.config, notes)  # 4.0.0 G-19: half-done work is a TODO too
        problems += no_result_problems(a.final, a.config, notes)  # 6.0.0 (KI-342)
        problems += handover_check(a.final, notes)  # 6.0.0 (KI-399)
        said = project_notes("request_ledger", "note", director_base(a.final), "final", a.config, False)  # 6.0.0 (KI-347)
        said += project_notes("consent", "used", director_base(a.final))  # 6.0.0 (KI-372): whose words let what through
        notes += [line[2:] if line.startswith("~ ") else line for line in said]
        principle_notes_400(director_base(a.final) / "PO_PENDING.md", "po_page", notes,
                            director_base(a.final) / "DECISION_REGISTER.md")  # 4.0.0 G-21
        late_failed += bool(problems)  # 3.0.0 (D2): a hard line, --warn does not soften it
        print(f"{'FAIL' if problems else 'OK  '} final {a.final}")
        if problems and a.warn:
            notes.append("--warn does not soften --final (3.0.0 hard line: no finished end-to-end run, no final PASS)")
        for line in [f"  - {p}" for p in problems] + [f"  {'?' if n.startswith(NOT_LOOKED_AT) else '~'} {n}" for n in notes]:
            print(line)
    for path in a.feasibility:  # 2.3.0 (N2)
        notes = []
        problems = feasibility_problems(path, notes)
        late_failed += bool(problems) and not a.warn
        print(f"{('WARN' if a.warn else 'FAIL') if problems else 'OK  '} feasibility {path}")
        for line in [f"  - {p}" for p in problems] + [f"  ~ {n}" for n in notes]:
            print(line)
    if not jobs and (a.hash or a.brief or a.after_verdict or a.sequence or a.final or a.feasibility) and not a.preflight:
        return 1 if missing or brief_failed or late_failed else 0
    if not jobs and not a.preflight:
        ap.error("give at least one of --resume / --order / --report / --verdict / --test-request / --po-acceptance / "
                 "--match / --preflight / --hash / --brief / --after-verdict / --sequence / --final / --feasibility")
    if a.repo and not (a.preflight or a.order or a.match or a.after_verdict or a.sequence):
        ap.error("--repo works with --preflight, --order, --match, --after-verdict or --sequence")
    if a.strict and not (a.resume or a.after_verdict or a.order or a.report or a.verdict):
        ap.error("--strict works with --resume, --order, --report, --verdict or --after-verdict")
    if a.config and not (a.resume or a.order or a.match or a.verdict or a.final):
        ap.error("--config works with --resume, --order, --match, --verdict or --final")
    if a.strict_base and not a.order:
        ap.error("--strict-base works with --order")
    if a.repo and not pathlib.Path(a.repo).is_dir():
        ap.error(f"--repo: folder not found: {a.repo}")
    if a.config and not pathlib.Path(a.config).is_file():
        ap.error(f"--config: file not found: {a.config}")
    if a.since and not DATE.fullmatch(a.since):
        ap.error("--since takes a date: YYYY-MM-DD")
    if a.evidence_dir and not (a.match or a.preflight):
        ap.error("--evidence-dir works with --match or --preflight")
    if a.evidence_dir and not pathlib.Path(a.evidence_dir).is_dir():
        ap.error(f"--evidence-dir: folder not found: {a.evidence_dir}")
    if a.dispatch_log and not (a.match or a.preflight or a.brief or a.sequence):
        ap.error("--dispatch-log works with --match, --preflight, --brief or --sequence")
    if a.dispatch_log and not pathlib.Path(a.dispatch_log).is_file():
        ap.error(f"--dispatch-log: file not found: {a.dispatch_log}")
    if a.candidate and not (a.match or a.verdict or a.po_acceptance):
        ap.error("--candidate works with --match, --verdict or --po-acceptance")
    if a.candidate and not re.fullmatch(r"[0-9a-fA-F]{40}", a.candidate):
        ap.error(f"--candidate takes the full commit, 40 hex digits (git rev-parse <branch>), got: {a.candidate}")
    candidate = a.candidate.lower() if a.candidate else None
    log_text = pathlib.Path(a.dispatch_log).read_text(encoding="utf-8-sig") if a.dispatch_log else None
    dispatch = dispatch_records(log_text) if log_text is not None else None
    equivalent = equivalent_records(log_text) if log_text is not None else []
    matched = [(pathlib.Path(o).read_text(encoding="utf-8-sig"), pathlib.Path(o)) for _, o in a.match if pathlib.Path(o).is_file()]
    pairs = {str(pathlib.Path(o)): pathlib.Path(r) for r, o in a.match}
    brief = None
    if a.brief and (jobs or a.preflight):
        brief_lines = []
        brief = load_brief(a.brief, log_text, a.dispatch_log, brief_lines)
        print(f"BRIEF {brief['label']}: 版次 {brief['revision'] if brief['revision'] is not None else '?'}, "
              f"{len(brief['rows'])} row(s); notes only, never fails")
        for line in ([brief["problem"]] if brief["problem"] else []) + brief_lines:
            print(f"  ~ {line}")

    failed = skipped = undated = 0
    fetched = {}  # 2.2.2: one git fetch per repository and remote for the BASE_REF check
    for report_path, order_path in a.preflight:
        files = [pathlib.Path(report_path), pathlib.Path(order_path)]
        if not all(f.is_file() for f in files):
            failed += 1
            print(f"FAIL preflight {report_path} against {order_path}\n  - file not found")
            continue
        order = files[1].read_bytes()
        mode = RUNTIME.order_level(order.decode("utf-8-sig"), order_path)[0]
        lacks, unchecked = preflight(files[0].read_text(encoding="utf-8-sig"), order, files[1], a.evidence_dir, dispatch,
                                     a.dispatch_log, a.repo)
        failed += bool(lacks)
        print(f"PREFLIGHT {report_path} against {order_path} (GOVERNANCE {mode or 'not readable'}): "
              + (f"{len(lacks)} item(s) to migrate" if lacks else "nothing lacking") + "; only read")
        for line in [f"  LACKS {item}" for item in lacks] + [f"  NOT_CHECKED {item}" for item in unchecked]:
            print(line)
        said = []
        lang_notes(files[0].read_text(encoding="utf-8-sig"), files[0], None, said)  # 4.0.0 (P-LANG): only a reminder
        for line in said:
            print(f"  ~ {line}")
        if brief:
            extra = []
            brief_notes(order.decode("utf-8-sig"), files[1], brief, extra)
            for line in extra:
                print(f"  ~ {line}")
    for kind, path in jobs:
        files = [pathlib.Path(p) for p in (path if kind == "match" else [path])]
        text = files[0].read_text(encoding="utf-8-sig") if all(f.is_file() for f in files) else None
        name = " against ".join(path) if kind == "match" else path
        day = dated(kind, text) if text is not None and a.since else None
        if day and day < a.since:
            skipped += 1
            print(f"SKIP {kind} {name} (dated {day}, before --since)")
            continue
        if a.since and text is not None and not day:
            undated += 1
            print(f"SKIP {kind} {name} (UNDATED: no date for --since to compare; run without --since to check it)")
            continue
        notes = []
        if text is None:
            problems = ["file not found"]
        elif kind == "match":
            problems = check_match(text, files[1].read_bytes(), notes, a.evidence_dir, dispatch, files[1], a.dispatch_log,
                                   candidate, equivalent, brief, a.order_history)
        elif kind == "po-acceptance":
            problems = check_po_acceptance(text, notes, candidate, pathlib.Path(a.artifact_root) if a.artifact_root
                                           else files[0].resolve().parent)
        else:
            problems = (check_verdict(text, notes, self_check_level(files[0], a.config, notes)) if kind == "verdict"
                        else check_report(text, notes, files[0].resolve().parent) if kind == "report"
                        else check_order(text, notes, order_roots(files[0], text, a.repo), was_sent(files[0], text, files[0].read_bytes())) if kind == "order"
                        else sibling_tool("request_ledger").handover_problems(text, files[0].resolve().parent) if kind == "po-message"
                        else CHECKS[kind](text, notes))
            if kind == "verdict" and (a.match or candidate):
                problems += verdict_binding(text, matched, candidate, notes, pairs)
            if kind in ("report", "verdict"):  # 5.0.0 (KI-172..174)
                problems += review_flow_problems(kind, text, files[0].resolve().parent, notes, a.strict)
            if kind == "report":  # KI-404
                problems, said = RUNTIME.director_read("report_words", files[0].resolve().parent, problems,
                                                       r"^RESULT PASS (?:with NOT_RUN in TESTS|on paged content)", text)
                notes += said
            if kind == "resume":  # 2.2.2: size, shadow unless --strict
                size = resume_size(files[0].read_bytes(), *resume_limits_for(files[0], a.config, notes))
                if size and a.strict:
                    problems.append(size)
                elif size:
                    notes.append(f"shadow: {size}")
                problems += future_time_problems(text)  # 5.0.0 C3W (KI-179 + WO-60 P-20)
            if kind == "order":  # 2.2.2: BASE_REF freshness, WARN unless --strict-base
                base = base_config(files[0], a.config, notes)
                base["strict"] = base["strict"] or a.strict_base
                problems += base_ref_problems(text, pathlib.Path(a.repo) if a.repo else files[0].resolve().parent, base,
                                              notes, fetched)
                problems += prior_art_problems(text, files[0], a.strict, notes)  # 4.0.0 (P-RESEARCH)
                problems, said = PRIOR_ART.read_by_director(problems, files[0], text)  # KI-404
                notes += said
                problems += ac_fields_problems(text, a.strict, notes, files[0])  # 4.0.0 (R-02)
                principle_notes_400(files[0], "order", notes)  # 4.0.0 G-21: checked against the PO's principles
                notes += project_notes("have_it", "order_notes", files[0], text)  # 6.0.0 (KI-340, KI-341)
        if text is not None and kind in ("order", "match"):  # 3.0.0 (D1): the safety gates (safety_gate.py)
            problems += safety_problems(kind, text if kind == "order" else files[1].read_text(encoding="utf-8-sig"),
                                        files[-1], pathlib.Path(a.repo or "."), a.config, log_text, a.dispatch_log,
                                        candidate, notes)
            late, sent = [p for p in problems if p.startswith(safety_module().NO_ROUNDS)], files[0 if kind == "order" else 1]
            if late and was_sent(sent, sent.read_text(encoding="utf-8-sig"), sent.read_bytes()):  # 6.1.0 (KI-515): it went out before the line was asked for
                problems, notes = [p for p in problems if p not in late], notes + late
        if text is not None and kind == "match" and (a.candidate or a.repo):
            notes += trap_notes(files[1], a.repo or ".", a.candidate)
        if text is not None and kind == "match":  # 3.0.0 B4: PROTECTED_CHANGED against git
            problems += protected_report_problems(text, files[1].read_text(encoding="utf-8-sig"), files[-1],
                                                  pathlib.Path(a.repo or "."), a.config, candidate, notes)
        if brief and text is not None and kind in ("order", "match"):
            brief_notes(text if kind == "order" else files[1].read_text(encoding="utf-8-sig"), files[-1], brief, notes)
        if text is not None and kind in LANG_KINDS:  # 4.0.0 (P-LANG): a note, never a failure
            lang_notes(text, files[0], a.config, notes)
        failed += bool(problems)
        unread = any(n.startswith("NOT_CHECKED GOVERNANCE") for n in notes)
        print(f"{('WARN' if a.warn else 'FAIL') if problems else 'NOT_CHECKED' if unread else 'OK  '} {kind} {name}")
        for line in [f"  - {p}" for p in problems] + [f"  {'?' if n.startswith(NOT_LOOKED_AT) else '~'} {n}" for n in notes]:
            print(line)
        if text is not None and kind == "match":  # KI-459: a line of its own, so that dw.py done shows it also when all is well
            line = kept_warning(text, files[1].read_text(encoding="utf-8-sig"), files[1], a.repo or ".", candidate or report_head(text))
            print(line) if line else None
    if a.warn or a.since:
        print(f"checked {len(jobs) - skipped - undated}, {'warned' if a.warn else 'failed'} {failed}, skipped {skipped}"
              + (f", UNDATED {undated} (not checked)" if undated else ""))
    return 1 if (failed and not a.warn) or late_failed else 0


# 6.0.0 (KI-411): what was not looked at has its own mark `?`: `~` is something seen that needs a look
NOT_LOOKED_AT = ("NOT_CHECKED GOVERNANCE", "NOT_CHECKED EVIDENCE", "NOT_CHECKED DW_RULES", "NOT_CHECKED PLAN",
                 "NOT_CHECKED KNOWN_ISSUES", "NOT_CHECKED ANTI_REPEAT")


DECISION_ID = re.compile(r"\**((?:PO|DD|OD|TODO|RULE|CARRY)-\d+)\**$")
# 4.0.0 G-17: a restrictive rule of taste or phase (not a safety floor) says when it is looked at again
RESTRICTION_KIND = re.compile(r"^[\s>*-]*KIND\s*[:=]\s*`?TASTE_OR_PHASE\b", re.I)
RESTRICTION_REVIEW = re.compile(r"^[\s>*-]*REVIEW_AT\s*[:=]\s*(.*)$", re.I)
RESEARCH_EXCLUDED = re.compile(r"^#+\s.*被規則排除的選項", re.M)


def unset_value(value):
    """A cell or field value left empty: blank, a dash, or only a <placeholder> (4.0.0 G-17)."""
    value = re.sub(r"<[^>]*>", "", str(value)).strip("` ")
    return blank(value) or value in ("-", "—")


OD_STALE_DAYS = 3


def decision_notes_400(text, name, notes, today=None):
    """4.0.0 R-14 / L-400-24 / L-400-10: WARN notes on a DECISION_REGISTER.md text (never a failure).
    DECISION_QUOTE  PO rows but no PO table with a PO 原話 column (the PO's exact words, kept apart from the director's
                    reading); a 原話 cell left empty in an ACTIVE row is named too
    SCOPE_EXTENDED  a row marked SCOPE_EXTENDED without an OD-<n> that asks the PO about it
    DECISION_ID_DUP one ID (PO- / DD- / OD- / TODO-) on two rows: one number source, no reuse
    OD_STALE        an open OD row (or an open / 延續 TODO row of section D) opened more than 3 days ago: an open item
                    has an owner and is handled (L-400-10)
    RESTRICTION_NO_REVIEW  (G-17) a restrictive rule of KIND TASTE_OR_PHASE with no REVIEW_AT: a table row (a KIND
                    and a REVIEW_AT column, section E of the template) or a `KIND: TASTE_OR_PHASE` block of lines
                    with no `REVIEW_AT:` value before the next blank line
    TODO_SUPERSEDED_DANGLING  (G-19) a section D row in state 被取代 whose last column names no TODO-<n>, or one not in the table
    TODO_CANCEL_NO_REASON     (G-19) a section D row in state 取消 whose last column (the reason) is empty
    TODO_TRIGGER_DEAD         (G-19) an open / 延續 row whose 待辦 text or last column waits on a TODO-<n> not in the
                              table, or one that is 被取代 / 取消 (or SUPERSEDED): it never comes back
    CARRY_PO_UNTOLD           (G-20) a section F row (CARRY-<n>) with a 不搬理由 but an empty PO 已知: never told the PO
    CARRY_DROPPED             (G-20, B9b) a section F row with both 搬到 TODO and 不搬理由 empty: listed, then neither
                              moved nor given up on purpose
    CARRY_DANGLING            (G-20, B9b) a section F row whose 搬到 TODO names no TODO-<n>, or one not in the table
    Rows marked SUPERSEDED or SUPERSEDED_BY <ID> are history, and a row with only its ID and state filled in is the
    template's empty row: only the duplicate check reads them."""
    import datetime
    today = today or datetime.date.today()
    header, po_rows, quoted_tables, empty_quote, scoped, seen, dups, stale = None, 0, 0, [], [], {}, [], []
    no_review, block = [], None  # block: the line number of an open `KIND: TASTE_OR_PHASE` block, while unreviewed
    moved, dropped = [], []  # G-19: (ID, TODO IDs in its last column) of 被取代 rows; 取消 rows with no reason
    waiting, todo_state, untold = [], {}, []  # G-19: open rows + TODO IDs they wait on, every TODO state; G-20
    carry_lost, carry_to = [], []  # G-20 (B9b): rows with neither column filled; (ID, 搬到 TODO cell) of moved rows
    for number, line in enumerate(text.splitlines() + [""], 1):
        if not line.lstrip().startswith("|"):
            header = None if not line.strip() else header
            review = RESTRICTION_REVIEW.match(line)
            if not line.strip():
                if block:
                    no_review.append(f"line {block}")
                block = None
            elif RESTRICTION_KIND.match(line):
                block = number
            elif review and block and not unset_value(review.group(1)):
                block = None
            continue
        cells = split_cells(line)
        if cells and cells[0] == "ID":
            header = cells
            if any("原話" in c for c in cells):
                quoted_tables += 1
            continue
        found = DECISION_ID.match(cells[0].strip()) if cells else None
        if not found:
            continue
        ident = found.group(1)
        if ident in seen:
            dups.append(ident)
        seen[ident] = True
        if ident.startswith("TODO-"):
            column = next((i for i, c in enumerate(header or []) if c.startswith("狀態")), len(cells) - 1)
            todo_state[ident] = ("被取代" if any("SUPERSEDED" in c for c in cells)
                                 else cells[column].strip("*` ") if column < len(cells) else "")
        if any("SUPERSEDED" in c for c in cells) or all(blank(c) for c in cells[1:-1]):
            continue  # history, or a template row with nothing filled in but the ID and the state
        cols = header or []
        if ident.startswith("PO-"):
            po_rows += 1
            quote = next((i for i, c in enumerate(cols) if "原話" in c), None)
            if quote is not None and (quote >= len(cells) or blank(cells[quote])):
                empty_quote.append(ident)
        if any("SCOPE_EXTENDED" in c for c in cells) and not any(re.search(r"\bOD-\d+", c) for c in cells):
            scoped.append(ident)
        kind = next((i for i, c in enumerate(cols) if c.strip("` ").upper() == "KIND"), None)
        if kind is not None and kind < len(cells) and "TASTE_OR_PHASE" in cells[kind].upper():
            review = next((i for i, c in enumerate(cols) if "REVIEW_AT" in c.upper()), None)
            if review is None or review >= len(cells) or unset_value(cells[review]):
                no_review.append(ident)
        if ident.startswith("CARRY-"):  # G-20: a feature that is not moved needs the PO told
            reason = next((i for i, c in enumerate(cols) if "不搬理由" in c), None)
            told = next((i for i, c in enumerate(cols) if c.replace(" ", "").startswith("PO已知")), None)
            if reason is not None and reason < len(cells) and not unset_value(cells[reason]) and (
                    told is None or told >= len(cells) or unset_value(cells[told])):
                untold.append(ident)
            target = next((i for i, c in enumerate(cols) if "搬到" in c), None)  # B9b (review P2-8)
            moved_to = cells[target] if target is not None and target < len(cells) else ""
            if target is not None and unset_value(moved_to) and (
                    reason is None or reason >= len(cells) or unset_value(cells[reason])):
                carry_lost.append(ident)
            elif target is not None and not unset_value(moved_to):
                carry_to.append((ident, moved_to))
        if ident.startswith(("OD-", "TODO-")):
            status = next((i for i, c in enumerate(cols) if c.startswith("狀態")), len(cells) - 1)
            opened = next((i for i, c in enumerate(cols) if "開立" in c), 1)
            state = cells[status].strip().lower() if status < len(cells) else ""
            day = re.search(r"\d{4}-\d{2}-\d{2}", cells[opened]) if opened < len(cells) else None
            if (state.startswith("open") or state.startswith("延續")) and day:
                try:
                    age = (today - datetime.date.fromisoformat(day.group(0))).days
                except ValueError:
                    age = 0
                if age > OD_STALE_DAYS:
                    stale.append(f"{ident} ({age} days)")
            last = cells[-1] if status < len(cells) - 1 else ""  # G-19: the 新編號或理由 column
            if ident.startswith("TODO-") and not all(blank(c) for i, c in enumerate(cells) if i not in (0, status)):
                state = state.strip("*` ")
                if state.startswith("被取代"):
                    moved.append((ident, re.findall(r"TODO-\d+", last)))
                elif state.startswith("取消") and unset_value(last):
                    dropped.append(ident)
                elif state.startswith(("open", "延續")):
                    task = next((i for i, c in enumerate(cols) if c.startswith("待辦")), 2)
                    refs = {r for i in {task, len(cells) - 1} if 0 < i < len(cells)
                            for r in re.findall(r"TODO-\d+", cells[i])} - {ident}
                    waiting.append((ident, sorted(refs)))
    if po_rows and not quoted_tables:
        notes.append(f"WARN DECISION_QUOTE: {name} has {po_rows} PO row(s) but no table with a PO 原話 column; new "
                     "decisions use the header | ID | 日期時間 | PO 原話 | 總監解讀 | ... (templates/DECISION_REGISTER.md)")
    if empty_quote:
        notes.append(f"WARN DECISION_QUOTE: {', '.join(empty_quote[:12])} in {name} have no PO 原話 (the PO's exact words)")
    if scoped:
        notes.append(f"WARN SCOPE_EXTENDED: {', '.join(scoped[:12])} in {name} read more into the PO's words than they "
                     "say and name no OD-<n>; ask the PO once on the pending page")
    if dups:
        notes.append(f"WARN DECISION_ID_DUP: {', '.join(sorted(set(dups))[:12])} used on more than one row of {name}; "
                     "take the next free number from one place")
    if stale:
        notes.append(f"WARN OD_STALE: {', '.join(stale[:12])} in {name} still open after {OD_STALE_DAYS} days; do it, "
                     "schedule it, re-date it or cancel it")
    dangling = [ident + (f" (-> {', '.join(refs)})" if refs else "") for ident, refs in moved
                if not refs or any(r == ident or r not in seen for r in refs)]
    if dangling:
        notes.append(f"WARN TODO_SUPERSEDED_DANGLING: {', '.join(dangling[:12])} in {name} are 被取代 but name no TODO row "
                     "of the table they moved to; write the new TODO-<n> in the last column, and that row must really "
                     "cover the item (G-19)")
    if dropped:
        notes.append(f"WARN TODO_CANCEL_NO_REASON: {', '.join(dropped[:12])} in {name} are 取消 with no reason; write why "
                     "and who decided in the last column (G-19)")
    dead = []
    for ident, refs in waiting:
        bad = [r + (" missing" if r not in todo_state else f" {todo_state[r]}") for r in refs
               if r not in todo_state or todo_state[r].startswith(("被取代", "取消"))]
        if bad:
            dead.append(f"{ident} (-> {', '.join(bad)})")
    if dead:
        notes.append(f"WARN TODO_TRIGGER_DEAD: {', '.join(dead[:12])} in {name} are still open but wait on a TODO row "
                     "that is not in the table or is 被取代 / 取消, so they never come back; point them at the live "
                     "row (G-19)")
    if untold:
        notes.append(f"WARN CARRY_PO_UNTOLD: {', '.join(untold[:12])} in {name} are not moved (a reason is written) but "
                     "PO 已知 is empty; tell the PO in plain words, all at once, what each does and what losing it "
                     "means, then write the date (G-20)")
    if carry_lost:
        notes.append(f"WARN CARRY_DROPPED: {', '.join(carry_lost[:12])} in {name} have neither 搬到 TODO nor 不搬理由; "
                     "a listed feature is either moved to a TODO row or given up with a reason the PO is told (G-20)")
    lost_target = []
    for ident, cell in carry_to:
        refs = re.findall(r"TODO-\d+", cell)
        missing = [r for r in refs if r not in todo_state]
        if not refs or missing:
            lost_target.append(f"{ident} (-> {', '.join(missing) if refs else cell.strip()[:30]})")
    if lost_target:
        notes.append(f"WARN CARRY_DANGLING: {', '.join(lost_target[:12])} in {name} name in 搬到 TODO no TODO row of "
                     "the table (section D); write the TODO-<n> the feature really moved to (G-20)")
    if no_review:
        notes.append(f"WARN RESTRICTION_NO_REVIEW: {', '.join(no_review[:12])} in {name} restrict by taste or phase "
                     "(KIND TASTE_OR_PHASE) with no REVIEW_AT; say when it is looked at again (docs/02, G-17)")


def project_notes(tool, name, *values):
    """6.0.0: the lines another tool of this folder has to say about the project; notes only, [] when it cannot."""
    import importlib.util
    try:
        spec = importlib.util.spec_from_file_location("dw_" + tool, pathlib.Path(__file__).with_name(tool + ".py"))
        module = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(module)
        said = getattr(module, name)(*values)
    except Exception as error:  # noqa: BLE001 - a note never fails the gate; what broke is said (KI-411)
        return [f"NOT_CHECKED {tool}.{name}: {type(error).__name__}"]
    return said.splitlines() if isinstance(said, str) else list(said or [])


def unlisted_notes_400(folder, repo, config, notes):
    """4.0.0 G-19: worktree.py unlisted for --final: unmerged branches and linked worktrees DECISION_REGISTER.md
    never names (WARN notes only). No register, no git checkout or no git program: nothing is added."""
    import importlib.util
    base = pathlib.Path(folder)
    if not (base / "evidence").is_dir() and (base / "DIRECTOR").is_dir():
        base = base / "DIRECTOR"
    register = base / "DECISION_REGISTER.md"
    text = read_or_none(register) if register.is_file() else None
    if text is None:
        notes.append("NOT_CHECKED unlisted branches and worktrees: no DECISION_REGISTER.md to compare with")  # 6.0.0 (KI-411)
        return
    spec = importlib.util.spec_from_file_location("dw_worktree", pathlib.Path(__file__).with_name("worktree.py"))
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    found = [pathlib.Path(config)] if config else [f / "director_work.json" for f in (base, base.parent)]
    path = next((f for f in found if f.is_file()), None)
    notes += module.unlisted_notes(repo or base, text, module.trunk_from(path) if path else None, register.name) or []


def principle_ids_400(text):
    """4.0.0 G-21: the IDs of the rows of a DECISION_REGISTER.md text marked 原則 (a long-term PO principle): the
    cell under a header naming 原則 (種類（一次性／原則）) starts with 原則. SUPERSEDED rows do not count."""
    header, found = None, []
    for line in text.splitlines():
        if not line.lstrip().startswith("|"):
            header = None if not line.strip() else header
            continue
        cells = split_cells(line)
        if cells and cells[0] == "ID":
            header = cells
            continue
        ident = DECISION_ID.match(cells[0].strip()) if cells else None
        column = next((i for i, c in enumerate(header or []) if "原則" in c), None)
        if ident and column is not None and column < len(cells) and cells[column].strip("*` ").startswith("原則") \
                and not any("SUPERSEDED" in c for c in cells):
            found.append(ident.group(1))
    return found


def principle_notes_400(path, kind, notes, register=None):
    """4.0.0 G-21: `~ WARN PRINCIPLE_CHECK_MISSING` when DECISION_REGISTER.md has rows marked 原則 and a work order
    (kind "order": `PRINCIPLE_CHECK = ...` names every one of them) or an open item of the PO page with a RECOMMENDED
    value (kind "po_page": a `PRINCIPLE_CHECK:` line) has no 原則對照. The register: register, else the first
    DECISION_REGISTER.md in the file's folder or the two above it. No file, no register or no 原則 row: nothing."""
    path = pathlib.Path(path)
    text = read_or_none(path) if path.is_file() else None
    found = [pathlib.Path(register)] if register else [f / "DECISION_REGISTER.md" for f in list(path.resolve().parents)[:3]]
    source = next((f for f in found if f.is_file()), None)
    principles = principle_ids_400(read_or_none(source) or "") if source and text is not None else []
    if not principles:
        return
    if kind == "order":
        value = header_value(text, "PRINCIPLE_CHECK")
        skipped_rules = principles if value is None or unset_value(value) else [
            p for p in principles if not re.search(rf"(?<![A-Za-z0-9-]){re.escape(p)}(?!\d)", value)]
        if skipped_rules:
            notes.append(f"WARN PRINCIPLE_CHECK_MISSING: {path.name} does not check {', '.join(skipped_rules[:12])} "
                         f"(marked 原則 in {source.name}); write `PRINCIPLE_CHECK = <ID> 無衝突` for each, and "
                         "show a conflict to the PO in plain words before the work is scheduled (G-21)")
        return
    items, current = [], None
    for line in text.split("## 已關閉")[0].splitlines():
        key = re.match(r"^\s*(ID|STATUS|RECOMMENDED|PRINCIPLE_CHECK)\s*[:：]\s*(.*)$", line)
        if key and key.group(1) == "ID":
            current = {"ID": key.group(2).strip()}
            items.append(current)
        elif key and current is not None:
            current[key.group(1)] = key.group(2).strip()
    unanswered = [(re.match(r"[A-Za-z]+-\d+", i["ID"]) or [i["ID"][:20]])[0] for i in items
                  if not unset_value(i.get("RECOMMENDED", "")) and unset_value(i.get("PRINCIPLE_CHECK", ""))
                  and not i.get("STATUS", "").lower().startswith("closed")]
    if unanswered:
        notes.append(f"WARN PRINCIPLE_CHECK_MISSING: {', '.join(unanswered[:12])} in {path.name} recommend something "
                     f"with no `PRINCIPLE_CHECK:` against {', '.join(principles[:12])} (marked 原則 in {source.name}); "
                     "the PO answering 照建議 is not a new yes to a conflict (G-21)")


def research_notes_400(base, notes):
    """4.0.0 G-17: `~ WARN RESEARCH_EXCLUDED_MISSING` for each RESEARCH_CONSOLIDATION*.md under the DIRECTOR folder
    with no 被規則排除的選項 heading (the options a rule kept out, or NONE). A warning only, never a failure."""
    missing = []
    for path in sorted(p for p in base.rglob("RESEARCH_CONSOLIDATION*.md") if p.is_file()):
        text = read_or_none(path)
        if text is not None and not RESEARCH_EXCLUDED.search(text):
            missing.append(path.relative_to(base).as_posix())
    if missing:
        notes.append(f"WARN RESEARCH_EXCLUDED_MISSING: {', '.join(missing[:12])} has no 被規則排除的選項 section (which "
                     "rule kept which option out, what unlocking it would do; or NONE) (templates/RESEARCH_CONSOLIDATION.md)")


if __name__ == "__main__":
    try:
        sys.exit(RUNTIME.within(main, must=re.compile(RUNTIME.MUST_SAY.pattern + r"|^(?:DISPATCH|BRIEF_LOCKED) ")))
    except UnicodeDecodeError as error:  # 2.2: one line and NOT_RUN (exit 2), never a traceback
        print(f"GATE_CHECK: NOT_RUN {not_utf8(error)}")
        sys.exit(2)
    except (OSError, RuntimeError, ValueError) as error:  # 2.2.5: one line, never a traceback
        print(f"GATE_CHECK: NOT_RUN {type(error).__name__}: {str(error)[:200]}")
        sys.exit(2)

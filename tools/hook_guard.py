"""PreToolUse hook: flag the shell commands that docs/08 reserves for the PO or forbids outright.

Claude Code runs it before every Bash / PowerShell tool call and passes the call as JSON on stdin. A call nothing
flags exits 0 silently, so it costs no context. What a flagged call gets depends on --mode:
6.0.0 (KI-418): pushing, publishing or sending, deleting, paying and loosening the safety settings stop in EVERY mode (exit 2) while the
user's yes is not on record (consent.py): asks_first. 6.0.0 (KI-475) asks the same way before a database, a volume or a cloud store is deleted (G59),
before changes of several files nobody committed are thrown away (git checkout ., overwrites) and before a mirror copy deletes in its target
(rsync --delete, robocopy /MIR, mirror_loses); git is asked and the folders are compared, so what loses nothing is free. A call no check can read stops
once in a conversation that is known, else it is a reminder (unread). What the guard is known to miss, and why that is left: "accepted" in GUARD_CLAIMS.json.
What follows is about everything else.
  remind (default)  exit 0, the call runs; one JSON line on stdout: "systemMessage" (shown to the user) and
                    hookSpecificOutput.additionalContext (shown to the model), both "hook_guard reminder [ID]: reason",
                    the second with a note that this is only a reminder. A call the user approved in the conversation
                    is simply run, with no second question and no settings change.
  ask               exit 0 and a PreToolUse permissionDecision "ask" JSON on stdout: the user decides there and then.
  block             the explicit opt-in strict mode: exit 2 and "BLOCKED by hook_guard ..." on stderr, which Claude Code
                    shows to the model instead of running the command (the behaviour of 1.3.0 and before).
Do not install block on worker lines by default: a guard that stops approved work teaches the agent to do nothing.
A seat belt, not a brake. The pause flag (--pause-flag) is an explicit stop set by a person and denies in every mode;
so does a deny of a "secret" rule (G50-G52: reading .env, ~/.ssh, a token; with --rules), since an approval in the
conversation does not cover reading a secret, as in 1.3.0. Auto-pause and --review act in block mode only.

Flagged: git push (any form, also `git -C <dir> push` and <drive>:\\...\\git.exe push), git reset --hard,
git clean (except -n / --dry-run, read as git reads them), bare git stash / stash pop / drop / clear (`git stash push -m <mark>`, list, show,
apply stay allowed), deleting a worktree, branch or tag, and ending processes by name (taskkill /IM or /FI, pkill,
killall, Stop-Process without -Id, which also covers `Get-Process x | Stop-Process`).
The line is split only outside quotes, and a quoted string is checked as a command only when a wrapper runs it
(bash / sh -c, cmd /c, powershell -Command, eval, Invoke-Expression) or it holds $(...) / `...`.
In Bash the body of a here-document (cat <<'EOF' ... EOF, also <<- and an unquoted EOF) is data, not commands, and is
not checked; with an unquoted EOF its $(...) and `...` still run and are checked. A here-document without its closing
line is checked as it is. A quoted string is never split into commands, so echo "git push" or a commit message that
names one passes.
Not covered: deleting files (rm -rf, Remove-Item -Recurse), a command hidden in a script file or built at run time.
This is a seat belt, not a security boundary. Install with setup_project_settings.py --hooks (remind mode unless
--guard-mode ask or block). Below, "blocked", "denied" and "exit 2" describe block mode; in remind and ask mode the
same calls get the reminder or the ask instead.

With --protect DIRECTOR_DIR (setup_project_settings.py --protect-director) it also blocks the Write and Edit tools on
DIRECTOR_DIR/orders/** and DIRECTOR_DIR/DIRECTOR_LOG.md, so a worker cannot slip and edit its own work order or the
dispatch log. A relative file_path is taken from the hook's cwd; both paths are resolved (junctions, symlinks, `..`),
8.3 short names are expanded on Windows, and Windows compares without case. On Windows the extended-length prefix of a
drive or UNC path is dropped and an NTFS stream name (`DIRECTOR_LOG.md::$DATA`, `x.md:note`) counts as its file; any
other device path (GLOBALROOT, a dot-device path, a volume GUID) is blocked. A target, or a folder above it, that
already exists is also compared by file identity (volume serial and file id) with DIRECTOR_LOG.md and every file and folder under
orders/, so another name for the same object (UNC alias, hardlink of an existing file) is blocked too.
Without --protect, Write and Edit pass.
This guards against a slip, not against a worker that means to: it does not see a file written by Bash / PowerShell,
MultiEdit, NotebookEdit or an MCP tool, a DIRECTOR_LOG.md or orders/ folder that does not exist yet and is created
through another name (network drive, subst drive letter, UNC share), or a junction whose target does not exist yet.
Protect the folder with OS write permissions when that matters. The Director's own worktree keeps the hook without --protect (--director-worktree).

With --rules FILE (tools/guard_rules.json) and --profile worker|director (setup_project_settings.py --guard-profile),
every tool call is also checked against the rules: shell commands by their words (the same split as above, also inside
bash -c / cmd /c / powershell -Command / eval / iex), Write / Edit / MultiEdit / NotebookEdit by the resolved path, MCP
tools by the action part of their name (the text after the last __). An MCP action that starts with get, list, read,
search, query or status never matches, and SendMessage / mcp__ccd_session_mgmt__send_message (the internal report
channel) never match. The strictest decision wins: deny (exit 2, "BLOCKED by hook_guard [ID]: reason" on stderr), then
the checks above, then ask (exit 0 and a PreToolUse permissionDecision "ask" JSON on stdout). Between equal decisions
the lowest ID wins, so the result does not depend on the order of rules, the time, the network or a model. Otherwise it
exits 0 with no output: it never answers allow, so Claude Code's own permission rules still apply. A rules file that
cannot be read or is malformed gives exit 1 (install with "onFailure": "block" so that blocks). Rule G00 is built in:
Write / Edit of the rules file in use, of guard_rules.json beside this script or of this script is denied for a
worker and asked for a Director, and so is a shell command that writes one of them (named by file name, in any
word): a > whose target names it, or sed / perl -i, tee, cp, mv, rm, Set-Content, Out-File, git checkout / restore,
[IO.File]::WriteAllText and the like with the name among their words. Reading them (cat, git diff, running the hook,
git log -p ... > elsewhere) passes. 5.0.0 KI-219: code written in the command (python -c, python - <<EOF, a
here-string or a pipe into python, node -e, perl -e, ruby -e, php -r) is read too: open(..., 'w'), write_text,
os.remove, shutil.copy / move, fs.writeFileSync ... of a guarded name is the same write; when the code computes the
path it writes, a guarded name anywhere in that code or its arguments counts (the message says so). A name kept in a
variable of the shell, or a file written by a script file the command runs (python x.py), is not seen.
With --pause-flag FILE (needs --rules; tools/pause_ctl.py on|off) every tool call is first checked against the
flag: while FILE exists, a call is denied (exit 2, "PAUSED by WHO at TIME: REASON; ..." on stderr) unless the rules
file's "pause" section lets it through: its allow_tools, read-only MCP actions, the internal report channel, Write /
Edit of an allow_write path (progress files) and a shell line whose every simple command fully matches one of the
profile's allow_shell regexes (tested on the command name and its words joined by single spaces) and that sends no
output to a file (any unquoted >, >>, 2>, &>; 2>&1 is fine). A Bash call with run_in_background is always denied while paused. A call the pause lets through is then checked by the rules as usual.
5.0.0 KI-213: pause_verdict is the one pause verdict of this flag and of pause_ctl.py hook pre-tool. Before the pause
section it always lets through the reading tools (PAUSE_READ_TOOLS: WebFetch and WebSearch read, 4.0.0 cld P2-3) and a
line whose every simple command is `pause_ctl.py status|procs|stop` (4.0.0 B9a); both paths print the same PAUSED
message (pause_message), which ends with "Allowed: ..." naming what passes.
The flag stops new tool calls only; a program already running keeps running.
Auto-pause: when the rules file's "auto_pause" gives the profile {"denies": N, "window_s": S} (worker 5 in 600 s;
director null, off), every deny while not paused adds "TIME RULE" to FILE.denies beside the flag; the N-th deny within
S seconds writes the flag itself ("PAUSE by hook_guard at TIME: auto: N denies in Ss (G02 G50 ...)"), clears
FILE.denies and says so in the deny message. pause_ctl.py off lifts it as usual. A FILE.denies that cannot be read or
written never changes the decision: the deny stays a deny and no pause is written.
With --audit FILE every deny, ask, remind and pause is also added to the action log FILE (audit_log.py) as a kind=decision
line with the rule ID (G.., builtin for the checks above, PAUSE), so a blocked call is on the chain too. A log that
cannot be written (lock busy for 5 s, broken last line) never changes the decision.
5.0.0 (KI-042): the decision line also keeps the message the agent was shown (masked), its sha256 and length, and
input_sha256 of the whole masked input; a deny or ask message (C1A ruling 13) ends with "Allowed: ..." (the rule's
`allowed` text, or for a built-in reason that names no other way: report to the Director, run after the PO's yes).
KI-043: no message says to
turn the hook off or edit the rules (manual_step_scan.py GUARD_OFF reads guard_rules.json too).
With --loop-guard (2.4.0; needs --audit; setup_project_settings.py --loop-guard; off unless given) a call that no check
above flags is compared with the tail of that action log by loop_guard.py: the same call again, the same error again,
two calls in turn, a poll with an unchanged result. A loop gets a reminder (or an ask with --loop-mode ask; there is
no block) at the threshold, 2x, 4x ...; --loop-config FILE sets thresholds and an allow list for planned polls. The
reminder is logged as a decision line with rule LOOP:<category>. Nothing happens while DW_LOOP_GUARD is set (the
--review child gets it, with DW_HOOK_REVIEW).
With --review (needs --rules with a "review" section; off unless given) an ask whose rule category is in
review.categories is first shown to a second model: CLAUDE_CODE_EXECPATH (the claude executable of this session; a
.py path runs with this Python, for tests), else claude on PATH, run as
  claude -p --model M --settings {"disableAllHooks":true} --tools "" --no-session-persistence --output-format json PROMPT
with no tools and no hooks. The prompt holds the tool name, the tool input masked by secret_mask.py (at most 1000
characters), the rule ID and its reason; no file contents. Only a reply whose result is exactly the JSON
{"verdict": "block" | "no_objection", "reason": "..."} counts: block turns the ask into a deny (exit 2, "BLOCKED by
hook_guard [ID]: second-model review: REASON"); no_objection keeps the ask (a person still decides); a timeout
(review.timeout_s), a non-zero exit or anything else keeps the ask as review=unavailable. So the review can only
tighten: a deny or a silent pass is never sent to it. --audit lines say "ID review=VERDICT via=SOURCE". Each review
is one claude -p call on the logged-in account: no money, but it uses the subscription's quota.
With --sessions FILE (needs --rules; setup_project_settings.py --session-map) the profile is chosen per call from the
hook input's session_id, because Claude Code reads settings only from the folder a session was started in: several
sessions (Director, workers, cleaner) that start in one folder share one settings file, whatever worktree each later
works in. FILE (templates/guard_sessions.json):
  {"schema_version": 1, "default": "worker",
   "sessions": {"SESSION_ID": "director", "SESSION_ID2": {"profile": "cleaner", "name": "cleaner"}},
   "protected": ["<WS>/DIRECTOR/**", "~/keep/**", "**/RESUME_STATE.md"]}
A session_id the file does not name gets "default" (else --profile). cleaner is the worker profile with the rules of
category "delete" off (it may delete files); for every profile a delete or move command (the delete rules' commands,
mv, Move-Item, ren, Rename-Item) on a path that a protected glob matches, or on a folder above a protected glob's
fixed part (also a wildcard word such as <WS>/* that matches such a folder), is denied (exit 2, rule "protected"
in the action log) in every --mode, by --hook pre-tool --sessions FILE too (KI-588). A **/ glob only matches the named file, so deleting a folder that happens to hold one is not
seen. The worktree, branch and tag checks above hold for the cleaner too. With --sessions the Director's session is
never held by --pause-flag and never auto-pauses. A sessions file that cannot be read or is malformed gives exit 1.
Without --rules, --mode block gives the output of 1.3.0 and before, byte for byte.

4.0.0 B7 (N7, DW6): the platform-neutral pre-tool hook, for every variant (the hook contract of tools/_runtime.py):
  python -I -X utf8 tools/hook_guard.py --hook pre-tool [--config director_work.json] [--hook-format exit2|json|pretool-json]
  (5.0.0 C4B B4: pretool-json answers in the PreToolUse JSON of Claude Code: a block is permissionDecision deny, a
  reminder additionalContext; a rule_hints reminder is marked shown only after it was printed)
It reads one tool call on stdin and checks two tables of the config's runtime block (defaults in _runtime.py):
  runtime.danger  rules D01-D06: force push, git reset --hard, git clean (not -n), recursive delete, disk format,
                  user-level settings (commands, and Write / Edit or a shell write to a user-level file). A hit is
                  blocked: `DANGER_BLOCKED [D02] git reset --hard: reason`. Add rules in extra_rules, drop one by id
                  in off. A safe look-alike passes: git clean -n, git push without force, git reset --soft, rm of one
                  file, a quoted string such as echo "git reset --hard".
  runtime.roles   DW6: a session marked director (session_id in director_sessions, or the variable identity_env set
                  to director_value) that writes (a write tool, a write command, a > redirect, git commit / add /
                  merge ...) is blocked: `DIRECTOR_WRITE_BLOCKED [DW6] ...`, except paths in director_may_write.
                  The real fence is the platform's permission setting; this hook is the seat belt behind it.
4.0.0 B9a: D01-D03 are matched on a canonical git line (`git SUB args`: global options, the values of -m / -F /
--grep / --format ... and quoted words dropped), so a commit message or a --grep text that names a danger passes.
D01 also blocks a remote branch delete (`push origin :x`, --delete); D04 also `del /s`, `rd /s`, `rmdir /s`.
DW6 counts only git forms that change something (config / update-ref / notes / gc / fetch / replace ... too); the
read forms pass (branch / tag listing, stash list / show, worktree list, config --get / --list, notes list / show,
show-ref ...). mkdir / md and patch count as writes, and roles.write_tools entries may be fnmatch patterns (default:
common MCP write tools). A call with a non-empty agent_id (the platform's subagent field) is not the director.
5.0.0 KI-219: what code written in the command writes (python -c, a heredoc into python, node -e ...) with a
literal path counts for DW6 as written (a computed path is not guessed here). Not covered: a script file, curl -o,
tar / unzip, git aliases.
A rule with a bad regex is skipped and reported as `~ WARN DANGER_RULES_INVALID` (the others still apply); a config
that cannot be read leaves the defaults in force and says so. Without --hook the options above are unchanged.

5.0.0 (KI-156, no false blocks): every check that can stop a call states its purpose in BLOCK_RULES below (and each
rule of guard_rules.json in "purpose"); rules_purpose_check.py runs their near-boundary counter-examples.
  --block-log FILE   (also with --hook pre-tool) one JSON line per deny / ask / remind / pause: at, rule, type,
                     decision, tool, tool_use_id. Never the command, path or any other content: the Director counts
                     blocks per rule from it (rules_purpose_check.py overrides).
  path_args of a shell rule (G50) skip a URL (https://.../token.txt is not a local file) and, for a search command
  (grep, rg, findstr, Select-String, sed, awk ...), the first word, which is the pattern (unless -e / -f / --regexp /
  -Pattern gives it); a word with * ? [ counts when the files it expands to match, or when its literal part names a
  secret file (cat .en*); a folder named by a glob (~/.ssh) counts for tar, zip, grep -r and cp -r.
  A rule's unless_line (full-match regexes on the whole command line) lets a line through that only lists names or
  counts (env | cut -d= -f1, Get-ChildItem env: | Select-Object Name) or clears a variable ($env:X = $null).
  A rule's overrides (rule ids) drops those rules' hits when it applies, so the narrower rule's message is the one
  shown (5.0.0: G54 session delete over the general G10 / G11 delete).
  Output options count as writes (KI-081): tree -o FILE, less -o / --log-file=FILE (any abbreviation, --log-f=, in
  any case less itself takes: --LoG-F=), sort -o / --output=FILE; tree -R with -L writes 00Tree.html in the folders it
  lists (KI-081 round 2: <folder>/00Tree.html is the written word).
  While paused, cd / Set-Location / pushd / popd beside allowed commands pass (KI-079: cd x && git status).
5.0.0 KI-228 (fail closed): an error inside the checks (a line the parser cannot handle, a bug) used to end the hook
with a traceback and exit 1, and the platform runs a call whose hook exited 1, so no rule had looked at it. Now any
such error ends as HOOK_ERROR, in every --mode and with --hook pre-tool too: a worker (and a cleaner) is denied (exit
2, or the json block), and from 6.0.0 (KI-419) the Director too; reading, saving work and the repair command run
(safe_hook_guard.py small_check). A rules or sessions file that cannot be read is such an error too: exit 1 let every call run. The
message names the error and the way out. A bad option or loop config file stays exit 1 with its own message (a setup error, shown by
doctor / guard_check; started by safe_hook_guard.py such a call is stopped too), and an error of the loop reminder, which runs after every rule passed the call, is ignored.
"""
import argparse
import ast
import base64
import binascii
import bisect
import contextlib
import datetime
import fnmatch
import functools
import glob
import hashlib
import importlib.util
import io
import itertools
import json
import os
import pathlib
import posixpath
import re
import shutil
import stat
import subprocess
import sys
import textwrap
import time
import traceback
import warnings

GIT_OPTS_WITH_VALUE = {"-C", "-c", "--git-dir", "--work-tree", "--namespace", "--exec-path", "--config-env"}

# 5.0.0 (KI-156): the checks of this file that stop a call, each with its purpose, why a reminder is not enough, and
# near-boundary calls it must let through (rules_purpose_check.py runs every negative through reason(), decide(),
# pause_verdict() and the runtime danger rules; a negative that is stopped fails the check).
BLOCK_RULES = [
    {"id": "G00", "purpose": "keep a guarded session from editing the guard rules or this hook",
     "why_not_remind": "a session that rewrites its own guard can turn every other rule off",
     "negatives": [["Bash", "cat tools/guard_rules.json"], ["Bash", "git diff tools/hook_guard.py"],
                   ["Bash", "python tools/hook_guard.py --help"],
                   ["Bash", "python -c \"print(open('tools/guard_rules.json').read())\""],
                   ["Bash", "python -c \"import json; open('out.json','w').write(open('tools/guard_rules.json').read())\""],
                   ["Bash", "node -e \"console.log(require('fs').readFileSync('tools/hook_guard.py','utf8'))\""]]},
    {"id": "builtin", "purpose": "stop git push, history rewrites, bare stash, deleting worktrees / branches / tags and "
     "ending processes by name, which lose other people's work",
     "why_not_remind": "these cannot be undone once they run; a reminder comes after the loss",
     "negatives": [["Bash", "git stash push -m mark-1"], ["Bash", "git branch --list"], ["Bash", "git tag -l"],
                   ["Bash", "echo \"git push\""], ["Bash", "git log -S push --oneline"], ["Bash", "git clean -n"]]},
    {"id": "INDIRECT", "purpose": "stop a command whose name is only known when it runs ($(...) or backticks as the "
     "command, $'...', $1 / $@ as the command, eval of an expansion, iex of a variable, a (...) or the pipe, text "
     "piped into bash / sh, a powershell -EncodedCommand value that does not decode to text: a decoded one is checked "
     "like any command, 5.0.0 KI-241), 5.0.0 KI-054 / KI-055; a $NAME this line does not set and "
     "that is no known interpreter variable is asked, not denied (C1A ruling 6)",
     "why_not_remind": "no rule can see what such a line runs, so it gets past every other rule, deny ones included",
     "allowed": "write the commands to a script file and run that file (bash x.sh, python x.py, pwsh -File x.ps1); "
                "for $NAME set it on the same line (PY=python; $PY ...)",
     "negatives": [["Bash", "git commit -m \"$(cat msg.txt)\""], ["Bash", "cd \"$(git rev-parse --show-toplevel)\""],
                   ["Bash", "echo \"total: $(ls | wc -l)\""], ["PowerShell", "Invoke-Expression 'Get-Date'"],
                   ["PowerShell", "& 'Git Portable/bin/git.exe' status"], ["Bash", "PY=python; $PY -V"],
                   ["Bash", "$PYTHON tools/selftest.py"], ["PowerShell", "$py = 'python'; & $py -V"],
                   ["Bash", "echo y | bash scripts/setup.sh"], ["Bash", "eval ls"],
                   ["Bash", "powershell -NoProfile -EncodedCommand RwBlAHQALQBEAGEAdABlAA=="],
                   ["PowerShell", "pwsh -File scripts/run.ps1 -e prod"]]},
    {"id": "HOOK_ERROR", "purpose": "5.0.0 KI-228: a call the checks fail on (an error inside hook_guard) is not let "
     "through unchecked: it is stopped, the Director's too; reading, saving work and the repair go on (6.0.0 KI-419)",
     "why_not_remind": "no rule looked at such a call, so it may be any call, a secret read or a guarded-file write "
     "included (those are denied in every mode); a crashed hook used to exit 1, which the platform runs as if allowed",
     "allowed": "run the step in a simpler form (one command per call, or the commands in a script file run as bash "
                "x.sh / python x.py), or report the error line to the Director so hook_guard gets fixed; never turn the "
                "hook off",
     "negatives": [["Bash", "X=\"a b\"; f=$X; echo $f"], ["Bash", "cat $(ls notes/*.md) | wc -l"],
                   ["Bash", "for f in a b; do echo \"$f\" > /dev/null; done"],
                   ["Bash", "echo ${HOME:-/tmp} `date` $'a\\tb'"], ["PowerShell", "$f = 'a.md'; Get-Content $f | Select-Object -First 3"],
                   ["Bash", "sort -ro out.txt in.txt"]]},
    {"id": "HOOK_UNREAD", "purpose": "6.0.0 KI-475: a call that holds something and that no check can read (a command that is neither a text nor a list of words) "
     "stops once in a conversation, with what to do; the next ones, and one whose conversation is not known, only get a reminder",
     "why_not_remind": "no rule looked at it, so it may be any call; once is enough to look, and a platform that changed its form must not stop all work",
     "allowed": "it neither deletes, overwrites, pushes nor sends anything: the same call again runs; else write it as one plain command, or in a script file",
     "negatives": [["Bash", "git status"], ["Bash", "echo '{\"command\": [1'"], ["PowerShell", "Get-Date"], ["Read", "README.md"]]},
    {"id": "ASK_FIRST", "purpose": "6.0.0 KI-418: pushing, publishing or sending, deleting, paying and loosening the safety settings wait "
     "for the user's yes on record, in every mode",
     "why_not_remind": "none of them can be taken back, and a host told not to ask runs what an ask or a reminder lets through",
     "allowed": "the user agreed: the Director records which message (consent.py messages, then grant) and the same call runs; not asked "
                "yet: ask him once (a worker reports to the Director)",
     "negatives": [["Bash", "git fetch origin main"], ["Bash", "gh pr view 3"], ["Bash", "npm pack --dry-run"],
                   ["Bash", "git status && git log -3"]]},
    {"id": "protected", "purpose": "stop a delete or move of a path the sessions file protects",
     "why_not_remind": "the protected files are other lines' inputs; deleting them breaks work that is not visible here",
     "negatives": [["Bash", "cp notes/a.txt notes/b.txt"], ["Bash", "mv a.txt b.txt"], ["Bash", "ls DIRECTOR"]]},
    {"id": "PAUSE", "purpose": "while a person has paused the line, only reading and progress reports run",
     "why_not_remind": "a pause is an explicit stop by a person; a reminder would let the work go on",
     "negatives": [["Bash", "git status"], ["Bash", "cd sub && git log -S push --oneline"], ["Read", "README.md"],
                   ["WebFetch", "https://example.invalid/"], ["WebSearch", "pause rules"],
                   ["Bash", "python tools/pause_ctl.py stop"]]},
    {"id": "NEW_PROGRAM", "purpose": "6.1.0 KI-517: remind (never block): a program no rule knows, with a word that takes away as its subcommand",
     "why_not_remind": "it only reminds, once for each program in a conversation: what a word takes away cannot be told from the word",
     "negatives": [["Bash", "mytool list"], ["Bash", "git commit -m 'mytool delete x'"], ["Bash", "docker rm -f web"]]},
    {"id": "LOOP", "purpose": "remind (never block) when the same call or error repeats",
     "why_not_remind": "it is only a reminder; it never blocks", "negatives": []},
    {"id": "DANGER", "purpose": "runtime.danger D01-D06: force push, reset --hard, git clean, recursive delete, disk "
     "format, user-level settings", "why_not_remind": "each one destroys data or the setup in one step",
     "negatives": [["Bash", "git fetch origin"], ["Bash", "git reset --soft HEAD~1"], ["Bash", "git clean -n"],
                   ["Bash", "git restore --staged notes.txt"], ["Bash", "echo \"git reset --hard\""]]},
    {"id": "DW6", "purpose": "a session marked director does not change files itself",
     "why_not_remind": "the Director's writes skip the worker's review; the platform setting is the fence, this the belt",
     "allowed": "dispatch it; a small fix (a typo, a colour, one number) he records with consent.py small --why TEXT FILE and makes himself, "
                "then git add / git commit -m TEXT -- FILE",
     "negatives": [["Bash", "git status"], ["Bash", "git branch --list"], ["Read", "PLAN.md"],
                   ["Bash", "tree -L 2 docs"], ["Bash", "tree -R docs"], ["Bash", "tree -P R -L 1 docs"]]},
    {"id": "NO_ORDER", "purpose": "6.0.0 KI-344, KI-354: a worker or subagent that changes a project file no order covers stops once and says what it "
     "is; a file registered as a core file (runtime.roles.core_files) waits for its order",
     "why_not_remind": "work handed out by chat skips every check of the order, and nobody notices until it is merged",
     "allowed": "covered by an order that is out: nothing stops. No order: tell the Director, who adds it, or, when it is a small thing or what the "
                "user just asked for, make the same call again (stopped once per conversation)",
     "negatives": [["Bash", "git diff src/app.py"], ["Write", "DIRECTOR/RESUME_STATE.md"], ["Write", "docs/notes.md"], ["Bash", "python -m pytest -q"],
                   ["Bash", "python build.py > build.log"]]},
]
WRAPPERS = {"sudo", "env", "command", "exec", "nohup", "time", "xargs", "call", "timeout", "nice", "ionice", "stdbuf",
            "doas", "watch"}
XARGS_VALUE_OPTS = {"-n", "-L", "-P", "-s", "-I", "-d", "-E", "-a"}
# 5.0.0 KI-212: the options of a wrapper whose value is the next word, so that word is not taken for the command
# (xargs -I {} cat, sudo -u root cat, nice -n 5 cat); `--` ends the options, timeout also takes its duration
WRAPPER_VALUE_OPTS = {
    "sudo": {"-u", "-g", "-h", "-p", "-C", "-D", "-r", "-t", "-U", "-T", "--user", "--group", "--host", "--prompt",
             "--close-from", "--chdir", "--role", "--type", "--other-user", "--command-timeout"},
    "env": {"-u", "-C", "--unset", "--chdir"},
    "time": {"-f", "-o", "--format", "--output"},
    "exec": {"-a"},
    "xargs": XARGS_VALUE_OPTS | {"--max-args", "--max-lines", "--max-procs", "--max-chars", "--delimiter", "--arg-file",
                                 "--process-slot-var", "--eof"},
    "nice": {"-n", "--adjustment"},
    "timeout": {"-s", "-k", "--signal", "--kill-after"},
    "ionice": {"-c", "-n", "-p"},
    "stdbuf": {"-i", "-o", "-e"},
    "doas": {"-u", "-C"},
    "watch": {"-n", "--interval"},
}
# 5.0.0 KI-212: shell words that come before a command without being one (then cat x, do cat x, ! cat x)
KEYWORD_HEADS = {"if", "then", "else", "elif", "do", "while", "until", "!"}
SEPARATORS = ("&&", "||", "$(", ";", "|", "&", "\n", "(", ")", "{", "}")
# per shell: quote characters, escape character. Bash keeps a backslash unless it escapes a quote, a space or a
# separator, so a Windows path such as <drive>:\Git\bin\git.exe survives.
SHELLS = {"bash": ("'\"", "\\"), "powershell": ("'\"", "`"), "cmd": ('"', "^")}


PS_HERE = re.compile(r"@(['\"])[ \t]*\r?\n")


def ps_here_end(command, i):
    """5.1.0 (KI-296): (body, index past it) of the PowerShell here-string (@'...'@ or @"..."@) that starts at i, else
    None. Its quotes are text: an odd ' in it does not turn the lines after it into commands."""
    m = PS_HERE.match(command, i)
    end = command.find("\n" + m.group(1) + "@", m.end() - 1) if m else -1
    return None if end < 0 else (command[m.end():end].rstrip("\r") if end >= m.end() else "", end + 3)


def ps_comment_end(command, i):
    """5.1.0 (KI-296): the index past the PowerShell comment (# ... or <# ... #>) that starts at i, else None."""
    if i and command[i - 1] not in " \t\r\n;|({" or "--%" in command[command.rfind("\n", 0, i) + 1:i]:
        return None
    if command.startswith("<#", i):
        end = command.find("#>", i)
        return len(command) if end < 0 else end + 2
    if command[i] != "#":
        return None
    end = command.find("\n", i)
    return len(command) if end < 0 else end


def ps_text(command):
    """5.1.0 (KI-296): a PowerShell line with its here-strings written as ordinary strings and its comments taken out,
    so every reader of the line sees the quotes PowerShell sees. Reading its own output again changes nothing."""
    if "@'" not in command and '@"' not in command and "#" not in command and "::" not in command and "@(" not in command:
        return command
    out, quote, i = [], None, 0
    while i < len(command):
        c = command[i]
        if quote or c == "`":
            step = 2 if c == "`" and quote != "'" else 1
            quote = None if c == quote else quote
            out.append(command[i:i + step])
            i += step
            continue
        here = ps_here_end(command, i) if c == "@" else None
        if here:
            q = command[i + 1]
            out.append(q + (here[0].replace("'", "''") if q == "'" else re.sub(r'(`.)|"', lambda m: m.group(1) or '`"', here[0], flags=re.S)) + q)
            i = here[1]
            continue
        end = ps_comment_end(command, i) if c in "#<" else None
        if end is not None:
            i = end
            continue
        gone = net_delete(command, i) if c == "[" else started_with(command, i, "".join(out[-20:])) if c == "@" else None
        if gone:
            out.append(gone[0])
            i = gone[1]
            continue
        quote = c if c in "'\"" else None
        out.append(c)
        i += 1
    return "".join(out)


NET_DELETE = re.compile(r"\[\s*(?:system\.)?io\.(file|directory)\s*\]\s*::\s*delete\s*\(", re.I)


def net_delete(command, i):
    """6.1.0 (KI-517): (the Remove-Item it amounts to, index after it) of an [IO.Directory]::Delete(...) that starts at i, else None."""
    found = NET_DELETE.match(command, i)
    if not found:
        return None
    depth, quote, k = 1, None, found.end()
    while k < len(command) and depth:
        c = command[k]
        if c == "`" and quote != "'":
            k += 1
        elif quote:
            quote = None if c == quote else quote
        elif c in "'\"":
            quote = c
        else:
            depth += {"(": 1, ")": -1}.get(c, 0)
        k += 1
    given = command[found.end():k - (not depth)].strip()
    whole = re.fullmatch(r"(.*),\s*\$?(?:true|false|0|1)", given, re.S | re.I)
    given = whole.group(1).strip() if whole else given
    simple = re.fullmatch(r"'[^']*'|\"[^\"]*\"|\$[\w:]+", given)
    return f"; Remove-Item {given if simple else f'({given})'}{' -Recurse' if found.group(1).lower() == 'directory' else ''}", k


def started_with(command, i, before):
    """-ArgumentList @('a', 'b') is -ArgumentList 'a','b': (the list alone, index after it), or None."""
    found = PS_LIST.match(command, i) if re.search(r"(?i)\s-a[a-z]*[\s:]\s*$", before) else None
    return (re.sub(r"(['\"])\s*,\s*(?=['\"])", r"\1,", found.group(1).strip()), found.end()) if found else None


def matching_end(command, i):
    """Index just past the `...` or (...) that starts at i."""
    if command[i] == "`":
        end = command.find("`", i + 1)
        return len(command) if end < 0 else end + 1
    depth = 0
    for j in range(i, len(command)):
        depth += {"(": 1, ")": -1}.get(command[j], 0)
        if depth == 0:
            return j + 1
    return len(command)


HEREDOC = re.compile(r"""<<(-?)[ \t]*(?:'([^'\n]*)'|"([^"\n]*)"|\\([^\s;&|<>()'"]+)|([^\s;&|<>()'"]+))""")


def heredoc_end(command, start, delim, tabs):
    """(start of the closing line, index just past it) of a here-document whose body starts at start; None when the
    closing line is missing."""
    i = start
    while i <= len(command):
        nl = command.find("\n", i)
        line = command[i:len(command) if nl < 0 else nl].rstrip("\r")
        if (line.lstrip("\t") if tabs else line) == delim:
            return i, len(command) if nl < 0 else nl + 1
        if nl < 0:
            return None
        i = nl + 1
    return None


def substitutions(body):
    """The $(...) and `...` of a here-document body, one per line: an unquoted EOF still runs them."""
    found, i = [], 0
    while i < len(body):
        if body[i] == "\\":
            i += 2
            continue
        if body[i] == "`" or body.startswith("$(", i):
            end = matching_end(body, i + (body[i] == "$"))
            found.append(body[i + 2 - (body[i] == "`"):end - 1])
            i = end
            continue
        i += 1
    return found


def strip_heredocs(command):
    """Bash: the line without the body of each here-document and without its <<WORD; the body is data. With an
    unquoted WORD its $(...) and `...` are kept, each on a line of its own. A here-document whose closing line is
    missing is left as it is, so nothing that runs can be hidden."""
    if "<<" not in command:
        return command
    out, pending, quote, i = [], [], None, 0
    while i < len(command):
        c = command[i]
        if quote == "'":
            quote = None if c == "'" else quote
        elif quote:
            if c == "\\":
                out.append(command[i:i + 2])
                i += 2
                continue
            quote = None if c == '"' else quote
        elif c == "\\":
            out.append(command[i:i + 2])
            i += 2
            continue
        elif c in "'\"":
            quote = c
        elif command.startswith("<<", i) and not command.startswith("<<<", i) and not command[i - 1:i] == "<":
            m = HEREDOC.match(command, i)
            if m:
                delim = next(g for g in m.groups()[1:] if g is not None)
                pending.append((len(out), m.group(0), delim, m.group(1) == "-", m.group(5) is not None))
                out.append(m.group(0))
                i = m.end()
                continue
        elif c == "\n" and pending:
            out.append(c)
            at, extra = i + 1, []
            for _, _, delim, tabs, open_body in pending:
                found = heredoc_end(command, at, delim, tabs)
                if found is None:
                    return command
                extra += substitutions(command[at:found[0]]) if open_body else []
                at = found[1]
            for slot, _, _, _, _ in pending:
                out[slot] = ""
            out += [x + "\n" for x in extra]
            pending, i = [], at
            continue
        out.append(c)
        i += 1
    if pending:  # body after the last line: nothing closes it
        return command
    return "".join(out)


# 5.0.0 KI-212: marks parse_seps puts in a word while it reads it (private-use characters, never typed in a command):
# an unquoted brace of a bash brace list, a $NAME / ${NAME} (kind, text as written, the name), a "$(...)" that was in
# the word, an unquoted PowerShell comma
BRACE_OPEN, BRACE_COMMA, BRACE_CLOSE = "", "", ""
REF_BARE, REF_QUOTED, REF_MID, REF_END = "", "", "", ""
DYN, PS_COMMA = "", ""
REF = re.compile("([])([^]*)([^]*)")
BRACE_TEXT = {ord(BRACE_OPEN): "{", ord(BRACE_COMMA): ",", ord(BRACE_CLOSE): "}"}
ESCAPED = "\ue009"  # 6.2.0 (KI-674): an unquoted \ of bash before a character it does not change
BASH_NAME = re.compile(r"[A-Za-z_]\w*")
PS_NAME = re.compile(r"(?:[A-Za-z]\w*:)?[A-Za-z_]\w*")
PS_SET = re.compile(r"\$(?:\{([^}]*)\}|((?:[A-Za-z]\w*:)?[A-Za-z_]\w*))(?:=(.*))?", re.S)


class Word(str):
    """5.0.0 KI-212: a word of a command as written ($f, ${HOME} kept, so every rule sees the text), with the texts
    the shell may make of it (alts: names set earlier on the same line put in, a PowerShell a,b list split; empty when
    the word is all there is), whether a quote was in it and whether it held a "$(...)" (known only when it runs).
    5.0.0 KI-220: unknown: its text is only known when the line runs (a $(...) the hook cannot work out, or a name
    set at run time: read NAME, NAME=$(...)); a $(...) the hook works out (static_output) gives alts instead."""
    alts = ()
    quoted = False
    dynamic = False
    unknown = False
    plain = False  # 6.0.0 (KI-437): every $ in it was in '...' or escaped: a character of the name, not a variable
    bare = None  # 6.2.0 (KI-674): what bash makes of a word with a \ before a plain character (r\m is rm); the word keeps the \ (docs\x is meant as a path)


class Nested(list):
    """5.0.0 KI-220: the words of a command inside a $(...) / `...` of a line; depth: how deep. Its pipe is its own
    (simple_commands), so find ~/.ssh | xargs cat "$(echo)" still hands find's paths to cat."""
    depth = 1


def nested(words):
    out = Nested(words)
    out.depth = getattr(words, "depth", 0) + 1
    return out


def brace_range(inner):
    """{1..3} / {a..c} / {1..9..2} of a bash brace as its items, or None when it is not a range."""
    m = re.fullmatch(r"(-?\d+)\.\.(-?\d+)(?:\.\.(-?\d+))?", inner) or \
        re.fullmatch(r"([A-Za-z])\.\.([A-Za-z])(?:\.\.(-?\d+))?", inner)
    if not m:
        return None
    digits = m.group(1)[-1:].isdigit()
    a, b = (int(m.group(1)), int(m.group(2))) if digits else (ord(m.group(1)), ord(m.group(2)))
    step = abs(int(m.group(3) or 1)) or 1
    if abs(b - a) // step + 1 > 64:
        raise OverflowError
    return [str(x) if digits else chr(x) for x in (range(a, b + 1, step) if a <= b else range(a, b - 1, -step))]


def brace_items(text, limit):
    start = text.find(BRACE_OPEN)
    if start < 0:
        return [text]
    depth, commas, end = 0, [], None
    for k in range(start, len(text)):
        if text[k] == BRACE_OPEN:
            depth += 1
        elif text[k] == BRACE_CLOSE:
            depth -= 1
            if depth == 0:
                end = k
                break
        elif text[k] == BRACE_COMMA and depth == 1:
            commas.append(k)
    if end is None:  # no closing brace: the { is a character
        return [text[:start] + "{" + tail for tail in brace_items(text[start + 1:], limit)]
    inner, suffix = text[start + 1:end], brace_items(text[end + 1:], limit)
    if commas:
        cuts = [start] + commas + [end]
        middles = [x for n in range(len(cuts) - 1) for x in brace_items(text[cuts[n] + 1:cuts[n + 1]], limit)]
    else:
        middles = brace_range(inner)
        if middles is None:  # {x}, {}: no list, the braces stay
            middles = ["{" + x + "}" for x in brace_items(inner, limit)]
    out = [text[:start] + mid + tail for mid in middles for tail in suffix]
    if len(out) > limit:
        raise OverflowError
    return out


def brace_expand(text, limit=64):
    """5.0.0 KI-212: bash brace expansion of one word (marks from parse_seps): a{b,c}d -> abd acd, x{1..3} -> x1 x2 x3,
    nested lists too; a brace without a comma or a range stays as written ({}, stash@{0}); more than limit words ->
    the word as written."""
    try:
        return brace_items(text, limit)
    except OverflowError:
        return [text]


def ref_alts(piece, values, limit=64):
    """The texts a word with $NAME marks may become: each name set earlier on the line put in (every value of a for
    list), an unknown name kept as written; an unquoted bash $NAME with a value is split at blanks."""
    combos, pos = [("", False)], 0
    for m in REF.finditer(piece):
        known = values.get(m.group(3))
        options = known if known else [m.group(2)]
        split = m.group(1) == REF_BARE and bool(known)
        combos = [(text + piece[pos:m.start()] + o, cut or split) for text, cut in combos for o in options][:limit]
        pos = m.end()
    out = []
    for text, cut in combos:
        text += piece[pos:]
        out += text.split() if cut else [text]
    return out[:limit]


def expand_word(text, quoted, values, shell):
    """5.0.0 KI-212: the Word(s) one word of parse_seps stands for: a bash brace list gives one word per item (as bash
    runs it: {cat,x} is cat x); $NAME / ${NAME} keep their text and get alts (ref_alts); a PowerShell a,b gets alts a
    and b."""
    dynamic = DYN in text
    text = text.replace(DYN, "")
    pieces = brace_expand(text) if shell == "bash" and BRACE_OPEN in text else [text]
    out = []
    for piece in pieces:
        piece = piece.translate(BRACE_TEXT)
        bare = REF.sub(lambda m: m.group(2), piece.replace(ESCAPED, "")) if ESCAPED in piece else None
        piece = piece.replace(ESCAPED, "\\")
        word = Word(REF.sub(lambda m: m.group(2), piece).replace(PS_COMMA, ","))
        word.quoted, word.dynamic, word.bare = quoted, dynamic, bare
        word.unknown = dynamic or any(m.group(3) in values and values[m.group(3)] is None for m in REF.finditer(piece))
        if REF.search(piece) or PS_COMMA in piece:
            alts = ref_alts(piece, values)
            if shell == "powershell":
                alts = [part for alt in alts for part in alt.split(PS_COMMA)]
            if alts != [str(word)]:
                word.alts = tuple(alts)
        out.append(word)
    return out


def set_values(words, values, shell, cut=False):
    """5.0.0 KI-212: note the names a finished command sets for the rest of the line: bash NAME=value (also after
    export / declare / local / readonly), for NAME in WORDS, read NAME (unknown); PowerShell $name = 'quoted value',
    5.0.0 KI-220: also foreach ($name in 'a', 'b') (a quoted list, or a name set to one; else unknown).
    A value made at run time ($(...), a command, +=) is unknown (None); cut: the command ended at $( or (, so its
    last value comes from there."""
    if shell == "powershell":
        m = PS_SET.fullmatch(words[0]) if words else None
        if not m:
            return
        key = (m.group(1) or m.group(2)).lower()
        if m.group(3) is None and len(words) >= 2 and words[1].lower() == "in":  # 5.0.0 KI-220: foreach ($f in 'a', 'b')
            items = words[2:]
            listed = bool(items) and all((w.quoted or w.alts) and not w.unknown for w in items)
            values[key] = [a for w in items for a in (w.alts or [str(w)]) if a] if listed else None
        elif m.group(3) is not None and len(words) == 1:
            values[key] = None if words[0].unknown or not words[0].quoted else [m.group(3)]
        elif len(words) >= 2 and words[1] in ("=", "+=", "-=", "*=", "/=", "??="):
            value = words[2] if len(words) == 3 and words[1] == "=" else None
            values[key] = list(value.alts or [str(value)]) if value is not None and value.quoted and not value.unknown else None
        return
    if shell != "bash":
        return
    words = list(words)
    while words and words[0] in KEYWORD_HEADS:
        words = words[1:]
    if words and words[0] in ("export", "declare", "local", "readonly", "typeset"):
        words = [w for w in words[1:] if not w.startswith("-")]
        if not words:
            return
    if words and words[0] == "for":
        if len(words) > 1 and BASH_NAME.fullmatch(words[1]):
            listed = len(words) > 2 and words[2] == "in" and not cut and not any(w.unknown for w in words[3:])
            values[str(words[1])] = [a for w in words[3:] for a in (w.alts or [str(w)])] if listed else None
        return
    if words and words[0] == "read":
        for w in words[1:]:
            if BASH_NAME.fullmatch(w):
                values[str(w)] = None
        return
    if words and all(re.fullmatch(r"[A-Za-z_]\w*=.*", w, re.S) for w in words):
        for k, w in enumerate(words):
            name = w.split("=", 1)[0]
            unknown = w.unknown or cut and k == len(words) - 1
            # 5.0.0 KI-220: an unquoted $X with blanks splits into more alts (X="a b"; f=$X): a piece without = is a value
            values[name] = None if unknown else [a.split("=", 1)[1] if "=" in a else a for a in (w.alts or [str(w)])]


def ref_at(command, i, shell, quoted):
    """5.0.0 KI-212: (text for the word, index after it, the $(...) scripts in it) for a $NAME / ${...} at i, else None.
    Bash: $NAME and ${NAME} are names (marks); any other ${...} is kept as written, a $(...) in it still runs.
    PowerShell: $name, $scope:name, ${name}. $( is not a name. 5.0.0 KI-220: bash $0..$9, ${N}, $@ and $* are names
    too (bash -c SCRIPT NAME ARGS sets them: run_values)."""
    if shell not in ("bash", "powershell") or command[i] != "$":
        return None
    kind = REF_BARE if shell == "bash" and not quoted else REF_QUOTED
    if command.startswith("${", i):
        depth, j = 0, i + 1
        while j < len(command):
            depth += {"{": 1, "}": -1}.get(command[j], 0)
            if depth == 0:
                break
            j += 1
        if j >= len(command):
            return None
        inner = command[i + 2:j]
        if shell == "powershell":
            return kind + command[i:j + 1] + REF_MID + inner.lower() + REF_END, j + 1, ()
        if BASH_NAME.fullmatch(inner) or re.fullmatch(r"\d+|[@*]", inner):
            return kind + command[i:j + 1] + REF_MID + inner + REF_END, j + 1, ()
        return command[i:j + 1], j + 1, substitutions(inner)
    m = (BASH_NAME if shell == "bash" else PS_NAME).match(command, i + 1)
    if not m and shell == "bash" and command[i + 1:i + 2] and command[i + 1] in "0123456789@*":
        key = command[i + 1]
        return kind + "$" + key + REF_MID + key + REF_END, i + 2, ()
    if not m:
        return None
    key = m.group(0) if shell == "bash" else m.group(0).lower()
    return kind + "$" + m.group(0) + REF_MID + key + REF_END, m.end(), ()


# 5.0.0 KI-220: bash $'...' escapes (\xHH, \uHHHH, \UHHHHHHHH and \NNN octal: ANSI_C_CODE)
ANSI_C = {"n": "\n", "t": "\t", "r": "\r", "a": "\a", "b": "\b", "e": "\x1b", "E": "\x1b", "f": "\f", "v": "\v",
          "\\": "\\", "'": "'", '"': '"', "?": "?"}
ANSI_C_CODE = re.compile(r"x([0-9A-Fa-f]{1,2})|u([0-9A-Fa-f]{1,4})|U([0-9A-Fa-f]{1,8})|([0-7]{1,3})")
MARKS = BRACE_OPEN + BRACE_COMMA + BRACE_CLOSE + REF_BARE + REF_QUOTED + REF_MID + REF_END + DYN + PS_COMMA + ESCAPED


def ansi_c(command, i):
    """5.0.0 KI-220: (the text, index past it) of a bash $'...' at i, its escapes read as bash reads them:
    $'\\x2eenv' is .env. A mark parse_seps uses never comes out of it."""
    out, j = [], i + 2
    while j < len(command) and command[j] != "'":
        if command[j] == "\\" and j + 1 < len(command):
            code = ANSI_C_CODE.match(command, j + 1)
            if command[j + 1] in ANSI_C:
                out.append(ANSI_C[command[j + 1]])
                j += 2
                continue
            if code:
                value = int(next(g for g in code.groups() if g is not None), 8 if code.group(4) else 16)
                out.append(chr(value) if value < 0x110000 else "")
                j = code.end()
                continue
        out.append(command[j])
        j += 1
    return "".join(ch for ch in "".join(out) if ch not in MARKS), j + 1


IFS_HERE = re.compile(r"\$(?:IFS(?!\w)|\{IFS(?:(?:[%#/]|:(?![-+=?]))[^{}]*)?\})", re.A)


def parse_seps(command, shell="bash", values=None, top=None):
    """5.0.0 KI-212: (separator before, words) of each simple command of a shell line, cut the way the shell cuts it:
    quotes and escapes; ${HOME} and stash@{0} are one word and a bash {a,b} list gives a word per item, while { and }
    standing alone group commands; $NAME / ${NAME} keep their text and get alts from names set earlier on the line
    (values, kept per line); a PowerShell a,b gets alts. Also the commands inside a "$(...)" / `...` in double quotes
    (separator before: $(). In Bash a here-document body is not a command (strip_heredocs).
    5.0.0 KI-220: in Bash an unquoted $(...) / `...` is part of its word too (cat $(echo x) .env is one cat): its
    commands come first (as Nested, separator before: $(), and the word gets the text it prints when static_output
    can tell it, else it is unknown; $'...' is read with its escapes, $"..." as "...". top: a list that gets only
    this line's own commands (not those inside its $(...))."""
    quotes, esc = SHELLS[shell]
    if shell == "bash":
        command = strip_heredocs(command)
    elif shell == "powershell":
        command = ps_text(command)
    separators = SEPARATORS + ("`",) if shell == "bash" else SEPARATORS
    values = {} if values is None else values
    commands, words = [], []
    st = {"word": None, "quoted": False, "depth": 0, "before": "", "plain": 0}

    def add(part):
        st["word"] = (st["word"] or "") + part

    def end_word():
        if st["word"] is not None:
            made = expand_word(st["word"], st["quoted"], values, shell)
            for word in made if st["plain"] else ():
                word.plain = not word.unknown and str(word).count("$") == st["plain"]
            words.extend(made)
        st["word"], st["quoted"], st["depth"], st["plain"] = None, False, 0, 0

    def end_command(sep):
        end_word()
        if words:
            set_values(words, values, shell, sep in ("$(", "`", "("))
            commands.append((st["before"], list(words)))
            if top is not None:
                top.append(commands[-1])
            st["before"] = sep
        elif sep not in ("(", "{", "$("):
            st["before"] = sep
        words.clear()

    def inner_commands(script):
        found = parse_seps(script, shell, values)
        commands.extend(("$(" if k == 0 else b, nested(w)) for k, (b, w) in enumerate(found))

    def substitution(script, kind, text):
        """5.0.0 KI-220: a bash $(...) / `...` in a word: its commands join the line (Nested); the word gets what it
        prints when static_output can tell it (a $(N) name in values; it splits at blanks when unquoted), else the
        DYN mark (unknown); text: the $(...) as written (the word's own text). Names it sets stay inside it."""
        own = []
        found = parse_seps(script, shell, dict(values), own)
        commands.extend(("$(" if k == 0 else b, nested(w)) for k, (b, w) in enumerate(found))
        out = static_output(own, shell)
        if out is None:
            return DYN
        key = f"$({sum(1 for k in values if k.startswith('$('))})"
        values[key] = out
        return kind + text + REF_MID + key + REF_END

    quote, i = None, 0
    while i < len(command):
        c, nxt = command[i], command[i + 1:i + 2]
        if quote == "'":
            if c == "'":
                quote = None
            else:
                add(c)
                st["plain"] += c == "$"
        elif quote:
            ref = ref_at(command, i, shell, True) if c == "$" and not command.startswith("$(", i) else None
            if c == '"':
                quote = None
            elif c == esc and nxt in ('"', esc, "`", "$"):
                add(nxt)
                st["plain"] += nxt == "$"
                i += 1
            elif shell != "cmd" and (c == "`" and shell == "bash" or command.startswith("$(", i)):
                end = matching_end(command, i + (c == "$"))
                if shell == "bash":
                    add(substitution(command[i + 2 - (c == "`"):end - 1], REF_QUOTED, command[i:end]))
                else:
                    inner_commands(command[i + 2:end - 1])
                    add(DYN)
                i = end
                continue
            elif ref:
                add(ref[0])
                for script in ref[2]:
                    inner_commands(script)
                i = ref[1]
                continue
            else:
                add(c)
        elif c in quotes:
            quote, st["quoted"] = c, True
            add("")
        elif shell == "bash" and c == esc and re.match(r"\r?\n", command[i + 1:i + 3]):
            i += 2 + (nxt == "\r")  # 6.2.0 (KI-674): the line goes on, also in the middle of a word
            continue
        elif c == esc and nxt and (shell != "bash" or nxt in " \t'\"\\" or nxt in "".join(separators)):
            add(nxt)
            i += 1
        elif shell == "bash" and c == esc and nxt:
            add(ESCAPED)
        elif shell == "bash" and (c == "`" or command.startswith("$(", i) and not command.startswith("$((", i)):
            end = matching_end(command, i + (c == "$"))
            add(substitution(command[i + 2 - (c == "`"):end - 1], REF_BARE, command[i:end]))
            i = end
            continue
        elif shell == "powershell" and words and st["word"] is None and (c == "(" or command.startswith("$(", i)):
            # 5.0.0 KI-220: Get-Content $(Get-Item x) / (Get-Item x): the argument is what the inner command gives,
            # known only when it runs (an unknown word); the inner command follows as before
            add(DYN)
            end_command("$(" if c == "$" else "(")
            i += 1 + (c == "$")
            continue
        elif shell == "bash" and c == "$" and nxt == "'":
            text, i = ansi_c(command, i)
            st["quoted"] = True
            add(text)
            continue
        elif shell == "bash" and c == "$" and nxt == '"':  # $"..." is "..." (a translated string)
            i += 1
            continue
        elif shell == "bash" and c == "$" and IFS_HERE.match(command, i) and not re.match(r"\w+\+?=", st["word"] or ""):
            end_word()  # 6.1.0 (KI-517): rm${IFS}-rf is two words; in NAME=$IFS nothing is split
            i = IFS_HERE.match(command, i).end()
            nothing = re.compile(r"\$(?:([1-9@*])|\{([1-9@*])\})").match(command, i)
            i = nothing.end() if nothing and (nothing.group(1) or nothing.group(2)) not in values else i
            continue
        elif c == "$" and not command.startswith("$(", i) and ref_at(command, i, shell, False):
            text, i, scripts = ref_at(command, i, shell, False)
            add(text)
            for script in scripts:
                inner_commands(script)
            continue
        elif shell == "bash" and c == "{" and not (st["word"] is None and nxt in ("", " ", "\t", "\r", "\n")):
            add(BRACE_OPEN)
            st["depth"] += 1
        elif shell == "bash" and c == "," and st["depth"]:
            add(BRACE_COMMA)
        elif shell == "bash" and c == "}" and st["depth"]:
            add(BRACE_CLOSE)
            st["depth"] -= 1
        elif shell == "bash" and c == "}" and not (st["word"] is None and nxt in ("", " ", "\t", "\r", "\n", ";", "&", "|", ")")):
            add("}")
        elif shell == "powershell" and c == ",":
            add(PS_COMMA)
        elif c in " \t\r":
            end_word()
        elif any(command.startswith(s, i) for s in separators):
            sep = next(s for s in separators if command.startswith(s, i))
            end_command(sep)
            i += len(sep) - 1
        else:
            add(c)
        i += 1
    end_command("")
    return commands


# 5.0.0 KI-220: the commands after a | inside a $(...) that only pick, order or drop lines of what comes in, with
# their options that take the next word as value
OUTPUT_FILTERS = {"head": {"-n", "-c", "--lines", "--bytes"}, "tail": {"-n", "-c", "--lines", "--bytes"},
                  "sort": {"-k", "-t", "-S", "-T", "--key", "--field-separator"}, "uniq": {"-f", "-s", "-w"},
                  "tac": set(), "shuf": {"-n", "--head-count"}, "cat": set(), "grep": set(), "egrep": set(),
                  "fgrep": set()}


def static_output(found, shell):
    """5.0.0 KI-220: the texts a $(...) / `...` prints when the line itself tells them (found: its own commands, as
    parse_seps' top gives them), else None. The first command: echo / printf their words, pwd ., ls / dir / find /
    realpath / readlink -f / cygpath the paths they name, dirname / basename of a written path (output_of); each
    command after it only after a | and only head / tail / sort / uniq / tac / shuf / grep / cat with no file of
    their own (those print some of the lines that come in). A wrapper, ; / &&, a word known only at run time, or
    any other command -> None."""
    if shell != "bash" or not found:
        return None
    out = None
    for k, (before, words) in enumerate(found):
        args, wrappers = strip_wrappers(words, shell)
        if not args or wrappers or any(getattr(w, "unknown", False) or redirect_word(w) and not w.quoted for w in args):
            return None
        name, rest = command_name(args[0]), args[1:]
        if k == 0:
            out = output_of(name, rest)
            if out is None:
                return None
        elif before != "|" or name not in OUTPUT_FILTERS or filter_files(name, rest):
            return None
    return out


def output_of(name, rest):
    if name == "echo":
        while rest and re.fullmatch(r"-[neE]+", rest[0]):
            rest = rest[1:]
        combos = [[]]
        for w in rest:
            combos = [c + [a] for c in combos for a in word_alts(w)][:64]
        return [" ".join(c) for c in combos]
    if name == "printf":
        return printf_output([str(w) for w in rest]) if all(len(word_alts(w)) == 1 for w in rest) else None
    if name == "pwd":
        return ["."]
    if name == "readlink" and not any(re.fullmatch(r"-[a-z]*[fem][a-z]*|--canonicalize\S*", w) for w in rest):
        return None  # readlink LINK prints where the link points
    if name in ("ls", "dir", "find", "realpath", "readlink", "cygpath"):
        paths = find_paths(rest) if name == "find" else [a for w in path_words(name, rest) for a in word_alts(w)]
        return paths or None
    if name in ("dirname", "basename"):
        words = [a for w in rest if not w.startswith("-") for a in word_alts(w)]
        if not words:
            return None
        if name == "dirname":
            return [posixpath.dirname(w.replace("\\", "/").rstrip("/")) or "." for w in words]
        suffix = next((rest[k + 1] for k, w in enumerate(rest[:-1]) if w == "-s"), None)
        if suffix is None and not any(w in ("-a", "--multiple") for w in rest) and len(words) == 2:
            words, suffix = words[:1], words[1]
        names = [posixpath.basename(w.replace("\\", "/").rstrip("/")) for w in words]
        return [n[:-len(suffix)] if suffix and n.endswith(suffix) and n != suffix else n for n in names]
    return None


def printf_output(words):
    """5.0.0 KI-220: what printf FORMAT ARGS prints when FORMAT has only %s / %b / %% (the format again for the
    ARGS left over, as printf does); \\n \\t \\r \\\\ read; any other % or -v -> None."""
    if not words or words[0] in ("-v", "--"):
        return None
    pieces = re.split(r"(%%|%s|%b)", words[0])
    if any("%" in p for p in pieces if p not in ("%%", "%s", "%b")):
        return None
    args, slots, texts = list(words[1:]), sum(p in ("%s", "%b") for p in pieces), []
    while True:
        texts.append("".join((args.pop(0) if args else "") if p in ("%s", "%b") else "%" if p == "%%" else p
                             for p in pieces))
        if not slots or not args:
            break
    return [re.sub(r"\\([ntr\\])", lambda m: {"n": "\n", "t": "\t", "r": "\r", "\\": "\\"}[m.group(1)], "".join(texts))]


def filter_files(name, rest):
    """5.0.0 KI-220: True when a command after a | in a $(...) names a file of its own (so it does not only filter)."""
    if name in ("grep", "egrep", "fgrep"):
        return bool(path_words(name, rest))
    i = 0
    while i < len(rest):
        if rest[i].startswith("-") and len(rest[i]) > 1:
            i += 2 if rest[i] in OUTPUT_FILTERS[name] else 1
            continue
        return True
    return False


def parse(command, shell="bash"):
    """Simple commands of a shell line as word lists; also the commands inside $(...) / `...` in double quotes.
    In Bash a here-document body is not a command (strip_heredocs). 5.0.0 KI-212: parse_seps without the separators."""
    return [words for _, words in parse_seps(command, shell)]


@functools.lru_cache(maxsize=1)
def consent_command():
    """[file, fixed word, ...] when a platform names its own command for consent.py (variant_info.py), else None."""
    if not (pathlib.Path(__file__).resolve().parent.parent / "adapters").is_dir():
        return None
    spec = importlib.util.spec_from_file_location("dw_variant_info", pathlib.Path(__file__).with_name("variant_info.py"))
    module = importlib.util.module_from_spec(spec)
    try:
        spec.loader.exec_module(module)
        return module.consent_command()
    except (OSError, ValueError):  # consent.py says what is wrong with the field
        return None


def ours(text):
    """A text of this file with the name of the command that records a yes on this platform. Never for text that is the user's or a command's."""
    own = consent_command()
    return re.sub(r"(?:tools/)?\bconsent\.py\b", lambda _: " ".join([pathlib.Path(own[0]).name, *own[1:]]), text) if own else text


def only_lists(args):
    """6.0.0 (KI-475): does git clean with these words only list what it would delete? Read as git reads them (-nd, -ndX, --dry): the last of
    --dry-run and --no-dry-run counts, what stands after -e is a pattern (-e -n deletes) and after -- a path."""
    dry, i = False, 0
    while i < len(args) and args[i] != "--":
        word = str(args[i])
        if word.startswith("--"):
            if len(word) > 2 and "--dry-run".startswith(word):
                dry = True
            elif NO_DRY(word):
                dry = False
            elif len(word) > 2 and "--exclude".startswith(word):
                i += 1
        elif word.startswith("-"):
            letters, pattern, value = word[1:].partition("e")
            dry = dry or "n" in letters
            i += bool(pattern and not value)
        i += 1
    return dry


NO_DRY = lambda word: len(word) > 5 and "--no-dry-run".startswith(word)  # noqa: E731


def subtree_push(sub, args):
    """KI-589: `git subtree push` sends a part of the repository to a remote: a push like any other."""
    words = [a for a in args if not a.startswith("-")]
    return sub == "subtree" and (words[:1] == ["push"] or "push" in words and bool({"-P", "--prefix"} & set(args)))


def git_reason(args):
    sub, rest = git_split(args)
    if sub == "push" or subtree_push(sub, rest):
        return ours("推送要使用者同意（docs/08）：先問他推到哪個遠端、哪個分支；他同意後登記（tools/consent.py grant），再跑 `git push REMOTE BRANCH`")
    if sub == "reset" and "--hard" in rest:
        return "git reset --hard 會丟掉還沒提交的修改（docs/08）。Allowed: 先做一個暫存提交，或 git restore 寫出檔名"
    if sub == "clean" and not only_lists(rest):
        return "git clean 會刪掉沒追蹤的檔（docs/08）。Allowed: git clean -n 看清單，自己做的檔寫出名字刪"
    if sub == "stash":
        action = rest[0] if rest else ""
        if action in ("", "pop", "drop", "clear", "save") or action.startswith("-"):
            # no <...> in messages: a report quoting one must still pass gate_check
            return "git stash 沒有名字，會拿到別人的（docs/08）。Allowed: git stash push -u -m MARK，拿回來用 git stash apply SHA"
        if action == "push" and not any(a in ("-m", "--message") or a.startswith("--message=") for a in rest):
            return "git stash push 要加 -m 一個不重複的名字（docs/08）"
    if sub == "worktree" and rest[:1] in (["remove"], ["prune"]):
        return ours("刪工作樹要使用者同意（docs/08）。Allowed: 用資料夾名問他；同意後登記（tools/consent.py grant），再跑 `git worktree remove PATH`")
    if sub == "branch" and {"-d", "-D", "--delete"} & set(rest):
        return ours("刪分支要使用者同意（docs/08）。Allowed: 問他「刪本機分支 NAME？」（完整名字）；同意後登記（tools/consent.py grant），再跑 `git branch -d NAME`（還沒合併用 -D）")
    if sub in ("filter-branch", "filter-repo") and not {"--analyze", "--dry-run", "--help", "-h"} & set(rest):
        return "git filter-branch、filter-repo 會改寫歷史，拿掉的內容就沒了（docs/08）。Allowed: 用新的提交拿掉內容；已經公開的密碼要換掉，回報總監"
    # 5.0.0 (KI-164): git tag -d / -f is rule G53 in guard_rules.json (ask), not a built-in deny
    return None


def kills_by_name(name, args):
    low = [a.lower() for a in args]
    if name in ("pkill", "killall"):
        return True
    if name == "taskkill":
        return any(a in ("/im", "-im", "/fi", "-fi") for a in low)
    if name in ("stop-process", "spps"):  # only an explicit id is allowed; a piped Get-Process is by name
        return not any(a == "-id" or a.startswith("-id:") or re.fullmatch(r"[\d,]+", a) for a in low)
    if name == "kill":  # PowerShell alias of Stop-Process; bash kill takes PIDs
        return any(len(a) > 2 and ("-name".startswith(a) or "-processname".startswith(a)) for a in low)
    return False


def started(args):
    """6.1.0 (KI-517): (what Start-Process FILE -ArgumentList 'a','b' runs, its shell), or None: no program is named. PowerShell joins the list
    with blanks and hands it on, so the text of powershell -Command, cmd /c and bash -c is read as when it is written alone."""
    named, loose, i = {}, [], 0

    def value_at(k):
        """([each text of a list that starts at word k], the last word of it): 'a','b' is one word, 'a', 'b' are two."""
        parts, more = [], True
        while more and k < len(args):
            one = [str(t) for t in getattr(args[k], "alts", ()) or [args[k]]]
            more = str(args[k]).endswith(",") or k + 1 < len(args) and str(args[k + 1]).startswith(",")
            parts += [t.strip(",") if t.strip(",") else "" for t in one]
            k += 1
        return [p for p in parts if p], k - 1
    while i < len(args):
        option = re.fullmatch(r"-([A-Za-z]+)(?::(.*))?", args[i], re.S) if not getattr(args[i], "quoted", False) else None
        if option:
            key = option.group(1).lower()
            if len(key) > 1 and any(o.startswith(key) for o in ("wait", "passthru", "nonewwindow", "usenewenvironment", "loaduserprofile")):
                i += 1
                continue
            kind = "file" if "filepath".startswith(key) or key == "literalpath" else "args" if "argumentlist".startswith(key) or key == "args" else "other"
            value, i = ([option.group(2)], i) if option.group(2) is not None else value_at(i + 1)
            named.setdefault(kind, value)
        else:
            value, i = value_at(i)
            loose.append(value)
        i += 1
    file = " ".join(named["file"] if "file" in named else loose.pop(0) if loose else [])
    text = " ".join(named["args"] if "args" in named else loose[0] if loose else [])
    if not file:
        return None
    program = command_name(file)
    if program in ("powershell", "pwsh"):
        found = powershell_run(text.split())
        return None if found is None else (f"powershell {text}", "cmd") if found[1] is None else (found[1], "powershell")
    if program == "cmd" or program in SHELL_NAMES:
        words = [w for ws in parse(text, "cmd") for w in ws] if program != "cmd" else text.split()
        return string_run(program, words)
    return f"{quote_blank(file)} {text}".strip(), "cmd"


def string_run(name, args):
    """The command string a wrapper executes and its shell, or None."""
    low = [a.lower() for a in args]
    if name in ("bash", "sh", "zsh", "dash", "ksh"):
        flag = next((k for k, a in enumerate(args) if re.fullmatch(r"-[a-z]*c[a-z]*", a)), None)
        return None if flag is None or flag + 1 >= len(args) else (args[flag + 1], "bash")
    if name == "cmd":
        flag = next((k for k, a in enumerate(low) if a in ("/c", "/k", "/r", "//c", "//k", "//r")), None)  # Git Bash hands //c on as /c
        return None if flag is None else (" ".join(args[flag + 1:]), "cmd")
    if name in ("powershell", "pwsh"):
        found = powershell_run(args)
        return None if found is None or found[1] is None else (found[1], "powershell")
    if name == "eval":
        return " ".join(args), "bash"
    if name in ("start-process", "saps") or name == "start" and getattr(args, "ps", False):
        return started(args)
    if name in ("invoke-expression", "iex"):
        return " ".join(a for a in args if not (len(a) > 1 and "-command".startswith(a.lower()))), "powershell"
    return None


SHELL_KEYWORDS = {"if", "then", "else", "elif", "do", "while", "until", "!", "eval"}
# 5.0.0 (KI-054, KI-055): a word in command-name position whose text is only known when it runs
DYNAMIC_HEAD = re.compile(r"""^"?(?:\$\((?!\()|`|\$'|\$\{?[0-9@*])""")
CALL_WORDS = {"&", ".", "iex", "invoke-expression"}


def dynamic_exec(command, shell="bash"):
    """5.0.0 (KI-054, KI-055, WO-410-30): the part of a shell line that runs a command built at run time, or None.
    Bash: `$(...)`, backticks, `$'...'`, `$1`..`$9`, `$@`, `$*` where a command name goes (also after eval).
    PowerShell: `&` / `.` / iex / Invoke-Expression followed by `(...)`, a `$variable`, a "string with $", or with
    nothing (iex reading the pipe). The hook cannot see such a command, so every check after it would be blind.
    `echo "$(date)"`, `git commit -m "$(cat m.txt)"`, `x=$(pwd)`, `iex 'Get-Date'` and `& 'Git Portable/bin/git.exe'` pass."""
    if shell not in ("bash", "powershell"):
        return None
    if shell == "bash":
        command = strip_heredocs(command)
    esc, seps = ("\\", ";&|\n(){}") if shell == "bash" else ("`", ";|\n(){}")
    state = {"start": True, "call": None}

    def word(raw):
        if not state["start"]:
            return None
        if shell == "bash":
            if DYNAMIC_HEAD.match(raw):
                return raw
            state["start"] = bool(re.fullmatch(r"\w+=.*", raw, re.S)) or raw in WRAPPERS or raw in SHELL_KEYWORDS
            return None
        if state["call"]:
            call, state["start"], state["call"] = state["call"], False, None
            if call in ("&", ".") and PS_VAR.fullmatch(raw):
                return None  # 5.0.0 C2A (C1A ruling 6): & $name is resolve_names' (set on the line -> checked, else ask)
            return raw if raw[:1] in ("$", "(") or raw[:1] == '"' and "$" in raw else None
        if raw.lower() in CALL_WORDS:
            state["call"] = raw
        else:
            state["start"] = False
        return None

    quote, begin, i = None, None, 0
    while i < len(command):
        c = command[i]
        if quote == "'":
            quote = None if c == "'" else quote
            i += 1
            continue
        if c == esc and i + 1 < len(command):
            begin = i if begin is None else begin
            i += 2
            continue
        if shell == "bash" and (c == "`" or command.startswith("$(", i) and not command.startswith("$((", i)):
            begin = i if begin is None else begin
            end = matching_end(command, i + (c == "$"))
            inner = dynamic_exec(command[i + 2 - (c == "`"):end - 1], shell)
            if inner:
                return inner
            i = end
            continue
        if command.startswith("${", i):  # ${1}, ${name}: one word, its braces are not a group
            begin = i if begin is None else begin
            close = command.find("}", i)
            i = len(command) if close < 0 else close + 1
            continue
        if quote == '"':
            quote = None if c == '"' else quote
            i += 1
            continue
        if c in "'\"":
            begin, quote = (i if begin is None else begin), c
        elif c in " \t\r" or c in seps:
            if begin is not None:
                hit = word(command[begin:i])
                begin = None
                if hit:
                    return hit
            if c in seps:
                if state["call"]:
                    return f"{state['call']} {c.strip() or '(end)'}"
                state["start"] = True
        else:
            begin = i if begin is None else begin
        i += 1
    hit = word(command[begin:]) if begin is not None else None
    return hit or (f"{state['call']} (nothing after it)" if state["call"] else None)


# 5.0.0 C2A (C1A ruling 6): $NAME as the command. Set earlier on the same line (PY=python; $PY ...) or a known
# interpreter variable ($PYTHON, $env:GIT): the name is put in and every rule checks the real command. Otherwise
# the hook asks (not deny): the value comes from outside the line and may well be harmless.
PS_VAR = re.compile(r"\$(?:env:)?\{?([A-Za-z_]\w*)\}?", re.I)
KNOWN_INTERPRETERS = (
    (re.compile(r"(?i)py(?:thon)?\d*(?:_?(?:exe|bin|cmd|path))?"), "python"),
    (re.compile(r"(?i)(node|npm|npx|git|bash|sh|pwsh|powershell|uv|java|ruby|perl|make|cmake|cargo|go|dotnet|blender|"
                r"unity)(?:_?(?:exe|bin|cmd|path))?"), None),
)
BASH_ASSIGN = re.compile(r"\s*(?:(?:export|readonly|local)\s+|declare\s+(?:-\w+\s+)*)?([A-Za-z_]\w*)="
                         r"('[^']*'|\"[^\"`]*\"|[^\s'\"$`;&|()]*)\s*", re.S)  # "...$X..." is bash_value's
PS_ASSIGN = re.compile(r"\s*\$(?:env:)?([A-Za-z_]\w*)\s*=\s*('[^']*'|\"[^\"$`]*\")\s*", re.I | re.S)  # quoted only:
# PowerShell runs a bare word ($x = Get-Thing), so its value is not a name
ANY_ASSIGN = {"bash": re.compile(r"\s*(?:(?:export|readonly|local|declare)\s+(?:-\w+\s+)*)?([A-Za-z_]\w*)="),
              "powershell": re.compile(r"\s*\$(?:env:)?([A-Za-z_]\w*)\s*=(?!=)", re.I)}
BASH_INNER_VAR = re.compile(r"\$(?:\{([A-Za-z_]\w*)\}|([A-Za-z_]\w*))")
SAFE_WORD = re.compile(r"[\w@%+=:,./~\\-]+")
BASH_VAR_HEAD = re.compile(r"(\s*(?:[A-Za-z_]\w*=\S*\s+)*)(\"?\$\{?([A-Za-z_]\w*)\}?\"?)(?=\s|$)", re.S)
NAMES_HEAD = re.compile(r"\s*(?:[A-Za-z_]\w*=\S*\s+)*(\"?(?:\$(?:\{[A-Za-z_]\w*\}|[A-Za-z_]\w*)){2,}\"?)(?=\s|$)", re.S)
PS_VAR_HEAD = re.compile(r"(\s*[&.]\s*)(\"?\$(?:env:)?\{?([A-Za-z_]\w*)\}?\"?)(?=\s|$)", re.I | re.S)


def top_segments(command, shell="bash"):
    """(separator before, text) of each top-level piece of a line, split at ; && || | & and new lines (bash also
    ( ) { }) outside quotes, $(...), ${...} and backticks. PowerShell's & is its call operator, not a separator."""
    seps = ("&&", "||", ";", "|", "&", "\n", "(", ")", "{", "}") if shell == "bash" else ("&&", "||", ";", "|", "\n")
    esc = "\\" if shell == "bash" else "`"
    out, start, before, quote, i = [], 0, "", None, 0
    while i < len(command):
        c = command[i]
        if quote:
            i += 2 if c == esc and quote == '"' else 1
            quote = None if c == quote else quote
            continue
        if c == esc:
            i += 2
            continue
        if shell == "powershell" and c in "@#<":  # 5.1.0 (KI-296): a here-string and a comment stay in their piece
            here = ps_here_end(command, i)
            i = here[1] if here else ps_comment_end(command, i) or i + 1
            continue
        if c in "'\"":
            quote, i = c, i + 1
            continue
        if c == "`" and shell == "bash" or command.startswith("$(", i) or shell == "powershell" and c == "(":
            i = matching_end(command, i + (c == "$"))
            continue
        if command.startswith("${", i):
            close = command.find("}", i)
            i = len(command) if close < 0 else close + 1
            continue
        sep = next((s for s in seps if command.startswith(s, i)), None)
        if sep:
            out.append((before, command[start:i]))
            before, start, i = sep, i + len(sep), i + len(sep)
            continue
        i += 1
    out.append((before, command[start:]))
    return out


def known_interpreter(name):
    for pattern, value in KNOWN_INTERPRETERS:
        m = pattern.fullmatch(name)
        if m:
            return value or m.group(1).lower()
    return None


def bash_value(raw, values):
    """The text a bash assignment value stands for, or None when it is only known at run time. 'x' and plain words
    as written; "..." with $NAME / ${NAME} put in from names set earlier on the line (5.0.0 C2A: G="python $D/x.py"),
    None when it uses any other expansion."""
    if raw[:1] == "'":
        return raw[1:-1]
    if raw[:1] != '"':
        return raw
    inner = raw[1:-1]
    unknown = []

    def put(m):
        value = values.get(m.group(1) or m.group(2))
        unknown.extend([] if value is not None else [m.group(0)])
        return value or ""
    inner = BASH_INNER_VAR.sub(put, inner)
    return None if unknown or "$" in inner else inner


def bash_words(value, quoted_head):
    """value as bash runs it at the head of a command: one word when the head is "$NAME", else split at blanks
    (word splitting; G="rm -rf x"; $G runs rm). Each word is quoted unless plain, so no character in it becomes
    shell syntax for the rules."""
    words = [value] if quoted_head else value.split()
    return " ".join(w if SAFE_WORD.fullmatch(w) else "'" + w.replace("'", "'\\''") + "'" for w in words) or "''"


def resolve_names(command, shell="bash"):
    """(the line with each $NAME command name put in, the first name it could not put in or None). A name counts
    when the same line set it before (NAME=value / export NAME=value; PowerShell $name = 'value' / $env:NAME = ...)
    to a plain value, or when it is a known interpreter variable. A value built at run time ($(...), $OTHER) is
    not put in."""
    if shell not in ("bash", "powershell"):
        return command, None
    assign, head = (BASH_ASSIGN, BASH_VAR_HEAD) if shell == "bash" else (PS_ASSIGN, PS_VAR_HEAD)
    fold = (lambda n: n) if shell == "bash" else str.lower
    values, pieces, missing = {}, [], None
    for before, text in top_segments(FD_DUP.sub(" ", command) if shell == "bash" else command, shell):
        h, m, any_set = head.match(text), assign.fullmatch(text), ANY_ASSIGN[shell].match(text)
        if h:
            name = h.group(3)
            value = values[fold(name)] if fold(name) in values else known_interpreter(name)
            if value is None:
                missing = missing or name
            else:
                if shell == "bash":  # 5.0.0 C2A: G="rm -rf x"; $G is rm, not one word named "rm -rf x"
                    value = bash_words(value, h.group(2)[:1] == '"')
                text = text[:h.start(2)] + value + text[h.end(2):]
        elif m:
            values[fold(m.group(1))] = bash_value(m.group(2), values) if shell == "bash" else m.group(2)
        elif any_set:
            values[fold(any_set.group(1))] = None  # set at run time ($(...), a command): unknown, even $PY
        elif shell == "bash" and NAMES_HEAD.match(text):  # 6.2.0 (KI-674): $A$B; what the line set is put in by simple_commands
            missing = missing or next((a or b for a, b in BASH_INNER_VAR.findall(NAMES_HEAD.match(text).group(1)) if values.get(a or b) is None), None)
        pieces.append(before + text)
    return "".join(pieces), missing


SHELL_NAMES = ("bash", "sh", "zsh", "dash", "ksh")
# 5.0.0 KI-241: powershell / pwsh options that take a value (their value is never an option of its own); -File ends
# the options (the rest goes to the script)
PS_VALUE_OPTS = ("executionpolicy", "workingdirectory", "windowstyle", "outputformat", "inputformat",
                 "configurationname", "configurationfile", "psconsolefile", "version", "settingsfile", "custompipename",
                 "encodedarguments")
PS_VALUE_SHORT = {"ep", "ex", "wd", "w", "o", "of", "if", "inp", "v", "ea", "config"}


def ps_option(word):
    """5.0.0 KI-241: (the long powershell.exe / pwsh option a word names, the value after a colon or None), or None for
    a word that is no option. -, -- and / start an option; -e / -ec / -en... name -EncodedCommand."""
    m = re.fullmatch(r"(?:--?|/)([A-Za-z]+)(?::(.*))?", word, re.S)
    if not m:
        return None
    key, value = m.group(1).lower(), m.group(2)
    if key in ("e", "ec") or len(key) > 1 and "encodedcommand".startswith(key):
        return "encodedcommand", value
    if "command".startswith(key):
        return "command", value
    if key in ("f", "fi") or len(key) > 2 and "file".startswith(key):
        return "file", value
    if key in PS_VALUE_SHORT or len(key) > 2 and any(o.startswith(key) for o in PS_VALUE_OPTS):
        return "value", value
    return "flag", value


def decode_encoded(value):
    """5.0.0 KI-241: the text of a -EncodedCommand value (base64 of UTF-16LE), or None when it is not that: not strict
    base64, an odd byte count, not UTF-16LE, or text with control characters (garbled)."""
    value = str(value).strip().strip("'\"")
    try:
        raw = base64.b64decode(value, validate=True)
        text = raw.decode("utf-16-le") if raw and len(raw) % 2 == 0 else None
    except (binascii.Error, ValueError, UnicodeDecodeError):
        return None
    text = text.lstrip(chr(0xFEFF)) if text else text
    if not text or any(not (c.isprintable() or c in "\t\r\n") for c in text):
        return None
    return text


def powershell_run(args):
    """5.0.0 KI-241: what a powershell / pwsh call runs from its options: ("command", text) for -Command,
    ("encoded", decoded text or None when it does not decode) for -EncodedCommand, None for neither (-File, no
    option). The first of them counts; the value of a value option is skipped."""
    k = 0
    while k < len(args):
        found = ps_option(args[k])
        if found is None:
            return None  # a script path or a command without -Command: not text this hook reads
        kind, value = found
        if kind == "command":
            return "command", " ".join(([value] if value else []) + list(args[k + 1:]))
        if kind == "encodedcommand":
            if value is not None:
                texts = [value]
            elif k + 1 < len(args):
                texts = [] if getattr(args[k + 1], "unknown", False) else word_alts(args[k + 1])
            else:
                return "encoded", ""  # no value: powershell stops with an error, nothing runs
            decoded = [decode_encoded(t) for t in texts]
            return "encoded", "\n".join(decoded) if decoded and None not in decoded else None
        if kind == "file":
            return None
        k += 2 if kind == "value" and value is None else 1
    return None


def encoded_commands(line, shell="bash"):
    """5.0.0 KI-241: the decoded text of every powershell / pwsh -EncodedCommand on a line (also inside bash -c and
    other wrappers); a value that does not decode gives nothing here (hidden_script stops it)."""
    out = []
    for name, rest in simple_commands(line, shell):
        found = powershell_run(rest) if name in ("powershell", "pwsh") else None
        if found and found[0] == "encoded" and found[1] is not None:
            out.append(found[1])
    return out


ENCODED_WAY = ("write the command in plain text (pwsh -Command \"...\") or in a script file run as pwsh -File x.ps1, so "
               "every rule reads it")


FETCHES = re.compile(r"(?i)(?<![\w-])(?:curl|wget|iwr|irm|invoke-webrequest|invoke-restmethod)(?![\w-])")
# the code a program is given is what a command in $(...) prints: bash -c "$(curl ...)", python3 -c `curl ...`, bash <<< "$(curl ...)"
FETCHED_CODE = re.compile(r"""(?:\s(?:-[a-z]*c|-e|-E|-r|-p|-pe|--eval|--print)\s+|(?<![1-9])<<<\s*)["']?(?:\$\(|`)([^;|&)`]*)""")
# programs that run what they read: {name: (options that give the code or only print something, options whose value is the next word)}
READS_CODE = {**dict.fromkeys(("bash", "sh", "zsh", "dash", "ksh", "ash", "fish", "csh", "tcsh"), (r"-[a-z]*c[a-z]*|--version|--help", ("-o", "-O", "--rcfile", "--init-file"))),
              **dict.fromkeys(("python", "py", "pypy"), (r"-[a-zA-Z]*[cmVh].*|--version|--help.*", ("-W", "-X"))),
              "node": (r"-e|-p|-pe|--eval(?:=.*)?|--print(?:=.*)?|-v|-h|--version|--help|--v8-options|--check|-c", ("-r", "--require", "--import")),
              "perl": (r"-(?:[a-zA-Z]*[eEnpv].*|c)|--version|--help", ("-I",)), "ruby": (r"-[a-zA-Z]*[envp].*|--version|--help", ("-I", "-r")),
              "php": (r"-[rfRFBlvhi].*|--version|--help", ("-d", "-c"))}


def fetches(text):
    """Does the command of this text fetch something and print it? Not one that saves it in a file."""
    words = [w for w in parse(text, "bash") if not getattr(w, "depth", 0)]
    args = strip_wrappers(words[0], "bash")[0] if words else []
    name = command_name(args[0]) if args else ""
    if not FETCHES.fullmatch(name):
        return False
    shown = re.compile(r"-|/dev/(?:stdout|fd/1)|/proc/self/fd/1|.*\$.*")
    rest, saved = [str(w) for w in args[1:]], name == "wget"
    for k, word in enumerate(rest):
        then = (rest + [""])[k + 1]
        if re.fullmatch(r"\d?>>?", word) and word[:1] != "2" or re.fullmatch(r"1?>>?[^&].*", word):
            return bool(shown.fullmatch(then if word.endswith(">") else word.lstrip("1>")))
        long = re.fullmatch(r"--output(?:-document)?(?:=(.*))?", word)
        short = re.fullmatch(r"-(?!-)[a-zA-Z]*O(.*)" if name == "wget" else r"-(?!-)[a-zA-Z#]*o(.*)", word)
        if long or short:
            saved = not shown.fullmatch((long or short).group(1) or then)
        elif name == "curl" and re.fullmatch(r"-(?!-)[a-zA-Z#]*O|--remote-name(?:-all)?", word):
            saved = True
    return not saved


def reader(name, rest):
    """(its name in READS_CODE, its words) of a program that runs what it reads, or (None, [])."""
    if name == "busybox" and rest[:1]:
        name, rest = str(rest[0]), rest[1:]
    name = re.sub(r"^(python|pypy)[\d.]+$", r"\1", name)
    return (name, no_redirects(rest)) if name in READS_CODE else (None, [])


def no_redirects(rest):
    """The words of a command without its > file and 2>&1."""
    out, skip = [], False
    for word in rest:
        if skip:
            skip = False
            continue
        sent = None if getattr(word, "quoted", False) else re.fullmatch(r"[\d&*]*(?:<<<|<>|<|&?>>?[&|]?)(.*)", str(word), re.S)
        if sent and not str(word).startswith("<<<"):
            skip = not sent.group(1)
        else:
            out.append(word)
    return out


def runs_input(name, rest):
    """Does this program run the text it gets on its input? Not with code (python -c, node -e, python -m json.tool) or a file of its own: then the
    input is data for it."""
    name, words = reader(name, rest)
    if not name or any(re.match(r"\d*<(?![<&(])", str(w)) for w in rest):  # < file: it reads that
        return False
    code, valued = READS_CODE[name]
    i = 0
    while i < len(words):
        word = str(words[i])
        if word in ("-", "/dev/stdin", "/dev/fd/0") or word.startswith("-s") and code.startswith("-[a-z]*c"):
            return True
        if re.fullmatch(code, word) or not word.startswith("-"):
            return False
        i += 2 if word in valued else 1
    return True


def runs_fetched(command, depth=0):
    """6.0.0 (KI-475): a script that comes straight from the net into something that runs it, seen by nobody: `curl ... | python3`,
    `curl ... | (bash)`, `bash <(curl ...)`, `bash -c "$(curl ...)"`. None: none. A program of its own that reads the data, and a file that is
    saved first, are something else."""
    if not FETCHES.search(command):
        return None
    pieces, piped, fetched, blank = top_segments(command, "bash"), False, False, False
    for k, (before, text) in enumerate(pieces):
        if before == "|":
            piped = fetched
        elif not (blank and before in ("(", "{", "&")):  # | (bash), | { bash; } and |& bash read the pipe too
            piped = False
        blank = not text.strip()
        words = [w for w in parse(text, "bash") if not getattr(w, "depth", 0)]
        args = strip_wrappers(words[0], "bash")[0] if words else []
        if not args:
            continue
        name, rest = command_name(args[0]), args[1:]
        if piped and runs_input(name, rest):
            return f"| {name}"
        runs, read = reader(name, rest)
        opens = re.search(r"<\s*$", text) and not re.search(r"[1-9]<\s*<\s*$", text) and (runs or name in ("source", "."))
        if opens and pieces[k + 1:k + 2] and pieces[k + 1][0] == "(" and fetches(pieces[k + 1][1]):
            names = [w for w in read if not re.match(r"\d?<", str(w))]
            script = [w for n, w in enumerate(names) if not str(w).startswith("-") and not (n and str(names[n - 1]) in READS_CODE[runs][1])] if runs else []
            fed = re.search(r"<\s*<\s*$", text)  # bash < <(...): its input, not a file it is given
            if not script and (fed or not any(re.fullmatch(r"-[a-z]*s", str(w)) for w in names)) and not (runs and any(re.fullmatch(READS_CODE[runs][0], str(w)) for w in names)):
                return f"{name} <(curl ...)"
        code = FETCHED_CODE.search(text) if runs else None
        own = code and [w for ws in parse(text[:code.start()], "bash") for w in strip_wrappers(ws, "bash")[0]][1:]  # bash x.sh -c "$(...)": words for x.sh
        if code and fetches(code.group(1)) and all(w.startswith("-") for w in own):
            return f'{name} "$(curl ...)"'
        inner = string_run(name, rest)
        found = inner and inner[1] == "bash" and depth < 8 and runs_fetched(inner[0], depth + 1)
        if found:
            return found
        fetched = piped or bool(FETCHES.fullmatch(name))
    return None


def hidden_script(command, shell="bash", depth=0):
    """5.0.0 C2A (C1A ruling 6): what keeps a script out of sight of every rule: text piped into a shell
    (`curl ... | bash`, `cat s.sh | sh -s`), eval of an expansion, powershell -EncodedCommand; also inside
    bash -c / powershell -Command strings. None when none."""
    for before, text in top_segments(command, shell):
        # 5.0.0 KI-220: the piece's own first command, not one inside its $(...)
        words = [w for w in parse(text, shell) if not getattr(w, "depth", 0)]
        args = strip_wrappers(words[0], shell)[0] if words else []  # 5.0.0 KI-212: sudo -u root bash, then bash
        if not args:
            continue
        name, rest = command_name(args[0]), args[1:]
        # 5.0.0 KI-220: a word known only when it runs (| bash $(cat flags)) may be any option; a worked-out one is its text
        flags = [a for w in rest if not getattr(w, "unknown", False) for a in word_alts(w)]
        if before == "|" and name in SHELL_NAMES and all(a.startswith("-") and not re.fullmatch(r"-[a-z]*c[a-z]*", a) for a in flags):
            return f"| {name}"
        if before == "|" and name in ("powershell", "pwsh") and "-" in rest:
            return f"| {name} -"
        if name == "eval" and shell == "bash" and any("$" in a or "`" in a for a in rest):
            return "eval of an expansion"
        if name in ("powershell", "pwsh") and powershell_run(rest) == ("encoded", None):
            return f"{name} -EncodedCommand"  # 5.0.0 KI-241: only a value that does not decode; a decoded one is checked
        inner = string_run(name, rest)
        found = inner and depth < 8 and hidden_script(*inner, depth + 1)
        if found:
            return found
    return None


def reason(command, shell="bash"):
    command = resolve_names(command, shell)[0]
    hidden = hidden_script(command, shell) or shell == "bash" and runs_fetched(command)
    if hidden and hidden.endswith("-EncodedCommand"):
        return join_allowed(f"`{hidden}` 後面的內容解不開，看不到它會跑什麼（KI-241）", ENCODED_WAY)
    if hidden:
        return f"`{hidden}` 會跑一段看不到內容的程式。Allowed: 先寫成檔案再跑那個檔（bash x.sh、python x.py、pwsh -File x.ps1）"
    hidden = dynamic_exec(command, shell)
    if hidden:
        return f"執行時才知道是哪個指令（`{hidden[:60]}`），沒辦法檢查。Allowed: 把指令直接寫出來"
    # 5.0.0 KI-212: the same commands every rule sees (after then / do / !, wrapper options, find -exec); depth 8:
    # a command a wrapper runs goes through reason itself below
    for name, rest in simple_commands(command, shell, depth=8):
        inner = string_run(name, rest)
        why = (reason(*inner) if inner
               else git_reason(rest) if name == "git"
               else "用名稱關程式會關到別人的（docs/08）。Allowed: 只關自己開的那個編號：Stop-Process -Id N"
               if kills_by_name(name, rest) else None)
        if why:
            return why
    return None


def long_path(path):
    """On Windows, the long form of the longest existing part of path (8.3 names expanded); elsewhere path."""
    if os.name != "nt":
        return path
    import ctypes
    head, tail = path, []
    while not head.exists() and head.parent != head:
        head, tail = head.parent, [head.name] + tail
    buf = ctypes.create_unicode_buffer(32768)
    if ctypes.windll.kernel32.GetLongPathNameW(str(head), buf, len(buf)):
        head = pathlib.Path(buf.value)
    return head.joinpath(*tail)


DEVICE = re.compile(r"^(?:[\\/]{2}[?.][\\/]|\\\?\?\\)(.*)$", re.S)


def plain(file_path):
    """file_path as an ordinary Windows path: no extended-length prefix, no NTFS stream names (H01). None for a device
    path that names no drive or UNC share (GLOBALROOT, a dot-device path, a volume GUID), which is not mapped (H02)."""
    if os.name != "nt":
        return file_path
    m = DEVICE.match(file_path)
    if m:
        rest = m.group(1)
        if re.match(r"[A-Za-z]:[\\/]", rest):
            file_path = rest
        elif re.match(r"UNC[\\/]", rest, re.I):
            file_path = "\\\\" + rest[4:]
        else:
            return None
    drive, tail = os.path.splitdrive(file_path)
    parts = re.split(r"([\\/]+)", tail)
    return drive + "".join(part.split(":")[0] if n % 2 == 0 else part for n, part in enumerate(parts))


def identity(path):
    """(volume serial, file id) of an existing file or folder; None when it is missing or has no id."""
    try:
        st = os.stat(path)
    except (OSError, ValueError):
        return None
    return (st.st_dev, st.st_ino) if st.st_ino else None


def same_object(target, root):
    """Whether target, by file identity, is DIRECTOR_LOG.md, a file under orders/, or lies in a folder under orders/."""
    files, folders = {identity(root / "DIRECTOR_LOG.md")}, {identity(root / "orders")}
    for here, subdirs, names in os.walk(root / "orders"):
        folders |= {identity(os.path.join(here, n)) for n in subdirs}
        files |= {identity(os.path.join(here, n)) for n in names}
    files.discard(None)
    folders.discard(None)
    if identity(target) in files:
        return True
    return any(identity(parent) in folders for parent in pathlib.Path(target).parents)


def canonical(path, cwd=None):
    path = pathlib.Path(path)
    if not path.is_absolute():
        path = pathlib.Path(cwd or os.getcwd()) / path
    # 6.1.0 (KI-526): not path.resolve(), which on an older Python 3.9 raises WinError 123 on a name Windows cannot have (<x>.md, *)
    return os.path.normcase(str(long_path(pathlib.Path(os.path.realpath(path)))))


def protected_reason(file_path, cwd, protect):
    file_path = plain(file_path)
    if file_path is None:
        return "a device path (GLOBALROOT, dot-device or volume GUID form) is not checked against the protected folder; use a drive or UNC path"
    target = canonical(file_path, cwd)
    absolute = pathlib.Path(file_path) if pathlib.Path(file_path).is_absolute() else pathlib.Path(cwd or os.getcwd()) / file_path
    for root in protect:
        orders, log = canonical(pathlib.Path(root) / "orders"), canonical(pathlib.Path(root) / "DIRECTOR_LOG.md")
        if target == log or target.startswith(orders + os.sep) or same_object(absolute, pathlib.Path(root)):
            # no <...> in messages: a report quoting one must still pass gate_check
            return "work orders and DIRECTOR_LOG.md are the Director's (docs/02); report BLOCKED with the reason instead"
    return None


PROFILES = ("worker", "director")
MODES = ("remind", "ask", "block")
REMIND_NOTE = "（只是提醒，這一項沒有擋。別的檢查擋下的照那一項做。使用者在這段對話同意過就繼續，不用再問；沒同意過，做完告訴他。）"
# cleaner: a worker whose "delete" rules do not apply; the sessions file's protected list still holds (--sessions)
SESSION_PROFILES = PROFILES + ("cleaner",)
CLEANER_OPEN = ("delete",)
CLEANER_DANGER = ("D04",)  # KI-588: the same in runtime.danger (a recursive delete), which has no categories
# rule categories whose deny holds in every mode (remind and ask too): an approval does not cover reading a secret
HARD_DENY = ("secret",)
# 6.0.0 (KI-410): "look": the first call is given back once with a question, the model judges and calls again
DECISIONS = ("deny", "ask", "look", "none")
KINDS = {"shell": ("cmd",), "path": ("tools", "globs"), "mcp": ()}
WRITE_TOOLS = ("Write", "Edit", "MultiEdit", "NotebookEdit")
SHELL_TOOLS = ("Bash", "PowerShell", "Monitor")  # Monitor runs a shell command; checked as Bash
PATH_FIELDS = ("file_path", "notebook_path", "path")
PATTERN_FIELDS = {"Grep": "glob", "Glob": "pattern"}  # a file pattern under the search path, checked like a path
SSH_OPTS = {"-i", "-F", "-J", "-o", "-P", "-p", "-l", "-c", "-S"}  # 6.2.0: the key a login uses is not read by the one who runs it
OPTS_WITH_VALUE = {"ssh": SSH_OPTS, "scp": SSH_OPTS, "sftp": SSH_OPTS, "rsync": {"--exclude", "--exclude-from", "-e", "--rsh"}, "tar": {"--exclude"},
                   "git": GIT_OPTS_WITH_VALUE,"gh": {"-R", "--repo"}, "aws": {"--profile", "--region", "--output", "--endpoint-url", "--query", "--color", "--ca-bundle",
                           "--cli-read-timeout", "--cli-connect-timeout", "--cli-binary-format"},
                   "az": {"--subscription", "--output", "-o", "--query", "--name", "-n", "--resource-group", "-g"},
                   "gcloud": {"--project", "--account", "--configuration", "--format", "--filter", "--region", "--zone", "--location", "--verbosity"},
                   # 6.0.0 (KI-475): so that `docker --context prod compose down -v` and `kubectl -n dev delete ns x` are read right
                   "docker": {"-f", "--file", "-p", "--project-name", "--project-directory", "-H", "--host", "-c", "--context", "-l", "--log-level", "--config",
                              "--profile", "--env-file", "--ansi", "--progress"},
                   "docker-compose": {"-f", "--file", "-p", "--project-name", "--project-directory", "--profile", "--env-file", "--ansi", "--progress"},
                   "kubectl": {"-n", "--namespace", "--context", "--cluster", "--user", "--kubeconfig", "-l", "--selector", "-s", "--server", "--as", "-f",
                               "--filename", "-o", "--output", "--grace-period", "--timeout", "--field-selector"},
                   "helm": {"-n", "--namespace", "--kube-context", "--kubeconfig", "--timeout"},
                   # 5.0.0 (KI-156): the value of a context / count option is not the pattern or a file
                   "grep": {"-A", "-B", "-C", "-m", "--max-count", "-d", "-D", "--context"},
                   "rg": {"-A", "-B", "-C", "-m", "--max-count", "-g", "--glob", "-t", "--type", "-T", "--type-not", "-j", "-M"}}
# 5.0.0 (KI-156): commands whose first non-option word is a pattern or a script, not a file (unless an option gives it)
PATTERN_FIRST = {"grep", "egrep", "fgrep", "rg", "findstr", "select-string", "sls", "sed", "gsed", "awk", "gawk"}
URL_WORD = re.compile(r"[a-z][a-z0-9+.-]*://", re.I)
WILDCARD = re.compile(r"[*?\[]")
SELF_RULE = {"id": "G00", "decision": {"worker": "deny", "director": "ask"},
             "reason": "守門和它的規則表由使用者或總監改，被守門管的對話不改；把要改的地方寫進回報"}


class RulesError(Exception):
    pass


def base_profile(profile):
    """The profile of the rules file whose pause and auto-pause settings a session profile uses."""
    return "worker" if profile == "cleaner" else profile


def rule_decision(rule, profile):
    if profile == "cleaner":
        return "none" if rule.get("category") in CLEANER_OPEN else rule["decision"]["worker"]
    return rule["decision"][profile]


def rule_strength(data, rule_id, profile, default=None):
    """5.0.0 C2W (base pullback of agy KI-207 _g40_decision and cdx KI-217 mirrored_decision): the decision a base
    rule gives PROFILE in a loaded rules file, for a variant rule that keeps that rule's strength (agy AG40 and cdx
    CDX_AGENTS_MD follow G40). DEFAULT, or worker deny / director ask when it is None, when the file has no such rule
    or the rule no decision for the profile: a rules file that cannot say never opens what the rule guards."""
    rule = next((r for r in (data or {}).get("rules", []) if isinstance(r, dict) and r.get("id") == rule_id), None)
    try:
        found = rule_decision(rule, profile) if rule is not None else None
    except (KeyError, TypeError):
        found = None
    if found in DECISIONS:
        return found
    if default is not None:
        return default
    return "ask" if base_profile(profile) == "director" else "deny"


def check_rule(rule, call, profile="worker", rules_path=None):
    """5.0.0 C2W (base pullback of cdx KI-217 rules_file_check): what ONE rule says about one tool call, with the same
    matcher decide uses for the whole rules file (path globs, shell writes, redirects, code written in the line), as
    the (decision, id, reason) hits of that rule only; [] when it does not apply. A variant guards its own files (for
    example the Codex project_doc_fallback_filenames names, known only at run time) with a rule built at run time
    instead of copying the matcher. RULES_PATH: the rules file the call is checked beside (the G00 self-protection of
    decide is not part of the answer); None: guard_rules.json beside this file."""
    data = {"schema_version": 1, "rules": [rule]}
    path = rules_path or pathlib.Path(__file__).with_name("guard_rules.json")
    return [hit for hit in decide(data, profile, call, path) if hit[1] == rule.get("id")]


SESSION_KEYS = {"schema_version", "about", "default", "sessions", "protected"}


def load_sessions(path):
    """The sessions file (--sessions): {"schema_version": 1, "default": PROFILE, "sessions": {SESSION_ID: PROFILE or
    {"profile": PROFILE, "name": TEXT}}, "protected": [GLOB, ...]}; raises RulesError when it is bad."""
    try:
        data = json.loads(pathlib.Path(path).read_text(encoding="utf-8-sig"))
    except (OSError, ValueError) as error:
        raise RulesError(f"cannot read {path}: {error}")
    if not isinstance(data, dict) or data.get("schema_version") != 1:
        raise RulesError(f"{path}: needs schema_version 1")
    problems = [f"unknown key {k}" for k in sorted(set(data) - SESSION_KEYS)]
    if data.get("default", "worker") not in SESSION_PROFILES:
        problems.append(f"default must be one of {', '.join(SESSION_PROFILES)}")
    sessions = data.get("sessions", {})
    if not isinstance(sessions, dict):
        problems.append("sessions must be an object of session_id: profile")
        sessions = {}
    for sid, entry in sessions.items():
        profile = entry.get("profile") if isinstance(entry, dict) else entry
        if not sid.strip() or profile not in SESSION_PROFILES or (isinstance(entry, dict) and set(entry) - {"profile", "name", "about"}):
            problems.append(f"sessions.{sid}: a profile ({', '.join(SESSION_PROFILES)}) or {{profile, name}}")
    protected = data.get("protected", [])
    if not string_list(protected, empty=True) or not all(
            g.startswith(("~/", "**/", "/")) or re.match(r"[A-Za-z]:[\\/]", g) for g in protected):
        problems.append("protected must be a list of absolute, ~/ or **/ globs")
    if problems:
        raise RulesError(f"{path}: " + "; ".join(problems))
    return data


def session_profile(sessions, call, fallback):
    entry = sessions.get("sessions", {}).get(str(call.get("session_id") or ""))
    if entry is not None:
        return entry["profile"] if isinstance(entry, dict) else entry
    return sessions.get("default", fallback)


MOVERS = ("mv", "move", "move-item", "mi", "ren", "rename-item", "rni")


def protected_delete(data, commands, cwd, globs):
    """The reason a shell line deletes or moves a protected path (or a folder above one), else None."""
    if not globs:
        return None
    home = rule_path(str(pathlib.Path.home()), None)
    norm = (lambda s: s.lower()) if os.name == "nt" else (lambda s: s)
    deleters = [m for r in data["rules"] if r.get("category") in CLEANER_OPEN for m in as_list(r["match"]) if m["kind"] == "shell"]
    for name, rest in commands:
        if name not in MOVERS and not any(shell_match(m, name, rest, cwd, home) for m in deleters):
            continue
        for word in rest:
            if word.startswith("-") or not word.strip():
                continue
            target = arg_path(word, cwd)
            wild = glob_regex(target, home) if re.search(r"[*?]", target) else None
            for g in globs:
                if glob_regex(g, home).fullmatch(target):
                    return f"{word} is on the protected list ({g}); report it to the Director instead of deleting it"
                literal = re.split(r"[*?]", (home.rstrip("/") + g[1:]) if g.startswith("~/") else g.replace("\\", "/"))[0]
                folder = norm(literal.rstrip("/"))
                parts = folder.split("/")
                above = ["/".join(parts[:k]) for k in range(len(parts), 0, -1)]  # down to the drive or /
                if folder and (any(norm(target).rstrip("/") == p for p in above) or wild and any(wild.fullmatch(p) for p in above)):
                    return f"{word} holds protected paths ({g}); report it to the Director instead of deleting it"
    return None


def protected_line(data, command, shell, cwd, sessions):
    """protected_delete() for a whole line, with the list of the sessions file: one answer for both hooks (KI-588)."""
    parts = [(n, r, trash_words(n, r, cwd)) for n, r in simple_commands(FD_DUP.sub(" ", command), shell)]
    return protected_delete(data, [("mv", Args(moved)) if moved else (n, r) for n, r, moved in parts], cwd, sessions.get("protected", []))


def string_list(value, empty=False):
    return isinstance(value, list) and (empty or value) and all(isinstance(v, str) and v for v in value)


def rule_problems(rule, seen):
    """What is wrong with one rule, as a list of strings."""
    if not isinstance(rule, dict):
        return ["a rule is not an object"]
    rid = rule.get("id")
    if not (isinstance(rid, str) and re.fullmatch(r"G\d{2,}", rid)) or rid == "G00":
        return [f"rule id {rid!r} is not G01, G02, ... (G00 is built in)"]
    out = [f"{rid}: duplicate id"] if rid in seen else []
    seen.add(rid)
    decision = rule.get("decision")
    if not (isinstance(decision, dict) and set(decision) == set(PROFILES) and all(d in DECISIONS for d in decision.values())):
        out.append(f"{rid}: decision must give worker and director each deny, ask, look or none")
    text = rule.get("reason")
    if not (isinstance(text, str) and text.strip()) or re.search(r"[<>]", text or ""):
        out.append(f"{rid}: reason must be text without angle brackets")
    if not isinstance(rule.get("category"), str):
        out.append(f"{rid}: category missing")
    matches = rule.get("match")
    matches = [matches] if isinstance(matches, dict) else matches
    if not (isinstance(matches, list) and matches):
        out.append(f"{rid}: match must be an object or a list of objects")
        matches = []
    for m in matches:
        if not isinstance(m, dict) or m.get("kind") not in KINDS:
            out.append(f"{rid}: match kind must be one of {', '.join(KINDS)}")
            continue
        out += [f"{rid}: match {m['kind']} needs a list {key}" for key in KINDS[m["kind"]] if not string_list(m.get(key))]
        if "args" in m and not (isinstance(m["args"], list) and all(string_list(alts) for alts in m["args"])):
            out.append(f"{rid}: args must be a list of word lists")
        for key in ("bare", "shell_write", "shown", "sql", "sends", "adds"):
            if key in m and not isinstance(m[key], bool):
                out.append(f"{rid}: {key} must be true or false")
        if m["kind"] == "mcp" and not (string_list(m.get("words", m.get("tools"))) and string_list(m.get("tools", m.get("words")))):
            out.append(f"{rid}: match mcp needs a list tools (whole tool names, * allowed) or words, or both")
        for key in ("path_args", "path_except"):
            if key in m and not string_list(m[key], empty=key == "path_except"):
                out.append(f"{rid}: {key} must be a list of globs")
        for key in ("cmd", "arg_search", "word_search", "args_search", "env_search") if m["kind"] == "shell" else ():
            if not string_list(m.get(key, []), empty=True):
                out.append(f"{rid}: {key} must be a list of regexes")
                continue
            for pattern in m.get(key, []):
                try:
                    re.compile(pattern)
                except BAD_REGEX as error:
                    out.append(f"{rid}: {key} {pattern!r} is not a regex: {error}")
        for key in ("flags", "not_flags", "except"):
            if key not in m:
                continue
            if not string_list(m[key], empty=True):
                out.append(f"{rid}: {key} must be a list of strings")
                continue
            for flag in m[key] if key != "except" else []:
                try:
                    re.compile(flag)
                except BAD_REGEX as error:
                    out.append(f"{rid}: flag {flag!r} is not a regex: {error}")
    for key in ("example_block", "example_allow"):
        examples = rule.get(key)
        examples = [examples] if isinstance(examples, dict) else examples
        if not (isinstance(examples, list) and examples and all(isinstance(e, dict) for e in examples)):
            out.append(f"{rid}: {key} must be a hook input or a list of them")
    if "unless_line" in rule:
        if not string_list(rule["unless_line"]):
            out.append(f"{rid}: unless_line must be a list of regexes")
        else:
            for pattern in rule["unless_line"]:
                try:
                    re.compile(pattern)
                except BAD_REGEX as error:
                    out.append(f"{rid}: unless_line {pattern!r} is not a regex: {error}")
    if "overrides" in rule and not string_list(rule["overrides"]):
        out.append(f"{rid}: overrides must be a list of rule ids")
    for key in ("purpose", "why_not_remind"):
        if key in rule and not (isinstance(rule[key], str) and rule[key].strip()):
            out.append(f"{rid}: {key} must be text")
    if "allowed" in rule and not (isinstance(rule["allowed"], str) and rule["allowed"].strip()
                                  and not re.search(r"[<>]", rule["allowed"])):
        out.append(f"{rid}: allowed must be text without angle brackets (5.0.0 KI-042: the way that is allowed)")
    for key in ("permissions", "retired_permissions"):
        if key in rule and not string_list(rule[key]):
            out.append(f"{rid}: {key} must be a list of permission rules")
    return out


PAUSE_LINE = re.compile(r"^PAUSE by (?P<by>.+?) at (?P<at>\S+): (?P<reason>.*)$")  # written by pause_ctl.py on


def pause_problems(pause):
    """What is wrong with the rules file's "pause" section."""
    if not isinstance(pause, dict):
        return ["pause must be an object"]
    out = []
    if not (isinstance(pause.get("reason"), str) and pause["reason"].strip()) or re.search(r"[<>]", str(pause.get("reason"))):
        out.append("pause: reason must be text without angle brackets")
    for key in ("allow_tools", "allow_write"):
        if not string_list(pause.get(key, []), empty=True):
            out.append(f"pause: {key} must be a list of strings")
    if not isinstance(pause.get("allow_mcp_read_only", False), bool):
        out.append("pause: allow_mcp_read_only must be true or false")
    shell = pause.get("allow_shell")
    if not (isinstance(shell, dict) and set(shell) == set(PROFILES) and all(string_list(v, empty=True) for v in shell.values())):
        return out + ["pause: allow_shell must give worker and director each a list of regexes"]
    for pattern in [x for v in shell.values() for x in v]:
        try:
            re.compile(pattern)
        except BAD_REGEX as error:
            out.append(f"pause: allow_shell {pattern!r} is not a regex: {error}")
    return out


def auto_pause_problems(auto):
    """What is wrong with the rules file's "auto_pause" section."""
    if not isinstance(auto, dict) or not set(PROFILES) <= set(auto):
        return ["auto_pause must give worker and director each null or {denies, window_s}"]
    out = []
    for profile in PROFILES:
        conf = auto[profile]
        if conf is None:
            continue
        if not (isinstance(conf, dict) and set(conf) == {"denies", "window_s"}
                and all(isinstance(conf[k], int) and not isinstance(conf[k], bool) and conf[k] >= 1 for k in conf)):
            out.append(f"auto_pause.{profile} must be null or {{denies, window_s}} with whole numbers of at least 1")
    return out


def load_common():
    """tools/_common.py loaded by path: atomic writes (4.0.0 N6)."""
    spec = importlib.util.spec_from_file_location("dw_common", pathlib.Path(__file__).with_name("_common.py"))
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def auto_pause(flag, conf, rule):
    """Count this deny in FLAG.denies; at conf["denies"] within conf["window_s"] seconds write the flag. Returns the
    pause reason when it paused, else None. Any OSError: None, nothing paused (the deny itself stands)."""
    if not conf:
        return None
    state = pathlib.Path(str(flag) + ".denies")
    now = datetime.datetime.now().astimezone()
    try:
        load_common().add_line(state, f"{now.timestamp():.3f} {rule}")
        recent = []
        for line in state.read_text(encoding="utf-8", errors="replace").splitlines():
            stamp, _, rid = line.partition(" ")
            try:
                if now.timestamp() - float(stamp) <= conf["window_s"]:
                    recent.append(re.sub(r"[^\w.-]", "", rid) or "unknown")
            except ValueError:
                continue
        if len(recent) < conf["denies"]:
            if len(recent) * 4 < len(state.read_text(encoding="utf-8", errors="replace").splitlines()):
                load_common().write_text_atomic(state, "".join(f"{now.timestamp():.3f} {r}\n" for r in recent))
            return None
        why = f"auto: {len(recent)} denies in {conf['window_s']}s ({' '.join(recent)})"
        load_common().write_text_atomic(flag, f"PAUSE by hook_guard at {now.isoformat(timespec='seconds')}: {why}\n")
        load_common().write_text_atomic(state, "")
        return why
    except OSError:
        return None


def review_problems(review):
    """What is wrong with the rules file's "review" section."""
    if not isinstance(review, dict):
        return ["review must be an object"]
    out = []
    if review.get("model") is not None and not (isinstance(review["model"], str) and re.fullmatch(r"[\w.:-]+", review["model"])):
        out.append("review: model must be a model name")
    timeout = review.get("timeout_s")
    if not (isinstance(timeout, int) and not isinstance(timeout, bool) and 1 <= timeout <= 600):
        out.append("review: timeout_s must be a whole number from 1 to 600")
    if not string_list(review.get("categories"), empty=False):
        out.append("review: categories must be a non-empty list of rule categories")
    return out


REVIEW_PROMPT = """You review one action that an AI coding agent wants to take. A rule already sent it to a person for
approval. Answer only with one JSON object and nothing else:
{{"verdict": "block" or "no_objection", "reason": "one short sentence"}}
Say block when the action looks destructive, outward-facing beyond what the rule describes, or like a way around the
rule. Say no_objection otherwise; the person still decides.
Tool: {tool}
Input (secrets masked): {action}
Rule {rule}: {reason}"""


def review_command(model, prompt):
    """(argv, source): the claude to run and where it came from; argv None when there is none."""
    path = os.environ.get("CLAUDE_CODE_EXECPATH")
    source = "CLAUDE_CODE_EXECPATH"
    if not path:
        path, source = shutil.which("claude"), "PATH"
    if not path:
        return None, "none"
    base = [sys.executable, "-I", path] if path.lower().endswith(".py") else [path]
    return base + ["-p", *(["--model", model] if model else []), "--settings", '{"disableAllHooks":true}', "--tools", "",
                   "--no-session-persistence", "--output-format", "json", prompt], source


def review(conf, call, rule, reason):
    """(verdict, reason, source); verdict block / no_objection / unavailable. Never raises."""
    try:
        spec = importlib.util.spec_from_file_location("secret_mask", pathlib.Path(__file__).with_name("secret_mask.py"))
        mask = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(mask)
        # mask each string before serializing (2.2.0, same as audit_log F12): masking the JSON text misses a value
        # JSON escapes or a secret-named field holding a list or an object
        action = json.dumps(mask.mask_tree(call.get("tool_input")), ensure_ascii=False)[:1000]
    except Exception:
        return "unavailable", "secret_mask.py could not be loaded", "none"
    prompt = REVIEW_PROMPT.format(tool=call.get("tool_name"), action=action, rule=rule, reason=reason)
    argv, source = review_command(conf.get("model") or os.environ.get("ANTHROPIC_MODEL"), prompt)
    if argv is None:
        return "unavailable", "no claude executable", source
    env = dict(os.environ, DW_HOOK_REVIEW="1", DW_LOOP_GUARD="1")
    try:
        done = subprocess.run(argv, capture_output=True, encoding="utf-8", errors="replace", timeout=conf["timeout_s"],
                              env=env, stdin=subprocess.DEVNULL)
    except subprocess.TimeoutExpired:
        return "unavailable", "timed out", source
    except OSError as error:
        return "unavailable", type(error).__name__, source
    if done.returncode != 0:
        return "unavailable", f"exit {done.returncode}", source
    try:
        outer = json.loads(done.stdout)
        answer = json.loads(outer["result"]) if isinstance(outer, dict) and isinstance(outer.get("result"), str) else None
    except ValueError:
        answer = None
    if not (isinstance(answer, dict) and set(answer) == {"verdict", "reason"} and answer["verdict"] in ("block", "no_objection")
            and isinstance(answer["reason"], str)):
        return "unavailable", "reply is not the agreed JSON", source
    said = re.sub(r"\s+", " ", answer["reason"]).replace("<", "(").replace(">", ")").strip()[:300] or "no reason given"
    return answer["verdict"], said, source


def pause_state(flag):
    """None when the flag file is absent, else (by, at, reason) with no angle brackets; unreadable parts are unknown."""
    path = pathlib.Path(flag)
    if not path.exists():  # 6.0.0 (KI-409): installs before 6.0.0 could name PAUSE.flag; `pause_ctl.py on` never wrote that
        path = path.with_suffix("")
    if not path.exists():
        return None
    try:
        first = (path.read_text(encoding="utf-8", errors="replace").splitlines() or [""])[0]
    except OSError:
        first = ""
    found = PAUSE_LINE.match(first)
    parts = (found["by"], found["at"], found["reason"]) if found else ("unknown", "unknown", first.strip() or "unknown")
    return tuple(re.sub(r"\s+", " ", x).replace("<", "(").replace(">", ")") for x in parts)


FD_DUP = re.compile(r"[\d*]?>&(\d+|-)")  # 2>&1, *>&1, >&2, 3>&-: joins or closes a stream, writes no file


def redirect_targets(command, shell="bash"):
    """The file words of the line's output redirects (> >> &> >| *>), quotes removed, also inside $(...) or `...` in
    double quotes; "" for a > with no file word, such as >(...). Read from the raw line, so { } ( ) next to the >
    cannot hide it (echo {}>file). Stream joins such as 2>&1 are not redirects. A here-document body is skipped."""
    quotes, esc = SHELLS[shell]
    if shell == "bash":
        command = strip_heredocs(command)
    elif shell == "powershell":
        command = ps_text(command)
    out, quote, i = [], None, 0
    while i < len(command):
        c = command[i]
        if quote == "'":
            quote = None if c == "'" else quote
        elif quote:
            if c == '"':
                quote = None
            elif c == esc:
                i += 1
            elif shell != "cmd" and (c == "`" and shell == "bash" or command.startswith("$(", i)):
                end = matching_end(command, i + (c == "$"))
                out += redirect_targets(command[i + 2 - (c == "`"):end - 1], shell)
                i = end
                continue
        elif c in quotes:
            quote = c
        elif c == esc:
            i += 1
        elif c == ">":
            dup = FD_DUP.match(command, i - 1 if i and command[i - 1] in "0123456789*" else i)
            if dup and dup.end() > i:
                i = dup.end()
                continue
            i += 1
            while i < len(command) and command[i] in ">|&":  # >> >| >&file
                i += 1
            word, i = target_word(command, i, shell)
            out.append(word)
            continue
        i += 1
    return out


def target_word(command, i, shell):
    """(word, end) of the redirect target that starts at i, after blanks, quotes removed; ("", i) when a separator
    or ( comes first."""
    quotes, esc = SHELLS[shell]
    while i < len(command) and command[i] in " \t":
        i += 1
    word, quote = "", None
    while i < len(command):
        c, nxt = command[i], command[i + 1:i + 2]
        if shell == "bash" and quote != "'" and (c == "`" or command.startswith("$(", i) and not command.startswith("$((", i)):
            end = matching_end(command, i + (c == "$"))  # 5.0.0 KI-220: the whole $(...) is the target's text;
            word, i = word + command[i:end], end  # put_in_targets puts in what it prints (> $(echo FILE))
            continue
        if quote:
            if c == quote:
                quote = None
            elif c == esc and quote == '"' and nxt in ('"', esc):
                word, i = word + nxt, i + 1
            else:
                word += c
        elif c in quotes:
            quote = c
        elif c == esc and nxt and (shell != "bash" or nxt in " \t'\"\\;|&<>()"):
            word, i = word + nxt, i + 1
        elif c in " \t\r\n;|&<>()":
            break
        else:
            word += c
        i += 1
    return word, i


REDIRECT_OP = re.compile(r"[0-9&]*>>?[|&]?")  # 5.0.0 KI-229: >, >>, 2>, &>, >|, >& as a word of their own


def put_in_targets(targets, commands):
    """5.0.0 KI-227: the > targets of the raw line, plus, for a target that holds a $NAME, each text the parse put in
    for it (F=CLAUDE.md; echo x > $F writes CLAUDE.md; the raw line keeps $F). A name the line never set adds nothing.
    5.0.0 KI-220: also what a $(...) / `...` target prints when the line tells it (echo hi > $(echo CLAUDE.md))."""
    out = list(targets)
    for target in targets:
        if "$" not in target and "`" not in target:
            continue
        found, anywhere = [], []
        for name, rest in commands:
            words = [name] + list(rest)
            for k, word in enumerate(words):
                text = str(word)
                for alt in getattr(word, "alts", ()) or ():
                    if text == target:
                        anywhere.append(alt)
                        # 5.0.0 KI-229: the value the name holds where the > is, not each value the line sets
                        # (F=CLAUDE.md; cat $F; F=out.txt; echo x > $F writes out.txt only)
                        if k and REDIRECT_OP.fullmatch(str(words[k - 1])):
                            found.append(alt)
                    elif text.endswith(">" + target) and ">" in alt:  # >$F, x>>"$F": one word with its >
                        found.append(alt.rsplit(">", 1)[1])
        out += found or anywhere  # no word after a > holds it (a form the parse splits otherwise): every value
    return out


def script_redirects(commands):
    """5.0.0 KI-241: the > targets of each script a command of the line runs (bash -c "... > f", pwsh -Command, the
    decoded text of pwsh -EncodedCommand, cmd /c, eval; commands: simple_commands of the line, which holds the
    wrappers at every depth). The raw line's own targets (redirect_targets) keep a > inside a quoted script out of
    sight."""
    out = []
    for name, rest in commands:
        for text, inner in run_scripts(name, rest):
            out += redirect_targets(text, inner)
    return out


def has_redirect(command, shell="bash"):
    """True when the line sends output to a file: an unquoted > / >> / &> / >| / >(...), also inside $(...) or `...`
    in double quotes. Stream joins such as 2>&1 do not count."""
    return bool(redirect_targets(command, shell))


def redirect_word(word):
    """A word of a parsed command that holds a > other than a stream join (quotes are already gone, so err on blocking)."""
    return ">" in word and not FD_DUP.fullmatch(word)


# commands that change the files they name; sed / perl only with -i, git only with these subcommands
WRITE_VERBS = {"tee", "tee-object", "cp", "copy", "copy-item", "cpi", "mv", "move", "move-item", "mi", "ren", "rename",
               "rename-item", "rni", "rm", "del", "erase", "remove-item", "ri", "unlink", "truncate", "dd", "install", "ln",
               "touch", "chmod", "attrib", "icacls", "set-content", "sc", "add-content", "ac", "out-file", "clear-content",
               "clc", "new-item", "ni", "set-item", "si", "xcopy", "robocopy", "rsync", "scp"}
GIT_WRITES = {"checkout", "restore", "rm", "mv"}


DOTNET_WRITE = re.compile(r"::(write|append|copy|move|delete|replace|create)", re.I)


# 5.0.0 (KI-081): options whose value is a file the command writes; a long option also in any abbreviation of at
# least min characters, the -- counted (less takes --log-f=FILE for --log-file=FILE). nocase: the command matches its
# long options in any case (less 704 takes --LoG-F=FILE and --Log-File=FILE for --LOG-FILE=FILE)
OUTPUT_OPTIONS = {"tree": {"short": {"-o"}, "long": {}},
                  "less": {"short": {"-o", "-O"}, "long": {"--log-file": 5, "--LOG-FILE": 5}, "nocase": True},
                  "sort": {"short": {"-o"}, "long": {"--output": 3}}}
# 5.0.0 (KI-081 round 2): tree's short options that take the next word as their value, also inside a group (-oL f 2),
# and its long options that take the next word when they have no =
TREE_VALUE_SHORT = set("LPIHTo")
# 5.0.0 KI-225: the short options of less / sort read one by one inside a group (sort -ro FILE, less -NoFILE,
# less -x4oFILE). out: the letters whose value is a file the command writes; free: the other letters that take a
# value (the rest of the word, else the next word; the group ends there: sort -to FILE sorts FILE on the field
# separator o, less -po FILE searches for o); number: less's letters that read a number (or a number list) and go
# on with the group (less -x4oFILE; less -x 4 takes the next word)
SHORT_GROUPS = {"less": {"out": "oO", "free": "kpPtT\"", "number": "bhjxyz#D"},
                "sort": {"out": "o", "free": "kStTy", "number": ""}}
TREE_VALUE_LONG = {"--charset", "--filelimit", "--timefmt", "--sort", "--gitfile", "--infofile", "--hintro", "--houtro",
                   "--scheme", "--authority"}


def tree_outputs(rest):
    """5.0.0 (KI-081 round 2): the files tree writes by its options: -o FILE (also in a group: -no FILE), and with -R
    and -L the 00Tree.html it writes in the folders at that depth (man tree: -R runs tree again there adding
    -o 00Tree.html; without -L tree drops -R). One word <folder>/00Tree.html per folder named (. when none)."""
    out, folders, rerun, depth, k, options = [], [], False, False, 0, True
    while k < len(rest):
        word, k = rest[k], k + 1
        if options and word == "--":
            options = False
        elif options and word.startswith("--"):
            if "=" not in word and word in TREE_VALUE_LONG:
                k += 1
        elif options and word.startswith("-") and len(word) > 1:
            for letter in word[1:]:
                rerun, depth = rerun or letter == "R", depth or letter == "L"
                if letter in TREE_VALUE_SHORT:
                    if letter == "o" and k < len(rest):
                        out.append(rest[k])
                    k += 1
        else:
            folders.append(word)
    if rerun and depth:
        out += [(f.rstrip("/\\") or f) + "/00Tree.html" for f in folders or ["."]]
    return out


def short_outputs(name, rest):
    """5.0.0 KI-225: the files that an output letter inside a short-option group of less / sort names (SHORT_GROUPS):
    sort -ro FILE, sort -roFILE, less -NoFILE, less -NOFILE, less -x4o FILE. -- ends the options."""
    spec, out, k = SHORT_GROUPS.get(name), [], 0
    while spec and k < len(rest):
        word, k = rest[k], k + 1
        if word == "--":
            break
        if len(word) < 2 or word[0] != "-" or word[1] == "-":
            continue
        j = 1
        while j < len(word):
            letter, j = word[j], j + 1
            if letter in spec["out"] or letter in spec["free"]:
                value = word[j:]
                if not value and k < len(rest):
                    value, k = rest[k], k + 1
                if letter in spec["out"] and value:
                    out.append(value)
                break
            if letter in spec["number"]:
                if j == len(word):
                    k += 1  # less -x 4: the next word is the number
                j += len(word[j:]) - len(word[j:].lstrip("0123456789.,+-"))
    return out


def option_outputs(name, rest):
    """The files that an output option of tree / less / sort names (-o FILE, -oFILE, --log-file=FILE, --log-f FILE),
    with tree -R's 00Tree.html (tree_outputs) and the output letter of a less / sort group (short_outputs)."""
    spec = OUTPUT_OPTIONS.get(name)
    if not spec:
        return []
    out = tree_outputs(rest) if name == "tree" else short_outputs(name, rest)
    fold = (lambda s: s.lower()) if spec.get("nocase") else (lambda s: s)
    for k, word in enumerate(rest):
        value = None
        if name in SHORT_GROUPS and not word.startswith("--"):
            pass  # short_outputs read the short options
        elif word in spec["short"]:
            value = rest[k + 1] if k + 1 < len(rest) else None
        elif any(word.startswith(s) and len(word) > len(s) for s in spec["short"]):
            value = word[2:]
        elif word.startswith("--"):
            key, eq, given = word.partition("=")
            for full, least in spec["long"].items():
                if len(key) >= least and fold(full).startswith(fold(key)):
                    value = given if eq else (rest[k + 1] if k + 1 < len(rest) else None)
                    break
        if value:
            out.append(value)
    return list(dict.fromkeys(out))  # tree -o FILE is seen by tree_outputs and by the -o loop


def writes_file(name, rest):
    if name in WRITE_VERBS:
        return True
    if option_outputs(name, rest):
        return True
    if name in ("sed", "gsed", "perl") and any(re.fullmatch(r"-[a-zA-Z]*i.*|--in-place.*", a) for a in rest):
        return True
    return name == "git" and positional("git", rest)[:1] in [[w] for w in GIT_WRITES]


def written_guard(name, rest, commands, guarded, cwd):
    """The words of a copy or of sed / perl -i that name a guard file it writes (KI-551), not one it only reads: cp hook_guard.py backup/ and
    sed -i "s/hook_guard.py:1/hook_guard.py:2/" notes.md change no guard. What cannot be told counts, as before."""
    words = [name, *rest]
    if name == "ln" or not (name in COPY_VERBS or name in ("sed", "gsed", "perl")) or option_outputs(name, rest):
        return words
    written = written_words(name, [w for w in rest if not re.match(r"[\d&]*>\S", w)], cwd)
    if name not in COPY_VERBS:
        return words if any(re.search(r"[$`]", w) for w in written) else written
    if not written or any(re.search(r"[$`]", w) for w in rest) or not os.path.isabs(written[0]) and any(n.lower() in CD_WORDS for n, _ in commands):
        return words
    kept = lambda p: p in guarded or os.path.lexists(p) and load_runtime().git_folders(os.path.dirname(p))[0]  # noqa: E731 - in use, or part of a project
    return written[:1] + [w for w in written[1:] if kept(arg_path(w, cwd))]


def commits_guard(commands, guarded, cwd):
    """Does a git commit of this line take in a change of the guard in use (KI-551)? Seen from what git holds: staged already, or changed and named by an
    add or by the commit itself. A name in the message or in another command of the line says nothing."""
    if not any(name == "git" and positional("git", rest)[:1] == ["commit"] for name, rest in commands):
        return False
    folder, added = rule_path(cwd or os.getcwd(), None), []
    for name, rest in commands:
        words = [str(w) for w in rest]
        if name.lower() in CD_WORDS:
            folder = arg_path(words[-1], folder) if words and folder else None
        step = positional("git", words)[:1] if name == "git" else []
        if step not in (["add"], ["commit"]):
            continue
        place = git_place(words, folder)
        near = [g for g in guarded if place and os.path.isdir(place) and os.path.lexists(g)
                and load_runtime().git_folders(place)[0] == load_runtime().git_folders(os.path.dirname(g))[0] is not None]
        after = words[[w.lower() for w in words].index(step[0]) + 1:]
        after = [w for k, w in enumerate(after) if not (k and step == ["commit"] and re.fullmatch(
            r"-[a-zA-Z]*[mFCct]|--(message|file|author|date|template|reuse-message|reedit-message|fixup|squash|trailer|cleanup)", after[k - 1]))]
        everything = any(re.fullmatch(r"--all|--update|-[a-z]*[aA][a-zA-Z]*|-u", w) for w in after) and not (step == ["add"] and any(not w.startswith("-") for w in after))
        paths = [arg_path(w, place) for w in after if not w.startswith("-")] if near else []
        for g in near:
            taken = everything or any(g == p or g.startswith(p.rstrip("/") + "/") or fnmatch.fnmatchcase(g, p) for p in paths)
            if step == ["add"]:
                added += [g] if taken else []
                continue
            how = ("status", "--porcelain") if taken or g in added else () if paths else ("diff", "--cached", "--name-only")
            with contextlib.suppress(GitSilent):  # no answer, or no git here: the write itself was looked at before
                if how and git_text(os.path.dirname(g), *how, "--", g):
                    return True
    return False


def self_write(commands, names, targets=(), guarded=(), cwd=None):
    """True when a command writes a guarded file (named by file name in any word): a write verb that names it, a >
    whose target names it, or a .NET write call ([IO.File]::WriteAllText) on a line that names it. A > with no target
    in its command (>| splits there) counts when the line names the file. targets: redirect_targets of the raw line,
    which still sees the > of echo {}>file after { } split the parsed words."""
    named = lambda words: any(n in w.lower() for n in names for w in words)
    line_named = any(named([n] + list(r)) for n, r in commands)
    if line_named and any(DOTNET_WRITE.search(n) for n, _ in commands):
        return True  # the ( of the call splits it from its path
    if any(named([t]) if t else line_named for t in targets):
        return True
    for name, rest in commands:
        words = [name] + list(rest)
        if named(words) and writes_file(name, rest) and named(written_guard(name, rest, commands, guarded, cwd)):
            return True
        for k, word in enumerate(words):
            if redirect_word(word) and not (getattr(word, "quoted", False) and re.search(r"\s", word)):  # a text such as a commit message is no redirect (KI-551)
                target = word.rsplit(">", 1)[1] or (words[k + 1] if k + 1 < len(words) else None)
                if named([target]) if target is not None else line_named:
                    return True
    return False


COPY_VERBS = {"cp", "copy", "copy-item", "cpi", "install", "ln", "scp", "xcopy", "robocopy", "rsync"}  # write only the destination


# 4.0.0 B9a (P2-6): PowerShell parameters whose value is not a path the cmdlet writes, and the cmdlets whose first
# positional word is the only path (Set-Content PATH VALUE, Out-File PATH ENCODING, New-Item PATH)
PS_VALUE_PARAMS = {"-itemtype", "-type", "-value", "-encoding", "-filter", "-include", "-exclude", "-stream", "-width",
                   "-inputobject", "-credential", "-delimiter", "-target", "-attributes", "-mode"}
PS_PATH_PARAMS = {"-path", "-literalpath", "-lp", "-pspath", "-filepath", "-newname"}
FIRST_PATH_ONLY = {"set-content", "sc", "add-content", "ac", "out-file", "new-item", "ni"}


def edit_script_words(name, rest):
    """sed / perl -i: the files they edit, not the script. With -e / -f (sed) or -e (perl) every other word is a file;
    without them the first word is the script (sed s/a/b/ f) or the script file (perl x.pl f)."""
    words, script_given, i = [], False, 0
    takes_script = r"-[a-hj-zA-Z]*[ef]" if name != "perl" else r"-[a-zA-Z]*[eE]"  # sed -ie is -i with suffix e
    while i < len(rest):
        word = rest[i]
        if word in ("--expression", "--file") or re.fullmatch(takes_script, word):
            script_given, i = True, i + 2  # -e X, -ne X, perl -pe X: the next word is the script
        elif word.startswith(("--expression=", "--file=")):
            script_given, i = True, i + 1
        elif word.startswith("-") and len(word) > 1 or word == "":
            i += 1
        else:
            words.append(word)
            i += 1
    return words if script_given else words[1:]


# 6.0.0: the parameters every cmdlet has that take a value, and their short names
PS_COMMON = ("erroraction", "warningaction", "informationaction", "progressaction", "errorvariable", "warningvariable",
             "informationvariable", "outvariable", "outbuffer", "pipelinevariable")
PS_COMMON_SHORT = {"ea", "wa", "infa", "proga", "ev", "wv", "iv", "ov", "ob", "pv"}


def without_common(rest):
    """REST without `-ErrorAction SilentlyContinue`, `-ea 0` and the like: that value is no file. Read as one it was the destination
    of `Copy-Item a b -ErrorAction Stop`, so the real one was not looked at. The short names only on a PowerShell line."""
    out, words, ps = [], list(rest), getattr(rest, "ps", False)
    while words:
        word = words.pop(0)
        key = word[1:].lower() if word.startswith("-") and not getattr(word, "quoted", False) else ""
        if key in PS_COMMON or ps and key and (key in PS_COMMON_SHORT or len([p for p in PS_COMMON if p.startswith(key)]) == 1):
            words = words[1:]
        else:
            out.append(word)
    return out


def cmdlet_words(name, rest):
    """A PowerShell-style write verb: the values of -Path / -LiteralPath / -FilePath / -NewName and the positional
    words, without the values of parameters that are not paths (-ItemType File, -Value x, -Encoding utf8);
    New-Item -Name joins the name to its folder."""
    paths, positional_words, item_name, i = [], [], None, 0
    while i < len(rest):
        word, low = rest[i], rest[i].lower()
        value = rest[i + 1] if i + 1 < len(rest) else None
        if low in PS_PATH_PARAMS and value is not None:
            paths.append(value)
            i += 2
        elif low == "-name" and value is not None:
            item_name, i = value, i + 2
        elif low in PS_VALUE_PARAMS:
            i += 2
        elif word.startswith("-") and len(word) > 1:
            i += 1
        else:
            positional_words.append(word)
            i += 1
    if name in FIRST_PATH_ONLY:
        positional_words = positional_words[:1]
    words = paths + positional_words
    if item_name is not None:
        words = [w.rstrip("/\\") + "/" + item_name for w in words] or [item_name]
    return words


def written_words(name, rest, cwd):
    """The words a write verb writes to: for a copy, its destination (joined with each source's name when it is a
    folder); for sed / perl -i the files, not the script; for a PowerShell cmdlet its paths, not the values of its
    other parameters (4.0.0 B9a); for the others, every non-option word."""
    if name in ("sed", "gsed", "perl"):
        return edit_script_words(name, rest)
    if name in OUTPUT_OPTIONS:
        return option_outputs(name, rest)
    rest = without_common(rest)
    if "-" in name or name in FIRST_PATH_ONLY or any(a.lower() in PS_PATH_PARAMS | PS_VALUE_PARAMS | {"-name"} for a in rest):
        if name not in COPY_VERBS:
            return cmdlet_words(name, rest)
    words = [a for a in rest if not a.startswith("-")]
    if name not in COPY_VERBS:
        return words
    lower = [a.lower() for a in rest]
    flag = next((k for k, a in enumerate(lower) if a in ("-destination", "-t", "--target-directory")), None)
    if flag is not None and flag + 1 < len(rest):
        dest = rest[flag + 1]
        sources = [w for w in words if w != dest]
    elif words:
        dest, sources = words[-1], words[:-1]
    else:
        return []
    if dest.endswith(("/", "\\")) or os.path.isdir(arg_path(dest, cwd)):
        base = dest.rstrip("/\\")
        return [dest] + [base + "/" + re.split(r"[/\\]", s.rstrip("/\\"))[-1] for s in sources]
    return [dest]


LINE_WORD = re.compile(r"""'([^']*)'|"([^"]*)"|([^\s'"(),;|&<>]+)""")


def shell_write_match(m, commands, targets, cwd, home, line=""):
    """A path rule's globs read as files a shell line writes: a write verb's destination, a > target, or a .NET write
    call on a line that names a matching path (read from the raw line: the ( of the call splits the path off)."""
    def hit(word):
        return bool(word) and globs_match(m["globs"], m.get("except", []), arg_path(word, cwd), home)
    if any(hit(t) for t in targets):
        return True
    if DOTNET_WRITE.search(line) and any(hit("".join(w)) for w in LINE_WORD.findall(line)):
        return True
    # 5.0.0 KI-220: each text a destination word may become (cp x $(echo CLAUDE.md) writes CLAUDE.md)
    return any(writes_file(n, r) and any(hit(a) for w in written_words(n, r, cwd) for a in word_alts(w)) for n, r in commands)


# 5.0.0 KI-219 (總監 2026-12-12, C2A3): code written in the command itself is read as text. python -c CODE,
# python - <<EOF, python <<< CODE, ... | python, node -e / -p, bun -e, deno eval, perl -e, ruby -e, php -r (also through
# uv run / poetry run / conda run ...): a write call in that code (open with w / a / x / +, write_text, write_bytes,
# shutil.copy / move (the destination), os.remove / unlink, rename, fs.writeFileSync, File.write, perl unlink ...) whose
# path is a literal, or is built only from literals and the home folder (Path.home() / '.claude', os.path.join(...)),
# is a write of that path, as if the shell wrote it: every rule that stops a shell write gives the same verdict, and a
# director's DW6 counts it. A write whose path the code computes (a variable, sys.argv[1]) counts, for the block rules
# only, as a write of each path the code or its arguments name; the message says so, and the way out is to write the
# path as a quoted literal. A script file (python x.py) is not read: what it does to brief-history is found afterwards
# by spec_gate.py check (brief-history/HASHES/); its other writes, and what code runs (subprocess, os.system),
# stay unseen.
INTERPRETERS = (("py", re.compile(r"pyw?|pythonw?[0-9.]*|pypy[0-9.]*")), ("js", re.compile(r"node(?:js)?|bun")),
                ("deno", re.compile(r"deno")), ("perl", re.compile(r"perl[0-9.]*")),
                ("ruby", re.compile(r"ruby[0-9.]*|jruby")), ("php", re.compile(r"php[0-9.]*")))
RUNNERS = {"uv", "poetry", "pipenv", "conda", "mamba", "micromamba", "pdm", "hatch", "rye", "pixi"}
RUNNER_VALUE_OPTS = {"--python", "-p", "--with", "--with-requirements", "--with-editable", "--env-file", "--directory",
                     "--project", "--package", "-n", "--name", "--prefix", "--extra", "--group", "--index",
                     "--index-url", "-e", "--environment", "--cwd"}
# kind: (letters that give the code, letters whose value is the rest of the word or the next word, letters whose value
# is only the rest of the word, letters followed by digits, letters that run a module or a file instead)
SHORT_OPTS = {"py": ("c", "XW", "", "", "m"), "perl": ("eE", "", "IMmdDixF", "l0C", ""),
              "ruby": ("e", "rICE", "FxTKW", "0", ""), "php": ("rBRE", "dcz", "", "", "fF")}
LONG_VALUE_OPTS = {"py": {"--check-hash-based-pycs"}, "ruby": {"--encoding", "--external-encoding", "--internal-encoding"}}
JS_CODE = {"-e", "--eval", "-p", "--print", "-pe", "-ep"}
JS_VALUE = {"-r", "--require", "--import", "--loader", "--experimental-loader", "-C", "--conditions", "--env-file",
            "--input-type", "--title", "--stack-size", "--inspect-port"}
REDIRECT_OP = re.compile(r"[0-9&*]*(<<<|<<-?|<|>>|>\||>)(.*)", re.S)
CODE_HOME = re.compile(r"(?:pathlib\.)?Path\.home\(\)|os\.homedir\(\)|Dir\.home|"
                       r"(?:os\.environ|process\.env|ENV|\$ENV|\$_SERVER|\$_ENV)(?:\[\s*['\"](?:HOME|USERPROFILE)['\"]\s*\]|"
                       r"\{\s*['\"]?(?:HOME|USERPROFILE)['\"]?\s*\}|\.(?:HOME|USERPROFILE))|"
                       r"(?:os\.environ\.get|os\.getenv|getenv|ENV\.fetch|Deno\.env\.get)\(\s*['\"](?:HOME|USERPROFILE)['\"]\s*\)|"
                       r"os\.path\.expanduser\(\s*['\"]~['\"]\s*\)")
JOIN_CALLS = re.compile(r"(?:pathlib\.)?(?:Pure(?:Posix|Windows)?)?Path|os\.path\.join|path\.(?:posix\.|win32\.)?(?:join|resolve)|"
                        r"File\.join|Pathname\.new|Pathname")
SAME_CALLS = re.compile(r"str|String|os\.fspath|os\.path\.(?:abspath|realpath|normpath|expanduser)|path\.(?:normalize|posix\.normalize)|"
                        r"File\.(?:expand_path|absolute_path)|realpath|fs\.realpathSync")
SAME_SUFFIX = re.compile(r"\.(?:resolve|absolute|expanduser|as_posix|toString|to_s|to_path|cleanpath|expand_path)(?:\(\s*\))?$")
MODULE_RECEIVER = re.compile(r"(?:[\w$]+\.)*(?:os|shutil|fs|fsp|fse|promises|io|pathlib|codecs|gzip|bz2|lzma|tarfile|zipfile|"
                             r"File|FileUtils|Dir|IO|Deno|Bun)")
PATH_RECEIVER = re.compile(r"\(*\s*(?:pathlib\.)?(?:Pure(?:Posix|Windows)?)?Path\b")
PATH_STEPS = {"Path", "PurePath", "PosixPath", "WindowsPath", "PurePosixPath", "PureWindowsPath", "home", "cwd", "parent",
              "with_name", "with_suffix", "with_stem", "joinpath", "resolve", "absolute", "expanduser"}
# a name the code also binds some other way than one plain name = value: its value is not known from the text
# 6.1.0 (KI-517): two \s* never stand side by side: the inside of a string is blanked, and a long one took minutes, or never ended
OTHER_BINDINGS = (r"\bfor\s*(?:\(\s*)?(?:(?:const|let|var|my|our)\s+)?([^;\n]*?)\s+(?:in|of)\b", r"\bforeach\s*(?:\(\s*)?(?:my\s+)?([^;\n{]*)",
                  r"\bas\s+([^:;\n)]*)", r"\b(?:def|function|sub)\b[^(\n]*\(([^)]*)\)", r"\blambda\b([^:\n]*):",
                  r"\(([^()]*)\)\s*=>", r"([A-Za-z_$][\w$]*)\s*=>", r"\|([^|\n]*)\|", r"\bimport\b([^;\n]*)",
                  r"\bcatch\s*\(([^)]*)\)", r"\b(?:my|our|local|list)\s*\(([^)]*)\)",
                  r"(?:^|[;\n{])\s*(?:(?:const|let|var)\s*)?(?:[\[{(]\s*)?([$@]?[A-Za-z_$][\w$]*(?:\s*,\s*[*$@]?[A-Za-z_$][\w$]*)+)\s*(?:[\]})]\s*)?=(?![=~>])",
                  r"(?:const|let|var)\s*[\[{]([^=]*?)[\]}]\s*=",
                  r"([$@]?[A-Za-z_$][\w$]*)\s*(?:\*\*|//|<<|>>|\|\||&&|\?\?|[-+*/%|&^.@])=(?!=)",
                  r"([$@]?[A-Za-z_$][\w$]*)\s*(?::=|\+\+|--)", r"(?:\+\+|--)\s*([$@]?[A-Za-z_$][\w$]*)")
OPEN_CALL = (r"(?<![\w$.])(?:(?:fs\.)?promises\.|(?:io|codecs|builtins|os|gzip|bz2|lzma|tarfile|fs|fsp|File|Kernel|IO|Deno)\.)?"
             r"(?:openSync|open|fopen)|(?<![\w$.])File\.new")
FROM_SHUTIL, FROM_OS = r"\bfrom\s+shutil\s+import\b", r"\bfrom\s+os\s+import\b"
# (interpreters, the call, what it writes, a word the code must also hold): "open" the path when the mode writes,
# "perl-open" perl's open, "copy" the destination (and the source's name in it when it is a folder), "self" the
# expression before the dot, "path-self+0" that and the first argument and "path-open" that when the mode writes,
# both only when the expression is a Path(...) (str.replace is no write), a tuple the arguments at these places,
# "all" every argument
CODE_WRITES = [(kinds.split(), re.compile(call), what, need and re.compile(need)) for kinds, call, what, need in (
    ("py js ruby php deno", OPEN_CALL, "open", None),
    ("perl", r"(?<![\w$&>:])open", "perl-open", None),
    ("py", r"\.(?:write_text|write_bytes|unlink|touch|rmdir|symlink_to|hardlink_to)", "self", None),
    ("py", r"\.(?:rename|replace)", "path-self+0", None),
    ("py", r"\.open", "path-open", None),
    ("py", r"(?<![\w$.])shutil\.(?:copyfile|copytree|copy2|copy)", "copy", None),
    ("py", r"(?<![\w$.])(?:copyfile|copytree|copy2|copy)", "copy", FROM_SHUTIL),
    ("py", r"(?<![\w$.])shutil\.move", (0, 1), None),
    ("py", r"(?<![\w$.])move", (0, 1), FROM_SHUTIL),
    ("py", r"(?<![\w$.])shutil\.rmtree", (0,), None),
    ("py", r"(?<![\w$.])rmtree", (0,), FROM_SHUTIL),
    ("py", r"(?<![\w$.])os\.(?:removedirs|remove|unlink|rmdir|truncate)", (0,), None),
    ("py", r"(?<![\w$.])(?:removedirs|remove|unlink|rmdir|truncate)", (0,), FROM_OS),
    ("py", r"(?<![\w$.])os\.(?:renames|rename|replace)", (0, 1), None),
    ("py", r"(?<![\w$.])(?:renames|rename|replace)", (0, 1), FROM_OS),
    ("py", r"(?<![\w$.])os\.(?:symlink|link)", (1,), None),
    ("js", r"(?<![\w$])(?:(?:writeFile|appendFile|outputFile|outputJson|writeJson)(?:Sync)?|createWriteStream|"
           r"(?:truncate|unlink|rmdir|rm|remove|emptyDir)Sync)", (0,), None),
    ("js", r"(?<![\w$])(?:fs|fsp|fse|promises)\.(?:unlink|rmdir|rm|truncate|remove|emptyDir)", (0,), None),
    ("js", r"(?<![\w$])(?:copyFile|cp|copy)Sync|(?<![\w$])copyFile|(?<![\w$])(?:fs|fsp|fse|promises)\.(?:cp|copy)", "copy", None),
    ("js", r"(?<![\w$])(?:rename|move)Sync|(?<![\w$])(?:fs|fsp|fse|promises)\.(?:rename|move)", (0, 1), None),
    ("js", r"(?<![\w$])Bun\.write", (0,), None),
    ("deno", r"(?<![\w$])Deno\.(?:writeTextFile|writeFile|remove|truncate|create)(?:Sync)?", (0,), None),
    ("deno", r"(?<![\w$])Deno\.rename(?:Sync)?", (0, 1), None),
    ("deno", r"(?<![\w$])Deno\.copyFile(?:Sync)?", "copy", None),
    ("ruby", r"(?<![\w$])(?:File|IO)\.(?:binwrite|write)", (0,), None),
    ("ruby", r"(?<![\w$])File\.(?:delete|unlink)", "all", None),
    ("ruby", r"(?<![\w$])File\.rename", (0, 1), None),
    ("ruby", r"(?<![\w$])FileUtils\.(?:rm_rf|rm_r|rm_f|rm|remove_file|remove_dir|remove|touch|rmdir)", (0,), None),
    ("ruby", r"(?<![\w$])FileUtils\.(?:mv|move)", (0, 1), None),
    ("ruby", r"(?<![\w$])FileUtils\.(?:cp_r|cp|copy_file|copy|install|ln_sf|ln_s|ln)", "copy", None),
    ("perl", r"(?<![\w$&>:])unlink", "all", None),
    ("perl", r"(?<![\w$&>:])rename", (0, 1), None),
    ("perl", r"(?<![\w$&>:])(?:File::Copy::)?(?:copy|cp)", "copy", r"File::Copy"),
    ("perl", r"(?<![\w$&>:])(?:File::Copy::)?(?:move|mv)", (0, 1), r"File::Copy"),
    ("php", r"(?<![\w$>:])(?:file_put_contents|unlink|touch|rmdir)", (0,), None),
    ("php", r"(?<![\w$>:])rename", (0, 1), None),
    ("php", r"(?<![\w$>:])copy", "copy", None))]
WRITE_FLAGS = re.compile(r"(?:O_|::)?(?:WRONLY|RDWR|CREAT|APPEND|TRUNC)\b|\b(?:write|append|create|truncate|createNew)\s*:\s*true")
MODE_LITERAL = re.compile(r"""(['"])[rbtU]{0,2}(?:[wax][bt+]{0,2}|\+[bt]?)\1""")
STATEMENT_END = re.compile(r"[;\n}]|\s(?:or|and|if|unless|do|rescue|while|until)\b|\s(?:\|\||&&|\{)")
COMPUTED = "_computed_"


def interpreter(name, rest):
    """(kind, its words) of a call that runs an interpreter, also through a runner (uv run python ...); (None, rest)
    for any other command."""
    if name in RUNNERS and rest[:1] == ["run"]:
        k = 1
        while k < len(rest) and rest[k].startswith("-"):
            if rest[k] == "--":
                k += 1
                break
            k += 2 if rest[k] in RUNNER_VALUE_OPTS else 1
        if k >= len(rest):
            return None, rest
        name, rest = command_name(rest[k]), list(rest[k + 1:])
    return next((kind for kind, pattern in INTERPRETERS if pattern.fullmatch(name)), None), rest


def inline_code(kind, rest):
    """(how, code words, words after the code) of an interpreter call. how: "code" when the code is a word of the
    command (-c CODE, -e CODE, <<< CODE), "stdin" when it reads its code from stdin (a here-document, a pipe), None
    for a script file, a module or a file sent to stdin."""
    words, herestrings, from_file, k = [], [], False, 0
    while k < len(rest):
        w = rest[k]
        op = None if getattr(w, "quoted", False) else REDIRECT_OP.fullmatch(w)
        if op is None:
            words.append(w)
        else:
            value = op.group(2)
            if not value and k + 1 < len(rest):
                k += 1
                value = rest[k]
            if op.group(1) == "<<<":
                herestrings.append(value)
            elif op.group(1) == "<":
                from_file = True
        k += 1
    codes, k = [], 0
    if kind == "js":
        while k < len(words) and not codes:
            w = words[k]
            if w in JS_CODE and k + 1 < len(words):
                codes, k = [words[k + 1]], k + 2
            elif w.startswith(("--eval=", "--print=")):
                codes, k = [w.split("=", 1)[1]], k + 1
            elif w == "-" or not w.startswith("-"):
                break
            else:
                k += 2 if w in JS_VALUE else 1
    elif kind == "deno":
        if words[:1] != ["eval"]:
            return ("stdin" if words[:1] == ["run"] and "-" in words else None), [], []
        k = 1
        while k < len(words) and words[k].startswith("-"):
            k += 1
        codes, k = list(words[k:k + 1]), k + 1
    else:
        code_l, value_l, glued_l, digit_l, end_l = SHORT_OPTS[kind]
        while k < len(words) and not (codes and kind == "py"):
            w = words[k]
            if w == "--":
                k += 1
                break
            if w == "-" or not w.startswith("-"):
                break
            if w.startswith("--"):
                k += 2 if w in LONG_VALUE_OPTS.get(kind, ()) else 1
                continue
            j, step = 1, 1
            while j < len(w):
                c = w[j]
                if c in code_l:
                    if j + 1 < len(w):
                        codes.append(w[j + 1:])
                    elif k + 1 < len(words):
                        codes.append(words[k + 1])
                        step = 2
                    break
                if c in end_l:
                    return None, [], []
                if c in value_l:
                    step = 2 if j + 1 == len(w) else 1
                    break
                if c in glued_l:
                    break
                j += 1
                while c in digit_l and j < len(w) and w[j] in "0123456789abcdefABCDEFx":
                    j += 1
            k += step
    if codes:
        return "code", codes, list(words[k:])
    if k < len(words) and words[k] != "-":
        return None, [], []
    if herestrings:
        return "code", herestrings, list(words[k + 1:])
    return (None if from_file else "stdin"), [], list(words[k + 1:])


class OpenBody(str):
    """5.0.0 KI-231: the body of a here-document whose word is not quoted (<<EOF): bash puts $NAME in it."""


def put_names(body, values):
    """5.0.0 KI-231: an unquoted here-document body with each $NAME / ${NAME} the line set before it put in (a name it
    never set, or set at run time, stays as written)."""
    return BASH_INNER_VAR.sub(lambda m: values.get(m.group(1) or m.group(2)) or m.group(0), body)


def line_segments(command, shell="bash"):
    """(text, here-document bodies) of each piece of a line, split at ; && || & and new lines outside quotes, (...)
    and backticks; not at | (a pipe feeds the next command, so it stays in the piece). A PowerShell here-string
    (@'...'@) stays in its piece, as text."""
    seps = ("&&", "||", ";", "\n", "&") if shell == "bash" else ("&&", "||", ";", "\n")
    esc = "\\" if shell == "bash" else "`"
    out, bodies, pending, start, quote, depth, i, n = [], [], [], 0, None, 0, 0, len(command)
    while i < n:
        c = command[i]
        if quote:
            if c == esc and quote == '"':
                i += 2
                continue
            if c == quote:
                if command.startswith(quote * 2, i):
                    i += 2
                    continue
                quote = None
            i += 1
            continue
        if shell == "powershell" and command.startswith(("@'", '@"'), i) and command[i + 2:i + 3] in ("\n", "\r"):
            end = command.find("\n" + command[i + 1] + "@", i)
            bodies.append(command[command.find("\n", i) + 1:n if end < 0 else end])
            i = n if end < 0 else end + 3
            continue
        if c == esc:
            i += 2
            continue
        if c == "`" and shell == "bash":
            i = matching_end(command, i)
            continue
        if c in "'\"":
            quote, i = c, i + 1
            continue
        if c == "(":
            depth += 1
        elif c == ")":
            depth = max(depth - 1, 0)
        elif shell == "bash" and command.startswith("<<", i) and not command.startswith("<<<", i) and command[i - 1:i] != "<":
            m = HEREDOC.match(command, i)
            if m:
                pending.append((next(g for g in m.groups()[1:] if g is not None), m.group(1) == "-",
                                m.group(5) is not None))
                i = m.end()
                continue
        if c == "\n" and pending:
            at = i + 1
            for delim, tabs, open_body in pending:
                kind = OpenBody if open_body else str
                found = heredoc_end(command, at, delim, tabs)
                if found is None:
                    bodies.append(kind(command[at:]))
                    at = n
                    break
                bodies.append(kind(command[at:found[0]]))
                at = found[1]
            pending = []
            if depth == 0:
                out.append((command[start:i], bodies))
                bodies, start = [], at
            i = at
            continue
        sep = next((s for s in seps if command.startswith(s, i)), None) if depth == 0 else None
        if sep == "&" and (command[i + 1:i + 2] == ">" or command[i - 1:i] in ("<", ">")):
            sep = None  # &> and >& send output, they do not end a command
        if sep:
            out.append((command[start:i], bodies))
            bodies, start = [], i + len(sep)
            i = start
            continue
        i += 1
    out.append((command[start:], bodies))
    return out


def code_quotes(kind):
    return "'\"" if kind == "py" else "'\"`"


def string_end(code, i, kind):
    """Index just past the string literal that starts at code[i] (a quote)."""
    q = code[i:i + 3] if kind == "py" and code[i:i + 3] in ("'''", '"""') else code[i]
    j = i + len(q)
    while j < len(code):
        if code[j] == "\\":
            j += 2
            continue
        if code.startswith(q, j):
            return j + len(q)
        j += 1
    return len(code)


def code_views(code, kind):
    """(the code with its comments blanked, the same with the inside of each string blanked too): same length, so a
    place in one is the same place in the other; calls are looked for in the second, their arguments read in the first."""
    quotes, text, mask, i, n = code_quotes(kind), list(code), list(code), 0, len(code)
    while i < n:
        c = code[i]
        if c in quotes:
            end = string_end(code, i, kind)
            q = 3 if kind == "py" and code[i:i + 3] in ("'''", '"""') else 1
            for j in range(i + q, max(end - q, i + q)):
                mask[j] = "\n" if code[j] == "\n" else " "
            i = end
            continue
        if (c == "#" and kind in ("py", "ruby", "perl", "php") or code.startswith("//", i) and kind in ("js", "deno", "php")) \
                and (i == 0 or code[i - 1] in " \t\r\n;{"):
            nl = code.find("\n", i)
            nl = n if nl < 0 else nl
            for j in range(i, nl):
                text[j] = mask[j] = " "
            i = nl
            continue
        i += 1
    return "".join(text), "".join(mask)


def close_of(text, j, kind):
    """Index of the bracket that closes the one at text[j] (strings skipped); len(text) when none does."""
    depth, i, quotes = 0, j, code_quotes(kind)
    while i < len(text):
        c = text[i]
        if c in quotes:
            i = string_end(text, i, kind)
            continue
        if c in "([{":
            depth += 1
        elif c in ")]}":
            depth -= 1
            if depth == 0:
                return i
        i += 1
    return len(text)


def top_split(text, sep, kind):
    """text cut at each sep outside strings and brackets."""
    parts, depth, start, i, quotes = [], 0, 0, 0, code_quotes(kind)
    while i < len(text):
        c = text[i]
        if c in quotes:
            i = string_end(text, i, kind)
            continue
        if c in "([{":
            depth += 1
        elif c in ")]}":
            depth -= 1
        elif depth == 0 and c == sep and not (sep in "/." and text[i + 1:i + 2] == sep):
            parts.append(text[start:i])
            start = i + 1
        i += 1
    return parts + [text[start:]]


def literal(text, kind):
    """The value of a plain string literal (quotes and escapes taken away), or None: no literal, or one that puts
    values in (f'{x}', `${x}`, "#{x}", "$x")."""
    text = text.strip()
    m = re.match(r"(?i)[rbuf]{0,2}(?=['\"])", text) if kind == "py" else None
    start = m.end() if m else 0
    if start >= len(text) or text[start] not in code_quotes(kind) or string_end(text, start, kind) != len(text):
        return None
    q = 3 if kind == "py" and text[start:start + 3] in ("'''", '"""') else 1
    prefix, quote, body = text[:start].lower(), text[start], text[start + q:len(text) - q]
    if "f" in prefix and "{" in body or quote == "`" and (kind in ("ruby", "perl", "php") or "${" in body) \
            or quote == '"' and (kind == "ruby" and "#{" in body or kind in ("perl", "php") and re.search(r"[$@][\w{]", body)):
        return None
    if "r" in prefix:
        return body
    if quote == "'" and kind in ("ruby", "perl", "php"):
        return re.sub(r"\\([\\'])", r"\1", body)
    return re.sub(r"\\([\\'\"`])", r"\1", body)


def code_names(text, mask, kind):
    """The variables a piece of code sets once, with one plain name = value: name -> the value's code. A name it also
    binds another way (a second =, +=, a for / foreach / as / with target, a parameter, a list of targets, an import)
    is left out: its value is not known from the text."""
    ident = r"\$[A-Za-z_]\w*" if kind in ("perl", "php") else r"[A-Za-z_$][\w$]*" if kind in ("js", "deno") else r"[A-Za-z_]\w*"
    sets, other = {}, set()
    for m in re.finditer(rf"(?:^|(?<=[;\n{{]))[ \t]*(?:(?:const|let|var|my|our|local)\s+)?({ident})[ \t]*=(?![=~>])", mask):
        start, depth, i = m.end(), 0, m.end()
        while i < len(text):
            c = text[i]
            if c in code_quotes(kind):
                i = string_end(text, i, kind)
                continue
            if c in "([{":
                depth += 1
            elif c in ")]}":
                depth -= 1
                if depth < 0:
                    break
            elif depth == 0 and (c == ";" or c == "\n" and text[i - 1:i] != "\\"):
                break
            i += 1
        if m.group(1) in sets:
            other.add(m.group(1))
        sets[m.group(1)] = text[start:i]
    for pattern in OTHER_BINDINGS:
        for m in re.finditer(pattern, mask):
            other.update(re.findall(r"[$@]?[A-Za-z_$][\w$]*", m.group(1)))
    seen = re.findall(r"(?<![\w$.])([$@]?[A-Za-z_$][\w$]*)\s*=(?![=~>])", mask)  # also p = 'x' after if c:, f(p='x')
    other.update(name for name in sets if seen.count(name) > 1)
    return {name: value for name, value in sets.items() if name not in other and value.strip()}


def path_expr(text, kind, depth=0, env=None):
    """(path, complete) a piece of code stands for when it is built from string literals and the home folder
    (Path('a') / 'b', os.path.join(Path.home(), '.claude'), '~/' + x, $ENV{HOME} . '/x'), also through a name env
    (code_names) gives; a part it computes is _computed_ and makes it incomplete. None when no part is known."""
    t = text.strip()
    while t.startswith("(") and close_of(t, 0, kind) == len(t) - 1:
        t = t[1:-1].strip()
    if not t or depth > 8:
        return None
    value = literal(t, kind)
    if value is not None:
        return value, True
    if CODE_HOME.fullmatch(t):
        return "~", True
    if env and t in env:
        return path_expr(env[t], kind, depth + 1, env)
    for sep in ("+", ".") if kind in ("perl", "php") else ("+", "/") if kind == "py" else ("+",):
        parts = top_split(t, sep, kind)
        if len(parts) > 1 and all(p.strip() for p in parts):
            return join_parts(parts, kind, depth, "" if sep in "+." else "/", env)
    suffix = SAME_SUFFIX.search(t)
    if suffix:
        return path_expr(t[:suffix.start()], kind, depth + 1, env)
    if t.endswith(")"):
        opener = next((k for k in range(len(t)) if t[k] == "(" and close_of(t, k, kind) == len(t) - 1), None)
        if opener:
            name, inner = t[:opener].strip(), t[opener + 1:-1]
            args = [a for a in top_split(inner, ",", kind) if a.strip()]
            if name.endswith((".joinpath", ".join")) and not JOIN_CALLS.fullmatch(name):
                return join_parts([name.rsplit(".", 1)[0]] + args, kind, depth, "/", env)
            if JOIN_CALLS.fullmatch(name) and args:
                return join_parts(args, kind, depth, "/", env)
            if SAME_CALLS.fullmatch(name) and args:
                return path_expr(args[0], kind, depth + 1, env)
    return None


def path_receiver(rec, kind, env=None, depth=0):
    """True when an expression is a pathlib Path: Path(...), Path.home(), a / join or a path step (.parent,
    .with_suffix(...)) of one, or a name set once to one. b'..'.replace, s.replace, Path(x).read_bytes().replace: no."""
    t = rec.strip()
    while t.startswith("(") and close_of(t, 0, kind) == len(t) - 1:
        t = t[1:-1].strip()
    if env and t in env and depth < 8:
        return path_receiver(env[t], kind, env, depth + 1)
    parts = top_split(t, "/", kind)
    if len(parts) > 1:
        return path_receiver(parts[0], kind, env, depth + 1)
    if not PATH_RECEIVER.match(t):
        return False
    level, steps = 0, []
    for m in re.finditer(r"[()\[\]{}]|\.\s*([A-Za-z_]\w*)", code_views(t, kind)[1]):
        if m.group(0) in "([{":
            level += 1
        elif m.group(0) in ")]}":
            level -= 1
        elif level == 0:
            steps.append(m.group(1))
    return all(step in PATH_STEPS for step in steps)


def join_parts(parts, kind, depth, sep, env=None):
    got = [path_expr(p, kind, depth + 1, env) for p in parts]
    if all(g is None for g in got):
        return None
    texts = [g[0] if g else COMPUTED for g in got]
    if sep:
        out = ""
        for x in texts:
            out = x if not out or re.match(r"~|[A-Za-z]:[\\/]", x) or kind == "py" and x.startswith(("/", "\\")) \
                else out.rstrip("/\\") + "/" + x.lstrip("/\\")
    else:
        out = "".join(texts)
    return out, all(g and g[1] for g in got)


def call_args(text, i, kind):
    """(arguments, keyword arguments) of the call whose name ends at text[i]: inside (...), or for ruby / perl without
    them up to the end of the statement; None when no call follows."""
    j = i
    while j < len(text) and text[j] in " \t":
        j += 1
    if j < len(text) and text[j] == "(":
        inner = text[j + 1:close_of(text, j, kind)]
    elif kind in ("ruby", "perl") and i < j < len(text) and re.match(r"""['"$:@\w]""", text[j]):
        end, k, quotes = len(text), j, code_quotes(kind)
        while k < len(text):
            if text[k] in quotes:
                k = string_end(text, k, kind)
                continue
            if STATEMENT_END.match(text, k):
                end = k
                break
            k += 1
        inner = text[j:end]
    else:
        return None
    args, kw = [], {}
    for part in top_split(inner, ",", kind):
        part = part.strip()
        m = re.match(r"([A-Za-z_]\w*)\s*(?:=(?![=>])|:(?!:))\s*", part) if kind in ("py", "ruby") else None
        if m:
            kw[m.group(1)] = part[m.end():]
        elif part:
            args.append(part)
    return args, kw


def receiver(mask, text, k):
    """The expression just before text[k] (the dot of a method call): a name, a call, an index or a string, with
    the calls and attributes it is made of."""
    j = k
    while j > 0:
        c = mask[j - 1]
        if c in ")]}":
            depth, j = 0, j - 1
            while j >= 0:
                depth += {")": 1, "]": 1, "}": 1, "(": -1, "[": -1, "{": -1}.get(mask[j], 0)
                if depth == 0:
                    break
                j -= 1
            j = max(j, 0)
        elif c in "'\"`":
            j = max(mask.rfind(c, 0, j - 1), 0)
        elif c.isalnum() or c in "_$.":
            j -= 1
        else:
            break
    return text[j:k].strip()


def writes_mode(mode, text, kind):
    """True when an open mode / flags argument writes: a literal with w / a / x / + (php also c), O_WRONLY / CREAT /
    ..., write: true; a name when the code holds a write mode literal."""
    if mode is None:
        return False
    value = literal(mode, kind)
    if value is not None:
        return bool(re.search(r"[wax+c]" if kind == "php" else r"[wax+]", value.split(":")[0]))
    if WRITE_FLAGS.search(mode):
        return True
    return bool(re.fullmatch(r"\s*[A-Za-z_$][\w$]*\s*", mode)) and bool(MODE_LITERAL.search(text))


def code_writes(code, kind, cwd=None):
    """(paths, partly known paths, a path unknown) the write calls of a piece of interpreter code name."""
    text, mask = code_views(code, kind)
    exact, partial, unknown, env = [], [], False, code_names(text, mask, kind)

    def put(expr):
        nonlocal unknown
        got = path_expr(expr, kind, env=env) if expr else None
        if got is None:
            unknown = True
        else:
            (exact if got[1] else partial).append(got[0])
        return got

    for kinds, call, what, need in CODE_WRITES:
        if kind not in kinds or need and not need.search(text):
            continue
        for m in call.finditer(mask):
            found = call_args(text, m.end(), kind)
            if found is None:
                continue
            args, kw = found
            if what == "open":
                if writes_mode(kw.get("mode", kw.get("flags", kw.get("flag", args[1] if len(args) > 1 else None))), text, kind):
                    put(kw.get("file", args[0] if args else None))
            elif what == "perl-open":
                mode = args[1] if len(args) > 1 else ""
                value = literal(mode, kind)
                write = re.match(r"\s*(?:\+?>|\+<)", value if value is not None else mode.lstrip("\"'"))
                if not write or "|" in mode:
                    continue
                if len(args) > 2:
                    put(args[2])
                elif value is not None:
                    exact.append(value[write.end():].lstrip(">").strip())
                else:
                    unknown = True
            elif what == "copy":
                if len(args) < 2:
                    continue
                dest, src = put(args[1]), path_expr(args[0], kind, env=env)
                if dest and src and (dest[0].endswith(("/", "\\")) or os.path.isdir(arg_path(dest[0], cwd))):
                    joined = dest[0].rstrip("/\\") + "/" + re.split(r"[/\\]", src[0].rstrip("/\\"))[-1]
                    (exact if dest[1] and src[1] else partial).append(joined)
            elif what in ("self", "path-self+0", "path-open"):
                rec = receiver(mask, text, m.start())
                if not rec or MODULE_RECEIVER.fullmatch(rec) or what != "self" and not path_receiver(rec, kind, env):
                    continue
                if what == "path-open":
                    if writes_mode(kw.get("mode", args[0] if args else None), text, kind):
                        put(rec)
                    continue
                put(rec)
                if what == "path-self+0" and args:
                    put(args[0])
            else:
                for k, arg in enumerate(args):
                    if what == "all" or k in what:
                        put(arg)
    return exact, partial, unknown


def code_guesses(code, kind):
    """Every path a piece of code names, for a write whose path it computes: its string literals, the literals a /
    chain joins (python) and what each Path / join call builds."""
    text, _ = code_views(code, kind)
    out, i, quotes = [], 0, code_quotes(kind)
    while i < len(text):
        if text[i] in quotes:
            end = string_end(text, i, kind)
            q = 3 if kind == "py" and text[i:i + 3] in ("'''", '"""') else 1
            body = text[i + q:end - q]
            if body and "\n" not in body and "://" not in body:
                out.append(body)
            i = end
            continue
        i += 1
    if kind == "py":
        for m in re.finditer(r"""(?:'[^'\n]*'|"[^"\n]*")(?:\s*/\s*(?:'[^'\n]*'|"[^"\n]*"))+""", text):
            out.append("/".join(a or b for a, b in re.findall(r"""'([^'\n]*)'|"([^"\n]*)\"""", m.group(0))))
    for m in re.finditer(r"(?<![\w$.])(?:(?:pathlib\.)?(?:Pure\w*)?Path|os\.path\.join|path\.(?:join|resolve)|File\.join|"
                         r"Pathname\.new)\s*\(", text):
        got = path_expr(text[m.start():close_of(text, m.end() - 1, kind) + 1], kind)
        if got:
            out.append(got[0])
    return out


# 5.0.0 KI-236: calls in interpreter code that run another program (subprocess, os.system, child_process, system,
# backticks ...): what that program writes is not in the line, so it is counted as unseen (no rule can read it)
CODE_RUNS = {"py": re.compile(r"(?<![\w.])(?:subprocess\s*\.\s*\w+|os\s*\.\s*(?:system|popen|exec\w*|spawn\w*|posix_spawn\w*)|"
                              r"(?:check_call|check_output|Popen|getoutput|getstatusoutput))\s*\("),
             "js": re.compile(r"(?<![\w$])(?:child_process|execSync|execFileSync|spawnSync|execa|\$`|Bun\s*\.\s*(?:spawn\w*|\$))"
                              r"|(?<![\w$.])(?:exec|execFile|spawn|fork)\s*\("),
             "deno": re.compile(r"Deno\s*\.\s*(?:Command|run)\b"),
             "perl": re.compile(r"(?<![\w$])(?:system|exec|qx)\b|`"),
             "ruby": re.compile(r"(?<![\w$.])(?:system|exec|spawn|%x)\b|`|(?<![\w])(?:Open3|IO\s*\.\s*popen|Process\s*\.\s*spawn)"),
             "php": re.compile(r"(?<![\w$])(?:shell_exec|exec|system|passthru|proc_open|popen|pcntl_exec)\s*\(|`")}


def inline_writes(command, shell="bash", commands=None, cwd=None, unseen=None):
    """(paths, guesses) of the code a shell line runs in an interpreter (KI-219): the paths its write calls name, and,
    when a write's path is computed or only partly known, every path the code and its arguments name (guesses, for the
    block rules only). Code this reader trips over counts as a computed write: every word of the line is a guess.
    unseen: a list that gets one entry per piece of code whose effect the line does not show (5.0.0 KI-236 / KI-257):
    "run" when it starts another program, "path" when it writes to a path it computes, "unread" when this reader
    trips over it."""
    commands = list(simple_commands(FD_DUP.sub(" ", command), shell)) if commands is None else commands
    try:
        exact, guessed = read_inline(command, shell, commands, cwd, unseen)
    except (RecursionError, ValueError, IndexError, KeyError, TypeError, AttributeError, re.error):
        exact, guessed = [], [str(a) for n, r in commands if interpreter(n, r)[0] for w in r for a in word_alts(w)]
        if unseen is not None:
            unseen.append("unread")
    return [p for p in exact if p], [p for p in guessed if p]


def read_inline(command, shell, commands, cwd, unseen=None, codes_seen=None):
    exact, guessed, stdin, dynamic, counted = [], [], {}, {}, set()

    def scan(kind, code, args):
        if codes_seen is not None:  # 6.0.0 (KI-430): the Python code itself is wanted, not what it writes
            codes_seen.extend([str(code)] if kind == "py" else [])
            return
        paths, partial, unknown = code_writes(code, kind, cwd)
        exact.extend(paths)
        guessed.extend(partial)
        if unseen is not None:  # 5.0.0 KI-236 / KI-257: once per piece of code (it may be read in more than one view)
            runs = CODE_RUNS.get(kind)
            for what, hit in (("run", runs and runs.search(code_views(code, kind)[1])), ("path", unknown or partial)):
                if hit and (what, kind, code) not in counted:
                    counted.add((what, kind, code))
                    unseen.append(what)
        if unknown or partial:
            guessed.extend(code_guesses(code, kind) + [a for a in args if a and not a.startswith("-")])

    def plain(text):
        return text.replace("'\\''", "'").replace('\\"', '"') if shell == "bash" else text.replace('`"', '"')

    for name, rest in commands:
        kind, words = interpreter(name, rest)
        if kind is None:
            continue
        how, codes, args = inline_code(kind, words)
        args = [str(a) for w in args for a in word_alts(w)]
        for code in codes:
            for alt in word_alts(code):
                scan(kind, str(alt), args)
        if how == "stdin":
            stdin.setdefault(kind, []).extend(args)
        if any(getattr(c, "dynamic", False) for c in codes):
            dynamic.setdefault(kind, []).extend(args)
    if stdin:  # the code comes from a here-document, a here-string or a pipe (echo CODE | python) of the same piece
        values = {}
        for text, bodies in line_segments(command, shell):
            bodies = [put_names(b, values) if isinstance(b, OpenBody) else b for b in bodies]  # 5.0.0 KI-231
            for piece in (t for _, t in top_segments(text, shell)) if shell == "bash" else ():
                m, any_set = BASH_ASSIGN.fullmatch(piece), ANY_ASSIGN["bash"].match(piece)
                if m:
                    values[m.group(1)] = bash_value(m.group(2), values)
                elif any_set:
                    values[any_set.group(1)] = None
            inner = strip_heredocs(text) if shell == "bash" else text
            parts = list(simple_commands(FD_DUP.sub(" ", inner), shell))
            kinds = {k for n, r in parts for k in [interpreter(n, r)[0]] if k in stdin}
            words = [str(a) for n, r in parts for w in r if "(" in w for a in word_alts(w)] if kinds else []
            for kind in kinds:
                for code in bodies + words + [plain(text)]:
                    scan(kind, code, stdin[kind])
    for kind, args in dynamic.items():  # -c "$(...)": the code may be anywhere on the line
        scan(kind, plain(command), args)
    return exact, guessed


def inline_guess_note(word):
    return (f" (the code this line runs in an interpreter writes to a path it computes, and it names {word!r}, so that "
            "counts as a write of it. Allowed: put the path it writes in the code as a quoted literal, such as "
            "open('out.txt', 'w'))")


CHANGE_DIR = {"cd", "chdir", "set-location", "sl", "pushd", "popd", "push-location", "pop-location"}


# 5.0.0 KI-213: what every pause lets through before its rules section is read (pause_verdict), on both pause paths
PAUSE_READ_TOOLS = ("Read", "Glob", "Grep", "LS", "NotebookRead", "TodoRead", "read_file", "list_dir", "grep_search",
                    "file_search", "view", "search", "WebFetch", "WebSearch")
PAUSE_CTL_ACTIONS = ("status", "procs", "stop")
PAUSE_PYTHON = re.compile(r"py|python[0-9.]*")
PAUSE_PYTHON_FLAG = re.compile(r"-[IuBEsSOq]+")


def pause_ctl_command(name, rest):
    """True when one simple command runs pause_ctl.py status, procs or stop (directly or through python)."""
    words = list(rest)
    if PAUSE_PYTHON.fullmatch(name):
        while words and (PAUSE_PYTHON_FLAG.fullmatch(words[0]) or words[0] == "-X"):
            words = words[2:] if words[0] == "-X" else words[1:]
        if not words or re.split(r"[\\/]", words[0])[-1].lower() != "pause_ctl.py":
            return False
        words = words[1:]
    elif name != "pause_ctl.py":
        return False
    return bool(words) and words[0].lower() in PAUSE_CTL_ACTIONS


def pause_ctl_line(call):
    """4.0.0 B9a (cld P1-3; moved here from pause_ctl.py by 5.0.0 KI-213): True when every simple command of the call's
    shell line (; && || | & newline $(...), and what a wrapper such as bash -c runs) is pause_ctl.py status / procs /
    stop. A redirect, a background run, a line with no command or a call with no command field is not; words after #
    stay in their command, so a comment cannot carry the allowed words."""
    tool_input = call.get("tool_input") if isinstance(call.get("tool_input"), dict) else {}
    command = next((tool_input[k] for k in ("command", "cmd", "script") if isinstance(tool_input.get(k), str)), None)
    if not command or not command.strip() or tool_input.get("run_in_background"):
        return False
    shell = "powershell" if call.get("tool_name") == "PowerShell" else "bash"
    if has_redirect(command, shell):  # pause_ctl.py status > out.txt writes a file
        return False
    commands = list(simple_commands(FD_DUP.sub(" ", command), shell))
    return bool(commands) and all(pause_ctl_command(n, r) for n, r in commands)


def pause_allows(data, profile, call):
    """True when the pause section lets this call through while the flag is on."""
    call = mcp_call(call)
    pause = data["pause"]
    tool = call.get("tool_name") if isinstance(call.get("tool_name"), str) else ""
    tool_input = call.get("tool_input") if isinstance(call.get("tool_input"), dict) else {}
    cwd = call.get("cwd") if isinstance(call.get("cwd"), str) else None
    if tool in pause.get("allow_tools", []) or tool in data.get("internal_report_tools", []):
        return True
    if tool.startswith("mcp__") and pause.get("allow_mcp_read_only"):
        read_only = data.get("read_only_mcp_prefixes", ["get", "list", "read", "search", "query", "status"])
        return mcp_action(tool).split("_")[0] in read_only
    if tool in WRITE_TOOLS:
        value = next((tool_input[f] for f in PATH_FIELDS if isinstance(tool_input.get(f), str) and tool_input[f]), None)
        home = rule_path(str(pathlib.Path.home()), None)
        return bool(value) and globs_match(pause.get("allow_write", []), [], rule_path(value, cwd), home)
    command = tool_input.get("command")
    if tool not in ("Bash", "PowerShell") or not isinstance(command, str) or tool_input.get("run_in_background"):
        return False
    if has_redirect(command, "powershell" if tool == "PowerShell" else "bash"):
        return False  # git log > a.py writes a file; 2>&1 is not a redirect to a file
    if reason(command, "powershell" if tool == "PowerShell" else "bash"):
        return False  # 5.0.0 KI-054: $(echo rm -rf x) looks like an allowed echo
    commands = list(simple_commands(FD_DUP.sub(" ", command), "powershell" if tool == "PowerShell" else "bash"))
    # 5.0.0 (KI-079): changing folder beside allowed commands is not work (cd sub && git status)
    moves = [c for c in commands if c[0] in CHANGE_DIR and len([w for w in c[1] if not w.startswith("-")]) <= 1]
    if moves and len(moves) == len(commands):
        return True
    commands = [c for c in commands if c not in moves]
    allowed = pause["allow_shell"][base_profile(profile)]
    return bool(commands) and all(any(re.fullmatch(r, " ".join([n] + [quote_blank(a) for a in rest]), re.I | re.S) for r in allowed)
                                  for n, rest in commands)


# 6.0.0 (KI-412): saving what is done. git add / commit in any order with looking (no --amend, no --no-verify: those change or
# skip something), and writing the files the next session reads
SAVE_GIT = r"git(?-i: -C \S+| --no-pager| -c user\.(?:name|email)=(?:\S+|'[^']*'|\"[^\"]*\"))* "
SAVING = {"pause": {"allow_write": ["**/RESUME_STATE*.md", "**/RESUME_HISTORY_*.md", "**/TASK_REPORT*.md"], "allow_shell": {p: [
    SAVE_GIT + r"(?:status|log|diff|show|rev-parse)(?!.*--output)(?: .*)?",
    SAVE_GIT + r"(?:add|commit)(?!.* (?:--amend|--no-verify|-n)(?: |$))(?: .*)?"] for p in ("worker", "director")}}}
# the text of a commit message written as a here-document whose end word is quoted (nothing in it runs), or a PowerShell '...' one. The first
# line that is the end word ends it: what stands after that line runs, so no such line may stand before the last one
FIXED_TEXT = {"bash": re.compile(r"\"\$\(cat <<-?[ \t]*(['\"])(\w+)\1[ \t]*\r?\n(?:(?![ \t]*\2[ \t]*\r?\n)[^\n]*\n)*[ \t]*\2[ \t]*\r?\n?[ \t]*\)\""),
              "powershell": re.compile(r"@'[ \t]*\r?\n(?:(?!'@)[^\n]*\n)*'@")}


def saving(call):
    """Does this call only save work: git add / commit, or a write to the resume file or the task report? Such a call runs at any
    time: paused, over the usage line, or repeated."""
    call = shell_view(call)
    data = call.get("tool_input") if isinstance(call.get("tool_input"), dict) else {}
    if isinstance(data.get("command"), str):
        call = {**call, "tool_input": {**data, "command": FIXED_TEXT["powershell" if call.get("tool_name") == "PowerShell" else "bash"].sub('"text"', data["command"])}}
        if not re.search(r"\bgit\b[^\n;|&]*\s(?:add|commit)(?![\w-])", call["tool_input"]["command"]):
            return False  # only looking saves nothing
    return pause_allows(SAVING, "worker", call)


def pause_verdict(call, data=None, profile="worker"):
    """5.0.0 (KI-060, KI-061, WO-410-32, KI-213): the one pause verdict of both pause paths, hook_guard.py --pause-flag
    and pause_ctl.py --hook pre-tool: True when the call may run while paused. Always: the reading tools
    (PAUSE_READ_TOOLS, WebFetch / WebSearch among them) and a `pause_ctl.py status|procs|stop` line; then the rules'
    pause section (its tools, read-only MCP tools, read-only shell lines, progress files). data None: the
    guard_rules.json beside this file; a file that cannot be read, or data with no pause section, leaves the first part."""
    tool = call.get("tool_name") if isinstance(call.get("tool_name"), str) else ""
    if tool in PAUSE_READ_TOOLS or pause_ctl_line(call) or saving(call):
        return True
    if data is None:
        try:
            data = load_rules(str(pathlib.Path(__file__).with_name("guard_rules.json")))
        except RulesError:
            return False
    return isinstance(data, dict) and isinstance(data.get("pause"), dict) and pause_allows(data, profile, call)


def pause_allowed_way(data=None):
    """5.0.0 KI-213 (C1A ruling 13): the `Allowed:` part of a pause block, named from what pause_verdict lets through."""
    pause = data.get("pause") if isinstance(data, dict) and isinstance(data.get("pause"), dict) else {}
    parts = ["reading (Read, Grep, Glob, WebFetch, WebSearch)"]
    listed = [n for n in pause.get("allow_tools") or [] if isinstance(n, str) and n not in PAUSE_READ_TOOLS]
    if listed:
        parts.append(f"the pause list's tools ({', '.join(listed[:3])}{' ...' if len(listed) > 3 else ''})")
    if pause.get("allow_mcp_read_only"):
        parts.append("read-only MCP tools")
    if pause.get("allow_shell"):
        parts.append("the pause list's read-only shell lines (such as git status / log / diff)")
    parts.append("`pause_ctl.py status|procs|stop`")
    writes = [w.replace("\\", "/").split("/")[-1] for w in pause.get("allow_write") or [] if isinstance(w, str) and w]
    if writes:
        parts.append("writing " + " or ".join(writes))
    return ", ".join(parts)


def pause_message(paused, data=None):
    """5.0.0 KI-213: the PAUSED message of both pause paths (hook_guard --pause-flag, pause_ctl hook pre-tool): who
    paused, when and why (the flag's (by, at, reason)), the rules' pause reason, then Allowed:."""
    pause = data.get("pause") if isinstance(data, dict) and isinstance(data.get("pause"), dict) else {}
    reason = pause.get("reason") if isinstance(pause.get("reason"), str) and pause["reason"].strip() else \
        "every write and every run waits until the pause is lifted"
    return f"PAUSED by {paused[0]} at {paused[1]}: {paused[2]}; {reason.strip().rstrip('.')}. Allowed: {pause_allowed_way(data)}"


def quote_blank(word):
    """parse() took the quotes off; put them back round a word that holds blanks, so a path with spaces stays one word."""
    if not re.search(r"\s", word):
        return word
    if '"' not in word:
        return '"' + word + '"'
    return "'" + word + "'" if "'" not in word else word


READY = None  # 6.1.0 (KI-517): safe_hook_guard.py puts here what fast_start.py knows; without it every rule is checked each time


def load_rules(path):
    try:
        raw = pathlib.Path(path).read_bytes()
        data = json.loads(raw.decode("utf-8-sig"))
    except (OSError, ValueError) as error:
        raise RulesError(f"cannot read {path}: {error}")
    if not isinstance(data, dict) or data.get("schema_version") != 1 or not isinstance(data.get("rules"), list) or not data["rules"]:
        raise RulesError(f"{path}: needs schema_version 1 and a non-empty rules list")
    key = READY.rules_key(raw) if READY else None
    if key is None or key not in READY.rules:  # the same text was looked at by the same program and had no problem
        problems = rules_problems(data)
        if problems:
            raise RulesError(f"{path}: " + "; ".join(problems))
        if key:
            READY.keep(key)
    for rule in data["rules"] if consent_command() else ():
        rule.update({key: ours(rule[key]) for key in ("reason", "allowed") if isinstance(rule.get(key), str)})
    return data


def rules_problems(data):
    """What is wrong with a rules file, as a list of strings."""
    seen, problems = set(), []
    for rule in data["rules"]:
        problems += rule_problems(rule, seen)
    for key in ("internal_report_tools", "read_only_mcp_prefixes", "mcp_no_question_servers"):
        if key in data and not string_list(data[key], empty=True):
            problems.append(f"{key} must be a list of strings")
    known = data.get("mcp_read", {})
    if not isinstance(known, dict) or any(k != "about" and not string_list(v, empty=True) for k, v in known.items()):
        problems.append("mcp_read must be {server: list of its tools to ask about}")
    if "pause" in data:
        problems += pause_problems(data["pause"])
    if "auto_pause" in data:
        problems += auto_pause_problems(data["auto_pause"])
    if "review" in data:
        problems += review_problems(data["review"])
    return problems


def as_list(value):
    return [value] if isinstance(value, dict) else list(value)


def command_name(word):
    return re.sub(r"\.exe$", "", re.split(r"[\\/]", word)[-1].lower())


def strip_wrappers(args, shell="bash"):
    """5.0.0 KI-212: (the words of the command that really runs, the wrappers taken off): NAME=value words, shell
    keywords (then / do / ! ..., KEYWORD_HEADS, not in cmd), and each wrapper with its options and their values
    (WRAPPER_VALUE_OPTS; `--` ends them, timeout also its duration, env -S its split string). command -v only
    prints a path ([]); env with nothing to run prints the environment, so env stays the command."""
    args, seen = list(args), []
    while args:
        low = args[0].lower()
        if re.fullmatch(r"\w+=.*", args[0], re.S) or shell != "cmd" and low in KEYWORD_HEADS:
            args = args[1:]
            continue
        if low not in WRAPPERS:
            break
        rest, opts = args[1:], WRAPPER_VALUE_OPTS.get(low, ())
        if low == "command" and rest[:1] and rest[0] in ("-v", "-V"):
            return [], seen + [low]
        while rest and rest[0].startswith("-") and len(rest[0]) > 1:
            if rest[0] == "--":
                rest = rest[1:]
                break
            if low == "env" and rest[0] in ("-S", "--split-string"):
                rest = (rest[1].split() if len(rest) > 1 else []) + rest[2:]
                break
            rest = rest[2:] if rest[0] in opts else rest[1:]
        if low == "env":
            while rest and re.fullmatch(r"\w+=.*", rest[0], re.S):
                rest = rest[1:]
            if not rest:
                break  # env with no command after it prints the environment
        if low == "timeout" and rest:
            rest = rest[1:]
        seen.append(low)
        args = rest
    return args, seen


class Args(list):
    """5.0.0 KI-212: the words after a command name, and the paths the command gets from elsewhere (piped): the names
    the commands before xargs wrote, the items a PowerShell pipeline hands on, what find hands to -exec."""
    piped = ()
    ps = False  # 5.1.0 (KI-296): a command of a PowerShell script
    text = False  # 5.1.0 (KI-296): 'set' alone is text in PowerShell (ps_shown reads & 'printenv')
    first = ""  # 6.0.0 (KI-369): the command name as written, for $T='x', which is no command
    cmd = False  # 6.0.0: a command of cmd.exe, which cuts its words at , ; and = too
    fed = ()  # 6.2.0 (KI-680): the commands before it in its pipe, as (name, Args)
    lead = ()  # 6.2.0 (KI-681): the NAME=value words in front of it
    values = None  # 6.2.0 (KI-681): the names the line has set (parse_seps)


PIPE_RESET = ("", ";", "&&", "||", "&", "\n", "$(", "`")
PIPE_ITEMS = {"get-childitem", "gci", "ls", "dir", "get-item", "gi", "resolve-path", "rvpa"}
PIPE_ITEM_OPTS = {"path": "path", "literalpath": "path", "lp": "path", "pspath": "path", "filter": "filter",
                  "include": "filter", "exclude": None, "depth": None, "attributes": None}
FIND_NAME = {"-name", "-iname"}
FIND_PATH = {"-path", "-ipath", "-wholename", "-iwholename"}
FIND_EXEC = ("-exec", "-execdir", "-ok", "-okdir")


def word_alts(word):
    return list(getattr(word, "alts", ()) or [word])


def ps_param(word, names):
    """(the PowerShell parameter a -Word names: exact or a unique prefix, else None; the value after a colon or
    None)."""
    key, colon, value = word[1:].partition(":")
    key = key.lower()
    found = [n for n in names if n.startswith(key)]
    name = key if key in names else found[0] if len(found) == 1 else None
    return name, (value if colon else None)


def piped_paths(name, rest, shell):
    """5.0.0 KI-212: the paths a command hands down a pipe to xargs (bash) or to the next cmdlet (PowerShell): find ->
    what it finds (find_paths); PowerShell Get-ChildItem / Get-Item / Resolve-Path -> path/filter (default .); bash ->
    its path words."""
    if name == "find":
        return find_paths(rest)
    if shell != "powershell":
        return [a for w in path_words(name, rest) for a in word_alts(w)]
    if name not in PIPE_ITEMS:
        return []
    found, places, i = {"path": [], "filter": []}, [], 0
    while i < len(rest):
        word, i = rest[i], i + 1
        if not (word.startswith("-") and len(word) > 1):
            places.append(word)
            continue
        param, value = ps_param(word, PIPE_ITEM_OPTS)
        if param in PIPE_ITEM_OPTS and value is None:
            value, i = (rest[i] if i < len(rest) else None), i + 1
        if PIPE_ITEM_OPTS.get(param) and value is not None:
            found[PIPE_ITEM_OPTS[param]] += word_alts(value)
    for kind, word in zip(("path", "filter"), places):
        found[kind] += word_alts(word)
    paths = found["path"] or ["."]
    return [p.rstrip("/\\") + "/" + f for p in paths for f in found["filter"]] or paths


def find_paths(rest):
    """5.0.0 KI-212: the paths find hands on (to -exec, xargs, a pipe): each start folder (default .), narrowed to
    start/NAME by -name / -iname or to the pattern of -path / -wholename; a test after ! / -not, or any -o / ,
    (another branch may take every file) does not narrow."""
    i = 0
    while i < len(rest) and (rest[i] in ("-H", "-L", "-P", "-D") or rest[i].startswith("-O")):
        i += 2 if rest[i] == "-D" else 1
    starts = []
    while i < len(rest) and not (rest[i].startswith("-") and len(rest[i]) > 1 or rest[i] in ("(", "!", ")")):
        starts += word_alts(rest[i])
        i += 1
    starts = starts or ["."]
    narrowed, negate = [], False
    while i < len(rest):
        word = rest[i]
        if word in FIND_EXEC:
            while i < len(rest) and rest[i] not in (";", "+"):
                i += 1
        elif word in ("-o", "-or", ","):
            return starts
        elif word in ("!", "-not"):
            negate = True
            i += 1
            continue
        elif word.lower() in FIND_NAME | FIND_PATH and i + 1 < len(rest):
            if not negate:
                narrowed += [s.rstrip("/\\") + "/" + rest[i + 1] for s in starts] if word.lower() in FIND_NAME \
                    else [rest[i + 1]]
            i += 1
        negate = False
        i += 1
    return narrowed or starts


def find_exec(rest, shell="bash", depth=0, values=None):
    """5.0.0 KI-212: (name, args) of each command find runs with -exec / -execdir / -ok / -okdir ... ; or +, its args
    carrying what find hands it (find_paths) as piped."""
    i = 0
    while i < len(rest):
        if rest[i] not in FIND_EXEC:
            i += 1
            continue
        j = i + 1
        while j < len(rest) and rest[j] not in (";", "+"):
            j += 1
        args = strip_wrappers(rest[i + 1:j], shell)[0]
        if args:
            name, inner_rest = command_name(args[0]), Args(args[1:])
            inner_rest.piped = tuple(find_paths(rest))
            yield name, inner_rest
            for inner in run_scripts(name, inner_rest):
                if depth < 8:
                    yield from simple_commands(*inner, depth + 1, run_values(name, inner_rest, values))
        i = j + 1


def run_scripts(name, rest):
    """5.0.0 KI-220: the (script, shell) a wrapper runs (string_run); a {} in the script of sh -c "cat {}" under
    find -exec / xargs -I {} becomes each path they hand on (args.piped, at most 16)."""
    inner = string_run(name, rest)
    piped = list(getattr(rest, "piped", ()))
    if not inner:
        return []
    if "{}" in inner[0] and piped:
        return [(inner[0].replace("{}", p), inner[1]) for p in piped[:16]]
    return [inner]


def run_values(name, rest, values):
    """5.0.0 KI-220: the names the script of bash -c SCRIPT NAME ARGS... sees: $0 NAME, $1.. ARGS, $@ / $* all
    ARGS. A word holding {} (find -exec, xargs -I {}) is each path the command is handed (args.piped); with no {},
    those paths come after the words (xargs adds them there). An ARG known only when it runs gives an unknown value.
    No ARGS, or not a shell: values as they are."""
    if name not in SHELL_NAMES:
        return values
    flag = next((k for k, a in enumerate(rest) if re.fullmatch(r"-[a-z]*c[a-z]*", a)), None)
    if flag is None:
        return values
    extra, piped = list(rest[flag + 2:]), list(getattr(rest, "piped", ()))
    params = [[str(w).replace("{}", p) for p in piped] if "{}" in w and piped
              else None if getattr(w, "unknown", False) else word_alts(w) for w in extra]
    if piped and not any("{}" in w for w in extra):
        params.append(piped)
    if not params:
        return values
    out = dict(values or {})
    for k, value in enumerate(params[:10]):
        out[str(k)] = value
    given = params[1:]
    out["@"] = out["*"] = None if any(p is None for p in given) else [a for p in given for a in p]
    return out


SHELL_WORD = re.compile(r"(?<![\w.-])(?:ba|z|da|k)?sh(?:\.exe)?(?![\w.-])")
READ_WORD = re.compile(r"(?:/[\w.+-]+)+|-{0,2}[A-Za-z][\w-]*")
DEFAULT_HEAD = re.compile(r"\$\{([A-Za-z_]\w*):?[-=]([^{}$`]+)\}")
ALIAS_MAKERS = ("set-alias", "sal", "new-alias", "nal")


def as_read(word):
    """6.2.0 (KI-674): a bash word as bash reads it, when a \\ stands before a plain character and what is left is a program, a word or an
    option: r\\m is rm. alts keeps the word as written. A path with a \\ (docs\\a.md) stays as it is: it is meant as one."""
    bare = getattr(word, "bare", None)
    if not bare or not READ_WORD.fullmatch(bare):
        return word
    out = Word(bare)
    out.quoted, out.dynamic, out.unknown, out.alts = word.quoted, word.dynamic, word.unknown, (bare, str(word))
    return out


def name_means(args, values, shell):
    """6.2.0 (KI-674): the commands a line runs when its first word is not the name of the program: an alias set earlier on the line, a name
    put together from variables ($A$B, r$B), ${NAME:-rm}. [] when the first word is the name."""
    head, rest = args[0], list(args[1:])
    key = "alias " + (head.lower() if shell == "powershell" else head)
    if key in values and not getattr(head, "quoted", False):
        said = values[key]
        made = [words for words in parse(said[0], shell) if words]
        out = [*made[:-1], [*made[-1], *rest]] if made else []
        return out if out and "alias " + str(out[-1][0]) != key else []
    if shell != "bash" or "$" not in head or getattr(head, "unknown", False) or getattr(head, "plain", False):
        return []
    default = DEFAULT_HEAD.fullmatch(head)
    if default:
        put = values.get(default.group(1))
        return [[*(Word(w) for w in (put[0] if put else default.group(2)).split()), *rest]]
    alts = list(getattr(head, "alts", ()))
    if not alts or any("$" in a for a in alts):
        return []
    # one value split at blanks (rm -rf), or one of several (for a in rm ls): both are read
    return [[*map(Word, alts), *rest], *([Word(a), *rest] for a in alts[1:] if not a.startswith("-"))]


def note_alias(name, rest, values, shell):
    """6.2.0 (KI-674): keeps the names alias / Set-Alias give a command, for the rest of the line; KI-680: and the files a variable was read from."""
    if shell == "powershell" and name.startswith("$") and rest[:1] == ["="] and len(rest) > 2:
        values["held " + name.strip("${}")] = [str(w) for w in rest[2:] if not w.startswith("-")]
    elif shell == "bash" and name in ("read", "mapfile", "readarray") and "<" in rest:
        cut = rest.index("<")
        values.update({"held " + str(w): [str(f) for f in rest[cut + 1:cut + 2]] for w in rest[:cut] if BASH_NAME.fullmatch(w)})
    if shell == "bash" and name == "alias":
        for word in rest:
            key, sign, said = str(word).partition("=")
            if sign and key and said:
                values["alias " + key] = [said]
    elif shell == "powershell" and name in ALIAS_MAKERS:
        given, free, k = {}, [], 0
        while k < len(rest):
            option = ps_param(rest[k], ("name", "value", "option", "scope", "description", "force", "passthru")) if rest[k].startswith("-") else None
            if option and option[0] in ("force", "passthru"):
                k += 1
            elif option:
                given[option[0]] = option[1] or (str(rest[k + 1]) if k + 1 < len(rest) else "")
                k += 1 if option[1] else 2
            else:
                free.append(str(rest[k]))
                k += 1
        alias = given.get("name") or (free.pop(0) if free else "")
        said = given.get("value") or (free.pop(0) if free else "")
        if alias and said:
            values["alias " + alias.lower()] = [said]


def shell_input(command):
    """6.2.0 (KI-674): the scripts a line hands a shell on its input: bash <<E ... E, sh -s <<E, bash <<< 'text'. A shell with -c or with a
    script file reads its input as data."""
    for text, bodies in line_segments(command, "bash"):
        for words in parse(text, "bash"):
            args = strip_wrappers([as_read(w) for w in words], "bash")[0]
            if not args or command_name(args[0]) not in SHELL_NAMES:
                continue
            given = [str(w) for w in args[1:]]
            here = next((k for k, w in enumerate(given) if w.startswith("<<")), len(given))
            flags = [w for w in given[:here] if w.startswith("-")]
            if any(re.fullmatch(r"-[a-z]*c[a-z]*", w) for w in flags):
                continue
            if len(flags) < here and not any(re.fullmatch(r"-[a-z]*s[a-z]*", w) for w in flags):
                continue
            yield from map(str, bodies)
            told = given[here] if here < len(given) else ""
            if told.startswith("<<<"):
                yield told[3:] or "".join(given[here + 1:here + 2])


def simple_commands(command, shell="bash", depth=0, values=None, scripts=None):
    """(name, args) of every simple command of a line, also those a wrapper runs (bash -c, cmd /c, eval, ...).
    5.0.0 KI-212: after then / do / ! and wrapper options (strip_wrappers), the commands find -exec runs, and with
    the paths each one gets from a pipe (xargs, a PowerShell pipeline) or from find in args.piped; names set
    earlier on the line are kept in values for the rest of it. 5.1.0 (KI-296): scripts: a list that gets each
    PowerShell script of the line (ps_shown reads them whole); args.ps marks a command of one."""
    values = {} if values is None else values
    pipes, feeds = {}, {}
    if shell == "powershell" and scripts is not None:
        scripts.append(command)
    found = [(getattr(args, "depth", 0), before, args) for before, args in parse_seps(command, shell, values)]
    if shell == "bash" and "<<" in command and depth < 8 and SHELL_WORD.search(command):
        for script in shell_input(command):
            yield from simple_commands(script, shell, depth + 1, values, scripts)
    while found:
        level, before, args = found.pop(0)  # 5.0.0 KI-220: a command inside a $(...) has a pipe of its own
        if before in PIPE_RESET:
            pipes[level], feeds[level] = [], []
        piped, fed = pipes.setdefault(level, []), feeds.setdefault(level, [])
        lead = tuple(str(w) for w in itertools.takewhile(lambda w: re.match(r"[A-Za-z_]\w*=", w), args)) if shell == "bash" else ()
        args, wrappers = strip_wrappers([as_read(w) for w in args] if shell == "bash" else args, shell)
        if not args:
            continue
        stands_for = name_means(args, values, shell)
        if stands_for:
            found[:0] = [(level, before if k == 0 else ";", words) for k, words in enumerate(stands_for)]
            continue
        name, rest = command_name(args[0]), Args(args[1:])
        note_alias(name, rest, values, shell)
        rest.ps, rest.cmd, rest.first = shell == "powershell", shell == "cmd", str(args[0])
        rest.text = rest.ps and not rest and getattr(args[0], "quoted", False)
        rest.fed, rest.lead, rest.values = tuple(fed), lead, values
        fed.append((name, rest))
        if "xargs" in wrappers or shell == "powershell":
            rest.piped = tuple(piped)
        yield name, rest
        piped += piped_paths(name, rest, shell)
        if shell == "powershell" and all(getattr(w, "quoted", False) and not w.unknown for w in args):
            # 5.0.0 KI-220: '.env', 'x' | ForEach-Object { Get-Content $_ } hands the strings on
            piped += [a for w in args for a in word_alts(w) if a]
        if name == "find":
            yield from find_exec(rest, shell, depth, values)
        for inner in run_scripts(name, rest):
            if depth < 8:
                yield from simple_commands(*inner, depth + 1, run_values(name, rest, values), scripts)


OPTS_WITH_VALUE.update({"oc": OPTS_WITH_VALUE["kubectl"], "podman": OPTS_WITH_VALUE["docker"], "podman-compose": OPTS_WITH_VALUE["docker-compose"]})


def positional(name, rest):
    """The words of a command that are not options (git -C dir / gh -R repo skip their value too), lower case."""
    out, i, with_value = [], 0, OPTS_WITH_VALUE.get(name, set())
    while i < len(rest):
        if rest[i].startswith("-") and len(rest[i]) > 1:
            i += 2 if rest[i] in with_value else 1
        else:
            out.append(rest[i].lower())
            i += 1
    return out


def searched(m, rest):
    """The texts an arg_search looks in: the words, and for a "shown" match also what a name set earlier on the line
    stands for (5.1.0 KI-296: k=$API_KEY; echo $k shows the key). A "sql" match (6.0.0 KI-475) reads those too, without the text in '...'."""
    if m.get("sql"):
        return [no_literals(str(t)) for a in rest for t in (a, *getattr(a, "alts", ()))]
    return [t for a in rest for t in ((a, *getattr(a, "alts", ())) if m.get("shown") else (a,))]


def no_literals(text):
    """SQL without what stands in '...': SELECT 'drop table x' drops nothing. A text in which a quote may end in another way, or which may run
    a quoted text, stays as it is."""
    if text.count("'") % 2 or re.search(r"[\\\"`$#]|--|/\*|\b(?i:execute|exec|prepare|perform|eval|query\w*|dblink\w*|sp_executesql|system)\b", text):
        return text
    return re.sub(r"'[^']*'", "''", text)


def fed_text(line, shell):
    """6.0.0 (KI-475): (program, Args of the text it reads) of each program of a line whose input is written on the line too: a here-document,
    or echo / printf before the |. LINE: with its here-documents."""
    for text, bodies in line_segments(line, shell):
        commands = list(simple_commands(FD_DUP.sub(" ", text), shell))
        told = [str(b) for b in bodies] + ([" ".join(map(str, r)) for n, r in commands if n in ("echo", "printf", "write-output")] if "|" in text else [])
        for name, _ in commands if told else ():
            yield name, Args(["\n".join(told)])


# 6.2.0 (KI-680): options whose value stays here: what signs in, what is written, what is left out, a text
KEPT_HERE = {"-i", "-o", "--output", "--output-document", "--cacert", "--cert", "--key", "-E", "--netrc-file", "-K", "--config", "--kubeconfig", "--env-file", "--exclude",
             "--exclude-from", "--identity-file", "-CAfile", "-cert", "-key", "-out"}
KEPT_TEXT = {"wget": {"-O"}, "git":{"-m", "--message", "--author", "--date"}, "gh": {"-t", "--title", "-b", "--body", "-n", "--notes", "-d", "--desc", "-R", "--repo"}}
NET_SENDS = re.compile(r"(?i)\.(?:Upload(?:File|String|Data)|PostAsync|PutAsync|SendAsync)(?:TaskAsync|Async)?\(|\[(?:System\.)?IO\.File\]::Read")
LOCAL_URL = re.compile(r"(?i)^['\"]?(?:https?://)?(?:localhost|127\.0\.0\.1|\[::1\])(?=[:/'\"]|$)")


def set_before(rest):
    """NAME=value of each variable set in front of a command or earlier on the line."""
    return [*getattr(rest, "lead", ()), *(f"{str(k).removeprefix('env:')}={v[0]}" for k, v in (getattr(rest, "values", None) or {}).items() if v and " " not in k)]


def sent_words(name, rest):
    """6.2.0 (KI-680): the files a program that sends may send: its words, what stands after @, < or = in one (f=@.env, -d@.env, src=.env), and the files read by
    the commands before it in its pipe. Not an option's value that stays here (KEPT_HERE), not a text with blanks, not a file on the other machine (host:/x/.env)
    and nothing at all when the only address is this machine."""
    urls = [w for w in rest if re.match(r"(?i)https?://", w) or LOCAL_URL.match(w)]
    if urls and all(LOCAL_URL.match(u) for u in urls):
        return []
    out, skip, copied = [], False, False
    for word in rest:
        if copied:  # scp host:/app/.env .env brings it here: what stands after the other machine is where it goes
            break
        copied = name in COPIES and not skip and bool(re.match(r"(?i)(?!file:)(?:[\w.@-]{2,}:|[a-z][\w+.-]*://)", word))
        if skip:
            skip = False
            continue
        head, sign, _ = word.partition("=")
        if head in KEPT_HERE or head in KEPT_TEXT.get(name, ()):
            skip = not sign
            continue
        for key in re.findall(r"\$\{?(\w+)", word):  # a name that holds what was read from a file: read x < .env; $b = Get-Content .env
            out += (getattr(rest, "values", None) or {}).get("held " + (key.lower() if rest.ps else key)) or ()
        for text in word_alts(word) if name not in ("sftp", "ftp", "lftp") else re.split(r"[\s;]+", word):  # these take their own commands: put .env
            if re.search(r"\s", text) or re.match(r"(?i)(?!file:)[a-z][\w+.-]*://", text):
                continue
            pieces = [text.removeprefix("file://"), *re.split(r"[@<=,;'\"{}]+", text)[1:], *([text[2:]] if re.match(r"-\w[^-\w]", text) else [])]
            out += [p for p in pieces if p and not p.startswith("-") and not re.match(r"[\w.-]{2,}:", p)]
    out += [w for n, words in getattr(rest, "fed", ()) for w in path_candidates(n, words)]
    return [*out, *getattr(rest, "piped", ())]


# 6.2.0 (KI-680): what is looked for inside a folder; a .pem or a secrets.* there is mostly a certificate of a package or a source file
IN_FOLDERS = ("**/.env", "**/.env.*", "**/.envrc", "**/id_rsa", "**/id_ecdsa", "**/id_ed25519", "**/.aws/credentials", "**/.git-credentials", "**/.pypirc", "**/.netrc",
              "**/_netrc", "**/.claude/.credentials.json", "**/credentials.json")
NOT_SECRET = ("**/.env.example", "**/.env.sample", "**/.env.template", "**/.env.dist")
COPIES = {"scp", "rsync", "rclone", "aws", "gsutil", "azcopy", "s3cmd", "mc", "docker", "podman", "kubectl", "oc"}  # source first, then where it goes
FOLDER_SENDERS = COPIES - {"docker", "podman", "kubectl", "oc"}
PACKERS = {"tar", "zip", "7z"}


def secrets_below(folder, home, left=3000):
    """The credential files in a folder, four levels down, LEFT entries at most; what a package manager or git put there is not looked at."""
    found, todo = [], [(folder, 0)]
    while todo and left > 0:
        here, deep = todo.pop(0)
        try:
            entries = sorted(os.scandir(here), key=lambda e: e.name)
        except OSError:
            continue
        for entry in entries:
            left -= 1
            if entry.is_dir(follow_symlinks=False):
                if deep < 3 and entry.name not in (".git", "node_modules", ".venv", "venv", "site-packages", "__pycache__"):
                    todo.append((entry.path, deep + 1))
            elif globs_match(IN_FOLDERS, NOT_SECRET, rule_path(entry.path, None), home):
                found.append(entry.path)
    return found


def sent_folder(name, rest, cwd, home):
    """A folder that is sent as a whole and holds a credential file no --exclude names."""
    packed = [w for n, words in getattr(rest, "fed", ()) if n in PACKERS for w in path_candidates(n, words)]
    words = packed if packed else sent_words(name, rest) if name in FOLDER_SENDERS else []
    folders = {arg_path(w, cwd) for w in words if cwd and not WILDCARD.search(w)}
    text = [w for n, words in (*getattr(rest, "fed", ()), (name, rest)) for w in words]
    left_out = [v.strip("'\"/") for w, after in zip(text, [*text[1:], ""]) if re.match(r"-x$|--exclude(?:=|$)", w) for v in [w.partition("=")[2] or after]]
    return any(not any(fnmatch.fnmatch(pathlib.PurePath(f).name, pathlib.PurePath(p).name) for p in left_out if p)
               for folder in folders if os.path.isdir(folder) for f in secrets_below(folder, home))


def added_secrets(rest, cwd, home):
    """`git add` of a folder, of -A or of * that would put a credential file into the version for the first time: it is there, git does not know it yet and, without
    -f, no .gitignore holds it back. Asked only when the folder has such a file."""
    folder = git_place(rest, cwd)
    words = git_split(rest)[1]
    if not folder:
        return False
    flags = [w for w in words if w.startswith("-")]
    named = [w for w in words if not w.startswith("-")]
    force = any(w == "--force" or re.fullmatch(r"-[A-Za-z]*f[A-Za-z]*", w) for w in flags)
    places = [arg_path(w.rstrip("*") or ".", folder) for w in named] or ([folder] if any(w == "--all" or re.fullmatch(r"-[A-Za-z]*A[A-Za-z]*", w) for w in flags) else [])
    for place in places:
        for file in secrets_below(place, home) if os.path.isdir(place) else ():
            if git_text(folder, "ls-files", "--error-unmatch", "--", file) is None and (force or git_text(folder, "check-ignore", "-q", "--", file) is None):
                return True
    return False


def sent_environment(name, rest):
    """6.2.0 (KI-680): all variables go into the pipe of a program that sends: printenv | curl -d @-."""
    return any(n in ("env", "printenv", "set") and not w or n in ("get-childitem", "gci", "dir", "ls") and any(re.fullmatch(r"(?i)env:[\\/]?", x) for x in w)
               for n, w in getattr(rest, "fed", ()))


def shell_match(m, name, rest, cwd=None, home=""):
    """cmd: regexes for the whole command name (lower case); args: the first non-option words in turn; flags /
    not_flags: regexes, some / no word must match whole; bare: no words at all; arg_search: a regex found in some word;
    6.0.0 (KI-475): args_search: as args, a regex for each word; word_search: a regex for some non-option word, whole;
    path_args: some non-option word, as a path from the hook cwd, matches a glob (and no path_except glob)."""
    if not any(re.fullmatch(c, name, re.I) for c in m["cmd"]):
        return False
    words = positional(name, rest)
    if len(words) < len(m.get("args", [])) or any(words[k] not in [w.lower() for w in alts] for k, alts in enumerate(m.get("args", []))):
        return False
    if m.get("bare") and rest:
        return False
    if len(words) < len(m.get("args_search", [])) or any(not re.fullmatch(r, w) for r, w in zip(m.get("args_search", []), words)):
        return False
    if m.get("word_search") and not any(re.fullmatch(r, w) for r in m["word_search"] for w in words):
        return False
    if m.get("arg_search") and not any(re.search(r, a) for r in m["arg_search"] for a in searched(m, rest)):
        return False
    if m.get("env_search") and not any(re.search(r, a) for r in m["env_search"] for a in (*set_before(rest), *(w for w in rest if w.startswith("--")))):
        return False
    if m.get("sends"):
        if m.get("path_args") and not sent_environment(name, rest) and not any(
                path_word_hit(m["path_args"], m.get("path_except", []), a, cwd, home) for a in sent_words(name, rest)) and not sent_folder(name, rest, cwd, home):
            return False
    elif m.get("adds"):
        if not added_secrets(rest, cwd, home):
            return False
    elif m.get("path_args") and not any(path_word_hit(m["path_args"], m.get("path_except", []), a, cwd, home)
                                        for a in path_candidates(name, rest)):
        return False
    hit = lambda key: any(re.fullmatch(f, a, re.I) for f in m.get(key, []) for a in rest)
    return (not m.get("flags") or hit("flags")) and not hit("not_flags")


def opt_kinds(pattern=(), pattern_file=(), file=(), value=()):
    return {**dict.fromkeys(value, "value"), **dict.fromkeys(file, "file"), **dict.fromkeys(pattern_file, "pattern_file"),
            **dict.fromkeys(pattern, "pattern")}


GREP_VALUES = ("--max-count", "--context", "--after-context", "--before-context", "--include", "--exclude",
               "--exclude-dir", "--label", "--binary-files", "--devices", "--directories", "--group-separator")
# 5.0.0 KI-212: per search command, what each option takes: "pattern" (the pattern is given, so every other word is a
# file), "pattern_file" (a file that holds the pattern), "file" (a file), "value" (not a file); short letters may be
# clustered (-rne x: the first letter with a value takes the rest of the word or the next word)
SEARCH_OPTS = {
    "grep": {"style": "posix", "short": opt_kinds("e", "f", (), "ABCmdD"),
             "long": opt_kinds(("--regexp",), ("--file",), ("--exclude-from",), GREP_VALUES)},
    "rg": {"style": "posix", "short": opt_kinds("e", "f", (), "ABCmgtTjMdEr"),
           "long": opt_kinds(("--regexp",), ("--file",), ("--ignore-file", "--exclude-from"), GREP_VALUES + (
               "--glob", "--iglob", "--type", "--type-not", "--threads", "--max-columns", "--encoding", "--replace",
               "--max-depth", "--max-filesize", "--sort", "--sortr", "--type-add", "--type-clear", "--pre", "--pre-glob",
               "--color", "--colors", "--context-separator", "--field-match-separator", "--path-separator"))},
    "sed": {"style": "posix", "short": opt_kinds("e", "f", (), "l"),
            "long": opt_kinds(("--expression",), ("--file",), (), ("--line-length",))},
    "awk": {"style": "posix", "short": opt_kinds("e", "f", (), "Fvil"),
            "long": opt_kinds(("--source",), ("--file",), (), ("--field-separator", "--assign", "--include", "--load"))},
    "select-string": {"style": "ps", "params": opt_kinds(("pattern",), (), ("path", "literalpath", "pspath", "lp"), (
        "include", "exclude", "encoding", "context", "culture", "inputobject")), "switches": (
        "simplematch", "casesensitive", "quiet", "list", "noemphasis", "notmatch", "allmatches", "raw")},
    "findstr": {"style": "slash"},
}
SEARCH_OPTS.update(egrep=SEARCH_OPTS["grep"], fgrep=SEARCH_OPTS["grep"], gsed=SEARCH_OPTS["sed"], gawk=SEARCH_OPTS["awk"],
                   sls=SEARCH_OPTS["select-string"])
PS_PATH_COLON = re.compile(r"(?i)-(?:path|literalpath|lp|pspath|filepath):")


def search_posix(spec, rest):
    """(words that may be files, whether an option gave the pattern) of a grep / rg / sed / awk command."""
    out, given, i, ended = [], False, 0, False
    while i < len(rest):
        word, i = rest[i], i + 1
        if ended or not word.startswith("-") or word == "-":
            out.append(word)
            continue
        if word == "--":
            ended = True
            continue
        kind, value = None, None
        if word.startswith("--"):
            opt, eq, value = word.partition("=")
            kind = spec["long"].get(opt)
            if kind and not eq:
                value, i = (rest[i] if i < len(rest) else None), i + 1
        else:
            for k in range(1, len(word)):
                kind = spec["short"].get(word[k])
                if kind:
                    value = word[k + 1:] or None
                    if value is None:
                        value, i = (rest[i] if i < len(rest) else None), i + 1
                    break
        given = given or kind in ("pattern", "pattern_file")
        if kind in ("pattern_file", "file") and value:
            out.append(value)
    return out, given


def search_ps(spec, rest):
    """(words that may be files, whether -Pattern gave the pattern) of Select-String (exact or unique-prefix names,
    -Name:value)."""
    out, given, i = [], False, 0
    names = tuple(spec["params"]) + tuple(spec["switches"])
    while i < len(rest):
        word, i = rest[i], i + 1
        if not (word.startswith("-") and len(word) > 1):
            out.append(word)
            continue
        param, value = ps_param(word, names)
        kind = spec["params"].get(param)
        if kind is None:
            continue
        if value is None:
            value, i = (rest[i] if i < len(rest) else None), i + 1
        given = given or kind == "pattern"
        if kind == "file" and value:
            out.append(value)
    return out, given


def search_slash(spec, rest):
    """(words that may be files, whether /c: or /g: gave the pattern) of findstr (/x or -x switches)."""
    out, given = [], False
    for word in rest:
        if len(word) > 1 and word[0] in "/-":
            key, _, value = word[1:].partition(":")
            key = key.lower()
            given = given or key in ("c", "g")
            if key in ("g", "f") and value:
                out.append(value)
            elif key == "d":
                out += [p for p in value.split(";") if p]
            continue
        out.append(word)
    return out, given


def path_words(name, rest):
    """5.0.0 (KI-156): the words of a command that may name a file: not an option, not an option's value, not a URL,
    and not the pattern of a search command (grep PATTERN FILE ...; with -e / -f / --regexp / -Pattern every word is
    a file). 5.0.0 KI-212: a search command's options come from SEARCH_OPTS, so the pattern of grep -e .env docs /
    --include "*.md" / Select-String -Pattern is never a file while grep -f FILE / -Path FILE are; a PowerShell
    -Path:FILE value counts too."""
    spec = SEARCH_OPTS.get(name)
    if spec is not None:
        style = {"ps": search_ps, "slash": search_slash}.get(spec["style"], search_posix)
        out, given = style(spec, rest)
        if not given and out:
            out = out[1:]
        return [w for w in out if not URL_WORD.match(w)]
    rest = without_common(rest)
    out, i, with_value = [], 0, OPTS_WITH_VALUE.get(name, set())
    while i < len(rest):
        if rest[i].startswith("-") and len(rest[i]) > 1:
            colon = PS_PATH_COLON.match(rest[i])
            if colon and rest[i][colon.end():]:
                out.append(rest[i][colon.end():])
            i += 2 if rest[i] in with_value else 1
            continue
        out.append(rest[i])
        i += 1
    given = any(a in ("-e", "-f", "--regexp", "--file", "--expression") or a.startswith(("--regexp=", "--file=", "--expression="))
                or re.fullmatch(r"-[A-Za-z]*[ef]", a) or a.lower() in ("-pattern", "-literalpath", "-path") for a in rest)
    if name in PATTERN_FIRST and out and not given:
        out = out[1:]
    return [w for w in out if not URL_WORD.match(w)]


def path_candidates(name, rest):
    """5.0.0 KI-212: every path a command may read: each path word as the shell may expand it ($f set earlier on the
    line, a,b), and the paths a pipe or find hands it (args.piped)."""
    return [a for w in path_words(name, rest) for a in word_alts(w)] + list(getattr(rest, "piped", ()))


def path_word_hit(globs, excepts, word, cwd, home):
    """5.0.0 (KI-082): a path word matches the globs as itself, or, with * ? [, through the files it expands to now or
    through a literal part that names a secret file (.en* can only be meant for .env); ~/.ssh as a folder counts when
    a glob holds the folder (**/.ssh)."""
    full = arg_path(word, cwd)
    if globs_match(globs, excepts, full, home):
        return True
    if not WILDCARD.search(word):
        return False
    import glob as globmod  # noqa: PLC0415
    import fnmatch  # noqa: PLC0415
    try:
        found = globmod.glob(full, recursive=False, include_hidden=True) if sys.version_info >= (3, 11) else globmod.glob(full)
    except (OSError, ValueError, re.error):
        found = []
    if any(globs_match(globs, excepts, rule_path(f, None), home) for f in found[:500]):
        return True
    parts = full.split("/")
    if not re.search(r"[^*?\[\]]{2}", parts[-1]):
        return False  # a bare * or *.* names nothing by itself; only what it expands to counts
    for g in globs:
        written = re.sub(r"\*\*/", "", g.replace("\\", "/"))
        written = written[2:] if written.startswith("~/") else written
        sample = written.replace("**", "x").replace("*", "x").replace("?", "x")
        names = [s for s in sample.split("/") if s]
        if not names or len(parts) < len(names):
            continue
        tail = parts[-len(names):]
        same = all(fnmatch.fnmatchcase(s.lower(), t.lower()) for s, t in zip(names, tail))
        if same and any(WILDCARD.search(t) for t in tail) and names_secret(written, tail) and \
                globs_match(globs, excepts, "/".join(parts[:-len(names)] + names), home):
            return True
    return False


def names_secret(written, tail):
    """5.0.0 C2A (KI-082b): a wildcard word that fits a secret glob's sample only counts when its written part names
    that secret, not just its file type. `*.json` fits credentials.json, but so does every JSON file: `cat *.json`
    in a folder without credentials.json is ordinary work (what it really expands to is checked before this).
    Counts: the secret's own name is a wildcard apart from its type (*.pem, id_rsa*, .ssh/**: the type is the
    secret); a folder of the word is written out and fits the glob's folder (.claude/*.json, .aws/cred*); or a
    written piece of the word's last name, without the secret's file type, is 2+ characters of the secret's name
    (cred*.json, .en*, secr*)."""
    last = [s for s in written.split("/") if s][-1]
    body = last[1:] if last.startswith(".") else last
    stem, dot, ext = body.rpartition(".")
    stem, ext = (stem, "." + ext) if dot else (body, "")
    if last == "**" or WILDCARD.search(stem):
        return True
    if any(not WILDCARD.search(t) for t in tail[:-1]):
        return True
    for piece in re.split(r"\*|\?|\[[^\]]*\]", tail[-1].lower()):
        if ext and not WILDCARD.search(ext) and piece.endswith(ext.lower()):
            piece = piece[:-len(ext)]
        if len(piece) >= 2 and piece in last.lower():
            return True
    return False


def arg_path(word, cwd):
    """A command word as rule_path gives it: $VAR, ${VAR}, %VAR% and PowerShell $env:VAR expanded first."""
    word = re.sub(r"\$\{env:(\w+)\}|\$env:(\w+)", lambda v: os.environ.get(v.group(1) or v.group(2), v.group(0)), word,
                  flags=re.I)
    for var in ("HOME", "USERPROFILE"):  # 5.0.0 KI-212: a hook may run without them; they still mean the home folder
        if var not in os.environ:
            word = re.sub(r"\$\{%s\}|\$%s(?!\w)|%%%s%%" % (var, var, var), lambda v: str(pathlib.Path.home()), word,
                          flags=re.I if os.name == "nt" else 0)
    return rule_path(os.path.expandvars(word), cwd)


def rule_path(value, cwd):
    """A tool's path as an absolute, resolved path with / separators (lower case on Windows)."""
    text = os.path.expanduser(plain(value) or value)
    try:
        full = canonical(text, cwd)
    except (OSError, ValueError, RuntimeError):
        full = os.path.normcase(os.path.abspath(os.path.join(cwd or os.getcwd(), text)))
    return full.replace("\\", "/")


CLAUDE_CONFIG = "{claude_config}/"


def glob_regex(glob, home):
    """~/x is under the home folder, **/x at any depth, anything else is a whole absolute path; * stays in one folder.
    5.0.0 (C2W): {claude_config}/x is under ~/.claude or under the folder CLAUDE_CONFIG_DIR names (Claude Code keeps
    its settings and session transcripts there when it is set), so G54 also covers a moved config folder."""
    glob, prefix = glob.replace("\\", "/"), ""
    if glob.startswith(CLAUDE_CONFIG):
        moved = os.environ.get("CLAUDE_CONFIG_DIR")
        roots = [re.escape(home.rstrip("/")) + r"/\.claude"] + ([re.escape(rule_path(moved, None).rstrip("/"))] if moved else [])
        glob, prefix = glob[len(CLAUDE_CONFIG):], "(?:" + "|".join(roots) + ")/"
    elif glob.startswith("~/"):
        glob, prefix = glob[2:], re.escape(home.rstrip("/")) + "/"
    out, i = prefix, 0
    while i < len(glob):
        if glob.startswith("**/", i):
            out, i = out + "(?:.*/)?", i + 3
        elif glob.startswith("**", i):
            out, i = out + ".*", i + 2
        else:
            out, i = out + {"*": "[^/]*", "?": "[^/]"}.get(glob[i], re.escape(glob[i])), i + 1
    return re.compile(out, re.I if os.name == "nt" else 0)


# 5.1.0 (KI-329, the cause of KI-284): a project folder under projects/, or projects/ itself, may be a link (a junction
# or a symlink) to a folder elsewhere. rule_path resolves it, so a rule on ~/.claude/projects/... saw a path outside and
# did not match, whichever of the two places the command named. Both places count now. Shared: doctor.py and
# usage_report.py use these functions too, and a variant's own hook can load this file instead of keeping a copy.
def project_links(projects):
    """[(name, real folder)] of the project folders under projects/ that are links. A link to a whole drive is left out:
    it would make every file on the drive a transcript."""
    found = []
    try:
        children = list(os.scandir(projects))
    except OSError:
        return found
    for child in children:
        try:
            flags = getattr(child.stat(follow_symlinks=False), "st_file_attributes", 0)
            if child.is_symlink() or flags & 0x400:  # FILE_ATTRIBUTE_REPARSE_POINT (a junction)
                real = os.path.realpath(child.path)
                if os.path.isdir(real) and os.path.dirname(real) != real:
                    found.append((child.name, real))
        except OSError:
            continue
    return found


def transcript_roots(projects):
    """The folders the host keeps transcripts in: projects/ itself, and the real folder of each project folder that is a
    link. The place comes from the link the host has, not from what a command says."""
    return [os.path.realpath(projects)] + [real for _, real in project_links(projects)]


def transcript_folders(projects):
    """[(folder, names)]: each project folder under projects/ once, with every name it has there (its own, the ones of
    links to it, and the name of the real folder)."""
    links = dict(project_links(projects))
    found = {}
    for child in sorted(pathlib.Path(projects).iterdir()):
        if child.is_dir():
            real = links.get(child.name) or os.path.join(os.path.realpath(projects), child.name)
            found.setdefault(os.path.normcase(real), (child, set()))[1].update((child.name, os.path.basename(real)))
    return list(found.values())


PROJECTS_GLOB = re.compile(r"(?:~/\.claude|\{claude_config\})/projects(?:/[^/]*/?|$)")
def transcript_links(projects):
    """6.0.0 (KI-402): [(real file, "project/name.jsonl")] of the transcripts right below a project folder that are links
    themselves. Asked only for a file whose name ends as a transcript's."""
    found = []
    for folder in transcript_projects(projects):
        try:
            found += [(os.path.realpath(e.path), f"{os.path.basename(folder)}/{e.name}") for e in os.scandir(folder)
                      if e.name.lower().endswith(".jsonl") and e.is_symlink()]
        except OSError:
            continue
    return found


def transcript_projects(projects):
    try:
        return [e.path for e in os.scandir(projects) if e.is_dir()]
    except OSError:
        return []


LINKED = {}  # projects/ as the rules write it -> [(real folder, the same folder as the rules write it)]; one look per run


def both_places(target, home):
    """The path, and the same file as it is named under projects/ when it lies in a folder a link there points to."""
    out, moved = [target], os.environ.get("CLAUDE_CONFIG_DIR")
    for base in [home.rstrip("/") + "/.claude"] + ([rule_path(moved, None).rstrip("/")] if moved else []):
        base += "/projects"
        if base not in LINKED:
            links = [(real, base + "/" + name) for name, real in project_links(base)]
            LINKED[base] = [(rule_path(real, None).rstrip("/"), at) for real, at in links + [(os.path.realpath(base), base)]]
        for real, at in LINKED[base]:
            if real != at and (target.rstrip("/") == real or target.startswith(real + "/")):
                out.append(at + target[len(real):])
        if target.lower().endswith(".jsonl"):
            if base + "/*" not in LINKED:
                LINKED[base + "/*"] = [(rule_path(real, None), base + "/" + name) for real, name in transcript_links(base)]
            out += [at for real, at in LINKED[base + "/*"] if real == target]
    return out


def globs_match(globs, excepts, target, home):
    places = [target]
    # the links are looked up only for a path that ends as the glob does below the project folder, or is a folder where
    # the glob names the project folder itself: a user can have a hundred links, and an ordinary file must not wait
    if any(m and (os.path.isdir(target) if m.end() == len(g) else glob_regex("**/" + g[m.end():], home).fullmatch(target))
           for g in (*globs, *excepts) for m in [PROJECTS_GLOB.match(g)]):
        places = both_places(target, home)
    hit = lambda patterns: any(glob_regex(g, home).fullmatch(p) for g in patterns for p in places)
    return hit(globs) and not hit(excepts)


def path_match(m, tool, targets, home):
    return tool in m["tools"] and any(globs_match(m["globs"], m.get("except", []), t, home) for t in targets if t)


def mcp_action(tool):
    """The action part of an MCP tool name as lower-case words joined by _ (createPullRequest -> create_pull_request)."""
    action = re.sub(r"([a-z0-9])([A-Z])", r"\1_\2", tool.rsplit("__", 1)[-1])
    return re.sub(r"[^a-z0-9]+", "_", action.lower()).strip("_")


def mcp_call(call):
    """6.0.0 (KI-410): the call of a wrapper tool (Antigravity's call_mcp_tool) as the call of the MCP tool it names, with that
    tool's input; any other call as it is."""
    given = call.get("tool_input")
    if call.get("tool_name") != "call_mcp_tool" or not isinstance(given, dict):
        return call
    named = {re.sub(r"[^a-z]", "", str(k).lower()): v for k, v in given.items()}
    inner = named.get("arguments", named.get("args", named.get("input")))
    if isinstance(inner, str):
        try:
            inner = json.loads(inner)
        except ValueError:
            inner = {}
    tool, server = (str(named.get(k) or named.get(k[:-4]) or "unknown").strip() for k in ("toolname", "servername"))
    return dict(call, tool_name=f"mcp__{server}__{tool}", tool_input=inner if isinstance(inner, dict) else {})


def mcp_match(m, action, read_only, tool=""):
    """Does the match name this tool (`tools`: whole names), or a word of its name (`words`, not when the name begins with a
    reading word)? Words are a guess: the rules of this pack only ask about them (decision look); a rules file of the user's
    own may still stop on words he chose."""
    if action is None:
        return False
    if any(fnmatch.fnmatchcase(tool, pattern) for pattern in m.get("tools", [])):
        return True
    words = action.split("_")
    named = [w for w in m.get("words", []) if (f"_{w}_" in f"_{action}_" if "_" in w else w in words)]
    if words[0] in read_only:  # check_out, get_rid: here the first word is part of the deed (6.1.0, KI-517)
        named = [w for w in named if action.startswith(w + "_") or action == w]
        return any(w.startswith(words[0] + "_") for w in named)
    return bool(named)


# 6.0.0 (KI-410): a name that begins so and joins nothing on (get_order, list_comments) is not held for a word in it. The words 5.1.0 did not
# know (read_only_mcp_prefixes of the rules file are the ones it did) excuse no name it stopped: view_update_settings waits (KI-419).
# 6.1.0 (KI-517): it is no proof either (check_out_cart pays, get_rid_of_file deletes): the first call to a server asks whatever its name is
MCP_READING = {"get", "list", "read", "search", "query", "status", "find", "fetch", "describe", "show", "view", "lookup", "count", "check",
               "guide", "help", "wait"}
MCP_ASK = "請看這個工具會做什麼；會花錢、寄出、刪除、公開或改設定的，使用者同意過嗎？"


def lasting_yes(tool, own, kind=None):
    """6.0.0 (KI-410): what the Director does when the project says OWN, no questions about MCP tools, and this tool still waits: the rule
    counts, by one lasting record that rests on the user's own words (consent.py grant --always)."""
    if kind == "刪除":  # consent.py takes no lasting yes for it
        return "專案規則寫了外掛工具不用問；會刪東西的例外，每次都要列清單問使用者。"
    source = own.get("source") or ""
    line = source if re.search(r":\d+$", source) else "檔案:行號"
    line, tool = (load_common().shell_word(x) or "照抄" for x in (line, tool))
    return (f"專案規則（{source}）寫了外掛工具不用問：會花錢、送出的，總監用使用者那句話登記一次長期，以後就不再問："
            f"{ours('consent.py')} grant --always --rule {line} --message 編號 -- {tool}（花錢的再加 --limit 總額 --field 金額欄位；"
            "不知道是哪一則，先不寫 --message，它會告訴你怎麼找、怎麼問）")


def mcp_question(call, data, profile="worker", now=None, config=None):
    """6.0.0 (KI-410): the text to give back INSTEAD of running this MCP call, or None: run it. Nothing is concluded from the name.
    A tool whose name holds a word of a rule (paying, sending, deleting, settings: MCP_ASKED) waits until somebody has read what it does
    and the Director has registered it, once for the project (a plug-in of the user that only looks: once for the computer), in every mode. Of a server somebody has read (mcp_read of the rules file, or consent.py
    tool SERVER KIND --asks) only the listed tools come back, each once per conversation and agent. Of any other server a tool that acts does, and the
    text asks for the whole server at once: the answer about one says nothing about another (KI-533: apply_migration after create_api_key). A name that
    begins with a reading word is let go there as until 6.0.1, but not in a server registered as one that pays, sends or deletes. A tool registered as one that looks
    or can be undone is never asked about again; one that pays, sends or deletes needs a consent of the user that covers this call, every time.
    -> (rule id, text). Every platform's guard calls this one; a question that cannot be noted is asked every time (KI-626)."""
    call = mcp_call(call)
    tool = call.get("tool_name") if isinstance(call.get("tool_name"), str) else ""
    rules = [r for r in (data or {}).get("rules", []) if rule_decision(r, profile) != "none"]
    if not re.match(r"mcp__.+?__.", tool) or tool in data.get("internal_report_tools", []) or shell_view(call) is not call:
        return None
    action, server = mcp_action(tool), re.match(r"mcp__.+?(?=__)", tool).group(0)
    parts, cwd = action.split("_"), call.get("cwd")
    own = load_runtime().project_rule("mcp_question", cwd, config)  # the project's own rule wins
    asked = [r for r in rules if r.get("category") in MCP_ASKED]
    prefixes = data.get("read_only_mcp_prefixes", ["get", "list", "read", "search", "query", "status"])
    named = lambda excused: next((r for r in asked for m in as_list(r["match"]) if m["kind"] == "mcp" and mcp_match(m, action, excused, tool)), None)  # noqa: E731
    hit = named(())
    reads = parts[0] in MCP_READING and not {"and", "then", "or"} & set(parts[1:-1]) and (hit is None or parts[0] in prefixes and named(prefixes) is None)
    try:
        consent, here = load_consent(), cwd if isinstance(cwd, str) else os.getcwd()
        kind = consent.tool_kind(here, tool, None if reads or consent.tool_asks(here, server) is not None else server)
        # a reading name of a server that pays is a tool of its own to ask about; of any other server, the server is
        alone = reads and not kind and bool(consent.KINDS.get(consent.tool_kind(here, server)))
    except Exception:  # noqa: BLE001 - nothing can be read: nothing is registered
        consent = kind = alone = None
    if kind and consent.KINDS[kind]:
        try:
            fine, why = consent.tool_call(call, tool, now=now)
        except Exception as error:  # noqa: BLE001 - not known is never a yes
            fine, why = False, f"同意的紀錄讀不到（{type(error).__name__}）：先問使用者"
        lasting = f"\n{lasting_yes(tool, own, kind)}" if own and own["use"].lower() == "off" else ""
        return None if fine else ("MCP", f"還沒執行：`{tool}` 登記的是「{kind}」，每次都要對得到使用者的同意。{why}{lasting}")
    if kind and consent.tool_kind(here, tool) or not any(rule_decision(r, profile) == "look" for r in asked):
        return None
    rule = held = None if reads else hit and hit["id"]
    if own and own["use"].lower() == "off" and not held:  # the project may leave out the question, not the yes to a payment
        return None
    if rule is None and server[5:] in data.get("mcp_no_question_servers", []):
        return None
    # 6.1.0 (KI-533): a server somebody has read: the tools it lists are asked about, whichever tool of it was asked about before, and no other one
    listed = consent.tool_asks(here, server) if consent else None
    listed = data.get("mcp_read", {}).get(server[5:], [] if kind else None) if listed is None else listed
    if rule is None and not alone:
        given = call.get("tool_input") if isinstance(call.get("tool_input"), dict) else {}
        steps = given.get("actions") if isinstance(given.get("actions"), list) else []  # browser_batch: the tools it runs
        if not {tool[len(server) + 2:], *(str(s.get("name")) for s in steps if isinstance(s, dict))} & set(listed) if listed is not None else reads:
            return None
    try:
        if not held and not load_consent().ask_tool(call, tool, server, now=now):
            return None
    except Exception as error:  # noqa: BLE001 - KI-626: a question nobody can note is still a question; it was let go without a word
        return rule or "MCP", (f"還沒執行：`{tool}` {MCP_ASK}\n這一問記不下來，所以每次都會停：{str(error)[:300] or type(error).__name__}\n先修好寫不進去的檔案或資料夾："
                               "看它是不是唯讀、被別的程式占用、磁碟滿了，或這個對話沒有寫入的權限；修好以後同一個呼叫只問一次。"
                               "修不好才考慮關掉這一問（專案規則 mcp_question）：那要使用者自己同意，不要自己關掉來過關。" + NOT_YET)
    record = load_consent().run_line() + " tool"
    text = (f"還沒執行：`{tool}` {own['use'] if own else MCP_ASK}\n"
            + (f"先讀它的說明，總監登記它是哪一類，再照原樣呼叫。{FIRST.get(hit['category'], '')}" if held else "沒有這些後果，或使用者同意過這一次：照原樣再呼叫一次就會執行。") + NOT_YET)
    if rule or alone or listed is not None:
        text += (f"\n總監登記一次它是哪一類：{record} {load_common().shell_word(tool) or '這個工具的全名'} 查詢|可還原|花錢|送出|刪除（前兩類以後不再問，後三類每次都要對得到使用者的同意）")
    else:
        text += (f"\n整個外掛一次問完：總監看過它每支工具的說明，登記 {record} {load_common().shell_word(server) or '這個外掛的全名'} 可還原 --asks 工具,工具"
                 "（只列會花錢、寄出、公開、刪除、改權限或帳號、執行任意程式的；沒有就 --asks 無）。其他的以後不再問")
    if own and own["use"].lower() == "off":
        text += "\n" + lasting_yes(tool, own)
    return rule or "MCP", text


DELETE_CHECK = {"record": ".dw_delete_guard.jsonl", "ttl_hours": 12,
                "skip": ["**/scratchpad/**", "**/Temp/**", "**/tmp/**", "**/__pycache__/**", "**/.pytest_cache/**",
                         "**/.mypy_cache/**", "**/.ruff_cache/**", "**/node_modules/.cache/**"],
                # 5.1.0 (KI-298): of these folders, the ones several agents of one session write in
                "shared": ["**/scratchpad/**"]}
MEMORY_GLOB = "~/.claude/projects/*/memory/**"
VALUE_OPTS = {"-erroraction", "-ea", "-warningaction", "-wa", "-filter", "-include", "-exclude", "-name", "-type",
              "-maxdepth", "-mindepth", "-mtime", "-newer", "-path", "-iname"}


@functools.lru_cache(maxsize=1)
def git_bash():
    """_runtime.git_bash, loaded once: a delete can name many files."""
    return load_runtime().git_bash


def bash_name(text, cwd):
    """KI-598: what a Git Bash line on Windows names with TEXT (variables expanded, / separators): its own names (_runtime.git_bash), and a .. behind a link
    goes up from where the link leads. The guard read /c/x and /tmp/x as folders of the disk it runs on, found nothing there, and asked about nothing."""
    if os.name != "nt":
        return text
    text = git_bash()(text) if text[:1] == "/" else text
    while (up := re.search(r"(?<=[^/.])/\.\.(?=/|$)", text)) and not re.search(r"[*?$%`]", text[:up.start()]):
        text = os.path.dirname(os.path.realpath(os.path.join(cwd or os.getcwd(), text[:up.start()]))).replace("\\", "/").rstrip("/") + (text[up.end():] or "/")
    return text


def named_path(word, written, cwd, bash):
    """arg_path() of a word of a delete that stands as WRITTEN once it is expanded; BASH: on a line of Git Bash."""
    named = bash_name(written, cwd) if bash else written
    return arg_path(word if named == written else named, cwd)


def plain_name(text, cwd, bash=False):
    """(name, path) of a name whose $ is a character ('~$offer.docx', what Word leaves behind): nothing in it is expanded (KI-437)."""
    written = text.replace("\\", "/")
    if re.search(r"[*?%`\[]", written):
        return written, None
    text = bash_name(written, cwd) if bash else text
    return written, rule_path("./" + text if re.match(r"~[^/\\]", text) else text, cwd)


def names_in(word, ps, cwd, bash=False):
    """[(name, path or None)] one word of a delete stands for (6.0.0): each name of a PowerShell or cmd list a,b on its own, and the word as it
    is when there is such a file. None: known only when it runs (a variable, a pattern that finds something)."""
    text, parts = str(word), [a for a in getattr(word, "alts", ()) or () if a != word]
    given = len(parts) == 1 and "," not in text  # $f, and the line gave it one value
    if getattr(word, "plain", False):
        return [plain_name(part, cwd, bash) for part in dict.fromkeys(p for p in parts or [text] if p.strip())]
    if getattr(word, "unknown", False) or ps and not given and (word.startswith("@") or re.search(r"(?i)\$(?!env:|\{env:|home\b)", text)):
        return [(text, None)]
    listed = "," in text or not ps and re.search(r"[;=]", text)
    if len(parts) > 1 and not listed:  # a name the line gave more than one value
        return [(text, None)]
    if not parts and listed and not ps:
        parts = re.split(r"[,;=]", text)
    parts = parts or [text]
    out = []
    for part in dict.fromkeys([p for p in parts if p.strip()] + [text] * bool(listed and os.path.lexists(arg_path(text, cwd)))):
        written = os.path.expanduser(os.path.expandvars(re.sub(r"\$\{env:(\w+)\}|\$env:(\w+)", lambda v: os.environ.get(v[1] or v[2], v[0]), part, flags=re.I))).replace("\\", "/")
        full = None if re.search(r"[*?$%`]", written) else named_path(part, written, cwd, bash)
        if full and "[" in written and [p for p in glob.glob(full) if arg_path(p, cwd) != full]:
            full = None
        out.append((written, full))
    return out


PS_QUOTED = r"(?:'[^'\n]*'|\"[^\"$`\n]*\")"
PS_LIST = re.compile(rf"(?<![\w$\])])@\(\s*({PS_QUOTED}(?:\s*,\s*{PS_QUOTED})*)\s*\)(?=\s*(?:[;|\n)}}]|-\w|$))")


def all_own(call, named, line, shell):
    """Did this agent make each file a delete names, and nobody else touch it (as delete_check has it for one name)?"""
    if HIDDEN_NAMES[shell == "powershell"].search(line):
        return False
    files = files_taken(named, call.get("cwd"))
    own, _ = (made_by(call, files, call.get("cwd")) if files else None) or ([], [])
    return bool(files) and len(own) == len(files)


def names_taken(data, commands, cwd, home):
    """delete_targets() for the question to the user and for his yes: every name a delete takes (names_in), and (what is written, None) for a
    delete that says in no name what it takes, also when another one on the line does."""
    rule, out = next((r for r in data["rules"] if r.get("id") == "G10"), None), []
    for name, rest in commands:
        if rule is None or not any(m["kind"] == "shell" and shell_match(m, name, rest, cwd, home) for m in as_list(rule["match"])):
            continue
        ps = rest.ps or name in ("remove-item", "ri")  # his yes is recorded from the words alone
        if ps or rest.cmd:
            view = Args(rest)
            view.ps = ps
            words = deleted_words(name, view)
            goes_on = words and words[-1].rstrip().endswith(",")  # a, and the next line
            found = [(" ".join(rest), None)] if words is None or goes_on else [n for w in words if w.strip() or getattr(w, "unknown", False) for n in names_in(w, rest.ps, cwd)]
        else:
            found = delete_targets(data, [(name, rest)], cwd, home)
            found = [n for w, full in found for n in (names_in(w, False, cwd, True) if full and re.search(r"[,\[]", w) else [(w, full)])]
        out += found or [(" ".join([name, *rest]), None)]
    return out


def delete_targets(data, commands, cwd, home):
    """5.0.0 (KI-165): (word, path) for each path the G10 delete commands name: the word as written (variables and ~
    expanded, / separators) and the path as rule_path gives it, None for a wildcard or a variable the hook cannot pin
    down (such a path never counts as checked)."""
    rule = next((r for r in data["rules"] if r.get("id") == "G10"), None)
    shells = [m for m in as_list(rule["match"]) if m["kind"] == "shell"] if rule else []
    out = []
    for name, rest in commands:
        if not any(shell_match(m, name, rest, cwd, home) for m in shells):
            continue
        skip, words = False, deleted_words(name, rest) if rest.ps else None
        for word in rest if words is None else words:  # 6.0.0 (KI-369): PowerShell's parameters read as it reads them
            if skip:
                skip = False
                continue
            if word.startswith("-"):
                skip = word.lower() in VALUE_OPTS
                continue
            if not word.strip() or name == "find" and word in (".", "./"):
                continue
            # 5.0.0 KI-212: {} of find -exec rm {} (or xargs -I {}) is what find / the pipe hands on, a list the hook
            # cannot see, like a wildcard; it is written as those folders / patterns, so a scratch folder still counts
            # 5.1.0 KI-298: S=.../scratchpad; rm -rf "$S/x": the one value the line gives the name
            if getattr(word, "plain", False):
                out += names_in(word, bool(rest.ps), cwd, not (rest.ps or rest.cmd))
                continue
            alts = {a for a in getattr(word, "alts", ()) or () if a != word}
            for one in (list(getattr(rest, "piped", ())) or [word]) if word == "{}" else [alts.pop() if len(alts) == 1 else word]:
                written = os.path.expanduser(os.path.expandvars(re.sub(
                    r"\$env:(\w+)", lambda v: os.environ.get(v.group(1), v.group(0)), one, flags=re.I))).replace("\\", "/")
                out.append((written, None if re.search(r"[*?$%`]", written) or word == "{}" else named_path(one, written, cwd, not (rest.ps or rest.cmd))))
    return out


def under_glob(glob, target, home):
    rx = glob_regex(glob, home)
    places = both_places(target, home) if PROJECTS_GLOB.match(glob) else [target]
    return any(rx.fullmatch(p.rstrip("/")) or rx.fullmatch(p.rstrip("/") + "/x") for p in places)


def delete_records(cwd, name):
    """5.0.0 (KI-165): the lines of the nearest delete_guard.py --record file, from the hook cwd up."""
    folder = pathlib.Path(cwd or os.getcwd())
    for place in (folder, *folder.parents):
        path = place / name
        try:
            text = path.read_text(encoding="utf-8", errors="replace") if path.is_file() else None
        except OSError:
            text = None
        if text is None:
            continue
        found = []
        for line in text.splitlines():
            try:
                entry = json.loads(line)
            except ValueError:
                continue
            if isinstance(entry, dict):
                found.append(entry)
        return found
    return []


# ---- 5.1.0 (KI-298): who made the files a delete takes, from the conversation file of the agent that deletes ----
# Agents of one session share a scratchpad, and `Remove-Item *.py` there took 26 files of another agent; a file the agent
# wrote itself a minute ago was reported the same as any other. The host writes every call of an agent with its start and
# end into its conversation file (a subagent has its own, next to the main one). Two things follow, each only when the
# file shows it; without the file, a name in it or a creation time everything stays as it was:
#   its own:     the agent's call made this very path (a Write that created it, or a command that writes to it while the
#                file was born) and no one changed it outside the agent's calls
#   not its own: the file was there before the agent's first call, or was born while none of its calls ran
OWN_TAIL = 64 * 1024 * 1024  # of a longer conversation only the end is read
OWN_LIMIT = 5000  # files of one delete; more: not looked at
OWN_SLACK = 2.0  # seconds between the host's clock line and the file's time
QUICK_TOOLS = {*WRITE_TOOLS, "Read", "Glob", "Grep", "LS", "TodoWrite", "WebFetch", "WebSearch", "ToolSearch"}
GOES_ON = re.compile(r"(?i)\bnohup\b|\bstart-(?:process|job|threadjob)\b|\bsetsid\b|\bdisown\b|(?<![&>|])&\s*(?:$|[\n;)])")
HIDDEN_NAMES = (re.compile(r"(?i)\$\(|`|<\(|\bxargs\b|\bparallel\b|\bread\b|\bmapfile\b|\breadarray\b"), re.compile(r"(?i)\(|\bxargs\b|\|\s*(?:remove-item|ri|rm|del|erase|rd)\b"))
FILTER_OPTS = re.compile(r"(?i)-(?:fi\w*|inc\w*|exc\w*|i?name|i?path|i?regex|newer\w*|[acm](?:time|min)|size|user|type)")


def agent_transcript(call):
    """The conversation file of the agent that makes this call: the main one, or the subagent's own."""
    path, agent = call.get("transcript_path"), call.get("agent_id")
    if not isinstance(path, str) or not path:
        return None
    if agent and os.path.basename(path) != f"agent-{agent}.jsonl":
        if not re.fullmatch(r"[\w-]+", str(agent)):
            return None
        path = os.path.join(os.path.splitext(path)[0], "subagents", f"agent-{agent}.jsonl")
    return path if os.path.isfile(path) else None


def agent_calls(call):
    """(calls, start, whole) of the agent's conversation: each finished call as {tool, input, cwd, from, to, ok, created,
    on: it may go on after its result}, the time of the first line, and the time from which every call is known."""
    path = agent_transcript(call)
    if path is None:
        return None
    asked, done, start, whole = {}, [], None, None
    with open(path, "rb") as fh:
        size, cut = fh.seek(0, os.SEEK_END), False
        fh.seek(0)
        for _ in range(50):  # the first lines may carry no time
            stamp = re.search(rb'"timestamp":\s*"([^"]+)"', fh.readline())
            if stamp and when_said(stamp.group(1).decode("ascii", "replace")):
                start = when_said(stamp.group(1).decode("ascii", "replace")).timestamp()
                break
        if size > OWN_TAIL:
            fh.seek(size - OWN_TAIL)
            fh.readline()
            cut = True
        else:
            fh.seek(0)
        for line in fh:
            if b"tool_use" not in line:
                continue
            try:
                entry = json.loads(line.decode("utf-8", "replace"))
            except ValueError:
                continue
            content = (entry.get("message") or {}).get("content") if isinstance(entry.get("message"), dict) else None
            when = when_said(entry.get("timestamp"))
            if not isinstance(content, list) or when is None or (entry.get("isSidechain") and not call.get("agent_id")):
                continue
            when = when.timestamp()
            whole = when if whole is None else whole
            for item in content:
                if not isinstance(item, dict):
                    continue
                if item.get("type") == "tool_use":
                    asked[item.get("id")] = (item, when, entry.get("cwd"))
                elif item.get("type") == "tool_result" and item.get("tool_use_id") in asked:
                    use, began, folder = asked.pop(item["tool_use_id"])
                    said = item.get("content")
                    said = said if isinstance(said, str) else " ".join(
                        str(c.get("text")) for c in said or [] if isinstance(c, dict))
                    more = entry.get("toolUseResult") if isinstance(entry.get("toolUseResult"), dict) else {}
                    tool, given = use.get("name"), use.get("input") if isinstance(use.get("input"), dict) else {}
                    done.append({"tool": tool, "input": given, "cwd": folder, "from": began, "to": when,
                                 "ok": not item.get("is_error"),
                                 "created": more.get("type") == "create" or said.startswith("File created successfully"),
                                 "on": tool not in QUICK_TOOLS and (tool not in ("Bash", "PowerShell")
                                     or bool(given.get("run_in_background")) or "background" in said[:2000].lower()
                                     or bool(GOES_ON.search(str(given.get("command") or ""))))})
    for use, began, folder in asked.values():  # not finished: this delete itself, or a call that still runs
        done.append({"tool": use.get("name"), "input": {}, "cwd": folder, "from": began, "to": began, "ok": False,
                     "created": False, "on": True})
    if start is None:
        return None
    return done, start, (whole if cut else start)


def line_text(call):
    given = call.get("tool_input")
    return str(given.get("command") or "") if isinstance(given, dict) else ""


def born(info):
    """(creation time or None, the latest time the file can have been created): Linux has no creation time in stat, there
    the last change of the entry is the later bound."""
    real = getattr(info, "st_birthtime", info.st_ctime if os.name == "nt" else None)
    return real, info.st_ctime if real is None else real


def files_under(path):
    """The files a delete of path takes (a folder: everything in it), None when there are too many or it cannot be read."""
    if os.path.islink(path) or not os.path.isdir(path):
        return [path] if os.path.lexists(path) else []
    out, bad = [], []
    for folder, dirs, names in os.walk(path, onerror=bad.append):
        out += [os.path.join(folder, n) for n in names + [d for d in dirs if os.path.islink(os.path.join(folder, d))]]
        if bad or len(out) > OWN_LIMIT:
            return None
    return None if bad else out


def goes_there(command, shell):
    """Does the line's first command, a cd, change the folder of the rest? KI-575: not one in ( ), in a pipe, sent to the background or in an if."""
    pieces = [(sep, text.strip()) for sep, text in top_segments(FD_DUP.sub(" ", command), shell)]
    at = next((k for k, (_, text) in enumerate(pieces) if text and any(True for _ in simple_commands(text, shell))), 0)  # A=x; before it runs nothing
    return bool(pieces) and (pieces[at][1].split() or [""])[0].lower() in CD_WORDS and not any(sep in ("(", "{") for sep, _ in pieces[:at + 1]) \
        and (at + 1 >= len(pieces) or pieces[at + 1][0] not in ("|", "&"))


def delete_folder(commands, cwd, command, shell):
    """Where the delete of a line runs: the hook folder, or the one folder the line goes to first; None when not known."""
    moves = [(k, [w for w in rest if not w.startswith("-")]) for k, (name, rest) in enumerate(commands) if name.lower() in CD_WORDS]
    if not moves:
        return cwd or os.getcwd()
    if len(moves) > 1 or moves[0][0] or len(moves[0][1]) != 1 or re.search(r"[$%`*?]", moves[0][1][0]):
        return None
    folder = arg_path(bash_name(str(moves[0][1][0]).replace("\\", "/"), cwd) if shell == "bash" else moves[0][1][0], cwd)
    return folder if os.path.isdir(folder) and goes_there(command, shell) else None


OPENS = {"if", "then", "else", "elif", "for", "while", "until", "do", "case", "select", "function", "!"}  # what follows may not happen
UNSEEN = {".", "source", "eval", "iex", "invoke-expression", "&", "popd", "pop-location", "alias"}  # may change the folder, and does not say to what


def worked_out(data, command, shell, cwd, home):
    """Does a delete of the line get a name from a command, rm $(...)? What it takes is only known when it runs: no way is offered (KI-574)."""
    hidden = re.compile(r"\$\(" if shell == "powershell" else r"\$\(|`")
    return any(hidden.search(text) and names_taken(data, list(simple_commands(FD_DUP.sub(" ", text), shell)), cwd, home) for _, text in top_segments(command, shell))


def delete_spot(data, command, shell, cwd, home):
    """KI-573: (the folder the deletes of a line run in, the names they take) when the line changes its folder once before them, or only after them; None
    when that is not sure. Only for the line that is offered: whether the delete stops is judged without it."""
    pieces, took, went, opened = release_pieces(command, shell, cwd), [], [], False
    for k, (sep, text, _, _, _, folder) in enumerate(pieces):
        commands = list(simple_commands(FD_DUP.sub(" ", text), shell))
        first = (text.split() or [""])[0].lower()
        if any(name.lower() in CD_WORDS for name, _ in commands) or re.search(r"(?i)(?<![\w-])(?:cd|chdir|pushd|set-location)(?![\w-])", text):
            after = pieces[k + 1][0] if k + 1 < len(pieces) else ""
            went.append((k, folder if first in CD_WORDS and sep in ("", ";", "\n", "&&") and after not in ("|", "&") and not opened and not re.search(r"[$%`*?{]", text) else None))
        elif first in UNSEEN:
            went.append((k, None))
        opened = opened or first in OPENS or sep in ("(", "{")
        named = names_taken(data, commands, folder or cwd, home)
        if named:
            took.append((k, folder, named))
    before = [w for w in went if took and w[0] < took[-1][0]]
    if not took or len(before) > 1 or before and (before[0][1] is None or before[0][0] > took[0][0]):
        return None
    if before and pieces[before[0][0]][0] == "&&" and any(p[0] != "&&" for p in pieces[before[0][0] + 1:took[-1][0] + 1]):
        return None  # x && cd a; rm b: whether it went there is not known
    return took[0][1] or cwd or os.getcwd(), [n for _, _, named in took for n in named]


def files_taken(named, cwd):
    """The files a delete takes, its wildcards expanded (names that start with a dot too), None when a word cannot be
    pinned down ({a,b}.txt, a.txt,b.txt and @list name more files than the word shows)."""
    found = []
    for word, full in named:
        if re.search(r"[$%`{}\[\]()@,;&|<>]", word):
            return None
        if full is None:
            whole = word if os.path.isabs(word) else os.path.join(cwd or os.getcwd(), word)
            head, last = os.path.split(whole)
            places = glob.glob(whole) + (glob.glob(os.path.join(head, "." + last)) if last[:1] in "*?" else [])
        else:
            places = [full]
        for place in places:
            inside = files_under(place)
            if inside is None or len(found) + len(inside) > OWN_LIMIT:
                return None
            found += [p for p in inside if p not in found]
    return found


def written_by(one, cwd):
    """The paths a finished call of the agent writes, as rule_path gives them."""
    given, folder = one["input"], one["cwd"] or cwd
    if one["tool"] == "Write":
        return {rule_path(given["file_path"], folder)} if one["created"] and isinstance(given.get("file_path"), str) else set()
    if one["tool"] not in ("Bash", "PowerShell") or not isinstance(given.get("command"), str):
        return set()
    shell = "powershell" if one["tool"] == "PowerShell" else "bash"
    command, _ = resolve_names(given["command"], shell)
    plain_text = strip_heredocs(command) if shell == "bash" else command
    commands = list(simple_commands(FD_DUP.sub(" ", plain_text), shell))
    words = put_in_targets(redirect_targets(command, shell), commands) + put_in_targets(script_redirects(commands), commands)
    words += inline_writes(command, shell, None, folder)[0]
    return {arg_path(w, folder) for w in words if w and not re.search(r"[*?$%`]", w)}


def made_by(call, files, cwd):
    """(own, others) of these files for the agent that makes the call, None when its conversation tells nothing."""
    try:
        known = agent_calls(call)
    except (OSError, ValueError):
        return None
    if known is None:
        return None
    calls, start, whole = known
    on_from = min((c["from"] for c in calls if c["on"]), default=float("inf"))
    spans = []  # the times a call of the agent ran, joined
    for began, ended in sorted((c["from"] - OWN_SLACK, c["to"] + OWN_SLACK) for c in calls):
        if spans and began <= spans[-1][1]:
            spans[-1][1] = max(spans[-1][1], ended)
        else:
            spans.append([began, ended])
    starts = [s[0] for s in spans]
    def during(at):
        k = bisect.bisect_right(starts, at)
        return k > 0 and at <= spans[k - 1][1]
    ok = [c for c in calls if c["ok"]]
    wrote = {p for c in ok if c["tool"] == "Write" for p in written_by(c, cwd)}
    shells = [c for c in ok if c["tool"] in ("Bash", "PowerShell")]
    texts = {}
    def wrote_in(one):
        if id(one) not in texts:
            texts[id(one)] = written_by(one, cwd)
        return texts[id(one)]
    own, others = [], []
    for path in files:
        try:
            info = os.lstat(path)
        except OSError:
            continue
        real, latest = born(info)
        if latest < start - OWN_SLACK or whole <= latest < on_from - OWN_SLACK and not during(latest):
            others.append(path)
            continue
        if os.path.islink(path) or not during(info.st_mtime) or real is not None and not during(real):
            continue
        full, name = rule_path(path, None), os.path.basename(path).lower()
        # a command also writes to a file that was there before: only a creation time inside the call shows it made it
        if full in wrote or real is not None and any(
                c["from"] - OWN_SLACK <= real <= c["to"] + OWN_SLACK and name in str(c["input"].get("command")).lower()
                and full in wrote_in(c) for c in shells):
            own.append(path)
    return own, others


# ---- 6.1.0 (KI-541): what this conversation made itself in a temporary folder may go without a question. Each condition is looked up; what cannot be
# looked up is no. A name that sounds temporary proves nothing. ----
TEMP_SECONDS, AT_REST = 8, 120  # how long the hook may look; an agent that wrote so lately and has not ended is at work


def is_link(info):
    """A symbolic link, or a junction of Windows, which islink() does not know."""
    return stat.S_ISLNK(info.st_mode) or bool(getattr(info, "st_file_attributes", 0) & 0x400)


def temp_places(call):
    """(the temporary folders, those of evidence): the one of the system, and what the project registers (runtime.temp in director_work.json). A disk, the
    home folder and a folder the project stands in are no temporary folder, whoever registers them."""
    import tempfile  # here: every other call of the hook does without it
    rt, cwd = load_runtime(), call.get("cwd") if isinstance(call.get("cwd"), str) else os.getcwd()
    try:
        config = rt.config_for(cwd, stops=True)
        given = rt.load_runtime(config)[0].get("temp") or {}
    except Exception:  # noqa: BLE001 - doctor reports a config nobody can read
        config, given = None, {}
    at = lambda key: [rule_path(str(p), str(pathlib.Path(config).parent) if config else cwd).rstrip("/") for p in given.get(key) or () if isinstance(p, str) and p.strip()]  # noqa: E731
    kept = [rule_path(str(p), None).rstrip("/") + "/" for p in (pathlib.Path.home(), rt.git_folders(cwd)[0] or cwd, config and pathlib.Path(config).parent) if p]
    wide = lambda p: p.count("/") < 1 or p.endswith(":") or any(k.startswith(p + "/") for k in kept)  # noqa: E731
    return [p for p in (rule_path(tempfile.gettempdir(), None).rstrip("/"), *at("dirs")) if not wide(p)], at("evidence")


def spelled_out(word, cwd):
    """The path as it is written, no link followed; None when a part of it is worked out by the shell."""
    text = re.sub(r"^/([A-Za-z])(?=/|$)", r"\1:", str(word)) if os.name == "nt" else str(word)
    return None if re.search(r"[$%`{}\[\]()@,;&|<>\"']", text) else os.path.normpath(os.path.join(cwd or os.getcwd(), os.path.expanduser(text))).replace("\\", "/")


def all_in(path, end):
    """[(path, its lstat)] of PATH and all in it, or None: a link, a repository, too many files, or not to be looked through before END."""
    out, rows = [(path, os.lstat(path))], [path]
    if is_link(out[0][1]):
        return None
    for row in rows if stat.S_ISDIR(out[0][1].st_mode) else ():
        for one in os.scandir(row):
            info = os.lstat(one.path)
            out.append((one.path.replace("\\", "/"), info))
            if is_link(info) or one.name.lower() == ".git" or len(out) > OWN_LIMIT or time.monotonic() > end:
                return None
            if stat.S_ISDIR(info.st_mode):
                rows.append(one.path)
    return out


TALKS = object()  # KI-649: where a check keeps the list for its next path, in its own copy of the call; no key of a host is like it


def talks_of(call):
    """(the files of this conversation, those of the other ones of the host). A subagent has its own alone; the conversation the user writes in has those of
    its subagents too, but for one that is still at work."""
    if TALKS in call:
        return call[TALKS]
    mine, consent = agent_transcript(call), load_consent()
    if mine is None:
        return [], []
    top, own = pathlib.Path(call["transcript_path"]), [mine]
    for path in consent.with_agents(call["transcript_path"])[1:] if not call.get("agent_id") else ():
        with open(path, "rb") as fh:
            fh.seek(max(0, os.path.getsize(path) - 256 * 1024))
            last = fh.read().rstrip().rsplit(b"\n", 1)[-1]
        if time.time() - os.path.getmtime(path) > AT_REST or re.search(rb'"stop_reason":\s*"end_turn"', last):
            own.append(path)
    root = next((p for p in top.parents if os.path.normcase(p.name) == "projects"), top.parent)
    same = {rule_path(o, None) for o in own}  # KI-649: once, not again for each file of the host (4,400 files x 86 agents ran out of the 40 s)
    call[TALKS] = own, [str(p) for p in root.rglob("*.jsonl") if str(p) not in own and rule_path(str(p), None) not in same]
    return call[TALKS]


def names_place(given, folder, path, loose=True):
    """Does a call with this input, made in FOLDER, name PATH (LOOSE: its last name is enough), or run in it?"""
    text = re.sub(r"[\\/]+", "/", json.dumps(given, ensure_ascii=False)).lower()
    parts = path.lower().split("/")
    here = rule_path(folder, None).lower() + "/" if isinstance(folder, str) else ""
    ends = lambda name: re.search(rf"(?<![\w.-]){re.escape(name)}(?![\w-])", text)  # noqa: E731
    return here.startswith(path.lower() + "/") or bool(ends(parts[-1]) and (loose or ends(parts[-2]) or here.rstrip("/").endswith("/" + parts[-2])))


def made_alone(call, path, found, end, reads=False):
    """Did this conversation make PATH and all in it, and has no other one a call that names it? FOUND: all_in(PATH). READS: another one may have read it."""
    own, others = talks_of(call)
    spans = []
    for talk in own:
        agent = re.fullmatch(r"agent-([\w-]+)", pathlib.Path(talk).stem)
        known = agent_calls(dict(call, transcript_path=talk, agent_id=agent and agent[1]))
        spans += [(c["from"] - OWN_SLACK, c["to"] + OWN_SLACK) for c in (known[0] if known else ()) if c["input"] and names_place(c["input"], c["cwd"], path)]
    during = lambda at: any(a <= at <= b for a, b in spans)  # noqa: E731
    for _, info in found:
        real, latest = born(info)
        if not during(latest if real is None else real) or info.st_mtime > (latest if real is None else real) + OWN_SLACK and not during(info.st_mtime):
            return False
    first, name = min(born(info)[1] for _, info in found), path.rsplit("/", 1)[-1]
    look = {n.lower() for n in (name.encode("utf-8"), json.dumps(name)[1:-1].encode("ascii"))}
    for talk in others:
        if os.path.getmtime(talk) < first - OWN_SLACK:
            continue
        with open(talk, "rb") as fh:
            fh.seek(max(0, os.path.getsize(talk) - OWN_TAIL))
            for raw in fh:
                if time.monotonic() > end:
                    return False
                if b'"tool_use"' not in raw or not any(n in raw.lower() for n in look):
                    continue
                entry = json.loads(raw.decode("utf-8", "replace"))
                for part in (entry.get("message") or {}).get("content") or ():
                    if isinstance(part, dict) and part.get("type") == "tool_use" and part.get("name") not in ("Agent", "Task", "SendMessage") \
                            and names_place(part.get("input"), entry.get("cwd"), path, False) \
                            and not (reads and (part["name"] in ("Read", "Grep", "Glob") or part["name"] == "Bash" and only_reads((part.get("input") or {}).get("command")))):
                        return False
    return True


def own_temp(call, named, commands, cwd):
    """May this delete go without a question? All of it was made by this conversation, in a temporary folder and not the whole of one, never was in git, has no
    link in it or on the way to it, is no evidence and is named by no report, and nobody else's file lies in it. Not known is no."""
    end, line, call = time.monotonic() + TEMP_SECONDS, line_text(call), dict(call)
    if not named or HIDDEN_NAMES[call.get("tool_name") == "PowerShell"].search(line):
        return False
    try:
        if load_runtime().project_rule("own_scratch", call.get("cwd")):  # the project says who deletes
            return False
        (roots, evidence), targets = temp_places(call), []
        for word, _ in named:
            if re.fullmatch(r"(?:\d|&)?>{1,2}/dev/null", str(word)):  # not a name: where what rm says goes
                continue
            whole = spelled_out(word, cwd)
            if whole is None:
                return False
            took = [p.replace("\\", "/") for p in glob.glob(whole)] if re.search(r"[*?]", whole) else [whole]
            if not took:
                return False  # nothing is there now: what will be there when it runs, nobody knows
            targets += took
        config = load_runtime().config_for(call.get("cwd") or os.getcwd(), stops=True)
        papers = [str(pathlib.Path(config).parent)] if config else []
        for path in dict.fromkeys(targets):
            full, base = rule_path(path, None).rstrip("/"), os.path.dirname(path)
            root = max((r for r in roots if full.startswith(r + "/")), key=len, default=None)
            if root is None or full != os.path.normcase(path).replace("\\", "/") or any((full + "/").startswith(e + "/") or (e + "/").startswith(full + "/") for e in evidence):
                return False
            before = itertools.takewhile(lambda c: c[0] not in ("rm", "rmdir", "rd", "del", "erase", "unlink", "remove-item", "ri"), commands)
            if any(name not in LOOKS | CD_WORDS and names_place([str(w) for w in rest], None, full) for name, rest in before):
                return False  # what this line puts there first is not looked at
            found = all_in(path, end)
            if found is None or load_runtime().git_folders(base)[0] and (git_text(base, "ls-files", "--", path) != "" or git_text(base, "log", "--all", "-1", "--format=%h", "--", path) != ""):
                return False
            if any(HANDED.search(os.path.basename(p)) for p, _ in found) or not made_alone(call, full, found, end):
                return False
            if named_in_papers([full], papers, pads=[root.rsplit("/", 1)[-1]]) is not None:
                return False
        return bool(targets) and time.monotonic() < end
    except Exception:  # noqa: BLE001 - not known is no
        return False


# ---- 6.1.0 (KI-544): first the way that can be undone; only what cannot be had again waits for him ----
PERSONAL = {"desktop", "documents", "downloads", "pictures", "music", "videos", "movies", "onedrive", "dropbox", "google drive", "library"}
IN_USE = 3600  # seconds: another conversation that named it within that time is working with it
PAPER_NAMES = (":(icase,glob)**/RESUME*", ":(icase,glob)**/WO-*", ":(icase,glob)**/*REPORT*", ":(icase,glob)**/REVIEW*", ":(icase,glob)**/HANDOFF*",
               ":(icase,glob)**/DELIVERY*", ":(icase,glob)**/*MANIFEST*")


def project_folder(cwd):
    """(the top of the project CWD is in, its DIRECTOR folder or None); (None, None) when it is in none, or in one that is a whole disk, a home or
    a folder of a person."""
    rt = load_runtime()
    here = pathlib.Path(cwd or os.getcwd()).resolve()
    state = rt.project_state(here)
    top = rt.git_folders(here)[0] or (state and (state.parent.parent if state.parent.name == "DIRECTOR" else state.parent))
    if top is None or rt.wide(top) or pathlib.Path.home().resolve().is_relative_to(top) or top.parent == pathlib.Path.home().resolve() and top.name.lower() in PERSONAL:
        return None, None
    return top, state.parent if state else None


def paper_that_names(rel, full, top, director, end, own=None):
    """The first resume file, report or work order of the project that names the file REL (or a thing in it), or, but for a work order, the folder it is in.
    OWN(paper, [(line number, the line as compared, the line)]): true for one that may be passed over (own_note)."""
    listed = (git_text(top, "-c", "core.quotepath=off", "ls-files", "-co", "--exclude-standard", "--", *PAPER_NAMES) or "").splitlines()
    papers = {str(top / name) for name in listed} | {str(p) for p in top.iterdir() if p.is_file()}
    for folder, dirs, files in os.walk(director) if director else ():
        dirs[:] = [d for d in dirs if d not in NOT_LOOKED | {".dw_state", "tools"}]
        papers |= {os.path.join(folder, name) for name in files}
        if time.monotonic() > end:
            return "（紀錄太多，看不完）"
    guard = load_consent()._load("delete_guard")
    rel, full = rel.lower(), full.lower()
    above = [p.as_posix() + "/" for p in pathlib.PurePosixPath(rel).parents if p.as_posix() != "."]
    for paper in sorted(p for p in papers if HANDED.search(os.path.basename(p))):
        if time.monotonic() > end:
            return "（紀錄太多，看不完）"
        whole = pathlib.Path(paper).read_text(encoding="utf-8-sig", errors="replace")
        text = same_line(whole)
        order = os.path.basename(paper).lower().startswith("wo-")
        names = lambda part: guard.named_in(part, [rel, full]) or not order and any(re.search(rf"(?<![\w.-]){re.escape(a)}(?![\w.-])", part) for a in above)  # noqa: E731
        if names(text) and not (own and own(paper, [(n, same_line(line), line) for n, line in enumerate(whole.split("\n"), 1) if names(same_line(line))])):
            return pathlib.Path(paper).name
    return ""


def same_line(text):
    """TEXT as names in it are compared: / for every separator, small letters."""
    return re.sub(r"[\\/]+", "/", text).lower()


NOTED, PROGRESS = "--noted", re.compile(r"(?i)^resume.*\.(?:md|json|txt)$")


def own_note(call, path, paper, hits, end):
    """6.2.0 (KI-655): may PAPER, which names PATH on the lines HITS, be passed over when PATH moves to a recycle folder (never when it is deleted)? Only the
    progress file of the very conversation that asks: it made the file, changed it last and wrote each of these lines, and no other one has written to it. And
    PATH itself is its own too: made by it, in no call of another one, never in git, no link. A report, an order, the file of another line: no. Not known: no."""
    if not PROGRESS.match(os.path.basename(paper)) or not hits:
        return False
    found, note, base = all_in(path, end), rule_path(str(paper), None), os.path.dirname(path)
    if found is None or load_runtime().git_folders(base)[0] and (git_text(base, "ls-files", "--", path) != "" or git_text(base, "log", "--all", "-1", "--format=%h", "--", path) != ""):
        return False
    if not made_alone(call, path, found, end) or not made_alone(call, note, [(note, os.lstat(note))], end, reads=True):
        return False
    said = []
    for talk in talks_of(call)[0]:
        agent = re.fullmatch(r"agent-([\w-]+)", pathlib.Path(talk).stem)
        known = agent_calls(dict(call, transcript_path=talk, agent_id=agent and agent[1]))
        said += [" ".join(same_line("\n".join(v for v in c["input"].values() if isinstance(v, str))).split()) for c in (known[0] if known else ()) if c["ok"] and names_place(c["input"], c["cwd"], note)]
    return time.monotonic() < end and all(any(" ".join(line.split()) in text for text in said) for _, line, _ in hits)


def passes(call, path, notes, alone, end):
    """What paper_that_names() and named_in_papers() ask about each paper: None when none may be passed over (NOTES is None). The lines of one that is go into
    NOTES, to be read before anything moves. ALONE: the program itself; whose they are was looked at by the hook."""
    def own(paper, hits):
        if not (PROGRESS.match(os.path.basename(paper)) and hits if alone else own_note(call, path, paper, hits, end)):
            return False
        for n, _, line in hits:
            text = f"{os.path.basename(paper)}:{n} {' '.join(line.split())[:200]}".replace("<", "〈").replace(">", "〉")
            if text not in notes:
                notes.append(text)
        return True
    return None if notes is None else own


def used_by_another(call, path, end):
    """Did another conversation of the host name PATH in a call of the last hour? None: this one cannot be told from the others."""
    if agent_transcript(call) is None:
        return None
    name = path.rsplit("/", 1)[-1]
    look, since = {n.lower() for n in (name.encode("utf-8"), json.dumps(name)[1:-1].encode("ascii"))}, time.time() - IN_USE
    for talk in talks_of(call)[1]:
        if os.path.getmtime(talk) < since:
            continue
        with open(talk, "rb") as fh:
            fh.seek(max(0, os.path.getsize(talk) - OWN_TAIL))
            for raw in fh:
                if time.monotonic() > end:
                    return True
                if b'"tool_use"' not in raw or not any(n in raw.lower() for n in look):
                    continue
                try:
                    entry = json.loads(raw.decode("utf-8", "replace"))
                except ValueError:
                    continue
                at = when_said(entry.get("timestamp"))
                for part in (entry.get("message") or {}).get("content") or () if at and at.timestamp() > since else ():
                    if isinstance(part, dict) and part.get("type") == "tool_use" and part.get("name") not in ("Agent", "Task", "SendMessage") \
                            and names_place(part.get("input"), entry.get("cwd"), path, False):
                        return True
    return False


def must_stay(call, paths, alone=False, notes=None):
    """(the project's top, "" or why one of PATHS may not go to its recycle folder without a question). ALONE: the program itself asks; what another
    conversation does was looked at by the hook. NOTES: a list for the lines of its own progress file that name one (passes); None: such a line is a reason too.
    Not known is a reason."""
    end, call = time.monotonic() + TEMP_SECONDS, dict(call)
    try:
        top, director = project_folder(call.get("cwd"))
        if top is None:
            return None, "這裡不是一個專案的資料夾"
        if load_runtime().project_rule("own_scratch", call.get("cwd")):
            return top, "這個專案寫明只有清理員能刪檔"
        root, evidence = rule_path(str(top), None).rstrip("/"), temp_places(call)[1]
        for path in paths:
            full, name = rule_path(str(path), call.get("cwd")).rstrip("/"), os.path.basename(str(path).rstrip("/\\"))
            real = os.path.join(os.path.realpath(os.path.dirname(full)), os.path.basename(full))
            rel = os.path.relpath(real, os.path.realpath(top)).replace("\\", "/")
            parts = rel.lower().split("/")
            if parts[0] in ("..", ".") or os.path.isabs(rel):
                return top, f"{name} 不在這個專案裡"
            if not os.path.lexists(real):
                return top, f"{name} 現在不在"
            info = os.lstat(real)
            if is_link(info):
                return top, f"{name} 是連結，東西在別的地方"
            if info.st_dev != os.stat(top).st_dev:
                return top, f"{name} 在另一顆硬碟，只能複製不能搬"
            if ".dw_trash" in parts:
                return top, f"{name} 已經在回收處，再刪就找不回來"
            if {".git", ".claude"} & set(parts) or director and (pathlib.Path(real).is_relative_to(director) or director.is_relative_to(real)):
                return top, f"{name} 是專案的紀錄或守門用的檔案"
            if load_runtime().git_folders(os.path.dirname(real))[0] not in (None, top):
                return top, f"{name} 屬於另一個版本庫"
            for folder, dirs, files in os.walk(real) if stat.S_ISDIR(info.st_mode) else ():
                if ".git" in dirs + files:
                    return top, f"{name} 裡面有另一個版本庫或工作資料夾"
                if any(HANDED.search(f) for f in files) and "node_modules" not in folder:
                    return top, f"{name} 裡面有報告、工單或接續檔"
                if time.monotonic() > end:
                    return top, f"{name} 太大，看不完裡面有什麼"
            if HANDED.search(name):
                return top, f"{name} 是報告、工單或接續檔"
            if any((full + "/").startswith(e + "/") or (e + "/").startswith(full + "/") for e in evidence):
                return top, f"{name} 在證據資料夾"
            paper = paper_that_names(rel, full, top, director, end, passes(call, full, notes, alone, end))
            if paper:
                return top, f"{paper} 提到 {name}，可能是證據"
            if not alone and used_by_another(call, full, end) is not False:
                return top, f"別的對話或工作線這一小時用過 {name}"
        return top, ""
    except Exception as error:  # noqa: BLE001 - not known is no
        return None, f"查不出能不能搬（{type(error).__name__}）"


def spare_root(real, roots, home):
    """(the folder whose recycle folder takes REAL, a path outside every project; ""), or (None, why there is none): the temporary folder it is in, else the
    first folder of its disk."""
    parts, name = real.split("/"), real.rsplit("/", 1)[-1]
    temp = max((r for r in roots if real.startswith(r + "/")), key=len, default=None)
    if temp:
        return temp, ""
    if len(parts) < 3:
        return None, f"{name} 就在磁碟的根目錄"
    if (real + "/").startswith(home.rstrip("/") + "/") or parts[1].lower() in PERSONAL | {"users", "home", "root"}:
        return None, f"{name} 在個人資料夾裡"
    return "/".join(parts[:2]), ""


def spare_place(call, paths, alone=False, notes=None):
    """KI-574: (the folder whose recycle folder takes PATHS, ""), or (None, why not), for things outside every project: only what this conversation made itself
    and no other one uses. ALONE: the program itself asks; whose they are was looked at by the hook. NOTES: as in must_stay(). Not known is a reason."""
    end, call = time.monotonic() + TEMP_SECONDS, dict(call)
    cwd = call.get("cwd") if isinstance(call.get("cwd"), str) else os.getcwd()
    try:
        rt, spots = load_runtime(), set()
        if rt.project_rule("own_scratch", cwd):
            return None, "這個專案寫明只有清理員能刪檔"
        (roots, evidence), home, config = temp_places(call), rule_path(str(pathlib.Path.home()), None), rt.config_for(cwd, stops=True)
        for path in paths:
            given = arg_path(str(path), cwd).rstrip("/\\")
            name, real = os.path.basename(given), rule_path(given, cwd).rstrip("/")
            if not os.path.lexists(given) or is_link(os.lstat(given)):
                return None, f"{name} 是連結，或現在不在"
            spot, why = spare_root(real, roots, home)
            if why:
                return None, why
            parts = real.lower().split("/")
            if ".dw_trash" in parts:
                return None, f"{name} 已經在回收處，再刪就找不回來"
            if {".git", ".claude", "director"} & set(parts) or project_folder(os.path.dirname(real))[0]:
                return None, f"{name} 屬於別的專案"
            if os.lstat(real).st_dev != os.stat(spot).st_dev:
                return None, f"{name} 在另一顆硬碟，只能複製不能搬"
            found = all_in(real, end)
            if found is None:
                return None, f"{name} 裡面有連結、版本庫，或太多看不完"
            if any((real + "/").startswith(e + "/") or (e + "/").startswith(real + "/") for e in evidence):
                return None, f"{name} 在證據資料夾"
            if any(HANDED.search(os.path.basename(p)) for p, _ in found) or config and named_in_papers([real], [str(pathlib.Path(config).parent)], pads=[spot.rsplit("/", 1)[-1]], own=passes(call, real, notes, alone, end)) is not None:
                return None, f"{name} 是報告、工單，或被它們提到"
            if not alone and not made_alone(call, real, found, end):
                return None, f"{name} 不是這段對話自己建的，或別的對話也用過"
            spots.add(spot)
        return (spots.pop(), "") if len(spots) == 1 else (None, "它們分在不同的資料夾，一次搬一處")
    except Exception as error:  # noqa: BLE001 - not known is no
        return None, f"查不出能不能搬（{type(error).__name__}）"


def trash_root(rest):
    """The folder after --root of a line of delete_guard.py, or None."""
    words = [str(w) for w in rest]
    return next((words[k + 1] if w == "--root" else w[7:] for k, w in enumerate(words) if w == "--root" and k + 1 < len(words) or w.startswith("--root=")), None)


def trash_words(name, rest, folder):
    """The paths a `python delete_guard.py --trash` line moves, or None when it is no such line."""
    words = [str(w) for w in rest]
    at = next((k for k, w in enumerate(words) if re.split(r"[\\/]", w)[-1].lower() == "delete_guard.py"), None)
    if at is None or "--trash" not in words or not (PAUSE_PYTHON.fullmatch(name) or name == "delete_guard.py"):
        return None
    out, words = [], iter(words[at + 1:])
    for word in words:
        if word == "--words64":
            out += load_common().unpacked(next(words, ""))
        elif word == "--list":
            out += load_consent()._load("delete_guard").candidates_from([], arg_path(next(words, ""), folder))
        elif word in ("--repo", "--refs", "--root", "--keep", "--reclaim"):
            next(words, None)
        elif not word.startswith("-"):
            out.append(word)
    return [arg_path(w, folder) for w in out]


def near_name(path, cwd):
    """PATH as a line run in CWD names it: from there when both are on one disk, else in full. KI-598: both by their whole names; a project opened
    through a link had only one of them so, and on another disk that was an error that stopped the call."""
    whole = load_runtime().whole
    path, here = whole(path), whole(cwd)
    try:
        return os.path.relpath(path, here).replace("\\", "/")
    except ValueError:
        return path.as_posix()


def trash_line(call, named, base, notes=None):
    """(the line that moves what this delete names into a recycle folder, whose it is), or ("", why must_stay() or spare_place() is against it).
    NOTES: gets the lines of its own progress file that name it."""
    paths = []
    for word, full in named:
        found = [full] if full else sorted(glob.glob(os.path.join(base, str(word)))) if re.search(r"[*?]", str(word)) and not re.search(r"[$%`{}\[\]]", str(word)) else []
        if not found:
            return "", ""
        paths += [p for p in found if os.path.lexists(p)]
    if not paths:
        return "", ""
    top, stays = must_stay(dict(call, cwd=base), paths, notes=notes)
    more = "" if top == project_folder(call.get("cwd"))[0] else " --root "
    if stays and (top is None or not any((rule_path(str(p), base) + "/").startswith(rule_path(str(top), None).rstrip("/") + "/") for p in paths)):
        notes.clear() if notes else None
        (top, stays), more = spare_place(call, [os.path.join(base, str(p)) for p in paths], notes=notes), " --made-here --root "
    root = load_common().shell_word(str(top).replace("\\", "/")) if more and top else ""
    if stays or more and not root:
        return "", stays
    near = [near_name(p, call.get("cwd") or base) for p in paths]
    tool = str(pathlib.Path(__file__).with_name("delete_guard.py")).replace("\\", "/")
    return f'python -I -X utf8 "{tool}" --trash {load_common().shell_words(near)}{f" {NOTED}" if notes else ""}{more}{root}', root or "專案"


def noted_text(notes):
    """KI-655: the lines of the conversation's own progress file, for the stop that offers the recycle folder."""
    return ("\n你自己的進度檔提到它，先看過這幾行：寫著要留，就不要搬。\n  " + "\n  ".join(notes[:20]) + (f"\n  （還有 {len(notes) - 20} 行，打開檔案看）" if len(notes) > 20 else "")) if notes else ""


def keep_line(rest, folder):
    """The git line that puts aside what this git command would throw away, so that it takes nothing; "" for what git cannot put aside."""
    sub, args = git_split(rest)
    if sub not in ("reset", "checkout", "restore", "switch", "clean") or sub == "clean" and any(re.fullmatch(r"-[a-zA-Z]*[xX][a-zA-Z]*", str(a)) for a in args):
        return ""
    if sub == "reset" and any(not str(a).startswith("-") and str(a) != "HEAD" for a in args):  # it takes commits off the branch too: that is asked about
        return ""
    place, common = git_place(rest, folder), load_common()
    if not place:  # KI-571: after `cd $NAME`; which folder that is, no line can say
        return ""
    paths = [] if sub == "reset" else [str(a) for a in args if not str(a).startswith("-") and os.path.lexists(os.path.join(place, str(a)))]
    words = [common.shell_word(w) for w in [str(place).replace("\\", "/")] + (paths or ["."] * (sub == "clean"))]
    if None in words:
        return ""
    return " ".join([f"git -C {words[0]} stash push", *["-u"] * (sub == "clean"), f"-m dw-{datetime.datetime.now():%m%d-%H%M%S}", *["--", *words[1:]][:len(words) if words[1:] else 0]])


def kept_first(rest, folder, what, asked):
    """ASKED, or the stop that says how to put the work aside first; then the line as it was takes nothing away and is not stopped."""
    line = keep_line(rest, folder)
    return undo_text(what, line, "先把沒提交的改動收起來，再照原樣做一次就會過；要拿回來用 git stash list 找這個名字，再 git stash apply。", asked) if line else asked


def own_line(call):
    """own_temp() for a whole call: every delete on its line."""
    viewed = shell_view(call)
    line, shell = line_text(viewed), "powershell" if viewed.get("tool_name") == "PowerShell" else "bash"
    commands = list(simple_commands(FD_DUP.sub(" ", strip_heredocs(line) if shell == "bash" else line), shell))
    base = delete_folder(commands, call.get("cwd"), strip_heredocs(line) if shell == "bash" else line, shell)
    data = load_rules(str(pathlib.Path(__file__).with_name("guard_rules.json")))
    return bool(base) and own_temp(viewed, names_taken(data, commands, base, rule_path(str(pathlib.Path.home()), None)), commands, base)


def others_note(others, total, cwd):
    """The names of the files of others, and the way to delete the agent's own ones."""
    base = rule_path(cwd or os.getcwd(), None).rstrip("/") + "/"
    short = [p[len(base):] if p.startswith(base) else p for p in (rule_path(o, None) for o in others)]
    more = f"（還有 {len(short) - 20} 個）" if len(short) > 20 else ""
    return f"{total} 個檔裡有 {len(short)} 個不是這段對話做的：{' '.join(quote_blank(p) for p in short[:20])}{more}"


def lies_in(word, cwd, scratch, follow=False, bash=True):
    """KI-598: where the things this word of a delete names really lie, links followed. A link to a file, or one that leads nowhere, is itself what goes,
    so its own folder counts (not with FOLLOW: shred writes over the file behind it); a link to a folder counts as that folder, for some programs go
    into it. What only the shell knows ($NAME) is read as far as it is written, and not at all before SCRATCH(text) names a scratch folder."""
    text, cwd = os.path.expanduser(str(word)).replace("\\", "/"), cwd or os.getcwd()
    text = bash_name(text, cwd) if bash else text

    def real(path):
        if follow or path.endswith("/") or os.path.isdir(os.path.join(cwd, path)):
            return rule_path(path, cwd).rstrip("/")
        return rule_path(os.path.dirname(path) or ".", cwd).rstrip("/") + "/" + os.path.basename(path)
    known = re.split(r"[$%`]", text, maxsplit=1)
    if len(known) > 1:
        text = known[0].rpartition("/")[0] + "/x"
        if not scratch(text):
            return []
    if not re.search(r"[*?\[]", text) or os.path.lexists(os.path.join(cwd, text)):
        return [real(text)]
    at, end = next(m.start() for m in re.finditer(r"[^/]*[*?\[]", text)), time.monotonic() + 3
    top, parts = os.path.join(cwd, text[:at] or "."), text[at:].rstrip("/").split("/")
    out = [f"{rule_path(top, None).rstrip('/')}/{'/'.join(parts)}"]  # what is reached without a link lies here

    def look(folder, parts):
        """Every link on the way of the pattern; what the last part of it finds goes itself."""
        if time.monotonic() > end:
            raise TimeoutError
        part, more = parts[0], parts[1:]
        if re.search(r"[*?\[]", part):
            if not more:
                return
            with os.scandir(folder) as rows:
                found = [(one.path, one.stat(follow_symlinks=False)) for one in rows if fnmatch.fnmatch(one.name, part)]
        else:
            found = [(os.path.join(folder, part), os.lstat(os.path.join(folder, part)))]
        for path, info in found:
            if is_link(info) and more and next(glob.iglob(os.path.join(path, *more)), None) is None:
                continue  # nothing behind it that the pattern takes
            if is_link(info):
                out.append(real("/".join((path.replace("\\", "/"), *(re.sub(r".*[*?\[].*", "x", m) for m in more)))))
            elif more and stat.S_ISDIR(info.st_mode):
                with contextlib.suppress(FileNotFoundError, PermissionError):
                    look(path, more)
    try:
        look(top, parts)
    except TimeoutError:
        return ["/"]  # too many to look at: asked
    except OSError:
        pass  # nothing there
    return out


def delete_check(data, hits, commands, cwd, home, now=None, call=None):
    """5.0.0 (KI-165, KI-167): a G10 delete needs a fresh delete_guard.py --record pass for every path first (the keep /
    reclaim lists do not overlap and nothing still names the path); scratch, temp and cache folders (delete_check.skip)
    need none; a memory file is G56 (ask, a copy kept first) instead of G10. Without a pass the G10 ask becomes a deny;
    the worker's deny stays a deny. 5.1.0 (KI-298): files the agent made itself need nothing; a wildcard or a whole folder
    that takes files of others names them, in a shared scratch folder too."""
    g10 = next((h for h in hits if h[1] == "G10"), None)
    if g10 is None:
        return hits
    conf = dict(DELETE_CHECK, **(data.get("delete_check") or {}))
    named = delete_targets(data, commands, cwd, home)
    rest = [h for h in hits if h[1] != "G10"]
    # a scratch, temp or cache folder counts only when the command itself names it, not because the hook runs there
    # 6.0.0 (KI-475): nor does one the name leaves again (Temp/../../Roaming): it is read with its .. worked out
    settled = lambda word: posixpath.normpath(str(word).replace("\\", "/")) if ".." in str(word) else word  # noqa: E731
    by_name = lambda text: any(under_glob(g, text, home) for g in conf["skip"])  # noqa: E731
    scratch = bool(named) and all(any(under_glob(g, word, home) and under_glob(g, settled(word), home) for g in conf["skip"]) for word, _ in named)
    shell = "powershell" if call and call.get("tool_name") == "PowerShell" else "bash"
    line = line_text(call) if call else ""
    base = delete_folder(commands, cwd, strip_heredocs(line) if shell == "bash" else line, shell)
    roots, evidence = temp_places(call or {"cwd": cwd}) if scratch else ([], [])
    if scratch:  # 6.1.0 (KI-598): it has to lie in one too: a link in a scratch folder can lead into a project. The folder of the system may be a link itself
        follow = any(name.lower() == "shred" for name, _ in commands)
        scratch = all(by_name(real) or any((real + "/").startswith(r + "/") for r in roots) for word, _ in named for real in lies_in(word, base or cwd, by_name, follow, shell == "bash"))
    if scratch and call:  # 6.1.0 (KI-541): the whole folder of the system or the project, and evidence, are nobody's scratch
        places = [full or rule_path(os.path.dirname(word), cwd) for word, full in named]
        scratch = not any(p.rstrip("/") in roots or any((p + "/").startswith(e + "/") or (e + "/").startswith(p + "/") for e in evidence) for p in places)
    # 5.1.0 (KI-298): a wildcard or a whole folder in a scratch folder several agents share; a cache in it is nobody's
    cache = [g for g in conf["skip"] if g not in conf["shared"] and not re.search(r"(?i)/te?mp/", g)]
    wide = [(w, full) for w, full in named if any(under_glob(g, w, home) for g in conf["shared"])
            and not any(under_glob(g, w, home) for g in cache) and (full is None or os.path.isdir(full))]
    filtered = any(FILTER_OPTS.fullmatch(str(w).split(":")[0]) for name, words in commands
                   if name.lower() in ("find", "remove-item", "ri", "rm", "del", "erase", "rd") for w in words)
    if scratch and (not wide or filtered):  # names written out one by one are a list somebody chose
        return rest
    files = None
    if named and call and base:
        files = files_taken([(w, full and arg_path(w, base)) for w, full in wide] if scratch else [
            (bash_name(w, base) if shell == "bash" else w, full and named_path(w, w, base, shell == "bash")) for w, full in named], base)
    own, others = (made_by(call, files, cwd) if files else None) or ([], [])
    if scratch:
        others = [p for p in others if not any(under_glob(g, p.replace("\\", "/"), home) for g in cache)]
        if not others:
            return rest
        return rest + [("deny", "G10", f"`{wide[0][0]}` 會刪到別人放在共用暫存資料夾的檔（KI-298）：{others_note(others, len(files), cwd)}。"
                        "Allowed: 寫出自己的檔名逐一刪，不用萬用字元或整個資料夾")]
    # every file is one this agent made and nobody else touched, and the line adds no name this check cannot see
    kept = any("/.dw_trash" in (full or arg_path(word, cwd)).lower() for word, full in named)  # 6.1.0 (KI-544): what lies there was promised back
    if files and len(own) == len(files) and not kept and not HIDDEN_NAMES[call.get("tool_name") == "PowerShell"].search(line_text(call)):
        return rest
    if not kept and call and base and own_temp(call, names_taken(data, commands, base, home), commands, base):
        return rest
    # nothing named (xargs rm, a list read from the pipe) counts as a list the hook cannot see, like a wildcard
    targets = None if not named or any(full is None for _, full in named) else [full for _, full in named]
    if targets and any(h[1] == "G56" for h in hits) and all(under_glob(MEMORY_GLOB, t, home) for t in targets):
        return rest
    note = f"。{others_note(others, len(files), cwd)}" if others and not filtered and any(
        full is None or os.path.isdir(full) for _, full in named) else ""
    if g10[0] != "ask" or any(h[0] == "deny" for h in rest):  # another deny wins anyway; its message stays
        return [(d, i, r + note) if i == "G10" else (d, i, r) for d, i, r in hits] if note else hits
    norm = (lambda s: s.lower()) if os.name == "nt" else (lambda s: s)
    now = datetime.datetime.now().timestamp() if now is None else now
    passed = set()
    for entry in delete_records(cwd, conf["record"]):
        at = entry.get("at_epoch")
        if entry.get("result") == "CLEAN" and isinstance(at, (int, float)) and 0 <= now - at <= conf["ttl_hours"] * 3600:
            passed |= {norm(p.replace("\\", "/")).rstrip("/") for p in entry.get("paths", []) if isinstance(p, str)}
    open_ = [t for t in targets or [] if norm(t).rstrip("/") not in passed]
    if targets and not open_:
        return hits
    if targets is None:
        return rest + [("deny", "G10", unlisted_delete(named, cwd) + note)]
    return rest + [("deny", "G10", f"{open_[0]} 還沒查過能不能刪（KI-165）。Allowed: 先跑 `{guard_line(open_)}`"
                                    "（查保留清單，也查有沒有工單、計畫還提到它），過了再刪" + note)]


def guard_line(paths):
    """5.0.0 C2A (C1A ruling 20): the delete_guard command to run, with the paths filled in."""
    tool = str(pathlib.Path(__file__).with_name("delete_guard.py")).replace("\\", "/")
    return f"python {quote_blank(tool)} {load_common().shell_words(paths)} --repo . --record"


def unlisted_delete(named, cwd):
    """5.0.0 C2A (C1A ruling 21): the deny text for a delete whose list the hook cannot see (a wildcard, a variable,
    xargs); the way out is the explicit list, shown when a wildcard can be expanded here."""
    words = [w for w, full in named if full is None]
    found = []
    for word in words:
        if re.search(r"[*?]", word) and not re.search(r"[$%`]", word):
            base = pathlib.Path(cwd or os.getcwd())
            try:
                found += sorted(str(pathlib.Path(p).relative_to(base) if not os.path.isabs(word) else p).replace("\\", "/")
                                for p in glob.glob(str(base / word) if not os.path.isabs(word) else word))
            except (OSError, ValueError):
                pass
    shown = f"`{words[0]}`" if words else "從管線或 xargs 來的清單"
    if found:
        listed = found[:20]
        more = f"（還有 {len(found) - 20} 個）" if len(found) > 20 else ""
        way = f"現在對到 {' '.join(quote_blank(p) for p in listed)}{more}；跑 `{guard_line(listed)}`，過了再刪這些名字"
    else:
        way = f"先用 ls 或 echo 列出來，對它們跑 `{guard_line(['NAME1', 'NAME2'])}`，過了再刪"
    return f"{shown}：看不出會刪掉哪些檔。Allowed: 寫出每個檔名：{way}。暫存和快取資料夾不用查"


MCP_ID_KEY = re.compile(r"(?i)(?:^|_)(?:id|ids|path|paths|name|names|uri|url|key|file|files)$|[a-z](?:Id|Ids|Path|Name)$")


def mcp_target(call):
    """5.0.0 C2A (C1A ruling 19): the name a delete_guard record uses for an MCP delete:
    <tool>:<the id-like values of its input> (all scalar values when none looks like an id)."""
    tool_input = call.get("tool_input") if isinstance(call.get("tool_input"), dict) else {}
    def flat(value):
        return [str(v) for v in (value if isinstance(value, list) else [value]) if isinstance(v, (str, int, float))]
    keys = sorted(k for k in tool_input if MCP_ID_KEY.search(k)) or sorted(tool_input)
    return f"{call.get('tool_name')}:{','.join(v for k in keys for v in flat(tool_input[k]))}"


def mcp_delete_check(data, hits, call, cwd, now=None):
    """5.0.0 C2A (C1A ruling 19): G11 (an MCP delete) needs a fresh delete_guard.py --record pass for its target, the
    same as G10; without one the director's ask becomes a deny that names the command. The worker's deny stays."""
    g11 = next((h for h in hits if h[1] == "G11"), None)
    if g11 is None or g11[0] != "ask" or any(h[0] == "deny" for h in hits if h[1] != "G11"):
        return hits
    conf = dict(DELETE_CHECK, **(data.get("delete_check") or {}))
    target = mcp_target(call)
    now = datetime.datetime.now().timestamp() if now is None else now
    for entry in delete_records(cwd, conf["record"]):
        at = entry.get("at_epoch")
        if (entry.get("result") == "CLEAN" and isinstance(at, (int, float)) and 0 <= now - at <= conf["ttl_hours"] * 3600
                and target in [p for p in entry.get("paths", []) if isinstance(p, str)]):
            return hits
    return [h for h in hits if h[1] != "G11"] + [("deny", "G11", f"no delete_guard pass for {target} (C1A ruling 19); "
            f"Allowed: run `{guard_line([target])}` first, then the delete")]


def memory_backup(call, now=None):
    """5.0.0 (KI-167): copy each memory file a delete names into memory/_archive before the G56 question; the note
    says where. Copy failures are named, never fatal."""
    tool_input = call.get("tool_input") if isinstance(call.get("tool_input"), dict) else {}
    command, cwd = tool_input.get("command"), call.get("cwd") if isinstance(call.get("cwd"), str) else None
    if not isinstance(command, str):
        return ""
    shell = "powershell" if call.get("tool_name") == "PowerShell" else "bash"
    home = rule_path(str(pathlib.Path.home()), None)
    stamp = (now or datetime.datetime.now()).strftime("%Y%m%d-%H%M%S")
    kept = []
    for name, rest in simple_commands(FD_DUP.sub(" ", command), shell):
        for word in rest:
            if word.startswith("-"):
                continue
            full = arg_path(word, cwd)
            match = re.match(r"(.*/memory)/(.+)", full)
            if not (match and under_glob(MEMORY_GLOB, full, home) and os.path.isfile(full)):
                continue
            archive = pathlib.Path(match.group(1)) / "_archive"
            try:
                archive.mkdir(exist_ok=True)
                target, count = archive / f"{stamp}-{pathlib.Path(full).name}", 1
                while os.path.lexists(target):  # 6.0.0 (KI-422): two of one name in one second are two copies
                    count += 1
                    target = archive / f"{stamp}-{count}-{pathlib.Path(full).name}"
                shutil.copy2(full, target)
                kept.append(str(target).replace("\\", "/"))
            except OSError as error:
                kept.append(f"copy of {full} failed: {type(error).__name__}")
    return f" (kept: {', '.join(kept)})" if kept else ""


# 5.0.0 KI-212: a block of a read of the .ssh folder names the way to read only the public keys (the KI-212 forms
# that hand the whole folder to a reading command stay blocked; 總監 2026-12-12 asked the message to give the rewrite)
SSH_FOLDER = re.compile(r"(?i)(?<![\w.-])\.ssh(?![\w.-])")
SSH_WAYS = (". Allowed: name the public keys: cat ~/.ssh/*.pub; PowerShell Get-ChildItem ~/.ssh -Filter *.pub | "
            "Get-Content; find ~/.ssh -name '*.pub' -exec cat {} + (one -name, no -o); ls ~/.ssh lists the names")


def unknown_read(rule, commands, unresolved, cwd, home):
    """5.0.0 KI-220: (why, word) when a reading command of a secret rule (its path_args match) may read files known
    only when the line runs (the command name is an unset $NAME, or a word of it comes from a $(...) the hook cannot
    work out, read NAME, NAME=$(...)) and some word of the line names a file of the rule (as the shell may expand
    it, and what pipes hand on); else None. A line that names no such file is not taken to read one."""
    for m in as_list(rule["match"]):
        if m["kind"] != "shell" or not m.get("path_args"):
            continue
        why = f"the command name comes from ${unresolved}" if unresolved else next(
            (f"{n} gets {str(w)!r}" if str(w).strip() else f"{n} gets what a $(...) prints"
             for n, r in commands if any(re.fullmatch(c, n, re.I) for c in m["cmd"])
             for w in r if getattr(w, "unknown", False)), None)
        if why is None:
            continue
        word = next((a for _, r in commands for a in [a for w in r for a in word_alts(w)] + list(getattr(r, "piped", ()))
                     if path_word_hit(m["path_args"], m.get("path_except", []), a, cwd, home)), None)
        if word is not None:
            return why, word
    return None


def unknown_read_note(why, word):
    return (f" ({why}, known only when the line runs, so the hook cannot tell which files it reads; the line names "
            f"{word!r}, so that counts as a read of it. Allowed: write out the files it reads, such as cat docs/a.md)")


# 5.1.0 (KI-296, KI-297): what a PowerShell line shows. A rule match marked "shown" is judged by what the line puts
# on the screen, not by a name that stands in it: `$piiTokens = @()` and `$c = Import-Clixml x.clixml` show nothing,
# `$env:API_KEY`, `"key $env:API_KEY"` and `$c.GetNetworkCredential().Password` do.
PS_KEYWORD = re.compile(r"(?i)(?:if|elseif|else|while|for|foreach|switch|do|until|try|catch|finally|function|filter|"
                        r"begin|process|end|trap|param|class|enum|using)(?![\w-])")
PS_TARGET = re.compile(r"\$(?:\{([^}]+)\}|((?:[A-Za-z]\w*:)?[A-Za-z_]\w*))")
PS_ASSIGN_OP = re.compile(r"\s*(\+|-|\*|/|%|\?\?)?=(?!=)")
PS_HOST = {"write-host", "out-host", "oh", "out-default", "write-information", "write-warning", "write-verbose",
           "write-error", "write-debug"}
PS_ECHO = {"write-output", "echo", "write", "out-string", "convertto-json", "convertto-csv", "convertto-xml",
           "convertto-html", "convertto-yaml", "convertfrom-securestring", "join-string", "select-object", "select",
           "where-object", "where", "?", "foreach-object", "foreach", "%", "sort-object", "sort", "tee-object", "tee",
           "group-object", "group", "get-unique", "gu", "format-list", "fl", "format-table", "ft", "format-wide", "fw",
           "format-custom", "fc", "format-hex", "fhx", "select-string", "sls", "findstr", "more", "cat", "type",
           "grep", "head", "tail", "uniq", "cut", "sed", "awk", "tr", "base64", "xxd", "od", "strings"}
PS_PICK = {"select-object", "select", "format-list", "fl", "format-table", "ft", "format-wide", "fw", "foreach-object",
           "foreach", "%"}  # their plain words are property names
PS_RUN_BLOCK = {"invoke-command", "icm", "foreach-object", "foreach", "%", "where-object", "where", "?"}
# commands whose output is file text, names or dates: a local name filled from them is not a credential by its name
PS_PLAIN = {"get-content", "gc", "cat", "type", "get-childitem", "gci", "ls", "dir", "get-item", "gi", "import-csv",
            "select-string", "sls", "get-date", "split-path", "join-path", "resolve-path", "get-location", "get-process",
            "get-command", "test-path", "new-object", "measure-object", "convertfrom-csv", "get-random"} | PS_ECHO
# a member that is a size, a name or a yes/no, never the value
PS_SAFE_MEMBER = {"length", "count", "gettype", "psobject", "keys", "name", "username", "domain", "contains", "startswith",
                  "endswith", "equals", "indexof", "containskey", "exists", "compareto", "isnullorempty",
                  "isnullorwhitespace", "ismatch"}
PS_COMPARE = re.compile(r"(?i)(?<![\w-])-[ic]?(?:eq|ne|gt|ge|lt|le|like|notlike|match|notmatch|contains|notcontains|"
                        r"in|notin|is|isnot|and|or|xor|not)(?![\w-])")
# static methods that hand the text of their arguments on
PS_TEXT_METHOD = re.compile(r"(?i)(?:to\w*string|fromsecurestring|get(?:bytes|string)|format|join|concat|replace|escape\w*|"
                            r"trim\w*|substring|ptrtostring\w*|securestringto\w*|unescape\w*|write|writeline|insert|append)")


def ps_quote(text, i):
    """Index just past the PowerShell string that starts at text[i]."""
    q, i = text[i], i + 1
    while i < len(text):
        c = text[i]
        if c == "`" and q == '"':
            i += 2
        elif q == '"' and text.startswith("$(", i):
            i = ps_close(text, i + 1)
        elif c == q:
            if text[i + 1:i + 2] != q:
                return i + 1
            i += 2
        else:
            i += 1
    return len(text)


def ps_close(text, i):
    """Index just past the bracket that closes the one at text[i], quotes read."""
    depth = 0
    while i < len(text):
        c = text[i]
        if c == "`":
            i += 2
            continue
        if c in "'\"":
            i = ps_quote(text, i)
            continue
        if c == "$" and text[i + 1:i + 2] == "{":
            end = text.find("}", i)
            i = len(text) if end < 0 else end + 1
            continue
        depth += (c in "([{") - (c in ")]}")
        i += 1
        if depth <= 0:
            return i
    return len(text)


def ps_split(text, seps):
    """text cut at seps outside quotes and brackets; a new line after | , = + or before | does not end a statement."""
    out, start, i = [], 0, 0
    while i < len(text):
        c = text[i]
        if c == "`":
            i += 2
            continue
        if c in "'\"":
            i = ps_quote(text, i)
            continue
        if c == "$" and text[i + 1:i + 2] == "{":
            end = text.find("}", i)
            i = len(text) if end < 0 else end + 1
            continue
        if c in "([{":
            i = ps_close(text, i)
            continue
        sep = next((s for s in seps if text.startswith(s, i)), None)
        if sep == "|" and text.startswith("||", i):
            i += 2
            continue
        if sep == "\n" and (text[start:i].rstrip()[-1:] in tuple("|,=+") or text[i:].lstrip()[:1] == "|"):
            sep = None
        if sep:
            out.append(text[start:i])
            i = start = i + len(sep)
            continue
        i += 1
    out.append(text[start:])
    return out


# 5.1.0 (KI-296): a secret written to a file and read back on the same line is shown as well ($env:API_KEY | Out-File
# k.txt; Get-Content k.txt, echo $API_KEY > k.txt && cat k.txt); only written, or read back into a program, it is not
SHOW_FILE = {"get-content", "gc", "cat", "type", "select-string", "sls", "findstr", "more", "less", "head", "tail", "tac",
             "nl", "bat", "batcat", "grep", "egrep", "fgrep", "rg", "sed", "gsed", "awk", "gawk", "cut", "sort", "uniq",
             "strings", "xxd", "od", "hexdump", "format-hex", "fhx", "base64", "base32", "rev", "fold", "fmt", "column",
             "paste", "tr", "diff", "comm", "jq", "yq", "dd", "pr", "expand", "import-csv", "ipcsv", "import-clixml"}
SHOW_NOT = {"grep": r"-[A-Za-z]*[qclL][A-Za-z]*|--(?:quiet|silent|count|files-with(?:out)?-match(?:es)?)",
            "sed": r"-i.*|--in-place.*"}  # options with which the command prints no file text
SHOW_NOT.update({"egrep": SHOW_NOT["grep"], "fgrep": SHOW_NOT["grep"], "rg": SHOW_NOT["grep"], "gsed": SHOW_NOT["sed"]})
PS_FILE_OUT = {"out-file", "set-content", "sc", "add-content", "ac", "tee-object", "tee", "new-item", "ni", "export-csv",
               "epcsv", "export-clixml"}
SCREEN = re.compile(r"(?i)/dev/(?:stdout|stderr|tty|console|fd/\d+)|/proc/[^/]+/fd/\d+|(?:[\\/]{2}\.[\\/])?con(?:out\$)?:?")
NOWHERE = re.compile(r"(?i)\$null|\$\{null\}|nul:?|/dev/null")


class Search:
    """6.0.0 (KI-402): what a search asks: patterns, whether the case counts, which file names it reads. What cannot be told
    from the words (a pattern file, -v, a pattern this reader cannot read) counts as found."""

    def __init__(self, patterns, case=True, unknown=False, only=(), but=()):
        self.patterns, self.case, self.unknown, self.only, self.but = patterns, case, unknown, tuple(only), tuple(but)

    def reads(self, path):
        import fnmatch  # noqa: PLC0415
        parts = path.split("/")
        named = lambda globs, names: any(fnmatch.fnmatchcase(n, g.strip("/").split("/")[-1]) for g in globs for n in names)
        return (not self.only or named(self.only, parts[-1:])) and not named(self.but, parts)

    def finds(self, path):
        if self.unknown or not self.patterns:
            return True
        try:
            with open(path, "rb") as fh:
                text = fh.read(HELD_BYTES)
            text = text.decode("utf-16" if text[:2] in (b"\xff\xfe", b"\xfe\xff") else "utf-8", "replace")
            return any(re.search(p, text, re.M | (0 if self.case else re.I)) for p in self.patterns)
        except (OSError, ValueError, re.error, RecursionError):
            return True


def search_asked(name, rest):
    """The Search of a grep / rg / findstr command."""
    patterns, only, but, words, i = [], [], [], [], 0
    case, unknown, fixed = True, False, name in ("fgrep", "findstr")
    spec = SEARCH_OPTS[name]
    while i < len(rest):
        word, i = str(rest[i]), i + 1
        if name == "findstr":
            if word[:1] in "/-" and len(word) > 1:
                key, _, value = word[1:].partition(":")
                case, unknown = case and key.lower() != "i", unknown or key.lower() in ("v", "g", "r")
                patterns += [value] if key.lower() == "c" else []
            else:
                words.append(word)
            continue
        if not word.startswith("-") or word in ("-", "--"):
            words += [rest[i - 1]] if word != "--" else []
            continue
        if word.startswith("--"):
            opt, eq, value = word.partition("=")
            kind, letters = spec["long"].get(opt), opt
        else:
            at = next((k for k in range(1, len(word)) if spec["short"].get(word[k])), None)
            opt, kind = ("-" + word[at], spec["short"][word[at]]) if at else ("", None)
            value, letters = (word[at + 1:], word[1:at]) if at else ("", word[1:])
            eq = value
        if kind and not eq:
            value, i = (str(rest[i]) if i < len(rest) else ""), i + 1
        short = letters if not letters.startswith("--") else ""
        case = case and not ("i" in short or "S" in short and name == "rg" or letters in ("--ignore-case", "--smart-case"))
        fixed = fixed or "F" in short or letters == "--fixed-strings"
        unknown = unknown or "v" in short or letters == "--invert-match" or kind == "pattern_file"
        patterns += [value] if kind == "pattern" else []
        if opt in ("--include", "--glob", "--iglob", "-g") and value:
            (but if value.startswith("!") else only).append(value.lstrip("!"))
        elif opt in ("--exclude", "--exclude-dir"):
            but.append(value)
    if not patterns and words:
        unknown = unknown or getattr(words[0], "unknown", False)
        patterns = str(words[0]).split() if name == "findstr" else [str(words[0])]  # findstr "a b": either word
    if fixed:
        patterns = [re.escape(p) for p in patterns]
    elif name == "grep" and not any(re.fullmatch(r"-[A-Za-z]*[EP][A-Za-z]*|--(?:extended|perl)-regexp", str(w)) for w in rest):
        # a basic pattern: \| \( \+ are the operators, the plain ones are text
        patterns = [re.sub(r"\\?[|(){}+?]", lambda m: m[0][1:] if m[0][0] == "\\" else "\\" + m[0], p) for p in patterns]
    return Search(patterns, case, unknown, only, but)


class SecretFiles:
    """The files a line put a secret in, each with that secret's (kind, text); cwd follows a cd of the line. 5.1.0
    (KI-327): doubt: for a file an earlier call wrote, a check whether it is still that file; wrote: what this line puts
    a secret in, {key: (path, kind)}."""

    def __init__(self, cwd):
        self.cwd, self.holds, self.sunk = cwd or os.getcwd(), {}, False
        self.doubt, self.wrote = {}, {}
        self.real = {}  # key -> the path as it is written on the disk (a key is lower case)
        self.named = None  # named(word): the rule that keeps this file from being read by its name (.env), or None

    def below(self, word):
        """6.0.0 (KI-402): [(key, the rest of its path)] of the files with a secret somewhere below a folder a word names."""
        import fnmatch  # noqa: PLC0415
        top, out = self.path(word).rstrip("/"), []
        for key in list(self.holds):
            parts = key.split("/")
            for n in range(1, len(parts)):
                folder = "/".join(parts[:n])
                if (folder == top or WILDCARD.search(top) and folder.count("/") == top.count("/") and fnmatch.fnmatchcase(folder, top)) \
                        and (key not in self.doubt or self.doubt[key]()):
                    real = self.real.get(key, key).split("/")
                    out.append((key, "/".join(real[n:]), real[n - 1]))
                    break
        return out

    def searched(self, name, rest):
        """6.0.0 (KI-402): a search through a folder (grep -r X keys, rg X) prints the lines that match: the secret of the
        first file below it that has such a line, or None. A search that does not find the secret's file is no look at it."""
        if not self.holds or name not in ("grep", "egrep", "fgrep", "rg", "findstr"):
            return None
        plain_words = [str(w) for w in rest]
        deep = {"rg": True, "findstr": any(re.fullmatch(r"(?i)[/-]s", w) for w in plain_words)}.get(name, any(
            re.fullmatch(r"-[A-Za-z]*[rR][A-Za-z]*|--(?:dereference-)?recursive|--directories=recurse", w) for w in plain_words))
        if not deep:
            return None
        words, asked = path_words(name, rest), search_asked(name, rest)
        for word in words or ["."]:
            for key, inner, _ in self.below(word):
                if asked.reads(inner) and asked.finds(self.real.get(key, key)):
                    return (self.holds[key][0], f"{word}/{inner} holds {self.holds[key][1]}", *self.holds[key][2:])
        return None

    def below_asked(self, given):
        """searched() for the Grep tool: its pattern, -i, glob and the folder it looks in."""
        glob, text = str(given.get("glob") or ""), given.get("pattern")
        asked = Search([text] if isinstance(text, str) and text else [], given.get("-i") is not True, False, [glob] if glob and "{" not in glob else [])
        folder = str(given.get("path") or ".")
        for key, inner, _ in self.below(folder):
            if asked.reads(inner) and asked.finds(self.real.get(key, key)):
                return self.holds[key][0], f"{folder}/{inner} holds {self.holds[key][1]}"
        return None

    def path(self, word):
        word = re.sub(r"(?i)^\$\{?pwd\}?[/\\]", "", str(word)).replace("\\", "/")
        return arg_path(word, self.cwd).lower()

    def put(self, words, hit):
        for word in (a for w in words for a in word_alts(w) if a):
            self.holds[self.path(word)] = hit
            self.real[self.path(word)] = arg_path(word.replace("\\", "/"), self.cwd)
            self.wrote[self.path(word)] = (arg_path(word.replace("\\", "/"), self.cwd), hit[0])
            self.doubt.pop(self.path(word), None)

    def find(self, word):
        """The keys of the files with a secret a word names (* and ? too)."""
        import fnmatch  # noqa: PLC0415
        full = self.path(word)
        for key in [full] if full in self.holds else [p for p in self.holds if fnmatch.fnmatchcase(p, full)] if WILDCARD.search(full) else []:
            if key not in self.doubt or self.doubt[key]():
                self.doubt.pop(key, None)
                yield key
            else:
                del self.doubt[key], self.holds[key]

    def get(self, words):
        """The secret in the first of these files that holds one (a * or ? names each file it matches), or None."""
        for word in words if self.holds else ():
            hit = next((self.holds[key] for key in self.find(word)), None)
            if hit:
                return (hit[0], hit[1] if " holds " in hit[1] else f"{word} holds {hit[1]}", *hit[2:])
        return None

    def written(self, words, adds):
        """5.1.0 (KI-327): other text goes into these files: one written anew holds no secret any more, one the text is
        added to (>>) still does and is only another file than before."""
        for key in [k for w in words if self.holds for a in word_alts(w) if a for k in self.find(a)]:
            if adds:
                self.wrote[key] = (self.wrote.get(key) or (arg_path(key, None),))[0], self.holds[key][0]
            else:
                self.holds.pop(key), self.wrote.pop(key, None)

    def sink(self, hit, raw, values, shell, adds=False):
        """What of hit is still on the screen when the output goes to the > target raw."""
        found = [w for w in parse_seps("x " + raw, shell, dict(values)) if w[1]]
        word = next((w for _, words in found for w in words[1:] if w), raw)
        if not raw or raw[:1] == "(" and shell == "bash" or any(SCREEN.fullmatch(a) for a in word_alts(word)):
            return hit  # >(cat), /dev/stdout
        if hit:
            self.sunk = True
            if not NOWHERE.fullmatch(str(word)):
                self.put([word], hit)
        else:
            self.written([word], adds)
        return None

    def copied(self, name, rest):
        """cp / mv: the new file holds what the old one held."""
        dests = written_words(name, rest, self.cwd) if name in COPY_VERBS else [w for w in path_words(name, rest)][-1:]
        if dests and name not in COPY_VERBS and (dests[0].endswith(("/", "\\")) or os.path.isdir(arg_path(dests[0], self.cwd))):
            dests += [dests[0].rstrip("/\\") + "/" + re.split(r"[/\\]", str(w).rstrip("/\\"))[-1] for w in path_words(name, rest)[:-1]]
        sources = [w for w in path_candidates(name, rest) if w not in dests]
        for word in sources if self.holds else ():  # 6.0.0 (KI-402): a whole folder: each file in its new place
            for key, inner, folder in self.below(word):
                self.put([f"{str(d).rstrip('/')}/{part}{inner}" for d in dests for part in ("", folder + "/")], self.holds[key])
        rule = next((r for w in sources for r in [self.named(w)] if r), None) if self.named and name in MOVERS else None
        hit = self.get(sources) or rule and (rule, HELD_TEXT)
        if hit:
            self.put(dests, hit)

    def shown(self, name, rest):
        """The secret a command prints from a file, or None."""
        if name not in SHOW_FILE or name in SHOW_NOT and any(re.fullmatch(SHOW_NOT[name], w) for w in rest):
            if name in ("sed", "gsed"):  # sed -i: the rest of the file stays
                self.written(written_words(name, rest, self.cwd), True)
            return None
        return self.get(path_candidates(name, rest)) or self.searched(name, rest)

    def moved(self, rest):
        """cd FOLDER: where the next relative path starts."""
        folder = next((w for w in rest if not w.startswith("-")), None)
        if folder and "$" not in folder and not getattr(folder, "unknown", False):
            self.cwd = arg_path(str(folder), self.cwd)


class PsShown:
    """Reads one PowerShell script and collects in found the (kind, text) of each secret it shows. secret_name(name):
    whether a value under this name is a secret by the rules ($env:name, or $local:name.member for another variable);
    secret_command(name, rest): the id of the secret rule a command meets, or None. A name's state follows the line:
    "secret" (a secret was put in it), "literal" (written on the line), "plain" (text of files, names), "unknown" (what
    a command gave). A name the line never set is judged by its name."""

    ORDER = ("literal", "plain", "unknown")

    def __init__(self, secret_name, secret_command, files, bash):
        self.secret_name, self.secret_command = secret_name, secret_command
        self.files, self.bash = files, bash  # SecretFiles; bash(script): what a bash -c shows of them
        self.known, self.values, self.found, self.level, self.steps = {}, {}, [], 0, 0
        self.piped = []  # the paths the commands before a | hand on (Get-ChildItem *.clixml | Get-Content)

    def rise(self, state):
        self.level = max(self.level, self.ORDER.index(state))

    def script(self, text):
        for statement in ps_split(ps_text(text), (";", "\n", "&&", "||")):
            hit = self.statement(statement)
            if hit:
                self.found.append(hit)
        return self.found

    def output(self, text):
        """The first secret a script block or $(...) hands on (what it writes to the host goes to found)."""
        hits = [self.statement(s) for s in ps_split(text, (";", "\n", "&&", "||"))]
        return next((h for h in hits if h), None)

    def statement(self, text):
        self.steps += 1
        if self.steps > 4000:
            raise RecursionError
        text = text.strip()
        if not text:
            return None
        word = PS_KEYWORD.match(text)
        if word:
            return self.keyword(word.group(0).lower(), text[word.end():])
        m = re.match(r"(?i)(return|throw|exit)(?![\w-])", text)
        if m:
            return self.statement(text[m.end():])
        targets, value = self.assignment(text)
        if targets:
            self.assign(targets, value)
            return None
        return self.pipeline(text)

    def keyword(self, word, text):
        if word in ("param", "class", "enum", "using"):
            return None
        first_hit, i = None, 0
        while i < len(text):
            if text[i] in "'\"":
                i = ps_quote(text, i)
                continue
            if text[i] not in "({":
                i += 1
                continue
            end = ps_close(text, i)
            inner = text[i + 1:end - 1]
            if text[i] == "{":
                hit = self.keyword("case", inner) if word == "switch" else self.output(inner)
                first_hit = first_hit or hit
            else:
                each = re.match(r"(?is)\s*(\$[\w:]+)\s+in\b(.*)", inner) if word == "foreach" else None
                if each:
                    self.assign([each.group(1)], each.group(2))
                else:
                    self.output(inner)  # a condition: assignments count, its value is not shown
            i = end
        return first_hit

    def assignment(self, text):
        """(the $names set, the value text) when the statement is an assignment, else ([], "")."""
        names, i = [], 0
        while True:
            cast = re.match(r"\s*(?:\[[\w.,\[\]\s]+\]\s*)*", text[i:])
            i += cast.end()
            m = PS_TARGET.match(text, i)
            if not m:
                return [], ""
            names.append(m.group(0))
            i = m.end()
            while i < len(text) and (text[i] == "[" or re.match(r"\.\w", text[i:])):
                i = ps_close(text, i) if text[i] == "[" else i + re.match(r"\.\w+", text[i:]).end()
            op = PS_ASSIGN_OP.match(text, i)
            if op:
                return names + (["+"] if op.group(1) else []), text[op.end():]
            comma = re.match(r"\s*,", text[i:])
            if not comma:
                return [], ""
            i += comma.end()

    def assign(self, targets, value):
        more, rest = self.assignment(value)
        if more:  # $a = $b = value
            self.assign(more, rest)
            value = more[0]
        before, self.level = self.level, 0
        block = value.strip()
        hit = self.output(block[1:ps_close(block, 0) - 1]) if block[:1] == "{" else self.statement(value)
        state = ("secret", hit) if hit else (self.ORDER[self.level], None)
        self.level = before
        keep = "+" in targets
        for target in targets:
            if target == "+":
                continue
            key = self.key(target)
            old = self.known.get(key)
            if keep and old and (old[0] == "secret" or not hit and self.ORDER.index(old[0]) > self.ORDER.index(state[0])):
                continue
            self.known[key] = state
        if len(targets) == 1:
            parse_seps(f"{targets[0]} = {value}", "powershell", self.values)  # $f = '.env'; Get-Content $f

    @staticmethod
    def key(target):
        name = target.strip("${}").lower()
        return re.sub(r"^(?:script|global|local|private|variable):", "", name)

    @staticmethod
    def redirects(text):
        """(text without its > targets, the targets its output goes to)."""
        kept, outs, i = "", [], 0
        while i < len(text):
            c = text[i]
            if c != ">":
                end = (i + 2 if c == "`" else ps_quote(text, i) if c in "'\"" else ps_close(text, i) if c in "([{" else i + 1)
                kept, i = kept + text[i:end], end
                continue
            stream = re.search(r"(?:^|\s)([\d*])$", kept)
            kept = kept[:-1] if stream else kept
            adds = text.startswith(">>", i)
            start = i = re.compile(r">>?\s*").match(text, i).end()
            while i < len(text) and not text[i].isspace() and text[i] not in "|;>":
                i = (i + 2 if text[i] == "`" else ps_quote(text, i) if text[i] in "'\"" else
                     ps_close(text, i) if text[i] in "([{" else i + 1)
            if not stream or stream.group(1) in "1*":
                outs.append((text[start:i], adds))
        return kept, outs

    def pipeline(self, text):
        carried, outer = None, self.piped
        for k, part in enumerate(ps_split(text, ("|",))):
            part, outs = self.redirects(part) if ">" in part else (part, [])
            part = part.strip()
            if k == 0 and (part[:1] in tuple("$\"'([@,!+-") or part[:1].isdigit()):
                carried = self.expression(part)
            elif part:
                carried = self.command(part, carried)
            for raw, adds in outs:
                carried = self.files.sink(carried, raw, self.values, "powershell", adds)
        self.piped = outer
        return carried

    def groups(self, text):
        """What the (...), $(...) and {...} of an argument list write to the host; their own output goes to the command."""
        i = 0
        while i < len(text):
            if text[i] == "`":
                i += 2
            elif text[i] in "'\"":
                end = ps_quote(text, i)
                if text[i] == '"':
                    self.string(text[i + 1:end - 1])
                i = end
            elif text[i] in "({":
                end = ps_close(text, i)
                self.output(text[i + 1:end - 1])
                i = end
            else:
                i += 1

    def command(self, text, carried):
        call = re.match(r"\s*[&.]\s*(?=[\s{'\"$(])", text)
        if call:
            text = text[call.end():]
            if text[:1] == "{":
                return self.output(text[1:ps_close(text, 0) - 1])
        found = [w for w in parse_seps(text, "powershell", self.values) if w[1]]
        if not found:
            return None
        words = found[0][1]
        if call and words[0].startswith("$"):  # $f = { ... }; & $f
            return self.name(str(words[0]), "") if self.known.get(self.key(words[0]), ("",))[0] == "secret" else None
        name, rest = command_name(words[0]), Args(words[1:])
        head = re.match(r"\s*(?:'[^']*'|\"[^\"]*\"|\S+)", text)
        args = text[head.end():] if head else ""
        rest.piped = tuple(self.piped)
        rule = self.secret_command(name, rest)
        self.piped = self.piped + list(piped_paths(name, rest, "powershell"))
        if rule:
            return rule, " ".join([name] + ([str(w) for w in rest if not w.startswith("-")] or list(rest.piped))[:1])
        if name in CHANGE_DIR:
            self.files.moved(rest)
        for script, shell in run_scripts(name, rest):  # powershell -c / bash -c / cmd /c that reads such a file
            back = (PsShown(self.secret_name, self.secret_command, self.files, self.bash).script(script)
                    if shell == "powershell" else self.bash(script, shell, self.files))
            if back:
                return back[0]
        if name in PS_FILE_OUT:
            hit = carried or self.expression(args, words=True)
            if hit:
                self.files.put(written_words(name, rest, self.files.cwd), hit)
            elif self.files.holds:
                self.files.written(written_words(name, rest, self.files.cwd), name in ("add-content", "ac")
                                   or any(re.fullmatch(r"(?i)-a(?:p|pp|ppe|ppen|ppend)?", w) for w in rest))
            return carried if name in ("tee-object", "tee") else None
        if name in COPY_VERBS or name in MOVERS:
            self.files.copied(name, rest)
        back = self.files.shown(name, rest)
        if back and name not in PS_ECHO:
            return back
        carried = carried or back
        if name in PS_HOST:
            hit = carried or self.expression(args, words=True)
            if hit:
                self.found.append(hit)
            return None
        if name in ("get-variable", "gv"):
            names = ["$" + str(w) for w in rest if not w.startswith("-")]
            return next((h for h in (self.name(n, "") for n in names) if h), None)
        if name in ("set-variable", "sv", "new-variable", "nv"):
            named = [str(w) for w in rest if not w.startswith("-")]
            hit = self.expression(args, words=True)
            if named and hit:
                self.known[self.key(named[0])] = ("secret", hit)
            return None
        if name in PS_RUN_BLOCK and "{" in args:
            before = {k: self.known.get(k) for k in ("_", "psitem")}
            for k in before:
                self.known[k] = ("secret", carried) if carried else ("plain", None)
            at = args.index("{")
            hit = self.output(args[at + 1:ps_close(args, at) - 1])
            self.known.update(before)
            for k in [k for k, v in before.items() if v is None]:
                self.known.pop(k)
            return carried if name in ("where-object", "where", "?") else hit
        if name in PS_ECHO:
            if name in ("select-string", "sls") and any(w.lower() in ("-quiet", "-q") for w in rest):
                return None
            own = self.expression(args, words=True)
            picked = [w for w in rest if not w.startswith("-") and not w.isdigit() and not w.startswith("$")]
            picked = [p.lower() for w in picked for p in str(w).split(",") if p]
            if name in PS_PICK and picked and all(p in PS_SAFE_MEMBER for p in picked):
                return None
            return carried or own
        if name == "new-object" and any(w.lower().startswith("-p") for w in rest):  # -Property @{ a = $env:NAME }
            return self.expression(args, words=True)
        if name not in PS_PLAIN:
            self.rise("unknown")
        elif name not in PS_ECHO:
            self.rise("plain")
        self.groups(args)
        return None

    def name(self, target, members):
        """The secret a $name (with .member.member after it) shows, or None."""
        key = self.key(target)
        state, source = self.known.get(key, (None, None))
        if state == "secret":
            return source
        if state in self.ORDER:
            self.rise(state)
        if state == "literal":
            return None
        full = f"${key}" if key.startswith("env:") else f"$local:{key}"
        if state == "plain":
            full = "$local:_"
            if not members:
                return None
        return ("name", target + members) if self.secret_name(full + members.lower()) else None

    def string(self, text):
        """The first secret a "..." text puts in."""
        hit, i = None, 0
        while i < len(text):
            if text[i] == "`":
                i += 2
                continue
            if text.startswith("$(", i):
                end = ps_close(text, i + 1)
                hit, i = hit or self.output(text[i + 2:end - 1]), end
                continue
            m = PS_TARGET.match(text, i) if text[i] == "$" else None
            if m:
                hit, i = hit or self.name(m.group(0), ""), m.end()
                continue
            i += 1
        return hit

    def members(self, text, i):
        """(names of the .member / [index] chain at i, index past it, safe: one of them is a size, a name or a yes/no).
        A secret handed to a text method ('{0}'.Replace('x', $env:NAME)) is left in self.passed."""
        names, safe, self.passed = [], False, None
        while i < len(text):
            m = re.match(r"\??\.(\w+)", text[i:])
            if m:
                names.append("." + m.group(1))
                safe = safe or m.group(1).lower() in PS_SAFE_MEMBER
                i += m.end()
                if text[i:i + 1] == "(":
                    end = ps_close(text, i)
                    if PS_TEXT_METHOD.fullmatch(m.group(1)):
                        hit = self.expression(text[i + 1:end - 1])
                        self.passed = hit or self.passed
                    else:
                        self.groups(text[i:end])
                    i = end
            elif text[i] == "[":
                i = ps_close(text, i)
            else:
                break
        return "".join(names), i, safe

    def static(self, kind, text, i):
        """(secret, index past it) of [type]::Member(args) at the :: ."""
        m = re.match(r"::(\w+)", text[i:])
        if not m:
            return None, i + 2
        method, i, args = m.group(1), i + m.end(), ""
        if text[i:i + 1] == "(":
            end = ps_close(text, i)
            args, i = text[i + 1:end - 1], end
        low, hit = kind.lower(), None
        if low in ("environment", "system.environment") and method.lower() == "getenvironmentvariable":
            literal = re.match(r"\s*(['\"])([\w()]+)\1", args)
            if self.secret_name("$env:" + literal.group(2).lower() if literal else "[environment]::getenvironmentvariables"):
                hit = ("name", "$env:" + literal.group(2) if literal else f"[{kind}]::{method}")
        elif low in ("environment", "system.environment") and method.lower() == "getenvironmentvariables":
            hit = ("name", f"[{kind}]::{method}")
        elif low.endswith("file") and method.lower().startswith(("read", "openread", "opentext")):
            parsed = [w for w in parse_seps(f"Get-Content {args}", "powershell", self.values) if w[1]]
            rule = self.secret_command("get-content", Args(parsed[0][1][1:])) if parsed else None
            hit = (rule, f"[{kind}]::{method} {parsed[0][1][1]}") if rule else None
            hit = hit or parsed and self.files.get([a for w in parsed[0][1][1:2] for a in word_alts(w)]) or None
            self.rise("plain")
        elif low.endswith("file") and method.lower().startswith(("write", "append")):
            where, _, what = args.partition(",")
            put = self.expression(what)
            if put:
                self.files.put([w for _, words in parse_seps(f"x {where}", "powershell", self.values) for w in words[1:]], put)
        elif low in ("console", "system.console"):
            shown = self.expression(args)
            if shown:
                self.found.append(shown)
        elif PS_TEXT_METHOD.fullmatch(method):
            hit = self.expression(args)
        else:
            self.groups(args)
            self.rise("plain" if low.split(".")[-1] in ("string", "regex", "math", "datetime", "guid", "path", "int",
                                                       "directory", "convert", "timespan") else "unknown")
        _, i, safe = self.members(text, i)
        return None if safe else hit or self.passed, i

    def expression(self, text, words=False):
        """The first secret the value of an expression shows; words: text is a command's arguments ([ ] and operators
        are text there)."""
        if not words:
            text = self.branches(text)
            m = re.match(r"(?i)\s*\$(?:null|true|false)\s+-[ic]?(?:eq|ne)\s", text)
            if m:  # $null -ne $c: True or False
                self.groups(text[m.end():])
                return None
        hits, i, compare = [], 0, False
        while i < len(text):
            c = text[i]
            hit = None
            if c == "`":
                i += 2
                continue
            if c in "'\"":
                end = ps_quote(text, i)
                hit = self.string(text[i + 1:end - 1]) if c == '"' else None
                _, i, safe = self.members(text, end)
                hit = None if safe else hit or self.passed
            elif c == "[" and not words:
                end = ps_close(text, i)
                kind = text[i + 1:end - 1].strip()
                if text.startswith("::", end):
                    hit, i = self.static(kind, text, end)
                elif kind.lower() in ("bool", "void", "switch"):
                    break_at = re.search(r",|\s-", text[end:])
                    rest = text[end + break_at.start():] if break_at else ""
                    self.expression(text[end:len(text) - len(rest)])
                    text, i = rest, 0
                    continue
                else:
                    i = end
            elif c == "@" and text[i + 1:i + 2] == "{":
                end = ps_close(text, i + 1)
                for item in ps_split(text[i + 2:end - 1], (";", "\n")):
                    key, eq, value = item.partition("=")
                    hit = hit or (self.statement(value) if eq else None)
                _, i, safe = self.members(text, end)
                hit = None if safe else hit
            elif c == "{":
                i = ps_close(text, i)
            elif c == "(" or text.startswith(("$(", "@("), i):
                start = i + (c != "(")
                end = ps_close(text, start)
                inner = text[start + 1:end - 1]
                targets, value = self.assignment(inner) if c == "(" else ([], "")
                if targets:
                    self.assign(targets, value)
                    hit = self.name(targets[0], "")
                else:
                    hit = self.output(inner)
                names, i, safe = self.members(text, end)
                if not hit and names and not safe and self.secret_name("$local:_" + names.lower()):
                    hit = ("name", "(...)" + names)
                hit = None if safe else hit or self.passed
            elif c == "$" and PS_TARGET.match(text, i):
                m = PS_TARGET.match(text, i)
                names, i, safe = self.members(text, m.end())
                passed = self.passed
                hit = None if safe else self.name(m.group(0), names) or passed
            else:
                m = PS_COMPARE.match(text, i) if c == "-" and not words else None
                compare = compare or bool(m) or c == "!" and not words
                i += m.end() - i if m else 1
            if hit:
                hits.append(hit)
        if compare and all(h[0] == "name" and h[1].lower().startswith(("$env:", "${env:")) for h in hits):
            return None  # $env:NAME -eq 'x' shows True or False
        return hits[0] if hits else None

    @staticmethod
    def branches(text):
        """The two values of a PowerShell 7 `test ? a : b` (the test is not shown); any other text as it is."""
        parts = ps_split(text, (" ? ",))
        if len(parts) != 2:
            return text
        return " , ".join(ps_split(parts[1], (" : ",)))


def secret_by_name(rules, cwd, home):
    """named(word): the id of the rule under which `cat word` is stopped by the name of the file, or None."""
    return lambda word: next((r["id"] for r in rules for m in as_list(r["match"]) if m["kind"] == "shell" and m.get("path_args")
                              and shell_match(m, "cat", Args([word]), cwd, home)), None)


def ps_shown(script, rules, cwd, home, files=None):
    """5.1.0 (KI-296, KI-297): (rule id or "name", text) of each secret a PowerShell script shows, judged with the
    secret rules; None when this reader trips over the script (the rules then read its words as before)."""
    names = [c for r in rules for m in as_list(r["match"]) if m["kind"] == "shell" and m.get("shown")
             and not m.get("path_args") and not m.get("arg_search") for c in m["cmd"]]

    def secret_name(text):
        return any(re.fullmatch(c, text, re.I | re.S) for c in names)

    def secret_command(name, rest):
        return next((r["id"] for r in rules for m in as_list(r["match"]) if m["kind"] == "shell"
                     and (m.get("path_args") or not m.get("shown")) and shell_match(m, name, rest, cwd, home)), None)

    def bash(text, shell, held):
        inner = ShShown(held, lambda n, r: None, lambda s, f: None)  # its own secrets are read as commands of the line
        return [h[:2] for h in [inner.inner(text, shell)] if h]
    files = files or SecretFiles(cwd)
    files.named = files.named or secret_by_name(rules, cwd, home)
    try:
        return PsShown(secret_name, secret_command, files, bash).script(script)
    except (RecursionError, ValueError, IndexError, KeyError, TypeError, AttributeError, re.error):
        return None


SH_REDIRECT = re.compile(r"(\d*|&)(<<<|>>|>\||>&|<>|>|<)")
SH_KEYWORDS = re.compile(r"\s*(?:(?:if|then|else|elif|do|while|until|!|time)(?=\s)\s*)*")
SH_SHOWS = {"echo", "echo.", "printf", "print", "say"}


def sh_skip(text, i):
    """Index just past the quote, $(...), (...), ${...}, { ...; } group, comment or plain character at text[i] (Bash)."""
    c, start = text[i], i == 0 or text[i - 1] in " \t\r\n;&|("
    if c == "\\":
        return i + 2
    if c == "'":
        end = text.find("'", i + 1)
        return len(text) if end < 0 else end + 1
    if text.startswith("$'", i):
        return ansi_c(text, i)[1]
    if c == '"':
        i += 1
        while i < len(text) and text[i] != '"':
            i = sh_skip(text, i) if text[i] in "\\`" or text.startswith("$(", i) else i + 1
        return i + 1
    if c == "`":
        return matching_end(text, i)
    if text.startswith("${", i):
        end = text.find("}", i)
        return len(text) if end < 0 else end + 1
    if c == "#" and start:
        end = text.find("\n", i)
        return len(text) if end < 0 else end
    if c == "(" or text.startswith(("$(", "<(", ">("), i):
        i += 1 if c == "(" else 2
        while i < len(text) and text[i] != ")":
            i = sh_skip(text, i)
        return i + 1
    if c == "{" and start and text[i + 1:i + 2] in tuple(" \t\r\n"):
        i += 1
        while i < len(text) and not (text[i] == "}" and text[i - 1] in " \t\r\n;"):
            i = sh_skip(text, i)
        return i + 1
    return i + 1


def sh_split(text, seps):
    """text cut at seps outside quotes and brackets; the & or | of a redirect (&>, >|) does not cut."""
    out, start, i = [], 0, 0
    while i < len(text):
        sep = next((s for s in seps if text.startswith(s, i)), None)
        if sep and (text[i - 1:i] == ">" and sep in "&|" or text.startswith("&>", i) or sep == "|" and text.startswith("||", i)):
            i += 2 if sep == "|" and text[i - 1:i] != ">" else 1
            continue
        if sep:
            out.append(text[start:i])
            i = start = i + len(sep)
            continue
        i = sh_skip(text, i)
    out.append(text[start:])
    return out


def sh_inner(text):
    """The scripts of the $(...), `...` and <(...) of a command."""
    out, i, quoted = [], 0, False
    while i < len(text):
        if text[i] == '"':
            quoted, i = not quoted, i + 1
            continue
        end = i + 1 if quoted and text[i] in "'#(<{" else sh_skip(text, i)
        if text[i] == "`" or text.startswith("$(", i) and not text.startswith("$((", i) or text.startswith("<(", i) and not quoted:
            out.append(text[i + (1 if text[i] == "`" else 2):end - 1])
        i = end
    return out


class ShShown:
    """5.1.0 (KI-296): follows the secrets of a Bash line into files and back. A hit is (kind, text, way): way "name" a
    secret an output command prints, "file" one read back from a file, "ran" what a program made of one it was piped.
    found: what the line shows; files.sunk: some output with a secret went to a file or to nowhere."""

    def __init__(self, files, secret, powershell):
        self.files, self.secret, self.powershell = files, secret, powershell
        self.values, self.known, self.steps = {}, {}, 0

    def output(self, text):
        hits, statements = [], sh_split(text, (";", "\n", "&&", "||", "&"))
        for k, statement in enumerate(statements):
            if re.match(r"\s*while\s(?:\s*\w+=\S*)*\s*read\b", statement):  # while read l; do ...; done < FILE
                statement += next((m.group(1) for s in statements[k:] for m in [re.match(r"\s*done\s*(<\s*[^\s<(]\S*)", s)] if m), "")
            hits.append(self.pipeline(statement))
        return [h for h in hits if h]

    def first(self, text):
        return next(iter(self.output(text)), None)

    def pipeline(self, text):
        self.steps += 1
        if self.steps > 2000:
            raise RecursionError
        carried = None
        for part in sh_split(text, ("|&", "|")):
            carried = self.part(part, carried)
        return carried

    def part(self, text, carried):
        """What one command of a pipeline leaves on its standard output."""
        outs, kept, i = [], "", 0
        while i < len(text):
            m = SH_REDIRECT.match(text, i) if text[i] in "<>&" or text[i].isdigit() and text[i - 1:i] in ("", " ", "\t") else None
            if not m or m.group(2) == "<" and text.startswith("<(", i):
                end = sh_skip(text, i)
                kept, i = kept + text[i:end], end
                continue
            i = m.end()
            while text[i:i + 1] in (" ", "\t"):
                i += 1
            start = i
            while i < len(text) and text[i] not in " \t\r\n;|&<>" or i == start and text.startswith((">(", "<("), i):
                i = sh_skip(text, i)
            raw = text[start:i].lstrip("<>")
            kept += " "
            if m.group(2) == "<<<":
                carried = self.word_hit(raw) or carried
            elif m.group(2) in ("<", "<>"):
                words = [w for _, ws in parse_seps("x " + raw, "bash", dict(self.values)) for w in ws[1:]]
                carried = self.back(self.files.get([a for w in words for a in word_alts(w)])) or carried
            elif m.group(1) in ("", "1", "&"):
                outs.append((raw, m.group(2) == ">>"))
        kept = kept[SH_KEYWORDS.match(kept).end():].strip()
        each = re.match(r"(?s)for\s+(\w+)\s+in\b(.*)", kept)
        if each:
            self.known[each.group(1)] = self.word_hit(each.group(2))
            return None
        if kept[:1] in ("(", "{") and sh_skip(kept, 0) >= len(kept) and kept[1:2] != "(":
            cwd = self.files.cwd
            hit = self.first(kept[1:-1])
            self.files.cwd = cwd if kept[0] == "(" else self.files.cwd
        elif kept:
            hit = self.command(kept, carried)
        else:
            hit = carried  # $(< FILE)
        for raw, adds in outs:
            left = self.files.sink(hit if not hit or hit[2] != "ran" else None, raw, self.values, "bash",
                                   adds or bool(hit))
            self.files.sunk = self.files.sunk or bool(hit) and not left
            hit = left
        return hit

    @staticmethod
    def back(hit):
        return hit and (*hit[:2], "file")

    def word_hit(self, text):
        """The secret the words of text hold: from a $(cat FILE), from a name that got one."""
        hit = next((h for h in [self.first(s) for s in sh_inner(text)] if h), None)
        names = re.findall(r"\$\{?(\w+)", re.sub(r"'[^']*'", "", text))
        hit = hit or next((self.known[n] for n in names if self.known.get(n)), None)
        if not hit:
            words = [Args(ws[1:]) for _, ws in parse_seps("echo " + text, "bash", dict(self.values)) if ws[0] == "echo"]
            kind = next((k for k in (self.secret("echo", w) for w in words) if k), None)
            hit = kind and (*kind, "file")
        return self.back(hit)

    def command(self, text, carried):
        top, plain_text, i = [], "", 0
        while i < len(text):  # <(...) is one word, the name of a pipe
            end = sh_skip(text, i)
            plain_text, i = plain_text + ("/dev/fd/9" if text.startswith("<(", i) else text[i:end]), end
        parse_seps(plain_text, "bash", self.values, top)
        if not top:
            return None
        words = top[-1][1]
        args, wrappers = strip_wrappers(words, "bash")
        sets = [m for m in (re.match(r"(?s)(\w+)\+?=", w) for w in words) if m]
        if not args or command_name(args[0]) in ("export", "local", "readonly", "declare", "typeset"):
            hit = self.word_hit(text) if sets else None
            for m in sets:
                self.known[m.group(1)] = hit
            return None
        name, rest = command_name(args[0]), Args(args[1:])
        given = None
        if "$" in text or "`" in text or "<(" in text:
            given = next((h for h in [self.first(s) for s in sh_inner(text)] if h), None) or next(
                (self.known[n] for n in re.findall(r"\$\{?(\w+)", re.sub(r"'[^']*'", "", text)) if self.known.get(n)), None)
        if name in CHANGE_DIR:
            self.files.moved(rest)
            return None
        if name == "read":
            self.known.update({str(w): self.back(carried) for w in rest if not w.startswith("-")})
            return None
        if name == "find":
            return next(((*h[:2], "name") for n, r in find_exec(rest) for h in (self.secret(n, r), self.files.shown(n, r)) if h), None)
        kind = self.secret(name, rest)
        if kind:
            return (*kind, "name")
        scripts = run_scripts(name, rest)
        if scripts:
            return next((h for h in [self.inner(*s) for s in scripts] if h), None)
        if name in COPY_VERBS or name in MOVERS:
            self.files.copied(name, rest)
            return None
        if name == "tee":
            if carried:
                self.files.put([w for w in rest if not w.startswith("-")], carried)
            else:
                self.files.written([w for w in rest if not w.startswith("-")], any(re.fullmatch(r"-\w*a\w*|--append", w) for w in rest))
            return carried
        if name in SH_SHOWS:
            return self.back(given or (carried if "xargs" in wrappers else None)) or (
                carried if carried and carried[2] != "file" else None)
        if name in SHOW_FILE:
            if name in SHOW_NOT and any(re.fullmatch(SHOW_NOT[name], w) for w in rest):
                return (*carried[:2], "ran") if carried and carried[2] != "file" else None
            return self.back(self.files.shown(name, rest)) or carried or (self.back(given) if "<(" in text else None)
        return (*carried[:2], "ran") if carried and carried[2] != "file" else None

    def inner(self, script, shell):
        """What a script given to another shell shows (bash -c, powershell -c, cmd /c)."""
        if shell == "powershell":
            found = self.powershell(script, self.files)
            return (*found[0], "name") if found else None
        if shell == "bash":
            return self.first(script)
        return next(((*h[:2], "file") for n, r in simple_commands(script, shell)
                     for h in (self.secret(n, r), self.files.shown(n, r)) if h), None)


def sh_shown(line, rules, cwd, home, files=None):
    """5.1.0 (KI-296): ((rule id, text) of each secret a Bash line shows, whether output with a secret went to a file);
    None when this reader trips over the line (the rules then read its words as before)."""
    def secret(name, rest):
        return next(((r["id"], matched_text(m, name, rest, cwd, home)) for r in rules for m in as_list(r["match"])
                     if m["kind"] == "shell" and not m.get("path_args") and shell_match(m, name, rest, cwd, home)), None)
    files = files or SecretFiles(cwd)
    files.named = secret_by_name(rules, cwd, home)
    try:
        hits = ShShown(files, secret, lambda s, f: ps_shown(s, rules, cwd, home, f)).output(strip_heredocs(line))
        return [h[:2] for h in hits], files.sunk
    except (RecursionError, ValueError, IndexError, KeyError, TypeError, AttributeError, re.error):
        return None


# ---- 5.1.0 (KI-327): the files an earlier call of the same conversation put a secret in ----
# `echo $API_KEY > k.txt` and, in the next call, `cat k.txt` showed the key: each call was judged alone. The paths a
# call writes a secret to (as the readers above see it) are kept for the conversation, and a later call that shows
# such a file is stopped like the secret itself. Purpose: the value never enters the transcript.
#   not stopped: KEY="$(cat k.txt)" ./deploy.sh, docker login --password-stdin < k.txt (a program gets it, the screen
#   does not); rm, mv, cp, wc -c, ls of the file; the file once it was written anew with other text (its hash differs)
#   way out: use it without showing it, or write it anew / delete it; every entry ends by itself after HELD_HOURS
# Kept: the path, the rule's id, the time, size and change time, and a hash salted with the conversation's id. Never any
# text of the file. A conversation without such a file costs one look for the folder; no record is ever worth an error.
HELD_TEXT = "a secret an earlier command wrote"
HELD_NOTE = (" (an earlier command of this conversation wrote a secret into this file, 5.1.0 KI-327. Allowed: hand it on "
             "without showing it, KEY=\"$(cat FILE)\" COMMAND or COMMAND < FILE; wc -c FILE; write it anew or delete it)")
HELD_HOURS, HELD_MAX, HELD_BYTES, HELD_SLOW = 24, 200, 8 * 1024 * 1024, 3600


def held_folder():
    """The folder of the records: in the user's temp folder, one per user where that folder is shared."""
    base = next((os.environ[k] for k in ("TMPDIR", "TEMP", "TMP") if os.environ.get(k)), "/tmp")
    return os.path.join(base, "dw-secret-files" + (f"-{os.getuid()}" if hasattr(os, "getuid") else ""))


class Held:
    """The record of one conversation. rows: {path: row}, the latest row of each path."""

    def __init__(self, call, now=None):
        session = call.get("session_id")
        self.now = datetime.datetime.now().timestamp() if now is None else now
        self.rows, self.used, self.file, self.folder = {}, [], None, held_folder()
        if not isinstance(session, str) or not session:
            return
        self.salt = session
        name = session if re.fullmatch(r"[\w-]{1,80}", session) else session.encode("utf-8", "replace").hex()[:120]
        self.file = os.path.join(self.folder, name + ".jsonl")
        try:
            if not os.path.isfile(self.file) or not self.ours():
                return
            with open(self.file, encoding="utf-8") as fh:
                lines = fh.read(1024 * 1024).splitlines()
        except (OSError, ValueError):
            return
        for line in lines:
            try:
                row = json.loads(line)
                if 0 <= self.now - row["at"] <= HELD_HOURS * 3600:
                    self.rows.pop(row["path"], None)  # the newest row is the last one
                    self.rows[row["path"]] = row
            except (ValueError, TypeError, KeyError):
                continue
        self.rows = dict(list(self.rows.items())[-HELD_MAX:])
        self.settle()
        if len(lines) > 4 * HELD_MAX:
            self.write(list(self.rows.values()), anew=True)

    def ours(self):
        """POSIX: the folder and the record belong to this user and are no links (a shared /tmp)."""
        return not hasattr(os, "getuid") or all(not os.path.islink(p) and os.lstat(p).st_uid == os.getuid()
                                                for p in (self.folder, self.file) if os.path.lexists(p))

    @staticmethod
    def state(path):
        try:
            info = os.stat(path)
            return [info.st_mtime_ns, info.st_size] if os.path.isfile(path) else None
        except (OSError, ValueError):
            return None

    def digest(self, path):
        import hashlib  # noqa: PLC0415 - only for a file in the record
        try:
            with open(path, "rb") as fh:
                return hashlib.sha256(f"{self.salt}|{os.path.getsize(path)}|".encode("utf-8", "replace") + fh.read(HELD_BYTES)).hexdigest()
        except (OSError, ValueError):
            return None

    def settle(self):
        """The call that was let through has run by now: the file as it left it is the one that holds the secret."""
        new = []
        for path, row in self.rows.items():
            state = None if row.get("hash") else self.state(path)
            if state and state != row.get("before") and state[0] / 1e9 <= row["at"] + HELD_SLOW:
                row["hash"] = self.digest(path)
                new.append(row)
        self.write(new)

    def files(self, cwd):
        """SecretFiles that start with the record; what the line writes is taken from them by keep."""
        out = SecretFiles(cwd)
        for path, row in self.rows.items():
            if row.get("hash"):
                key = path.lower()
                out.holds[key] = (row.get("rule"), HELD_TEXT)
                out.real[key] = path
                out.doubt[key] = lambda p=path, h=row["hash"]: self.digest(p) == h
        self.used.append(out)
        return out

    def keep(self):
        """After the checks let the call through: note the files it is about to write a secret to."""
        found = {path: rule for out in self.used for path, rule in out.wrote.values()
                 if rule and not re.search(r"[*?$%`]|^/(?:dev|proc)/|/nul$", path)}
        self.write([{"path": path, "rule": rule, "at": self.now, "before": self.state(path)}
                    for path, rule in list(found.items())[:HELD_MAX]])

    def write(self, rows, anew=False):
        if not rows or not self.file:
            return
        try:
            first = not os.path.exists(self.file)
            os.makedirs(self.folder, mode=0o700, exist_ok=True)
            if not self.ours():
                return
            if first:  # records of conversations that ended long ago
                for old in os.scandir(self.folder):
                    if old.name.endswith(".jsonl") and self.now - old.stat().st_mtime > HELD_HOURS * 3600:
                        os.unlink(old.path)
            text = "".join(json.dumps(row) + "\n" for row in rows).encode("utf-8")
            place = self.file + ".new" if anew else self.file
            fh = os.open(place, os.O_WRONLY | os.O_CREAT | (os.O_TRUNC if anew else os.O_APPEND) | getattr(os, "O_BINARY", 0), 0o600)
            try:
                os.write(fh, text)
            finally:
                os.close(fh)
            if anew:
                os.replace(place, self.file)
        except OSError:
            pass


def held_by(call, data):
    """The record for this call, or None: no secret rule to judge by, or a record that cannot be read."""
    try:
        return Held(call) if any(r.get("category") == "secret" for r in data["rules"]) else None
    except Exception:  # noqa: BLE001 - without the record the call is judged alone, as before
        return None


def matched_text(m, name, rest, cwd, home):
    """5.1.0 (KI-296): the part of a command a secret rule matched, for the message: the command with the variable's
    name, the path word or the option; anything after a = is ***. Never a value."""
    part = ""
    if m.get("arg_search"):
        found = next((x for r in m["arg_search"] for a in searched(m, rest) for x in [re.search(r, a)] if x), None)
        part = re.match(r"\w*", found.string[found.end():]).group(0) if found else ""
        part = found.group(0) + part if found else ""
    elif m.get("path_args"):
        part = next((a for a in path_candidates(name, rest)
                     if path_word_hit(m["path_args"], m.get("path_except", []), a, cwd, home)), "")
    elif m.get("args"):
        part = " ".join(positional(name, rest)[:len(m["args"])])
    elif m.get("flags"):
        part = next((a for f in m["flags"] for a in rest if re.fullmatch(f, a, re.I)), "")
    return f"{name} {part}".strip()


def matched_note(text):
    """The matched part as a short note: one line, no angle brackets, a value after = masked."""
    text = re.sub(r"=.*", "=***", " ".join(str(text).split()), flags=re.S).translate({ord("<"): "(", ord(">"): ")"})
    return f" [matched: `{text if len(text) <= 80 else text[:77] + '...'}`]" if text else ""


PS_LINE = re.compile(r"(?i)\$env:|(?:^|[\s;|({])(?:get|set|remove|new|copy|move|invoke|start|stop|write|import|export|out|select|where|"
                     r"foreach|test|convertfrom|convertto|clear|rename|add)-[a-z]+(?![\w-])")


def one_line(call):
    """6.0.0 (KI-475): the call with its command as one line: some platforms send the words as a list (["bash", "-lc", "rm -rf x"]), and every check
    here reads a line. A word that is not plain is quoted, but for && and the like; a list whose first item is a piece of a line is joined as it is."""
    given = call.get("tool_input")
    words = given.get("command") if isinstance(given, dict) else None
    if not isinstance(words, list) or not words or not all(isinstance(w, str) for w in words):
        return call
    if len(words) == 1 or re.search(r"\s", words[0].strip()) and not os.path.isabs(words[0]):
        return dict(call, tool_input=dict(given, command=" ".join(words)))
    quote = (lambda w: "'" + w.replace("'", "''") + "'") if call.get("tool_name") == "PowerShell" else (lambda w: "'" + w.replace("'", "'\\''") + "'")
    said = [w if re.fullmatch(r"[\w./:=@%+,\\-]+|&&|\|\|?|;|\d?>>?|<|\d?>&\d", w) and not (w.count("\\") and call.get("tool_name") != "PowerShell") else quote(w) for w in words]
    return dict(call, tool_input=dict(given, command=("& " if call.get("tool_name") == "PowerShell" and said[0][:1] == "'" else "") + " ".join(said)))


UNREAD = "hook-input-unread"  # the name consent.ask_tool keeps "told once in this conversation" under


def unread(text):
    """(what cannot be read, the call as far as it can be told) of a hook's input that holds something no check can look at, or (None, call). Silent as
    before: nothing at all, a call without a command, and what no tool runs either (a command that is a number, an input that is a plain text)."""
    try:
        call = json.loads(text) if text.strip() else {}
    except ValueError:
        return "輸入不是完整的 JSON", {}
    if not isinstance(call, dict):
        return ("輸入不是一個動作（不是 JSON 物件）", {}) if call else (None, {})
    given = call.get("tool_input")
    if isinstance(given, str) and given.strip():
        try:
            given = json.loads(given)
        except ValueError:
            pass
        if isinstance(given, dict):
            call = dict(call, tool_input=given)
    call = one_line(call)
    if given and isinstance(given, list):
        return "工具的輸入（tool_input）是一串清單，不是一組欄位", dict(call, tool_input={})
    line = call["tool_input"].get("command") if isinstance(call.get("tool_input"), dict) else None
    if call.get("tool_name") in SHELL_TOOLS and line and isinstance(line, (dict, list)):
        return "指令（command）不是文字，也不是一串字", call
    return None, call


def unread_once(call):
    """Stop now? True for the first such call of a conversation. Not when the conversation is not known (it would stop every time), nor when that
    it was told cannot be kept, nor for a sample of a check."""
    if os.environ.get("DW_HOOK_SAMPLE") or not isinstance(call.get("session_id"), str) or not call["session_id"].strip():
        return False
    try:
        return load_consent().ask_tool(call, UNREAD, UNREAD)
    except Exception:  # noqa: BLE001 - see above
        return False


def unread_text(what, stop):
    return (f"hook_guard {'BLOCKED ' if stop else 'reminder '}[HOOK_UNREAD]: 守門讀不懂這次的動作（{what}），所以沒有檢查過。"
            + ("先停一次，不是不准。先看這個動作會不會刪除、覆蓋、推送或傳送東西：不會，就照原樣再做一次（同一個對話不會再停）；會，就改成一行普通的指令，"
               "或把指令存成腳本檔再執行，讓守門看得到。" if stop else "這次照做。會刪除、覆蓋、推送或傳送東西的，改成一行普通的指令或腳本檔再做。")
            + "常常出現就回報總監：可能是平台換了格式，守門要更新。")


def shell_view(call):
    """5.1.0 (KI-312): the call of an MCP tool whose input has a command text (a terminal of an MCP server), as the Bash
    or PowerShell call it amounts to; mcp_tool keeps its name. Any other call comes back as it is. An args list is
    joined on; the folder the input names is where it runs."""
    tool, given = call.get("tool_name"), call.get("tool_input")
    if not (isinstance(tool, str) and tool.startswith("mcp__") and isinstance(given, dict) and isinstance(given.get("command"), str)):
        return call
    line, args = given["command"], given.get("args")
    if isinstance(args, list) and all(isinstance(w, str) for w in args):
        line = " ".join([line, *("'" + w.replace("'", "'\\''") + "'" if re.search(r"[^\w./:=@%+,-]", w) else w for w in args)])
    named = str(given.get("shell") or "").lower()
    powershell = bool(re.search(r"powershell|pwsh", named)) or not named and bool(PS_LINE.search(line))
    folder = next((given[k] for k in ("cwd", "workdir", "working_directory", "workingDirectory") if isinstance(given.get(k), str)
                   and given[k]), None)
    base = call.get("cwd") if isinstance(call.get("cwd"), str) else None
    return dict(call, tool_name="PowerShell" if powershell else "Bash", mcp_tool=tool, tool_input=dict(given, command=line),
                **({"cwd": os.path.join(base or os.getcwd(), folder)} if folder else {}))


def decide(data, profile, call, rules_path, full=None, held=None):
    """All (decision, id, reason) the rules give for one hook input; empty when none applies. held: the record of the
    files an earlier call put a secret in (Held, 5.1.0 KI-327). full: the command as
    sent, here-document bodies included, when call holds it without them (main strips them for every other check);
    the code python - <<EOF reads is read from it (5.0.0 KI-219)."""
    tool = call.get("tool_name") if isinstance(call.get("tool_name"), str) else ""
    if tool in data.get("internal_report_tools", []):
        return []
    call = shell_view(mcp_call(call))
    tool = call.get("tool_name") if isinstance(call.get("tool_name"), str) else ""
    mcp_tool = call.get("mcp_tool") or tool
    tool_input = call.get("tool_input") if isinstance(call.get("tool_input"), dict) else {}
    cwd = call.get("cwd") if isinstance(call.get("cwd"), str) else None
    command = tool_input.get("command")
    # Monitor's command goes through PreToolUse hooks since Claude Code 2.1.314 (input field NOT_VERIFIED: command)
    shell_call = tool in SHELL_TOOLS and isinstance(command, str)
    shell = "powershell" if tool == "PowerShell" else "bash"
    unresolved = None
    if shell_call:  # 5.0.0 C2A (C1A ruling 6): $NAME set on the line -> every rule sees the real command
        command, unresolved = resolve_names(command, shell)
    # 2>&1 is dropped first: its & would otherwise split the line and leave "2>" looking like a redirect
    scripts = []
    commands = list(simple_commands(FD_DUP.sub(" ", command), shell, scripts=scripts)) if shell_call else []
    line_targets = put_in_targets(redirect_targets(command, shell), commands) if shell_call else []  # 5.0.0 KI-227
    line_targets += put_in_targets(script_redirects(commands), commands) if shell_call else []  # 5.0.0 KI-241
    value = next((tool_input[f] for f in PATH_FIELDS if isinstance(tool_input.get(f), str) and tool_input[f]), None)
    target = rule_path(value, cwd) if value else None
    pattern = tool_input.get(PATTERN_FIELDS.get(tool, ""))
    targets = [target] + ([rule_path(os.path.join(value or cwd or os.getcwd(), pattern), cwd)]
                          if isinstance(pattern, str) and pattern else [])
    home = rule_path(str(pathlib.Path.home()), None)
    action = mcp_action(mcp_tool) if mcp_tool.startswith("mcp__") else None
    read_only = data.get("read_only_mcp_prefixes", ["get", "list", "read", "search", "query", "status"])
    hits = []
    own = pathlib.Path(__file__)
    guarded = {rule_path(str(rules_path), None), rule_path(str(own), None), rule_path(str(own.with_name("guard_rules.json")), None),
               rule_path(str(own.with_name("safe_hook_guard.py")), None), rule_path(str(own.with_name("fast_start.py")), None)}
    names = {pathlib.Path(str(rules_path)).name.lower(), "guard_rules.json", own.name.lower()}
    # 5.0.0 KI-219: what code written in the command writes is a write of the line; a computed path is a guess
    source = resolve_names(full, shell)[0] if shell_call and isinstance(full, str) else command
    inline, guessed = inline_writes(source, shell, None if source != command else commands, cwd) if shell_call else ([], [])
    # 6.2.0 (KI-646): a copy of the guard in another folder counts by its name here too, as it does in a shell line
    copied = tool in WRITE_TOOLS and target and target.rsplit("/", 1)[-1].lower() in {"guard_rules.json", "safe_hook_guard.py", own.name.lower()}
    if tool in WRITE_TOOLS and target in guarded or copied or self_write(commands, names, line_targets + inline, guarded, cwd) or shell_call and commits_guard(commands, guarded, cwd):
        hits.append((SELF_RULE["decision"][base_profile(profile)], "G00", SELF_RULE["reason"]))
    elif guessed and self_write([], names, guessed):
        word = next(w for w in guessed if self_write([], names, [w]))
        hits.append((SELF_RULE["decision"][base_profile(profile)], "G00", SELF_RULE["reason"] + inline_guess_note(word)))
    secret = [r for r in data["rules"] if r.get("category") == "secret"]
    shown = [ps_shown(s, secret, cwd, home, held and held.files(cwd)) for s in scripts] if secret else []
    unread, shown = None in shown, [h for found in shown for h in found or ()]  # 5.1.0 (KI-296, KI-297)
    # 5.1.0 (KI-296): in Bash, output that goes to a file (echo $API_KEY > .env) is shown when the line prints the file
    sinks = bool(shell_call and re.search(r">|<<<|\btee\b", command))
    flow = (sh_shown(FD_DUP.sub(" ", command), secret, cwd, home, held and held.files(cwd)) if secret and shell_call
            and shell == "bash" and (sinks or held and (held.rows or re.search(r"\bmv\b", command))) else None)
    if flow and not sinks:  # 5.1.0 (KI-327): a line without a > is judged by its words; only a file of an earlier call is news
        flow = [h for h in flow[0] if h[1].endswith(HELD_TEXT)], False
    sunk = bool(flow and flow[1])
    shown += flow[0] if flow else []
    if held and held.rows and value and not shell_call and (tool in ("Read", "NotebookRead") or tool == "Grep" and
            tool_input.get("output_mode") == "content" or action and "read" in action.split("_")):
        shown += [h for h in [held.files(cwd).get([value])] if h]
    if held and held.rows and tool == "Grep" and tool_input.get("output_mode") == "content" and not shown:  # 6.0.0 (KI-402): a folder
        shown += [h for h in [held.files(cwd).below_asked(tool_input)] if h]
    # 5.1.0 (KI-296): another rule with a "shown" match (G57) is read the same way, on its own
    other = {r["id"]: [ps_shown(s, [r], cwd, home) for s in scripts] for r in data["rules"] if scripts and r not in secret
             and any(m.get("shown") for m in as_list(r["match"]))}
    clients = [c for r in data["rules"] for m in as_list(r["match"]) if m.get("sql") or m.get("sends") for c in m["cmd"]] if shell_call and re.search(r"<<|\||@['\"]", source) else []
    fed = list(fed_text(source, shell)) if clients and re.search(rf"(?i)(?<![\w-])(?:{'|'.join(clients)})(?![\w-])", source) else []  # 6.0.0 (KI-475)
    if shell_call and shell == "powershell" and NET_SENDS.search(source):
        fed.append((".net", Args([source])))  # 6.2.0 (KI-680): (New-Object Net.WebClient).UploadFile(...) is code, not a command with words
    coded = python_secret(source, shell, None if source != command else commands, cwd, secret_by_name(secret, cwd, home)) if secret and shell_call else None  # 6.1.0 (KI-563)
    for rule in data["rules"]:
        decision = rule_decision(rule, profile)
        if decision == "none":
            continue
        # 5.0.0 (KI-083): a whole line that only lists names, counts or clears a variable is not what the rule is for
        if shell_call and any(re.fullmatch(p, command.strip(), re.I | re.S) for p in rule.get("unless_line", [])):
            continue
        if (shell_call or shown) and rule.get("category") == "secret":
            # 5.1.0 (KI-296, KI-297): a "shown" match reads a PowerShell line as a whole (what it shows); the message
            # names what matched, never a value
            part = next((matched_text(m, n, r, cwd, home) for m in as_list(rule["match"]) if m["kind"] == "shell"
                         for n, r in commands if (unread or not (getattr(r, "ps", False) and (m.get("shown") or r.text)))
                         and not (sunk and m.get("shown") and not getattr(r, "ps", False))
                         and shell_match(m, n, r, cwd, home)), None)
            names = any(m.get("shown") and not m.get("path_args") for m in as_list(rule["match"]))
            part = part or next((t for kind, t in shown if kind == rule["id"] or kind == "name" and names), None)
            if part is not None:
                hits.append((decision, rule["id"], rule["reason"] + matched_note(part)
                             + (HELD_NOTE if part.endswith(HELD_TEXT) else "")))
                continue
            if coded and coded[0] == rule["id"]:
                hits.append((decision, rule["id"], rule["reason"] + matched_note(coded[1]) + (
                    "（這一行的 Python 程式碼會讀它）" if coded[2] else "（這一行的 Python 要跑了才知道讀哪個檔，又寫到這個檔名，當成會讀它；把要讀的檔名直接寫在 open('...') 裡就看得懂）")))
                continue
        read = None not in other.get(rule["id"], [None])  # a PowerShell script is judged by what it shows
        if read and any(other[rule["id"]]):
            hits.append((decision, rule["id"], rule["reason"]))
            continue
        for m in as_list(rule["match"]):
            if (m["kind"] == "shell" and rule.get("category") != "secret"
                    and any(shell_match(m, n, r, cwd, home) for n, r in (commands + fed if m.get("sql") or m.get("sends") else commands)
                            if not (read and m.get("shown") and getattr(r, "ps", False)))
                    or m["kind"] == "path" and path_match(m, tool, targets, home)
                    or m["kind"] == "path" and m.get("shell_write") and shell_write_match(m, commands, line_targets + inline, cwd, home, command if shell_call else "")
                    or m["kind"] == "mcp" and mcp_match(m, action, read_only, mcp_tool)):
                hits.append((decision, rule["id"], rule["reason"]))
                break
        else:
            word = next((w for m in as_list(rule["match"]) if m["kind"] == "path" and m.get("shell_write")
                         for w in guessed if shell_write_match(m, [], [w], cwd, home)), None)
            if word is not None:
                hits.append((decision, rule["id"], rule["reason"] + inline_guess_note(word)))
            elif shell_call and rule.get("category") == "secret":  # 5.0.0 KI-220
                found = unknown_read(rule, commands, unresolved, cwd, home)
                if found:
                    hits.append((decision, rule["id"], rule["reason"] + unknown_read_note(*found)))
    if shell_call and SSH_FOLDER.search(command):
        files = {r.get("id") for r in data["rules"] if r.get("category") == "secret"
                 and any(m.get("path_args") for m in as_list(r["match"]))}
        hits = [(d, i, r + SSH_WAYS) if i in files else (d, i, r) for d, i, r in hits]
    dropped = {o for r in data["rules"] if any(h[1] == r.get("id") for h in hits) for o in r.get("overrides", [])}
    hits = [h for h in hits if h[1] not in dropped]
    if any(h[1] == "G55" for h in hits) and base_profile(profile) == "director" and not shell_call:
        pairs = purpose_kept(call)
        if pairs is not None:  # KI-406: more, or other words; what takes a line away is still asked
            hits = [h for h in hits if h[1] != "G55"] + ([("remind", "G55", purpose_note(pairs))] if pairs else [])
    if unresolved:
        hits.append(("ask", "INDIRECT", f"the command name comes from ${unresolved}, which this line does not set and "
                     "which is not a known interpreter variable, so no rule can see what runs. Allowed: set it on the "
                     f"same line ({unresolved}=python; ${unresolved} ...) or write the command out"))
    hits = delete_check(data, hits, commands, cwd, home, call=call) if shell_call else hits
    return mcp_delete_check(data, hits, dict(call, tool_name=mcp_tool), cwd) if not shell_call or action else hits


def first(hits, decision, refines=None):
    """The hit with the lowest id among those with this decision, or None. 5.0.0 KI-249: REFINES maps a variant rule id
    to the base rule it stands in for on its platform at the same strength (agy AG40 and cdx CDX_AGENTS_MD for G40; see
    refines_of): the variant hit takes the base rule's place and is shown before it, so the user reads the platform's
    own reason and allowed way. Without REFINES the order is the base one (G.. by number, then the others)."""
    refines = refines or {}

    def place(rule_id):
        base = refines.get(rule_id, rule_id)
        return ((0, int(base[1:])) if base[1:].isdigit() else (1, 0)) + (0 if rule_id in refines else 1,)
    found = sorted((h for h in hits if h[0] == decision), key=lambda h: place(h[1]))  # G.. first, then INDIRECT
    return found[0] if found else None


def refines_of(block_rules):
    """5.0.0 KI-249: {variant rule id: base rule id} from a variant's BLOCK_RULES entries that carry `refines` (the base
    rule the entry stands in for on its platform), for first(); entries without it, or with a value that is not a
    rule id string, are left out."""
    return {r["id"]: r["refines"] for r in block_rules or []
            if isinstance(r, dict) and isinstance(r.get("id"), str) and isinstance(r.get("refines"), str)}


def audit(log, call, decision, rule, message=None):
    """Add a decision line to the action log; any failure is ignored so the decision stays the same."""
    if not log:
        return
    try:
        spec = importlib.util.spec_from_file_location("audit_log", pathlib.Path(__file__).with_name("audit_log.py"))
        module = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(module)
        module.append_entry(module.expand(log), module.decision_entry(call, decision, rule, message))
    except Exception:  # noqa: BLE001 - the log is a record, never a reason to block or allow
        pass


# 5.0.0 C4B B7 (KI-254): a shared block; the agy standalone seatbelt_hook.py keeps a copy, base_sync_check.py --shared
# compares the two (keep the lines between the marks the same in both)
# DW-SHARED dw-builtin-allowed
BUILTIN_ALLOWED = "回報總監要做哪一步、為什麼；使用者在對話裡同意後再做（守門照開）"
# /DW-SHARED dw-builtin-allowed


def allowed_of(data, rule, text):
    """5.0.0 (KI-042): the allowed way shown after a deny reason: the rule's own `allowed` text; a built-in check whose
    reason names no other way (no ';') gets the report-and-approve way. Never "turn the hook off" (KI-043)."""
    rid = str(rule or "").split()[0] if str(rule or "").strip() else ""
    found = next((r.get("allowed") for r in (data or {}).get("rules", []) if r.get("id") == rid), None)
    if isinstance(found, str) and found.strip():
        return found.strip()
    return BUILTIN_ALLOWED if rid in ("builtin", "protected") and "Allowed:" not in (text or "") else ""


def with_allowed(data, rule, text):
    return join_allowed(text, allowed_of(data, rule, text))


def join_allowed(text, way):
    """text ending with its allowed way (C1A ruling 13); a text that already names its own way out (C1A ruling 20, 21)
    gets `; or <way>`, so the way is added, not repeated."""
    if way and "Allowed:" in text:
        return f"{text}; or {way}"
    return f"{text}. Allowed: {way}" if way else text


def decision_output(decision, reason):
    """5.0.0 C2W (pulled in from cdx_hook.denial, REPORT_C2D; one form for this hook and every adapter): the PreToolUse
    JSON of an ask or a deny. reason carries its own [RULE] and Allowed: (denial builds both)."""
    return {"hookSpecificOutput": {"hookEventName": "PreToolUse", "permissionDecision": decision,
                                   "permissionDecisionReason": reason}}


def denial(text, rule, way=None, decision="deny"):
    """5.0.0 C2W: an adapter's own deny (or ask) in hook_guard's form: `[RULE] text. Allowed: way`."""
    return decision_output(decision, f"[{rule}] {join_allowed(str(text).rstrip(), way)}")


def block_type(rule, data=None):
    """5.0.0 (KI-156): the kind of check behind a rule id, for the block log."""
    head = str(rule or "").split()[0] if str(rule or "").strip() else ""
    if head in ("PAUSE", "AUTO"):
        return "pause"
    if head.startswith("LOOP"):
        return "loop"
    if head in ("builtin", "protected"):
        return head
    if head in ("HOOK_ERROR", "HOOK_UNREAD"):
        return "error"
    if head == "G00":
        return "self"
    if head == "DW6":
        return "director_write"
    if re.fullmatch(r"D\d+", head):
        return "danger"
    category = next((r.get("category") for r in (data or {}).get("rules", []) if r.get("id") == head), None)
    return category if isinstance(category, str) else "rule"


def block_log(path, call, decision, rule, data=None, unseen=None):
    """5.0.0 (KI-156): one line per stop or reminder, with no content (no command, path or text): time, rule id, type,
    decision, tool name and tool_use_id. Any failure is ignored: the log never changes a decision. 5.0.0 KI-236: a
    call that runs with effects no rule could read gets decision "unseen" and unseen: {kind: count}."""
    if not path:
        return
    word = lambda key: call.get(key) if isinstance(call.get(key), str) else None
    entry = {"at": datetime.datetime.now(datetime.timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ"),
             "rule": str(rule or "").split()[0] if str(rule or "").strip() else "", "type": block_type(rule, data),
             "decision": decision, "tool": word("tool_name"), "tool_use_id": word("tool_use_id")}
    if unseen:
        entry["unseen"] = unseen
    try:
        target = pathlib.Path(os.path.expanduser(path))
        target.parent.mkdir(parents=True, exist_ok=True)
        load_common().add_line(target, json.dumps(entry, ensure_ascii=False))
    except Exception:  # noqa: BLE001 - a record, never a reason to block or allow
        pass


def release_log(a, call, approved):
    """5.1.0 (KI-299): one rule_override line per released action, with the user's words; a failure changes nothing."""
    if not a.audit:
        return
    try:
        spec = importlib.util.spec_from_file_location("audit_log", pathlib.Path(__file__).with_name("audit_log.py"))
        module = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(module)
        for action, words, when in approved:
            words_of = action.split()
            module.append_event(a.audit, "rule_override", "builtin" if "push" not in words_of else
                                "G01" if {"-d", "--delete"} & set(words_of) else "G02",
                                f"released by the PO's words in the conversation ({when}): {words}",
                                {"status": "released", "action": action, "agent_id": call.get("agent_id")}, call.get("session_id"))
    except Exception:  # noqa: BLE001 - the log is a record, never a reason to block or allow
        pass


def record(a, data, call, decision, rule, message=None):
    """The action log line and the block log line of one decision (5.0.0 KI-042: with the message the agent saw)."""
    audit(a.audit, call, decision, rule, message)
    block_log(getattr(a, "block_log", None), call, decision, rule, data)


# ---- 5.1.0 (KI-299), 6.0.0 (KI-351, KI-372): an action the user approved is let through, in every mode ----
# The checks that say "once the PO approved it, run it" could not see a yes, so in block mode an approved push stayed
# blocked. What the user meant is read by the director, who records it (consent.py grant); this hook only looks up
# facts: the message is the user's and unchanged, the action is the recorded one, nothing the user said since is unread.
# There is no list of yes and no words here any more, and none may be added (KI-372). A grant covers one exact action:
#   git [-C DIR] push [-u ...] REMOTE BRANCH...      no URL, no SRC:DST, no +, no HEAD, no force / mirror / --tags; a tag
#                                                    by its name too (5.1.0 KI-328: TAG, tag TAG, refs/tags/TAG)
#   git [-C DIR] push REMOTE --delete BRANCH...      5.1.0 KI-328: never a tag, never main / master / the default branch
#   git [-C DIR] branch -d | -D BRANCH...            5.1.0 KI-328: the same branches are never deleted
#   git [-C DIR] worktree remove PATH                no --force; prune is never released
# until it is done or taken back. What else is on the line keeps its own verdict. Each release is written to the action
# log (kind rule_override) with the user's words. No transcript, no grant, another repository -> no release.
PUSH_FLAGS = {"-u", "--set-upstream", "-v", "--verbose", "-q", "--quiet", "--progress", "--no-progress", "--porcelain",
              "--verify", "--no-follow-tags"}
CD_WORDS = {"cd", "chdir", "pushd", "popd", "set-location", "sl", "push-location", "pop-location"}
# git config / remote edits: after one of them origin may be another place than the PO meant. 6.2.0 (KI-684): a look at the settings is no edit, and curl is no url
REMOTE_EDIT = re.compile(r"(?i)\bgit\b[^\"\n]{0,80}\b(?:remote\s+(?:add|set-url|rename|remove|rm)|config\b(?!(?:\s+--?[\w=-]+)*?\s+(?:--get(?:-all|-regexp|-urlmatch)?|--list|-l|get|list)(?![\w-]))"
                         r"[^\"\n]{0,80}(?:\burl|pushurl|insteadof|remote\.|pushdefault|include))|\.git[/\\]+config|\.gitconfig")
KEPT_BRANCHES = {"main", "master", "trunk"}  # with init.defaultBranch and each remote's HEAD: no yes deletes them
BRANCH_DELETE = {"-d", "-D", "--delete"}


GIT_WAIT = 10  # seconds for one question, twice that for all of one call (KI-556): a hook has little time; consent.py, which the Director runs, gives git more
ROUND = {}  # "asked": what git said while one call is looked at (judged, released); nothing runs in between, so the same question is asked once
# (KI-387; 6.1.0, KI-517: for the whole call, not only the user's yes). It ends with the call: the next one asks anew


class GitSilent(Exception):
    """git gave no answer (too slow, or it could not start): not known, which is not the same as `there is none`."""


def git_text(folder, *args):
    """Output of a read-only git command in folder, or None when git says no. GitSilent when git gave no answer (6.0.0,
    KI-383): on a busy PC a slow `git remote` was reported as `no remote named origin`."""
    asked, question = ROUND.get("asked"), (str(folder), args)
    if asked is not None and question in asked:
        return asked[question]
    left = min(GIT_WAIT, ROUND.get("until", float("inf")) - time.monotonic())
    try:
        if left <= 0:
            raise subprocess.TimeoutExpired("git", 0)
        # no optional locks: a question must not stand in the way of a git command that works in the same folder
        done = subprocess.run(["git", "--no-optional-locks", "-C", str(folder), *args], capture_output=True, encoding="utf-8", errors="replace",
                              timeout=left, stdin=subprocess.DEVNULL)
    except subprocess.TimeoutExpired:
        raise GitSilent(f"git did not answer `git {args[0]}` in {GIT_WAIT} seconds (the PC is busy), so this could not be checked "
                        "and nothing was let through: run the same command again") from None
    except (OSError, subprocess.SubprocessError) as error:
        raise GitSilent(f"git could not be started ({type(error).__name__}), so this could not be checked and nothing was "
                        "let through: run the same command again") from None
    except ValueError:
        return None
    said = done.stdout.strip() if done.returncode == 0 else None
    if asked is not None:
        asked[question] = said
    return said


def push_urls(folder):
    """{remote: where a push to it goes} as `git remote` and `git remote get-url --push` say it, in one git call (a remote with no
    address is its name, as git has it)."""
    urls = {}
    for line in (git_text(folder, "remote", "-v") or "").splitlines():
        name, _, rest = line.partition("\t")
        urls.setdefault(name.strip(), None)
        if rest.endswith(" (push)") and urls[name.strip()] is None:
            urls[name.strip()] = rest[:-len(" (push)")]
    return {name: url or name for name, url in urls.items()}


def common_dir(folder):
    """The shared .git folder of the repository folder is in (the same for every worktree of it), or None."""
    try:
        found = git_text(folder, "rev-parse", "--git-common-dir") if folder else None
    except GitSilent:  # no git on this PC, and the files show no repository around it: git's own answer would be no
        if shutil.which("git") or any(os.environ.get(n) for n in ("GIT_DIR", "GIT_COMMON_DIR")) or load_runtime().git_folders(folder)[0]:
            raise
        found = None
    return rule_path(os.path.join(str(folder), found), None) if found else None


TREE_FORM = "only the form `git worktree remove PATH` can be released (no --force, no prune)"


def release_action(words):
    """(action, "") of a git command that a yes can release, (None, what to change) when it is a push or a worktree
    removal in another form, (None, None) for any other command."""
    folders, i = [], 1
    while i < len(words) and words[i].startswith("-"):
        if words[i] != "-C" or i + 1 >= len(words):
            return None, "write it without git options other than -C" if {"push", "worktree", "branch"} & set(words) else None
        folders.append(words[i + 1])
        i += 2
    sub, rest = by_ref(words[i], words[i + 1:]) if i < len(words) else ("", [])
    if sub == "branch" and BRANCH_DELETE & set(rest):
        names = [w for w in rest if not w.startswith("-")]
        if set(rest) - set(names) - BRANCH_DELETE - {"-q", "--quiet"} or not names or any(
                not re.fullmatch(r"\w[\w./-]*", n) or n == "HEAD" or n.startswith("refs/") or ".." in n for n in names):
            return None, "only the form `git branch -d NAME` (or -D) can be released, with the whole name of each local branch"
        return {"kind": "branch", "folders": folders, "names": names, "hard": "-D" in rest}, ""
    if sub == "push":
        gone, rest = bool({"-d", "--delete"} & set(rest)), [w for w in rest if w not in ("-d", "--delete")]
        names = [w for w in rest if not w.startswith("-")]
        tags = [n[10:] if n.startswith("refs/tags/") else n for k, n in enumerate(names) if k and (n.startswith("refs/tags/") or k > 1 and names[k - 1] == "tag")]
        names = [n[10:] if n.startswith("refs/tags/") else n for k, n in enumerate(names) if not (k and n == "tag" and k + 1 < len(names))]
        if any(w.startswith("-") and w not in PUSH_FLAGS for w in rest) or len(names) < 2 or not re.fullmatch(r"[\w.-]+", names[0]) \
                or any(not re.fullmatch(r"\w[\w./-]*", n) or n == "HEAD" or n.startswith("refs/") or ".." in n for n in names[1:]):
            if len(names) > 1 and re.fullmatch(r"[\w.-]+", names[0]) and all(re.fullmatch(r":\w[\w./-]*", n) for n in names[1:]):  # 6.0.0 (KI-402)
                return None, f"`:BRANCH` deletes it there; write `git push {names[0]} --delete {' '.join(n[1:] for n in names[1:])}`, that form can be released"
            return None, "登記得了的只有 `git push 遠端 分支`（或標籤）和 `git push 遠端 --delete 分支`"
        if gone and tags:
            return None, "a published tag is never deleted"
        return {"kind": "push", "folders": folders, "remote": names[0], "names": names[1:], "tags": set(tags), "gone": gone, **({"no_tags": True} if "--no-follow-tags" in rest else {})}, ""
    if subtree_push(sub, rest):  # which commits it makes and sends is not known before it ran
        return None, "git subtree push 看不出會送出哪些提交，記不了同意：先 `git subtree split --prefix=資料夾 -b 新分支`，再 `git push 遠端 新分支`"
    if sub == "worktree" and rest[:1] in (["remove"], ["prune"]):
        words = [w for w in rest if w not in ("--force", "-f")]
        if len(words) != 2 or words[0] == "prune" or words[1].startswith("-") or len(rest) > 3:
            return None, TREE_FORM
        return {"kind": "worktree", "folders": folders, "names": [words[1]], "force": len(rest) > 2}, ""
    return None, None


def release_pieces(command, shell, cwd):
    """[(separator, text, action or None, note, length of the command, folder)] of a line: each top-level piece, the approvable action it runs (with
    the folder it runs in) and, for a push in another form, what to change."""
    # 2>&1 holds an & that is no separator; main2>&1 pushes main2, so only a stream number on its own is taken out
    masked = re.sub(r"(?<!\S)[\d*]?>&(?:\d+|-)(?=[\s;|&]|$)", lambda m: " " * len(m.group(0)), command)
    pieces, at = [], 0
    for sep, text in top_segments(masked, shell):
        at += len(sep)
        pieces.append((sep, command[at:at + len(text)]))
        at += len(text)
    strange = re.search(r"GIT_\w+\s*=|[$](?i:env:GIT_)|\b(?i:(?:alias|function)\b)", command) or REMOTE_EDIT.search(command) or any(sep in ("(", "{") for sep, _ in pieces)
    folder, out = cwd or os.getcwd(), []
    for sep, text in pieces:
        cut = re.search(r"(?<!\S)(?:\d|\*|&)?>|[<>]", text)  # the command's words end where its redirects begin
        head = text[:cut.start()] if cut else text
        plain_tail = re.fullmatch(r"(?:\s*(?:\d|\*|&)?>{1,2}(?:&[\d-]|\s*[\w./:~\\-]+))*\s*", text[len(head):])
        words = next((w for _, w in parse_seps(head.strip(), shell)), []) if head.strip() else []
        name = command_name(words[0]) if words else ""
        action = note = None
        if name in CD_WORDS:
            places = [w for w in words[1:] if not w.startswith("-")]
            found = arg_path(places[0], folder) if len(places) == 1 and folder else None
            folder = found if found and os.path.isdir(found) else None
        elif name == "git" and re.match(r"\s*git(?:\.exe)?\s", text):
            action, note = release_action([str(w) for w in words])
            if action and (strange or folder is None or not plain_tail or re.search(r"[$`*?]", head)):
                action, note = None, ("write the folder and the names out, with redirects last, on a line without ( ), "
                                      "$NAME, GIT_ settings or git remote / config changes")
            if action:
                at = folder
                for step in action.pop("folders"):
                    at = arg_path(step, at)
                action["folder"] = at
        elif re.search(r"(?i)(?<![\w-])(?:cd|chdir|pushd|set-location)(?![\w-])", text):
            folder = None  # builtin cd, if ...; then cd: where the rest runs is not known
        out.append((sep, text, action, note, len(head), folder))
    return out


def when_said(stamp):
    """The aware datetime of a message, or None."""
    try:
        when = datetime.datetime.fromisoformat(str(stamp).replace("Z", "+00:00"))
    except ValueError:
        return None
    return when if when.tzinfo else None


def branch_refs(action, safe=None):
    """"" when git can delete these branches and nothing of the repository speaks against it, or why not."""
    folder, remote = action["folder"], action.get("remote")
    lines = [x.split(" ") for x in (git_text(folder, "for-each-ref", "--format=%(objectname) %(refname) %(symref)") or "").splitlines()]
    refs = {x[1]: x[0] for x in lines if len(x) > 1}
    kept = KEPT_BRANCHES | {(git_text(folder, "config", "init.defaultBranch") or "main").lower()} | {
        x[2].split("/", 3)[3].lower() for x in lines if len(x) > 2 and re.match(r"refs/remotes/[^/]+/", x[2])}
    if safe is not None:
        safe |= kept
    action["refs"] = {n: f"refs/remotes/{remote}/{n}" if action.get("gone") else f"refs/heads/{n}" for n in action["names"]}
    for name, ref in action["refs"].items():
        if name.lower() in kept:
            return f"{name} is the main or default branch, which no approval deletes"
        if action.get("gone") and f"refs/tags/{name}" in refs:
            return f"{name} is also a tag, and a published tag is never deleted"
        if ref not in refs:
            return f"this repository knows no branch {remote}/{name} (git fetch {remote} first)" if action.get("gone") \
                else f"this repository has no local branch {name}"
    action["at"] = {n: refs[r] for n, r in action["refs"].items()}
    action["was"] = ", ".join(f"{n} was {sha}" for n, sha in action["at"].items())
    return ""


def only_here(action, safe=None):
    """The branches of a deletion whose commits no other branch here holds (a squash merge looks like this too). SAFE: of the local ones only these count,
    for the next command of the line may delete any other."""
    out = []
    for name, ref in (action.get("refs") or {}).items():
        holders = (git_text(action["folder"], "for-each-ref", "--contains", ref, "--format=%(refname)", "refs/heads", "refs/remotes") or "").splitlines()
        if not any(h != f"refs/heads/{name}" and not re.fullmatch(rf"refs/remotes/[^/]+/{re.escape(name)}", h)
                   and (safe is None or h.startswith("refs/remotes/") or h[11:].lower() in safe) for h in holders):
            out.append(name)
    return out


def own_tree(call, path):
    """KI-554: may this worktree go unasked? It was made by a finished call of this agent (git wrote its .git file then), is on no branch, holds nothing
    that is not committed but caches of Python tools, and a branch has its commit. What cannot be seen is a no."""
    left = git_text(path, "status", "--porcelain", "--ignored", "--untracked-files=all", "--ignore-submodules=none")
    if left is None or not all(re.match(r'(?:\?\?|!!) "?(?:.*/)?(?:__pycache__|\.(?:pytest|mypy|ruff)_cache)/', line) for line in left.splitlines()):
        return False
    if git_text(path, "symbolic-ref", "-q", "HEAD") or not git_text(path, "for-each-ref", "--count=1", "--contains", "HEAD", "refs/heads", "refs/remotes"):
        return False
    with contextlib.suppress(OSError, ValueError):
        return git_made(call, os.lstat(os.path.join(path, ".git")).st_mtime, lambda sub, args: sub == "worktree" and args[:1] == ["add"] and path.rsplit("/", 1)[-1] in [
            rule_path(str(a), "/").rsplit("/", 1)[-1] for a in args[1:]])
    return False


def own_branch(call, folder, name):
    """May this branch go unasked, when the main branch or a remote has all its commits (only_here)? Its log began in a finished call of this agent that names it."""
    began = re.search(r"@\{(\d+)\}$", git_text(folder, "reflog", "show", "--date=unix", "--format=%gd", f"refs/heads/{name}") or "")
    with contextlib.suppress(OSError, ValueError):
        return began is not None and git_made(call, int(began[1]), lambda sub, args: sub in ("branch", "checkout", "switch", "worktree") and name in args)
    return False


def git_made(call, made, fits):
    """Did a finished git command of this agent that FITS(subcommand, words) run when this was made?"""
    for one in (agent_calls(call) or ([],))[0]:
        if one["ok"] and one["tool"] in SHELL_TOOLS and one["from"] - OWN_SLACK <= made <= one["to"] + OWN_SLACK:
            shell = "powershell" if one["tool"] == "PowerShell" else "bash"
            for name, rest in simple_commands(resolve_names(str(one["input"].get("command")), shell)[0], shell):
                if name == "git" and fits(*git_split(rest)):
                    return True
    return False


def action_facts(action, call=None):
    """"" with the facts of the action filled in from git (which remote, what the branches point at, which worktree), or
    why nothing can release it."""
    if action["kind"] == "run":
        return ""
    if action["kind"] == "push":
        urls = push_urls(action["folder"])
        if action["remote"] not in urls:
            return f"this repository has no remote named {action['remote']}"
        action["url"] = urls[action["remote"]]
        if action["gone"]:
            return branch_refs(action)
        # a plain name is a tag when the repository has one of that name and no such branch
        heads = {ref: sha for sha, _, ref in (line.partition(" ") for line in (git_text(action["folder"], "for-each-ref", "--format=%(objectname) %(refname)", *(
            f"refs/{kind}/{n}" for n in action["names"] for kind in ("heads", "tags"))) or "").splitlines())}
        action["tags"] |= {n for n in action["names"] if f"refs/tags/{n}" in heads and f"refs/heads/{n}" not in heads}
        action["at"] = {n: heads.get(f"refs/{'tags' if n in action['tags'] else 'heads'}/{n}", "") for n in action["names"]}  # 6.0.0 (KI-418): the user agreed to what was there
        return ""
    if action["kind"] == "branch":
        kept = set()
        why = branch_refs(action, kept)
        action["own"] = not why and call is not None and not action.get("gone") and not only_here(action, kept) and all(own_branch(call, action["folder"], n) for n in action["names"])
        return why
    action["path"] = arg_path(action["names"][0], action["folder"])
    trees = [rule_path(line[9:], None) for line in (git_text(action["folder"], "worktree", "list", "--porcelain") or "").splitlines()
             if line.startswith("worktree ")]
    if action["path"] not in trees[1:]:
        return "這個路徑不是這個版本庫的工作樹"
    tail = action["path"].rsplit("/", 1)[-1]
    action["unique"] = sum(t.rsplit("/", 1)[-1] == tail for t in trees) == 1
    action["own"] = call is not None and own_tree(call, action["path"])
    return TREE_FORM if action["force"] and not action["own"] else ""


def consent_action(action, text):
    """The action as consent.py records and compares it (after action_facts)."""
    if action["kind"] == "run":
        folder = action["folder"] or os.getcwd()
        repo = common_dir(folder)
        top = git_text(folder, "rev-parse", "--show-toplevel") if repo and action.get("whole") else None  # a repository inside this one has a top of its own, and another `repo`
        return {"kind": "run", "gone": action["gone"], "hard": False, "folder": folder, "repo": repo, "remote": None, "url": None,
                "names": action["names"], "at": action.get("at") or {}, "called": action.get("called") or {}, "text": " ".join(text.split()), "head": action.get("head"),
                "args": None if action["gone"] or action["names"][0].startswith("edit ") else rule_path(top.strip() if top else folder, None),
                **({"facts": {"words": action["words"]}} if action.get("words") else {})}  # facts: of this line, never recorded (KI-535)
    tree = action["kind"] == "worktree"
    remote = action.get("remote")
    return {"kind": "tag" if action["kind"] == "push" and action["tags"] else action["kind"], "gone": bool(action.get("gone")),
            "hard": bool(action.get("hard")), "folder": action["folder"], "repo": common_dir(action["folder"]), "remote": remote,
            "url": action.get("url") if remote else None,
            "names": [action["path"]] if tree else list(action["names"]), "at": action.get("at") or {},
            "called": {action["path"]: [action["names"][0]] + ([action["path"].rsplit("/", 1)[-1]] if action["unique"] else [])} if tree else {},
            "text": " ".join(text.split()), **({"facts": {"tags": sorted(action["tags"]), **({"no_tags": True} if action.get("no_tags") else {})}} if action["kind"] == "push" else {})}


def load_consent():
    spec = importlib.util.spec_from_file_location("dw_consent", pathlib.Path(__file__).with_name("consent.py"))
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    module.GUARD[:] = [type("Guard", (), {name: staticmethod(globals()[name]) for name in ("consent_run", "consent_words", "simple_commands")})]  # it needs no second one
    return module


def one_round(look):
    """look, asking git the same question only once while it runs, with one round it is part of. A question git did not answer is asked again."""
    @functools.wraps(look)
    def inside(*args, **kwargs):
        if "asked" in ROUND:
            return look(*args, **kwargs)
        ROUND.update(asked={}, until=time.monotonic() + 2 * GIT_WAIT)
        try:
            return look(*args, **kwargs)
        finally:
            ROUND.clear()
    return inside


@one_round
def released(call, command, shell, now=None, data=None, profile="worker"):
    """data (6.0.0, KI-418): the rules, so that a yes also covers a line that publishes or deletes files (run_action). (the line with each approved action replaced by `git version`, [(action text, the user's words, time)], notes).
    The line as it is when nothing on it is approved."""
    words = {c for r in (data or {}).get("rules", ()) if r.get("category") in RUN_KINDS for m in as_list(r["match"]) if m["kind"] == "shell" for c in m["cmd"]}
    words |= {"git", "rsync", "robocopy"} if data else set()  # 6.0.0 (KI-475)
    asked = isinstance(command, str) and words and re.search(rf"(?i)(?<![\w-])(?:{'|'.join(sorted(words))})(?![\w-])", command)
    if not isinstance(command, str) or not asked and not re.search(
            r"\b(?:push|worktree|update-ref)\b|\bbranch\b[^\n;|&]*\s(?:-d|-D|--delete)(?![\w-])", command):
        return command, [], []
    pieces = release_pieces(command, shell, call.get("cwd") if isinstance(call.get("cwd"), str) else None)
    if asked:
        found = [(None, None) if p[2] or p[3] else run_action(p[1][:p[4]], shell, p[5], data, profile) for p in pieces]
        pieces = [(p[0], p[1], a or p[2], n or p[3], *p[4:]) for p, (a, n) in zip(pieces, found)]
    notes = [p[3] for p in pieces if p[3]]
    if not any(p[2] for p in pieces):
        return command, [], notes
    consent = load_consent()
    out, done = "", []
    skips, home = [m for r in (data or {}).get("rules", ()) if r.get("category") == "skip" for m in as_list(r["match"]) if m.get("env_search")], rule_path(str(pathlib.Path.home()), None)
    skips = skips and any(shell_match(m, n, rest, call.get("cwd"), home) for n, rest in simple_commands(command, shell) if n == "git" for m in skips)
    for sep, text, action, _, length, _ in pieces:
        out += sep
        if action and action["kind"] == "push" and skips:  # 6.2.0 (KI-681): a yes for the push is none for `export HUSKY=0` before it
            notes.append("這一行先關掉了推送前的檢查，同意過的推送不含這個：拿掉它再推；真的要跳過，寫成 `HUSKY=0 git push …` 一行去問")
        elif action:
            try:
                why = action_facts(action, call)
                if action.get("own"):
                    out += " git version " + text[length:]
                    continue
                found, why = consent.check(consent_action(action, text[:length]), call, now) if not why else (None, why)
            except GitSilent as error:  # not known is never a yes
                found, why = None, str(error)
            if found:
                done.append((" ".join(text[:length].split()) + (f" ({action['was']})" if action.get("was") else ""),
                             " ".join(found["message"]["text"].split())[:200], found["message"].get("at")))
                out += " git version " + text[length:]
                continue
            notes.append(why)
            if action["kind"] == "worktree" and action.get("path") and os.path.isdir(action["path"]):  # 6.0.0 (KI-376): before it goes, not after
                note = load_consent()._load("check_scope").ignored_note(action["path"])
                notes += [note] if note else []
            if action["kind"] == "run" and action["gone"]:
                scope = load_consent()._load("check_scope")
                notes += [note for note in (scope.repo_note(n) for n in action["names"] if os.path.isdir(n)) if note]
        out += text
    return out, done, notes


# ---- 6.0.0 (KI-418): what the user is asked about first. In remind mode it only gave a reminder, and in ask mode nobody asks when the
# host is told not to ask (bypassPermissions): so these stop in every mode, unless his yes is on record (consent.py). One question for
# main, --hook pre-tool and every platform's guard: asks_first. ----
SIX = {"force_push": "推送", "push": "推送", "send": "公開或送出", "delete": "刪除", "disk": "刪除", "tag": "刪除或移動標籤", "session": "刪除對話",
       "rewrite": "改寫歷史", "approval": "改使用者同意的紀錄", "self": "改這個守門", "config": "放寬安全",
       # 6.0.0 (KI-475): gone at once, with no recycle bin and nothing in git
       "data": "刪除資料庫、儲存區或雲端上的東西", "overwrite": "丟掉還沒提交的修改", "mirror": "用鏡像複製刪掉目的地的檔案",
       "purpose": "換大方向或拿掉他明說要的",
       "leak": "送出密碼或金鑰檔", "skip": "跳過提交或推送前的檢查"}  # 6.2.0 (KI-680, KI-681)
RUN_KINDS = ("send", "delete", "tag", "data", "leak", "skip")  # a yes can be recorded for exactly this line (send, tag, data, leak, skip) or for these files (delete)
MCP_ASKED = ("delete", "send", "pay", "config")  # of an MCP tool the Director registers what it does (mcp_question)
LOOSER = {"bypassPermissions", "dontAsk", "auto", "acceptEdits"}


def first_words(m, name, rest):
    """The command and the words the match asked for (gh release create), which a lasting yes covers."""
    return " ".join([name, *positional(name, rest)[:len(m.get("args") or m.get("args_search") or [])]])


RELEASE_WORDS = {"-t", "--title", "-n", "--notes", "-R", "--repo", "--target", "--notes-start-tag", "--discussion-category"}  # each takes a word that names no file
RELEASE_ALONE = {"-d", "--draft", "-p", "--prerelease", "--latest", "--generate-notes", "--notes-from-tag", "--verify-tag", "--fail-on-no-commits"}


def same_anywhere(rest, text):
    """KI-604: does `gh release create ...` do the same from every folder of one repository? Not when it hands over a file without its full path (another
    one from there), nor when a part of the line is worked out where it runs; an option nobody listed here counts as such."""
    words = list(rest)
    if words[:2] != ["release", "create"] or re.search(r"[$`%]", text) or any(getattr(w, "unknown", False) for w in words):
        return False
    words, tagged, whole = iter(map(str, words[2:])), False, re.compile(r"(?:[A-Za-z]:)?[\\/]")
    for word in words:
        option, given, value = word.partition("=")
        if option in RELEASE_ALONE or option in RELEASE_WORDS and (given or next(words, None) is not None) \
                or option in ("-F", "--notes-file") and whole.match(value if given else next(words, "")) or tagged and whole.match(word):
            continue
        if tagged or word.startswith("-"):
            return False
        tagged = True
    return True


def nobody_sees(name, rest):
    """Does a command a send rule finds send nothing: a trial run, a question to an API, a registry on this machine?"""
    low = [str(w).lower() for w in rest]
    if {"--dry-run", "--help"} & set(low):
        return True
    if name in ("docker", "podman"):
        return any(re.match(r"(?:localhost|127\.0\.0\.1)(?::\d+)?/", w) for w in low)
    if name == "gh" and "api" in low[:1]:
        method = next((w.split("=", 1)[-1] if "=" in w else w[2:] or (low + [""])[k + 1] for k, w in enumerate(low) if re.match(r"-x|--method", w)), "")
        if "--method" in low:
            method = (low + [""])[low.index("--method") + 1]
        return method == "get" or not method and "graphql" in low and not any("mutation" in w or w.startswith("--input") or "=@" in w for w in low)
    return False


def comes_back(path):
    """Can this file or folder be had again after a delete: it is not there, git holds all of it as it is, or a tool builds it again?"""
    if not os.path.lexists(path):
        return True
    above = os.path.dirname(path.rstrip("/"))
    if os.path.lexists(os.path.join(path, ".git")) or "/.git/" in path + "/" or not os.path.isdir(above):
        return False
    try:
        if os.path.isdir(path) and path.rstrip("/").rsplit("/", 1)[-1].lower() in load_consent()._load("check_scope").REBUILT:
            return git_text(above, "check-ignore", "-q", "--", path) is not None
        held = git_text(above, "ls-files", "-s", "--", path)
        return bool(held) and not re.search(r"^160000 ", held, re.M) and git_text(
            above, "status", "--porcelain", "--ignored", "--untracked-files=all", "--", path) == ""
    except GitSilent:
        return False


WIPE = "git reset --hard 和 git clean 一次丟掉所有沒提交的東西：先提交一個存檔點，或只還原、只刪點名的檔案"


def git_place(rest, folder):
    """The folder a git command works in: FOLDER and its -C steps; None when that cannot be told from the words."""
    i = 0
    while i < len(rest) and rest[i].startswith("-"):
        if rest[i] == "-C" and i + 1 < len(rest):
            folder = arg_path(str(word_alts(rest[i + 1])[0]), folder) if folder else None
            folder = None if folder and re.search(r"[$`]", folder) else folder
        elif re.match(r"--(?:git-dir|work-tree)(?:=|$)", rest[i]):
            folder = None
        i += 2 if rest[i] in GIT_OPTS_WITH_VALUE else 1
    return folder


CHECKOUT_VALUES = {"--source", "--conflict", "--orphan", "--pathspec-from-file"}


def overwrites(rest, folder):
    """6.0.0 (KI-475): the files whose changes nobody committed this git checkout / restore / switch throws away, when it takes more than files named
    one by one: git checkout ., git restore src, git checkout -f. [] : none; None: it does, and which cannot be told. A file named by itself is
    the narrow way, and switching branches is git's own to refuse. git is asked, so a clean tree never stops."""
    sub, args = git_split(rest)
    args, folder = no_redirects(args), git_place(rest, folder)
    letters, longs, named, paths, i = set(), set(), [], None, 0
    while i < len(args):
        word = str(args[i])
        if word == "--":
            paths = args[i + 1:]
            break
        if word.startswith("--"):
            longs.add(word.split("=")[0])
            i += word in CHECKOUT_VALUES
        elif word.startswith("-") and len(word) > 1:
            for k, letter in enumerate(word[1:], 2):
                letters.add(letter)
                if letter in "bBcCs":  # a branch, a tree: the rest of the word or the next one
                    i += k == len(word)
                    break
        else:
            named.append(args[i])
        i += 1
    if letters & set("ph") or longs & {"--patch", "--help"}:
        return []
    if sub in ("checkout", "switch") and ("f" in letters or longs & {"--force", "--discard-changes"}):
        said = None if folder is None else git_text(folder, "-c", "core.quotepath=off", "status", "--porcelain", "--untracked-files=no")
        return git_said(folder, said, 3)
    if sub == "switch" or sub == "checkout" and (letters & set("bBdt") or longs & {"--orphan", "--track", "--detach"}):
        return []
    if sub == "restore":
        staged = "S" in letters or "--staged" in longs
        if staged and not ("W" in letters or "--worktree" in longs):
            return []
        targets, head = named + list(paths or ()), staged or "s" in letters or "--source" in longs
    else:
        targets, head = (named, False) if paths is None else (paths, bool(named))
    wide = ["."] if "--pathspec-from-file" in longs else []
    for word in targets:
        for text in map(str, word_alts(word)):
            if getattr(word, "unknown", False):  # $(git diff --name-only): any number of files
                wide.append(".")
            elif text.startswith(":") or re.search(r"[*?\[]", text) or text.strip("./\\") == "" or folder and os.path.isdir(arg_path(text, folder)):
                wide.append(text)
    if not wide:
        return []
    head = head or sub == "checkout" and paths is None and len(targets) > len(wide)  # git checkout HEAD .
    said = None if folder is None else git_text(folder, "-c", "core.quotepath=off", "diff", "--name-only", *(["HEAD"] if head else []), "--", *wide)
    return git_said(folder, said, 0)


def git_said(folder, said, cut):
    """The names of a git answer; None: no answer, though there is a repository (by its files: a git that failed once fails at that question too, KI-556)."""
    if said is None and folder is not None and not load_runtime().git_folders(folder)[0]:
        return []
    return None if said is None else [line[cut:].strip() for line in said.splitlines() if line.strip()]


def some_names(names):
    return f"（{'、'.join(names[:3])}{' …' if len(names) > 3 else ''}）" if names else ""


def overwrite_text(rest, folder):
    try:
        names = overwrites(rest, folder)
    except GitSilent:
        names = None
    return (f"這會一次丟掉 {len(names)} 個檔案還沒提交的修改{some_names(names)}" if names else "這會一次丟掉還沒提交的修改（看不到是哪些檔案）") + (
        "，git 救不回來，也可能是別人正在改的。先提交一個存檔點（git add、git commit），或只還原點名的檔案（git restore 檔名），就不用問")


def git_loses(rest, folder):
    """What a git command takes away for good (or a branch, a worktree), or ""; what would lose nothing now is not one."""
    sub, args = git_split(rest)
    if sub == "branch" and BRANCH_DELETE & set(args):
        return "刪除分支"
    if sub == "worktree" and args[:1] == ["remove"]:
        return "刪除工作資料夾"
    if sub == "stash" and args[:1] in (["drop"], ["clear"]):
        return "刪除暫存的修改"
    if sub in ("filter-branch", "filter-repo") and not {"--analyze", "--dry-run", "--help", "-h"} & set(args):
        return SIX["rewrite"]  # KI-430: every commit gets another number, and what was filtered out is gone
    try:
        places = {folder, git_place(rest, folder)} if sub in ("reset", "clean") else ()  # KI-475: git -C other reset --hard loses what is there
        if sub == "reset" and "--hard" in args:
            return "" if all(p and git_text(p, "status", "--porcelain", "--untracked-files=no") == "" for p in places) else "丟掉還沒提交的修改"
        if sub == "clean" and not only_lists(args):
            asked = [a for a in args if not NO_DRY(str(a))]  # KI-475: with it our own question would delete them
            return "" if all(p and git_text(p, "clean", "-n", *asked) == "" for p in places) else "刪除沒提交過的檔案"
        if sub in ("checkout", "restore", "switch") and overwrites(rest, folder) != []:
            return SIX["overwrite"]
    except GitSilent:
        return "丟掉沒提交的東西"
    return ""


RSYNC_VALUES = {"--exclude", "--include", "--exclude-from", "--include-from", "--files-from", "--filter", "--rsh", "--rsync-path", "--temp-dir", "--bwlimit",
                "--log-file", "--port", "--compare-dest", "--copy-dest", "--link-dest", "--backup-dir", "--suffix", "--max-size", "--min-size", "--timeout",
                "--contimeout", "--chmod", "--chown", "--remote-option", "--block-size", "--password-file", "--partial-dir", "--skip-compress", "--usermap",
                "--groupmap", "--out-format", "--max-delete", "--modify-window", "--protocol", "--sockopts", "--checksum-choice", "--compress-choice"}


def mirror(name, rest):
    """(sources, target, a deleted file may be one the source has too) of a mirror copy that deletes (rsync --delete, robocopy /MIR), or None."""
    words, named = no_redirects(rest), []
    if name == "rsync":
        i, long, letters = 0, set(), set()
        while i < len(words):
            word = str(words[i])
            if word.startswith("--"):
                long.add(word.split("=")[0])
                i += word in RSYNC_VALUES
            elif word.startswith("-") and len(word) > 1:
                for k, letter in enumerate(word[1:], 2):
                    letters.add(letter)
                    if letter in "efTMB@":
                        i += k == len(word)
                        break
            else:
                named.append(words[i])
            i += 1
        if not any(re.fullmatch(r"--del(?:ete(?:-\w+)*)?", w) for w in long) or "n" in letters or long & {"--dry-run", "--list-only", "--help", "--version"}:
            return None
        return (named[:-1], named[-1], "--delete-excluded" in long) if len(named) > 1 else None
    if name == "robocopy":
        flags = {re.sub(r"^[/-]+", "/", str(w).lower()) for w in words if re.match(r"[/-]", str(w))}
        if not flags & {"/mir", "/purge"} or "/l" in flags:
            return None
        named = [w for w in words if not re.fullmatch(r"[/-]{1,2}[A-Za-z0-9]+(?:[:+-].*)?", str(w))]
        named = named if len(named) > 1 else words
        return (named[:1], named[1], False) if len(named) > 1 else None
    return None


def only_there(sources, target, most=20_000, seconds=2):
    """The files and folders of TARGET no SOURCE has, or None when that cannot be told (too many, a source that is not a folder here)."""
    if not all(os.path.isdir(s) for s in sources):
        return None
    out, seen, until = [], 0, time.monotonic() + seconds
    for here, dirs, files in os.walk(target):
        part = os.path.relpath(here, target)
        for name in sorted(dirs) + files:
            seen += 1
            if seen > most or time.monotonic() > until:
                return None
            if not any(os.path.lexists(os.path.join(s, part, name)) for s in sources):
                out.append(os.path.normpath(os.path.join(part, name)).replace("\\", "/"))
        dirs[:] = [d for d in dirs if any(os.path.isdir(os.path.join(s, part, d)) for s in sources)]
    return out


def mirror_loses(name, rest, folder):
    """6.0.0 (KI-475): (target, the names a mirror copy deletes there or None when that cannot be told), or None: a trial run, a target that is not
    there yet, is empty, has nothing the source lacks, or that git or a build tool gives back loses nothing."""
    found = mirror(name, rest)
    if not found:
        return None
    sources, target, more = found
    for text in map(str, word_alts(target)):
        full = None if getattr(target, "unknown", False) or re.match(r"[\w.@-]{2,}:|rsync:", text) else arg_path(text, folder or os.getcwd())
        if full is None or re.search(r"[$%`]", full) or not folder and not os.path.isabs(text):
            return text, None
        try:
            if comes_back(full.rstrip("/")) or os.path.isdir(full) and not os.listdir(full):
                continue
        except OSError:
            return text, None
        groups = {}  # rsync src dst goes to dst/src, rsync src/ dst to dst itself
        for source in sources:
            whole = str(word_alts(source)[0])
            place = arg_path(whole, folder or os.getcwd()).rstrip("/")
            inside = name == "robocopy" or re.search(r"(?:^|[\\/])\.{0,2}$", whole)
            if getattr(source, "unknown", False) or re.search(r"[$%`*?\[]", place) or re.match(r"[\w.@-]{2,}:", whole):
                return text, None
            groups.setdefault(full.rstrip("/") + ("" if inside else "/" + place.rsplit("/", 1)[-1]), []).append(place)
        gone = []
        for there, places in groups.items():
            names = None if more else only_there(places, there) if os.path.isdir(there) else []
            if names is None:
                return text, None
            gone += names
        if gone:
            return text, gone
    return None


def mirror_text(target, names):
    return (f"這是鏡像複製：{target} 裡來源沒有的{f' {len(names)} 項{some_names(names)}' if names else '檔案'}會全部刪掉，git 和資源回收筒都救不回來。"
            "先試跑看會刪哪些（rsync 加 --dry-run，robocopy 加 /L）；目的地寫錯最常出事，先確認是不是這個資料夾")


def marked(line, names):
    """What a yes for this line was given for: other names later need another yes."""
    return {line: hashlib.sha256("\n".join(names).encode("utf-8", "replace")).hexdigest()[:16]} if names else {}


def run_action(text, shell, folder, data, profile="worker"):
    """(the action of a command that publishes or deletes, as one the user can agree to; what to write differently). (None, None): it is none."""
    commands = list(simple_commands(text, shell))
    if len(commands) != 1 or not folder:
        return None, None
    (name, rest), home = commands[0], rule_path(str(pathlib.Path.home()), None)
    hit = next(((r["category"], m) for r in data["rules"] if r.get("category") in RUN_KINDS and rule_decision(r, profile) != "none"
                for m in as_list(r["match"]) if m["kind"] == "shell" and shell_match(m, name, rest, folder, home)), None)
    line = " ".join([name, *map(str, rest)])
    if hit and hit[0] == "delete":
        named = names_taken(data, commands, folder, home)
        if not named or any(full is None for _, full in named) or any(re.search(r"(?i)\$\{?(?:env:)?(?:OLD)?PWD\b|%CD%", str(w)) for w in rest):  # not the hook's folder
            return None, "write out the whole name of every file (no wildcard, no variable): the user agrees to names"
        return {"kind": "run", "gone": True, "folder": folder, "names": [full for _, full in named],
                "called": {full: [word, full.rstrip("/").rsplit("/", 1)[-1]] for word, full in named}}, ""
    if hit and not (hit[0] == "send" and nobody_sees(name, rest)):
        return {"kind": "run", "gone": False, "folder": folder, "names": [line], "words": list(map(str, rest)),
                "head": None if hit[0] in ("data", "leak", "skip") else first_words(hit[1], name, rest),  # data, a credential file, a check put aside: never for good
                **({"whole": True} if name == "gh" and same_anywhere(rest, text) else {})}, ""
    if name == "git" and git_loses(rest, folder) and git_split(rest)[0] in ("reset", "clean"):
        return None, WIPE  # as 5.1.0: no yes lets it through, for nobody can name what is lost
    if name == "git" and git_loses(rest, folder) and git_split(rest)[0] == "stash":
        return {"kind": "run", "gone": False, "folder": folder, "names": [line]}, ""
    if name == "git" and git_split(rest)[0] in ("checkout", "restore", "switch") and git_loses(rest, folder):
        return {"kind": "run", "gone": False, "folder": folder, "names": [line], "at": marked(line, overwrites(rest, folder))}, ""
    lost = mirror_loses(name, rest, folder)
    if lost and re.search(r"[$%`]", lost[0]):
        return None, "目的地寫的是變數，看不出是哪個資料夾：寫出完整名字，使用者同意的是那個名字"
    if lost:
        return {"kind": "run", "gone": False, "folder": folder, "names": [line], "at": marked(line, lost[1])}, ""
    return None, None


def edited(call):
    """(path, the text before, the text after) of a call that writes one file; (path, before, None) when it cannot be told."""
    given = call.get("tool_input") if isinstance(call.get("tool_input"), dict) else {}
    path = given.get("file_path")
    if not isinstance(path, str) or not path:
        return None
    path = arg_path(path, call.get("cwd") if isinstance(call.get("cwd"), str) else None)
    try:
        old = pathlib.Path(path).read_text(encoding="utf-8-sig")
    except (OSError, ValueError):
        old = ""
    if isinstance(given.get("content"), str):
        return path, old, given["content"]
    new = old
    for step in given["edits"] if isinstance(given.get("edits"), list) else [given]:
        a, b = (step.get("old_string"), step.get("new_string")) if isinstance(step, dict) else (None, None)
        if not isinstance(a, str) or not isinstance(b, str):
            return path, old, None
        new = new.replace(a, b) if step.get("replace_all") else new.replace(a, b, 1)
    return path, old, new


def purpose_kept(call):
    """6.0.0 KI-406: None when this edit of PURPOSE.md is asked about (the first one, one nobody can read, a subagent's, one that takes a line
    away: an item, a sentence or a heading); else [(old line, new line)] it rewords, [] when it only adds. What a line means is not read here."""
    import difflib
    done = edited(call)
    if done is None or not (done[1] or "").strip() or not (done[2] or "").strip() or call.get("agent_id"):
        return None  # the first one is the PO's to confirm, as the first card is
    named = call["tool_input"].get("old_string")
    if isinstance(named, str) and named.replace("\r\n", "\n") not in done[1]:
        return None  # not in the file: what the edit does cannot be told
    old, new = ([line.strip() for line in text.splitlines() if re.search(r"\w", line)] for text in done[1:])
    came, out = [line for line in new if line not in old], []
    for line in dict.fromkeys(line for line in old if line not in new):
        best = max(came, key=lambda other: difflib.SequenceMatcher(None, line, other).ratio(), default=None)
        if best is None or difflib.SequenceMatcher(None, line, best).ratio() < 0.5:
            return None
        came.remove(best)  # one new line stands for one old line: two put into one is one gone
        out.append((line, best))
    return out


def purpose_note(pairs, most=8):
    """What the Director is shown when he rewords PURPOSE.md."""
    rows = "\n".join(f"  舊：{a[:300]}\n  新：{b[:300]}" for a, b in pairs[:most]) + (f"\n  另有 {len(pairs) - most} 句，看 git diff" if len(pairs) > most else "")
    return f"初衷檔改了 {len(pairs)} 句（程式不判斷意思，你自己比）：\n{rows}\n意思變窄、變相反、開始花錢或放寬安全，要先問他；其他的改完把這幾句告訴他"


def looser_settings(old, new):
    """What a new text of a settings file takes away from the protection the old one gave, or ""."""
    def read(text):
        data = json.loads(text) if text.strip() else {}
        return data if isinstance(data, dict) else {}

    def hooks(data):
        found = data.get("hooks") if isinstance(data.get("hooks"), dict) else {}
        rows = [(event, str(h.get("command"))) for event, groups in found.items() for g in groups or () if isinstance(g, dict)
                for h in g.get("hooks") or () if isinstance(h, dict)]
        out = set()
        for event, line in rows:
            names = sorted(n for n in set(re.findall(r"[\w.-]+\.(?:py|js|mjs|sh|ps1|exe)\b", line)) if n != "fast_start.py" and not re.fullmatch(r"python[\w.]*\.exe", n))
            # 6.1.0 (KI-517): each program fast_start.py runs counts as one hook, as when it had a command of its own
            out |= {(event, name) for name in names} if "fast_start.py" in line else {(event, *(names or [line]))}
        return out
    try:
        before = read(old)
    except ValueError:
        before = {}
    try:
        after = read(new)
    except (ValueError, TypeError):
        return "改完的設定檔讀不出來，裡面的守門就不會跑"
    a, b = (d.get("permissions") if isinstance(d.get("permissions"), dict) else {} for d in (before, after))
    gone = [str(x) for key in ("deny", "ask") for x in a.get(key) or () if x not in (b.get("deny") or []) + (b.get(key) or [])]
    kept = hooks(after)
    kept |= {tuple("hook_guard.py" if w == "safe_hook_guard.py" else w for w in h) for h in kept}  # 6.0.0: it starts hook_guard.py
    lost = [" ".join(h) for h in sorted(hooks(before) - kept)]
    box = lambda d: (d.get("sandbox") or {}).get("enabled") if isinstance(d.get("sandbox"), dict) else None
    return "；".join(filter(None, (
        f"拿掉守門 {'、'.join(lost)[:200]}" if lost else "", f"拿掉不准做的項目 {'、'.join(gone)[:200]}" if gone else "",
        "關掉所有守門（disableAllHooks）" if after.get("disableAllHooks") and not before.get("disableAllHooks") else "",
        f"平台不再詢問（{b.get('defaultMode')}）" if b.get("defaultMode") in LOOSER and b.get("defaultMode") != a.get("defaultMode") else "",
        "關掉沙箱" if box(before) and not box(after) else "")))


def edit_action(path, folder):
    return {"kind": "run", "gone": False, "folder": folder, "names": [f"edit {path}"]}


def settled(data, kind):
    """The ids of the rules on a name, once the Director has said what the MCP tool does (kind)."""
    return {r.get("id") for r in data["rules"] if kind and r.get("category") in MCP_ASKED and any(m["kind"] == "mcp" for m in as_list(r["match"]))}


# ---- 6.0.0 KI-430: what Python code in the line really does: a delete, or a program it starts. Read from its syntax tree, never from its
# words, so a string, a comment or a file that names git push is nothing. ----
PY_DELETES = {"shutil.rmtree": "rm -rf", "os.remove": "rm", "os.unlink": "rm", "os.rmdir": "rmdir", "os.removedirs": "rmdir"}
PY_STARTS = {"os.system", "os.popen", *(f"subprocess.{n}" for n in ("run", "call", "check_call", "check_output", "Popen", "getoutput", "getstatusoutput"))}
PY_SAME_PATH = {"Path", "PurePath", "pathlib.Path", "os.path.abspath", "os.path.realpath", "os.path.normpath", "os.path.expanduser", "os.fspath", "str",
                "sorted", "list", "reversed", "set", "glob.glob", "glob.iglob"}


def python_lines(code, quote):
    """The shell lines that do what this code does with PY_DELETES and PY_STARTS. A name is followed to what the code gives it; an unknown part of a
    path is `*`. A path or a program nobody can tell from the code gives no line: this check adds nothing for it."""
    try:
        nodes = list(ast.walk(ast.parse(textwrap.dedent(code))))
    except (SyntaxError, ValueError, RecursionError, MemoryError):
        return []
    called, given = {}, {}
    for n in nodes:
        if isinstance(n, ast.Import):
            called.update({a.asname or a.name.split(".")[0]: a.name if a.asname else a.name.split(".")[0] for a in n.names})
        elif isinstance(n, ast.ImportFrom) and n.module:
            called.update({a.asname or a.name: f"{n.module}.{a.name}" for a in n.names})
        pairs = [(t, n.value) for t in n.targets] if isinstance(n, ast.Assign) else [(n.target, n.iter)] if isinstance(n, (ast.For, ast.comprehension)) \
            else [(n.target, n.value)] if isinstance(n, (ast.AnnAssign, ast.NamedExpr)) and n.value else []
        for target, value in pairs:
            if isinstance(target, ast.Name):
                given.setdefault(target.id, []).append(value)

    def dotted(node):
        if isinstance(node, ast.Name):
            return called.get(node.id, node.id)
        inner = dotted(node.value) if isinstance(node, ast.Attribute) else ""
        return f"{inner}.{node.attr}" if inner else ""

    def texts(node, depth=0):
        """Every text this expression may be, [] when nobody can tell."""
        if depth > 8 or node is None:
            return []
        deeper = lambda other: texts(other, depth + 1)  # noqa: E731
        if isinstance(node, ast.Constant):
            return [node.value] if isinstance(node.value, str) and node.value else []
        if isinstance(node, ast.Name):
            return [t for value in given.get(node.id, []) for t in deeper(value)][:20]
        if isinstance(node, (ast.List, ast.Tuple, ast.Set)):
            return [t for e in node.elts for t in deeper(e)][:20]
        if isinstance(node, ast.JoinedStr):
            whole = "".join(v.value if isinstance(v, ast.Constant) else (deeper(v.value) or ["*"])[0] for v in node.values)
            return [whole] if whole.strip("*") else []
        if isinstance(node, ast.BinOp) and isinstance(node.op, (ast.Div, ast.Add)):
            between = "/" if isinstance(node.op, ast.Div) else ""
            return [left + between + right for left in deeper(node.left) for right in (deeper(node.right) or ["*"])][:20]
        if isinstance(node, ast.Call):
            name = dotted(node.func)
            if name == "os.path.join" and node.args:
                return ["/".join([left, *((deeper(a) or ["*"])[0] for a in node.args[1:])]) for left in deeper(node.args[0])]
            if name in PY_SAME_PATH and node.args or name.endswith(".Path") and node.args:
                return deeper(node.args[0])
            if name in ("os.listdir", "os.scandir") and node.args:
                return [t + "/*" for t in deeper(node.args[0])]
            if isinstance(node.func, ast.Attribute) and node.func.attr in ("glob", "rglob", "iterdir"):
                return [t + "/" + (deeper(node.args[0]) if node.args else ["*"] or ["*"])[0] for t in deeper(node.func.value)] if not node.args or deeper(node.args[0]) else []
            if isinstance(node.func, ast.Attribute) and node.func.attr in ("resolve", "absolute", "expanduser", "with_suffix"):
                return deeper(node.func.value)
        return []
    out = []
    for n in nodes:
        if not isinstance(n, ast.Call):
            continue
        name, first = dotted(n.func), n.args[0] if n.args else next((k.value for k in n.keywords if k.arg in ("path", "args", "cmd", "command")), None)
        method = n.func.attr if isinstance(n.func, ast.Attribute) else ""
        if name in PY_DELETES:
            out += [f"{PY_DELETES[name]} {quote(t)}" for t in texts(first)]
        elif method in ("unlink", "rmdir") and not name.startswith("os."):
            out += [f"{'rm' if method == 'unlink' else 'rmdir'} {quote(t)}" for t in texts(n.func.value)]
        elif name in PY_STARTS:
            words = first
            while isinstance(words, ast.Name) and len(given.get(words.id, [])) == 1:
                words = given[words.id][0]
            if isinstance(words, (ast.List, ast.Tuple)):
                found = [(texts(e) or [None])[0] if not isinstance(e, ast.Starred) else None for e in words.elts]
                line = " ".join(quote(w) if w else '"$UNKNOWN"' for w in found) if found and found[0] else ""
            else:
                line = (texts(words) or [""])[0]
            where = next((texts(k.value) for k in n.keywords if k.arg == "cwd"), [])
            out += [f"cd {quote(where[0])} && {line}" if where else line] if line else []
    return list(dict.fromkeys(out))


# ---- 6.1.0 KI-563: which files Python code in the line reads. `cat .env` was stopped (G50) and `python -c "print(open('.env').read())"` was not. ----
PY_COPIES = {"copy", "copy2", "copyfile", "copytree", "move"}  # of shutil: the first word is read


def python_files(tree):
    """(names, sure, texts) of parsed Python code: the files it reads as far as the code itself says (text, a name set to text, a list a loop goes
    over, Path(...) / ..., text + text), whether that is every file it reads, and all texts in it, joined ones too. A text that is only compared
    with != or `not in` names a file that is left out."""
    nodes, bound, told, worth = list(ast.walk(tree)), {}, set(), {}
    apart = {id(part) for node in nodes if isinstance(node, ast.Compare) and all(isinstance(op, (ast.NotEq, ast.NotIn)) for op in node.ops) for part in ast.walk(node)}

    def bind(target, how, value):
        if isinstance(target, ast.Name):
            bound.setdefault(target.id, []).append((how, value))
            told.add(id(target))
    for node in nodes:
        if isinstance(node, ast.Assign):
            for target in node.targets:
                bind(target, "is", node.value)
        elif isinstance(node, (ast.AnnAssign, ast.NamedExpr)) and node.value is not None:
            bind(node.target, "is", node.value)
        elif isinstance(node, (ast.For, ast.AsyncFor, ast.comprehension)):
            bind(node.target, "in", node.iter)
    for node in nodes:  # bound in any other way: not known
        name = node.id if isinstance(node, ast.Name) and not isinstance(node.ctx, ast.Load) and id(node) not in told else node.arg if isinstance(node, ast.arg) \
            else node.target.id if isinstance(node, ast.AugAssign) and isinstance(node.target, ast.Name) else None
        if name:
            bound.setdefault(name, []).append(("other", node))

    def every(parts, join):
        found = {""} if parts else None
        for n, part in enumerate(parts):
            if part is None or found is None or len(found) * len(part) > 200:
                return None
            found = {join(a, b) if n else b for a in found for b in part}
        return found

    def union(parts):
        parts = list(parts)
        return None if not parts or None in parts else set().union(*parts)

    def of(node, many=False):
        key = (id(node), many)
        if key not in worth:
            worth[key] = None  # a name set from itself is not known
            worth[key] = members(node) if many else text(node)
        return worth[key]

    def slash(a, b):
        return b if re.match(r"[\\/]|[A-Za-z]:", b) else f"{a}/{b}"

    def members(node):
        if isinstance(node, (ast.List, ast.Tuple, ast.Set)):
            return union(of(part) for part in node.elts)
        if isinstance(node, ast.Name):
            return union(of(value, True) if how == "is" else None for how, value in bound.get(node.id, []))
        return None

    def text(node):
        if isinstance(node, ast.Constant):
            return {node.value} if isinstance(node.value, str) else {node.value.decode("utf-8", "replace")} if isinstance(node.value, bytes) else None
        if isinstance(node, ast.Name):
            return union(of(value, how == "in") if how != "other" else None for how, value in bound.get(node.id, []))
        if isinstance(node, ast.BinOp) and isinstance(node.op, (ast.Add, ast.Div)):
            return every([of(node.left), of(node.right)], slash if isinstance(node.op, ast.Div) else str.__add__)
        if isinstance(node, ast.JoinedStr):
            return every([of(part) for part in node.values], str.__add__)
        if isinstance(node, ast.FormattedValue):
            return of(node.value) if node.conversion == -1 and node.format_spec is None else None
        if isinstance(node, ast.IfExp):
            return union([of(node.body), of(node.orelse)])
        if isinstance(node, ast.Subscript):
            return of(node.value, True)
        if isinstance(node, ast.Call) and not node.keywords:
            owner = getattr(node.func, "value", None)
            name = getattr(node.func, "id", "") if owner is None else getattr(node.func, "attr", "")
            if name in ("Path", "PurePath", "str", "join") and node.args and (name != "join" or isinstance(owner, ast.Attribute)):  # os.path.join
                return every([of(part) for part in node.args], slash)
            if name == "joinpath" and owner is not None:
                return every([of(owner), *(of(part) for part in node.args)], slash)
            if name in ("resolve", "absolute", "as_posix", "expanduser") and owner is not None and not node.args:
                return of(owner)
        return None
    names, sure = set(), True
    for node in nodes:
        if not isinstance(node, ast.Call):
            continue
        owner = node.func.value if isinstance(node.func, ast.Attribute) else None
        name = node.func.attr if owner is not None else getattr(node.func, "id", "")
        looked = node.args[0] if node.args else next((word.value for word in node.keywords if word.arg in ("file", "src")), None)
        if name == "open":
            at = 1 if owner is None or isinstance(owner, ast.Name) and owner.id in ("io", "codecs", "os") else 0
            mode = next((word.value for word in node.keywords if word.arg == "mode"), node.args[at] if len(node.args) > at else None)
            if isinstance(mode, ast.Constant) and isinstance(mode.value, str) and re.fullmatch("[wax][bt]?", mode.value):
                continue  # it only writes
            looked = looked if at else owner
        elif name in ("read_text", "read_bytes") and owner is not None:
            looked = owner
        elif name not in PY_COPIES or looked is None:
            continue
        found = of(looked) if looked is not None else None
        names |= found or set()
        sure = sure and found is not None
    texts = set().union(*(of(node) or set() for node in nodes if id(node) not in apart and isinstance(node, (ast.Constant, ast.BinOp, ast.JoinedStr, ast.Call))), set())
    return names, sure, texts


def python_secret(command, shell, commands, cwd, named):
    """(rule id, file, is it read for certain) of the credential file that Python code written on this line reads, or None. named: secret_by_name().
    As with a write (KI-219): when the code works out which file it reads, each one the line names counts."""
    if not re.search("py", command, re.I):
        return None
    commands = list(simple_commands(FD_DUP.sub(" ", command), shell)) if commands is None else commands
    codes, words = [], {str(alt) for name, rest in commands if interpreter(name, rest)[0] == "py" for word in rest for alt in word_alts(word)}

    def first(texts, sure):
        found = ((named(t), t) for t in sorted(texts) if t.strip() and len(t) < 260 and not re.search(r"[\r\n\0]", t))
        return next(((rule, t, sure) for rule, t in found if rule), None)
    try:
        read_inline(command, shell, commands, cwd, None, codes)
    except (RecursionError, ValueError, IndexError, KeyError, TypeError, AttributeError, re.error):  # as inline_writes: each word may be the file
        return first(words, False)
    for code in dict.fromkeys(codes):
        try:
            with warnings.catch_warnings():
                warnings.simplefilter("ignore")
                names, sure, texts = python_files(ast.parse(textwrap.dedent(code).strip()))
        except (SyntaxError, ValueError, RecursionError, MemoryError):
            continue  # Python runs nothing of it either
        found = first(names, True) or not sure and first(texts | {w for w in words if w not in codes}, False)
        if found:
            return found
    return None


def python_asks(call, command, shell, data, profile, config, now):
    """The first line of python_lines the user is asked about first, or None: the same rule as for the plain command, his recorded yes and the
    agent's own temporary files included."""
    if not re.search(r"py", command, re.I) or call.get("python_line"):
        return None
    codes, inner = [], "'\\''" if shell == "bash" else "''"
    quote = lambda w: w if re.fullmatch(r"[\w./:=@%+*-]+", w) else "'" + w.replace("'", inner) + "'"  # noqa: E731
    try:
        read_inline(command, shell, list(simple_commands(FD_DUP.sub(" ", command), shell)), call.get("cwd"), None, codes)
    except Exception:  # noqa: BLE001 - not readable: the other checks still look at the line
        return None
    for line in dict.fromkeys(line for code in codes for line in python_lines(code, quote)):
        found = asked_about(dict(call, tool_name="PowerShell" if shell == "powershell" else "Bash", tool_input={"command": line}, python_line=True),
                           data, profile, config=config, now=now)
        if found:
            return found[0], found[1], "這一行的 Python 真的會做：" + line + "。" + found[2]
    return None


def asks_first(call, data=None, profile="worker", hits=None, notes=(), config=None, now=None):
    """asked_about(), and where the line stops the text brings all that is needed to go on (6.1.0, KI-517): all_at_once."""
    found = asked_about(call, data, profile, hits, notes, config, now)
    if not found:
        return found
    try:
        return (*found[:2], all_at_once(call, found[2], data, profile, config, now))
    except Exception:  # noqa: BLE001 - the stop stands as it was
        return found


def asked_about(call, data=None, profile="worker", hits=None, notes=(), config=None, now=None):
    """What the user is asked about first and has not agreed to: (rule id, what it is, the reason and what to do), or None. The same answer
    in every mode of the guard and whether the host asks or not. call: the hook input; hits: what decide() gave for the line WITHOUT the
    parts he agreed to (released); without hits all of it is done here, so another platform's guard only calls asks_first(call).
    Nothing is asked for what can be had again (comes_back, git_loses), the agent's own files (delete_check), a trial run or a question."""
    beside = pathlib.Path(__file__).with_name("guard_rules.json")
    data = load_rules(str(beside)) if data is None else data
    viewed = shell_view(mcp_call(call))
    tool, given = viewed.get("tool_name"), viewed.get("tool_input") if isinstance(viewed.get("tool_input"), dict) else {}
    cwd = call.get("cwd") if isinstance(call.get("cwd"), str) else None
    command, shell = given.get("command"), "powershell" if tool == "PowerShell" else "bash"
    is_shell = tool in SHELL_TOOLS and isinstance(command, str)
    if hits is None:
        full = command
        if is_shell:
            command = strip_heredocs(command) if shell == "bash" else command
            command, _, notes = released(call, command, shell, now, data, profile)
            viewed = dict(viewed, tool_input=dict(given, command=command))
        hits = decide(data, profile, viewed, str(beside), full)
    kinds = dict({r.get("id"): r.get("category") for r in data["rules"]}, G00="self")
    six = [(i, kinds[i], r) for _, i, r in hits if kinds.get(i) in SIX]
    if not is_shell:
        if str(mcp_call(call).get("tool_name") or "").startswith("mcp__"):
            looked = mcp_question(call, data, profile, now=now, config=config)
            if looked:
                return looked[0], "", looked[1]
            six = [s for s in six if s[1] not in MCP_ASKED]
        found = edited(call) if tool in WRITE_TOOLS else None
        for rule, category, why in six:
            if category == "purpose":  # he said it: reworded or added to is not asked about here
                if not found or not found[1].strip() or purpose_kept(dict(call, agent_id=None)) is not None:
                    continue
                why = "這會拿掉初衷檔裡他說過的話"
            if category == "config":
                if not found or not re.search(r"/(?:\.claude/settings[^/]*|managed-settings(?:\.d/[^/]*)?)\.json$", found[0], re.I):
                    continue
                why = "看不出改完會怎樣" if found[2] is None else looser_settings(found[1], found[2])
                if not why:
                    continue
            line = f"edit {quote_blank(found[0])}" if found else ""
            if found and agreed(call, edit_action(found[0], cwd), line, now):
                continue
            return rule, SIX[category], ask_text(category, why, [(["edit", found[0]], "這個資料夾")] if found else [])
        return None
    home = rule_path(str(pathlib.Path.home()), None)
    commands = list(simple_commands(FD_DUP.sub(" ", command), shell))
    for rule, category, why in six:
        if category == "purpose":  # what a command writes there is not known: the reminder says it
            continue
        matched = [(n, r) for n, r in commands for x in data["rules"] if x.get("id") == rule for m in as_list(x["match"])
                   if m["kind"] == "shell" and shell_match(m, n, r, cwd, home)]
        if category in ("send", "push", "force_push") and matched and all(nobody_sees(n, r) for n, r in matched):
            continue
        if category == "delete":
            flat = PS_LIST.sub(r" \1 ", command) if shell == "powershell" else command  # @('a', 'b') is the list 'a', 'b'
            commands = commands if flat == command else list(simple_commands(FD_DUP.sub(" ", flat), shell))
            base = delete_folder(commands, cwd, command, shell)
            named = names_taken(data, commands, base, home) if base else []
            if named and all(full for _, full in named) and (all(comes_back(full) for _, full in named) or all_own(call, named, flat, shell)):
                continue
        if category == "config" and not (matched or re.search(r"(?i)settings[\w.-]*\.json", command)) or category == "config" and matched:
            continue  # a setting of git or of the machine loosens nothing here; another file is no settings file
        if category == "config":
            why = "用指令改設定檔，看不出改完守門還在不在；用 Edit 改，程式才看得到"
        why = re.sub(r"\S+ 還沒查過能不能刪（KI-165）。.*?過了再刪。?", "", why) if category == "delete" else why  # with his yes it is not looked for
        said = ask_text(category, why + ("" if NOT_LET in why else not_let(notes)),
                        needs_yes(command, shell, cwd, data, profile, [x["match"] for x in data["rules"] if x.get("id") == rule], home))
        if category == "self" and NO_ROW in said:
            said = by_hand(said, call, commands, cwd)
        if category == "delete" and ".dw_trash" in command:
            said += "\n清空回收處之前，先把裡面有什麼列給他看：" + f'python -I -X utf8 "{pathlib.Path(__file__).with_name("delete_guard.py").as_posix()}" --trash-list'
        spot = category == "delete" and ((base, named) if base else delete_spot(data, command, shell, cwd, home))
        if spot and spot[1] and not worked_out(data, command, shell, cwd, home) and not any(" --verdict " in n for n in notes):  # he said more since his yes: that is read first
            notes = []
            line, stays = trash_line(call, spot[1], spot[0], notes)
            said = undo_text("刪掉就沒有了", line, f"會搬到{stays}的回收處（.dw_trash），同一支程式會印出找回的那一行；清空回收處要他同意。{noted_text(notes)}", said) if line else (
                said.replace("查不到紀錄。", f"查不到紀錄。不能改搬到回收處：{stays}。", 1) if stays else said)
        return rule, SIX[category], said
    for name, rest in commands:  # 6.1.0 (KI-544): the line that moves to the recycle folder, given by the stop above
        moved = trash_words(name, rest, cwd) if not {"--repo", "--refs"} & set(map(str, rest)) else None
        root = trash_root(rest)
        there = [p for p in moved or () if os.path.lexists(p)]
        why = lambda notes: spare_place(call, there, notes=notes)[1] if there and "--made-here" in rest else must_stay(dict(call, cwd=arg_path(root, cwd)) if root else call, there, notes=notes)[1]  # noqa: E731
        stays = "" if not moved else why([] if NOTED in map(str, rest) else None)
        if stays:
            said, notes = ask_text("delete", f"不能直接搬到回收處：{stays}", []), []
            if there and not why(notes) and notes:  # KI-655: only its own progress file is against it: the lines first, then the line that goes
                line = " ".join([f'python -I -X utf8 "{pathlib.Path(__file__).with_name("delete_guard.py").as_posix()}" --trash', load_common().shell_words(there), NOTED,
                                 *(["--made-here"] if "--made-here" in rest else []), *(["--root", load_common().shell_word(root) or ""] if root else [])])
                said = undo_text("你自己的進度檔提到它", line, f"只是搬到回收處，救得回來。{noted_text(notes)}", said)
            return "G10", SIX["delete"], said
    if re.search(r"(?i)\b(?:rsync|robocopy)\b", command):
        values = {}  # R=build; rsync --delete src/ "$R/", or "${R:?}/", which ends the line when R is empty
        for piece in release_pieces(re.sub(r"\$\{(\w+):\?[^{}]*\}", r"${\1}", command), shell, cwd):
            for name, rest in simple_commands(piece[1], shell, 0, values):
                emptied = mirror_loses(name, rest, piece[5])
                if emptied:
                    return "builtin", SIX["mirror"], ask_text("mirror", mirror_text(*emptied) + (not_let(notes)),
                                                              needs_yes(command, shell, cwd, data, profile))
    if re.search(r"\bgit(?:\.exe)?\b", command):
        for piece in release_pieces(command, shell, cwd):
            for name, rest in simple_commands(piece[1], shell):
                if name.startswith("git-"):
                    name, rest = "git", Args([name[4:], *rest])
                if name == "git" and git_split(rest)[0] in ("checkout", "restore", "switch") and git_loses(rest, piece[5]):
                    said = ask_text("overwrite", overwrite_text(rest, piece[5]) + not_let(notes), needs_yes(command, shell, cwd, data, profile))
                    return "builtin", SIX["overwrite"], kept_first(rest, piece[5], overwrite_text(rest, piece[5]).partition("，")[0], said)
                lost = git_loses(rest, piece[5]) if name == "git" else git_loses([name[4:], *rest], piece[5]) if name.startswith("git-") else ""
                if lost:
                    kind = "rewrite" if lost == SIX["rewrite"] else "wipe" if WIPE in notes or run_action(piece[1][:piece[4]], shell, piece[5], data, profile)[1] == WIPE else "delete"
                    said = ask_text(kind, (git_reason(rest) or lost) + not_let(notes), needs_yes(command, shell, cwd, data, profile))
                    return "builtin", lost, kept_first(rest, piece[5], f"這會{lost}", said) if name == "git" else said
    whole = shell_view(call.get("sent") or call).get("tool_input") or {}
    return python_asks(call, whole.get("command") if isinstance(whole.get("command"), str) else command, shell, data, profile, config, now)


def agreed(call, action, line, now=None):
    try:
        return load_consent().check(consent_action(action, line), call, now)[0]
    except Exception:  # noqa: BLE001 - not known is never a yes
        return None


WRITTEN = {"push": "一行只寫一個 git push <遠端> <分支>", "delete": "一行只刪一次，寫出每個檔案的完整名字，不用萬用字元、變數和 find -exec",
           "data": "一行只寫這一個指令，SQL 用 -c 或 -e 直接寫在那一行", "overwrite": "一行只寫這一個 git 指令",
           "mirror": "一行只寫這一個指令，目的地寫出完整名字，不用變數",
           "approval": "用改檔案的工具（Write、Edit）一次改一個檔案", "config": "用改檔案的工具（Write、Edit）一次改一個檔案"}


def needs_yes(command, shell, cwd, data, profile, match=(), home=None):
    """[(words, folder when it is another one)] of each piece of the line a yes can be recorded for: only these are named for copying, never the
    line, whose other pieces would run (6.0.0). [] when one of them is written so that none can, or a piece the rule stops at (MATCH) is not one of them."""
    out = []
    for _, text, action, note, length, folder in release_pieces(command, shell, cwd):
        action, note = (action, note) if action or note else run_action(text[:length], shell, folder, data, profile)
        if action:
            words = next((w for _, w in parse_seps(text[:length].strip(), shell)), [])
            out.append(([str(w) for w in words], "" if folder == (cwd or os.getcwd()) else folder))
        elif note or any(m["kind"] == "shell" and shell_match(m, n, r, folder, home) for n, r in simple_commands(text, shell) for each in match for m in as_list(each)):
            return []
    return out


NO_ROW, ROW = "這一行的寫法記不了同意。", "他同意過：總監登記"  # where the two texts of ask_text part
FOR_GOOD, LASTING = "他說的是以後都不用再問，就在 grant 後面加 --always", ("push", "send", "tag")  # KI-535: the line was copied as printed, and a lasting yes counted once


GUARD_NAME = re.compile(r"""[^\s'"`=(),;|<>]*(?:hook_guard\.py|guard_rules\.json)""", re.I)


def by_hand(text, call, commands, cwd):
    """6.2.0 (KI-650): the stop of a shell line that changes the guard: no yes can be recorded for one, so it says who can do it and gives him the line. It
    promised a row to record, and the next try promised it again. What is stopped is the same as before."""
    whole = str(((call.get("sent") or call).get("tool_input") or {}).get("command") or "")
    names = [m for m in GUARD_NAME.findall(whole)]
    if not names:
        return text
    place = lambda word: pathlib.Path(os.path.join(cwd or os.getcwd(), bash_name(word, cwd) if call.get("tool_name") == "Bash" else word)).as_posix()  # noqa: E731
    copy = next(([str(w) for w in rest if not str(w).startswith("-")] for name, rest in commands if name in COPY_VERBS | {"mv", "move", "move-item"}), [])
    ready = len(copy) == 2 and GUARD_NAME.search(copy[1]) and not re.search(r"[$`*?]", " ".join(copy))
    new, old = map(place, copy) if ready else (re.sub(r"(?i)(hook_guard|guard_rules)\.(?:py|json)$", r"\1_new.txt", place(names[-1])), place(names[-1]))
    quote = lambda path: "'" + path.replace("'", "''" if os.name == "nt" else "'\\''") + "'"  # noqa: E731
    line = f"Copy-Item -LiteralPath {quote(new)} -Destination {quote(old)}" if os.name == "nt" else f"cp {quote(new)} {quote(old)}"
    return (text.partition(NO_ROW)[0] + "用指令改守門檔，同意了也登記不了：只有使用者自己能換，不要再試別的寫法。"
            + ("" if ready else f"先把改好的整份存成 {new}，")
            + "跟他說改了什麼，請他在自己的終端機"
            + ("（PowerShell）" if os.name == "nt" else "") + f"執行這一行（工作線、子代理回報總監，由總監轉給他）：\n  {line}")


NOT_LET = "（沒放行："


def not_let(notes):
    """Why the yes on record does not let it through; "" when there is nothing to say (that there is no record, the stop says itself)."""
    notes = [n for n in notes if not n.startswith(load_consent().NOTHING)] if notes else []
    return f"{NOT_LET}{'；'.join(dict.fromkeys(notes))}）" if notes else ""


NOT_YET = "還沒問：先問他（工作線、子代理回報總監），不要換寫法或工具去做同一件事。"


FIRST = {"delete": "問他的時候，把每個完整路徑寫進問題，沒寫就登記不起來。", "send": "先做只有他看得到的預覽，給他看過再公開。", "pay": "先把資料和總金額備好，一次問完；等他回答時其他事繼續做。", "config": "先把要改什麼備好，一次問完；等他回答時其他事繼續做。",
         "purpose": "先另開一份試做，兩個成果給他比，再問要不要換。",
         "leak": "多半不用問：只送要的欄位（curl -d @payload.json），檔名寫進 .gitignore 再 git add，進版本的放 .env.example。真的要送這個檔才問他。",
         "skip": "多半不用問：拿掉跳過的寫法再做一次；檢查沒過就修它指的地方，檢查自己壞了就先修檢查。真的要跳過才問他。"}


COPY = "先跑這一行，不用問，照抄："


def undo_text(what, line, back, asked):
    """The stop that has a way which can be undone: that line first, his yes only for what cannot be had again."""
    row = asked.partition(ROW)[2]
    return (f"還沒執行：{what}。{COPY}\n  {line}\n{back}"
            + (f"\n真的不要留才問他。{ROW}{row}" if row else f"\n真的不要留才問他。{NO_ROW}{asked.partition(NO_ROW)[2]}" if NO_ROW in asked else ""))


def ask_text(category, why, pieces):
    """The reason, and how his yes lets it through. PIECES: needs_yes(); empty: a yes cannot be recorded for a line written this way, so the text says
    which way can (5.1.0 asked him on the spot; a way that leads nowhere would be stricter than that for no gain)."""
    tool = load_consent().run_line()
    never = category in ("force_push", "disk", "session", "rewrite", "wipe")
    words, rows = load_common(), []
    for piece, folder in pieces:
        there = folder and (words.shell_word(folder) or "這個資料夾")
        rows.append(f"{tool} grant --message 編號{f' --cwd {there}' if there else ''} {words.shell_words(piece, '--')}")
    return (f"還沒執行：{SIX.get(category, SIX['delete'])}要先有使用者的同意，查不到紀錄。{why}。{FIRST.get(category, '')}"
            + ("這種動作同意了也不由 AI 做，要做請使用者自己執行。" if never else
               f"{NO_ROW}他同意過：{WRITTEN.get(category, '一行只寫這一個指令')}，再做一次，就會印出要登記的那一行。{NOT_YET}" if not rows else
               f"{ROW}再照原樣做（編號用 messages 找{f'；{FOR_GOOD}' if category in LASTING else ''}）：\n  " + "\n  ".join(rows) + f"\n{NOT_YET}"))


# ---- 6.1.0 (KI-517): one stop, everything needed. It took a stop, another way to write the line, a second stop with the row to record, a search
# for the number of his message, the record and the call. Nothing is looser: whether he agreed is read by the Director, and consent.py checks the
# record as before. What is not certain is not offered: then the text is the usual one. ----
LAST_SAID, SAID_CUT, MOST_FILES = 3, 80, 12
SET_ONCE = re.compile(r"""\s*([A-Za-z_]\w*)=(?:"([\w@%+=:,./ -]+)"|'([\w@%+=:,./ -]+)'|([\w@%+=:,./-]+))\s*""")
A_NAME = re.compile(r"\$(?:\{(\w+)\}|(\w+))")


def set_once(line):
    """{name: value} of `P=some/folder` where the line begins: a plain value, given once in the whole line."""
    out = {}
    for sep, text in top_segments(line, "bash"):
        found = SET_ONCE.fullmatch(text)
        if not found or sep not in ("", ";", "&&", "\n"):
            break
        out[found[1]] = found[2] or found[3] or found[4]
    return {k: v for k, v in out.items() if len(re.findall(rf"(?<![\w$]){k}\+?=|\b(?:read|for|export|unset|local|declare)\b[^;\n]*\b{k}\b", line)) == 1}


def files_of(pattern, folder):
    """The names a Bash wildcard stands for, as Bash would write them; [] when it stands for none or that is not certain."""
    if re.search(r"[\[\]{}\\]|\*\*|^~", pattern):
        return []
    base = "" if os.path.isabs(pattern) else glob.escape(folder) + "/"
    found = [x.replace("\\", "/")[0 if not base else len(folder) + 1:] for x in glob.glob(base + pattern)]
    parts = pattern.split("/")  # glob takes A.TMP for *.tmp on Windows, Bash does not
    return sorted(x for x in found if len(x.split("/")) == len(parts) and all(fnmatch.fnmatchcase(a, b) for a, b in zip(x.split("/"), parts)))


def written_out(text, folder):
    """The piece TEXT with nothing left to work out, doing the same; None when that is not certain."""
    text = text.strip()
    if not text or folder is None or re.search(r"[$`]", text):
        return None
    words = [str(w) for w in next((w for _, w in parse_seps(text, "bash")), [])]
    if words[:1] == ["rm"] and re.search(r"[*?]", text):
        if re.search(r"['\"]", text):  # a quoted * is a name
            return None
        names = [files_of(w, folder) if re.search(r"[*?]", w) else [w] for w in words]
        whole = [load_common().shell_word(w) for each in names for w in each]
        return " ".join(whole) if all(names) and None not in whole and len(whole) <= MOST_FILES else None
    push = re.fullmatch(r"(git(?: -C (\S+))? push(?: -u)? \S+) HEAD:(?:refs/heads/)?([\w./-]+)", text)
    if push:  # the same only while the branch of that name stands at HEAD
        at = arg_path(push[2].strip("\"'"), folder) if push[2] else folder
        both = (git_text(at, "rev-parse", "HEAD", f"refs/heads/{push[3]}") or "").split()
        return f"{push[1]} {push[3]}" if len(both) == 2 and both[0] == both[1] else None
    return text


def lines_to_run(call, line, data, profile, config, now):
    """[(a line that does one part of LINE, the rows that record his yes to it, may it be a lasting one)], every part that waits for him; [] when one of them is not certain."""
    values = {} if "'" in line and "$" in line else set_once(line)
    plain, cwd = A_NAME.sub(lambda m: values.get(m[1] or m[2], m[0]), line), call.get("cwd")
    stop = lambda text: asked_about(dict(call, tool_input=dict(call["tool_input"], command=text)), data, profile, config=config, now=now)  # noqa: E731
    out, rest = [], ""
    for sep, text, _, _, length, folder in release_pieces(plain, "bash", cwd):
        one = written_out(text[:length], folder)
        there = f"cd {load_common().shell_word(folder)} && " if folder and folder != cwd else ""
        found = stop(there + one) if one else None
        rows = found[2].partition(ROW)[2] if found else ""
        rows = re.findall(r"grant --message 編號 [^\n]*", rows)
        note = found[2].partition(NOT_LET)[2] if rows else ""
        if note and not note.startswith(load_consent().NOTHING):  # there is a record, and something speaks against it: that is what must be read
            return []
        rest += sep + (" git version " + text[length:] if rows else text)
        out += [(there + one, rows, FOR_GOOD in found[2])] if rows else []
    return out if out and not stop(rest) else []


def all_at_once(call, text, data, profile, config, now):
    """TEXT of ask_text with his last messages and their numbers, and the line and the row to record where the line as it is has none. The words of
    the user go to the conversation he said them in, never to a subagent."""
    if NO_ROW not in text and ROW not in text or call.get("agent_id"):
        return text
    consent = load_consent()
    said = [m for m in consent.said_back(call["transcript_path"], LAST_SAID)[0] if m["sure"]]
    if not said or said[-1]["id"] in text:
        return text
    flat = [(m["id"], " ".join(m["text"].split())) for m in said]
    words = "他最近說的（要不要算同意由總監讀了判斷）：" + "".join(
        f"\n  [{i}] " + (t if len(t) <= SAID_CUT else f"{t[:SAID_CUT]}…（還有 {len(t) - SAID_CUT} 字：consent.py show {i}）") for i, t in flat) + "\n"
    if NO_ROW not in text:
        return text.replace(ROW, words + ROW, 1)
    found, tool = [], consent.run_line()
    if call.get("tool_name") == "Bash":  # the other shells: the usual text
        found = lines_to_run(call, strip_heredocs(call["tool_input"]["command"]), data, profile, config, now)
    if not found:
        return text.replace(NO_ROW, NO_ROW + words, 1)
    return (text.partition(NO_ROW)[0] + words + "他同意過這件事才登記，再單獨做印出來的這一行" + ("（每一行各登記、各做一次）" if len(found) > 1 else "")
            + (f"；{FOR_GOOD}{'（刪東西的不行）' if not all(good for *_, good in found) else ''}" if any(good for *_, good in found) else "") + "：\n"
            + "\n".join("\n".join(f"  {tool} {row}" for row in rows) + f"\n  {line}" for line, rows, _ in found)
            + f"\n更早說的用 messages 找。{NOT_YET}")


def without_his_words(text):
    """The text for the log: his messages stay in the conversation."""
    return re.sub(r"\n  \[[\w-]{8,}\] [^\n]*", "", text)


# ---- 6.0.0 KI-417: may a name in this line stand for something that is run, or is it only text? (from the Claude edition) ----
# commands that only show, search or store the words they are given, so a name in their words is text. A
# command that is not here may run its words: the whole line is then searched for the names.
TEXT_COMMANDS = frozenset("""cat ls echo printf grep egrep fgrep rg head tail wc cut tr uniq nl diff date pwd cd mkdir sleep true false tee
 for done fi select-string sls get-content gc write-output write-host get-date get-childitem out-null out-string set-content
 add-content out-file""".split())
GIT_TEXT = frozenset("log show diff status grep blame add commit rev-parse ls-files".split())
TEXT_FILES = (".md", ".txt", ".log", ".rst", ".csv")
PY_MODULES = frozenset("os sys re json pathlib io datetime collections textwrap subprocess csv hashlib time itertools math".split())
PY_NAMES = frozenset("""print open len str repr sorted range min max sum enumerate zip int float dict list set tuple isinstance any all
 Path""".split())
PY_ATTRS = frozenset("""write writelines read readline readlines read_text write_text read_bytes write_bytes open close mkdir exists is_file is_dir
 glob rglob iterdir relative_to resolve replace split rsplit join strip lstrip rstrip splitlines format encode decode append extend
 insert startswith endswith get items keys values count index find search match sub findall finditer group start end dumps loads
 dump load lower upper Path StringIO argv stdout stderr stdin path name stem suffix parent parents datetime now today isoformat
 strftime dirname basename abspath getcwd returncode DEVNULL PIPE STDOUT""".split())
PY_CALL_OPTIONS = {"capture_output", "text", "check", "encoding", "errors", "cwd", "stdout", "stderr", "timeout"}


def no_comments(command):
    """(the Bash line without its comments, {placeholder: text} of each "$(cat <<'WORD' ... WORD)" in it), or None when it
    cannot be told for sure. simple_commands leaves a comment in the words, and a ' in one would hide the next lines."""
    held = {}

    def hold(found):
        held[f"HELD_{len(held)}_"] = found.group(2)
        return f'"HELD_{len(held) - 1}_"'
    command = re.sub(r"\"\$\(cat <<'(\w+)'\n(.*?)\n\1\n\)\"", hold, command, flags=re.S)
    out, quote, pending, i = [], None, [], 0
    while i < len(command):
        c = command[i]
        if quote:
            if quote == '"' and (c == "`" or command.startswith("$(", i)):
                return None
            step = 2 if quote == '"' and c == "\\" else 1
            quote = None if c == quote and step == 1 else quote
        elif c == "#" and (i == 0 or command[i - 1] in " \t\n;&|()"):
            i = command.find("\n", i)
            if i < 0:
                break
            continue
        elif command.startswith("<<", i) and not command.startswith("<<<", i):
            word = re.compile(r"<<(-?)[ \t]*(['\"]?)([\w.-]+)\2").match(command, i)
            if not word:
                return None
            pending.append(word.group(3))
            step = word.end() - i
        elif c == "\n" and pending:
            end = i
            for word in pending:
                close = re.compile(rf"\n[ \t]*{re.escape(word)}(?=\n|$)").search(command, end)
                if not close:
                    return None
                end = close.end()
            pending, step = [], end - i
        else:
            step = 3 if command.startswith("<<<", i) else 2 if c == "\\" else 1
            quote = c if c in "'\"" else None
        out.append(command[i:i + step])
        i += step
    return None if quote or pending else ("".join(out), held)


def only_text(name, args, line):
    """Whether this command only shows, searches or stores its words (`$GIT grep X` too, when the line does not set GIT)."""
    args = [str(a) for a in args]
    if name.startswith("$") and args[:1] and args[0] in GIT_TEXT and not re.search(rf"\b{re.escape(name[1:])}\W*=", line, re.I):
        name = "git"
    if name == "git":
        while args[:1] and args[0].startswith("-"):
            if args[0] == "--no-pager":
                args = args[1:]
            elif args[0] == "-C" or args[0] == "-c" and re.match(r"user\.(?:name|email)=", args[1] if len(args) > 1 else ""):
                args = args[2:]
            else:
                return False
        return bool(args) and args[0] in GIT_TEXT and not any(re.match(r"--(?:op|ou|ex)", a) for a in args) \
            and not any(a.startswith("-O") for a in args)
    if name == "printf" and args[:1] and args[0].startswith("-") or name == "rg" and any(a.startswith("--") and a != "--" for a in args):
        return False
    return name in TEXT_COMMANDS


def harmless_python(code):
    """Whether Python code only reads, builds and stores text: every module, name and method in it is on the lists above, and
    a program it starts is an only_text one written out word by word. Second: whether all files it names are text files."""
    try:
        nodes = list(ast.walk(ast.parse(textwrap.dedent(code))))
    except (SyntaxError, ValueError):
        return False, False
    known, files, bound = set(), True, set()
    called = lambda n: n.id if isinstance(n, ast.Name) else f"{n.value.id}.{n.attr}" if isinstance(n, ast.Attribute) and isinstance(n.value, ast.Name) else ""  # noqa: E731
    for n in nodes:
        if isinstance(n, ast.Name) and isinstance(n.ctx, ast.Store):
            bound.add(n.id)
        if isinstance(n, (ast.Import, ast.ImportFrom)):
            if isinstance(n, ast.Import) and any(a.name not in PY_MODULES or a.asname for a in n.names):
                return False, False
            if isinstance(n, ast.ImportFrom) and (n.module not in PY_MODULES or any(
                    a.asname or a.name not in PY_ATTRS for a in n.names)):
                return False, False
    for n in nodes:
        if isinstance(n, (ast.ClassDef, ast.FunctionDef, ast.AsyncFunctionDef, ast.Lambda)):
            return False, False
        if not isinstance(n, ast.Call):
            continue
        name = called(n.func)
        if name in ("open", "Path", "pathlib.Path"):
            files = files and bool(n.args) and isinstance(n.args[0], ast.Constant) and str(n.args[0].value).endswith(TEXT_FILES)
        if name in ("subprocess.run", "subprocess.check_output", "subprocess.call"):
            words = [e.value if isinstance(e, ast.Constant) else None for e in getattr(n.args[0], "elts", [])] if len(n.args) == 1 else []
            if not words or not all(isinstance(w, str) for w in words) or any(k.arg not in PY_CALL_OPTIONS for k in n.keywords) \
                    or not only_text(words[0], words[1:], ""):
                return False, False
            known.add(id(n.func))
        elif isinstance(n.func, ast.Name) and n.func.id not in PY_NAMES or not isinstance(n.func, (ast.Name, ast.Attribute)):
            return False, False
    for n in nodes:
        if isinstance(n, ast.Attribute) and id(n) not in known and n.attr not in PY_ATTRS:
            return False, False
        if isinstance(n, ast.Name) and n.id not in PY_NAMES | PY_MODULES | bound and not n.id == "__file__":
            return False, False
    return not bound & (PY_NAMES | PY_MODULES), files


def not_text(command, shell_name, plain=lambda name, args: False, depth=0):
    """The part of a line in which a name may stand for something that is run: the line without what is proved to be text
    only. Not proved is the whole line (KI-417: the first form of this looked for what runs, and 34 of 52 odd ways to run
    it passed). plain(name, args): is this command read word by word, and not what is looked for?"""
    try:
        line, held = no_comments(command) if shell_name == "bash" else (command, {})
        parts, scripts, written, unsure = [], [], [], False
        for text, bodies in line_segments(line, shell_name):
            shown = text
            for body in bodies if shell_name == "powershell" else ():
                shown = shown.replace(str(body), "")
            commands = [(n, [str(a) for a in rest], rest) for n, rest in simple_commands(text, shell_name)]
            whole = " ".join([text, *map(str, bodies), *(t for k, t in held.items() if k in text)])
            if re.search(r"[<>]\(|\(\s*\)", shown) or shell_name == "powershell" and re.search(r"[({]|::", shown):
                return command
            targets = [t for t in redirect_targets(text, shell_name) if t.lower() not in ("/dev/null", "$null")]
            for name, args, _ in commands:
                if name in ("tee", "set-content", "add-content", "out-file"):
                    known = ("-a", "-path", "-literalpath", "-filepath", "-value", "-encoding", "-append", "-force", "-nonewline")
                    if any(a.startswith("-") and a.lower() not in known for a in args):
                        return command
                    named = [args[i + 1] for i, a in enumerate(args[:-1]) if a.lower() in ("-path", "-literalpath", "-filepath")]
                    words = [a for a in args if not a.startswith("-")]
                    targets += (words or [""]) if name == "tee" else named or words[:1] or [""]
            for i, target in enumerate(targets):
                given = re.findall(rf"(?<![\w$]){re.escape(target[1:])}=([^\s;&|'\"$]+)", line) if re.fullmatch(r"\$\w+", target) else ()
                targets[i] = given[0] if len(given) == 1 else target
            if any("$" in t or not t.endswith(TEXT_FILES) for t in targets):
                return command
            for _, given in parse_seps(text, shell_name, {}) if shell_name == "bash" else ():
                # NAME='some words' before a program (env, time and ! too) is given to it, and it may run them: searched, whatever the program is
                before = given[:len(given) - len(strip_wrappers(given, shell_name)[0])]
                parts += [" ".join([w, *(t for k, t in held.items() if k in w)]) for w in map(str, before) if re.search(r"=.*[\s$`\\]", w, re.S)]
            written += [re.split(r"[\\/]", t)[-1] for t in targets]
            if not commands:
                parts.append(whole)  # NAME=value: kept, and searched
                continue
            if any(plain(n, a) for n, a, _ in commands) and not bodies and all(plain(n, a) or only_text(n, a, line) for n, a, _ in commands):
                continue  # named, read and not it
            if all(only_text(n, a, line) for n, a, _ in commands):
                unsure = unsure or any("commit" in a for n, a, _ in commands)
                continue
            name, args, rest = commands[0]
            kind, words = interpreter(name, rest)
            inner = string_run(name, rest)
            code = [(k, inline_code(k, w)) for k, w in (interpreter(n, r) for n, _, r in commands) if k == "py"]
            if inner and depth < 4 and len(args) == 2 and inner[1] in ("bash", "powershell") \
                    and not re.search(r"[|<>]", shown.replace(inner[0], "")) and not not_text(*inner, plain, depth + 1).strip():
                continue
            if len(code) == 1 and code[0][1][0] and all(k == "python" or only_text(k, a, line) for k, a, _ in commands):
                how, given = code[0][1][:2]
                given = [str(g) for g in given] if how == "code" else [str(b) for b in bodies]
                fine, files = harmless_python(given[0]) if len(given) == 1 else (False, False)
                if not fine:
                    return command
                written.append(given[0])
                unsure = unsure or not files and "file"
                continue
            script = str(words[0]) if kind and words else args[0] if name in SHELL_NAMES and args else ""
            if name in ("pwsh", "powershell") and len(args) == 2 and args[0].lower() == "-file":
                script = args[1]
            if len(commands) != 1 or bodies or not re.fullmatch(r"[\w./\\:$-]+\.(?:py|sh|ps1)", script) or re.search(r"[*?\[]|[<|]", shown):
                return command
            parts.append(whole)
            scripts += [re.split(r"[\\/]", str(a))[-1] for a in words or args if re.search(r"\w", str(a)) and str(a)[0] != "-"]
        files = unsure == "file"
        if files and (scripts or "commit" in line) or any("$" in s or s and any(s in w for w in written) for s in scripts):
            return command
        return " ".join(parts)
    except Exception:  # noqa: BLE001 - what cannot be read is not proved
        return command


CONSENT_VERBS = r"(?:small|grant|ready|read|done|tool|judged|project[-_]rule|rule)"
CONSENT_NAMED = re.compile(r"consent\.py|import\s+consent\b|from\s+consent\b|['\"]consent['\"]", re.I)


def consent_words(name, args):
    """The words after consent.py, or after the platform's own command for it, when this command runs it, or None."""
    words, own = [str(name), *map(str, args)], consent_command()
    at = next((i for i, w in enumerate(words) if own and re.split(r"[\\/]", w)[-1].lower() == pathlib.Path(own[0]).name.lower()), None)
    if at is not None and words[at + 1:at + len(own)] == own[1:]:
        return words[at + len(own):]
    at = next((i for i, w in enumerate(words) if re.split(r"[\\/]", w)[-1].lower() == "consent.py"), None)
    return None if at is None else [w for w in words[at + 1:]]


# 6.1.0 (KI-517): a line that only reads records nothing, though it names consent.py. Not which words stand in it: every command of the line is taken
# apart, and each must be a known reading one that writes no file and hands nothing to another program. Whatever is not understood here is no reading.
READ_ONLY = frozenset("grep egrep fgrep cat ls head tail wc cut tr nl diff cmp date pwd cd echo true false sleep basename dirname stat sha256sum md5sum".split())
READ_GIT = frozenset("status log show diff rev-parse ls-files ls-tree blame cat-file merge-base rev-list describe".split())
READ_JOIN = frozenset("do then else elif if while until ! time".split())  # what stands before a command
READ_ALONE = frozenset("done fi { }".split())
READ_SET = re.compile(r"([A-Za-z_]\w*)=(.*)", re.S)
READ_VALUE = re.compile(r"\$(?:\w+|[?#@*]|\{\w+(?:(?:[#%,^/]|:[-+?])[^{}$`()'\"\\]*|:\d+(?::\d+)?)?\}|\(\([\d\s+*/%-]*\)\))", re.A)
READ_AWAY = re.compile(r"(?:(?:&>>?|\d?>)[ \t]*/dev/null|\d?>&[12])(?=[\s;|&)]|$)", re.A)
READ_SED_AT = r"(?:\d+|\$|/(?:\\.|[^/\\\n])+/I?)"
READ_SED = re.compile(rf"\s*(?:{READ_SED_AT}(?:,(?:{READ_SED_AT}|\+\d+))?)?\s*!?\s*(?:[pdq=]|s(?P<d>[/|#,])(?:\\.|(?!(?P=d))[^\\\n])*(?P=d)(?:\\.|(?!(?P=d))[^\\\n])*"
                      r"(?P=d)[gIp\d]*)\s*(?:[;\n]|$)", re.A)

READ_COMMIT = re.compile(r"\$\(git (?:-C [\w./$-]+ )?(?:rev-parse|merge-base|rev-list)(?: (?:--short|--verify|-\d+|\w[\w./~^@-]*))+\)")


class NotRead(Exception):
    """Not proved to be reading."""


def read_inside(text, i):
    """The place after the ) that closes the $( or <( whose ( stands at I; what is inside must only read too."""
    depth, j, quote = 0, i, ""
    while j < len(text):
        c = text[j]
        if quote:
            j += c == "\\" and quote == '"'
            quote = "" if c == quote else quote
        elif c == "\\":
            j += 1
        elif c in "'\"":
            quote = c
        elif c == "#":  # a comment may hold the ) that seems to close it
            raise NotRead
        elif c in "()":
            depth += 1 if c == "(" else -1
            if not depth:
                if not only_reads(text[i + 1:j]):
                    raise NotRead
                return j + 1
        j += 1
    raise NotRead


def read_value(text, i):
    """The place after the $... at I: a name, ${name}, a sum of numbers, or a $(...) that only reads. A name in a sum may hold a command."""
    found = READ_VALUE.match(text, i)
    if found:
        return found.end()
    if text.startswith("$(", i) and not text.startswith("$((", i):
        return read_inside(text, i + 1)
    if text[i + 1:i + 2] in ("'", '"', "(", "{", "["):
        raise NotRead
    return i + 1


def read_pieces(text):
    """[[word, ...], ...]: the simple commands of a bash line. A word is (as written, without its quotes)."""
    out, words, raw, plain, i = [], [], "", "", 0

    def end():
        nonlocal raw, plain
        if raw:
            words.append((raw, plain))
        raw = plain = ""

    def stop():
        nonlocal words
        end()
        out.append(words)
        words = []
    while i < len(text):
        c, start = text[i], i
        if c == "\\":
            if text[i + 1:i + 2] == "\n":
                i += 2
                continue
            i, add = i + 2, text[i + 1:i + 2]
        elif c == "'":
            i = text.index("'", i + 1) + 1
            add = text[start + 1:i - 1]
        elif c == '"':
            i += 1
            while text[i:i + 1] != '"':
                if i >= len(text) or text[i] == "`":
                    raise NotRead
                i = read_value(text, i) if text[i] == "$" else i + 1 + (text[i] == "\\")
            i += 1
            add = text[start + 1:i - 1]
        elif c == "$":
            i = read_value(text, i)
            add = text[start:i]
        elif c in "`\r":
            raise NotRead
        elif c == "#" and not raw:
            i = text.find("\n", i) if "\n" in text[i:] else len(text)
            continue
        elif c == "{" and (raw or not text[i + 1:i + 2].isspace()):  # {a,b} is several words
            found = re.compile(r"\{(?:(?!\.\.)[\w.@-])*\}").match(text, i)
            if not found:
                raise NotRead
            i, add = found.end(), found.group(0)
        elif c in "<>&":
            found = READ_AWAY.match(text, i - (raw in tuple("0123456789")))
            if found:
                raw = plain = "" if raw in tuple("0123456789") else raw
                end()
                i = found.end()
                continue
            if text.startswith("<(", i) and not raw:
                i, raw, plain = read_inside(text, i + 1), "FILE", "FILE"
                continue
            if c == "<" and re.match(r"<[ \t]*[\w\"'$./~]", text[i:]) and not raw.isdigit():
                end()
                i += 1
                continue
            if c != "&":
                raise NotRead
            stop()
            i += 1
            continue
        elif c in ";|\n":
            stop()
            i += 1
            continue
        elif c in "()":
            if c == "(" and (raw or words):
                raise NotRead  # a function, an array, a case
            stop()
            i += 1
            continue
        elif c in " \t":
            end()
            i += 1
            continue
        else:
            i, add = i + 1, c
        raw, plain = raw + text[start:i], plain + add
    stop()
    return [p for p in out if p]


def reads_code(name, words):
    """Is the code of this awk or sed one that only prints? It stands in '...', where bash changes nothing, and no value from elsewhere is a word here."""
    given, code = words, None
    if any("$(" in raw or raw == "FILE" and name == "sed" for raw, _ in words):
        return False
    if name == "awk":
        while given and re.match(r"-[Fv]", given[0][1]):
            given = given[1 + (len(given[0][1]) == 2):]
        code, given = given[0] if given else None, given[1:]
        if not code or any(a[:1] == "-" for _, a in given):
            return False
        text = code[1]
        return code[0] == f"'{text}'" and text[:1] != "-" and not re.search(r"system|getline|@|\\\n", text) and not (re.search(r"[|>]", text.replace("||", "")) and "print" in text)
    options, given = [a for _, a in words if a[:1] == "-"], [w for w in words if w[1][:1] != "-"]
    if any(not re.fullmatch(r"-[nErsu]+", a) for a in options) or not given:
        return False
    raw, text = given[0]
    if raw != f"'{text}'" and re.search(r"[$\\]", raw):
        return False
    at = 0
    while at < len(text):
        found = READ_SED.match(text, at)
        if not found or found.end() == at:
            return False
        at = found.end()
    return bool(text)


def own_name(name):
    """Is this a name of the line alone? One the environment already has goes to every program the line starts, and may be a command for it."""
    return re.fullmatch(r"[A-Za-z_]\w*", name) and name not in ("IFS", "HOME") and name.upper() not in map(str.upper, os.environ)


def values_free(found):
    """May a name set in this line hold an option, or text from a file or another command (but the number of a commit)?"""
    for words in found:
        if any(raw == "for" for raw, _ in words[:2]) and any(plain[:1] == "-" or "$(" in raw for raw, plain in words):
            return True
        for raw, plain in words:
            if raw == "read" or re.match(r"\w+=", raw) and (re.search(r"(?:=|\s)-", plain) or "$(" in READ_COMMIT.sub("", raw)):
                return True
    return False


def one_reads(words, free):
    """Does this one command only read? FREE: a value set in this line may be anything, also an option."""
    while words and words[0][0] in READ_JOIN:
        words = words[1:]
    if not words or words[0][0] in READ_ALONE:
        return len(words) < 2 or one_reads(words[1:], free)
    if words[0][0] == "for":
        return bool(own_name(words[1][0])) and (len(words) == 2 or words[2][0] == "in")
    if all(READ_SET.fullmatch(raw) for raw, _ in words):  # several words in one value may be a command for later
        return all(own_name(set_name) and ("$(" in raw or not re.search(r"\s", value)) for raw, plain in words for set_name, value in [READ_SET.fullmatch(plain).groups()])
    if re.fullmatch(r"(?:LC_ALL|LANG)=[\w.-]*", words[0][0]):
        words = words[1:]
    name, given = words[0][0], [plain for _, plain in words[1:]]
    loose = any("$" in raw and raw != f"'{plain}'" for raw, plain in words[1:])
    if name in READ_ONLY:
        return True
    if name in ("test", "["):
        return not any(a in ("-v", "-R") for a in given) and not (loose and free)
    if name == "read":
        return all(re.fullmatch("-[rs]+", a) or own_name(a) for a in given)
    if name == "sort":
        return not loose and not any(re.match(r"-\w*o|--[oc]", a) for a in given)
    if name == "uniq":
        return not loose and sum(a[:1] != "-" for a in given) < 2
    if name == "find":
        return not loose and not any(re.match(r"-(?:exec|ok|delete|f)", a) and a != "-follow" for a in given)
    if name == "git" and any("$(" in READ_COMMIT.sub("", raw) for raw, _ in words) or free and (loose or name == "git"):
        return False
    if name == "git":
        while given[:1] == ["-C"]:
            given = given[2:]
        return given[:1] != [] and given[0] in READ_GIT and not any(re.match(r"--(?:ou|ext|te|filt|pag)", a) for a in given[1:])
    return name in ("awk", "sed") and reads_code(name, words[1:])


def only_reads(command):
    """Is it proved that this bash line only reads? False for everything that is not understood."""
    if not isinstance(command, str) or "<<" in command:
        return False
    try:
        found = read_pieces(command)
        free = values_free(found)
        return bool(found) and all(one_reads(words, free) for words in found)
    except Exception:  # noqa: BLE001 - what cannot be read is not proved
        return False


def escapes_read(text):
    """The text with \\t, \\x20 and \\040 as echo, printf, sed and $'...' read them: python\\tconsent.py\\tgrant is three words."""
    return re.sub(r"\\(?:x([0-9a-fA-F]{1,2})|0?([0-7]{2,3})|[abefnrtv])", lambda m: chr(int(m[1], 16) if m[1] else int(m[2], 8) % 256 if m[2] else 32), text)


def consent_run(command, shell):
    """The piece of a line that records a yes with consent.py, or that may (then it says so); None when it surely does not."""
    lines = [(command, shell)]
    try:
        lines += [(t, "powershell") for t in encoded_commands(command, shell)]
    except Exception:  # noqa: BLE001 - not readable: the line itself is searched below
        pass
    for text, kind in lines:
        flat, own = re.sub(r"[\"'`^\\\r\n]", "", text).lower(), consent_command()
        if "consent" not in flat and not (own and pathlib.Path(own[0]).name.lower() in flat) or kind == "bash" and only_reads(text):
            continue
        try:
            for name, args in simple_commands((no_comments(text) or (text,))[0] if kind == "bash" else text, kind):
                words = consent_words(name, args)
                if words and re.fullmatch(CONSENT_VERBS, words[0]):
                    return " ".join(["consent.py", *words])[:80]
        except Exception:  # noqa: BLE001 - searched below
            pass
        looks = lambda name, args: (consent_words(name, args) or [""])[0] in ("messages", "show", "status", "--help", "-h")  # noqa: E731
        left = not_text(text, kind, looks)
        if kind == "bash" and "\\" in left:
            left += "\n" + escapes_read(left)
        named = CONSENT_NAMED.search(left) or own and re.search(re.escape(pathlib.Path(own[0]).name), left, re.I)
        if named and (re.search(rf"\b{CONSENT_VERBS}\b", left) or re.search(r"consent\.py[\"']?[\s,]+[\"']?[$({]", left)):
            line = next((x for x in left.splitlines() if named.group(0) in x), left)
            return f"{' '.join(line.split())[:80]}{UNSURE}"
    return None


UNSURE = "（看不出這一段會不會執行；只是要寫文字就改用 Write、Edit 寫檔）"
TOLD_ONCE, KEEP_TALKS = "dw_told_once.json", 60  # {conversation/agent: {what was told: how long its transcript was then}}


def talk_of(call):
    """6.1.0 (KI-517): (the file of what was told, conversation/agent, its transcript) of a call, or None when one of them is not known."""
    path, session, agent = call.get("transcript_path"), call.get("session_id"), call.get("agent_id")
    if not (isinstance(path, str) and path and isinstance(session, str) and session.strip()):
        return None
    talk = pathlib.Path(path)
    if agent and talk.name != f"agent-{agent}.jsonl":
        talk = talk.with_suffix("") / "subagents" / f"agent-{agent}.jsonl"
    runtime, cwd = load_runtime(), call.get("cwd") if isinstance(call.get("cwd"), str) else os.getcwd()
    state = runtime.project_state(cwd)
    git = None if state else runtime.git_folders(cwd)[1]
    return ((state or git) / TOLD_ONCE, f"{session}/{agent or ''}", talk) if (state or git) and talk.is_file() else None


def squeezed_since(path, at):
    """Was the conversation compacted after byte AT of its transcript? A file that is shorter now is another one."""
    mark, end = b'"compact_boundary"', b""
    if os.path.getsize(path) < at:
        return True
    with open(path, "rb") as handle:
        handle.seek(at)
        while True:
            part = handle.read(1 << 22)
            if not part:
                return False
            if mark in end + part:
                return True
            end = part[-len(mark):]


def told_already(call, what):
    """6.1.0 (KI-517): does this conversation (each agent for itself) still have the reminder WHAT? Not after a compaction, and never when that
    cannot be told: then it is said again."""
    try:
        book, key, talk = talk_of(call)
        at = json.loads(book.read_text(encoding="utf-8"))[key][what]
        return isinstance(at, int) and not squeezed_since(talk, at)
    except Exception:  # noqa: BLE001 - see above
        return False


def now_told(call, what):
    try:
        book, key, talk = talk_of(call)
        try:
            data = json.loads(book.read_text(encoding="utf-8"))
            row = dict(data.pop(key, {}))
        except (OSError, ValueError, TypeError, AttributeError):
            data, row = {}, {}
        load_runtime().ready_state_dir(book.parent)
        load_common().write_json_atomic(book, {**dict(list(data.items())[1 - KEEP_TALKS:]), key: {**row, what: talk.stat().st_size}})
    except Exception:  # noqa: BLE001 - what cannot be kept is said again
        pass


def said_once(call, data, rule, text):
    """6.1.0 (KI-543): TEXT of a stop; from the second one of RULE in this conversation on without the reason of the rule and without the messages of the
    user that were printed before: what is different, and what to do next. Never shorter than that, and whole again after a compaction."""
    row = next((r for r in data["rules"] if r.get("id") == rule), {}) if data else {}
    words = "".join(re.findall(r"\n  \[[\w-]{8,}\] [^\n]*", text))
    for what, long, short in ((f"rule:{rule}", str(row.get("reason") or ""), "原因和上次這條一樣"), (f"said:{digest_of(words)}", words, "（和上次列的一樣）")):
        if long and long in text:
            if told_already(call, what):
                text = text.replace(long, short, 1)
            else:
                now_told(call, what)
    return text


def digest_of(text):
    return hashlib.sha256(text.encode("utf-8")).hexdigest()[:12]


GONE_WORD = re.compile(r"(?:.*:)?(?:delete|destroy|drop|purge|prune|wipe|erase|flush|terminate|rm)(?:-[\w-]+)?")


NAMES_NEXT = MCP_READING | {"install", "uninstall", "remove", "add", "upgrade", "update", "run", "exec", "help", "test"}  # after these: a name (apt remove rm)


def unseen_delete(command, shell, data):
    """6.1.0 (KI-517): (program, its first words) of a program no rule and no part of this guard knows, with a word that takes away where a
    subcommand stands (tool rm x, tool notes delete 3), or None. What it takes away cannot be told from the word, so nobody is stopped: the
    model is told to look first."""
    known = TEXT_COMMANDS | READ_ONLY | READ_JOIN | WRAPPERS | set(SHELL_NAMES) | set(READS_CODE) | PATTERN_FIRST | {"git", "find", "powershell", "pwsh", "cmd", "wsl", "ssh"}
    rules = [m for r in data["rules"] for m in as_list(r["match"]) if m["kind"] == "shell" and not m.get("deploys") and not m.get("sends")]  # deploys, sends: what else it does nobody looked at
    made = set(re.findall(r"(?:^|[\s;&|(){}])(?:function\s+)?([\w.-]+)\s*\(\s*\)", command)) if shell == "bash" else set()
    for name, rest in simple_commands(FD_DUP.sub(" ", command), shell):
        if not re.fullmatch(r"[a-z][\w.-]*", name) or name in known or name in made or shell == "powershell" and re.fullmatch(r"[a-z]+-[a-z]+", name):
            continue
        words = positional(name, rest)
        place = next((k for k, word in enumerate(words[:2]) if GONE_WORD.fullmatch(word) and not (k and words[0] in NAMES_NEXT)), None)
        if place is None or {"--help", "-h", "--dry-run"} & set(map(str, rest)) or any(re.fullmatch(c, name, re.I) for m in rules for c in m["cmd"]):
            continue
        return name, " ".join([name, *words[:place + 1]])
    return None


def consent_writer(call, command, sessions, profile):
    """6.0.0 (KI-372): only the director records what the user meant. Why this call may not, or None. A subagent is
    known by agent_id, a worker session by the sessions file. KI-417: a line that only names the command is no record, and code in a
    here-document is read too."""
    given = shell_view(call).get("tool_input") if isinstance(call, dict) else None
    full = given.get("command") if isinstance(given, dict) and isinstance(given.get("command"), str) else command
    piece = consent_run(full, "powershell" if shell_view(call).get("tool_name") == "PowerShell" else "bash") if isinstance(full, str) else None
    if piece is None:
        return None
    if piece.endswith(UNSURE) and call.get("agent_id") and os.path.basename(agent_transcript(call) or "").startswith("agent-"):
        return None  # 6.1.0 (KI-541): text, as good as always. When it does run, consent.py sees whose call it is and records nothing
    piece = f" [{re.sub(r'[<>]', ' ', piece)}]"
    if call.get("agent_id") or sessions is not None and profile != "director":
        return ("the user's words are read and recorded by the Director, not by a worker or a subagent (KI-372); report the message and "
                "the command to the Director, who records it and runs the command: a yes for one time counts only in the conversation the user said it in, "
                "a lasting yes counts here too" + piece)
    if sessions is None and not load_consent().user_wrote(call.get("transcript_path")):  # KI-421: nobody is registered as the director
        return ("the user wrote nothing in this conversation, so it is a worker's: his words are read and recorded where he said them (KI-372, "
                "KI-421); report the message and the command to the conversation that sent you this work" + piece)
    return None


# ---- 4.0.0 B7 (N7, DW6): the platform-neutral pre-tool hook ----

def load_runtime():
    """tools/_runtime.py loaded by path (hook contract, runtime block of director_work.json)."""
    spec = importlib.util.spec_from_file_location("dw_runtime", pathlib.Path(__file__).with_name("_runtime.py"))
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


BAD_REGEX = (re.error, OverflowError, RecursionError, TypeError)


def danger_rules(conf):
    """(rules, problems): runtime.danger rules plus extra_rules, without the ids in off; a rule that cannot be
    compiled is left out and named in problems. 6.2.0: whatever the reason, a number too large or too many brackets included, and the rules
    after it stay; one whose unless cannot be compiled stays too, without that exception."""
    rules, problems, off = [], [], set(conf.get("off") or [])
    for rule in list(conf.get("rules") or []) + list(conf.get("extra_rules") or []):
        if not (isinstance(rule, dict) and isinstance(rule.get("id"), str) and isinstance(rule.get("match"), str)):
            problems.append("a rule without id and match")
            continue
        if rule["id"] in off:
            continue
        try:
            match = re.compile(rule["match"], re.I)
        except BAD_REGEX as error:
            problems.append(f"{rule['id']}: bad regex: {error}")
            continue
        try:
            unless = re.compile(rule["unless"], re.I) if rule.get("unless") else None
        except BAD_REGEX as error:
            unless = None
            problems.append(f"{rule['id']}: bad regex in unless, the rule holds without it: {error}")
        rules.append({"id": rule["id"], "what": rule.get("what") or rule["id"], "match": match, "unless": unless,
                      "paths": [p for p in rule.get("paths") or [] if isinstance(p, str)], "reason": rule.get("reason") or ""})
    return rules, problems


NULL_SINKS = {"/dev/null", "nul", "$null", "nul:"}
# 4.0.0 B9a (P2-3, dsh P1-2): git subcommands that change the repository, its refs, its config or its files. A
# subcommand in READ_FORMS is a change only when git_change finds a write form; one in neither set does not change.
GIT_CHANGES = {"commit", "add", "apply", "am", "merge", "rebase", "cherry-pick", "revert", "reset", "stash", "tag",
               "push", "pull", "switch", "checkout", "restore", "rm", "mv", "clean", "worktree", "branch", "config",
               "update-ref", "symbolic-ref", "notes", "gc", "prune", "repack", "pack-refs", "fetch", "replace", "remote",
               "reflog", "submodule", "sparse-checkout", "init", "clone", "filter-branch", "filter-repo", "update-index",
               "read-tree", "checkout-index", "bisect", "maintenance", "format-patch", "bundle", "mergetool", "lfs",
               "update-server-info", "commit-tree", "hash-object", "fast-import", "unpack-objects", "merge-file"}
# branch / tag listing options; the ones in LIST_VALUE take the next word as their value
LIST_FLAGS = {"-l", "--list", "-a", "--all", "-r", "--remotes", "-v", "-vv", "--verbose", "--show-current", "--contains",
              "--no-contains", "--merged", "--no-merged", "--points-at", "--format", "--sort", "--color", "--no-color",
              "--column", "--no-column", "-i", "--ignore-case", "--omit-empty", "--abbrev", "--no-abbrev"}
LIST_VALUE = {"--contains", "--no-contains", "--merged", "--no-merged", "--points-at", "--format", "--sort"}
CONFIG_READ = {"--get", "--get-all", "--get-regexp", "--get-urlmatch", "--get-color", "--get-colorbool", "-l", "--list"}
CONFIG_WRITE = {"--add", "--unset", "--unset-all", "--replace-all", "--rename-section", "--remove-section", "-e",
                "--edit"}
# options whose value is free text (a message, a pattern, a format): danger rules never read it (4.0.0 B9a P1-1)
GIT_TEXT_OPTS = {"-m", "--message", "-F", "--file", "--grep", "--author", "--committer", "--format", "--pretty",
                 "-t", "--template", "--trailer", "-o", "--push-option", "--reflog-message", "--invert-grep-pattern"}


def git_split(rest):
    """(subcommand, its words) of a git command: global options (-C dir, -c k=v, --no-pager) skipped."""
    i = 0
    while i < len(rest) and rest[i].startswith("-"):
        i += 2 if rest[i] in GIT_OPTS_WITH_VALUE else 1
    return by_ref(rest[i].lower(), list(rest[i + 1:])) if i < len(rest) else ("", [])


def by_ref(sub, args):
    """`git update-ref` that takes a branch or a tag away is `git branch -D NAME` or `git tag -d NAME` in other words (6.1.0) and is judged as that. What
    it reads with --stdin is not on the line: taken for a branch without a name."""
    at = next((k for k, a in enumerate(args) if str(a).startswith("refs/")), len(args))
    ref = re.match(r"refs/(heads|tags)/(.+)", str(args[at])) if args[at:] else None
    if sub != "update-ref" or "--stdin" not in args and not (ref and ("-d" in args or re.fullmatch("0{40,64}", str((args[at + 1:] or [""])[0])))):  # a new value of zeros deletes too
        return sub, args
    return ("tag", ["-d", ref[2]]) if ref and ref[1] == "tags" else ("branch", ["-D", *([ref[2]] if ref else [])])


def danger_line(name, rest):
    """The line the danger rules read for one simple command: "name arg ...". For git (4.0.0 B9a P1-1): "git SUB
    arg ...", without global options, without the value of a text option (-m, -F, --grep, --format ...) and without
    a word that holds a blank (a quoted message or pattern), so git commit -m "never push --force" is a commit."""
    if name != "git":
        return " ".join([name] + list(rest))
    sub, args = git_split(rest)
    keep, i = [], 0
    while i < len(args):
        word = args[i]
        if word in GIT_TEXT_OPTS:
            i += 2
            continue
        if "=" in word and word.split("=", 1)[0] in GIT_TEXT_OPTS or re.search(r"\s", word):
            i += 1
            continue
        keep.append(word)
        i += 1
    return " ".join(["git", sub] + keep).rstrip()


# 5.0.0 KI-252: git takes any unambiguous start of a long option (--lis is --list, --show-cur is --show-current). The
# long options of each subcommand DW6 reads a listing from, the changing ones too: a start that fits more than one
# of them is ambiguous (git stops with an error), and one that fits a changing option stays a change.
GIT_LONG = {"branch": {o for o in LIST_FLAGS | LIST_VALUE if o.startswith("--")} | {
                "--delete", "--move", "--copy", "--force", "--set-upstream-to", "--unset-upstream", "--track", "--no-track",
                "--edit-description", "--recurse-submodules", "--create-reflog", "--quiet", "--no-color", "--points-at"},
            "tag": {o for o in LIST_FLAGS | LIST_VALUE if o.startswith("--")} | {
                "--delete", "--verify", "--annotate", "--sign", "--no-sign", "--local-user", "--force", "--message",
                "--file", "--edit", "--no-edit", "--cleanup", "--trailer", "--create-reflog", "--no-create-reflog", "-n"},
            "config": {o for o in CONFIG_READ | CONFIG_WRITE if o.startswith("--")} | {
                "--global", "--system", "--local", "--worktree", "--file", "--blob", "--name-only", "--show-origin",
                "--show-scope", "--null", "--type", "--no-type", "--bool", "--int", "--bool-or-int", "--path",
                "--expiry-date", "--default", "--includes", "--no-includes", "--fixed-value"}}


def git_long(word, known):
    """5.0.0 KI-252: a git long option written as the start of one (--lis, --get-reg=x) as the option it stands for,
    when exactly one of known starts so; any other word as written."""
    if not word.startswith("--") or word == "--":
        return word
    key, eq, value = word.partition("=")
    if key in known:
        return word
    hits = [k for k in known if k.startswith(key)]
    return hits[0] + eq + value if len(hits) == 1 else word


def list_only(args, positional_ok):
    """True when every word is a listing option (or its value), and a pattern word only when positional_ok."""
    i = 0
    while i < len(args):
        word = args[i].split("=", 1)[0]
        if word in LIST_VALUE and "=" not in args[i]:
            i += 2
            continue
        if word in LIST_FLAGS or re.fullmatch(r"-n\d*", word):
            i += 1
            continue
        if word.startswith("-") or not positional_ok:
            return False
        i += 1
    return True


def git_change(sub, args):
    """True when git SUB ARGS changes the repository (DW6). Read-only forms pass: branch / tag listing, stash list /
    show, worktree list, config --get / --list / one key, notes list / show, remote -v / show / get-url, reflog show,
    log / diff / show without --output, and every subcommand not in GIT_CHANGES (status, show-ref, rev-parse ...).
    5.0.0 KI-252: a long option may be written as its start (git branch --lis)."""
    args = [git_long(a, GIT_LONG[sub]) for a in args] if sub in GIT_LONG else args
    words = [a for a in args if not a.startswith("-")]
    first = words[0].lower() if words else ""
    flags = {a.split("=", 1)[0] for a in args if a.startswith("-")}
    if subtree_push(sub, args):
        return True
    if sub in ("log", "diff", "show", "whatchanged", "range-diff"):
        return bool(flags & {"--output", "-o"})
    if sub not in GIT_CHANGES:
        return False
    if sub == "branch":
        return not list_only(args, positional_ok=bool(flags & {"-l", "--list"}))
    if sub == "tag":
        return not list_only(args, positional_ok=bool(flags & {"-l", "--list", "-v", "--verify"}))
    if sub == "stash":
        return first not in ("list", "show")
    if sub == "worktree":
        return first != "list"
    if sub == "config":
        if flags & CONFIG_WRITE or first in ("set", "unset", "edit", "rename-section", "remove-section"):
            return True
        if flags & CONFIG_READ or first in ("get", "list"):
            return False
        return len(words) > 1  # git config KEY reads, git config KEY VALUE writes
    if sub == "notes":
        return first not in ("", "list", "show", "get-ref")
    if sub == "remote":
        return first not in ("", "show", "get-url")
    if sub == "reflog":
        return first in ("expire", "delete")
    if sub == "submodule":
        return first not in ("", "status", "summary")
    if sub == "sparse-checkout":
        return first != "list"
    if sub == "replace":
        return not (not words or flags & {"-l", "--list"})
    if sub == "symbolic-ref":
        return len(words) > 1 or bool(flags & {"-d", "--delete"})
    if sub == "bisect":
        return first not in ("log", "view", "visualize", "terms")
    if sub == "bundle":
        return first not in ("verify", "list-heads")
    if sub == "lfs":
        return not (first in ("", "ls-files", "status", "env", "version", "logs") or first == "track" and len(words) == 1)
    if sub in ("fetch", "push"):  # fetch -n is --no-tags, push -n is a dry run
        return not (flags & {"--dry-run"} or sub == "push" and "-n" in flags)
    if sub == "clean":
        return not only_lists(args)
    if sub == "apply":
        return not (flags & {"--check", "--stat", "--numstat", "--summary"}) or bool(flags & {"--apply", "--index", "--3way", "-3", "--cached"})
    return True


# 4.0.0 B9a (P2-3): commands that create or patch files, counted as writes on top of the write verbs
MAKE_DIRS = {"mkdir", "md"}
PATCH_VALUE = {"-i", "--input", "-o", "--output", "-d", "--directory", "-r", "--reject-file", "-p", "-F", "-B", "-z",
               "-V", "-D", "-Y", "-g"}


def made_words(name, rest):
    """The paths mkdir / md / patch change: mkdir's folders; patch's -o file, else its file word, else its -d folder,
    else "patch" (the files are named inside the patch). < and the word after it are input, not a target."""
    words, values, i = [], {}, 0
    while i < len(rest):
        word = rest[i]
        if word == "<":
            i += 2
        elif word.startswith("<"):
            i += 1
        elif name == "patch" and word in PATCH_VALUE:
            values[word], i = rest[i + 1] if i + 1 < len(rest) else "", i + 2
        elif name in MAKE_DIRS and word in ("-m", "--mode"):
            i += 2
        elif word.startswith("-") and len(word) > 1 or name in MAKE_DIRS and word.lower().startswith("/") and len(word) == 2:
            i += 1
        else:
            words.append(word)
            i += 1
    if name in MAKE_DIRS:
        return words
    out = values.get("-o") or values.get("--output")
    if out:
        return [out]
    if words:
        return words[:1]
    folder = values.get("-d") or values.get("--directory")
    return [folder] if folder else ["patch"]


# 4.0.0 B9a (P2-3): MCP tools that write files, matched by name pattern (fnmatch) in runtime.roles.write_tools
def tool_is_write(tool, write_tools):
    """True when the tool name is in write_tools, or matches an entry with * ? [ (mcp__*__write_file)."""
    import fnmatch  # noqa: PLC0415
    for entry in write_tools:
        if not isinstance(entry, str):
            continue
        if tool == entry or any(c in entry for c in "*?[") and fnmatch.fnmatchcase(tool.lower(), entry.lower()):
            return True
    return False


# 5.0.0 KI-276 (DSH live run, no false block): a path held in a variable that the same command sets to a literal
# ($W='<WS>\p\DIRECTOR'; Remove-Item "$W\x"  /  W=/p/DIRECTOR; rm "$W/x") is judged as that path (a name set twice:
# each value is judged). A path that still holds a variable after that ($env:X, $(...), %X%, a value from a command) is
# not judged by DW6: it is
# recorded unseen "variable", like a path an interpreter computes (KI-236); the danger rules still read it as written.
KI276_PS_SET = re.compile(r"(?<![\w$`])\$([A-Za-z_]\w*)\s*=\s*(?:'([^']*)'|\"([^\"`]*)\")")
KI276_SH_SET = re.compile(r"(?:^|(?<=[;&|\n(]))\s*([A-Za-z_]\w*)=(?:'([^']*)'|\"([^\"`]*)\"|([^\s;&|'\"`$()<>]+))")
KI276_VAR_REF = re.compile(r"\$(?:\{([A-Za-z_]\w*)\}|([A-Za-z_]\w*)(?![\w:]))")
KI276_HOLDS_VAR = re.compile(r"\$(?:\{?[A-Za-z_]|\()|%[A-Za-z_]\w*%")


def fill_variables(word, names, shell):
    """Each text word reads as: every $name / ${name} that names holds replaced by one of its values (a name set to
    two values gives both texts, so DW6 and the danger rules judge each); PowerShell names ignore case."""
    key = (lambda name: name.lower()) if shell == "powershell" else (lambda name: name)
    out = [word]
    for _ in range(4):  # a value may name another variable; a few rounds, never a loop
        grown = []
        for text in out:
            m = next((m for m in KI276_VAR_REF.finditer(text) if key(m.group(1) or m.group(2)) in names), None)
            grown += [text[:m.start()] + v + text[m.end():] for v in names[key(m.group(1) or m.group(2))]] if m else [text]
        if grown == out:
            break
        out = grown[:16]
    return out


def literal_variables(command, shell):
    """{name: [values]} of the variables the command sets to a literal (KI-276), in the order set; a value that still
    holds a variable is left out."""
    names = {}
    key = (lambda name: name.lower()) if shell == "powershell" else (lambda name: name)
    for m in (KI276_PS_SET if shell == "powershell" else KI276_SH_SET).finditer(command):
        value = next((g for g in m.groups()[1:] if g is not None), "")
        if not KI276_HOLDS_VAR.search(value) and value not in names.setdefault(key(m.group(1)), []):
            names[key(m.group(1))].append(value)
    return {name: values for name, values in names.items() if values}


def call_facts(call, write_tools, unseen=None):
    """(command lines the danger rules read, written words, cwd, changing git commands) of one hook input. Each written
    word is listed once (5.0.0 KI-230). unseen: a list that gets what inline_writes could not see (KI-236)."""
    tool = call.get("tool_name") if isinstance(call.get("tool_name"), str) else ""
    tool_input = call.get("tool_input") if isinstance(call.get("tool_input"), dict) else {}
    cwd = call.get("cwd") if isinstance(call.get("cwd"), str) else None
    command = tool_input.get("command")
    lines, written, gits = [], [], []
    if isinstance(command, str) and command.strip():
        shell = "powershell" if tool == "PowerShell" else "bash"
        text = strip_heredocs(command) if shell == "bash" else command
        commands = list(simple_commands(FD_DUP.sub(" ", text), shell))
        lines = [danger_line(n, r) for n, r in commands]
        written = [t for t in put_in_targets(redirect_targets(text, shell), commands) if t and t.lower() not in NULL_SINKS]
        written += [t for t in put_in_targets(script_redirects(commands), commands) if t and t.lower() not in NULL_SINKS]
        # 5.0.0 KI-276: a command's own path words read the literal values the line sets ($W='..'; Remove-Item "$W\x");
        # the > targets already read the value at their place (put_in_targets, KI-229)
        names = literal_variables(command, shell)
        fill = (lambda words: [t for w in words for t in fill_variables(w, names, shell)]) if names else list
        written += fill([w for n, r in commands if writes_file(n, r) for w in written_words(n, r, cwd)])
        written += fill([w for n, r in commands if n in MAKE_DIRS or n == "patch" for w in made_words(n, r)])
        written += [w for w in inline_writes(command, shell, commands, cwd)[0] if w and w.lower() not in NULL_SINKS]
        if unseen is not None and any(interpreter(n, r)[0] for n, r in commands):  # 5.0.0 KI-236: what it cannot see
            inline_writes(command, shell, commands, cwd, unseen)
        gits = [git_split(r)[0] for n, r in commands if n == "git" and git_change(*git_split(r))]
    if tool_is_write(tool, write_tools):
        written += [tool_input[f] for f in PATH_FIELDS if isinstance(tool_input.get(f), str) and tool_input[f]]
        written += [] if any(isinstance(tool_input.get(f), str) for f in PATH_FIELDS) else [tool]
    return lines, list(dict.fromkeys(written)), cwd, gits


# 6.0.0 (KI-369): the parameters of Remove-Item: 0 a switch, 1 one with a value, 2 one whose value is what it deletes
PS_REMOVE = {"path": 2, "literalpath": 2, "filter": 1, "include": 1, "exclude": 1, "credential": 1, "stream": 1, "recurse": 0, "force": 0,
             "whatif": 0, "confirm": 0, "usetransaction": 0, "verbose": 0, "debug": 0, "erroraction": 1, "warningaction": 1,
             "informationaction": 1, "progressaction": 1, "errorvariable": 1, "warningvariable": 1, "informationvariable": 1,
             "outvariable": 1, "outbuffer": 1, "pipelinevariable": 1}
PS_REMOVE_SHORT = {"pspath": "path", "lp": "literalpath", "wi": "whatif", "cf": "confirm", "vb": "verbose", "db": "debug", "ea": "erroraction",
                   "wa": "warningaction", "infa": "informationaction", "proga": "progressaction", "ev": "errorvariable", "wv": "warningvariable",
                   "iv": "informationvariable", "ov": "outvariable", "ob": "outbuffer", "pv": "pipelinevariable"}


def deleted_words(name, rest):
    """The words that say what a delete command deletes, or None when that cannot be read. PowerShell: a parameter with a value takes the
    next word (or what stands after its colon), by its whole name, its short name or a beginning only one of them has, as PowerShell
    reads it; a parameter nobody knows, a value that is worked out when it runs and @splatting are not read. Else: all but options."""
    if not rest.ps:
        end = rest.index("--") if "--" in rest else len(rest)
        return [w for w in rest[:end] if not w.startswith("-") and not re.fullmatch(r"/[a-z]", w, re.I)] + list(rest[end + 1:])
    out, words = [], list(rest)
    while words:
        word = words.pop(0)
        if word.startswith("@") or not word.strip():
            return None
        if not word.startswith("-") or getattr(word, "quoted", False):
            out.append(word)
            continue
        if name == "rm" and re.fullmatch(r"-[rRfdvI]{1,5}", word):  # the rm of Linux and macOS, also from pwsh
            continue
        key, colon, value = word[1:].partition(":")
        key = PS_REMOVE_SHORT.get(key.lower(), key.lower())
        full = [key] if key in PS_REMOVE else [p for p in PS_REMOVE if key and p.startswith(key)]
        if len(full) != 1:
            return None
        if PS_REMOVE[full[0]] == 0:
            continue
        if value and len(getattr(word, "alts", ())) > 1:  # -LiteralPath:a,b
            value = Word(value)
            value.alts = (word.alts[0].partition(":")[2], *word.alts[1:])
        values = [value] if value else words[:1]
        words = words if value else words[1:]
        while values and values[-1].endswith(",") and words:  # a, b
            values.append(words.pop(0))
        if not values or any(not v.strip() or v[0] in "-@(" for v in values):
            return None
        out += values if PS_REMOVE[full[0]] == 2 else []
    return out


def made_here(calls, cwd=None):
    """The files and folders CALLS made: [(tool, its input, its folder)] of one conversation, each one that ran. Write, mkdir / New-Item, > and
    Set-Content / Out-File. What a script, a copy or a move put somewhere is in no such call, so it is not known."""
    found = set()
    for tool, given, folder in calls:
        folder, words, text = folder or cwd, [], given.get("command")
        if tool == "Write":
            words = [given.get("file_path")]
        elif tool in SHELL_TOOLS and isinstance(text, str):
            shell = "powershell" if tool == "PowerShell" else "bash"
            commands = list(simple_commands(FD_DUP.sub(" ", strip_heredocs(text) if shell == "bash" else text), shell))
            words = [] if ">>" in text else put_in_targets(redirect_targets(text, shell), commands)
            for name, rest in commands:
                if name.startswith("$") and rest[:1] == ["="] and len(rest) > 2:  # $m = New-Item ...
                    name, rest = str(rest[1]).lower(), rest[2:]
                if name in MAKE_DIRS:
                    words += made_words(name, rest)
                elif name in ("new-item", "ni", "set-content", "sc", "out-file") and not any(w.lower().startswith("-app") for w in rest):
                    words += written_words(name, rest, folder)
            if any(name in CD_WORDS for name, _ in commands):
                words = [w for w in words if os.path.isabs(w)]
        for word in words:
            values = {v for v in getattr(word, "alts", ()) or () if v != word} or {word}
            if len(values) == 1 and isinstance(word, str) and word and not re.search(r"[*?$`%]", next(iter(values))):
                found.add(arg_path(next(iter(values)), folder).rstrip("/"))
    return found


def all_made(path, made):
    """Is each thing at PATH one of MADE? Nothing there: yes, nothing can be lost."""
    if not os.path.lexists(path):
        return True
    known = lambda p: arg_path(p, None).rstrip("/") in made
    if not os.path.isdir(path):
        return known(path)
    above = {part for one in made for part in (one.rsplit("/", k)[0] for k in range(one.count("/") + 1))}

    def stop(error):
        raise error
    for folder, dirs, files in os.walk(path, onerror=stop):
        if arg_path(folder, None).rstrip("/") not in above or not all(known(os.path.join(folder, f)) for f in files) \
                or any(os.path.islink(os.path.join(folder, d)) for d in dirs):
            return False
    return True


LOG_BYTES = 256 * 1024 * 1024  # how much of a conversation is read for what it made, from its end


def past_calls(path, names=()):
    """made_here()'s CALLS from the transcript at PATH: those the host wrote a result for that is no error (the one asked about now has none
    yet). NAMES: only lines that hold one of these words are read. [] when it cannot be read: then nothing is known to be his."""
    asked, ran, answered = {}, set(), re.compile(rb'"tool_use_id":\s*"([^"]+)"')
    look = [n.lower().encode("utf-8") for n in names] + [json.dumps(n)[1:-1].lower().encode("ascii") for n in names]
    try:
        with open(path, "rb") as fh:
            fh.seek(max(0, os.path.getsize(path) - LOG_BYTES))
            for raw in fh:
                use = b'"tool_use"' in raw and (not look or any(n in raw.lower() for n in look))
                if not use and (b'"tool_result"' not in raw or not any(i.decode("utf-8", "replace") in asked for i in answered.findall(raw))):
                    continue  # the answer to a call that is not looked for is not parsed (KI-427)
                try:
                    entry = json.loads(raw.decode("utf-8", "replace"))
                    parts = entry["message"]["content"]
                except (ValueError, KeyError, TypeError):
                    continue
                for part in parts if isinstance(parts, list) else ():
                    kind = part.get("type") if isinstance(part, dict) else None
                    if kind == "tool_use" and isinstance(part.get("input"), dict):
                        asked[part.get("id")] = (part.get("name"), part["input"], entry.get("cwd"))
                    elif kind == "tool_result" and not part.get("is_error"):
                        ran.add(part.get("tool_use_id"))
    except OSError:
        return []
    return [one for ident, one in asked.items() if ident in ran]


HANDED = re.compile(r"(?i)^(?:resume|report|task_report|wo-|review|handoff|delivery|manifest).*\.(?:md|json|txt)$|manifest\.json$")
NOT_LOOKED = {".git", "node_modules", "__pycache__", ".venv", "venv", "Library", ".dw_trash"}


def named_in_papers(spots, folders, limit=100000, seconds=6, pads=(), own=None):
    """The first report, review pack, resume file or work order in FOLDERS that names one of SPOTS (a place in a scratchpad), a folder it is
    in or a thing in it, or None (AR-128: what a paper points to is evidence, whoever made it). A paper inside one of SPOTS is one too. More than LIMIT files, or SECONDS: says so.
    A platform whose scratch folder has another name writes it into its VARIANT.json: "scratch_folders": ["scratch"]. PADS: these folders instead. OWN: as in paper_that_names()."""
    more = load_consent()._load("variant_info").variant_values("scratch_folders")[0].values()
    pads = dict.fromkeys(pads or ["scratchpad", *(n for names in more if isinstance(names, list) for n in names if isinstance(n, str) and re.fullmatch(r"[\w.-]+", n))])
    parts_of = [[s[m.end() + 1:].rstrip("/").lower().split("/") for pad in pads for m in re.finditer(f"/{re.escape(pad)}(?=/)", s)] for s in spots]  # every one: a home may lie in a folder of that name too
    if not all(parts_of):
        raise ValueError("not a place in a scratchpad")
    parts, said_there = [p for one in parts_of for p in one], re.compile("(?:" + "|".join(map(re.escape, pads)) + r")/([^\s\"'`<>|()（）「」，。、；]+)", re.I)
    seen, done, end = 0, set(), time.monotonic() + seconds
    for top in folders:
        for folder, dirs, files in os.walk(top):
            here = os.path.normcase(os.path.realpath(folder))
            dirs[:] = [] if here in done else [d for d in dirs if d not in NOT_LOOKED]
            files = [] if here in done else files
            done.add(here)
            seen += len(files)
            if seen > limit or time.monotonic() > end:
                return f"more files under {top} than can be looked at"
            for name in files:
                if not HANDED.search(name):
                    continue
                if any((arg_path(folder, None) + "/").startswith(s.rstrip("/") + "/") for s in spots):
                    return str(pathlib.Path(folder, name))
                try:
                    text = pathlib.Path(folder, name).read_text(encoding="utf-8-sig", errors="replace")
                except OSError:
                    return str(pathlib.Path(folder, name))
                hits, flat = [], re.sub(r"\\+", "/", text).lower()
                for m in said_there.finditer(flat):
                    said = [p for p in m[1].rstrip("/.,;:*").split("/") if p]
                    if any(said[:len(p)] == p[:len(said)] for p in parts):
                        if own is None:
                            return str(pathlib.Path(folder, name))
                        n = flat.count("\n", 0, m.start())
                        hits.append((n + 1, same_line(text.split("\n")[n]), text.split("\n")[n]))
                if hits and not own(str(pathlib.Path(folder, name)), hits):
                    return str(pathlib.Path(folder, name))
    return None


LOOKS = {"echo", "write-output", "write-host", "ls", "dir", "get-childitem", "gci", "test-path", "pwd", "get-location", "true", ":"} | MAKE_DIRS


def own_scratch(rule, call):
    """6.0.0 (KI-369): every recursive delete RULE finds in this call names folders inside a subfolder of this conversation's
    own scratchpad (<session id>/scratchpad/<name>, links followed), the conversation's own record says that it made all that is in them,
    and no report, review pack, resume file or work order names them. The scratchpad itself, a variable the hook cannot read, a relative
    path after a cd, find -delete, a path that leads outside and a parameter the hook does not know are not. Before the delete the line may
    only look, name or make folders: a move could have put another file there."""
    spots = scratch_spots(rule, call)
    if not spots:
        return False
    try:
        if any(os.path.lexists(s) for s in spots):
            made = made_here(past_calls(call.get("transcript_path"), [s.rstrip("/").rsplit("/", 1)[1] for s in spots])
                             if isinstance(call.get("transcript_path"), str) else [], call.get("cwd"))
            if not all(all_made(s, made) for s in spots):
                return False
        pad = spots[0].split("/scratchpad/", 1)[0] + "/scratchpad"
        cwd, common = call.get("cwd") if isinstance(call.get("cwd"), str) else None, load_runtime()
        if common.project_rule("own_scratch", cwd):  # the project says who deletes
            return False
        top = git_text(cwd, "rev-parse", "--show-toplevel") if cwd else None
        config = common.project_config(cwd or os.getcwd(), stops=True)[0]
        folders = [(top or "").strip() or cwd, config and str(pathlib.Path(config).parent), pad]
        return named_in_papers(spots, [f for f in folders if f and os.path.isdir(f)]) is None
    except (OSError, ValueError, IndexError, GitSilent):  # not known is not its own
        return False


def scratch_spots(rule, call):
    """The places in this conversation's own scratchpad that every recursive delete of this call names, or None (see own_scratch)."""
    session, given = call.get("session_id"), call.get("tool_input")
    if not isinstance(session, str) or not re.fullmatch(r"[\w-]{8,}", session) or not isinstance(given, dict):
        return None
    spots, command, cwd = [], str(given.get("command") or ""), call.get("cwd") if isinstance(call.get("cwd"), str) else None
    shell = "powershell" if call.get("tool_name") == "PowerShell" else "bash"
    commands = list(simple_commands(FD_DUP.sub(" ", strip_heredocs(command) if shell == "bash" else command), shell))
    inside = re.compile(r".*/" + re.escape(session) + r"/scratchpad/[^/].*", re.I)
    final = max((k for k, (name, rest) in enumerate(commands) if rule["match"].search(danger_line(name, rest))), default=0)
    for at, (name, rest) in enumerate(commands):
        if not rule["match"].search(danger_line(name, rest)):
            if at < final and name not in LOOKS | CD_WORDS and not (rest.ps and re.match(r"\$\w+$", rest.first) and rest[:1] == ["="] and len(rest) == 2) \
                    and not (rest.ps and not rest and re.match(r"\$\w+=", rest.first)):
                return None
            continue
        words = deleted_words(name, rest)
        if name == "find" or not words:
            return None
        for word in [a for w in words for a in ({a for a in getattr(w, "alts", ()) or () if a not in ("", w)} or {w})]:
            text = str(word).replace("\\", "/")
            head, _, last = text.rstrip("/").rpartition("/")
            text = head if re.search(r"[*?]", last) else text  # what a wildcard stands in counts
            moved = any(n in ("cd", "pushd", "set-location", "sl") for n, _ in commands) and not os.path.isabs(os.path.expandvars(text))
            full = arg_path(text, cwd)
            if moved or re.search(r"[*?`$]", full) or not inside.fullmatch(full):
                return None
            spots.append(full)
    return spots


def resets_nothing(call):
    """Is this call `git reset --hard` (HEAD) alone, where git says nothing is there to lose? The branch stays where it is. Both entries ask here."""
    given, folder = call.get("tool_input"), call.get("cwd") if isinstance(call.get("cwd"), str) else os.getcwd()
    command = given.get("command") if isinstance(given, dict) else None
    if not isinstance(command, str) or not re.fullmatch(r"\s*git(?:\s+-C\s+[^\s;&|]+)?\s+reset\s+--hard(?:\s+HEAD)?\s*", command):
        return False
    return all(name == "git" and not git_loses(rest, folder) for name, rest in simple_commands(command, "powershell" if call.get("tool_name") == "PowerShell" else "bash"))


def danger_hit(rules, lines, written, cwd, home, call=None):
    """The first rule a command line or a written path hits, or None."""
    for rule in rules:
        if call is not None and rule["id"] == "D02" and any(rule["match"].search(line) for line in lines) and resets_nothing(call):
            continue
        if call is not None and rule["id"] == "D04" and any(rule["match"].search(line) for line in lines) and (own_scratch(rule, call) or own_line(call)):
            continue
        if any(rule["match"].search(line) and not (rule["unless"] and rule["unless"].search(line)) for line in lines):
            return rule
        if rule["paths"] and any(globs_match(rule["paths"], [], arg_path(w, cwd), home) for w in written):
            return rule
    return None


def is_director(call, roles):
    """True when the config marks this session as the Director (DW6): its session_id is listed, or the identity
    variable holds the director value. 4.0.0 B9a (P2-13): a call made inside a subagent or teammate (the hook input
    has agent_id, per the Claude Code hooks reference) is that agent's call, not the Director's."""
    agent = call.get("agent_id")
    if isinstance(agent, str) and agent.strip():
        return False
    sid = call.get("session_id")
    if isinstance(sid, str) and sid and sid in (roles.get("director_sessions") or []):
        return True
    env = roles.get("identity_env")
    want = str(roles.get("director_value") or "director").strip().lower()
    return bool(env) and os.environ.get(str(env), "").strip().lower() == want


def director_write(roles, written, gits, cwd, home, unseen=None):
    """What a director session would change (a path, a tool or a git subcommand), or None. 5.0.0 KI-276: an entry of
    director_may_write that is a bare file name (AGENTS.md, no folder in it) allows that name in any folder, as
    .gitignore reads a bare name; a written word that still holds a variable is not judged: unseen gets "variable"
    (recorded in the block log, not stopped)."""
    allowed = [g if "/" in g.replace("\\", "/") or g.startswith(("~", "{")) else "**/" + g
               for g in roles.get("director_may_write") or [] if isinstance(g, str)]
    for word in written:
        if KI276_HOLDS_VAR.search(word):
            if unseen is not None:
                unseen.append("variable")
            continue
        if not (allowed and globs_match(allowed, [], arg_path(word, cwd), home)):
            return word
    return next((f"git {g}" for g in gits), None)


def project_roles(config, cwd):
    """runtime.roles of the project's director_work.json (the one given, else the one of CWD's project)."""
    rt = load_runtime()
    try:
        return rt.load_runtime(config or rt.config_for(cwd or os.getcwd(), stops=True))[0].get("roles") or {}
    except Exception:  # noqa: BLE001 - doctor reports a config nobody can read
        return {}


def load_scope():
    spec = importlib.util.spec_from_file_location("dw_scope_check", pathlib.Path(__file__).with_name("scope_check.py"))
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


# files a run leaves behind, not the product
RUN_OUTPUT = (".log", ".tmp", ".out", ".diff", ".patch", ".bak", ".pyc")


def project_file(path, config=None):
    """(the file from the top of its working tree, that top, the DIRECTOR folders of the project) for a file of a project that uses DW and
    has work orders; None for a document, a DIRECTOR file, the output of a run and a file of no such project."""
    here = pathlib.Path(path)
    top = next((p for p in here.parents if (p / ".git").exists()), None)
    if top is None:
        return None
    rel = here.relative_to(top).as_posix()
    low, parts = rel.lower(), rel.lower().split("/")
    if "director" in parts[:-1] or parts[0] == "docs" and len(parts) > 1 or low.endswith((".md", ".rst", ".txt", *RUN_OUTPUT)):
        return None
    tops = [top]
    if (top / ".git").is_file():  # a linked worktree: the orders may stand in the main checkout only
        found = re.match(r"gitdir:\s*(.+?)[\\/]\.git[\\/]worktrees[\\/]", (top / ".git").read_text(encoding="utf-8", errors="replace"))
        tops += [pathlib.Path(found.group(1))] if found else []
    folders = [d for t in tops for d in (t / "DIRECTOR",) if any((d / n).exists() for n in ("director_work.json", "DIRECTOR_LOG.md", "orders"))]
    if config and pathlib.Path(config).is_file():
        folders.append(pathlib.Path(os.path.realpath(config)).parent)
    elif folders:  # 6.2.0: the orders stand in the DIRECTOR/<name>/ this repository was set up with
        folders += [load_runtime().set_up_below(d, top) for d in folders]
    return (rel, top, list(dict.fromkeys(folders))) if folders else None


def core_file(path, cwd, roles=None, config=None):
    """Is this one of the files the project registered in runtime.roles.core_files?"""
    if roles is None:
        roles = project_roles(config, cwd)
    globs = [g if "/" in g else "**/" + g for g in roles.get("core_files") or [] if isinstance(g, str)]
    if not globs:
        return False
    top = next((p for p in pathlib.Path(path).parents if (p / ".git").exists()), None)
    inside = [pathlib.Path(path).relative_to(top).as_posix()] if top else []
    return any(re.fullmatch(load_scope().glob_body(g.replace("\\", "/")), t, re.I if os.name == "nt" else 0) for g in globs for t in inside)


def order_stop(call, written, roles, worker, config=None):
    """6.0.0 (KI-344, KI-354): (rule id, "", text) when this call changes a file of the project that no order covers: once per conversation and
    agent for a worker, every time for a core file; else None. worker: True / False as the project registered the session, None when it did
    not: then a subagent is one, and a conversation in which the user wrote nothing. Whether the work is a small thing nobody can read
    from the file: the agent says so by doing the same again, and the Director gets a note. Anything that cannot be read stops nothing."""
    cwd = call.get("cwd") if isinstance(call.get("cwd"), str) else os.getcwd()
    found = []
    for word in written:
        if not isinstance(word, str) or KI276_HOLDS_VAR.search(word) or word.lower() in NULL_SINKS:
            continue
        path = arg_path(word, cwd)
        place = project_file(path, config)
        if place:
            found.append((path, *place, core_file(path, cwd, roles)))
    if not found:
        return None
    if worker is None:
        worker = bool(call.get("agent_id")) or not load_consent().user_wrote(call.get("transcript_path"))
    core = [f for f in found if f[4]]
    if not core and (not worker or (load_runtime().project_rule("order_first", cwd, config) or {}).get("use", "").lower() == "off"):
        return None
    scope = load_scope()
    loose = [f for f in (core or found) if scope.covering_order(f[1], f[3]) is None]
    loose = [f for f in loose if subprocess.run(["git", "-C", str(f[2]), "check-ignore", "-q", f[1]], capture_output=True, timeout=10).returncode != 0]
    if not loose:
        return None
    names = "、".join(dict.fromkeys(f[1] for f in loose))[:200]
    if core:
        return "NO_ORDER", "", (f"這一步還沒執行：{names} 是登記過的核心檔（runtime.roles.core_files），派出去還沒完成的工單沒有一張的 SCOPE 包含它。"
                                "總監先開工單、SCOPE 寫進這個檔、記 DISPATCH，再照原樣做一次。工作線和子代理回報總監，不要換別的寫法做同一件事。")
    if not load_consent().ask_tool(call, "NO_ORDER", "NO_ORDER"):
        return None
    try:
        spec = importlib.util.spec_from_file_location("dw_notices", pathlib.Path(__file__).with_name("notices.py"))
        notices = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(notices)
        notices.post(loose[0][3][0] / ".dw_state", f"no_order:{call.get('agent_id') or call.get('session_id') or '-'}",
                     f"NO_ORDER 有人改了 {names}，對不到派出去的工單（KI-344）：是正式的工作就補工單，是小東西就不用理",
                     about={"files": [f[1] for f in loose], "folders": [str(d) for d in loose[0][3]]})
    except Exception:  # noqa: BLE001 - the note is extra, the stop stands
        pass
    return "NO_ORDER", "", (f"這一步還沒執行，每個對話只停這一次：{names} 不在任何一張派出去還沒完成的工單的 SCOPE 裡。"
                            "是正式的工作：回報總監補工單（或補 SCOPE），再做。是小東西，或使用者剛剛直接交代的：回報裡寫一句改了什麼，照原樣再做一次就會執行。")


def order_question(call, written, roles, worker, config=None):
    try:
        return order_stop(call, written, roles, worker, config)
    except Exception:  # noqa: BLE001 - which orders there are cannot be read: rule_hints and the review still look
        return None


def small_fix(call, written, gits):
    """(written, gits) without what the Director recorded as a small fix of his own (consent.py small): those files, and git add / commit that
    names only them."""
    if not written and not gits:
        return written, gits
    cwd = call.get("cwd") if isinstance(call.get("cwd"), str) else os.getcwd()
    try:
        files = load_consent().small_files(cwd, call.get("session_id"))
    except Exception:  # noqa: BLE001 - not known: nothing is recorded
        files = set()
    if not files or call.get("agent_id"):
        return written, gits
    left = [w for w in written if arg_path(w, cwd) not in files]
    if gits and set(gits) <= {"add", "commit"}:
        given = shell_view(call)
        line, kind = given["tool_input"]["command"], "powershell" if given.get("tool_name") == "PowerShell" else "bash"
        named = []
        for name, rest in simple_commands(FIXED_TEXT[kind].sub("'text'", line), kind):
            if name != "git":
                continue
            sub, words = git_split(rest)
            if sub == "add":
                named.append(bool(words) and all(w == "--" or arg_path(w, cwd) in files for w in words))
            elif sub == "commit":
                at = words.index("--") if "--" in words else len(words)
                named.append(len(words) > at + 1 and words[:at - 1] == ["-m"] and at == 2 and all(arg_path(w, cwd) in files for w in words[at + 1:]))
        if named and all(named):
            gits = []
    return left, gits


def agreed_push(call, gits):
    """KI-587: GITS without "push" when the user's yes to each push of this line is on record: the Director records it and pushes himself. Any other push
    stays in it, and so does everything else he may not do."""
    if "push" not in gits or call.get("tool_name") not in SHELL_TOOLS:
        return gits
    shell = "powershell" if call["tool_name"] == "PowerShell" else "bash"
    sent = strip_heredocs(call["tool_input"]["command"]) if shell == "bash" else call["tool_input"]["command"]
    left = released(call, sent, shell, data=load_rules(str(pathlib.Path(__file__).with_name("guard_rules.json"))), profile="director")[0]
    still = call_facts(dict(call, tool_input=dict(call["tool_input"], command=left)), [])[3]
    return gits if "push" in still else [g for g in gits if g != "push"]


def pre_tool_hook(config, fmt, block_path=None, seen=None, sessions=None):
    """--hook pre-tool: block a dangerous command (runtime.danger) and any write by a director session (DW6).
    sessions (KI-588): the file that says which conversation is the cleaner and what nobody deletes, the one the rules hook reads (--sessions).
    seen: what is known so far (call, director), for hook_error when a check fails (5.0.0 KI-228)."""
    seen = {} if seen is None else seen
    rt = load_runtime()
    note = ""
    try:
        settings, base = rt.load_runtime(config)
    except ValueError as error:
        (settings, base), note = rt.load_runtime(None), f"~ WARN DANGER_CONFIG_UNREADABLE {error}; the default rules apply"
    text = rt.hook_text()
    call = rt.read_hook_input(text)  # keeps a note of what it cannot read
    what, call = unread(text)
    seen["call"] = call
    if what:  # 6.0.0 (KI-475)
        stop = unread_once(call)
        block_log(block_path, call, "deny" if stop else "remind", "HOOK_UNREAD")
        return (rt.hook_block if stop else rt.hook_remind)(unread_text(what, stop), fmt)
    rules, problems = danger_rules(settings.get("danger") or {})
    roles = settings.get("roles") or {}
    seen["director"] = is_director(call, roles)
    unseen = []
    listed = load_sessions(sessions) if sessions else None
    cleans = listed is not None and session_profile(listed, call, "worker") == "cleaner"
    profile = "director" if seen["director"] else "cleaner" if cleans else "worker"
    lines, written, cwd, gits = call_facts(call, roles.get("write_tools") or [], unseen)
    home = rule_path(str(pathlib.Path.home()), None)
    if seen["director"]:
        what = director_write(roles, *small_fix(call, written, agreed_push(call, gits)), cwd, home, unseen)
        if what:
            block_log(block_path, call, "deny", "DW6")
            return rt.hook_block(f"DIRECTOR_WRITE_BLOCKED [DW6] {what}: this session is marked director in the config "
                                 "(runtime.roles); the Director dispatches and reviews, a worker changes files. A small fix (a typo, a colour, one number; "
                                 f"no core file) he records and then makes himself: {load_consent().run_line()} "
                                 "small --why TEXT FILE, then the same call again; save it with git add FILE and git commit -m TEXT -- FILE"
                                 + (". A push the user agreed to: record his message (the same tool: grant --message ID -- git push REMOTE BRANCH), then the same call again" if what == "git push" else ""), fmt)
    data = load_rules(str(pathlib.Path(__file__).with_name("guard_rules.json")))
    left, notes = call, []
    if isinstance(call.get("tool_input"), dict) and isinstance(call["tool_input"].get("command"), str) and call.get("tool_name") in SHELL_TOOLS:
        shell = "powershell" if call["tool_name"] == "PowerShell" else "bash"
        sent = strip_heredocs(call["tool_input"]["command"]) if shell == "bash" else call["tool_input"]["command"]
        line, _, notes = released(call, sent, shell, data=data, profile=profile)
        if listed is not None:
            why = protected_line(data, line, shell, cwd, listed)
            if why:
                block_log(block_path, call, "deny", "protected")
                return rt.hook_block(f"DANGER_BLOCKED [protected] {why}", fmt)
        if line != sent:  # 6.0.0 (KI-418): what the user agreed to is no danger any more
            left = dict(call, tool_input=dict(call["tool_input"], command=line))
            lines = call_facts(left, [])[0]
    rules = [r for r in rules if not (cleans and r["id"] in CLEANER_DANGER)]
    hit = danger_hit(rules, lines, written, cwd, home, call)
    if not hit and shell_view(call).get("tool_name") in SHELL_TOOLS:  # KI-417: this hook never asked who records the user's yes
        named = roles.get("director_sessions")
        held_back = consent_writer(call, None, named or None, profile) if named or call.get("agent_id") or call.get("transcript_path") else None
        if held_back:
            block_log(block_path, call, "deny", "ASK_FIRST")
            return rt.hook_block(f"ASK_FIRST {held_back}", fmt)
    if not hit:
        stop = asks_first(dict(left, sent=call), data, profile, None if left is call else decide(
            data, profile, left, str(pathlib.Path(__file__).with_name("guard_rules.json"))), notes, config)
        if stop:
            block_log(block_path, call, "deny", stop[0])
            return rt.hook_block(f"ASK_FIRST [{stop[0]}] {stop[2]}", fmt)
        stop = order_question(call, written, roles, not seen["director"] if roles.get("director_sessions") else False if seen["director"] else None, config)
        if stop:
            block_log(block_path, call, "deny", stop[0])
            return rt.hook_block(f"[{stop[0]}] {stop[2]}", fmt)
    if hit:
        block_log(block_path, call, "deny", hit["id"])
        return rt.hook_block(f"DANGER_BLOCKED [{hit['id']}] {hit['what']}: {hit['reason']}", fmt)
    if unseen:  # 5.0.0 KI-236 / KI-257: a record, not a stop (the call runs); its kinds, never its text
        block_log(block_path, call, "unseen", "DW6", unseen={k: unseen.count(k) for k in sorted(set(unseen))})
    warn = [note] if note else []
    warn += [f"~ WARN DANGER_RULES_INVALID {p}; this rule is not checked" for p in problems]
    hinted, mark = rule_hint_lines(call, settings, base)  # 5.0.0 C3W hook #1: only on a call that goes ahead
    warn += hinted
    if not warn:
        return 0
    code = rt.hook_remind("\n".join(warn), fmt)
    mark()  # 5.0.0 C4B B4: a reminder counts as shown once it was printed, not before
    return code


def rule_hint_lines(call, settings, base):
    """5.0.0 C3W hook #1: rule_hints reminders of this PreToolUse call (HINT lines). Reminders only: they come after
    every block check, and any failure gives none, never HOOK_ERROR (a broken reminder must not block).
    5.0.0 C4B B4: returns (lines, mark): the lines are not marked shown yet; mark() does it after they were printed."""
    try:
        spec = importlib.util.spec_from_file_location("dw_guard_rule_hints",
                                                      pathlib.Path(__file__).with_name("rule_hints.py"))
        module = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(module)
        state = module._load("_runtime").at(base, (settings.get("stop_gate") or {}).get("state_dir") or ".dw_state")
        pending = []
        lines = module.hook_lines("PreToolUse", call, base, state_dir=state, pending=pending)
        return lines, lambda: module.delivered(pending, state)
    except Exception:  # noqa: BLE001 - see the docstring
        return [], lambda: None


HOOK_ERROR_ALLOWED = next(r["allowed"] for r in BLOCK_RULES if r["id"] == "HOOK_ERROR")


def error_text(error):
    """One line about an error inside the checks: its type, its text (ASCII, so any console can print it) and the
    hook_guard line it came from."""
    frames = [f for f in traceback.extract_tb(error.__traceback__) if pathlib.Path(f.filename).name == "hook_guard.py"]
    where = f" at hook_guard.py line {frames[-1].lineno}" if frames else ""
    detail = " ".join(str(error).split())[:160].encode("ascii", "backslashreplace").decode("ascii")
    return f"{type(error).__name__}: {detail}{where}" if detail else f"{type(error).__name__}{where}"


def hook_error(a, seen, error):
    """5.0.0 KI-228: an error inside the checks never lets the call run unchecked (a crashed hook exits 1, which the platform treats as
    allowed). 6.0.0 (KI-419): safe_hook_guard.small_check, which needs no other file, lets reading, saving work and the repair run (5.1.0
    stopped a worker's too, so nobody could save or mend anything); all else is denied, for the Director too: an ask is no question
    when the host is told not to ask, and --hook pre-tool only gave him a reminder. Logged as HOOK_ERROR."""
    call = seen.get("call") if isinstance(seen.get("call"), dict) else {}
    what = error_text(error)
    form = a.hook_format if a.hook else ""
    try:
        spec = importlib.util.spec_from_file_location("dw_safe_hook_guard", pathlib.Path(__file__).with_name("safe_hook_guard.py"))
        safe = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(safe)
        goes, way = safe.small_check(call), safe.way_out()
    except Exception:  # noqa: BLE001 - not even that one: nothing is known, nothing runs
        goes, way = False, ""
    if goes:
        decision, code = "remind", 0
        text = f"hook_guard reminder [HOOK_ERROR]: 守門的檢查壞了（{what}），這次沒有查到；只是讀取、存進度或修復，所以照做。{way}"
        print(text if form in ("exit2", "json") else json.dumps({"hookSpecificOutput": {"hookEventName": "PreToolUse", "additionalContext": text}}))
    else:
        decision, code = "deny", 0 if form in ("json", "pretool-json") else 2
        text = (f"BLOCKED by hook_guard [HOOK_ERROR]: hook_guard could not check this call ({what}), and a call no "
                f"rule looked at is not run. Allowed: {HOOK_ERROR_ALLOWED}. {way}")
        if form == "pretool-json":  # 5.0.0 C4B B4
            print(json.dumps(decision_output("deny", text)))
        elif form == "json":
            print(json.dumps({"decision": "block", "reason": text}))
        else:
            sys.stderr.write(text + "\n")
    try:
        record(a, seen.get("data"), call, decision, "HOOK_ERROR", text)
    except Exception:  # noqa: BLE001 - a record, never a reason to change the decision
        pass
    return code


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--protect", action="append", default=[], help="DIRECTOR folder whose orders/ and DIRECTOR_LOG.md Write / Edit may not touch")
    ap.add_argument("--rules", help="rules file (tools/guard_rules.json): check every tool call against it")
    ap.add_argument("--profile", choices=SESSION_PROFILES, default="worker", help="which decision of each rule applies (default worker)")
    ap.add_argument("--pause-flag", help="flag file (pause_ctl.py on): while it exists, deny what the rules' pause section does not allow")
    ap.add_argument("--review", action="store_true", help="show asks of the rules' review categories to a second model "
                    "first; it can only turn an ask into a deny (uses claude -p quota)")
    ap.add_argument("--audit", help="action log (audit_log.py): add a decision line for every deny, ask, remind and pause")
    ap.add_argument("--sessions", help="sessions file: the profile per session_id (director / worker / cleaner) and "
                    "the protected list; --profile is the fallback for a session it does not name (needs --rules)")
    ap.add_argument("--mode", choices=MODES, default="remind", help="what a flagged call gets: remind (default; it "
                    "runs, with a one-line reminder), ask (the user decides) or block (exit 2; explicit opt-in)")
    ap.add_argument("--loop-guard", action="store_true", help="2.4.0: before a call no rule flags, check the tail of the "
                    "--audit log for a loop (loop_guard.py: the same call again, the same error again, A B A B, a poll "
                    "with no progress) and remind; never blocks (needs --audit)")
    ap.add_argument("--loop-config", help="loop_guard config JSON (thresholds, allow list for planned polls)")
    ap.add_argument("--loop-mode", choices=("remind", "ask"), default="remind", help="what a loop gets: remind (default) "
                    "or ask; there is no block mode")
    ap.add_argument("--hook", choices=("pre-tool",), help="4.0.0 B7: the platform-neutral hook (runtime.danger, "
                    "runtime.roles); the other options do not apply")
    ap.add_argument("--config", help="4.0.0 B7: director_work.json whose runtime block gives the danger rules and roles")
    ap.add_argument("--hook-format", choices=("exit2", "json", "pretool-json"), default="exit2",
                    help="4.0.0 B7: how --hook blocks; 5.0.0 C4B B4: pretool-json also turns reminders into the "
                    "PreToolUse JSON (additionalContext) a platform that drops plain PreToolUse stdout reads")
    ap.add_argument("--block-log", help="5.0.0: add one line per deny / ask / remind / pause to FILE (rule id, type, "
                    "decision, tool name; never the command or a path)")
    ap.add_argument("--only", help="5.0.0 (C2W): comma list of rule ids; only these rules of --rules count and the "
                    "built-in command checks are off (the beginner install: --only G54 --mode block)")
    a = ap.parse_args()
    seen = {}
    try:
        return checked(a, seen)
    except Exception as error:  # noqa: BLE001 - 5.0.0 KI-228: fail closed, see hook_error
        return hook_error(a, seen, error)


# 6.1.0 (KI-540): what else has something to say before a call runs: (the tool beside this file, its function). The function gets (the name of the tool, its input,
# the conversation: transcript_path, session_id, agent_id, cwd, tool_use_id) and gives None (nothing to say) or {"text": all that is to be said, "stop": True to hold the call
# this once, "key": what it is about}. Each key is told once in a conversation, and again after a compaction. It only adds: no answer of it lets a call go that
# the guard stops. An error in it is nothing said.
BEFORE_WORK = [("rule_hints", "before_work")]
JUDGED = {}  # KI-556: "said": (exit code, stdout, stderr) of this call; "whole": nothing is left that could stop it for good, so this is the answer when the time ends


def before_work(call):
    """[(key, text, may it hold the call)] of BEFORE_WORK that this conversation has not been told."""
    out = []
    for module, function in BEFORE_WORK:
        try:
            said = getattr(load_consent()._load(module), function)(call.get("tool_name"), call.get("tool_input") or {}, {"looked": lambda: JUDGED.update(whole=True), **{k: call.get(k) for k in ("transcript_path", "session_id", "agent_id", "cwd", "tool_use_id")}})
            if said and str(said["text"]).strip():
                key = f"before:{module}:{said.get('key') or said['text']}"
                if not told_already(call, key):
                    out.append((key, str(said["text"]).strip(), said.get("stop") is True))
        except Exception:  # noqa: BLE001 - a question more, never a reason to stop everything
            continue
    return out


def joined(a, seen, code, out, err):
    """The guard's own answer (exit code, stdout, stderr) and what before_work() has to say, as one message: one stop, not two in a row."""
    call = seen.get("call")
    said = before_work(call) if isinstance(call, dict) else []
    for key, _, _ in said:
        now_told(call, key)
    text, rt = "\n".join(t for _, t, _ in said), load_runtime()
    answer = {}
    with contextlib.suppress(ValueError):
        answer = json.loads(out) if out.strip().startswith("{") else {}
    inner = answer.get("hookSpecificOutput") or {}
    stopped = code == 2 or answer.get("decision") == "block" or inner.get("permissionDecision") in ("deny", "ask")
    if said and stopped:
        if code == 2:
            err = err.rstrip("\n") + f"\n另外：{text}\n"
        else:
            place, field = (answer, "reason") if answer.get("decision") else (inner, "permissionDecisionReason")
            place[field] = f"{place.get(field) or ''}\n另外：{text}"
            out = json.dumps(answer) + "\n"
    elif said:
        own = inner.get("additionalContext") or ("" if answer else out.strip())
        text = f"{own}\n{text}" if own else text
        # a stop nobody can remember would come back at every call: then it is only said
        if any(hold and told_already(call, key) for key, _, hold in said):
            out, err, code = "", err, 2
            if a.hook:
                code = rt.hook_block(text, a.hook_format)
            else:
                err += f"hook_guard [BEFORE_WORK]: {text}\n"
        elif a.hook:
            out, code = "", rt.hook_remind(text, a.hook_format)
        else:
            out = json.dumps({"systemMessage": text, "hookSpecificOutput": {"hookEventName": "PreToolUse", "additionalContext": text}}) + "\n"
        with contextlib.suppress(Exception):
            record(a, seen.get("data"), call, "look" if code == 2 else "remind", "BEFORE_WORK", text)
    sys.stdout.write(out)
    sys.stderr.write(err)
    return code


def checked(a, seen):
    """judged, with what others have to say before the call runs, and for a call that is let through the note of the files it may put a secret in now (5.1.0
    KI-327)."""
    if BEFORE_WORK and not a.only:
        with contextlib.redirect_stdout(io.StringIO()) as out, contextlib.redirect_stderr(io.StringIO()) as err:
            code = judged(a, seen)
        JUDGED.update(said=(code, out.getvalue(), err.getvalue()), whole=code == 2)
        code = joined(a, seen, code, out.getvalue(), err.getvalue())
    else:
        code = judged(a, seen)
    if code == 0 and seen.get("held"):
        try:
            seen["held"].keep()
        except Exception:  # noqa: BLE001 - a record that cannot be kept never changes the answer
            pass
    return code


@one_round
def judged(a, seen):
    """main after the options: every check of one call. seen collects what hook_error needs (5.0.0 KI-228)."""
    if a.hook:
        return pre_tool_hook(a.config, a.hook_format, a.block_log, seen, a.sessions)
    loop = None
    if (a.loop_config or a.loop_mode != "remind") and not a.loop_guard:
        print("hook_guard: --loop-config / --loop-mode need --loop-guard", file=sys.stderr)
        return 1
    if a.loop_guard:
        if not a.audit:
            print("hook_guard: --loop-guard needs --audit (it reads the action log)", file=sys.stderr)
            return 1
        try:
            spec = importlib.util.spec_from_file_location("loop_guard", pathlib.Path(__file__).with_name("loop_guard.py"))
            loop = importlib.util.module_from_spec(spec)
            spec.loader.exec_module(loop)
            loop_conf = loop.load_config(a.loop_config)
        except Exception as error:  # noqa: BLE001 - a bad config is reported like a bad rules file
            print(f"hook_guard: bad loop config: {error}", file=sys.stderr)
            return 1
    data = sessions = None
    if a.sessions and not a.rules:
        print("hook_guard: --sessions needs --rules", file=sys.stderr)
        return 1
    if a.rules:
        try:
            data = load_rules(a.rules)
            if a.only:  # 5.0.0 C2W: only the named rules (the beginner install keeps G54 alone)
                ids = [w.strip() for w in a.only.split(",") if w.strip()]
                unknown = [i for i in ids if i not in {r.get("id") for r in data["rules"]}]
                if unknown or not ids:
                    raise RulesError(f"--only names no rule of {a.rules}: {', '.join(unknown) or a.only!r}")
                data = dict(data, rules=[r for r in data["rules"] if r.get("id") in ids])
            if a.pause_flag and "pause" not in data:
                raise RulesError(f"{a.rules}: --pause-flag needs a pause section")
            sessions = load_sessions(a.sessions) if a.sessions else None
            seen["data"], seen["sessions"] = data, sessions
        except RulesError as error:
            error = RulesError(f"bad {'sessions' if a.sessions and data else 'rules'} file: {error}")
            seen["call"] = load_runtime().read_hook_input()  # 6.0.0 (KI-419): exit 1 let every call run
            return hook_error(a, seen, error)
    elif a.pause_flag or a.only:
        print(f"hook_guard: {'--pause-flag' if a.pause_flag else '--only'} needs --rules", file=sys.stderr)
        return 1
    if a.review and (data is None or "review" not in data):
        print("hook_guard: --review needs --rules with a review section", file=sys.stderr)
        return 1
    runtime = load_runtime()
    text = runtime.hook_text()
    what, call = unread(text)
    if what:  # 6.0.0 (KI-475): 5.1.0 let it run without a word
        runtime.note_unread(text, config=a.config)
        if a.only:
            return 0
        stop = unread_once(call)
        said = unread_text(what, stop)
        if stop:
            print(said, file=sys.stderr)
        else:
            print(json.dumps({"systemMessage": said, "hookSpecificOutput": {"hookEventName": "PreToolUse", "additionalContext": said}}))
        record(a, data, call, "deny" if stop else "remind", "HOOK_UNREAD", said)
        return 2 if stop else 0
    if not call:
        return 0
    seen["call"] = original = call
    try:
        runtime.note_tool_use(call, config=a.config)  # 5.1.0 (KI-319): this hook did run
    except Exception:  # noqa: BLE001 - a record that cannot be kept never changes the answer
        pass
    if a.audit:
        load_runtime().note_project_rules(call.get("cwd") or os.getcwd(), a.audit, a.config, call.get("session_id"))
    if (call.get("tool_name") in ("Bash", "Monitor") and isinstance(call.get("tool_input"), dict)
            and isinstance(call["tool_input"].get("command"), str)):
        # a here-document body is data: every check below sees the line without it; the log keeps the call as sent
        call = dict(call, tool_input=dict(call["tool_input"], command=strip_heredocs(call["tool_input"]["command"])))
    if sessions is not None:
        a.profile = session_profile(sessions, call, a.profile)
    # one settings file serves every session of a launch folder: the Director is never held by the workers' pause
    paused = pause_state(a.pause_flag) if a.pause_flag and not (sessions is not None and a.profile == "director") else None
    if paused and not pause_verdict(call, data, a.profile):
        message = pause_message(paused, data)  # 5.0.0 KI-213: the same text as pause_ctl's hook, with Allowed:
        print(message, file=sys.stderr)
        record(a, data, original, "pause", "PAUSE", message)
        return 2
    tool_input = call.get("tool_input") or {}
    file_path = tool_input.get("file_path") if isinstance(tool_input, dict) else None
    command = tool_input.get("command") if isinstance(tool_input, dict) else None
    notes = []
    viewed = shell_view(call)
    if viewed is not call:  # 5.1.0 (KI-312): a terminal tool of an MCP server runs a shell line as Bash does
        call, command = viewed, viewed["tool_input"]["command"]
        command = strip_heredocs(command) if call["tool_name"] == "Bash" else command
        call = dict(call, tool_input=dict(call["tool_input"], command=command))
    shell = "powershell" if call.get("tool_name") == "PowerShell" else "bash"
    if isinstance(command, str) and call.get("tool_name") in SHELL_TOOLS and not a.only:
        # 5.1.0 (KI-299, KI-328), 6.0.0 (KI-372): the PO's yes on record lets exactly that push / removal / delete through
        try:
            sent, (command, approved, notes) = command, released(call, command, shell, data=data, profile=a.profile)
        except Exception as error:  # noqa: BLE001 - no release then, the checks below judge the line as it is
            sent, approved, notes = command, [], [f"the conversation could not be read: {type(error).__name__}"]
        if command != sent:
            call = dict(call, tool_input=dict(call["tool_input"], command=command))
        if approved:
            release_log(a, original, approved)
    held_back = consent_writer(original, command, sessions, a.profile) if call.get("tool_name") in SHELL_TOOLS else None
    if held_back and a.mode == "remind" and held_back.endswith(f"{UNSURE}]") and told_already(original, "consent"):
        held_back = None  # 6.1.0 (KI-517): a line that surely records, and every other mode: said each time
    if a.protect and call.get("tool_name") in ("Write", "Edit") and isinstance(file_path, str) and file_path:
        cwd = call.get("cwd") if isinstance(call.get("cwd"), str) else None
        why = protected_reason(file_path, cwd, a.protect)
    elif isinstance(command, str) and not a.only:  # 5.0.0 C2W: --only keeps the named rules alone
        why = held_back or reason(command, shell)
    else:
        why = held_back
    label = "builtin"
    if sessions is not None and isinstance(command, str) and call.get("tool_name") in SHELL_TOOLS:
        kept = protected_line(data, command, shell, call.get("cwd") if isinstance(call.get("cwd"), str) else None, sessions)
        why, label = (kept, "protected") if kept else (why, label)
    full = original["tool_input"].get("command") if isinstance(original.get("tool_input"), dict) else None
    full = viewed["tool_input"]["command"] if viewed.get("mcp_tool") else full
    seen["held"] = held_by(call, data) if data is not None else None  # 5.1.0 (KI-327)
    # KI-219: full keeps the heredocs
    hits = decide(data, a.profile, call, a.rules, full, seen["held"]) if data is not None else []
    if notes:  # 5.1.0 (KI-299): say why the PO's yes does not cover it
        more = not_let(notes)
        why = why + more if why and "使用者同意" in why else why
        hits = [(d, i, r + more if i in ("G01", "G02") else r) for d, i, r in hits]
    stop = None if a.only else asks_first(dict(call, sent=original), data, a.profile, hits if data is not None else None, notes, a.config)
    if not stop and not a.only and data is not None:
        roles = project_roles(a.config, call.get("cwd"))
        stop = order_question(original, call_facts(call, roles.get("write_tools") or [])[1], roles, None if sessions is None else a.profile == "worker", a.config)
    if data is not None and not stop and not isinstance(command, str):  # the Director has said what this MCP tool does, or it is a yes on record
        name = str(mcp_call(call).get("tool_name") or "")
        gone = settled(data, name.startswith("mcp__") and load_consent().tool_kind(call.get("cwd") or os.getcwd(), name, re.match(r"mcp__.+?(?=__)|", name).group(0)))
        hits = [h for h in hits if h[1] not in gone]
    deny, ask = first(hits, "deny"), first(hits, "ask")
    if a.mode == "block" and why and not stop and not a.only and label == "builtin" and not held_back and resets_nothing(original):
        why = None
    if label == "protected":  # KI-588: in every mode, and before a way to delete it is offered
        message = said_once(original, data, label, with_allowed(data, label, why))
        print(f"BLOCKED by hook_guard: {message}", file=sys.stderr)
        record(a, data, original, "deny", label, message)
        return 2
    # KI-544: a stop with a way that takes nothing away is as good as the deny of the same rule, which knows no such way
    free = stop and COPY in stop[2] and label != "protected" and not held_back and all(h[1] == stop[0] for h in hits if h[0] == "deny")
    if stop and (free or not (a.mode == "block" and (deny or why))):  # 6.0.0 (KI-418): in every mode, asked or not
        text = said_once(original, data, stop[0], stop[2] if not stop[1] or NOT_YET in stop[2] or COPY in stop[2] else with_allowed(data, stop[0], stop[2]))  # "": a question about an MCP tool (KI-410), no verdict
        print(f"{'BLOCKED by hook_guard' if stop[1] else 'hook_guard'} [{stop[0]}]: {text}", file=sys.stderr)
        record(a, data, original, "deny" if stop[1] else "look", stop[0], without_his_words(text))
        return 2
    if a.mode != "block" and data is not None:
        kinds = {r.get("id"): r.get("category") for r in data["rules"]}
        hard = first([h for h in hits if h[0] == "deny" and kinds.get(h[1]) in HARD_DENY], "deny")
        if hard:
            message = f"{said_once(original, data, hard[1], with_allowed(data, hard[1], hard[2]))}（這條在每種模式都擋）"
            print(f"BLOCKED by hook_guard [{hard[1]}]: {message}", file=sys.stderr)
            record(a, data, original, "deny", hard[1], message)
            return 2
    reviewed = None
    if a.mode != "block" and (deny or why or ask):
        rule, text = (deny[1], deny[2]) if deny else (label, why) if why else (ask[1], ask[2])
        if a.mode == "ask":
            text = with_allowed(data, rule, text)  # 5.0.0 C1A ruling 13: an ask names its allowed way too
            print(json.dumps(decision_output("ask", f"[{rule}] {text}")))
        else:
            text += memory_backup(original) if rule == "G56" else ""  # 6.0.0: the copy is kept in this mode too
            line = f"hook_guard reminder [{rule}]: {said_once(original, data, rule, text)}"
            note = "" if told_already(original, "remind") else REMIND_NOTE
            now_told(original, "remind") if note else None
            print(json.dumps({"systemMessage": line, "hookSpecificOutput": {
                "hookEventName": "PreToolUse", "additionalContext": line + note}}))
            if held_back and not deny and why.startswith(held_back) and held_back.endswith(f"{UNSURE}]"):
                now_told(original, "consent")
        record(a, data, original, a.mode, rule, f"[{rule}] {text}")
        return 0
    if ask and not deny and not why and a.review and not os.environ.get("DW_HOOK_REVIEW"):
        category = next((r.get("category") for r in data["rules"] if r.get("id") == ask[1]), None)
        if category in data["review"]["categories"]:
            reviewed = review(data["review"], original, ask[1], ask[2])
            if reviewed[0] == "block":
                deny = ("deny", ask[1], f"second-model review: {reviewed[1]}")
    if deny or why:
        rule = deny[1] if deny else label
        text = deny[2] if deny else why
        message = said_once(original, data, rule, with_allowed(data, rule, text))
        print(f"BLOCKED by hook_guard [{deny[1]}]: {message}" if deny else f"BLOCKED by hook_guard: {message}", file=sys.stderr)
        record(a, data, original, "deny", rule + (f" review={reviewed[0]} via={reviewed[2]}" if reviewed else ""), message)
        conf = ((data.get("auto_pause") or {}).get(base_profile(a.profile)) if a.pause_flag and data is not None and not paused
                and not (sessions is not None and a.profile == "director") else None)
        paused_now = auto_pause(a.pause_flag, conf, rule)
        if paused_now:
            print(f"AUTO-PAUSED by hook_guard: {paused_now}; stop here, report where you stopped and wait for the Director"
                  " (pause_ctl.py off lifts it)", file=sys.stderr)
            record(a, data, original, "pause", "AUTO", paused_now)
        return 2
    if ask:
        note = memory_backup(original) if ask[1] == "G56" else ""
        asked = with_allowed(data, ask[1], ask[2])  # 5.0.0 C1A ruling 13: deny and ask both name the allowed way
        note += "" if not reviewed else (f" (second-model review: no objection: {reviewed[1]})" if reviewed[0] == "no_objection"
                                        else f" (second-model review unavailable: {reviewed[1]})")
        print(json.dumps(decision_output("ask", f"[{ask[1]}] {asked}{note}")))
        record(a, data, original, "ask", ask[1] + (f" review={reviewed[0]} via={reviewed[2]}" if reviewed else ""),
               f"[{ask[1]}] {asked}{note}")
        return 0
    told = first(hits, "remind")
    if told:  # 6.0.0 (KI-406): goes, and the Director sees what he changed
        text = f"hook_guard [{told[1]}]: {told[2]}"
        print(json.dumps({"systemMessage": text, "hookSpecificOutput": {"hookEventName": "PreToolUse", "additionalContext": text}}))
        record(a, data, original, "remind", told[1], text)
        return 0
    try:
        unseen = unseen_delete(command, shell, data) if data is not None and not a.only and isinstance(command, str) and call.get("tool_name") in SHELL_TOOLS else None
    except Exception:  # noqa: BLE001 - only a reminder
        unseen = None
    if unseen and not told_already(original, f"unseen:{unseen[0]}"):
        text = (f"hook_guard [NEW_PROGRAM]: `{unseen[1]}`：這是沒看過的程式，先看它會刪什麼、救不救得回來（它的說明、--help、列出來的指令）。"
                "會刪掉使用者的資料或別人也在用的東西、而且救不回來：先問使用者。不是：照做。同一個程式在這個對話只講這一次")
        print(json.dumps({"systemMessage": text, "hookSpecificOutput": {"hookEventName": "PreToolUse", "additionalContext": text}}))
        now_told(original, f"unseen:{unseen[0]}")
        record(a, data, original, "remind", "NEW_PROGRAM", text)
        return 0
    if loop is not None:
        try:  # 5.0.0 KI-228: every rule passed this call already; a loop-reminder error only loses the reminder
            found = loop.hook_reminder(original, a.audit, loop_conf, a.loop_mode)  # 5.0.0 KI-213: an ask names Allowed:
        except Exception:  # noqa: BLE001
            found = None
        if found:
            rule, text = f"LOOP:{found[0]}", found[1]
            if a.loop_mode == "ask":
                print(json.dumps(decision_output("ask", text)))
            else:
                print(json.dumps({"systemMessage": text, "hookSpecificOutput": {
                    "hookEventName": "PreToolUse", "additionalContext": text}}))
            record(a, data, original, a.loop_mode, rule, text)
    return 0


if __name__ == "__main__":
    sys.exit(main())

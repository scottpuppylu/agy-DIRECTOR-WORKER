"""Mask secrets in text: private keys, cloud and git host tokens, API keys, JWTs, bearer headers, key=value secrets
and passwords in URLs. Each one becomes [MASKED:<kind>], with no part of the secret kept, so nothing narrows a guess.

  python -I -X utf8 secret_mask.py [FILE]          print FILE (or stdin) masked; exit 0
  python -I -X utf8 secret_mask.py --check [FILE]  print only "FOUND kind" per kind and a SECRETS line; exit 1 when any
                                                   (2.4.0: --check takes several FILEs, as a pre-commit hook passes them)

Used as a module by the action log (mask before writing). It masks common formats only: a token in a format it has
not seen goes through. A 40-character git SHA or a sha256 on its own is never masked.

mask_tree(value) masks a JSON-like structure before it is serialized (2.2.0, F12): every string (keys too) goes through
mask(), and the whole value of a key named like a secret (password, api_key, github_token ...) becomes
[MASKED:field]. Masking the serialized text instead misses `password="a b"`, whose quotes JSON escapes.
2.2.0 (review of W1): also an escaped JSON string inside a command (curl -d "{\"password\": \"a b\"}"), a bare
`Bearer <token>`, a space-separated flag (--password X), `mysql -p X` / `-pX` (also mysqldump, mysqladmin, mysqlsh,
mariadb, sshpass), `--user bob:X` and `curl -u bob:X`, key names like passw0rd / p@ssword, and in mask_tree the
whole value of an Authorization or Cookie header field.
6.0.0 (KI-366): what can only be program text is left as it is (program_text): `const TOKEN = new RegExp(...)`, `token=token`,
`password: string`, `id-token: write`; a port before ?x=a@b is no password. A tool that shows masked text to the agent says
in one line that only the view is masked, not the file.
"""
import argparse
import pathlib
import re
import sys

# a key name that holds a secret: the secret word, then nothing or a suffix after a separator (github_token, api_key.prod),
# so max_tokens, author and authorization (the header has its own pattern) are not key names
SECRET_NAME = (r"[\w.-]*?(?:p[a@4]ssw[o0]?r?d|passphrase|token|secret|api[_-]?key|access[_-]?key|private[_-]?key|client[_-]?secret|auth)"
               r"(?:[_.-][\w.-]*)?")
# the quote that closes a key name, maybe escaped: `password\": \"x\"` is a JSON string inside a command
NAME_END = r"""(?:\\?["'])?"""
# a secret value: an escaped quoted string (to the closing escaped quote, else to the line end), a quoted string (to the
# closing quote, else to the line end) or a bare word
ESCAPED = r"""\\"[^\n]*?\\"|\\'[^\n]*?\\'|\\["'][^\n]*|"""
VALUE = "(" + ESCAPED + r"""(?!\\)"[^"\n]*"?|'[^'\n]*'?|[^\s"',;]+)"""
PATTERNS = [
    ("private_key", re.compile(r"-----BEGIN [A-Z0-9 ]*PRIVATE KEY-----.*?(?:-----END [A-Z0-9 ]*PRIVATE KEY-----|\Z)", re.S)),
    ("aws_access_key", re.compile(r"\b(?:AKIA|ASIA)[0-9A-Z]{16}\b")),
    ("github_token", re.compile(r"\bgh[pousr]_[A-Za-z0-9]{36,}\b")),
    ("github_pat", re.compile(r"\bgithub_pat_[A-Za-z0-9_]{22,}")),
    ("anthropic_key", re.compile(r"\bsk-ant-[A-Za-z0-9_-]{20,}")),
    ("openai_key", re.compile(r"\bsk-(?:proj-|svcacct-)?[A-Za-z0-9_-]{20,}")),
    ("slack_token", re.compile(r"\bxox[abprs]-[A-Za-z0-9-]{10,}")),
    ("google_api_key", re.compile(r"\bAIza[0-9A-Za-z_-]{35}\b")),
    ("npm_token", re.compile(r"\bnpm_[A-Za-z0-9]{36}\b")),
    ("jwt", re.compile(r"\beyJ[A-Za-z0-9_-]{8,}\.eyJ[A-Za-z0-9_-]{8,}\.[A-Za-z0-9_-]{8,}")),
]
# these keep the part before the secret (the header name, the key name, the scheme and user) and mask the rest
KEEP_PREFIX = [
    ("bearer", re.compile(r"(?i)(\bauthorization" + NAME_END + r"""\s*[:=]\s*(?:\\?["'])?(?:bearer|basic|token)\s+)([^\s"'\\]+)""")),
    ("bearer", re.compile(r"(\bBearer\s+)([A-Za-z0-9._~+/-]{8,}=*)")),
    ("url_password", re.compile(r"(?i)(\b[a-z][a-z0-9+.-]*://(?!(?:localhost|[\w-]+(?:\.[\w-]+)+):\d{1,5}[?#][\w.-]+=)[^/\s:@]+:)([^/\s@]+)(?=@)")),
    ("cli_flag", re.compile(r"(?i)((?<![\w-])--?" + SECRET_NAME + r"\s+)(?!-)" + VALUE)),
    ("p_flag", re.compile(r"(\b(?:mysql|mysqldump|mysqladmin|mysqlsh|mariadb|sshpass)\b[^\n|;&]*?\s-p\s*)(?!-)" + VALUE)),
    ("user_password", re.compile(r"""((?:--user|--proxy-user)(?:\s+|=)["']?[^\s:"'@/]+:|\bcurl\b[^\n|;&]*?\s-[uU]\s*["']?[^\s:"'@/]+:)([^\s"'@\\]+)""")),
    ("assignment", re.compile(r"(?i)(\b" + SECRET_NAME + NAME_END + r"\s*[:=]\s*)" + VALUE)),
]
MASK = re.compile(r"\[MASKED:\w+\]")
# 6.0.0 (KI-366): what stands right of `token =` in program text and is no secret. Everything is masked except what can only be program
# text: the name itself (token=token, token = self.token), a type behind a colon, new X(...), a variable that is read (process.env.X,
# os.environ[...], ${X}, $X in capitals), a call name(...), an empty value (None, null, true). When it cannot be told, it is masked: a
# line NAME=value as in a .env file or before a command, a name in capitals, a dotted word (prod.key.live), a value in quotes.
END = r"(?=[\s;,)\]}]|$)"
CALL = r"[A-Za-z_$]+(?:\??\.[A-Za-z_$][\w$]*)*\((?:[^()\n]|\([^()\n]*\))*(?:\)(?=[\s;,.)\]}\[?]|$)|(?=\n|$))"
READS_ENV = re.compile(r"(?:process\.env|import\.meta\.env)(?:\.[A-Za-z_]\w*" + END + r"|\[)|os\.environ(?:\[|\.get\()|(?:os\.|System\.)?getenv\(|Deno\.env\.get\(|"
                       r"Environment\.GetEnvironmentVariable\(|\$\{[A-Za-z_]\w*\}" + END + r"|\$[A-Z_][A-Z0-9_]+" + END + r"|\$env:[A-Za-z_]\w*" + END + r"|"
                       r"\{\{\s*[A-Za-z_][\w.]*\s*\}\}" + END)
TYPE = re.compile(r"(?:str|string|String|bytes|int|bool|boolean|any|Any|number|Optional\[\w+\])(?=\s*(?:[;,)\]}|=?]|$))", re.M)
CALLS = re.compile(r"(?:await\s+)?" + CALL, re.M)
NEW = re.compile(r"new\s+[A-Za-z_$][\w$.]*\(")
NOTHING = re.compile(r"(?:None|none|null|nil|undefined|true|false|True|False)" + END, re.M)


PLAIN_FILE = re.compile(r"(?:.*\.)?env(?:\..*)?|.*\.(?:ini|cfg|conf|properties|toml)", re.I)  # holds values, no program text


def program_text(text, start, at, plain=False):
    """Is what stands at AT, behind the name that starts at START, program text and no secret? plain: the text is a file of values (.env)."""
    head = re.fullmatch(r"(.*?)[\"'\\]*(\s*)([:=])(\s*)", text[start:at], re.S)
    if not head:
        return False
    name, line = head[1].rsplit(".", 1)[-1], text[max(text.rfind("\n", 0, start) + 1, start - 2000):start]
    capitals, joined = name == name.upper(), head[3] == "=" and not head[2] and not head[4]
    inside = line.count("(") + line.count("{") > line.count(")") + line.count("}")
    if READS_ENV.match(text, at):
        return True
    if plain:
        return False
    if not capitals and not line.endswith("-") and re.compile(r"\$?" + re.escape(name) + END, re.M).match(text, at):
        return True
    if head[3] == ":" and (TYPE.match(text, at) or name == "id-token" and re.compile(r"(?:read|write|none)" + END, re.M).match(text, at)):
        return True
    if joined and not inside:  # NAME=value: a .env file, the front of a command, an address, a connection string
        return False
    if NEW.match(text, at) or NOTHING.match(text, at):
        return True
    called = not capitals and (head[3] == "=" or inside)
    if called and re.compile(r"[A-Za-z_$]+(?:\??\.[A-Za-z_$]+)*\??\." + re.escape(name) + END, re.M).match(text, at):
        return True
    return called and bool(CALLS.match(text, at))


# a field whose whole value is masked: a secret name, or a header that carries credentials
FIELD = re.compile(SECRET_NAME + r"|(?:proxy[_-])?authorization|(?:set[_-])?cookie", re.I)


def mask(text, plain=False):
    """(masked text, sorted list of the kinds found). plain: a file that holds values and no program text (PLAIN_FILE)."""
    found = set()

    def whole(kind):
        def swap(match):
            found.add(kind)
            return f"[MASKED:{kind}]"
        return swap

    def tail(kind):
        def swap(match):
            value = match.group(2)
            if MASK.fullmatch(value.strip("\"'\\")) or not value.strip("\"'\\"):
                return match.group(0)
            if kind == "assignment" and program_text(match.string, match.start(1), match.start(2), plain):
                return match.group(0)
            found.add(kind)
            return f"{match.group(1)}[MASKED:{kind}]"
        return swap

    for kind, pattern in PATTERNS:
        text = pattern.sub(whole(kind), text)
    for kind, pattern in KEEP_PREFIX:
        text = pattern.sub(tail(kind), text)
    return text, sorted(found)


def mask_tree(value, key=None):
    """A copy of a JSON-like value with each string masked; a secret-named key's whole value becomes [MASKED:field].
    None, booleans and an empty string under such a key stay as they are (nothing to hide)."""
    if isinstance(key, str) and FIELD.fullmatch(key) and value not in (None, "") and not isinstance(value, bool):
        return "[MASKED:field]"
    if isinstance(value, str):
        return mask(value)[0]
    if isinstance(value, dict):
        return {(mask(k)[0] if isinstance(k, str) else k): mask_tree(v, k) for k, v in value.items()}
    if isinstance(value, (list, tuple)):
        return [mask_tree(v) for v in value]
    return value


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("file", nargs="*", help="text file(s) (default: stdin); several files only with --check")
    ap.add_argument("--check", action="store_true", help="only list the kinds found; exit 1 when any")
    a = ap.parse_args()
    sys.stdout.reconfigure(encoding="utf-8")
    if len(a.file) > 1 and not a.check:
        ap.error("several files only with --check")
    if a.file:
        looked = [mask(pathlib.Path(f).read_text(encoding="utf-8", errors="replace"), bool(PLAIN_FILE.fullmatch(pathlib.Path(f).name))) for f in a.file]
    else:
        looked = [mask(sys.stdin.read())]
    masked, kinds = "\n".join(text for text, _ in looked), sorted({kind for _, found in looked for kind in found})
    if a.check:
        for kind in kinds:
            print(f"FOUND {kind}")
        print(f"SECRETS: {len(kinds)} kind(s)")
        return 1 if kinds else 0
    sys.stdout.write(masked)
    return 0


if __name__ == "__main__":
    sys.exit(main())

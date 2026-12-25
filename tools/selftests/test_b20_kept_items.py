"""6.0.0 KI-459: a redesign that drops something that was there is seen by the user first; the hand-in is reminded once, never held."""

B20_PAGE = "<body>\n<h1 class=\"top\">場記</h1>\n<img src=\"space.png\">\n<button>送出</button>\n</body>\n"
B20_KEPT_ORDER = """# WO-41 首頁
GOVERNANCE = Direct
REVISION = 1
BASE_REF = {base}
SCOPE:
- site/**
{more}
| ID | 類型 | 測試層級 | 測試類型 | 要求 | 驗證方法 | 預期來源 | 預期 | 參考樣本 |
|---|---|---|---|---|---|---|---|---|
| AC-1 | REVIEW | 系統 | {kind} | 首頁換新 | 打開看 | SPEC | 看得到 | — |

DELIVERABLES: commit
"""


def b20_kept_project(tmp, name):
    root = tmp / name
    f502_write(root, {"site/index.html": B20_PAGE, "site/look.css": ".top { color: red }\n", "site/app.js": "start()\n", "site/note.md": "a\n",
                      "DIRECTOR/director_work.json": '{"schema_version": 1}', "DIRECTOR/DIRECTOR_LOG.md": "# log\n"})
    for args in (("init", "-q"), ("config", "user.name", "selftest"), ("config", "user.email", "selftest@example.invalid"), ("add", "-A"), ("commit", "-q", "-m", "all")):
        p520_git(root, *args)
    return root


def b20_hand_in(root, files, kept="", more="", kind="功能", commit=False, base=None):
    """(exit code, the lines about KEPT, all of it) of gate_check --match after FILES changed (None: gone)."""
    p520_git(root, "checkout", "-q", "-f", "HEAD", "--", ".")
    p520_git(root, "clean", "-fdq", "site")
    first = subprocess.run(["git", "-C", str(root), "rev-parse", "HEAD"], capture_output=True, encoding="utf-8").stdout.strip()
    for path, text in files.items():
        (root / path).unlink() if text is None else f502_write(root, {path: text})
    head = first
    if commit:
        p520_git(root, "add", "-A")
        p520_git(root, "commit", "-q", "-m", "WO-41 work")
        head = subprocess.run(["git", "-C", str(root), "rev-parse", "HEAD"], capture_output=True, encoding="utf-8").stdout.strip()
    order, report = root / "DIRECTOR/orders/WO-41.md", root / "DIRECTOR/report.md"
    f502_write(root, {"DIRECTOR/orders/WO-41.md": B20_KEPT_ORDER.format(base=base or first, more=more, kind=kind)})
    sha = hashlib.sha256(order.read_bytes()).hexdigest()
    _write_text(report, f"做完\nTASK_ID: WO-41\nHEAD: {head}\nORDER: WO-41.md REVISION 1\nORDER_SHA256: {sha}\nRESULT: PARTIAL\n{kept}"
                        "ACCEPTANCE:\n| ID | 實際 | 證據 | 狀態 |\n|---|---|---|---|\n| AC-1 | 看過 | a.png | READY_FOR_REVIEW |\n")
    code, out = run("gate_check.py", "--match", report, order, "--repo", root)
    if commit:
        p520_git(root, "reset", "-q", "--hard", first)
    return code, [line for line in out.splitlines() if "KEPT" in line], out


def test_b20_a_redesign_says_what_it_kept(tmp):
    """What was there and may be gone: the report without KEPT is told once and still passes."""
    root = b20_kept_project(tmp, "b20_kept")
    new = B20_PAGE.replace("<img src=\"space.png\">\n", "")
    for name, files, more in (
            ("a picture that was on the page", {"site/index.html": new}, ""),
            ("a style that can hide a heading", {"site/look.css": ".top { color: red }\n.top { display: none }\n"}, ""),
            ("a line that hides one, in the page itself", {"site/index.html": B20_PAGE.replace("<body>\n", "<body>\n<style>h1 { display: none }</style>\n")}, ""),
            ("a heading without words", {"site/index.html": B20_PAGE.replace("場記", "")}, ""),
            ("a page that is gone", {"site/index.html": None}, ""),
            ("the order lists what was there", {"site/app.js": "go()\n"}, "原本有的：場記標題、太空照片、送出鍵\n")):
        code, lines, out = b20_hand_in(root, files, more=more)
        check(f"b20 459 told once, not held: {name}", code == 0 and len(lines) == 1 and lines[0].startswith("~ WARN KEPT_MISSING WO-41.md"), (code, lines, out[-1200:]))
    check("b20 459 a script counts when the order is about the looks", len(b20_hand_in(root, {"site/app.js": "go()\n"}, kind="視覺")[1]) == 1)
    code, lines, out = b20_hand_in(root, {"site/index.html": new}, commit=True)
    check("b20 459 the commit that was handed in is read", code == 0 and len(lines) == 1 and "site/index.html" in lines[0], out[-1200:])
    check("b20 459 the line of the template as it came is no answer", len(b20_hand_in(root, {"site/index.html": new}, kept=next(
        line for line in (TEMPLATES / "TASK_REPORT.md").read_text(encoding="utf-8").splitlines() if line.startswith("KEPT:")) + "\n")[1]) == 1)
    said = subprocess.run([sys.executable, "-I", "-X", "utf8", str(TOOLS / "dw.py"), "done", str(root / "DIRECTOR/report.md"), str(root / "DIRECTOR/orders/WO-41.md"),
                           "--repo", str(root)], capture_output=True, encoding="utf-8", cwd=root).stdout
    check("b20 459 dw.py done shows it although the match is OK", said.count("KEPT_MISSING") == 1, said[-1500:])
    code, lines, out = b20_hand_in(root, {"site/app.js": "go()\n"}, kind="視覺", base="0123456789abcdef")
    check("b20 459 a base nobody finds is named, not passed over", len(lines) == 1 and lines[0].startswith("~ NOT_CHECKED KEPT"), out[-1200:])


def test_b20_what_needs_no_list_of_what_was_there(tmp):
    """Nothing is said: something new, only the words changed, the user had it replaced as a whole, a report that answers, work nobody sees."""
    root, new = b20_kept_project(tmp, "b20_kept_not"), B20_PAGE.replace("<img src=\"space.png\">\n", "")
    for name, files, more in (
            ("new pages only", {"site/about.html": B20_PAGE, "site/about.css": "p {}\n"}, {}),
            ("a new page and the link to it", {"site/about.html": B20_PAGE, "site/index.html": B20_PAGE.replace("</body>", "<a href=\"about.html\">關於</a>\n</body>")}, {}),
            ("only words", {"site/index.html": B20_PAGE.replace("送出", "交出去"), "site/note.md": "b\n"}, {}),
            ("a script nobody sees", {"site/app.js": "go()\n"}, {}),
            ("the user had it replaced", {"site/index.html": new}, {"more": "原本有的：不用，因為他說整個換掉（PO-12）\n"}),
            ("the report answers", {"site/index.html": new}, {"kept": "KEPT: 標題保留、送出保留、太空照片拿掉（PO-12），並排圖 a.png\n"}),
            ("the report answers with a table", {"site/index.html": new}, {"kept": "KEPT:\n| 原本有的 | 怎麼處理 |\n|---|---|\n| 標題 | 保留 |\n"}),
            ("the report says why not", {"site/index.html": new}, {"kept": "KEPT: N/A 只改文字\n"}),
            ("nothing changed yet", {}, {})):
        code, lines, out = b20_hand_in(root, files, **more)
        check(f"b20 459 nothing is said: {name}", code == 0 and not lines, (code, lines, out[-1200:]))


def test_b20_the_pages_ask_for_what_was_there(tmp):
    """The page of the order says what to list and from where; the report has its line; the register says that a question is no decision."""
    goals = (TEMPLATES / "work_order/goals.md").read_text(encoding="utf-8").split("## 舊結果不變")[1].split("\n## ")[0]
    wants = ("正在用的那一版", "畫面、照片、標題、按鈕、每一種彈出視窗（都要打開）、各種寬度", "保留、改、拿掉＋誰說的", "並排", "真的看得到，不是只讀設定值", "由程式從頁面列出", "KEPT:")
    check("b20 459 goals.md names all of it", not [w for w in wants if w not in goals], [w for w in wants if w not in goals])
    check("b20 459 the report has the line", re.search(r"(?m)^KEPT: ", (TEMPLATES / "TASK_REPORT.md").read_text(encoding="utf-8")) is not None)
    check("b20 459 a question is no decision", "只是提問，不算決定" in (TEMPLATES / "DECISION_REGISTER.md").read_text(encoding="utf-8"))

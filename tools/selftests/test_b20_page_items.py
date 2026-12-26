"""6.0.0 KI-477: what the user could see on a page and is gone in the new version is named by the program; a reminder."""


def b20_seen(kind, name, why="", **more):
    return {"kind": kind, "name": name, "why": why, **more}


B20_SEEN = [b20_seen("標題", "太空棒球"), b20_seen("圖片", "照片", src="a.png", size="80x60"), b20_seen("圖片", "照片", src="b.png", size="80x60"), b20_seen("按鈕", "報名"),
            b20_seen("連結", "關於"), b20_seen("輸入欄", "姓名"), b20_seen("標題", "比分 3 比 2"), b20_seen("標題", "現在 10:41:07", moves=True), b20_seen("按鈕", "舊的", why="hidden")]


def b20_pages(tmp, name, items, old=None, *more, views=("1280", "390")):
    """(exit code, output) of --list NEW --against OLD, from two lists made before."""
    folder = tmp / "lists"
    folder.mkdir(exist_ok=True)
    for file, rows in (("old", old or B20_SEEN), (name, items)):
        _write_text(folder / f"{file}.json", json.dumps({"schema": "dw-page-items/1", "url": "https://example.invalid/index.html", "views": {v: rows for v in views}, "notes": []}, ensure_ascii=False))
    (tmp / "DIRECTOR").mkdir(exist_ok=True)
    return run("browser_check.py", "--list", folder / f"{name}.json", "--against", folder / "old.json", "--director", tmp / "DIRECTOR", *more)


def test_b20_page_what_is_gone_is_named(tmp):
    """Gone, hidden, covered, not loaded, another picture, one of two: named once for all widths, and nothing is held up."""
    tmp = tmp / "b20_page_gone"
    tmp.mkdir()
    without = lambda n: [i for i in B20_SEEN if i["name"] != n]  # noqa: E731
    for name, want, items in (
            ("a button", "不見了：按鈕「報名」", without("報名")), ("a link", "不見了：連結「關於」", without("關於")), ("a field", "不見了：輸入欄「姓名」", without("姓名")),
            ("a heading that is covered", "看不到了：標題「太空棒球」：被別的東西蓋住", [b20_seen("標題", "太空棒球", why="covered"), *B20_SEEN[1:]]),
            ("a picture that does not load", "看不到了：圖片「照片」：圖沒載到", [B20_SEEN[0], b20_seen("圖片", "照片", why="not loaded", src="a.png", size=""), *B20_SEEN[2:]]),
            ("one of two of a name", "不見了：圖片「照片」", [B20_SEEN[0], *B20_SEEN[2:]]),
            ("another picture", "換掉了：圖片「照片」：a.png", [B20_SEEN[0], b20_seen("圖片", "照片", src="c.png", size="80x60"), *B20_SEEN[2:]])):
        code, out = b20_pages(tmp, "new", items)
        lines = [x for x in out.splitlines() if "PAGE_LOST" in x]
        check(f"b20 477 page: the same lines whatever the order on the page: {name}", b20_pages(tmp, "new", items[::-1], B20_SEEN[::-1])[1] == out)
        check(f"b20 477 page: {name}", code == 0 and len(lines) == 1 and lines[0].startswith("~ WARN PAGE_LOST k") and want in lines[0] and "[1280、390]" in lines[0], (code, out))
    code, out = b20_pages(tmp, "new", without("報名"))
    keys = re.findall(r"\bk[0-9a-f]{8}\b", out)
    _write_text(tmp / "DIRECTOR/DIRECTOR_LOG.md", "".join(f"看過 {k} 他 12-20 說拿掉\n" for k in keys))
    code, out = b20_pages(tmp, "new", without("報名"))
    check("b20 477 page: explained once, not listed again", code == 0 and "PAGE_LOST" not in out and "說明過 2" in out, out)
    check("b20 477 page: the next thing is", "不見了：連結「關於」" in b20_pages(tmp, "new", [i for i in without("報名") if i["name"] != "關於"])[1])
    (tmp / "lists/part.json").write_text(json.dumps({"schema": "dw-page-items/1", "url": "x", "views": {"1280": B20_SEEN, "390": None}}), encoding="utf-8")
    code, out = run("browser_check.py", "--list", tmp / "lists/part.json", "--against", tmp / "lists/old.json", "--director", tmp / "DIRECTOR")
    check("b20 477 page: a view nobody saw is not all well", code == 3 and "NOT_CHECKED" in out.splitlines()[-1], (code, out))


def test_b20_page_what_changes_by_itself(tmp):
    """No word about a clock, a number that went up, another order, something new, something nobody could see before."""
    tmp = tmp / "b20_page_itself"
    tmp.mkdir()
    for name, items in (("nothing", B20_SEEN), ("another order", B20_SEEN[::-1]), ("the clock", [*B20_SEEN[:7], b20_seen("標題", "現在 11:02:55"), B20_SEEN[8]]), ("the clock is not there now", [*B20_SEEN[:7], B20_SEEN[8]]),
                        ("another score", [*B20_SEEN[:6], b20_seen("標題", "比分 4 比 2"), *B20_SEEN[7:]]), ("something new", [*B20_SEEN, b20_seen("按鈕", "分享")]), ("what was hidden is gone", B20_SEEN[:8])):
        code, out = b20_pages(tmp, "new", items)
        check(f"b20 477 page quiet: {name}", code == 0 and "WARN" not in out and "PAGE_ITEMS: OK" in out, (code, out))


def test_b20_page_port_file_is_waited_for(tmp):
    """The browser's port file: not there, then not readable, then there is waited through; a browser that is gone or too slow is not."""
    b = load_tool_240("browser_check")

    class Port:
        def __init__(self, *said):
            self.said = list(said)

        def read_text(self):
            said = self.said.pop(0) if len(self.said) > 1 else self.said[0]
            if isinstance(said, Exception):
                raise said
            return said

    late = Port(FileNotFoundError(), PermissionError(), "", "4321\n/devtools/browser/x\n")
    check("b20 477 port file: waited for", b.read_port(late, 30, lambda: True) == 4321)
    check("b20 477 port file: never readable ends at the time limit", b.read_port(Port(PermissionError()), 0.3, lambda: True) is None)
    check("b20 477 port file: the browser is gone", b.read_port(Port(FileNotFoundError()), 30, lambda: False) is None)


def test_b20_page_in_the_browser(tmp):
    """The real page in the browser of this computer: what moves is found by looking twice, a window is opened, a missing button in it is named."""
    if not load_tool_240("browser_check").find_chrome(None):
        return skip("test_b20_page_in_the_browser", "needs Chrome or Edge, none found")
    for name in ("Local", "Roaming") if os.name == "nt" else ():  # the empty home folder of a test run: Chrome does not start in one without these
        (pathlib.Path(os.environ["USERPROFILE"]) / "AppData" / name).mkdir(parents=True, exist_ok=True)
    page = ("<!doctype html><meta charset=utf-8><style>{css}</style><h1>太空棒球</h1><h2 id=now></h2><script>now.textContent = '抽到 ' + 'abcdefghijklmnop'.split('').sort(() => Math.random() - .5).join('')</script>"
            "<div id=team></div><script>fetch('data:image/svg+xml,<svg xmlns=%22http://www.w3.org/2000/svg%22 width=%2230%22 height=%2230%22/>').then(r => r.blob()).then(b => {{for (const n of {team}) {{const i = new Image(); i.alt = n; i.src = URL.createObjectURL(b); team.append(i)}}}})</script>"
            "<button id=more onclick=\"info.showModal()\">更多</button><button>報名</button><dialog id=info aria-label=說明視窗><h3>規則</h3>{close}</dialog>")
    for name, css, close, team in (("old", "", "<button>關閉</button>", ["甲", "乙"]), ("look", "h1{color:teal;font-size:40px} button{border-radius:9px}", "<button>關閉</button>", ["甲", "乙"]), ("new", "h1{display:none}", "", ["甲"])):
        _write_text(tmp / f"{name}.html", page.format(css=css, close=close, team=team))
    code, out = run("browser_check.py", "--list", tmp / "old.html", "--out", tmp / "old.json", "--width", "390", "--open", "#more")
    if "瀏覽器沒有起來" in out:  # there is one, and it does not start on this machine: nothing was looked at, which is no pass either
        check("b20 477 page in the browser: it does not start, said as not checked", code == 3 and "PAGE_ITEMS: NOT_CHECKED" in out and "OK" not in out, (code, out))
        return skip("test_b20_page_in_the_browser", "the browser of this machine does not start")
    check("b20 477 page in the browser: listed", code == 0 and "PAGE_ITEMS: LISTED 390 " in out and "390 開 #more" in out and "自己會變 2" in out, (code, out))
    code, out = run("browser_check.py", "--list", tmp / "look.html", "--against", tmp / "old.json", "--director", tmp)
    check("b20 477 page in the browser: another look, all there", code == 0 and "WARN" not in out, (code, out))
    code, out = run("browser_check.py", "--list", tmp / "new.html", "--against", tmp / "old.json", "--director", tmp)
    check("b20 477 page in the browser: a hidden heading and a button inside the window", code == 0 and "看不到了：標題「太空棒球」：被藏起來" in out and "[390 開 #more] 不見了：按鈕「關閉」" in out, (code, out))
    check("b20 477 page in the browser: a picture with a new address at each visit is missed too", "不見了：圖片「乙」" in out and "圖片「甲」" not in out, out)
    import http.server

    class Late(http.server.BaseHTTPRequestHandler):  # KI-493: a page that stands still while its content is on the way
        def do_GET(self):
            late = self.path != "/"
            time.sleep(1.5 if late else 0)
            self.send_response(200)
            self.send_header("Content-Type", "text/plain; charset=utf-8" if late else "text/html; charset=utf-8")
            self.end_headers()
            self.wfile.write(("晚到" if late else "<h1>球隊</h1><script>const put = t => {const h = document.createElement('h2'); h.textContent = t; document.body.append(h)}; fetch('/a').then(r => r.text()).then(t => put(t + '的一'));"
                              "const x = new XMLHttpRequest(); x.onload = () => put(x.responseText + '的二'); x.open('GET', '/b'); x.send()</script>").encode())

        def log_message(self, *rest):
            pass
    server = http.server.ThreadingHTTPServer(("127.0.0.1", 0), Late)
    threading.Thread(target=server.serve_forever, daemon=True).start()
    code, out = run("browser_check.py", "--list", f"http://127.0.0.1:{server.server_port}/", "--out", tmp / "late.json", "--width", "390")
    server.shutdown()
    got = (tmp / "late.json").read_text(encoding="utf-8") if (tmp / "late.json").exists() else ""
    check("b20 493 page in the browser: what comes after a second and a half is listed", code == 0 and "晚到的一" in got and "晚到的二" in got, (code, out))
    code, out = run("browser_check.py", "--list", tmp / "old.html", "--out", tmp / "x.json", "--width", "390", "--open", "#nothing")
    check("b20 477 page in the browser: a window that does not open is not checked", code == 3 and "找不到要打開的 #nothing" in out and "NOT_CHECKED" in out, (code, out))
